import { API_KEY, BACKEND_URL } from './config';

const TIMEOUT_MS = 90000;

async function request(path, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let response;
  try {
    response = await fetch(BACKEND_URL + path, {
      ...options,
      headers: { 'Content-Type': 'application/json', 'X-API-Key': API_KEY },
      signal: controller.signal,
    });
  } catch {
    throw new Error(`Can't reach the server at ${BACKEND_URL}. Check your connection and try again.`);
  } finally {
    clearTimeout(timer);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = Array.isArray(body.detail) ? body.detail[0].msg : body.detail;
    throw new Error(detail || `Server error ${response.status}`);
  }
  return response.status === 204 ? null : response.json();
}

const send = (method, body) => ({ method, body: body && JSON.stringify(body) });

export const getItems = () => request('/items');
export const addItem = (item) => request('/items', send('POST', item));
export const updateItem = (id, item) => request(`/items/${id}`, send('PUT', item));
export const deleteItem = (id) => request(`/items/${id}`, send('DELETE'));
export const getOutfit = (formality, rank) => request(`/outfit?formality=${formality}&rank=${rank}`);
export const wearItems = (itemIds) => request('/outfit/wear', send('POST', { item_ids: itemIds }));
export const doLaundry = () => request('/laundry', send('POST'));
