from django.contrib import admin
from .models import Ticket, TicketActivity


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'title',
        'priority',
        'status',
        'creator',
        'assignee',
        'created_at',
    )
    list_filter = ('status', 'priority', 'assignee')
    search_fields = ('title', 'description', 'creator__username', 'assignee__username')


@admin.register(TicketActivity)
class TicketActivityAdmin(admin.ModelAdmin):
    list_display = ('id', 'ticket', 'actor', 'field', 'old_value', 'new_value', 'created_at')
    list_filter = ('field',)
    search_fields = ('ticket__title', 'actor__username')
