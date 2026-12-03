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
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

export const api = {
  stats: () => request('/stats'),

  posts: (params = {}) => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== '') q.set(k, v);
    }
    return request(`/posts?${q}`);
  },

  post: (id) => request(`/posts/${id}`),

  createPost: (body) => request('/posts', { method: 'POST', body: JSON.stringify(body) }),

  updatePost: (id, body) => request(`/posts/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),

  deletePost: (id) => request(`/posts/${id}`, { method: 'DELETE' }),

  generateVideo: (id, body) => request(`/posts/${id}/generate-video`, { method: 'POST', body: JSON.stringify(body || {}) }),

  generationStatus: (id) => request(`/posts/${id}/generation-status`),

  publish: (id, body) => request(`/posts/${id}/publish`, { method: 'POST', body: JSON.stringify(body) }),

  publishPlatform: (id, platform, body) => request(`/posts/${id}/publish/${platform}`, { method: 'POST', body: JSON.stringify(body || {}) }),

  publishStatus: (id) => request(`/posts/${id}/publish-status`),

  schedule: (id, body) => request(`/posts/${id}/schedule`, { method: 'PATCH', body: JSON.stringify(body) }),

  unschedule: (id) => request(`/posts/${id}/schedule`, { method: 'DELETE' }),

  platforms: () => request('/platforms'),

  plans: (params = {}) => {
    const q = new URLSearchParams(params);
    return request(`/plans?${q}`);
  },

  plan: (id) => request(`/plans/${id}`),

  proposeIdeas: (id, body) => request(`/plans/${id}/propose`, { method: 'POST', body: JSON.stringify(body || {}) }),

  vote: (ideaId, body) => request(`/ideas/${ideaId}/vote`, { method: 'POST', body: JSON.stringify(body) }),

  finalizePlan: (id) => request(`/plans/${id}/finalize`, { method: 'POST' }),

  generatePosts: (id) => request(`/plans/${id}/generate`, { method: 'POST' }),

  assets: (params = {}) => {
    const q = new URLSearchParams(params);
    return request(`/assets?${q}`);
  },

  // ── Ledgerwise lead platform ──────────────────────────────────────
  leads: (params = {}) => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== '') q.set(k, v);
    }
    return request(`/leads?${q}`);
  },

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

  slots: () => request('/calls/slots'),

  bookCall: (threadId, start) => request('/calls/book', { method: 'POST', body: JSON.stringify({ thread_id: threadId, start }) }),

  // first-email drafts (approve/reject lives on the lead's draft id)
  approveDraft: (draftId, body) => request('/drafts/' + draftId + '/approve', { method: 'POST', body: JSON.stringify(body ? body : {}) }),

  rejectDraft: (draftId, note) => request('/drafts/' + draftId + '/reject', { method: 'POST', body: JSON.stringify({ note }) }),

  pendingDrafts: () => request('/drafts'),
};
