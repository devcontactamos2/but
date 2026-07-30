import { requireAuth, renderUserBar, authFetch, hasPermission } from "/js/auth.js";
import { renderNav } from "/js/nav.js";

// ── AUTH CHECK ────────────────────────────────────────────────────────────────
const _user = requireAuth();
if (!_user) throw new Error("No autenticado");
renderUserBar("#user-bar");
renderNav("search");

// ── PERMISOS: ocultar funciones según el perfil ───────────────────────────────
if (!hasPermission("exportar")) {
  document.getElementById("export-btn").style.display = "none !important";
}
if (!hasPermission("sincronizar")) {
  const syncBtn = document.getElementById("sync-btn");
  if (syncBtn) syncBtn.style.display = "none";
} else {
  const dedupBtn = document.getElementById("dedup-btn");
  if (dedupBtn) dedupBtn.style.display = "inline-flex";
}

// ── REFERENCIAS DOM ───────────────────────────────────────────────────────────
const API = "http://localhost:8000/api";

const searchInput       = document.getElementById("search-input");
const resultsContainer  = document.getElementById("results");
const resultsCountEl    = document.getElementById("results-count");
const totalIndexedEl    = document.getElementById("total-indexed");
const modalBackdrop     = document.getElementById("modal-backdrop");
const exportBtn         = document.getElementById("export-btn");
const deptFilter        = document.getElementById("dept-filter");

let currentQuery = "";
let currentDept  = "";
let debounceTimer = null;

// ── INIT ──────────────────────────────────────────────────────────────────────

async function init() {
  try {
    const res = await authFetch(`${API}/stats`);
    const data = await res.json();
    totalIndexedEl.textContent = data.total_cvs;
  } catch {
    totalIndexedEl.textContent = "—";
  }
  await initDepartments();
  showInitial();
}

async function initDepartments() {
  try {
    const res = await authFetch(`${API}/departments`);
    const data = await res.json();
    data.departments.forEach(d => {
      const opt = document.createElement("option");
      opt.value = d;
      opt.textContent = d;
      deptFilter.appendChild(opt);
    });
  } catch {
    // sin departamentos disponibles
  }
}

function onDeptChange(value) {
  currentDept = value;
  if (currentQuery) runSearch(currentQuery);
}

// ── SEARCH ────────────────────────────────────────────────────────────────────

function onInput(e) {
  clearTimeout(debounceTimer);
  const q = e.target.value.trim();
  if (!q) { showInitial(); return; }
  debounceTimer = setTimeout(() => runSearch(q), 350);
}

async function runSearch(q) {
  showLoading();
  currentQuery = q;
  try {
    let url = `${API}/search?q=${encodeURIComponent(q)}&limit=20`;
    if (currentDept) url += `&departamento=${encodeURIComponent(currentDept)}`;
    const res = await authFetch(url);
    if (!res.ok) throw new Error();
    const data = await res.json();
    renderResults(data);
  } catch {
    resultsContainer.innerHTML = `
      <div class="state-empty">
        <div class="state-empty__icon">⚠</div>
        <div class="state-empty__title">No se pudo conectar con el servidor</div>
        <div class="state-empty__sub">Asegúrate de que el backend esté corriendo en el puerto 8000.</div>
      </div>`;
    resultsCountEl.textContent = "";
  }
}

function useChip(term) {
  searchInput.value = term;
  searchInput.focus();
  runSearch(term);
}

// ── RENDER TARJETAS ───────────────────────────────────────────────────────────

function renderResults(data) {
  if (data.total === 0) {
    resultsCountEl.textContent = "Sin resultados";
    resultsContainer.innerHTML = `
      <div class="state-empty">
        <div class="state-empty__icon">🔍</div>
        <div class="state-empty__title">Sin resultados para "${escapeHtml(data.query)}"</div>
        <div class="state-empty__sub">Intenta con otro término: logística, producción, calidad…</div>
      </div>`;
    return;
  }

  const filtroTexto = data.departamento ? ` en ${data.departamento}` : "";
  resultsCountEl.innerHTML = `<strong>${data.total}</strong> resultado${data.total !== 1 ? "s" : ""} para "<strong>${escapeHtml(data.query)}</strong>"${filtroTexto}`;

  if (hasPermission("exportar")) {
    exportBtn.style.display = data.total > 0 ? "inline-flex" : "none";
  }

  resultsContainer.innerHTML = `
    <div class="result-list">
      ${data.results.map(resultCard).join("")}
    </div>`;
}

