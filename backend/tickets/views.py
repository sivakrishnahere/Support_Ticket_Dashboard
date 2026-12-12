from datetime import datetime, timedelta, timezone as dt_timezone
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.db import transaction
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Ticket, TicketActivity
from .permissions import IsOwnerOrStaff, IsStaffForWrite, IsStaffUser
from .serializers import (
    RegisterSerializer,
    StaffMemberSerializer,
    TicketActivitySerializer,
    TicketDetailSerializer,
    TicketSerializer,
    TicketUpdateSerializer,
    UserSummarySerializer,
)

User = get_user_model()

FILTER_CHOICES = {
    'status': {choice[0] for choice in Ticket.STATUS_CHOICES},
    'priority': {choice[0] for choice in Ticket.PRIORITY_CHOICES},
}

ASSIGNMENT_FILTERS = {'me', 'unassigned'}


def visible_tickets_for(user):
    """Return tickets visible to the given authenticated user."""
    queryset = Ticket.objects.select_related('creator', 'assignee')
    if not user.is_staff:
        queryset = queryset.filter(creator=user)
    return queryset


def apply_assignment_filter(queryset, query_params, user):
    """Validate and apply staff-only assignment filter (me or unassigned)."""
    assignment = query_params.get('assignment')
    if not assignment:
        return queryset
    if not user.is_staff:
        raise PermissionDenied('Assignment filters are only available to support staff.')
    if assignment not in ASSIGNMENT_FILTERS:
        raise ValidationError({'assignment': 'Invalid assignment filter.'})
    if assignment == 'me':
        return queryset.filter(assignee=user)
    return queryset.filter(assignee__isnull=True)


def apply_ticket_filters(queryset, query_params, user):
    """Validate and apply optional status, priority, and staff assignment filters."""
    for field, allowed_values in FILTER_CHOICES.items():
        value = query_params.get(field)
        if not value:
            continue
        if value not in allowed_values:
            raise ValidationError({field: f'Invalid {field} filter.'})
        queryset = queryset.filter(**{field: value})
    return apply_assignment_filter(queryset, query_params, user)


def _format_assignee(user):
    return user.username if user else 'Unassigned'


def apply_ticket_changes(ticket_id, actor, validated_data):
    """Apply status/assignee changes and log non-noop activity entries atomically."""
    with transaction.atomic():
        ticket = (
            Ticket.objects.select_for_update()
            .select_related('creator', 'assignee')
            .get(pk=ticket_id)
        )
        activities_to_create = []
        update_fields = []

        if 'status' in validated_data:
            new_status = validated_data['status']
            if new_status != ticket.status:
                activities_to_create.append(
                    TicketActivity(
                        ticket=ticket,
                        actor=actor,
                        field=TicketActivity.FIELD_STATUS,
                        old_value=ticket.status,
                        new_value=new_status,
                    )
                )
                ticket.status = new_status
                update_fields.append('status')

        if 'assignee' in validated_data:
            new_assignee = validated_data['assignee']
            new_assignee_id = new_assignee.id if new_assignee else None
            if new_assignee_id != ticket.assignee_id:
                activities_to_create.append(
                    TicketActivity(
                        ticket=ticket,
                        actor=actor,
                        field=TicketActivity.FIELD_ASSIGNEE,
                        old_value=_format_assignee(ticket.assignee),
                        new_value=_format_assignee(new_assignee),
                    )
                )
                ticket.assignee = new_assignee
                update_fields.append('assignee')

        if update_fields:
            update_fields.append('updated_at')
            ticket.save(update_fields=update_fields)
            TicketActivity.objects.bulk_create(activities_to_create)

        return (
            Ticket.objects.select_related('creator', 'assignee')
            .prefetch_related('activities__actor')
            .get(pk=ticket.pk)
        )


