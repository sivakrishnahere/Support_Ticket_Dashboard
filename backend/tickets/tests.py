from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from .models import Ticket, TicketActivity

User = get_user_model()


class TicketApiTests(APITestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username='alice',
            password='password123',
            is_staff=False,
        )
        self.bob = User.objects.create_user(
            username='bob',
            password='password123',
            is_staff=False,
        )
        self.staff = User.objects.create_user(
            username='staff_sam',
            password='staffpassword123',
            is_staff=True,
        )
        self.staff_lee = User.objects.create_user(
            username='staff_lee',
            password='staffpassword123',
            is_staff=True,
        )

        self.alice_open_high = Ticket.objects.create(
            title='Alice open high',
            description='Urgent billing issue',
            priority=Ticket.PRIORITY_HIGH,
            status=Ticket.STATUS_OPEN,
            creator=self.alice,
        )
        self.alice_resolved_low = Ticket.objects.create(
            title='Alice resolved low',
            description='Minor typo fixed',
            priority=Ticket.PRIORITY_LOW,
            status=Ticket.STATUS_RESOLVED,
            creator=self.alice,
        )
        self.bob_open_high = Ticket.objects.create(
            title='Bob open high',
            description='Cannot sign in on mobile',
            priority=Ticket.PRIORITY_HIGH,
            status=Ticket.STATUS_OPEN,
            creator=self.bob,
        )

        self.list_url = reverse('ticket-list-create')

    def detail_url(self, ticket_id):
        return reverse('ticket-detail', kwargs={'pk': ticket_id})

    def test_dashboard_query_counts(self):
        self.client.force_authenticate(user=self.staff)
        with self.assertNumQueries(1):
            self.client.get(reverse('ticket-list-create'))
        with self.assertNumQueries(3):
            self.client.get(reverse('ticket-analytics'))

    def test_unauthenticated_requests_are_denied(self):
        self.assertEqual(
            self.client.get(self.list_url).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                self.list_url,
                {'title': 'Anon', 'description': 'Nope', 'priority': 'Low'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(self.detail_url(self.alice_open_high.id)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                self.detail_url(self.alice_open_high.id),
                {'status': 'Resolved'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(reverse('auth-me')).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_csrf_is_enforced_for_session_mutations(self):
        csrf_client = APIClient(enforce_csrf_checks=True)

        # Login without CSRF cookie/header must fail.
        missing_csrf = csrf_client.post(
            reverse('auth-login'),
            {'username': 'alice', 'password': 'password123'},
            format='json',
        )
        self.assertEqual(missing_csrf.status_code, status.HTTP_403_FORBIDDEN)

        # Fetch CSRF cookie, then send X-CSRFToken header on login and ticket POST.
        csrf_client.get(reverse('auth-csrf'))
        csrf_token = csrf_client.cookies['csrftoken'].value

        login_response = csrf_client.post(
            reverse('auth-login'),
            {'username': 'alice', 'password': 'password123'},
            format='json',
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)

        # Session rotates on login, so read the current CSRF token cookie.
        csrf_token = csrf_client.cookies['csrftoken'].value
        no_header_create = csrf_client.post(
            self.list_url,
            {'title': 'No CSRF', 'description': 'Should fail', 'priority': 'Low'},
            format='json',
        )
        self.assertEqual(no_header_create.status_code, status.HTTP_403_FORBIDDEN)

        with_header_create = csrf_client.post(
            self.list_url,
            {'title': 'With CSRF', 'description': 'Should pass', 'priority': 'Medium'},
            format='json',
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(with_header_create.status_code, status.HTTP_201_CREATED)

    def test_user_create_ticket_forces_open_status_and_logged_in_creator(self):
        self.client.force_authenticate(user=self.alice)
        response = self.client.post(
            self.list_url,
            {
                'title': 'Spoof attempt',
                'description': 'Trying to spoof creator and status',
                'priority': 'High',
                'status': 'Resolved',
                'creator': self.bob.id,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['creator'], self.alice.id)
        self.assertEqual(response.data['creator_username'], 'alice')
        self.assertEqual(response.data['status'], Ticket.STATUS_OPEN)

    def test_user_sees_own_tickets_and_cannot_access_other_users_by_id(self):
        self.client.force_authenticate(user=self.alice)

        list_response = self.client.get(self.list_url)
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        returned_ids = {item['id'] for item in list_response.data}
        self.assertEqual(
            returned_ids,
            {self.alice_open_high.id, self.alice_resolved_low.id},
        )
        self.assertNotIn(self.bob_open_high.id, returned_ids)

        own_detail = self.client.get(self.detail_url(self.alice_open_high.id))
        self.assertEqual(own_detail.status_code, status.HTTP_200_OK)

        guessed_detail = self.client.get(self.detail_url(self.bob_open_high.id))
        self.assertEqual(guessed_detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_regular_user_cannot_change_ticket_status_or_grant_staff_access(self):
        self.client.force_authenticate(user=self.alice)

        own_patch = self.client.patch(
            self.detail_url(self.alice_open_high.id),
            {'status': Ticket.STATUS_RESOLVED},
            format='json',
        )
        self.assertEqual(own_patch.status_code, status.HTTP_403_FORBIDDEN)
        self.alice_open_high.refresh_from_db()
        self.assertEqual(self.alice_open_high.status, Ticket.STATUS_OPEN)

        other_patch = self.client.patch(
            self.detail_url(self.bob_open_high.id),
            {'status': Ticket.STATUS_RESOLVED},
            format='json',
        )
        self.assertEqual(other_patch.status_code, status.HTTP_403_FORBIDDEN)
        self.bob_open_high.refresh_from_db()
        self.assertEqual(self.bob_open_high.status, Ticket.STATUS_OPEN)

        # Attempting to self-promote via /api/auth/me/ is rejected.
        me_patch = self.client.patch(
            reverse('auth-me'),
            {'is_staff': True},
            format='json',
        )
        self.assertEqual(me_patch.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.alice.refresh_from_db()
        self.assertFalse(self.alice.is_staff)

        # Registering with is_staff=True still creates a regular user.
        self.client.force_authenticate(user=None)
        register_response = self.client.post(
            reverse('auth-register'),
            {
                'username': 'mallory',
                'password': 'password123',
                'is_staff': True,
                'is_superuser': True,
            },
            format='json',
        )
        self.assertEqual(register_response.status_code, status.HTTP_201_CREATED)
        self.assertFalse(register_response.data['is_staff'])
        mallory = User.objects.get(username='mallory')
        self.assertFalse(mallory.is_staff)
        self.assertFalse(mallory.is_superuser)

    def test_staff_can_view_and_update_any_ticket_status_only(self):
        self.client.force_authenticate(user=self.staff)

        list_response = self.client.get(self.list_url)
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_response.data), 3)

        bob_detail = self.client.get(self.detail_url(self.bob_open_high.id))
        self.assertEqual(bob_detail.status_code, status.HTTP_200_OK)

        patch_response = self.client.patch(
            self.detail_url(self.bob_open_high.id),
            {
                'status': Ticket.STATUS_IN_PROGRESS,
                'title': 'Staff should not overwrite title',
            },
            format='json',
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)
        self.bob_open_high.refresh_from_db()
        self.assertEqual(self.bob_open_high.status, Ticket.STATUS_IN_PROGRESS)
        self.assertEqual(self.bob_open_high.title, 'Bob open high')

    def test_filters_combine_and_respect_ticket_visibility(self):
        # Regular user filtering Open + High must only see her own matching ticket.
        self.client.force_authenticate(user=self.alice)
        user_filtered = self.client.get(
            f'{self.list_url}?status=Open&priority=High'
        )
        self.assertEqual(user_filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in user_filtered.data],
            [self.alice_open_high.id],
        )

        # Staff filtering Open + High sees both Alice's and Bob's matching tickets.
        self.client.force_authenticate(user=self.staff)
        staff_filtered = self.client.get(
            f'{self.list_url}?status=Open&priority=High'
        )
        self.assertEqual(staff_filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item['id'] for item in staff_filtered.data},
            {self.alice_open_high.id, self.bob_open_high.id},
        )

        # Invalid filter value returns 400.
        invalid_filter = self.client.get(f'{self.list_url}?status=Unknown')
        self.assertEqual(invalid_filter.status_code, status.HTTP_400_BAD_REQUEST)

    def test_seed_demo_command_is_idempotent(self):
        Ticket.objects.all().delete()
        User.objects.all().delete()

        with self.settings(DEBUG=True):
            call_command('seed_demo')
            first_user_count = User.objects.count()
            first_ticket_count = Ticket.objects.count()

            call_command('seed_demo')
            self.assertEqual(User.objects.count(), first_user_count)
            self.assertEqual(Ticket.objects.count(), first_ticket_count)
            self.assertTrue(User.objects.get(username='staff_sam').is_staff)
            self.assertFalse(User.objects.get(username='alice').is_staff)

    def test_ticket_analytics_permissions_filters_and_30_day_series(self):
        analytics_url = reverse('ticket-analytics')
        now = timezone.now()
        five_days_ago = (now - timedelta(days=5)).date().isoformat()

        # Move one Alice ticket to 5 days ago and create an older ticket outside 30 days.
        Ticket.objects.filter(pk=self.alice_resolved_low.pk).update(
            created_at=now - timedelta(days=5)
        )
        old_alice_ticket = Ticket.objects.create(
            title='Old Alice in-progress ticket',
            description='Created 40 days ago',
            priority=Ticket.PRIORITY_MEDIUM,
            status=Ticket.STATUS_IN_PROGRESS,
            creator=self.alice,
        )
        Ticket.objects.filter(pk=old_alice_ticket.pk).update(
            created_at=now - timedelta(days=40)
        )

        # Unauthenticated analytics requests are rejected.
        self.assertEqual(
            self.client.get(analytics_url).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Alice sees counts only for her own 3 tickets (Bob's Open High ticket is excluded),
        # and does not receive the staff-only unassigned metric.
        self.client.force_authenticate(user=self.alice)
        alice_response = self.client.get(analytics_url)
        self.assertEqual(alice_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(alice_response.data.keys()),
            {'summary', 'by_status', 'by_priority', 'open_by_priority', 'daily_created'},
        )
        self.assertEqual(
            alice_response.data['summary'],
            {
                'total': 3,
                'active': 2,
                'open': 1,
                'in_progress': 1,
                'resolved': 1,
            },
        )
        self.assertNotIn('unassigned', alice_response.data['summary'])
        self.assertEqual(
            alice_response.data['open_by_priority'],
            [
                {'priority': 'Low', 'count': 0},
                {'priority': 'Medium', 'count': 0},
                {'priority': 'High', 'count': 1},
            ],
        )
        self.assertEqual(
            alice_response.data['by_status'],
            [
                {'status': 'Open', 'count': 1},
                {'status': 'In Progress', 'count': 1},
                {'status': 'Resolved', 'count': 1},
            ],
        )
        self.assertEqual(
            alice_response.data['by_priority'],
            [
                {'priority': 'Low', 'count': 1},
                {'priority': 'Medium', 'count': 1},
                {'priority': 'High', 'count': 1},
            ],
        )

        # Line chart covers 30 days including zero-ticket days and excludes 40-day-old ticket.
        daily = alice_response.data['daily_created']
        self.assertEqual(len(daily), 30)
        self.assertEqual(sum(point['count'] for point in daily), 2)
        daily_by_date = {point['date']: point['count'] for point in daily}
        self.assertEqual(daily_by_date[five_days_ago], 1)
        self.assertEqual(daily_by_date[now.date().isoformat()], 1)
        self.assertEqual(
            daily_by_date[(now - timedelta(days=10)).date().isoformat()],
            0,
        )

        # Support staff sees counts across both Alice's and Bob's tickets (4 total) + unassigned.
        self.client.force_authenticate(user=self.staff)
        staff_response = self.client.get(analytics_url)
        self.assertEqual(staff_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            staff_response.data['summary'],
            {
                'total': 4,
                'active': 3,
                'open': 2,
                'in_progress': 1,
                'resolved': 1,
                'unassigned': 4,
            },
        )
        self.assertEqual(
            staff_response.data['open_by_priority'],
            [
                {'priority': 'Low', 'count': 0},
                {'priority': 'Medium', 'count': 0},
                {'priority': 'High', 'count': 2},
            ],
        )
        self.assertEqual(
            staff_response.data['by_status'],
            [
                {'status': 'Open', 'count': 2},
                {'status': 'In Progress', 'count': 1},
                {'status': 'Resolved', 'count': 1},
            ],
        )
        self.assertEqual(
            staff_response.data['by_priority'],
            [
                {'priority': 'Low', 'count': 1},
                {'priority': 'Medium', 'count': 1},
                {'priority': 'High', 'count': 2},
            ],
        )

        # Filters affect analytics for both staff and regular users while preserving visibility.
        staff_filtered = self.client.get(f'{analytics_url}?status=Open&priority=High')
        self.assertEqual(staff_filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(
            staff_filtered.data['summary'],
            {
                'total': 2,
                'active': 2,
                'open': 2,
                'in_progress': 0,
                'resolved': 0,
                'unassigned': 2,
            },
        )

        self.client.force_authenticate(user=self.alice)
        alice_filtered = self.client.get(f'{analytics_url}?status=Open&priority=High')
        self.assertEqual(alice_filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(
            alice_filtered.data['summary'],
            {
                'total': 1,
                'active': 1,
                'open': 1,
                'in_progress': 0,
                'resolved': 0,
            },
        )

        invalid_filtered = self.client.get(f'{analytics_url}?status=Invalid')
        self.assertEqual(invalid_filtered.status_code, status.HTTP_400_BAD_REQUEST)

    def test_staff_can_claim_reassign_unassign_and_prevent_claim_overwrite(self):
        claim_url = reverse('ticket-claim', kwargs={'pk': self.alice_open_high.id})
        detail_url = self.detail_url(self.alice_open_high.id)

        # Regular user cannot claim, assign, list staff, or use staff assignment filters.
        self.client.force_authenticate(user=self.alice)
        self.assertEqual(self.client.post(claim_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.patch(
                detail_url, {'assignee': self.staff.id}, format='json'
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(reverse('staff-list')).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(f'{self.list_url}?assignment=me').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Creating a ticket ignores any spoofed assignee field.
        created = self.client.post(
            self.list_url,
            {
                'title': 'New ticket',
                'description': 'Should start unassigned',
                'priority': 'Medium',
                'assignee': self.staff.id,
            },
            format='json',
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(created.data['assignee'])

        # Staff Sam claims the unassigned ticket.
        self.client.force_authenticate(user=self.staff)
        staff_list = self.client.get(reverse('staff-list'))
        self.assertEqual(staff_list.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item['username'] for item in staff_list.data},
            {'staff_sam', 'staff_lee'},
        )

        claim_res = self.client.post(claim_url)
        self.assertEqual(claim_res.status_code, status.HTTP_200_OK)
        self.assertEqual(claim_res.data['assignee'], self.staff.id)
        self.assertEqual(claim_res.data['assignee_username'], 'staff_sam')

        # Staff Lee cannot silently overwrite Staff Sam's claim.
        self.client.force_authenticate(user=self.staff_lee)
        conflict_res = self.client.post(claim_url)
        self.assertEqual(conflict_res.status_code, status.HTTP_409_CONFLICT)
        self.alice_open_high.refresh_from_db()
        self.assertEqual(self.alice_open_high.assignee_id, self.staff.id)

        # Reassigning to a non-staff user is rejected.
        invalid_assign = self.client.patch(
            detail_url, {'assignee': self.bob.id}, format='json'
        )
        self.assertEqual(invalid_assign.status_code, status.HTTP_400_BAD_REQUEST)

        # Staff can reassign to another eligible staff user and unassign.
        reassign_res = self.client.patch(
            detail_url, {'assignee': self.staff_lee.id}, format='json'
        )
        self.assertEqual(reassign_res.status_code, status.HTTP_200_OK)
        self.assertEqual(reassign_res.data['assignee'], self.staff_lee.id)

        # Staff assignment filters: "Assigned to me" vs "Unassigned".
        mine_res = self.client.get(f'{self.list_url}?assignment=me')
        self.assertEqual(
            [item['id'] for item in mine_res.data],
            [self.alice_open_high.id],
        )
        unassigned_res = self.client.get(f'{self.list_url}?assignment=unassigned')
        self.assertNotIn(
            self.alice_open_high.id,
            [item['id'] for item in unassigned_res.data],
        )

        unassign_res = self.client.patch(detail_url, {'assignee': None}, format='json')
        self.assertEqual(unassign_res.status_code, status.HTTP_200_OK)
        self.assertIsNone(unassign_res.data['assignee'])

    def test_activity_timeline_logs_real_changes_skips_noops_and_enforces_visibility(self):
        claim_url = reverse('ticket-claim', kwargs={'pk': self.alice_open_high.id})
        detail_url = self.detail_url(self.alice_open_high.id)
        activity_url = reverse('ticket-activity', kwargs={'pk': self.alice_open_high.id})

        self.client.force_authenticate(user=self.staff)
        self.client.post(claim_url)
        self.client.patch(
            detail_url, {'status': Ticket.STATUS_RESOLVED}, format='json'
        )

        # No-op updates and self re-claim must NOT log extra activity rows.
        self.client.post(claim_url)
        self.client.patch(
            detail_url,
            {'status': Ticket.STATUS_RESOLVED, 'assignee': self.staff.id},
            format='json',
        )

        activities = TicketActivity.objects.filter(ticket=self.alice_open_high)
        self.assertEqual(activities.count(), 2)
        self.assertEqual(
            [
                (a.actor.username, a.field, a.old_value, a.new_value)
                for a in activities
            ],
            [
                ('staff_sam', 'assignee', 'Unassigned', 'staff_sam'),
                ('staff_sam', 'status', 'Open', 'Resolved'),
            ],
        )

        # Alice sees the timeline on her own ticket detail & activity endpoint.
        self.client.force_authenticate(user=self.alice)
        alice_detail = self.client.get(detail_url)
        self.assertEqual(alice_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(len(alice_detail.data['activities']), 2)
        alice_activity = self.client.get(activity_url)
        self.assertEqual(alice_activity.status_code, status.HTTP_200_OK)
        self.assertEqual(len(alice_activity.data), 2)

        # Bob cannot see Alice's ticket or its activity.
        self.client.force_authenticate(user=self.bob)
        self.assertEqual(
            self.client.get(detail_url).status_code, status.HTTP_404_NOT_FOUND
        )
        self.assertEqual(
            self.client.get(activity_url).status_code, status.HTTP_404_NOT_FOUND
        )
