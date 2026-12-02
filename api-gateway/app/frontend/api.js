function getBaseUrl() {
  return window.location.origin;
}

export function getToken() {
  return window.localStorage.getItem("jardineria_token");
}

export function setToken(token) {
  if (token) {
    window.localStorage.setItem("jardineria_token", token);
  } else {
    window.localStorage.removeItem("jardineria_token");
  }
}

export function getRole() {
  return window.localStorage.getItem("jardineria_role");
}

export function setRole(role) {
  if (role) {
    window.localStorage.setItem("jardineria_role", role);
  } else {
    window.localStorage.removeItem("jardineria_role");
  }
}

export async function login(email, password) {
  const data = await apiRequest("/api/auth/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  setToken(data.access_token);
  setRole(data.usuario.rol);
  return data.usuario;
}

export function getCollectionPath(tab) {
  return `/api/${tab}/${tab}`;
}

export function getItemPath(tab, id) {
  return `${getCollectionPath(tab)}/${encodeURIComponent(id)}`;
}

// Hace las llamadas a la API y controla las respuestas.
export async function apiRequest(path, options = {}) {
  const url = `${getBaseUrl()}${path}`;
  const { headers = {}, ...fetchOptions } = options;
  const token = getToken();
  const authorization = token ? { Authorization: `Bearer ${token}` } : {};
  const response = await fetch(url, {
    ...fetchOptions,
    headers: {
      "Content-Type": "application/json",
      ...authorization,
      ...headers,
    },
  });
  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!response.ok) {
    throw new Error(
      typeof data === "object" && data?.detail
        ? JSON.stringify(data.detail)
        : `Error HTTP ${response.status}`
    );
  }
  return data;
}

// Carga los datos necesarios para los selects de una orden.
export async function loadOrderOptions() {
  const [clientes, empleados, servicios] = await Promise.all([
    apiRequest(getCollectionPath("clientes")),
    apiRequest(getCollectionPath("empleados")),
    apiRequest(getCollectionPath("servicios")),
  ]);
  return { clientes, empleados, servicios };
}