function similitudBadge(pct) {
  if (pct == null) return "";
  const p = Math.round(pct);
  let color, bg;
  if (p === 100)      { color = "#0d5c2a"; bg = "#d1fae5"; }
  else if (p >= 70)   { color = "#1B6B2E"; bg = "#c6e8d0"; }
  else if (p >= 40)   { color = "#7a5c10"; bg = "#fef3c7"; }
  else                { color = "#991b1b"; bg = "#fee2e2"; }
  return `<span class="result-card__similitud" style="background:${bg};color:${color}">${p}% coincidencia</span>`;
}

function resultCard(c) {
  const ext = c.archivo && c.archivo.toLowerCase().endsWith(".docx") ? "docx" : "pdf";

  const ciudadHtml = c.ciudad && c.ciudad !== "Sin especificar"
    ? `<span class="result-card__sep">·</span>
       <span class="result-card__ciudad">
         <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13S3 17 3 10a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>
         ${escapeHtml(c.ciudad)}
       </span>`
    : "";

  const telHtml = c.telefono
    ? `<span class="result-card__sep">·</span>
       <span class="result-card__phone">
         <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07A19.5 19.5 0 0 1 4.69 12 19.79 19.79 0 0 1 1.61 3.18 2 2 0 0 1 3.58 1h3a2 2 0 0 1 2 1.72c.127.96.361 1.903.7 2.81a2 2 0 0 1-.45 2.11L7.91 8.55a16 16 0 0 0 6 6l.92-.92a2 2 0 0 1 2.11-.45c.907.339 1.85.573 2.81.7A2 2 0 0 1 22 16.92z"/></svg>
         ${formatPhone(c.telefono)}
       </span>`
    : "";

  const verCvBtn = hasPermission("ver_cv")
    ? `<button class="btn btn--primary" onclick="openModal(${c.id})">Ver CV</button>`
    : "";

  return `
    <article class="result-card">
      <div class="result-card__head">
        <div class="result-card__info">
          <div class="result-card__name">
            ${escapeHtml(c.nombre)}
            ${similitudBadge(c.similitud)}
          </div>
          <div class="result-card__meta">
            <span class="result-card__profesion">${escapeHtml(c.profesion)}</span>
            ${ciudadHtml}
            ${telHtml}
          </div>
        </div>
        <div class="result-card__action">
          <span class="tag tag--${ext}">${ext.toUpperCase()}</span>
          ${verCvBtn}
        </div>
      </div>
      <div class="result-card__snippet">${c.snippet}</div>
    </article>`;
}

// ── MODAL ─────────────────────────────────────────────────────────────────────

