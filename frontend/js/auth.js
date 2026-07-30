const TOKEN_KEY = "ats_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function removeToken() {
  localStorage.removeItem(TOKEN_KEY);
}

export function parseToken() {
  const token = getToken();
  if (!token) return null;
  try {
    const payload = JSON.parse(atob(token.split(".")[1]));
    return payload;
  } catch {
    return null;
  }
}

export function isTokenValid() {
  const payload = parseToken();
  if (!payload) return false;
  return payload.exp > Date.now() / 1000;
}

/** Redirige a /login si no hay sesión válida. Retorna el payload si la hay. */
export function requireAuth() {
  if (!isTokenValid()) {
    window.location.href = "/login";
    return null;
  }
  return parseToken();
}

export function hasPermission(permiso) {
  const payload = parseToken();
  return payload?.permisos?.includes(permiso) ?? false;
}

export function logout() {
  removeToken();
  window.location.href = "/login";
}

/** fetch con Authorization header automático */
export async function authFetch(url, options = {}) {
  const token = getToken();
  const res = await fetch(url, {
    ...options,
    headers: {
      ...options.headers,
      Authorization: `Bearer ${token}`,
    },
  });
  if (res.status === 401) {
    removeToken();
    window.location.href = "/login";
    throw new Error("Sesión expirada");
  }
  return res;
}

/** Inserta la barra de usuario en el elemento con id="user-bar" */
export function renderUserBar(containerSelector = "#user-bar") {
  const el = document.querySelector(containerSelector);
  if (!el) return;
  const payload = parseToken();
  if (!payload) return;

  const perfil = payload.perfil === "coordinadora" ? "Coordinadora" : "Psicóloga";
  const puedeGestionar = payload.permisos?.includes("gestionar_usuarios");

  el.innerHTML = `
    <span class="user-bar__name">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
      ${payload.nombre}
    </span>
    <span class="user-bar__perfil">${perfil}</span>
    ${puedeGestionar ? '<a href="/usuarios" class="user-bar__link">Gestionar usuarios</a>' : ""}
    <button class="user-bar__logout" onclick="window.__logout()">Cerrar sesión</button>
  `;

  window.__logout = logout;
}
