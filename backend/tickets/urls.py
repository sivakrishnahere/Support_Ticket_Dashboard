from django.urls import path
from .views import (
    CsrfCookieView,
    CurrentUserView,
    LoginView,
    LogoutView,
    RegisterView,
    StaffListView,
    TicketActivityListView,
    TicketAnalyticsView,
    TicketClaimView,
    TicketDetailView,
    TicketListCreateView,
)

urlpatterns = [
    path('auth/csrf/', CsrfCookieView.as_view(), name='auth-csrf'),
    path('auth/login/', LoginView.as_view(), name='auth-login'),
    path('auth/register/', RegisterView.as_view(), name='auth-register'),
    path('auth/logout/', LogoutView.as_view(), name='auth-logout'),
    path('auth/me/', CurrentUserView.as_view(), name='auth-me'),
    path('staff/', StaffListView.as_view(), name='staff-list'),
    path('tickets/', TicketListCreateView.as_view(), name='ticket-list-create'),
    path('tickets/analytics/', TicketAnalyticsView.as_view(), name='ticket-analytics'),
    path('tickets/<int:pk>/', TicketDetailView.as_view(), name='ticket-detail'),
    path('tickets/<int:pk>/claim/', TicketClaimView.as_view(), name='ticket-claim'),
    path(
        'tickets/<int:pk>/activity/',
        TicketActivityListView.as_view(),
        name='ticket-activity',
    ),
]