async function openModal(id) {
  modalBackdrop.classList.add("open");

  document.getElementById("modal-name").textContent = "Cargando…";
  document.getElementById("modal-phone").innerHTML = "";
  document.getElementById("modal-chips").innerHTML = "";
  document.getElementById("modal-cv").innerHTML = "";
  document.getElementById("modal-file-info").textContent = "";

  try {
    const res = await authFetch(`${API}/candidates/${id}`);
    const c = await res.json();

    document.getElementById("modal-name").textContent = c.nombre;

    const phoneEl = document.getElementById("modal-phone");
    if (c.telefono) {
      phoneEl.innerHTML = `
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07A19.5 19.5 0 0 1 4.69 12 19.79 19.79 0 0 1 1.61 3.18 2 2 0 0 1 3.58 1h3a2 2 0 0 1 2 1.72c.127.96.361 1.903.7 2.81a2 2 0 0 1-.45 2.11L7.91 8.55a16 16 0 0 0 6 6l.92-.92a2 2 0 0 1 2.11-.45c.907.339 1.85.573 2.81.7A2 2 0 0 1 22 16.92z"/></svg>
        ${formatPhone(c.telefono)}`;
    }

    const chips = [
      c.fecha_subida ? { icon: "📅", label: "Recibido: " + c.fecha_subida } : null,
      c.ciudad && c.ciudad !== "Sin especificar" ? { icon: "📍", label: c.ciudad } : null,
      c.experiencia_anios > 0 ? { icon: "💼", label: c.experiencia_anios + " años de experiencia" } : null,
    ].filter(Boolean);

    document.getElementById("modal-chips").innerHTML = chips
      .map(ch => `<span class="m-chip"><span class="m-chip__icon">${ch.icon}</span>${escapeHtml(ch.label)}</span>`)
      .join("");

    document.getElementById("modal-cv").innerHTML = formatCvText(c.texto_completo);

    const ext = c.archivo && c.archivo.toLowerCase().endsWith(".docx") ? "DOCX" : "PDF";
    document.getElementById("modal-file-info").textContent = `${ext} · ${escapeHtml(c.archivo || "")}`;

    const driveBtn = document.getElementById("modal-drive-btn");
    driveBtn.onclick = () => {
      if (c.drive_file_id) {
        window.open(`https://drive.google.com/file/d/${c.drive_file_id}/view`, "_blank");
      } else {
        alert("Enlace de Drive no disponible.");
      }
    };

  } catch {
    document.getElementById("modal-name").textContent = "Error al cargar";
  }
}

function closeModal() {
  modalBackdrop.classList.remove("open");
}

modalBackdrop.addEventListener("click", (e) => {
  if (e.target === modalBackdrop) closeModal();
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeModal();
});

// ── FORMATEO DE TEXTO CV ──────────────────────────────────────────────────────

const SECTION_KEYWORDS = [
  "experiencia", "educacion", "educación", "formacion", "formación",
  "habilidades", "competencias", "idiomas", "referencias", "logros",
  "objetivo", "perfil", "resumen", "certificaciones", "certificados",
  "datos personales", "informacion personal", "información personal",
  "conocimientos", "aptitudes", "publicaciones", "proyectos",
];

function isSeccionHeader(line) {
  const norm = line.trim().toLowerCase()
    .normalize("NFD").replace(/[̀-ͯ]/g, "");
  if (line.length > 60) return false;
  const isAllCaps = line === line.toUpperCase() && line.length > 3;
  const isKeyword = SECTION_KEYWORDS.some(k => norm.startsWith(k));
  return isAllCaps || isKeyword;
}

function formatCvText(texto) {
  if (!texto || texto.startsWith("[PDF escaneado")) {
    return `<div class="cv-escaneo">Este CV fue escaneado como imagen y no tiene texto extraíble.<br>Usa el botón "Abrir en Drive" para verlo.</div>`;
  }

  const lineas = texto.split("\n");
  let html = "";

  for (const linea of lineas) {
    const trimmed = linea.trim();
    if (!trimmed) {
      html += `<div class="cv-line-empty"></div>`;
    } else if (isSeccionHeader(trimmed)) {
      html += `<div class="cv-section-header">${escapeHtml(trimmed)}</div>`;
    } else {
      html += `<div class="cv-line">${escapeHtml(trimmed)}</div>`;
    }
  }

  return html;
}

// ── UTILS ─────────────────────────────────────────────────────────────────────

