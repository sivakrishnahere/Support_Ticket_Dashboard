const STATUSES = ['Open', 'In Progress', 'Resolved'];

function formatDate(isoString) {
  return new Date(isoString).toLocaleString();
}

function slugifyClass(value) {
  return value.toLowerCase().replace(/\s+/g, '-');
}

export default function TicketList({
  tickets,
  loading,
  error,
  isStaff,
  staffUsers,
  selectedTicketId,
  hasActiveFilters,
  updatingId,
  onSelectTicket,
  onClaimTicket,
  onUpdateTicket,
  onClearFilters,
  onNewTicket,
  onRetry,
}) {
  if (loading) {
    return <div className="state-box">Loading tickets...</div>;
  }

  if (error) {
    return (
      <div className="alert-error" role="alert" style={{ marginBottom: 0 }}>
        <p style={{ margin: '0 0 0.6rem' }}>{error}</p>
        <button type="button" className="btn btn-secondary" onClick={onRetry}>
          Retry
        </button>
      </div>
    );
  }

  if (tickets.length === 0) {
    return (
      <div className="state-box">
        {hasActiveFilters ? (
          <>
            <p>No tickets match these filters</p>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={onClearFilters}
            >
              Clear filters
            </button>
          </>
        ) : (
          <>
            <p>No tickets yet.</p>
            {!isStaff && onNewTicket && (
              <button type="button" className="btn btn-primary" onClick={onNewTicket}>
                New Ticket
              </button>
            )}
          </>
        )}
      </div>
    );
  }

  return (
    <div className="table-scroll">
      <table className="ticket-table">
        <thead>
          <tr>
            <th>Ticket</th>
            <th>Priority</th>
            <th>Status</th>
            <th>Creator</th>
            <th>Assignee</th>
            <th>Updated</th>
            <th>Details</th>
          </tr>
        </thead>
        <tbody>
          {tickets.map((ticket) => {
            const busy = updatingId === ticket.id;
            const isSelected = selectedTicketId === ticket.id;
            return (
              <tr key={ticket.id} className={isSelected ? 'row-selected' : ''}>
                <td data-label="Ticket">
                  <button
                    type="button"
                    className="link-button"
                    onClick={(e) => onSelectTicket(ticket.id, e.currentTarget)}
                  >
                    #{ticket.id} {ticket.title}
                  </button>
                </td>
                <td data-label="Priority">
                  <span
                    className={`badge badge-priority-${slugifyClass(ticket.priority)}`}
                  >
                    {ticket.priority}
                  </span>
                </td>
                <td data-label="Status">
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                    <span
                      className={`badge badge-status-${slugifyClass(ticket.status)}`}
                    >
                      {ticket.status}
                    </span>
                    {isStaff && (
                      <select
                        aria-label={`Status for ticket ${ticket.id}`}
                        className="table-select"
                        value={ticket.status}
                        disabled={busy}
                        onChange={(e) =>
                          onUpdateTicket(ticket.id, { status: e.target.value })
                        }
                      >
                        {STATUSES.map((statusOption) => (
                          <option key={statusOption} value={statusOption}>
                            {statusOption}
                          </option>
                        ))}
                      </select>
                    )}
                  </div>
                </td>
                <td data-label="Creator">{ticket.creator_username}</td>
                <td data-label="Assignee">
                  {isStaff ? (
                    <div className="assignee-cell">
                      <select
                        aria-label={`Assignee for ticket ${ticket.id}`}
                        className="table-select"
                        value={ticket.assignee ?? ''}
                        disabled={busy}
                        onChange={(e) =>
                          onUpdateTicket(ticket.id, {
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
                      {ticket.assignee === null && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-xs"
                          disabled={busy}
                          onClick={() => onClaimTicket(ticket.id)}
                        >
                          Claim
                        </button>
                      )}
                    </div>
                  ) : (
                    <span className={ticket.assignee_username ? '' : 'muted-text'}>
                      {ticket.assignee_username || 'Unassigned'}
                    </span>
                  )}
                </td>
                <td data-label="Updated" className="nowrap-cell muted-text">
                  {formatDate(ticket.updated_at)}
                </td>
                <td data-label="Details">
                  <button
                    type="button"
                    className="btn btn-secondary btn-xs"
                    onClick={(e) => onSelectTicket(ticket.id, e.currentTarget)}
                  >
                    View
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
