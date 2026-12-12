import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

const STATUS_COLORS = {
  Open: '#2563EB',
  'In Progress': '#D97706',
  Resolved: '#059669',
};

const PRIORITY_COLORS = {
  Low: '#94A3B8',
  Medium: '#475569',
  High: '#DC2626',
};

function formatShortDate(isoDate) {
  const [, month, day] = isoDate.split('-');
  return `${month}/${day}`;
}

export default function TicketAnalytics({
  analytics,
  loading,
  error,
  isStaff,
  activeFilters,
  hasActiveFilters,
  onSelectOpenPriority,
  onClearFilters,
  onRetry,
}) {
  if (loading && !analytics) {
    return (
      <section className="analytics-section card" aria-label="Ticket analytics">
        <div className="state-box">Loading ticket analytics...</div>
      </section>
    );
  }

  if (error) {
    return (
      <section className="analytics-section card" aria-label="Ticket analytics">
        <div className="alert-error" role="alert" style={{ marginBottom: 0 }}>
          <p style={{ margin: '0 0 0.6rem' }}>{error}</p>
          <button type="button" className="btn btn-secondary" onClick={onRetry}>
            Retry
          </button>
        </div>
      </section>
    );
  }

  if (!analytics) {
    return null;
  }

  const {
    summary,
    by_status: byStatus,
    by_priority: byPriority,
    open_by_priority: openByPriority,
    daily_created: dailyCreated,
  } = analytics;

  const isEmpty = summary.total === 0;
  const hasUnassignedCard = isStaff && typeof summary.unassigned === 'number';

  return (
    <section className="analytics-section" aria-label="Ticket analytics">
      <div className="summary-header">
        <h2 className="section-title">Overview</h2>
        <span className="scope-pill">
          {isStaff ? 'Scope: All customer tickets' : 'Scope: Your tickets only'}
          {hasActiveFilters ? ' (Filtered)' : ''}
        </span>
      </div>

      <div className={`kpi-grid ${hasUnassignedCard ? 'kpi-grid-four' : 'kpi-grid-three'}`}>
        <div className="card kpi-card">
          <span className="kpi-label">Open</span>
          <strong className="kpi-value" style={{ color: '#1D4ED8' }}>
            {summary.open}
          </strong>
        </div>

        <div className="card kpi-card">
          <span className="kpi-label">In Progress</span>
          <strong className="kpi-value" style={{ color: '#B45309' }}>
            {summary.in_progress}
          </strong>
        </div>

        <div className="card kpi-card">
          <span className="kpi-label">Resolved</span>
          <strong className="kpi-value" style={{ color: '#047857' }}>
            {summary.resolved}
          </strong>
        </div>

        {hasUnassignedCard && (
          <div className="card kpi-card">
            <span className="kpi-label">Unassigned</span>
            <strong className="kpi-value" style={{ color: '#4F46E5' }}>
              {summary.unassigned}
            </strong>
          </div>
        )}
      </div>

      {isEmpty ? (
        <div className="card">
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
              <p style={{ marginBottom: 0 }}>
                No tickets yet. Create a ticket to view analytics.
              </p>
            )}
          </div>
        </div>
      ) : (
        <>
          <div className="charts-grid">
            <div className="card chart-card">
              <div className="chart-header">
                <h3 className="chart-title" style={{ marginBottom: 0 }}>
                  Open Tickets by Priority
                </h3>
                <span className="chart-hint">Click a bar to filter Open tickets</span>
              </div>
              <div className="chart-container">
                <ResponsiveContainer width="100%" height={205}>
                  <BarChart
                    data={openByPriority}
                    margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="priority" tick={{ fontSize: 12, fill: '#475569' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#475569' }} />
                    <Tooltip />
                    <Bar
                      dataKey="count"
                      name="Open Tickets"
                      radius={[4, 4, 0, 0]}
                      cursor="pointer"
                      isAnimationActive={false}
                      onClick={(barData) => {
                        if (barData?.priority) {
                          onSelectOpenPriority(barData.priority);
                        }
                      }}
                    >
                      {openByPriority.map((entry) => {
                        const isSelected =
                          activeFilters.status === 'Open' &&
                          activeFilters.priority === entry.priority;
                        return (
                          <Cell
                            key={entry.priority}
                            fill={PRIORITY_COLORS[entry.priority] || '#475569'}
                            stroke={isSelected ? '#0F172A' : 'none'}
                            strokeWidth={isSelected ? 2 : 0}
                          />
                        );
                      })}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card chart-card">
              <h3 className="chart-title">Tickets by Status</h3>
              <div className="chart-container">
                <ResponsiveContainer width="100%" height={205}>
                  <BarChart
                    data={byStatus}
                    margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="status" tick={{ fontSize: 12, fill: '#475569' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#475569' }} />
                    <Tooltip />
                    <Bar
                      dataKey="count"
                      name="Tickets"
                      radius={[4, 4, 0, 0]}
                      isAnimationActive={false}
                    >
                      {byStatus.map((entry) => (
                        <Cell
                          key={entry.status}
                          fill={STATUS_COLORS[entry.status] || '#2563EB'}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="charts-grid" style={{ marginTop: '0.75rem' }}>
            <div className="card chart-card">
              <h3 className="chart-title">Tickets by Priority</h3>
              <div className="chart-container">
                <ResponsiveContainer width="100%" height={205}>
                  <BarChart
                    data={byPriority}
                    margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="priority" tick={{ fontSize: 12, fill: '#475569' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#475569' }} />
                    <Tooltip />
                    <Bar
                      dataKey="count"
                      name="Tickets"
                      radius={[4, 4, 0, 0]}
                      isAnimationActive={false}
                    >
                      {byPriority.map((entry) => (
                        <Cell
                          key={entry.priority}
                          fill={PRIORITY_COLORS[entry.priority] || '#475569'}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card chart-card">
              <h3 className="chart-title">Tickets Created Per Day (Last 30 Days)</h3>
              <div className="chart-container">
                <ResponsiveContainer width="100%" height={205}>
                  <LineChart
                    data={dailyCreated}
                    margin={{ top: 8, right: 16, left: -16, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis
                      dataKey="date"
                      tickFormatter={formatShortDate}
                      minTickGap={24}
                      tick={{ fontSize: 12, fill: '#475569' }}
                    />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#475569' }} />
                    <Tooltip labelFormatter={(label) => `Date: ${label}`} />
                    <Line
                      type="monotone"
                      dataKey="count"
                      name="Created"
                      stroke="#4F46E5"
                      strokeWidth={2}
                      dot={{ r: 2 }}
                      activeDot={{ r: 4 }}
                      isAnimationActive={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
