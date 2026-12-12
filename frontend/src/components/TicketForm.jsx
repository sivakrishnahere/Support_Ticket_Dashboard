import { useEffect, useRef, useState } from 'react';

const PRIORITIES = ['Low', 'Medium', 'High'];

export default function TicketForm({ onCreateTicket, onCancel }) {
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [priority, setPriority] = useState('Medium');
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState('');
  const titleInputRef = useRef(null);

  useEffect(() => {
    titleInputRef.current?.focus();
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    setFormError('');
    try {
      await onCreateTicket({ title, description, priority });
      setTitle('');
      setDescription('');
      setPriority('Medium');
    } catch (err) {
      setFormError(err.message || 'Could not create ticket.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="card new-ticket-panel" aria-label="New ticket form">
      <div className="panel-header">
        <h2 className="section-title" style={{ marginBottom: 0 }}>
          New Ticket
        </h2>
        {onCancel && (
          <button type="button" className="btn btn-secondary btn-xs" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>

      {formError && (
        <div className="alert-error" role="alert">
          {formError}
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <div className="form-field">
          <label htmlFor="ticket-title">Title</label>
          <input
            ref={titleInputRef}
            id="ticket-title"
            type="text"
            maxLength={150}
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Cannot export monthly invoice"
          />
        </div>

        <div className="form-field">
          <label htmlFor="ticket-description">Description</label>
          <textarea
            id="ticket-description"
            rows={3}
            required
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe what happened and what you expected..."
          />
        </div>

        <div className="form-field">
          <label htmlFor="ticket-priority">Priority</label>
          <select
            id="ticket-priority"
            value={priority}
            onChange={(e) => setPriority(e.target.value)}
          >
            {PRIORITIES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>

        <div className="form-actions">
          {onCancel && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={onCancel}
              disabled={submitting}
            >
              Cancel
            </button>
          )}
          <button className="btn btn-primary" type="submit" disabled={submitting}>
            {submitting ? 'Submitting...' : 'Submit Ticket'}
          </button>
        </div>
      </form>
    </section>
  );
}
