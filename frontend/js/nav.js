import { hasPermission } from "/js/auth.js";

const ITEMS = [
  { href: "/",         key: "search",   label: "Buscar CVs",      perm: null },
  { href: "/paquetes", key: "paquetes", label: "Paquetes",        perm: null },
  { href: "/vacantes", key: "vacantes", label: "Vacantes Hunty",  perm: null },
  { href: "/usuarios", key: "usuarios", label: "Usuarios",        perm: "gestionar_usuarios" },
];

const ICONS = {
  search:   `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>`,
  paquetes: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/></svg>`,
  vacantes: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2"/><line x1="12" y1="12" x2="12" y2="16"/><line x1="10" y1="14" x2="14" y2="14"/></svg>`,
  usuarios: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>`,
};

export function renderNav(activePage) {
  const el = document.getElementById("app-nav");
  if (!el) return;

  const visible    = ITEMS.filter(item => !item.perm || hasPermission(item.perm));
  const activeItem = visible.find(i => i.key === activePage);

  el.innerHTML = `
    <div class="nav-dropdown" id="__nav-dd">
      <button class="nav-dropdown__btn" id="__nav-btn" aria-haspopup="true" aria-expanded="false">
        ${ICONS[activePage] || ""}
        <span>${activeItem ? activeItem.label : "Módulos"}</span>
        <svg class="nav-dropdown__chevron" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg>
      </button>
      <div class="nav-dropdown__menu" role="menu">
        ${visible.map(item => `
          <a href="${item.href}"
             class="nav-dropdown__item${activePage === item.key ? " nav-dropdown__item--active" : ""}"
             role="menuitem">
            ${ICONS[item.key] || ""}
            ${item.label}
          </a>
        `).join("")}
      </div>
    </div>
  `;

  const btn = document.getElementById("__nav-btn");
  const dd  = document.getElementById("__nav-dd");

  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    const isOpen = dd.classList.toggle("open");
    btn.setAttribute("aria-expanded", String(isOpen));
  });

  document.addEventListener("click", () => {
    if (dd) {
      dd.classList.remove("open");
      btn.setAttribute("aria-expanded", "false");
    }
  });
}