@method_decorator(ensure_csrf_cookie, name='dispatch')
class CsrfCookieView(APIView):
    """Issues the csrftoken cookie for the same-origin React frontend."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({'detail': 'CSRF cookie set.'})


@method_decorator(csrf_protect, name='dispatch')
class LoginView(APIView):
    """Authenticates a user with username/password and creates a Django session."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        username = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''
        user = authenticate(request, username=username, password=password)
        if user is None:
            return Response(
                {'detail': 'Invalid username or password.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        login(request, user)
        return Response(UserSummarySerializer(user).data)


@method_decorator(csrf_protect, name='dispatch')
class RegisterView(APIView):
    """Registers a new regular user and logs them in."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        login(request, user)
        return Response(
            UserSummarySerializer(user).data,
            status=status.HTTP_201_CREATED,
        )


@method_decorator(csrf_protect, name='dispatch')
class LogoutView(APIView):
    """Logs out the currently authenticated session user."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response({'detail': 'Logged out.'})


class CurrentUserView(APIView):
    """Returns the currently authenticated user's profile (read-only)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserSummarySerializer(request.user).data)


class StaffListView(generics.ListAPIView):
    """Lists active support staff users eligible for ticket assignment."""

    serializer_class = StaffMemberSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffUser]

    def get_queryset(self):
        return User.objects.filter(is_staff=True, is_active=True).order_by('username')


class TicketListCreateView(generics.ListCreateAPIView):
    """Lists filtered visible tickets and creates new Open tickets."""

    serializer_class = TicketSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = visible_tickets_for(self.request.user)
        return apply_ticket_filters(queryset, self.request.query_params, self.request.user)

    def perform_create(self, serializer):
        serializer.save(creator=self.request.user, status=Ticket.STATUS_OPEN, assignee=None)


class TicketDetailView(generics.RetrieveUpdateAPIView):
    """Retrieves an authorized ticket (with activity) or updates status/assignee for staff."""

    permission_classes = [permissions.IsAuthenticated, IsStaffForWrite, IsOwnerOrStaff]

    def get_queryset(self):
        queryset = visible_tickets_for(self.request.user)
        if self.request.method in permissions.SAFE_METHODS:
            return queryset.prefetch_related('activities__actor')
        return queryset

    def get_serializer_class(self):
        if self.request.method in ('PATCH', 'PUT'):
            return TicketUpdateSerializer
        return TicketDetailSerializer

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated_ticket = apply_ticket_changes(
            instance.pk,
            request.user,
            serializer.validated_data,
        )
        return Response(TicketDetailSerializer(updated_ticket).data)


class TicketClaimView(APIView):
    """Allows support staff to atomically claim an unassigned ticket."""

    permission_classes = [permissions.IsAuthenticated, IsStaffUser]

    def post(self, request, pk):
        with transaction.atomic():
            ticket = get_object_or_404(
                Ticket.objects.select_for_update().select_related('creator', 'assignee'),
                pk=pk,
            )
            if ticket.assignee_id is not None:
                if ticket.assignee_id == request.user.id:
                    refreshed = (
                        Ticket.objects.select_related('creator', 'assignee')
                        .prefetch_related('activities__actor')
                        .get(pk=ticket.pk)
                    )
                    return Response(TicketDetailSerializer(refreshed).data)
                return Response(
                    {
                        'detail': (
                            f'Ticket is already claimed by {ticket.assignee.username}.'
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            updated_ticket = apply_ticket_changes(
                ticket.pk,
                request.user,
                {'assignee': request.user},
            )
            return Response(TicketDetailSerializer(updated_ticket).data)


class TicketActivityListView(APIView):
    """Returns the chronological status/assignee timeline for an authorized ticket."""

    permission_classes = [permissions.IsAuthenticated, IsOwnerOrStaff]

    def get(self, request, pk):
        ticket = get_object_or_404(visible_tickets_for(request.user), pk=pk)
        self.check_object_permissions(request, ticket)
        serializer = TicketActivitySerializer(ticket.activities.select_related('actor'), many=True)
        return Response(serializer.data)


class TicketAnalyticsView(APIView):
    """Returns permission-scoped, filtered ticket metrics and 30-day daily counts."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        base_queryset = visible_tickets_for(request.user)
        queryset = apply_ticket_filters(base_queryset, request.query_params, request.user)

        # Group once for both chart dimensions and the staff queue count.
        status_counts = dict.fromkeys(FILTER_CHOICES['status'], 0)
        priority_counts = dict.fromkeys(FILTER_CHOICES['priority'], 0)
        metrics = {'count': Count('id')}
        if request.user.is_staff:
            metrics['unassigned'] = Count('id', filter=Q(assignee__isnull=True))
        unassigned = 0
        groups = queryset.order_by().values('status', 'priority').annotate(**metrics)
        for row in groups:
            status_counts[row['status']] += row['count']
            priority_counts[row['priority']] += row['count']
            unassigned += row.get('unassigned', 0)

        # Open tickets by priority uses the full permission-scoped open queue
        # (plus staff assignment filter if active) so clicking a bar filters the table
        # without collapsing the other priority bars.
        open_scope = apply_assignment_filter(
            base_queryset.filter(status=Ticket.STATUS_OPEN),
            request.query_params,
            request.user,
        )
        open_priority_counts = {choice[0]: 0 for choice in Ticket.PRIORITY_CHOICES}
        for row in open_scope.order_by().values('priority').annotate(count=Count('id')):
            open_priority_counts[row['priority']] = row['count']

        today = timezone.now().astimezone(dt_timezone.utc).date()
        start_day = today - timedelta(days=29)
        start_dt = datetime.combine(start_day, datetime.min.time(), tzinfo=dt_timezone.utc)

        daily_map = {}
        daily_rows = (
            queryset.filter(created_at__gte=start_dt)
            .order_by()
            .annotate(day=TruncDate('created_at', tzinfo=dt_timezone.utc))
            .values('day')
            .annotate(count=Count('id'))
        )
        for row in daily_rows:
            if row['day'] is not None:
                daily_map[row['day'].isoformat()] = row['count']

        daily_created = []
        for offset in range(30):
            day = start_day + timedelta(days=offset)
            day_str = day.isoformat()
            daily_created.append({'date': day_str, 'count': daily_map.get(day_str, 0)})

        open_count = status_counts[Ticket.STATUS_OPEN]
        in_progress_count = status_counts[Ticket.STATUS_IN_PROGRESS]
        resolved_count = status_counts[Ticket.STATUS_RESOLVED]
        total = open_count + in_progress_count + resolved_count

        summary = {
            'total': total,
            'active': open_count + in_progress_count,
            'open': open_count,
            'in_progress': in_progress_count,
            'resolved': resolved_count,
        }
        if request.user.is_staff:
            summary['unassigned'] = unassigned

        return Response(
            {
                'summary': summary,
                'by_status': [
                    {'status': choice[0], 'count': status_counts[choice[0]]}
                    for choice in Ticket.STATUS_CHOICES
                ],
                'by_priority': [
                    {'priority': choice[0], 'count': priority_counts[choice[0]]}
                    for choice in Ticket.PRIORITY_CHOICES
                ],
                'open_by_priority': [
                    {'priority': choice[0], 'count': open_priority_counts[choice[0]]}
                    for choice in Ticket.PRIORITY_CHOICES
                ],
                'daily_created': daily_created,
            }
        )
