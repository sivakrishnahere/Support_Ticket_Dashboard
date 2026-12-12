function getCookie(name) {
  const prefix = `${name}=`;
  const parts = document.cookie ? document.cookie.split(';') : [];
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return '';
}

function extractErrorMessage(data, fallback) {
  if (!data || typeof data !== 'object') {
    return fallback;
  }
  if (typeof data.detail === 'string') {
    return data.detail;
  }
  for (const [field, messages] of Object.entries(data)) {
    if (Array.isArray(messages) && messages.length > 0) {
      return `${field}: ${messages[0]}`;
    }
    if (typeof messages === 'string') {
      return `${field}: ${messages}`;
    }
  }
  return fallback;
}

function buildFilterQuery(filters = {}) {
  const params = new URLSearchParams();
  if (filters.status) {
    params.set('status', filters.status);
  }
  if (filters.priority) {
    params.set('priority', filters.priority);
  }
  if (filters.assignment) {
    params.set('assignment', filters.assignment);
  }
  return params.toString();
}

async function request(url, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  const headers = { ...(options.headers || {}) };

  if (options.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  if (!['GET', 'HEAD', 'OPTIONS', 'TRACE'].includes(method)) {
    let csrfToken = getCookie('csrftoken');
    if (!csrfToken) {
      await fetch('/api/auth/csrf/', { credentials: 'same-origin' });
      csrfToken = getCookie('csrftoken');
    }
    if (csrfToken) {
      headers['X-CSRFToken'] = csrfToken;
    }
  }

  const response = await fetch(url, {
    ...options,
    method,
    headers,
    credentials: 'same-origin',
  });

  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    const error = new Error(
      extractErrorMessage(data, `Request failed (${response.status})`)
    );
    error.status = response.status;
    throw error;
  }

  return data;
}

export async function ensureCsrfCookie() {
  return request('/api/auth/csrf/');
}

export async function getCurrentUser() {
  return request('/api/auth/me/');
}

export async function loginUser(username, password) {
  return request('/api/auth/login/', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  });
}

export async function registerUser(username, password) {
  return request('/api/auth/register/', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  });
}

export async function logoutUser() {
  return request('/api/auth/logout/', { method: 'POST' });
}

export async function fetchStaffUsers() {
  return request('/api/staff/');
}

export async function fetchTickets(filters = {}) {
  const query = buildFilterQuery(filters);
  return request(query ? `/api/tickets/?${query}` : '/api/tickets/');
}

export async function fetchTicketAnalytics(filters = {}) {
  const query = buildFilterQuery(filters);
  return request(
    query ? `/api/tickets/analytics/?${query}` : '/api/tickets/analytics/'
  );
}

export async function fetchTicketDetail(ticketId) {
  return request(`/api/tickets/${ticketId}/`);
}

export async function createTicket(payload) {
  return request('/api/tickets/', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function updateTicket(ticketId, payload) {
  return request(`/api/tickets/${ticketId}/`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function claimTicket(ticketId) {
  return request(`/api/tickets/${ticketId}/claim/`, {
    method: 'POST',
  });
}
