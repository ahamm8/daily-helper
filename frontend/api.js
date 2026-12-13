import { API_KEY, BACKEND_URL } from './config';

const TIMEOUT_MS = 90000;

async function request(path, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let response;
  try {
    response = await fetch(BACKEND_URL + path, {
      ...options,
      headers: options.body instanceof FormData
        ? { 'X-API-Key': API_KEY }
        : { 'Content-Type': 'application/json', 'X-API-Key': API_KEY },
      signal: controller.signal,
    });
  } catch {
    throw new Error(`Can't reach the server at ${BACKEND_URL}. Check your connection and try again.`);
  } finally {
    clearTimeout(timer);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const raw = Array.isArray(body.detail) ? body.detail[0].msg : body.detail;
    const detail = raw && raw.replace(/^Value error, /, '');
    throw new Error(detail || `Server error ${response.status}`);
  }
  return response.status === 204 ? null : response.json();
}

const send = (method, body) => ({ method, body: body && JSON.stringify(body) });

export const getItems = () => request('/items');
export const addItem = (item) => request('/items', send('POST', item));
export const updateItem = (id, item) => request(`/items/${id}`, send('PUT', item));
export const deleteItem = (id) => request(`/items/${id}`, send('DELETE'));
export const getOutfit = (formality, rank) =>
  request(`/outfit?rank=${rank}${formality === 'auto' ? '' : `&formality=${formality}`}`);
export const wearItems = (itemIds) => request('/outfit/wear', send('POST', { item_ids: itemIds }));
export const doLaundry = () => request('/laundry', send('POST'));

const withScope = (path, scope) => `${path}?scope=${scope}`;

export const getDay = (dateStr, refresh = false) => request(`/day?day=${dateStr}${refresh ? '&refresh=true' : ''}`);
export const addEvent = (event) => request('/events', send('POST', event));
export const updateEvent = (id, event, scope) => request(withScope(`/events/${id}`, scope), send('PUT', event));
export const deleteEvent = (id, scope) => request(withScope(`/events/${id}`, scope), send('DELETE'));
export const addTask = (task) => request('/tasks', send('POST', task));
export const updateTask = (id, task) => request(`/tasks/${id}`, send('PUT', task));
export const deleteTask = (id) => request(`/tasks/${id}`, send('DELETE'));
export const completeTask = (id) => request(`/tasks/${id}/complete`, send('POST'));
export const reopenTask = (id) => request(`/tasks/${id}/reopen`, send('POST'));

export const googleStatus = () => request('/google/status');
export const googleConnect = () => request('/google/connect', send('POST'));
export const googleDisconnect = () => request('/google/disconnect', send('POST'));

export const getSettings = () => request('/settings');
export const saveSettings = (settings) => request('/settings', send('PUT', settings));
export const lockPlan = (dateStr) => request(`/plan/lock?day=${dateStr}`, send('POST'));
export const getBriefs = () => request('/brief');
export const getWeek = (startStr) => request(`/week?start=${startStr}`);

export function uploadPhoto(itemId, uri) {
  const form = new FormData();
  form.append('file', { uri, name: 'photo.jpg', type: 'image/jpeg' });
  return request(`/items/${itemId}/photo`, { method: 'POST', body: form });
}
export const deletePhoto = (itemId) => request(`/items/${itemId}/photo`, send('DELETE'));
