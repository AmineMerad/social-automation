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
};
