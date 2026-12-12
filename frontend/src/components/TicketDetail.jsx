import { useEffect, useRef } from 'react';

const STATUSES = ['Open', 'In Progress', 'Resolved'];

function formatDate(isoString) {
  return new Date(isoString).toLocaleString();
}

function slugifyClass(value) {
  return value.toLowerCase().replace(/\s+/g, '-');
}

function formatActivityText(entry) {
  const label = entry.field === 'status' ? 'Status' : 'Assignee';
  return `${label}: ${entry.old_value} → ${entry.new_value}`;
}

export default function TicketDetail({
  isOpen,
  ticket,
  loading,
  error,
  isStaff,
  staffUsers,
  updating,
  onClose,
  onClaim,
  onUpdate,
  onRetry,
}) {
  const panelRef = useRef(null);
  const closeBtnRef = useRef(null);

  useEffect(() => {
    if (!isOpen) return;

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    closeBtnRef.current?.focus();

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        event.preventDefault();
        onClose();
        return;
      }

      if (event.key === 'Tab' && panelRef.current) {
        const focusable = Array.from(
          panelRef.current.querySelectorAll(
            'button:not(:disabled), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])'
          )
        );
        if (focusable.length === 0) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];

        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    }

    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) {
    return null;
  }

  return (
    <div
      className="drawer-backdrop"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <aside
        ref={panelRef}
        className="drawer-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="drawer-ticket-title"
      >
        <div className="drawer-header">
          <div>
            <h2 id="drawer-ticket-title" className="drawer-title">
              {ticket ? `#${ticket.id} ${ticket.title}` : 'Ticket Details'}
            </h2>
            {ticket && (
              <p className="page-subtitle" style={{ marginTop: '0.2rem' }}>
                Created by {ticket.creator_username}
              </p>
            )}
          </div>

          <button
            ref={closeBtnRef}
            type="button"
            className="btn btn-secondary btn-xs"
            onClick={onClose}
            aria-label="Close ticket details"
          >
            Close
          </button>
        </div>

        <div className="drawer-body">
          {loading ? (
            <div className="state-box">Loading ticket details...</div>
          ) : error ? (
            <div className="alert-error" role="alert" style={{ marginBottom: 0 }}>
              <p style={{ margin: '0 0 0.6rem' }}>{error}</p>
              <button type="button" className="btn btn-secondary" onClick={onRetry}>
                Retry
              </button>
            </div>
          ) : !ticket ? null : (
            <>
              <div className="drawer-badges">
                <span className={`badge badge-status-${slugifyClass(ticket.status)}`}>
                  Status: {ticket.status}
                </span>
                <span className={`badge badge-priority-${slugifyClass(ticket.priority)}`}>
                  Priority: {ticket.priority}
                </span>
              </div>

              <p className="detail-description">{ticket.description}</p>

              <dl className="detail-meta-grid">
                <div>
                  <dt>Creator</dt>
                  <dd>{ticket.creator_username}</dd>
                </div>
                <div>
                  <dt>Assignee</dt>
                  <dd>{ticket.assignee_username || 'Unassigned'}</dd>
                </div>
                <div>
                  <dt>Created</dt>
                  <dd>{formatDate(ticket.created_at)}</dd>
                </div>
                <div>
                  <dt>Last Updated</dt>
                  <dd>{formatDate(ticket.updated_at)}</dd>
                </div>
              </dl>

              {isStaff && (
                <div className="detail-staff-controls">
                  <div className="form-field" style={{ marginBottom: 0, flex: '1 1 140px' }}>
                    <label htmlFor="detail-status">Status</label>
                    <select
                      id="detail-status"
                      value={ticket.status}
                      disabled={updating}
                      onChange={(e) => onUpdate(ticket.id, { status: e.target.value })}
                    >
                      {STATUSES.map((statusOption) => (
                        <option key={statusOption} value={statusOption}>
                          {statusOption}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="form-field" style={{ marginBottom: 0, flex: '1 1 140px' }}>
                    <label htmlFor="detail-assignee">Assignee</label>
                    <select
                      id="detail-assignee"
                      value={ticket.assignee ?? ''}
                      disabled={updating}
                      onChange={(e) =>
                        onUpdate(ticket.id, {
                          assignee: e.target.value ? Number(e.target.value) : null,
                        })
                      }
                    >
                      <option value="">Unassigned</option>
                      {staffUsers.map((staff) => (
                        <option key={staff.id} value={staff.id}>
                          {staff.username}
                        </option>
                      ))}
                    </select>
                  </div>

                  {ticket.assignee === null && (
                    <button
                      type="button"
                      className="btn btn-primary"
                      disabled={updating}
                      onClick={() => onClaim(ticket.id)}
                    >
                      Claim Ticket
                    </button>
                  )}
                </div>
              )}

              <section aria-label="Activity timeline">
                <h3 className="section-title" style={{ marginBottom: '0.75rem' }}>
                  Activity Timeline
                </h3>
                {!ticket.activities || ticket.activities.length === 0 ? (
                  <div className="state-box">No status or assignment changes yet.</div>
                ) : (
                  <ol className="timeline-list">
                    {ticket.activities.map((entry) => (
                      <li key={entry.id} className="timeline-item">
                        <div className="timeline-change">{formatActivityText(entry)}</div>
                        <div className="timeline-meta">
                          By <strong>{entry.actor_username}</strong> ·{' '}
                          {formatDate(entry.created_at)}
                        </div>
                      </li>
                    ))}
                  </ol>
                )}
              </section>
            </>
          )}
        </div>
      </aside>
    </div>
  );
}
