import os
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from tickets.models import Ticket, TicketActivity

User = get_user_model()


class Command(BaseCommand):
    help = 'Creates local demo user/staff accounts and sample support tickets.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Allow seeding even when DJANGO_DEBUG is False.',
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and not options['force']:
            raise CommandError(
                'Refusing to seed demo accounts when DEBUG is False. '
                'Pass --force if you really want to run this.'
            )

        user_password = os.getenv('DEMO_USER_PASSWORD', 'demo1234')
        staff_password = os.getenv('DEMO_STAFF_PASSWORD', 'staff1234')

        alice = self._ensure_user('alice', user_password, is_staff=False)
        bob = self._ensure_user('bob', user_password, is_staff=False)
        staff_sam = self._ensure_user('staff_sam', staff_password, is_staff=True)
        staff_lee = self._ensure_user('staff_lee', staff_password, is_staff=True)

        sample_tickets = [
            {
                'title': 'Cannot download April PDF invoice',
                'description': 'Clicking Download PDF on the billing page returns a 500 error.',
                'priority': Ticket.PRIORITY_HIGH,
                'status': Ticket.STATUS_OPEN,
                'creator': alice,
                'assignee': None,
            },
            {
                'title': 'Update team notification email',
                'description': 'Please change our workspace alert email to ops@example.com.',
                'priority': Ticket.PRIORITY_LOW,
                'status': Ticket.STATUS_IN_PROGRESS,
                'creator': alice,
                'assignee': staff_sam,
            },
            {
                'title': 'Password reset link expired immediately',
                'description': 'Requested a reset twice and both links said invalid token.',
                'priority': Ticket.PRIORITY_HIGH,
                'status': Ticket.STATUS_RESOLVED,
                'creator': bob,
                'assignee': staff_lee,
            },
            {
                'title': 'Dashboard chart dates show UTC',
                'description': 'Would like usage timestamps displayed in local browser time.',
                'priority': Ticket.PRIORITY_MEDIUM,
                'status': Ticket.STATUS_OPEN,
                'creator': bob,
                'assignee': None,
            },
        ]

        created_count = 0
        for item in sample_tickets:
            ticket, created = Ticket.objects.get_or_create(
                title=item['title'],
                creator=item['creator'],
                defaults={
                    'description': item['description'],
                    'priority': item['priority'],
                    'status': item['status'],
                    'assignee': item['assignee'],
                },
            )
            if created:
                created_count += 1
                if item['assignee'] is not None:
                    TicketActivity.objects.create(
                        ticket=ticket,
                        actor=item['assignee'],
                        field=TicketActivity.FIELD_ASSIGNEE,
                        old_value='Unassigned',
                        new_value=item['assignee'].username,
                    )
                if item['status'] != Ticket.STATUS_OPEN and item['assignee'] is not None:
                    TicketActivity.objects.create(
                        ticket=ticket,
                        actor=item['assignee'],
                        field=TicketActivity.FIELD_STATUS,
                        old_value=Ticket.STATUS_OPEN,
                        new_value=item['status'],
                    )

        self.stdout.write(
            self.style.SUCCESS(
                'Demo accounts ready (alice, bob, staff_sam, staff_lee). '
                f'Created {created_count} new sample ticket(s).'
            )
        )

    def _ensure_user(self, username, password, is_staff):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={'is_staff': is_staff, 'is_superuser': False},
        )
        if created:
            user.set_password(password)
            user.save()
        elif user.is_staff != is_staff:
            user.is_staff = is_staff
            user.save(update_fields=['is_staff'])
        return user
