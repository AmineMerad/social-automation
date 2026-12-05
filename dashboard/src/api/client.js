const BASE = '/api';
const TOKEN = import.meta.env.VITE_API_KEY || '';

async function request(path, options = {}) {
  const url = `${BASE}${path}`;
  const headers = {
    'Content-Type': 'application/json',
    ...(TOKEN ? { Authorization: `Bearer ${TOKEN}` } : {}),
    ...options.headers,
  };
  const res = await fetch(url, { ...options, headers });
  if (res.status === 204) return null;
  const data = await res.json();
  if (!res.ok) {
    // some endpoints return the reason nested in FastAPI's `detail` (e.g. {error, checks})
    const detail = data.detail;
    const msg = data.error
      || (typeof detail === 'object' && detail !== null ? (detail.error || JSON.stringify(detail)) : detail)
      || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data;
}

export const api = {
  // ── Content plans (Ledgerwise's own social content) ───────────────
  plans: (params = {}) => {
    const q = new URLSearchParams(params);
    return request(`/plans?${q}`);
  },

  plan: (id) => request(`/plans/${id}`),

  proposeIdeas: (id, body) => request(`/plans/${id}/propose`, { method: 'POST', body: JSON.stringify(body || {}) }),

  vote: (ideaId, body) => request(`/ideas/${ideaId}/vote`, { method: 'POST', body: JSON.stringify(body) }),

  finalizePlan: (id) => request(`/plans/${id}/finalize`, { method: 'POST' }),

  generatePosts: (id) => request(`/plans/${id}/generate`, { method: 'POST' }),

  // ── Ledgerwise lead platform ──────────────────────────────────────
  leads: (params = {}) => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== '') q.set(k, v);
    }
    return request(`/leads?${q}`);
  },

  runState: () => request('/leads/run-state'),

  lead: (id) => request(`/leads/${id}`),

  discover: (target = 30) => request('/leads/discover', { method: 'POST', body: JSON.stringify({ target }) }),

  qualifyLead: (id) => request(`/leads/${id}/qualify`, { method: 'POST' }),

  qualifyAll: () => request('/leads/qualify-all', { method: 'POST' }),

  draftEmail: (leadId) => request(`/leads/${leadId}/draft`, { method: 'POST' }),

  draftAll: (minScore = 40) => request('/leads/draft-all', { method: 'POST', body: JSON.stringify({ min_score: minScore }) }),

  threads: (params = {}) => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== '') q.set(k, v);
    }
    return request(`/threads?${q}`);
  },

  thread: (id) => request(`/threads/${id}`),

  setTakeover: (threadId, takeover) => request(`/threads/${threadId}/takeover`, { method: 'POST', body: JSON.stringify({ takeover }) }),

  approveReply: (messageId, body) => request(`/threads/messages/${messageId}/approve`, { method: 'POST', body: JSON.stringify(body ? { body } : {}) }),

  discardReply: (messageId) => request(`/threads/messages/${messageId}`, { method: 'DELETE' }),

  sendHumanMessage: (threadId, body) => request(`/threads/${threadId}/messages`, { method: 'POST', body: JSON.stringify({ body }) }),

  simulateInbound: (fromAddr, subject, body) => request('/threads/simulate-inbound', { method: 'POST', body: JSON.stringify({ from_addr: fromAddr, subject, body }) }),

  bookedCalls: () => request('/calls'),

  runs: () => request('/runs'),

  slots: () => request('/calls/slots'),

  bookCall: (threadId, start) => request('/calls/book', { method: 'POST', body: JSON.stringify({ thread_id: threadId, start }) }),

  // first-email drafts (approve/reject lives on the lead's draft id)
  approveDraft: (draftId, body) => request('/drafts/' + draftId + '/approve', { method: 'POST', body: JSON.stringify(body ? body : {}) }),

  rejectDraft: (draftId, note) => request('/drafts/' + draftId + '/reject', { method: 'POST', body: JSON.stringify({ note }) }),

  pendingDrafts: () => request('/drafts'),

  // content plans
  createPlan: (body) => request('/plans', { method: 'POST', body: JSON.stringify(body) }),
  addIdea: (planId, body) => request('/ideas/plans/' + planId + '/add', { method: 'POST', body: JSON.stringify(body) }),

  emailSettings: () => request('/settings/email'),

  saveEmailSettings: (body) => request('/settings/email', { method: 'PUT', body: JSON.stringify(body) }),

  calendarSettings: () => request('/settings/calendar'),

  saveCalendarSettings: (body) => request('/settings/calendar', { method: 'PUT', body: JSON.stringify(body) }),

  calendarEventTypes: () => request('/settings/calendar/event-types'),
};