function formatPhone(tel) {
  if (!tel) return "";
  const digits = tel.replace(/\D/g, "");
  if (digits.length === 12 && digits.startsWith("57")) {
    const num = digits.slice(2);
    return `+57 ${num.slice(0, 3)} ${num.slice(3, 6)} ${num.slice(6)}`;
  }
  if (digits.length === 10 && digits.startsWith("3")) {
    return `${digits.slice(0, 3)} ${digits.slice(3, 6)} ${digits.slice(6)}`;
  }
  return tel;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// ── ESTADOS ───────────────────────────────────────────────────────────────────

function showInitial() {
  resultsCountEl.textContent = "";
  resultsContainer.innerHTML = `
    <div class="state-initial">
      <div class="state-initial__icon">📂</div>
      <div class="state-initial__title">Ingresa un término para buscar</div>
      <div class="state-initial__sub">Prueba con: logística, producción, calidad, SST…</div>
    </div>`;
}

function showLoading() {
  resultsCountEl.textContent = "";
  resultsContainer.innerHTML = `
    <div class="state-loading">
      <div class="spinner"></div>
      <div>Buscando…</div>
    </div>`;
}

// ── EXPORTAR EXCEL ────────────────────────────────────────────────────────────

async function exportExcel() {
  if (!currentQuery) return;

  const originalHtml = exportBtn.innerHTML;
  exportBtn.disabled = true;
  exportBtn.innerHTML = `<span class="spinner" style="width:13px;height:13px;margin:0"></span> Generando…`;

  try {
    let url = `${API}/search/export?q=${encodeURIComponent(currentQuery)}`;
    if (currentDept) url += `&departamento=${encodeURIComponent(currentDept)}`;
    const res = await authFetch(url);
    if (!res.ok) throw new Error("Error del servidor");

    const blob = await res.blob();
    const blobUrl = URL.createObjectURL(
      new Blob([blob], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" })
    );

    const fecha = new Date().toISOString().slice(0, 10);
    const nombre = currentQuery.replace(/\s+/g, "_");
    const a = document.createElement("a");
    a.href = blobUrl;
    a.download = `ATS_${nombre}_${fecha}.xlsx`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(blobUrl);

  } catch {
    alert("No se pudo generar el Excel. Verifica que el servidor esté corriendo.");
  } finally {
    exportBtn.disabled = false;
    exportBtn.innerHTML = originalHtml;
  }
}

// ── SINCRONIZACIÓN CON DRIVE ──────────────────────────────────────────────────

const SYNC_ICON = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M23 4v6h-6"/><path d="M1 20v-6h6"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>`;

let ingestPollTimer = null;

async function triggerIngest() {
  const btn = document.getElementById("sync-btn");
  btn.disabled = true;
  btn.className = "btn btn--sync syncing";
  btn.innerHTML = `<span class="spinner" style="width:12px;height:12px;border-width:2px;margin:0"></span> Sincronizando...`;

  try {
    const res = await authFetch(`${API}/ingest`, { method: "POST" });
    const data = await res.json();
    if (data.status === "already_running") return;
    ingestPollTimer = setInterval(pollIngestStatus, 2500);
  } catch {
    setSyncResult("error", "Error de conexión");
  }
}

async function pollIngestStatus() {
  try {
    const res = await authFetch(`${API}/ingest/status`);
    const data = await res.json();
    if (data.running) return;

    clearInterval(ingestPollTimer);

    if (data.error) {
      setSyncResult("error", "Error al sincronizar");
    } else if (data.result) {
      const r = data.result;
      const agregados = r.nuevos + r.escaneos;
      totalIndexedEl.textContent = r.total;
      await reloadDepartments();
      if (agregados > 0) {
        setSyncResult("success", `${agregados} nuevo${agregados !== 1 ? "s" : ""}`);
        if (currentQuery) runSearch(currentQuery);
      } else {
        setSyncResult("success", "Al día");
      }
    }
  } catch {
    clearInterval(ingestPollTimer);
    setSyncResult("error", "Error");
  }
}

async function reloadDepartments() {
  try {
    const res = await authFetch(`${API}/departments`);
    const data = await res.json();
    while (deptFilter.options.length > 1) deptFilter.remove(1);
    data.departments.forEach(d => {
      const opt = document.createElement("option");
      opt.value = d;
      opt.textContent = d;
      deptFilter.appendChild(opt);
    });
  } catch {
    // ignorar
  }
}

function setSyncResult(tipo, texto) {
  const btn = document.getElementById("sync-btn");
  btn.disabled = false;
  btn.className = `btn btn--sync ${tipo}`;
  const icono = tipo === "success" ? "✓" : "⚠";
  btn.innerHTML = `${icono} ${texto}`;
  setTimeout(() => {
    btn.className = "btn btn--sync";
    btn.innerHTML = `${SYNC_ICON} Actualizar CVs`;
  }, 4000);
}

// ── GLOBALES (necesarias para onclick en HTML) ────────────────────────────────
window.useChip       = useChip;
window.onDeptChange  = onDeptChange;
window.openModal     = openModal;
window.closeModal    = closeModal;
window.exportExcel   = exportExcel;
window.triggerIngest = triggerIngest;
window.triggerDedup  = triggerDedup;

// ── DEPURACIÓN DE DUPLICADOS ─────────────────────────────────────────────────

let dedupPollTimer = null;

async function triggerDedup() {
  const btn = document.getElementById("dedup-btn");
  if (!confirm("¿Eliminar todos los registros duplicados de la base de datos?\nSe conservará el registro más reciente de cada persona.")) return;

  btn.disabled = true;
  btn.className = "btn btn--sync syncing";
  btn.innerHTML = `<span class="spinner" style="width:12px;height:12px;border-width:2px;margin:0"></span> Depurando...`;

  try {
    const res = await authFetch(`${API}/dedup`, { method: "POST" });
    const data = await res.json();
    if (data.status === "already_running") {
      btn.disabled = false;
      btn.className = "btn btn--sync";
      btn.innerHTML = `🗑 Depurar duplicados`;
      return;
    }
    dedupPollTimer = setInterval(pollDedupStatus, 1500);
  } catch {
    setDedupResult("error", "Error de conexión");
  }
}

async function pollDedupStatus() {
  try {
    const res = await authFetch(`${API}/dedup/status`);
    const data = await res.json();
    if (data.running) return;
    clearInterval(dedupPollTimer);
    if (data.error) {
      setDedupResult("error", "Error al depurar");
    } else if (data.result) {
      const r = data.result;
      const total = r.total_eliminados;
      // Recargar contador de CVs
      try {
        const sr = await authFetch(`${API}/stats`);
        const sd = await sr.json();
        totalIndexedEl.textContent = sd.total_cvs;
      } catch {}
      if (currentQuery) runSearch(currentQuery);
      setDedupResult("success", `${total} duplicado${total !== 1 ? "s" : ""} eliminado${total !== 1 ? "s" : ""}`);
    }
  } catch {
    clearInterval(dedupPollTimer);
    setDedupResult("error", "Error");
  }
}

function setDedupResult(tipo, texto) {
  const btn = document.getElementById("dedup-btn");
  btn.disabled = false;
  btn.className = `btn btn--sync ${tipo}`;
  btn.innerHTML = `${tipo === "success" ? "✓" : "⚠"} ${texto}`;
  setTimeout(() => {
    btn.className = "btn btn--sync";
    btn.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4h6v2"/></svg> Depurar duplicados`;
  }, 5000);
}

// ── ARRANQUE ──────────────────────────────────────────────────────────────────

// ── PAQUETES DE BÚSQUEDA ─────────────────────────────────────────────────────

async function initPaquetes() {
  try {
    const res  = await authFetch(`${API}/paquetes`);
    const data = await res.json();
    if (!data.paquetes.length) return;

    const section = document.getElementById("paquetes-section");
    const list    = document.getElementById("paquetes-list");

    list.innerHTML = data.paquetes.map(p => {
      const preview = p.palabras.slice(0, 4).join(", ") + (p.palabras.length > 4 ? "…" : "");
      return `
        <button class="paquete-btn" onclick="usarPaquete(${JSON.stringify(p).replace(/"/g, "&quot;")})"
                title="${p.palabras.join(", ")}">
          <span class="paquete-btn__name">${escapeHtml(p.nombre)}</span>
          <span class="paquete-btn__words">${escapeHtml(preview)}</span>
        </button>`;
    }).join("");

    section.style.display = "block";
  } catch {
    // si falla, simplemente no se muestran paquetes
  }
}

function usarPaquete(paquete) {
  const query = paquete.palabras.join(" ");
  searchInput.value = query;

  // Aplicar filtro de departamento si el paquete lo tiene
  if (paquete.departamento && deptFilter) {
    for (const opt of deptFilter.options) {
      if (opt.value === paquete.departamento) {
        deptFilter.value = paquete.departamento;
        currentDept = paquete.departamento;
        break;
      }
    }
  }

  runSearch(query);
}

window.usarPaquete = usarPaquete;

// ── ARRANQUE ──────────────────────────────────────────────────────────────────

searchInput.addEventListener("input", onInput);
init();
initPaquetes();
