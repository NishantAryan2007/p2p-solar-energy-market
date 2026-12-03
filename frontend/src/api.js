const BASE = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

async function request(method, path) {
  let res;
  try {
    res = await fetch(BASE + path, { method });
  } catch {
    throw new Error(`Cannot reach the API at ${BASE}. Is the backend running?`);
  }
  if (!res.ok) throw new Error(`${method} ${path} failed (${res.status})`);
  return res.json();
}

export const api = {
  get: (path) => request("GET", path),
  post: (path) => request("POST", path),
};
