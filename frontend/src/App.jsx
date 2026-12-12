import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import {
  claimTicket,
  createTicket,
  ensureCsrfCookie,
  fetchStaffUsers,
  fetchTicketAnalytics,
  fetchTicketDetail,
  fetchTickets,
  getCurrentUser,
  loginUser,
  logoutUser,
  registerUser,
  updateTicket,
} from './api';
import AuthForm from './components/AuthForm';
import TicketDetail from './components/TicketDetail';
import TicketForm from './components/TicketForm';
import TicketList from './components/TicketList';

const TicketAnalytics = lazy(() => import('./components/TicketAnalytics'));

const STATUS_OPTIONS = ['Open', 'In Progress', 'Resolved'];
const PRIORITY_OPTIONS = ['Low', 'Medium', 'High'];
const EMPTY_FILTERS = { status: '', priority: '', assignment: '' };

export default function App() {
  const [user, setUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(true);
  const [staffUsers, setStaffUsers] = useState([]);

  const [tickets, setTickets] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [loadingAnalytics, setLoadingAnalytics] = useState(false);
  const [analyticsError, setAnalyticsError] = useState('');

  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [loadingTickets, setLoadingTickets] = useState(false);
  const [ticketError, setTicketError] = useState('');
  const [actionError, setActionError] = useState('');
  const [updatingId, setUpdatingId] = useState(null);

  const [showNewTicket, setShowNewTicket] = useState(false);

  const [selectedTicketId, setSelectedTicketId] = useState(null);
  const [ticketDetail, setTicketDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [detailError, setDetailError] = useState('');
  const drawerTriggerRef = useRef(null);

  useEffect(() => {
    let active = true;
    async function initAuth() {
      try {
        await ensureCsrfCookie();
        const me = await getCurrentUser();
        if (active) {
          setUser(me);
        }
      } catch {
        if (active) {
          setUser(null);
        }
      } finally {
        if (active) {
          setAuthChecking(false);
        }
      }
    }
    initAuth();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!user?.is_staff) {
      setStaffUsers([]);
      return;
    }
    let active = true;
    fetchStaffUsers()
      .then((list) => {
        if (active) {
          setStaffUsers(list);
        }
      })
      .catch(() => {
        if (active) {
          setStaffUsers([]);
        }
      });
    return () => {
      active = false;
    };
  }, [user]);

  const loadAnalytics = useCallback(async () => {
    if (!user) return;
    setLoadingAnalytics(true);
    setAnalyticsError('');
    try {
      const data = await fetchTicketAnalytics(filters);
      setAnalytics(data);
    } catch (err) {
      setAnalyticsError(err.message || 'Could not load ticket analytics.');
    } finally {
      setLoadingAnalytics(false);
    }
  }, [user, filters]);

  const loadTickets = useCallback(async () => {
    if (!user) return;
    setLoadingTickets(true);
    setTicketError('');
    try {
      const data = await fetchTickets(filters);
      setTickets(data);
    } catch (err) {
      setTicketError(err.message || 'Could not load tickets.');
    } finally {
      setLoadingTickets(false);
    }
  }, [user, filters]);

  const loadTicketDetail = useCallback(
    async (ticketId) => {
      if (!user || !ticketId) return;
      setLoadingDetail(true);
      setDetailError('');
      try {
        const data = await fetchTicketDetail(ticketId);
        setTicketDetail(data);
      } catch (err) {
        setDetailError(err.message || 'Could not load ticket details.');
      } finally {
        setLoadingDetail(false);
      }
    },
    [user]
  );

  useEffect(() => {
    if (user) {
      loadAnalytics();
      loadTickets();
    } else {
      setAnalytics(null);
      setTickets([]);
      setSelectedTicketId(null);
      setTicketDetail(null);
    }
  }, [user, loadAnalytics, loadTickets]);

  useEffect(() => {
    if (user && selectedTicketId) {
      loadTicketDetail(selectedTicketId);
    } else {
      setTicketDetail(null);
      setDetailError('');
    }
  }, [user, selectedTicketId, loadTicketDetail]);

  async function handleLogin(username, password) {
    const loggedInUser = await loginUser(username, password);
    setFilters(EMPTY_FILTERS);
    setSelectedTicketId(null);
    setShowNewTicket(false);
    setUser(loggedInUser);
    setActionError('');
  }

  async function handleRegister(username, password) {
    const createdUser = await registerUser(username, password);
    setFilters(EMPTY_FILTERS);
    setSelectedTicketId(null);
    setShowNewTicket(false);
    setUser(createdUser);
    setActionError('');
  }

  async function handleLogout() {
    setActionError('');
    try {
      await logoutUser();
      setUser(null);
      setTickets([]);
      setAnalytics(null);
      setSelectedTicketId(null);
      setTicketDetail(null);
      setShowNewTicket(false);
      setFilters(EMPTY_FILTERS);
    } catch (err) {
      setActionError(err.message || 'Could not log out.');
    }
  }

  async function handleCreateTicket(payload) {
    setActionError('');
    await createTicket(payload);
    setShowNewTicket(false);
    if (filters.status || filters.priority || filters.assignment) {
      setFilters(EMPTY_FILTERS);
    } else {
      await Promise.all([loadAnalytics(), loadTickets()]);
    }
  }

  async function handleUpdateTicket(ticketId, payload) {
    setUpdatingId(ticketId);
    setActionError('');
    try {
      const updated = await updateTicket(ticketId, payload);
      if (selectedTicketId === ticketId) {
        setTicketDetail(updated);
      }
      await Promise.all([loadAnalytics(), loadTickets()]);
    } catch (err) {
      setActionError(err.message || 'Could not update ticket.');
    } finally {
      setUpdatingId(null);
    }
  }

  async function handleClaimTicket(ticketId) {
    setUpdatingId(ticketId);
    setActionError('');
    try {
      const updated = await claimTicket(ticketId);
      if (selectedTicketId === ticketId) {
        setTicketDetail(updated);
      }
      await Promise.all([loadAnalytics(), loadTickets()]);
    } catch (err) {
      setActionError(err.message || 'Could not claim ticket.');
      await Promise.all([
        loadAnalytics(),
        loadTickets(),
        selectedTicketId === ticketId ? loadTicketDetail(ticketId) : Promise.resolve(),
      ]);
    } finally {
      setUpdatingId(null);
    }
  }

  function handleFilterChange(field, value) {
    setFilters((prev) => ({ ...prev, [field]: value }));
  }

  function handleSelectOpenPriority(priority) {
    setFilters((prev) => ({
      ...prev,
      status: 'Open',
      priority,
    }));
  }

  function handleOpenDrawer(ticketId, triggerElement) {
    drawerTriggerRef.current = triggerElement || null;
    setSelectedTicketId(ticketId);
  }

  const handleCloseDrawer = useCallback(() => {
    setSelectedTicketId(null);
    const trigger = drawerTriggerRef.current;
    if (trigger && typeof trigger.focus === 'function') {
      requestAnimationFrame(() => {
        if (document.contains(trigger)) {
          trigger.focus();
        }
      });
    }
  }, []);

  const hasActiveFilters = Boolean(
    filters.status || filters.priority || filters.assignment
  );

  if (authChecking) {
    return (
      <div className="auth-page">
        <div className="auth-wrapper">
          <div className="card">
            <div className="state-box">Checking session...</div>
          </div>
        </div>
      </div>
    );
  }

  if (!user) {
    return <AuthForm onLogin={handleLogin} onRegister={handleRegister} />;
  }

  const pageTitle = user.is_staff ? 'Support Queue' : 'My Tickets';
  const pageSubtitle = user.is_staff
    ? 'Review customer tickets, claim unassigned work, and track resolution.'
    : 'Create requests and track status updates on your tickets.';

  return (
    <div className="app-layout">
      <aside className="sidebar" aria-label="Workspace navigation">
        <div>
          <div className="sidebar-brand">
            <span className="brand-mark" aria-hidden="true">
              ST
            </span>
            <span className="brand-name">Support Ticket</span>
          </div>

          <p className="sidebar-section-label">Workspace</p>
          <nav className="sidebar-nav">
            {user.is_staff ? (
              <>
                <button
                  type="button"
                  className={`nav-item ${
                    !showNewTicket && !filters.assignment ? 'nav-item-active' : ''
                  }`}
                  onClick={() => {
                    setShowNewTicket(false);
                    setFilters((prev) => ({ ...prev, assignment: '' }));
                  }}
                >
                  Support Queue
                </button>
                <button
                  type="button"
                  className={`nav-item ${
                    !showNewTicket && filters.assignment === 'me' ? 'nav-item-active' : ''
                  }`}
                  onClick={() => {
                    setShowNewTicket(false);
                    setFilters((prev) => ({ ...prev, assignment: 'me' }));
                  }}
                >
                  Assigned to Me
                </button>
                <button
                  type="button"
                  className={`nav-item ${
                    !showNewTicket && filters.assignment === 'unassigned'
                      ? 'nav-item-active'
                      : ''
                  }`}
                  onClick={() => {
                    setShowNewTicket(false);
                    setFilters((prev) => ({ ...prev, assignment: 'unassigned' }));
                  }}
                >
                  Unassigned
                </button>
              </>
            ) : (
              <>
                <button
                  type="button"
                  className={`nav-item ${!showNewTicket ? 'nav-item-active' : ''}`}
                  onClick={() => setShowNewTicket(false)}
                >
                  My Tickets
                </button>
                <button
                  type="button"
                  className={`nav-item ${showNewTicket ? 'nav-item-active' : ''}`}
                  onClick={() => setShowNewTicket(true)}
                >
                  New Ticket
                </button>
              </>
            )}
          </nav>
        </div>

        <div className="sidebar-footer">
          <div className="sidebar-user">
            <span className="sidebar-username">{user.username}</span>
            <span className={`role-tag ${user.is_staff ? 'role-staff' : 'role-user'}`}>
              {user.is_staff ? 'Staff' : 'User'}
            </span>
          </div>
          <button
            type="button"
            className="btn btn-sidebar-logout"
            onClick={handleLogout}
          >
            Log Out
          </button>
        </div>
      </aside>

      <main className="main-content">
        <header className="page-header">
          <div>
            <h1 className="page-title">{pageTitle}</h1>
            <p className="page-subtitle">{pageSubtitle}</p>
          </div>

          <button
            type="button"
            className={`btn ${user.is_staff ? 'btn-secondary' : 'btn-primary'}`}
            onClick={() => setShowNewTicket((prev) => !prev)}
          >
            {showNewTicket ? 'Close Form' : 'New Ticket'}
          </button>
        </header>

        {actionError && (
          <div className="alert-error" role="alert">
            {actionError}
          </div>
        )}

        {showNewTicket && (
          <TicketForm
            onCreateTicket={handleCreateTicket}
            onCancel={() => setShowNewTicket(false)}
          />
        )}

        <Suspense fallback={<div role="status">Loading charts...</div>}>
          <TicketAnalytics
            analytics={analytics}
            loading={loadingAnalytics}
            error={analyticsError}
            isStaff={user.is_staff}
            activeFilters={filters}
            hasActiveFilters={hasActiveFilters}
            onSelectOpenPriority={handleSelectOpenPriority}
            onClearFilters={() => setFilters(EMPTY_FILTERS)}
            onRetry={loadAnalytics}
          />
        </Suspense>

        <section className="card" aria-label="Ticket list">
          <div className="tickets-header">
            <h2 className="section-title">
              Tickets {!loadingTickets && !ticketError ? `(${tickets.length})` : ''}
            </h2>

            <div className="filter-bar">
              <label className="filter-group" htmlFor="filter-status">
                Status
                <select
                  id="filter-status"
                  value={filters.status}
                  onChange={(e) => handleFilterChange('status', e.target.value)}
                >
                  <option value="">All</option>
                  {STATUS_OPTIONS.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              </label>

              <label className="filter-group" htmlFor="filter-priority">
                Priority
                <select
                  id="filter-priority"
                  value={filters.priority}
                  onChange={(e) => handleFilterChange('priority', e.target.value)}
                >
                  <option value="">All</option>
                  {PRIORITY_OPTIONS.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              </label>

              {user.is_staff && (
                <label className="filter-group" htmlFor="filter-assignment">
                  Assignment
                  <select
                    id="filter-assignment"
                    value={filters.assignment}
                    onChange={(e) => handleFilterChange('assignment', e.target.value)}
                  >
                    <option value="">All</option>
                    <option value="me">Assigned to me</option>
                    <option value="unassigned">Unassigned</option>
                  </select>
                </label>
              )}

              {hasActiveFilters && (
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setFilters(EMPTY_FILTERS)}
                >
                  Clear filters
                </button>
              )}
            </div>
          </div>

          <TicketList
            tickets={tickets}
            loading={loadingTickets}
            error={ticketError}
            isStaff={user.is_staff}
            staffUsers={staffUsers}
            selectedTicketId={selectedTicketId}
            hasActiveFilters={hasActiveFilters}
            updatingId={updatingId}
            onSelectTicket={handleOpenDrawer}
            onClaimTicket={handleClaimTicket}
            onUpdateTicket={handleUpdateTicket}
            onClearFilters={() => setFilters(EMPTY_FILTERS)}
            onNewTicket={() => setShowNewTicket(true)}
            onRetry={loadTickets}
          />
        </section>

        <TicketDetail
          isOpen={Boolean(selectedTicketId)}
          ticket={ticketDetail}
          loading={loadingDetail}
          error={detailError}
          isStaff={user.is_staff}
          staffUsers={staffUsers}
          updating={updatingId === selectedTicketId}
          onClose={handleCloseDrawer}
          onClaim={handleClaimTicket}
          onUpdate={handleUpdateTicket}
          onRetry={() => loadTicketDetail(selectedTicketId)}
        />
      </main>
    </div>
  );
}
