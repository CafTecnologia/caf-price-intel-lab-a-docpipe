from __future__ import annotations

import html


def render_agent_page(initial_project_id: str = "") -> str:
    safe_project_id = html.escape(initial_project_id or "")
    page = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>App agente · Operación de proyectos</title>
  <style>
    :root {
      --bg: #f5f7fb;
      --panel: #ffffff;
      --ink: #1f2937;
      --muted: #667085;
      --line: #dbe3ef;
      --primary: #4f46e5;
      --primary-soft: #eef2ff;
      --ok: #15803d;
      --warn: #b45309;
      --danger: #b42318;
      --shadow: 0 18px 50px rgba(15, 23, 42, 0.08);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", Tahoma, sans-serif;
      color: var(--ink);
      background: linear-gradient(180deg, #f8fafc 0%, #f4f6fb 100%);
    }
    .shell {
      max-width: 1800px;
      margin: 0 auto;
      padding: 20px;
      display: grid;
      gap: 18px;
    }
    .topbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
      padding: 16px 18px;
      border: 1px solid var(--line);
      border-radius: 20px;
      background: rgba(255,255,255,0.92);
      box-shadow: var(--shadow);
      backdrop-filter: blur(10px);
    }
    .topbar h1 {
      margin: 0;
      font-size: 1.45rem;
    }
    .topbar p {
      margin: 4px 0 0;
      color: var(--muted);
      line-height: 1.45;
      max-width: 70ch;
    }
    .nav-links {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
    }
    .nav-links a {
      text-decoration: none;
      color: var(--ink);
      border: 1px solid var(--line);
      background: #fff;
      border-radius: 999px;
      padding: 10px 14px;
      font-weight: 700;
    }
    .layout {
      display: grid;
      grid-template-columns: 360px minmax(0, 1fr);
      gap: 18px;
      align-items: start;
    }
    .card {
      border: 1px solid var(--line);
      border-radius: 22px;
      background: var(--panel);
      box-shadow: var(--shadow);
      overflow: hidden;
    }
    .card-head {
      padding: 18px 18px 0;
    }
    .card-body {
      padding: 18px;
      display: grid;
      gap: 16px;
    }
    .kicker {
      margin: 0;
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.16em;
      color: var(--muted);
      font-weight: 800;
    }
    .section-title {
      margin: 4px 0 0;
      font-size: 1.15rem;
    }
    .subtle {
      margin: 4px 0 0;
      color: var(--muted);
      line-height: 1.5;
    }
    .status {
      font-size: 0.93rem;
      color: var(--muted);
      line-height: 1.5;
    }
    .status.error {
      color: var(--danger);
      font-weight: 700;
    }
    label {
      display: grid;
      gap: 8px;
      font-size: 0.92rem;
      font-weight: 700;
    }
    input[type="text"], input[type="file"], textarea, select {
      width: 100%;
      padding: 12px 13px;
      border: 1px solid var(--line);
      border-radius: 14px;
      background: #fff;
      font: inherit;
      color: var(--ink);
    }
    button {
      border: 0;
      border-radius: 12px;
      padding: 11px 14px;
      font: inherit;
      font-weight: 800;
      cursor: pointer;
      background: var(--primary);
      color: #fff;
    }
    button.secondary {
      background: #fff;
      color: var(--ink);
      border: 1px solid var(--line);
    }
    button:disabled {
      opacity: 0.6;
      cursor: not-allowed;
    }
    .button-row {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }
    .project-list {
      display: grid;
      gap: 12px;
      max-height: 70vh;
      overflow: auto;
      padding-right: 4px;
    }
    .project-item {
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 14px;
      display: grid;
      gap: 10px;
      background: linear-gradient(180deg, #ffffff 0%, #fafcff 100%);
    }
    .project-item.active {
      border-color: #c7d2fe;
      box-shadow: inset 0 0 0 1px #c7d2fe;
      background: linear-gradient(180deg, #f8f9ff 0%, #ffffff 100%);
    }
    .project-item h4 {
      margin: 0;
      font-size: 1rem;
    }
    .meta-line {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      align-items: center;
      color: var(--muted);
      font-size: 0.85rem;
    }
    .dot {
      width: 9px;
      height: 9px;
      border-radius: 999px;
      background: #22c55e;
      display: inline-block;
      vertical-align: middle;
    }
    .workspace {
      display: grid;
      gap: 16px;
    }
    .workspace-header {
      display: grid;
      gap: 14px;
      padding: 20px;
      border: 1px solid var(--line);
      border-radius: 22px;
      background: linear-gradient(180deg, rgba(255,255,255,0.98) 0%, rgba(248,250,255,0.96) 100%);
      box-shadow: var(--shadow);
    }
    .workspace-topline {
      display: flex;
      justify-content: space-between;
      gap: 14px;
      align-items: start;
      flex-wrap: wrap;
    }
    .workspace-topline h2 {
      margin: 0;
      font-size: 1.9rem;
    }
    .metrics {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 12px;
    }
    .metric {
      border: 1px solid var(--line);
      border-radius: 16px;
      background: #f9fbff;
      padding: 14px;
      display: grid;
      gap: 6px;
    }
    .metric strong {
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.14em;
      color: var(--muted);
    }
    .metric span {
      font-size: 1.25rem;
      font-weight: 800;
    }
    .grid-2 {
      display: grid;
      grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
      gap: 16px;
    }
    .grid-3 {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 16px;
    }
    .module-card {
      border: 1px solid var(--line);
      border-radius: 18px;
      background: #fff;
      padding: 16px;
      display: grid;
      gap: 12px;
    }
    .module-head {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: center;
      flex-wrap: wrap;
    }
    .module-head h3 {
      margin: 0;
      font-size: 1rem;
    }
    .state-pill {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 6px 10px;
      border-radius: 999px;
      font-size: 0.82rem;
      font-weight: 800;
      background: #eef2ff;
      color: #4338ca;
    }
    .state-pill.ready {
      background: #e8f8ee;
      color: var(--ok);
    }
    .state-pill.warning {
      background: #fff4df;
      color: var(--warn);
    }
    .state-pill.pending {
      background: #eef2f6;
      color: #475467;
    }
    .agent-decision {
      border: 1px solid var(--line);
      border-radius: 18px;
      background: linear-gradient(180deg, #f8faff 0%, #ffffff 100%);
      padding: 16px;
      display: grid;
      gap: 12px;
    }
    .decision-title {
      margin: 0;
      font-size: 1rem;
    }
    .decision-value {
      font-size: 1.28rem;
      font-weight: 900;
    }
    .decision-value.ok { color: var(--ok); }
    .decision-value.warn { color: var(--warn); }
    .decision-value.pending { color: var(--muted); }
    .list {
      margin: 0;
      padding-left: 18px;
      display: grid;
      gap: 6px;
      color: var(--muted);
    }
    .pill-row {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }
    .pill {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      border-radius: 999px;
      padding: 7px 11px;
      background: #f3f4f8;
      color: var(--muted);
      font-size: 0.82rem;
      font-weight: 700;
      border: 1px solid #e5e8f0;
    }
    .file-list {
      display: grid;
      gap: 10px;
    }
    .file-item {
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 12px;
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: center;
      background: #fff;
      flex-wrap: wrap;
    }
    .file-item strong {
      display: block;
      margin-bottom: 4px;
    }
    details {
      border: 1px solid var(--line);
      border-radius: 16px;
      background: #fff;
      padding: 0;
      overflow: hidden;
    }
    summary {
      list-style: none;
      cursor: pointer;
      padding: 14px 16px;
      font-weight: 800;
      border-bottom: 1px solid transparent;
      display: flex;
      justify-content: space-between;
      gap: 10px;
      align-items: center;
      background: #fafbff;
    }
    details[open] summary {
      border-bottom-color: var(--line);
    }
    summary::-webkit-details-marker { display: none; }
    .details-body {
      padding: 16px;
      display: grid;
      gap: 14px;
    }
    .table-shell {
      overflow: auto;
      border: 1px solid var(--line);
      border-radius: 14px;
      background: #fff;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      min-width: 860px;
    }
    th, td {
      border-bottom: 1px solid var(--line);
      padding: 10px 12px;
      text-align: left;
      vertical-align: top;
      font-size: 0.88rem;
    }
    th {
      position: sticky;
      top: 0;
      z-index: 2;
      background: #f8fafc;
      color: var(--muted);
      text-transform: uppercase;
      font-size: 0.74rem;
      letter-spacing: 0.08em;
    }
    tbody tr:hover { background: #fafcff; }
    .empty {
      border: 1px dashed var(--line);
      border-radius: 16px;
      padding: 18px;
      color: var(--muted);
      background: #fcfdff;
    }
    pre {
      margin: 0;
      background: #171b23;
      color: #ecf3ff;
      padding: 14px;
      border-radius: 14px;
      overflow: auto;
      font-size: 0.8rem;
      line-height: 1.45;
      white-space: pre-wrap;
      word-break: break-word;
    }
    .footer-note {
      color: var(--muted);
      font-size: 0.78rem;
      text-align: right;
    }
    @media (max-width: 1280px) {
      .layout { grid-template-columns: 1fr; }
      .grid-2, .grid-3, .metrics { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="shell">
    <header class="topbar">
      <div>
        <h1>Operación por agente IA</h1>
        <p>Versión enfocada en leer estados, evaluar confiabilidad, ejecutar solo acciones permitidas y dejar una conclusión operativa por proyecto.</p>
      </div>
      <nav class="nav-links">
        <a href="/">Usuario</a>
        <a href="/admin">Admin / Laboratorio</a>
        <a href="/agent">Agente IA</a>
      </nav>
    </header>

    <section class="layout">
      <aside class="card">
        <div class="card-head">
          <p class="kicker">Inicio rápido</p>
          <h2 class="section-title">Crear u abrir proyecto</h2>
        </div>
        <div class="card-body">
          <label>
            Archivo o lote inicial
            <input id="create-files" type="file" multiple />
          </label>
          <label>
            Nombre del proyecto
            <input id="create-name" type="text" placeholder="Opcional: si lo dejas vacío usamos el nombre del archivo" />
          </label>
          <div class="button-row">
            <button id="create-process-btn" type="button">Procesar archivo / Crear proyecto</button>
          </div>
          <div class="status" id="create-status"></div>
          <div>
            <p class="kicker">Proyectos</p>
            <div id="projects-root" class="project-list"></div>
          </div>
        </div>
      </aside>

      <main class="workspace" id="workspace-root">
        <section class="empty">Abre un proyecto para que el agente pueda evaluar archivos fuente, corridas, normalización y presupuesto usando las acciones disponibles del sistema.</section>
      </main>
    </section>
    <div class="footer-note">App agente · misma lógica del sistema, otra capa de operación</div>
  </div>

  <script>
    const INITIAL_AGENT_PROJECT = "__INITIAL_PROJECT__";
    let currentProject = null;
    let currentBatchPayload = null;
    let currentNormalizationPayload = null;
    let currentBenchmarkPayload = null;
    let currentBudgetPayload = null;
    let currentSettings = null;
    let currentProjects = [];

    const workspaceRoot = document.getElementById("workspace-root");
    const projectsRoot = document.getElementById("projects-root");
    const createFilesInput = document.getElementById("create-files");
    const createNameInput = document.getElementById("create-name");
    const createProcessBtn = document.getElementById("create-process-btn");
    const createStatus = document.getElementById("create-status");

    function escapeHtml(value) {
      return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#39;");
    }

    async function readJsonResponse(response) {
      const text = await response.text();
      try {
        return text ? JSON.parse(text) : {};
      } catch (error) {
        return { detail: text || response.statusText || "Respuesta no JSON" };
      }
    }

    function formatDateTime(value) {
      if (!value) {
        return "Sin fecha";
      }
      try {
        return new Date(value).toLocaleString("es-CO", {
          year: "numeric",
          month: "short",
          day: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
        });
      } catch (error) {
        return String(value);
      }
    }

    function formatNumber(value) {
      if (value === null || value === undefined || value === "") {
        return "—";
      }
      const settings = currentSettings?.regional || {};
      const decimalSeparator = settings.decimal_separator || ",";
      const thousandSeparator = settings.thousand_separator || ".";
      const hideDecimals = settings.hide_decimals !== false;
      const numeric = Number(value);
      if (!Number.isFinite(numeric)) {
        return String(value);
      }
      const decimals = hideDecimals ? 0 : 2;
      const base = numeric.toFixed(decimals);
      let [integerPart, decimalPart] = base.split(".");
      integerPart = integerPart.replace(/\\B(?=(\\d{3})+(?!\\d))/g, thousandSeparator);
      return decimalPart ? `${integerPart}${decimalSeparator}${decimalPart}` : integerPart;
    }

    function currentAiPayload(mode = "base") {
      const ai = currentSettings?.ai || {};
      const configured = Boolean(ai.ai_provider && ai.ai_api_key);
      const payload = {
        ai_available: configured ? "true" : "false",
        ai_manual: "false",
        ai_auto: "true",
        ai_provider: ai.ai_provider || "deepseek",
        ai_api_key: ai.ai_api_key || "",
        ai_model: ai.ai_model || "deepseek-chat",
        ai_base_url: ai.ai_base_url || "https://api.deepseek.com",
        pdf_lab_policy: "deterministic_focused",
      };
      if (mode === "standard") {
        payload.ai_manual = "true";
        payload.pdf_lab_policy = "ai_measured";
      }
      if (mode === "advanced") {
        payload.ai_manual = "true";
        payload.pdf_lab_policy = "ai_aggressive";
      }
      return payload;
    }

    function buildAutomaticRunName(files) {
      const names = (files || []).map((item) => String(item?.name || "").trim()).filter(Boolean);
      const first = names[0] || currentProject?.name || "corrida";
      return first.replace(/\\.[^.]+$/, "");
    }

    function computeAssessment() {
      if (!currentProject) {
        return {
          tone: "pending",
          label: "Sin proyecto",
          nextStep: "Abre un proyecto o crea uno nuevo.",
          reasons: [],
        };
      }
      if (!currentBatchPayload) {
        return {
          tone: "pending",
          label: "Sin resultados cargados",
          nextStep: "Reprocesa el proyecto con sus archivos fuente.",
          reasons: ["El proyecto todavía no tiene una corrida activa visible para el agente."],
        };
      }
      const extractionWarnings = Number(currentBatchPayload?.batch_summary?.warnings_count || 0);
      const extractionErrors = Array.isArray(currentBatchPayload?.errors) ? currentBatchPayload.errors.length : 0;
      const normalizationReview = Number(currentNormalizationPayload?.summary?.review_rows || 0);
      const budgetReview = Number(currentBudgetPayload?.summary?.review_rows || 0);
      const normalizationAlerts = Array.isArray(currentNormalizationPayload?.summary?.reconciliation_alerts) ? currentNormalizationPayload.summary.reconciliation_alerts : [];
      const budgetAlerts = Array.isArray(currentBudgetPayload?.summary?.reconciliation_alerts) ? currentBudgetPayload.summary.reconciliation_alerts : [];
      const warningAlerts = [...normalizationAlerts, ...budgetAlerts].filter((item) => String(item?.severity || "").toLowerCase() === "warning").length;
      const reasons = [];
      if (extractionWarnings) reasons.push(`Extracción dejó ${extractionWarnings} warning(s).`);
      if (extractionErrors) reasons.push(`El lote dejó ${extractionErrors} error(es).`);
      if (normalizationReview) reasons.push(`Normalización dejó ${normalizationReview} fila(s) en revisión.`);
      if (budgetReview) reasons.push(`Presupuesto dejó ${budgetReview} fila(s) en revisión.`);
      if (warningAlerts) reasons.push(`Se detectaron ${warningAlerts} alerta(s) de conciliación.`);

      if (!reasons.length) {
        return {
          tone: "ok",
          label: "Resultado confiable",
          nextStep: "No requiere reproceso. Puedes emitir conclusión o exportar.",
          reasons: ["Las tres etapas quedaron listas sin alertas relevantes."],
        };
      }
      if (extractionErrors || warningAlerts || budgetReview > 0 || normalizationReview > 3) {
        return {
          tone: "warn",
          label: "Resultado con alertas",
          nextStep: "Prueba IA Avanzada o deja el caso en revisión humana.",
          reasons,
        };
      }
      return {
        tone: "warn",
        label: "Resultado usable con observaciones",
        nextStep: "Si buscas mejorar cobertura, prueba IA Estándar.",
        reasons,
      };
    }

    function moduleState(label, ready, details = []) {
      const tone = ready ? "ready" : "pending";
      const title = ready ? "Listo" : "Pendiente";
      return `
        <article class="module-card">
          <div class="module-head">
            <h3>${escapeHtml(label)}</h3>
            <span class="state-pill ${tone}">${ready ? "✓" : "•"} ${escapeHtml(title)}</span>
          </div>
          ${details.length ? `<div class="pill-row">${details.map((item) => `<span class="pill">${escapeHtml(item)}</span>`).join("")}</div>` : '<div class="subtle">Sin datos todavía.</div>'}
        </article>
      `;
    }

    function renderProjectList() {
      if (!currentProjects.length) {
        projectsRoot.innerHTML = '<div class="empty">Todavía no hay proyectos.</div>';
        return;
      }
      projectsRoot.innerHTML = currentProjects.map((project) => {
        const active = currentProject?.project_id === project.project_id;
        const runLabel = `${project.saved_runs || 0} ${(project.saved_runs || 0) === 1 ? "ejecución" : "ejecuciones"}`;
        return `
          <article class="project-item ${active ? "active" : ""}">
            <div>
              <h4>${escapeHtml(project.name)}</h4>
              <div class="meta-line">
                <span class="dot"></span>
                <span>Activo</span>
                <span>•</span>
                <span>${escapeHtml(runLabel)}</span>
              </div>
              <div class="meta-line">
                <span>${escapeHtml(formatDateTime(project.updated_at || project.created_at))}</span>
              </div>
            </div>
            <div class="button-row">
              <button class="secondary" type="button" data-open-project="${escapeHtml(project.project_id)}">Abrir</button>
            </div>
          </article>
        `;
      }).join("");
      projectsRoot.querySelectorAll("[data-open-project]").forEach((button) => {
        button.addEventListener("click", () => {
          const projectId = button.dataset.openProject;
          if (projectId) {
            openProject(projectId);
          }
        });
      });
    }

    function renderSourceFilesBlock() {
      const files = currentProject?.source_files || [];
      return `
        <article class="card">
          <div class="card-head">
            <p class="kicker">Archivos fuente</p>
            <h3 class="section-title">Lote operativo del proyecto</h3>
          </div>
          <div class="card-body">
            <div class="file-list">
              ${files.length ? files.map((file) => `
                <div class="file-item">
                  <div>
                    <strong>${escapeHtml(file.name)}</strong>
                    <div class="meta-line">
                      <span>${escapeHtml(formatDateTime(file.saved_at))}</span>
                      <span>•</span>
                      <span>${escapeHtml(file.size_bytes || 0)} bytes</span>
                    </div>
                  </div>
                  <div class="button-row">
                    <button class="secondary" type="button" data-download-file="${escapeHtml(file.file_id)}">Descargar</button>
                    <button class="secondary" type="button" data-delete-file="${escapeHtml(file.file_id)}">Borrar</button>
                  </div>
                </div>
              `).join("") : '<div class="empty">Este proyecto todavía no tiene archivos fuente guardados.</div>'}
            </div>
            <label>
              Añadir o reemplazar archivos del proyecto
              <input id="agent-source-files" type="file" multiple />
            </label>
            <div class="button-row">
              <button id="agent-upload-files-btn" class="secondary" type="button">Guardar archivos</button>
              <button id="agent-reprocess-btn" type="button">Reprocesar proyecto</button>
              <button id="agent-reprocess-standard-btn" class="secondary" type="button">IA Estándar</button>
              <button id="agent-reprocess-advanced-btn" class="secondary" type="button">IA Avanzada</button>
            </div>
            <div class="status" id="agent-action-status">Usa estas acciones para operar el proyecto con las herramientas ya disponibles en la app.</div>
          </div>
        </article>
      `;
    }

    function renderExtractionEvidence() {
      if (!currentBatchPayload) {
        return '<div class="empty">No hay extracción cargada.</div>';
      }
      const results = currentBatchPayload.results || [];
      const errors = currentBatchPayload.errors || [];
      return `
        <details open>
          <summary><span>Extracción</span><span>${escapeHtml((currentBatchPayload.batch_summary?.entities_extracted || 0) + " entidades")}</span></summary>
          <div class="details-body">
            <div class="table-shell">
              <table>
                <thead>
                  <tr>
                    <th>Archivo</th>
                    <th>Estado</th>
                    <th>Entidades</th>
                    <th>Warnings</th>
                    <th>Filas estructurales</th>
                  </tr>
                </thead>
                <tbody>
                  ${results.map((result) => `
                    <tr>
                      <td>${escapeHtml(result.uploaded_file_name || result.file_name || "-")}</td>
                      <td>${escapeHtml(result.acceptance_summary?.overall_status || "-")}</td>
                      <td>${escapeHtml(result.processing_summary?.entities_extracted || 0)}</td>
                      <td>${escapeHtml(result.processing_summary?.warnings_count || 0)}</td>
                      <td>${escapeHtml(result.processing_summary?.structured_rows_detected || 0)}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
            ${errors.length ? `<pre>${escapeHtml(JSON.stringify(errors, null, 2))}</pre>` : ""}
          </div>
        </details>
      `;
    }

    function renderNormalizationEvidence() {
      if (!currentNormalizationPayload) {
        return '<div class="empty">No hay normalización cargada.</div>';
      }
      const rows = currentNormalizationPayload.rows || [];
      const interestingRows = rows.filter((row) => String(row.estado || "") !== "ready" || (row.notas || []).length).slice(0, 25);
      return `
        <details>
          <summary><span>Normalización</span><span>${escapeHtml((currentNormalizationPayload.summary?.rows_total || 0) + " filas")}</span></summary>
          <div class="details-body">
            ${interestingRows.length ? `
              <div class="table-shell">
                <table>
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Archivo</th>
                      <th>Descripción</th>
                      <th>Estado</th>
                      <th>Notas</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${interestingRows.map((row) => `
                      <tr>
                        <td>${escapeHtml(row.normalized_index || "-")}</td>
                        <td>${escapeHtml(row.file_name || "-")}</td>
                        <td>${escapeHtml(row.nombre_descripcion || "-")}</td>
                        <td>${escapeHtml(row.estado || "-")}</td>
                        <td>${escapeHtml((row.notas || []).join(" • "))}</td>
                      </tr>
                    `).join("")}
                  </tbody>
                </table>
              </div>
            ` : '<div class="empty">No hay filas anómalas en normalización.</div>'}
            <pre>${escapeHtml(JSON.stringify(currentNormalizationPayload.summary || {}, null, 2))}</pre>
          </div>
        </details>
      `;
    }

    function renderBudgetEvidence() {
      if (!currentBudgetPayload) {
        return '<div class="empty">No hay estudio de presupuestos cargado.</div>';
      }
      const rows = currentBudgetPayload.rows || [];
      const interestingRows = rows.filter((row) => (row.notas || []).length || String(row.estado || "") !== "ready").slice(0, 25);
      return `
        <details>
          <summary><span>Presupuesto</span><span>${escapeHtml((currentBudgetPayload.summary?.rows_total || 0) + " filas")}</span></summary>
          <div class="details-body">
            ${interestingRows.length ? `
              <div class="table-shell">
                <table>
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Item</th>
                      <th>Descripción</th>
                      <th>Precio referencia</th>
                      <th>Novedad</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${interestingRows.map((row) => `
                      <tr>
                        <td>${escapeHtml(row.study_index || "-")}</td>
                        <td>${escapeHtml(row.numero_item || "-")}</td>
                        <td>${escapeHtml(row.descripcion_bien_servicio || "-")}</td>
                        <td>${escapeHtml(formatNumber(row.precio_referencia))}</td>
                        <td>${escapeHtml((row.notas || []).join(" • "))}</td>
                      </tr>
                    `).join("")}
                  </tbody>
                </table>
              </div>
            ` : '<div class="empty">No hay novedades por ítem en presupuesto.</div>'}
            <pre>${escapeHtml(JSON.stringify(currentBudgetPayload.summary || {}, null, 2))}</pre>
          </div>
        </details>
      `;
    }

    function renderWorkspace() {
      if (!currentProject) {
        workspaceRoot.innerHTML = '<section class="empty">Abre un proyecto para que el agente pueda operar los módulos.</section>';
        return;
      }
      const assessment = computeAssessment();
      const extractionDetails = currentBatchPayload
        ? [
            `${currentBatchPayload.batch_summary?.files_processed || 0} archivo(s)`,
            `${currentBatchPayload.batch_summary?.entities_extracted || 0} entidad(es)`,
            `${currentBatchPayload.batch_summary?.warnings_count || 0} warning(s)`,
          ]
        : [];
      const normalizationDetails = currentNormalizationPayload
        ? [
            `${currentNormalizationPayload.summary?.rows_total || 0} fila(s)`,
            `${currentNormalizationPayload.summary?.ready_rows || 0} listas`,
            `${currentNormalizationPayload.summary?.review_rows || 0} en revisión`,
          ]
        : [];
      const budgetDetails = currentBudgetPayload
        ? [
            `${currentBudgetPayload.summary?.rows_total || 0} fila(s)`,
            `${currentBudgetPayload.summary?.rows_with_reference || 0} con referencia`,
            `${currentBudgetPayload.summary?.review_rows || 0} en revisión`,
          ]
        : [];

      workspaceRoot.innerHTML = `
        <section class="workspace-header">
          <div class="workspace-topline">
            <div>
              <p class="kicker">Proyecto activo</p>
              <h2>${escapeHtml(currentProject.name)}</h2>
              <p class="subtle">Versión operativa para agente: lee estados, revisa anomalías, actúa con herramientas disponibles y deja una conclusión confiable.</p>
            </div>
            <div class="button-row">
              <button class="secondary" type="button" id="agent-refresh-project-btn">Recargar proyecto</button>
              <button class="secondary" type="button" id="agent-open-latest-run-btn">Abrir última ejecución</button>
            </div>
          </div>
          <div class="metrics">
            <div class="metric"><strong>Estado</strong><span>${escapeHtml(currentProject.status || "active")}</span></div>
            <div class="metric"><strong>Archivos fuente</strong><span>${escapeHtml((currentProject.source_files || []).length)}</span></div>
            <div class="metric"><strong>Ejecuciones</strong><span>${escapeHtml(currentProject.saved_runs || 0)}</span></div>
            <div class="metric"><strong>Última actualización</strong><span style="font-size:1rem">${escapeHtml(formatDateTime(currentProject.updated_at || currentProject.created_at))}</span></div>
          </div>
        </section>

        <section class="grid-2">
          <article class="agent-decision">
            <p class="kicker">Diagnóstico operativo</p>
            <h3 class="decision-title">Conclusión del agente</h3>
            <div class="decision-value ${assessment.tone === "ok" ? "ok" : assessment.tone === "warn" ? "warn" : "pending"}">${escapeHtml(assessment.label)}</div>
            <div class="subtle">${escapeHtml(assessment.nextStep)}</div>
            ${assessment.reasons.length ? `<ul class="list">${assessment.reasons.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>` : ""}
          </article>
          ${renderSourceFilesBlock()}
        </section>

        <section class="grid-3">
          ${moduleState("Extracción", Boolean(currentBatchPayload), extractionDetails)}
          ${moduleState("Normalización", Boolean(currentNormalizationPayload), normalizationDetails)}
          ${moduleState("Presupuesto", Boolean(currentBudgetPayload), budgetDetails)}
        </section>

        <section class="card">
          <div class="card-head">
            <p class="kicker">Evidencia por módulo</p>
            <h3 class="section-title">Lo que ve el agente para decidir</h3>
          </div>
          <div class="card-body">
            ${renderExtractionEvidence()}
            ${renderNormalizationEvidence()}
            ${renderBudgetEvidence()}
          </div>
        </section>
      `;

      document.getElementById("agent-refresh-project-btn")?.addEventListener("click", () => openProject(currentProject.project_id, { preservePayloads: true }));
      document.getElementById("agent-open-latest-run-btn")?.addEventListener("click", () => openLatestSavedRun());
      document.getElementById("agent-upload-files-btn")?.addEventListener("click", uploadFilesToCurrentProject);
      document.getElementById("agent-reprocess-btn")?.addEventListener("click", () => reprocessProject("base"));
      document.getElementById("agent-reprocess-standard-btn")?.addEventListener("click", () => reprocessProject("standard"));
      document.getElementById("agent-reprocess-advanced-btn")?.addEventListener("click", () => reprocessProject("advanced"));
      workspaceRoot.querySelectorAll("[data-download-file]").forEach((button) => {
        button.addEventListener("click", () => {
          const fileId = button.dataset.downloadFile;
          if (fileId) {
            window.open(`/api/projects/${encodeURIComponent(currentProject.project_id)}/source-files/${encodeURIComponent(fileId)}/download`, "_blank");
          }
        });
      });
      workspaceRoot.querySelectorAll("[data-delete-file]").forEach((button) => {
        button.addEventListener("click", async () => {
          const fileId = button.dataset.deleteFile;
          if (!fileId || !currentProject?.project_id) {
            return;
          }
          if (!window.confirm("¿Eliminar este archivo fuente del proyecto?")) {
            return;
          }
          const response = await fetch(`/api/projects/${encodeURIComponent(currentProject.project_id)}/source-files/${encodeURIComponent(fileId)}`, { method: "DELETE" });
          if (response.ok) {
            await openProject(currentProject.project_id, { preservePayloads: true });
          }
        });
      });
    }

    async function loadProjects() {
      const response = await fetch("/api/projects");
      const payload = await readJsonResponse(response);
      currentProjects = payload.projects || [];
      renderProjectList();
    }

    async function loadSettings() {
      const response = await fetch("/api/user-settings");
      const payload = await readJsonResponse(response);
      currentSettings = payload || {};
    }

    function clearPayloads() {
      currentBatchPayload = null;
      currentNormalizationPayload = null;
      currentBenchmarkPayload = null;
      currentBudgetPayload = null;
    }

    async function createAndProcessProject() {
      const files = Array.from(createFilesInput.files || []);
      if (!files.length) {
        createStatus.textContent = "Debes cargar al menos un archivo.";
        createStatus.classList.add("error");
        return;
      }
      createStatus.textContent = "Creando proyecto y procesando lote...";
      createStatus.classList.remove("error");
      createProcessBtn.disabled = true;
      try {
        const sourceName = files[0]?.name || "";
        const createResponse = await fetch("/api/projects", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: createNameInput.value.trim(),
            source_name: sourceName,
          }),
        });
        const projectSummary = await readJsonResponse(createResponse);
        if (!createResponse.ok) {
          throw new Error(projectSummary.detail || "No fue posible crear el proyecto.");
        }
        const uploadForm = new FormData();
        files.forEach((file) => uploadForm.append("files", file));
        const uploadResponse = await fetch(`/api/projects/${encodeURIComponent(projectSummary.project_id)}/source-files`, {
          method: "POST",
          body: uploadForm,
        });
        const uploadPayload = await readJsonResponse(uploadResponse);
        if (!uploadResponse.ok) {
          throw new Error(uploadPayload.detail || "No fue posible guardar los archivos fuente.");
        }
        history.replaceState({}, "", `/agent/${encodeURIComponent(projectSummary.project_id)}`);
        await openProject(projectSummary.project_id, { preservePayloads: false, skipAutoOpen: true });
        await reprocessProject("base", { silentStatus: true });
        createStatus.textContent = "Proyecto creado y procesado correctamente.";
      } catch (error) {
        createStatus.textContent = error.message || "No fue posible procesar el proyecto.";
        createStatus.classList.add("error");
      } finally {
        createProcessBtn.disabled = false;
      }
    }

    async function uploadFilesToCurrentProject() {
      const input = document.getElementById("agent-source-files");
      const files = Array.from(input?.files || []);
      const status = document.getElementById("agent-action-status");
      if (!currentProject?.project_id || !files.length) {
        status.textContent = "Selecciona archivos para guardarlos en el proyecto.";
        status.classList.add("error");
        return;
      }
      status.textContent = "Guardando archivos fuente...";
      status.classList.remove("error");
      const form = new FormData();
      files.forEach((file) => form.append("files", file));
      const response = await fetch(`/api/projects/${encodeURIComponent(currentProject.project_id)}/source-files`, {
        method: "POST",
        body: form,
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        status.textContent = payload.detail || "No fue posible guardar los archivos.";
        status.classList.add("error");
        return;
      }
      status.textContent = "Archivos fuente actualizados.";
      await openProject(currentProject.project_id, { preservePayloads: true });
    }

    async function normalizeCurrent(showStatus = true) {
      if (!currentBatchPayload) {
        return null;
      }
      const response = await fetch("/api/normalize/current", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ payload: currentBatchPayload, number_format: currentSettings?.regional || {} }),
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        throw new Error(payload.detail || "No fue posible normalizar.");
      }
      currentNormalizationPayload = payload;
      return payload;
    }

    async function buildBenchmark(showStatus = true) {
      if (!currentNormalizationPayload) {
        return null;
      }
      const response = await fetch("/api/benchmark/current", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          normalized_payload: currentNormalizationPayload,
          number_format: currentSettings?.regional || {},
          benchmark_mode: "moderado",
          ...currentAiPayload("standard"),
        }),
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        throw new Error(payload.detail || "No fue posible construir benchmark.");
      }
      currentBenchmarkPayload = payload;
      return payload;
    }

    async function buildBudget(showStatus = true) {
      if (!currentNormalizationPayload) {
        return null;
      }
      const response = await fetch("/api/budget-study/current", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          normalized_payload: currentNormalizationPayload,
          benchmark_payload: currentBenchmarkPayload,
          number_format: currentSettings?.regional || {},
        }),
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        throw new Error(payload.detail || "No fue posible construir presupuesto.");
      }
      currentBudgetPayload = payload;
      return payload;
    }

    async function autoSaveCurrentRun() {
      if (!currentProject?.project_id || !currentBatchPayload) {
        return null;
      }
      const response = await fetch("/api/saved-results", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: buildAutomaticRunName(currentProject.source_files || []),
          project_id: currentProject.project_id,
          payload: currentBatchPayload,
          normalized_payload: currentNormalizationPayload,
          benchmark_payload: currentBenchmarkPayload,
          budget_study_payload: currentBudgetPayload,
        }),
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        throw new Error(payload.detail || "No fue posible guardar la ejecución.");
      }
      return payload;
    }

    async function loadSavedRun(runId) {
      const response = await fetch(`/api/saved-results/${encodeURIComponent(runId)}`);
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        throw new Error(payload.detail || "No fue posible cargar la ejecución.");
      }
      currentBatchPayload = payload.payload || null;
      currentNormalizationPayload = payload.normalized_payload || null;
      currentBenchmarkPayload = payload.benchmark_payload || null;
      currentBudgetPayload = payload.budget_study_payload || null;
      if (currentBatchPayload && !currentNormalizationPayload) {
        await normalizeCurrent(false);
      }
      if (currentNormalizationPayload && !currentBenchmarkPayload) {
        await buildBenchmark(false);
      }
      if (currentNormalizationPayload && !currentBudgetPayload) {
        await buildBudget(false);
      }
      renderWorkspace();
    }

    async function openLatestSavedRun() {
      const latestRun = currentProject?.saved_runs_detail?.[0];
      if (!latestRun?.run_id) {
        return;
      }
      await loadSavedRun(latestRun.run_id);
    }

    async function openProject(projectId, options = {}) {
      const preservePayloads = Boolean(options.preservePayloads);
      const skipAutoOpen = Boolean(options.skipAutoOpen);
      const response = await fetch(`/api/projects/${encodeURIComponent(projectId)}`);
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        throw new Error(payload.detail || "No fue posible abrir el proyecto.");
      }
      currentProject = {
        ...payload.project,
        saved_runs_detail: payload.modules?.extraction?.saved_runs || [],
      };
      if (!preservePayloads) {
        clearPayloads();
      }
      history.replaceState({}, "", `/agent/${encodeURIComponent(projectId)}`);
      renderProjectList();
      renderWorkspace();
      if (!skipAutoOpen && !currentBatchPayload && currentProject.saved_runs_detail.length) {
        await openLatestSavedRun();
      }
    }

    async function reprocessProject(mode = "base", options = {}) {
      const status = document.getElementById("agent-action-status");
      if (!currentProject?.project_id) {
        return;
      }
      status.textContent = "Reprocesando proyecto...";
      status.classList.remove("error");
      const aiPayload = currentAiPayload(mode);
      const response = await fetch(`/api/projects/${encodeURIComponent(currentProject.project_id)}/reprocess`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(aiPayload),
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        status.textContent = payload.detail || "No fue posible reprocesar el proyecto.";
        status.classList.add("error");
        return;
      }
      currentBatchPayload = payload;
      await normalizeCurrent(false);
      await buildBenchmark(false);
      await buildBudget(false);
      try {
        await autoSaveCurrentRun();
      } catch (error) {
        status.textContent = `Proyecto reprocesado, pero no se pudo guardar la ejecución: ${error.message}`;
        status.classList.add("error");
      }
      await openProject(currentProject.project_id, { preservePayloads: true, skipAutoOpen: true });
      renderWorkspace();
      status.textContent =
        mode === "advanced"
          ? "Proyecto reprocesado con IA Avanzada."
          : mode === "standard"
            ? "Proyecto reprocesado con IA Estándar."
            : "Proyecto reprocesado con su flujo base.";
      status.classList.remove("error");
    }

    createProcessBtn.addEventListener("click", createAndProcessProject);

    async function init() {
      await loadSettings();
      await loadProjects();
      if (INITIAL_AGENT_PROJECT) {
        try {
          await openProject(INITIAL_AGENT_PROJECT);
        } catch (error) {
          workspaceRoot.innerHTML = `<section class="empty">${escapeHtml(error.message || "No fue posible abrir el proyecto inicial.")}</section>`;
        }
      }
    }

    init();
  </script>
</body>
</html>
"""
    return page.replace("__INITIAL_PROJECT__", safe_project_id)
