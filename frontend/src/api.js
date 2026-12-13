export async function api(path, options = {}) {
  const form = options.body instanceof FormData;
  const response = await fetch(`/api${path}`, { credentials: 'include', ...options,
    headers: { ...(form ? {} : { 'Content-Type': 'application/json' }), ...options.headers },
    body: options.body ? (form ? options.body : JSON.stringify(options.body)) : undefined });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map(d => `${d.loc.at(-1)}: ${d.msg}`).join('; ') : data.detail;
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return data;
}
