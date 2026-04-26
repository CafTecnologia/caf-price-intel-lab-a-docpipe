from __future__ import annotations

import html

_MOJIBAKE_REPLACEMENTS = {
    "Ã¡": "á",
    "Ã©": "é",
    "Ã­": "í",
    "Ã³": "ó",
    "Ãº": "ú",
    "Ã": "Á",
    "Ã‰": "É",
    "Ã": "Í",
    "Ã“": "Ó",
    "Ãš": "Ú",
    "Ã±": "ñ",
    "Ã‘": "Ñ",
    "Ã¼": "ü",
    "Ãœ": "Ü",
    "Ã£": "ã",
    "Ãµ": "õ",
    "Â¿": "¿",
    "Â¡": "¡",
    "Â·": "\u00b7",
    "Ã—": "×",
    "â€¢": "•",
    "â†’": "→",
    "âœ“": "✓",
    "â‹®": "⋮",
    "âˆ’": "−",
    "â€”": "—",
    "â€“": "–",
    "â€¦": "…",
    "Ã‚Â·": "\u00b7",
    "ÃƒÂ¡": "\u00e1",
    "ÃƒÂ©": "\u00e9",
    "ÃƒÂ­": "\u00ed",
    "ÃƒÂ³": "\u00f3",
    "ÃƒÂº": "\u00fa",
    "ÃƒÂ": "\u00c1",
    "Ãƒâ€°": "\u00c9",
    "ÃƒÂ": "\u00cd",
    "Ãƒâ€œ": "\u00d3",
    "ÃƒÅ¡": "\u00da",
    "ÃƒÂ±": "\u00f1",
    "Ãƒâ€˜": "\u00d1",
    "ÃƒÂ¼": "\u00fc",
    "ÃƒÅ“": "\u00dc",
    "Ã‚Â¿": "\u00bf",
    "Ã‚Â¡": "\u00a1",
    "Ã¢â‚¬Â¦": "\u2026",
    "Ã¢â‚¬â€": "\u2014",
    "Ã¢â‚¬â€œ": "\u2013",
    "Ã¢â‚¬Å“": "\u201c",
    "Ã¢â‚¬Â": "\u201d",
    "Ã¢â‚¬Ëœ": "\u2018",
    "Ã¢â‚¬â„¢": "\u2019",
    "Configuraci?n": "Configuraci\u00f3n",
    "configuraci?n": "configuraci\u00f3n",
    "conexi?n": "conexi\u00f3n",
    "organizaci?n": "organizaci\u00f3n",
    "personalizaci?n": "personalizaci\u00f3n",
    "presentaci?n": "presentaci\u00f3n",
    "Aqu?": "Aqu\u00ed",
    "aqu?": "aqu\u00ed",
    "espec?fica": "espec\u00edfica",
    "c?mo": "c\u00f3mo",
    "Todav?a": "Todav\u00eda",
    "todav?a": "todav\u00eda",
    "autom?tica": "autom\u00e1tica",
    "autom?tico": "autom\u00e1tico",
    "Autom?tico": "Autom\u00e1tico",
    "v?lida": "v\u00e1lida",
    "Pa?s": "Pa\u00eds",
    "Bogot?": "Bogot\u00e1",
    "Espa?ol": "Espa\u00f1ol",
    "vac?os": "vac\u00edos",
    "mÃƒÂ³dulo": "m\u00f3dulo",
    "MÃƒÂ³dulo": "M\u00f3dulo",
    "vacÃ­o": "vac\u00edo",
    "automÃ¡ticamente": "autom\u00e1ticamente",
    "estÃ¡": "est\u00e1",
    "VersiÃ³n": "Versi\u00f3n",
    "extracciÃ³n": "extracci\u00f3n",
    "NormalizaciÃ³n": "Normalizaci\u00f3n",
    "presupuestos": "presupuestos",
    "Configuracin": "Configuraci\u00f3n",
    "configuracin": "configuraci\u00f3n",
    "conexin": "conexi\u00f3n",
    "organizacin": "organizaci\u00f3n",
    "personalizacin": "personalizaci\u00f3n",
    "presentacin": "presentaci\u00f3n",
    "Versin": "Versi\u00f3n",
    "versin": "versi\u00f3n",
    "Espaol": "Espa\u00f1ol",
    "extraccin": "extracci\u00f3n",
    "Extraccin": "Extracci\u00f3n",
    "Normalizacin": "Normalizaci\u00f3n",
    "vacos": "vac\u00edos",
    "vaco": "vac\u00edo",
    "Todava": "Todav\u00eda",
    "todava": "todav\u00eda",
    "automtico": "autom\u00e1tico",
    "automtica": "autom\u00e1tica",
    "Submdulo": "Subm\u00f3dulo",
    "Preparacin": "Preparaci\u00f3n",
    "Ejecucin": "Ejecuci\u00f3n",
    "revisin": "revisi\u00f3n",
    "normalizacin": "normalizaci\u00f3n",
    "sala para": "\u00dasala para",
}


def _repair_mojibake(text: str) -> str:
    repaired = text
    for source, target in _MOJIBAKE_REPLACEMENTS.items():
        repaired = repaired.replace(source, target)
    return repaired


def _render_timezone_options() -> str:
    presets = [
        ("Etc/GMT+12", "UTC-12 · Baker Island"),
        ("Pacific/Honolulu", "UTC-10 · Honolulu"),
        ("America/Anchorage", "UTC-9 · Anchorage"),
        ("America/Los_Angeles", "UTC-8 · Los Angeles"),
        ("America/Denver", "UTC-7 · Denver"),
        ("America/Mexico_City", "UTC-6 · Ciudad de México"),
        ("America/Bogota", "UTC-5 · Bogotá"),
        ("America/New_York", "UTC-5 · New York"),
        ("America/Santiago", "UTC-4 · Santiago"),
        ("America/Sao_Paulo", "UTC-3 · São Paulo"),
        ("Atlantic/Azores", "UTC-1 · Azores"),
        ("UTC", "UTC+0 · Coordinated Universal Time"),
        ("Europe/London", "UTC+0 · London"),
        ("Europe/Paris", "UTC+1 · Paris"),
        ("Europe/Madrid", "UTC+1 · Madrid"),
        ("Europe/Athens", "UTC+2 · Athens"),
        ("Africa/Nairobi", "UTC+3 · Nairobi"),
        ("Asia/Dubai", "UTC+4 · Dubai"),
        ("Asia/Karachi", "UTC+5 · Karachi"),
        ("Asia/Dhaka", "UTC+6 · Dhaka"),
        ("Asia/Bangkok", "UTC+7 · Bangkok"),
        ("Asia/Singapore", "UTC+8 · Singapore"),
        ("Asia/Tokyo", "UTC+9 · Tokyo"),
        ("Australia/Sydney", "UTC+10 · Sydney"),
        ("Pacific/Auckland", "UTC+12 · Auckland"),
    ]
    return "\n".join(
        f'<option value="{html.escape(value)}">{html.escape(label)}</option>' for value, label in presets
    )


def render_user_page() -> str:
    timezone_options = _render_timezone_options()
    return _repair_mojibake("""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Workspace de Proyectos · Versión 1.1</title>
  <style>
    :root {
      --bg: #f6f4ef;
      --panel: #fffdf8;
      --ink: #1f2430;
      --muted: #68707d;
      --line: #d7dbe4;
      --primary: #6f6ab0;
      --primary-soft: #ede9ff;
      --accent: #0f766e;
      --warn: #9a3412;
      --shadow: 0 18px 45px rgba(32, 41, 62, 0.08);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", Tahoma, sans-serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top right, rgba(111, 106, 176, 0.12), transparent 26%),
        linear-gradient(180deg, #f5f3ef 0%, #f8f8f6 100%);
    }
    .shell { max-width: 1680px; margin: 0 auto; padding: 24px 18px 44px; }
    .topbar { display: grid; gap: 12px; margin-bottom: 18px; }
    .topbar-utility {
      display: flex;
      justify-content: flex-end;
      align-items: center;
      gap: 12px;
    }
    .topbar-head {
      display: flex;
      justify-content: space-between;
      align-items: stretch;
      gap: 16px;
      flex-wrap: wrap;
    }
    .topbar-main { display: grid; gap: 10px; }
    .eyebrow { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.16em; color: var(--primary); }
    .title { margin: 0; font-size: clamp(1.8rem, 3vw, 2.8rem); line-height: 1.05; }
    .subtle { color: var(--muted); margin: 0; max-width: 70ch; line-height: 1.6; }
    .app-footer {
      margin-top: 24px;
      display: flex;
      justify-content: flex-end;
      align-items: center;
    }
    .version-chip {
      color: #8a90a3;
      font-size: 0.76rem;
      font-weight: 600;
      letter-spacing: 0.01em;
    }
    .context-strip {
      margin: 0;
      flex: 1 1 720px;
      min-width: 0;
    }
    .context-grid {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: stretch;
    }
    .context-block {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px 10px;
      min-width: 0;
      padding: 10px 14px;
      border: 1px solid var(--line);
      border-radius: 14px;
      background: rgba(255, 253, 248, 0.74);
      box-shadow: 0 6px 16px rgba(26, 33, 52, 0.04);
      backdrop-filter: blur(8px);
    }
    .clock-block {
      display: grid;
      gap: 2px;
      align-items: start;
      justify-items: start;
    }
    .clock-date {
      font-size: 0.8rem;
      color: var(--muted);
      font-weight: 500;
    }
    .clock-time {
      font-size: 1.15rem;
      line-height: 1.05;
      font-weight: 800;
      letter-spacing: 0;
    }
    .clock-zone {
      font-size: 0.72rem;
      color: color-mix(in srgb, var(--muted) 86%, white 14%);
      font-weight: 500;
      letter-spacing: 0.01em;
    }
    .context-note {
      margin: 0;
      color: var(--muted);
      font-size: 0.8rem;
      line-height: 1.35;
    }
    .fx-rate-line {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }
    .fx-card-group {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: stretch;
    }
    .fx-card {
      min-width: 180px;
      padding: 8px 12px;
      border: 1px solid color-mix(in srgb, var(--line) 88%, white 12%);
      border-radius: 12px;
      background: rgba(255, 255, 255, 0.72);
      display: grid;
      gap: 4px;
    }
    .fx-card .fx-rate-line {
      gap: 6px;
    }
    .fx-rate-label {
      font-size: 1rem;
      font-weight: 800;
      color: var(--ink);
      text-transform: uppercase;
      letter-spacing: -0.01em;
    }
    .fx-rate-value {
      font-size: 0.98rem;
      font-weight: 700;
      letter-spacing: 0;
    }
    .fx-source-list {
      margin: 0;
      padding-left: 16px;
      color: var(--muted);
      font-size: 0.78rem;
      line-height: 1.35;
    }
    .fx-source-list li + li {
      margin-top: 2px;
    }
    .pill-nav { display: inline-flex; border: 1px solid var(--line); border-radius: 999px; overflow: hidden; background: white; justify-self: end; }
    .pill-nav a { padding: 10px 14px; text-decoration: none; font-weight: 600; color: var(--muted); border-right: 1px solid var(--line); }
    .pill-nav a:last-child { border-right: 0; }
    .pill-nav a.active { background: var(--primary-soft); color: var(--primary); }
    .config-card, .panel {
      background: color-mix(in srgb, var(--panel) 92%, white 8%);
      border: 1px solid var(--line);
      border-radius: 20px;
      box-shadow: var(--shadow);
      min-width: 0;
    }
    .config-card {
      width: min(100%, 620px);
      overflow: visible;
      background: transparent;
      border: 0;
      box-shadow: none;
      flex: 0 0 auto;
      position: relative;
    }
    .config-card > summary {
      list-style: none;
      cursor: pointer;
      padding: 12px 16px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      background: linear-gradient(180deg, #f8f5ee 0%, #fffdf8 100%);
      font-weight: 700;
      border: 1px solid var(--line);
      border-radius: 18px;
      box-shadow: var(--shadow);
    }
    .settings-summary-main {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
    }
    .settings-gear {
      width: 34px;
      height: 34px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border-radius: 50%;
      background: #eef2ff;
      border: 1px solid #d6dbff;
      color: var(--primary);
      font-size: 1.05rem;
      flex: 0 0 auto;
    }
    .settings-summary-copy {
      display: grid;
      gap: 2px;
      min-width: 0;
    }
    .settings-summary-copy small {
      color: var(--muted);
      font-size: 0.8rem;
      font-weight: 600;
    }
    .config-card > summary::-webkit-details-marker { display: none; }
    .config-body, .panel-inner, .workspace-body { padding: 18px; display: grid; gap: 14px; }
    .config-card > .config-body {
      display: none;
      position: fixed;
      inset: 0;
      padding: 24px;
      overflow: auto;
      z-index: 95;
      align-items: flex-start;
      justify-content: center;
      background: rgba(15, 23, 42, 0.22);
      backdrop-filter: blur(8px);
    }
    .config-card[open] > .config-body {
      display: flex;
    }
    .config-modal-panel {
      width: min(760px, calc(100vw - 36px));
      max-height: min(84vh, 860px);
      overflow: auto;
      border: 1px solid var(--line);
      border-radius: 20px;
      background: color-mix(in srgb, var(--panel) 96%, white 4%);
      box-shadow: 0 28px 60px rgba(32, 41, 62, 0.18);
    }
    .config-topbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
    }
    .config-close-btn {
      border: 1px solid var(--line);
      background: white;
      color: var(--muted);
      padding: 8px 12px;
      border-radius: 12px;
      font-weight: 700;
    }
    .config-sections {
      display: grid;
      gap: 14px;
    }
    .config-section-card {
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 16px;
      background: linear-gradient(180deg, #fffdfa 0%, #ffffff 100%);
      display: grid;
      gap: 12px;
    }
    .config-section-head {
      display: grid;
      gap: 4px;
    }
    .config-section-head h3 {
      margin: 0;
      font-size: 1rem;
    }
    .config-section-head p {
      margin: 0;
      color: var(--muted);
      line-height: 1.45;
      font-size: 0.9rem;
    }
    .config-grid-3 {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 14px;
    }
    .layout { display: grid; grid-template-columns: 300px minmax(0, 1fr); gap: 18px; align-items: start; }
    .layout:not(.landing) { grid-template-columns: minmax(0, 1fr); }
    .layout.landing {
      grid-template-columns: minmax(0, 1fr);
      gap: 28px;
    }
    .layout.landing #workspace-header,
    .layout.landing #module-tabs {
      display: none !important;
    }
    .layout:not(.landing) #project-sidebar {
      display: none !important;
    }
    .layout.landing #project-sidebar {
      display: block;
      width: min(760px, 100%);
      justify-self: center;
    }
    .layout.landing > .panel:last-child {
      width: 100%;
    }
    .modal-form-head {
      display: flex;
      justify-content: space-between;
      align-items: start;
      gap: 14px;
    }
    .modal-form-head h3 {
      margin: 0;
      font-size: 1.2rem;
    }
    .modal-form-head p {
      margin: 6px 0 0;
      color: var(--muted);
      line-height: 1.5;
    }
    .modal-close-btn {
      border: 1px solid var(--line);
      background: white;
      color: var(--muted);
      padding: 8px 12px;
      border-radius: 12px;
      font-weight: 700;
    }
    .section-label { margin: 0; text-transform: uppercase; letter-spacing: 0.12em; font-size: 0.75rem; color: var(--muted); font-weight: 700; }
    label { display: grid; gap: 8px; font-size: 0.94rem; font-weight: 600; }
    input[type="text"], input[type="password"], select {
      width: 100%;
      padding: 11px 13px;
      border: 1px solid var(--line);
      border-radius: 14px;
      background: white;
      font: inherit;
      color: var(--ink);
    }
    input[type="file"] { width: 100%; padding: 13px; border-radius: 16px; border: 1px dashed #b7bdcb; background: #fbfbff; }
    button {
      border: 0;
      border-radius: 12px;
      padding: 11px 14px;
      font: inherit;
      font-weight: 700;
      cursor: pointer;
      background: var(--primary);
      color: white;
      position: relative;
      overflow: hidden;
      transition: transform 0.14s ease, box-shadow 0.18s ease, background-color 0.18s ease, border-color 0.18s ease, opacity 0.18s ease;
    }
    button.btn-feedback-tap {
      transform: translateY(1px) scale(0.992);
    }
    button.btn-feedback-working {
      padding-right: 38px;
    }
    button.btn-feedback-working::after {
      content: "";
      position: absolute;
      right: 12px;
      top: 50%;
      width: 14px;
      height: 14px;
      margin-top: -7px;
      border-radius: 999px;
      border: 2px solid rgba(255, 255, 255, 0.28);
      border-top-color: currentColor;
      animation: spin 0.7s linear infinite;
      pointer-events: none;
    }
    button.secondary { background: white; color: var(--ink); border: 1px solid var(--line); }
    .button-row { display: flex; flex-wrap: wrap; gap: 10px; }
    .note:empty,
    .status:empty {
      display: none;
    }
    .processing-indicator {
      display: none;
      align-items: center;
      gap: 10px;
      padding: 10px 12px;
      border-radius: 14px;
      border: 1px solid #d8dde9;
      background: linear-gradient(180deg, #fbfcff 0%, #f5f8ff 100%);
      color: var(--muted);
      font-size: 0.9rem;
    }
    .processing-indicator.active { display: inline-flex; }
    .processing-ring {
      width: 18px;
      height: 18px;
      border-radius: 50%;
      border: 2px solid #d8def3;
      border-top-color: var(--primary);
      animation: spin 0.9s linear infinite;
      flex: 0 0 auto;
    }
    .processing-indicator strong {
      color: var(--ink);
      font-size: 0.88rem;
    }
    .processing-indicator small {
      display: block;
      color: var(--muted);
      font-size: 0.78rem;
    }
    @keyframes spin {
      to { transform: rotate(360deg); }
    }
    .project-list { display: grid; gap: 10px; }
    .project-card { padding: 14px; border-radius: 16px; background: #fbfaf8; border: 1px solid var(--line); cursor: pointer; }
    .project-card.active { border-color: #9d98da; background: linear-gradient(180deg, #f8f6ff 0%, #ffffff 100%); }
    .project-card-head { display: flex; justify-content: space-between; align-items: start; gap: 10px; }
    .project-name { margin: 0 0 6px; font-size: 1rem; font-weight: 700; }
    .project-meta { color: var(--muted); font-size: 0.86rem; display: flex; gap: 10px; flex-wrap: wrap; }
    .project-card.welcome-card {
      cursor: default;
      padding: 14px;
      border-radius: 18px;
      background: linear-gradient(180deg, #fffdfa 0%, #ffffff 100%);
      box-shadow: 0 8px 18px rgba(26, 33, 52, 0.05);
      display: grid;
      gap: 12px;
    }
    .project-card-actions {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      margin-top: 10px;
      flex-wrap: wrap;
    }
    .welcome-shell {
      display: grid;
      gap: 24px;
    }
    .welcome-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
    }
    .welcome-projects {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 250px));
      gap: 14px;
      align-items: start;
    }
    .welcome-card .project-name {
      font-size: 0.95rem;
      margin-bottom: 4px;
    }
    .welcome-card .project-meta {
      font-size: 0.8rem;
      gap: 8px;
    }
    .welcome-card .card-copy {
      font-size: 0.82rem;
      line-height: 1.35;
      flex: 1 1 100%;
    }
    .welcome-card .button-row,
    .welcome-card .project-card-actions {
      margin-top: 0;
    }
    .welcome-card-status {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      color: var(--muted);
      font-size: 0.83rem;
      font-weight: 600;
    }
    .status-dot {
      width: 9px;
      height: 9px;
      border-radius: 50%;
      background: #16a34a;
      box-shadow: 0 0 0 4px rgba(22, 163, 74, 0.12);
      flex: 0 0 auto;
    }
    .project-kebab-btn {
      border: 1px solid #e1e6f2;
      background: #ffffff;
      color: var(--muted);
      width: 34px;
      height: 34px;
      border-radius: 12px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 1.05rem;
      line-height: 1;
      cursor: pointer;
      box-shadow: 0 4px 12px rgba(26, 33, 52, 0.05);
    }
    .project-kebab-btn:hover {
      background: #f7f7fb;
      color: var(--ink);
    }
    .project-menu-wrap {
      position: relative;
      flex: 0 0 auto;
    }
    .project-menu {
      position: absolute;
      top: calc(100% + 8px);
      right: 0;
      min-width: 170px;
      padding: 8px;
      border: 1px solid #e1e6f2;
      border-radius: 14px;
      background: #ffffff;
      box-shadow: 0 16px 28px rgba(26, 33, 52, 0.14);
      display: none;
      z-index: 12;
    }
    .project-menu.open {
      display: grid;
      gap: 6px;
    }
    .project-menu-item {
      width: 100%;
      border: 0;
      background: transparent;
      color: #9a3412;
      text-align: left;
      padding: 10px 12px;
      border-radius: 10px;
      font-size: 0.88rem;
      font-weight: 700;
      cursor: pointer;
    }
    .project-menu-item:hover {
      background: #fff1ed;
    }
    .search-shell {
      margin-bottom: 14px;
    }
    .search-input {
      width: 100%;
      border-radius: 14px;
      border: 1px solid #dde3ef;
      background: #ffffff;
      padding: 12px 14px;
      font: inherit;
      color: var(--ink);
      box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.03);
    }
    .search-input::placeholder {
      color: #8b93a4;
    }
    .welcome-empty {
      padding: 26px 22px;
      border: 1px dashed #d7dbe4;
      border-radius: 18px;
      background: linear-gradient(180deg, #fffdfa 0%, #ffffff 100%);
      color: var(--muted);
    }
    .danger-btn { background: #fff1ed; color: #9a3412; border: 1px solid #f6c8bb; }
    .workspace-header { padding: 22px; border-bottom: 1px solid var(--line); display: grid; gap: 14px; }
    .workspace-heading-row {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 16px;
      flex-wrap: wrap;
    }
    .workspace-title { margin: 0; font-size: clamp(1.6rem, 2.7vw, 2.5rem); line-height: 1.12; }
    .workspace-meta, .summary-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; }
    .workspace-top-actions { display: flex; justify-content: flex-end; gap: 10px; flex-wrap: wrap; }
    .mini-metric, .metric, .config-status {
      padding: 12px 14px;
      border-radius: 14px;
      background: #fbfbff;
      border: 1px solid #e3e5f3;
    }
    .mini-metric strong, .metric strong { display: block; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); margin-bottom: 6px; }
    .mini-metric span, .metric span { font-size: 1.1rem; font-weight: 700; }
    .project-processing-summary {
      display: none;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      padding: 14px 16px;
      border-radius: 16px;
      border: 1px solid #dde3ef;
      background: linear-gradient(180deg, #fbfcff 0%, #f6f8ff 100%);
    }
    .project-processing-summary.active {
      display: flex;
      flex-wrap: wrap;
    }
    .project-processing-main {
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 280px;
      flex: 1 1 320px;
    }
    .project-processing-copy strong {
      display: block;
      color: var(--ink);
      font-size: 0.95rem;
      margin-bottom: 3px;
    }
      .project-processing-copy small {
        display: block;
        color: var(--muted);
        font-size: 0.82rem;
      }
      .processing-elapsed {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        margin-top: 6px;
        padding: 4px 8px;
        border-radius: 999px;
        border: 1px solid #dde3ef;
        background: #ffffff;
        color: var(--muted);
        font-size: 0.76rem;
        font-weight: 700;
        letter-spacing: 0.01em;
      }
    .project-stage-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      justify-content: flex-end;
      flex: 1 1 360px;
    }
    .project-stage-pill {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 7px 10px;
      border-radius: 999px;
      border: 1px solid #dde3ef;
      background: #ffffff;
      color: var(--muted);
      font-size: 0.82rem;
      font-weight: 700;
    }
    .project-stage-pill.ready {
      color: #166534;
      border-color: #cce9d3;
      background: #f4fbf6;
    }
    .project-stage-pill.processing {
      color: #5b54b6;
      border-color: #d8d2ff;
      background: #f6f4ff;
    }
    .project-stage-pill.available {
      color: #6b7280;
    }
    .project-stage-pill .stage-mark {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 16px;
      height: 16px;
      border-radius: 50%;
      background: #eef2ff;
      color: #6b7280;
      font-size: 0.72rem;
      line-height: 1;
      flex: 0 0 auto;
    }
    .project-stage-pill .stage-mark.stage-spinner {
      background: transparent;
      color: transparent;
      border: 2px solid #d8def3;
      border-top-color: var(--primary);
      animation: spin 0.9s linear infinite;
    }
    .project-stage-pill.ready .stage-mark {
      background: #dcfce7;
      color: #166534;
    }
    .project-stage-pill.processing .stage-mark {
      background: #ece9ff;
      color: #5b54b6;
    }
    /* Ajuste visual: la fila superior ahora se percibe como flujo de solo lectura */
    .module-tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      padding: 2px 22px 18px;
      align-items: center;
      border-bottom: 1px solid #eceff6;
    }
    .module-tab {
      padding: 0;
      border: 0;
      background: none;
      color: #9098aa;
      font-weight: 700;
      font-size: 0.9rem;
      letter-spacing: 0.01em;
    }
    .module-tab.active { color: #5f6880; }
    .module-tab.soon { opacity: 0.56; }
    .module-tab:not(:last-child)::after {
      content: "→";
      margin-left: 12px;
      color: #c0c7d5;
    }
    .workspace-nav {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      padding: 0 22px 18px;
    }
    .workspace-nav-btn {
      border-radius: 14px;
      padding: 12px 16px;
      border: 1px solid var(--line);
      background: #fff;
      color: var(--muted);
      font-weight: 700;
      display: inline-flex;
      align-items: center;
      gap: 10px;
    }
    .workspace-nav-btn.active {
      background: linear-gradient(180deg, #eef2ff 0%, #f8f7ff 100%);
      border-color: #b8b2f1;
      color: var(--primary);
      box-shadow: inset 0 0 0 1px rgba(111, 106, 176, 0.08);
    }
    .workspace-nav-btn .nav-stage-status {
      width: 16px;
      height: 16px;
      border-radius: 50%;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex: 0 0 auto;
    }
    .workspace-nav-btn .nav-stage-status.ready {
      background: #dcfce7;
      color: #166534;
      font-size: 0.78rem;
      font-weight: 800;
    }
    .workspace-nav-btn .nav-stage-status.processing {
      border: 2px solid #d8def3;
      border-top-color: var(--primary);
      animation: spin 0.9s linear infinite;
    }
    .workspace-nav-btn .nav-stage-status.pending,
    .workspace-nav-btn .nav-stage-status.available {
      border: 2px solid #d8dde9;
      background: #ffffff;
    }
    .workspace-nav-btn .nav-stage-status.available {
      border-color: #cfd7ea;
      background: #f8fafc;
    }
    .workspace-nav-btn .nav-stage-status.review {
      background: #fff1d8;
      color: #986300;
      font-size: 0.76rem;
      font-weight: 800;
    }
    .workspace-pane {
      display: none;
      gap: 16px;
      align-content: start;
    }
    .workspace-pane.active { display: grid; }
    .hero-card, .action-card, .stage-card, .saved-card {
      border: 1px solid var(--line);
      border-radius: 18px;
      background: linear-gradient(180deg, #fffdfa 0%, #ffffff 100%);
      padding: 18px;
      box-shadow: 0 10px 24px rgba(26, 33, 52, 0.05);
    }
    .hero-card {
      display: grid;
      gap: 14px;
      background:
        radial-gradient(circle at top right, rgba(111, 106, 176, 0.08), transparent 24%),
        linear-gradient(180deg, #fffdf9 0%, #ffffff 100%);
    }
    .hero-title {
      margin: 0;
      font-size: 1.15rem;
      font-weight: 800;
    }
    .hero-subtitle {
      margin: 0;
      color: var(--muted);
      line-height: 1.6;
    }
    .hero-grid, .stage-grid, .saved-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 14px;
    }
    .stage-card h3, .saved-card h3, .action-card h3 {
      margin: 0 0 8px;
      font-size: 1rem;
    }
    .card-kicker {
      margin: 0 0 6px;
      font-size: 0.75rem;
      text-transform: uppercase;
      letter-spacing: 0.12em;
      color: var(--muted);
      font-weight: 700;
    }
    .card-copy {
      margin: 0;
      color: var(--muted);
      line-height: 1.55;
    }
    .process-grid {
      display: grid;
      grid-template-columns: minmax(280px, 320px) minmax(0, 1fr);
      gap: 20px;
      align-items: start;
    }
    .process-grid > .module-header-card,
    .process-grid > .module-frame {
      grid-column: 1 / -1;
    }
    .module-frame {
      display: grid;
      gap: 14px;
    }
    .result-frame {
      display: grid;
      gap: 16px;
    }
    .result-section-title {
      margin: 0;
      font-size: 1rem;
      font-weight: 800;
    }
    .detail-note {
      margin: 0;
      color: var(--muted);
      line-height: 1.55;
    }
    .inline-stats {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }
    .inline-stat {
      display: inline-flex;
      gap: 8px;
      align-items: center;
      padding: 8px 11px;
      border-radius: 999px;
      border: 1px solid #e5e7f3;
      background: #fbfbff;
      color: var(--muted);
      font-size: 0.86rem;
      font-weight: 700;
    }
    .data-preview {
      display: grid;
      gap: 12px;
    }
    .saved-card .button-row, .stage-card .button-row { margin-top: 10px; }
    .stage-card {
      min-height: 104px;
      display: grid;
      align-content: start;
      gap: 10px;
    }
    .stage-card h3 {
      margin: 0;
    }
    .stage-status {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-weight: 700;
      color: var(--ink);
    }
    .stage-status-dot {
      width: 18px;
      height: 18px;
      border-radius: 999px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 0.8rem;
      font-weight: 900;
      line-height: 1;
      flex: 0 0 auto;
      border: 1px solid var(--line);
      color: var(--muted);
      background: #f3f4f6;
    }
    .stage-status.ready .stage-status-dot {
      background: #e8f7ee;
      border-color: #bde5ca;
      color: #1f8a47;
    }
    .stage-status.available .stage-status-dot {
      background: #eef2ff;
      border-color: #cfd7ff;
      color: var(--primary);
    }
    details.box, details.file-card { border: 1px solid var(--line); border-radius: 18px; background: #fffdf8; overflow: hidden; }
    details.box > summary, details.file-card > summary {
      list-style: none;
      cursor: pointer;
      padding: 16px 18px;
      background: linear-gradient(180deg, #f7f3ea 0%, #fffdf8 100%);
      display: flex;
      justify-content: space-between;
      gap: 14px;
      align-items: center;
      font-weight: 700;
    }
    summary::-webkit-details-marker { display: none; }
    .box-body, .file-card-body { padding: 16px 18px 18px; display: grid; gap: 14px; }
    .table-shell { overflow: auto; border: 1px solid var(--line); border-radius: 16px; background: white; }
    table { border-collapse: collapse; width: 100%; min-width: 720px; table-layout: auto; }
    th, td { padding: 12px 14px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; font-size: 0.92rem; white-space: normal; word-break: break-word; }
    th { background: #f2f1f8; color: var(--muted); text-transform: uppercase; font-size: 0.76rem; letter-spacing: 0.08em; }
    .budget-table { min-width: 2360px; width: max-content; table-layout: auto; }
    .budget-table th,
    .budget-table td { padding: 9px 11px; font-size: 0.88rem; min-width: 92px; }
    .budget-table th { position: sticky; top: 0; z-index: 6; background: #ffffff; box-shadow: 0 1px 0 #e5e7f3; }
    .budget-table tbody tr:hover { background: #f8fafc; }
    .budget-table td.compact-cell { vertical-align: middle; white-space: nowrap; }
    .budget-table td.expandable-col { min-width: 260px; max-width: 520px; }
    .budget-table td.notes-col { min-width: 280px; max-width: 460px; }
    .budget-table th.resizable {
      position: sticky;
    }
    .budget-table th[data-column-key="descripcion_bien_servicio"],
    .budget-table th[data-column-key="novedad"] {
      min-width: 280px;
    }
    .budget-table th[data-column-key="file_name"] {
      min-width: 180px;
    }
    .budget-table th[data-column-key="porcentaje_maximo_a_subir"],
    .budget-table th[data-column-key="aumento_ganancia_pct"],
    .budget-table th[data-column-key="precio_oferta_unit"],
    .budget-table th[data-column-key="precio_oferta_total"] {
      min-width: 130px;
    }
    .table-resize-handle {
      position: absolute;
      top: 0;
      right: -4px;
      width: 10px;
      height: 100%;
      cursor: col-resize;
      user-select: none;
      touch-action: none;
      z-index: 8;
    }
    .table-resize-handle::after {
      content: "";
      position: absolute;
      top: 22%;
      bottom: 22%;
      left: 50%;
      width: 2px;
      transform: translateX(-50%);
      border-radius: 999px;
      background: rgba(148, 163, 184, 0.45);
    }
    /* Ajuste visual: números financieros alineados y con espaciado tabular */
    .numeric-cell, .budget-table th.numeric-cell {
      text-align: right;
      font-variant-numeric: tabular-nums;
      font-feature-settings: "tnum" 1;
    }
    .clamp-2 {
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
      line-height: 1.45;
      max-height: calc(1.45em * 2);
      word-break: break-word;
    }
    .muted-help-card {
      background: linear-gradient(180deg, #f7f8fb 0%, #fdfdff 100%);
      border-color: #e6e9f2;
      box-shadow: none;
    }
    /* Ajuste visual: cinta de totales con más peso y foco en total referencia */
    .budget-summary-strip {
      padding: 16px;
      border: 1px solid #e3e6ef;
      border-radius: 16px;
      background: linear-gradient(180deg, #fafbfe 0%, #ffffff 100%);
    }
    .budget-summary-strip .metric {
      background: #ffffff;
    }
    .budget-summary-strip .budget-total-metric {
      background: linear-gradient(180deg, #f7f8ff 0%, #ffffff 100%);
      border-color: #d9def4;
    }
    .budget-summary-strip .budget-total-metric span {
      font-size: 1.18rem;
      font-weight: 800;
      color: #1f2430;
    }
    .budget-toolbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      padding: 12px 14px;
      border: 1px solid var(--line);
      border-radius: 16px;
      background: linear-gradient(180deg, #fbfaf6 0%, #fff 100%);
    }
    .budget-percent-input {
      width: 100%;
      min-width: 86px;
      padding: 7px 10px;
      border: 1px solid var(--line);
      border-radius: 10px;
      background: #fff;
      color: var(--ink);
      font: inherit;
      text-align: right;
      font-variant-numeric: tabular-nums;
    }
    .budget-percent-input:disabled {
      background: #f8fafc;
      color: #9aa3b4;
      cursor: not-allowed;
    }
    .budget-percent-input-wrap {
      display: grid;
      gap: 4px;
      justify-items: stretch;
      min-width: 96px;
    }
    .budget-percent-hint {
      font-size: 0.72rem;
      color: var(--muted);
      white-space: normal;
      line-height: 1.25;
      text-align: right;
    }
    .budget-sort-btn {
      display: inline-flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      padding: 0;
      border: 0;
      background: none;
      color: inherit;
      font: inherit;
      font-weight: inherit;
      text-transform: inherit;
      letter-spacing: inherit;
      cursor: pointer;
      width: 100%;
      line-height: 1.25;
      text-align: left;
    }
    .budget-sort-icon {
      font-size: 0.72rem;
      opacity: 0.8;
    }
    .module-header-card {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
    }
    .module-header-copy {
      display: grid;
      gap: 4px;
    }
    .module-header-copy h3 {
      margin: 0;
    }
    .module-header-status {
      min-height: 0;
      font-size: 0.85rem;
      color: var(--muted);
    }
    .result-toolbar {
      display: flex;
      justify-content: flex-end;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      padding: 12px 14px;
      border: 1px solid var(--line);
      border-radius: 16px;
      background: linear-gradient(180deg, #fbfaf6 0%, #fff 100%);
    }
    .budget-expandable {
      display: grid;
      gap: 6px;
      min-width: 0;
    }
    .budget-expandable-content {
      min-width: 0;
      white-space: normal;
      word-break: break-word;
      overflow: hidden;
      line-height: 1.45;
      max-height: 2.8em;
    }
    .budget-expandable-content.notes {
      font-size: 0.82rem;
      color: var(--muted);
      max-height: 2.4em;
    }
    .budget-expandable-content.expanded {
      max-height: none;
    }
    .budget-expandable-toggle {
      padding: 0;
      border: 0;
      background: none;
      color: var(--primary);
      font-size: 0.78rem;
      font-weight: 700;
      cursor: pointer;
      justify-self: start;
    }
    .budget-note-empty {
      color: var(--muted);
      font-size: 0.82rem;
      font-style: italic;
    }
    .budget-detail-btn {
      padding: 7px 12px;
      border-radius: 12px;
      border: 1px solid var(--line);
      background: #fff;
      color: var(--ink);
      font-weight: 700;
      font-size: 0.8rem;
      cursor: pointer;
    }
    .budget-detail-modal {
      position: fixed;
      inset: 0;
      display: none;
      align-items: center;
      justify-content: center;
      padding: 24px;
      background: rgba(15, 23, 42, 0.28);
      z-index: 70;
    }
    .budget-detail-modal.open {
      display: flex;
    }
    .budget-detail-dialog {
      width: min(1100px, 100%);
      max-height: 88vh;
      overflow: auto;
      border-radius: 22px;
      border: 1px solid var(--line);
      background: #fffdf9;
      box-shadow: 0 28px 60px rgba(15, 23, 42, 0.18);
      padding: 20px;
      display: grid;
      gap: 16px;
    }
    .budget-detail-head {
      display: flex;
      justify-content: space-between;
      align-items: start;
      gap: 18px;
    }
    .budget-detail-head h3 {
      margin: 0;
      font-size: 1.08rem;
    }
    .budget-detail-meta {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 8px;
    }
    .budget-detail-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 14px;
    }
    .budget-detail-card {
      border: 1px solid var(--line);
      border-radius: 16px;
      background: linear-gradient(180deg, #fffdfa 0%, #ffffff 100%);
      padding: 14px;
      display: grid;
      gap: 10px;
    }
    .budget-detail-card h4 {
      margin: 0;
      font-size: 0.95rem;
    }
    .budget-detail-card pre {
      margin: 0;
      background: #171b23;
      color: #ebf3ff;
      border-radius: 12px;
      padding: 12px;
      overflow: auto;
      max-height: 360px;
      font-size: 0.79rem;
      line-height: 1.45;
      white-space: pre-wrap;
      word-break: break-word;
    }
    .badge { display: inline-flex; align-items: center; border-radius: 999px; padding: 4px 10px; font-size: 0.8rem; font-weight: 700; background: #eef1f7; color: var(--muted); }
    .badge.accepted, .badge.usable_full, .badge.group_header { background: #dff3ed; color: #0f665e; }
    .badge.partial_review, .badge.usable_partial, .badge.continuation_row { background: #fff1d8; color: #986300; }
    .badge.rejected, .badge.not_usable, .badge.noise_row { background: #fde5dd; color: #9a3412; }
    .badge.item_row { background: #e7ebff; color: #4b49a8; }
    /* Ajuste visual: en la tabla financiera el estado pasa a segundo plano */
    .budget-table .badge {
      padding: 0;
      border-radius: 0;
      background: none !important;
      color: #7d8598 !important;
      font-size: 0.76rem;
      font-weight: 600;
      opacity: 0.88;
    }
    .pill { display: inline-flex; gap: 6px; border-radius: 999px; padding: 5px 9px; background: #f7f4ec; border: 1px solid #e7decd; font-size: 0.84rem; margin: 4px 6px 0 0; }
    .status { min-height: 24px; color: var(--muted); font-size: 0.94rem; }
    .status.error { color: var(--warn); }
    .empty { border: 1px dashed var(--line); border-radius: 16px; padding: 18px; color: var(--muted); background: #faf9f5; font-style: italic; }
    .note { padding: 14px; border-radius: 14px; background: #edf8f5; color: #0c5a52; border: 1px solid #bfe5db; line-height: 1.5; }
    .warning-note { background: #fff7e8; color: #7c4a03; border-color: #efd8ae; }
    .split { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
    /* Visual refresh: dropzone, búsqueda y tarjetas compactas de proyectos */
    .file-dropzone {
      position: relative;
      display: grid;
      justify-items: center;
      gap: 10px;
      padding: 34px 20px;
      border-radius: 20px;
      border: 1.5px dashed #cfd7ea;
      background: linear-gradient(180deg, #fcfbff 0%, #f8fafc 100%);
      text-align: center;
      cursor: pointer;
      transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
    }
    .file-dropzone:hover,
    .file-dropzone:focus-within {
      border-color: #a79ff3;
      box-shadow: 0 10px 24px rgba(111, 106, 176, 0.12);
      transform: translateY(-1px);
    }
    .file-dropzone input[type="file"] {
      position: absolute;
      inset: 0;
      opacity: 0;
      cursor: pointer;
    }
    .dropzone-icon {
      width: 48px;
      height: 48px;
      border-radius: 16px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      background: #eef2ff;
      border: 1px solid #d7dcff;
      color: var(--primary);
      font-size: 1.35rem;
      box-shadow: inset 0 0 0 1px rgba(255,255,255,0.45);
    }
    .dropzone-title {
      font-size: 1rem;
      font-weight: 700;
      letter-spacing: -0.01em;
    }
    .dropzone-caption {
      max-width: 34ch;
      color: var(--muted);
      font-size: 0.84rem;
      line-height: 1.45;
    }
    pre { margin: 0; background: #171b23; color: #ebf3ff; border-radius: 16px; padding: 16px; overflow: auto; max-height: 420px; font-size: 0.88rem; white-space: pre-wrap; word-break: break-word; }
    @media (max-width: 1080px) {
      .layout, .split { grid-template-columns: 1fr; }
      .process-grid { grid-template-columns: 1fr; }
      .topbar-utility { justify-content: flex-start; }
      .topbar-head { display: grid; gap: 12px; }
      .pill-nav { justify-self: start; }
      .config-grid-3 { grid-template-columns: 1fr; }
      .context-grid { display: grid; }
      .context-block {
        border-right: 0;
        padding-right: 0;
        width: 100%;
      }
    }
  </style>
</head>
<body>
  <div class="shell">
    <div class="topbar">
      <div class="topbar-utility">
        <div class="pill-nav">
          <a href="/" class="active" id="nav-user-link">Usuario</a>
          <a href="/admin" id="nav-admin-link">Admin / Laboratorio</a>
        </div>
      </div>

      <div class="topbar-head">
        <section class="context-strip">
          <div class="context-grid">
            <div class="context-block clock-block">
              <div id="context-clock-time" class="clock-time">--:--:--</div>
              <div id="context-clock-date" class="clock-date">Cargando fecha?</div>
              <div id="context-timezone-pill" class="clock-zone">--</div>
            </div>

            <div class="context-block">
              <span id="fx-target-pill" class="badge">COP</span>
              <div class="fx-card-group">
                <div class="fx-card">
                  <div class="fx-rate-line">
                    <span class="fx-rate-label">1 USD =</span>
                  </div>
                  <div class="fx-rate-value" id="fx-usd-value">--</div>
                </div>
                <div class="fx-card">
                  <div class="fx-rate-line">
                    <span class="fx-rate-label">1 EUR =</span>
                  </div>
                  <div class="fx-rate-value" id="fx-eur-value">--</div>
                </div>
              </div>
            </div>
          </div>
        </section>
          <details class="config-card" id="general-settings-card">
            <summary>
              <span class="settings-summary-main">
                <span class="settings-gear">&#9881;</span>
                <span class="settings-summary-copy">
                  <span id="general-settings-title">Configuraci?n general</span>
                <small id="general-settings-subtitle">Preferencias personales, regionales y conexi?n IA</small>
              </span>
              </span>
              <span id="general-settings-pill" class="badge">Sin guardar</span>
            </summary>
            <div class="config-body">
              <div class="config-modal-panel">
              <div class="config-topbar">
                <div class="note" id="general-settings-note">Aqu? defines la configuraci?n espec?fica del usuario. Se guarda por secciones para que la app recuerde c?mo quieres trabajar y c?mo quieres ver los datos.</div>
                <button id="close-general-settings-btn" class="config-close-btn" type="button">Ã— Cerrar</button>
              </div>
              <div class="config-sections">
              <section class="config-section-card">
                <div class="config-section-head">
                  <h3>Configuración IA de extracción y normalización</h3>
                  <p>Esta configuración controla solo extracción y normalización. No usa la clave de Benchmark; cada proveedor necesita su propia API key.</p>
                </div>
                <div class="summary-grid">
                  <div class="metric"><strong>Modo por defecto</strong><span>Autom?tico</span></div>
                  <div class="metric"><strong>Proveedor</strong><span><select id="user-ai-provider"><option value="disabled">Desactivado</option><option value="deepseek">DeepSeek</option><option value="gemini">Gemini</option><option value="openai">OpenAI</option><option value="claude">Claude</option></select></span></div>
                </div>
                <div class="split">
                  <label>API Key
                    <input id="user-ai-api-key" type="password" placeholder="Pega aquí una nueva API key si quieres reemplazar la guardada" autocomplete="off" />
                  </label>
                  <label>Modelo
                    <input id="user-ai-model" type="text" value="deepseek-chat" />
                  </label>
                </div>
                <label>Base URL
                  <input id="user-ai-base-url" type="text" value="https://api.deepseek.com" />
                </label>
                <div class="button-row">
                  <button id="test-ai-btn" class="secondary" type="button">Probar conexi?n IA</button>
                </div>
                <div id="ai-config-status" class="config-status">Todavía no hay una configuración IA cargada. Puedes usar DeepSeek, Gemini, OpenAI o Claude para extracción/normalización.</div>
              </section>

              <section class="config-section-card">
                <div class="config-section-head">
                  <h3>Rescate PDF con Docling</h3>
                  <p>Servicio externo/local opcional solo para PDF. Si la extracción queda débil, la app puede pedirle a Docling tablas y convertirlas al formato interno.</p>
                </div>
                <div class="summary-grid">
                  <div class="metric"><strong>Estado</strong><span><label><input id="pdf-rescue-enabled" type="checkbox" /> Activado</label></span></div>
                  <div class="metric"><strong>Proveedor</strong><span>Docling Serve</span></div>
                </div>
                <label>URL de Docling Serve
                  <input id="docling-base-url" type="text" value="http://127.0.0.1:5001" />
                </label>
                <div class="split">
                  <label>API Key opcional
                    <input id="docling-api-key" type="password" placeholder="Solo si tu Docling Serve la exige" autocomplete="off" />
                  </label>
                  <label>Timeout segundos
                    <input id="docling-timeout-seconds" type="text" value="120" />
                  </label>
                </div>
                <div class="split">
                  <label>OCR
                    <select id="docling-ocr-mode">
                      <option value="auto">Auto</option>
                      <option value="on">Encendido</option>
                      <option value="force">Forzar OCR</option>
                      <option value="off">Apagado</option>
                    </select>
                  </label>
                  <label>Tablas
                    <select id="docling-table-mode">
                      <option value="accurate">Preciso</option>
                      <option value="fast">Rápido</option>
                    </select>
                  </label>
                </div>
                <div class="button-row">
                  <button id="test-pdf-rescue-btn" class="secondary" type="button">Probar Docling</button>
                </div>
                <div id="pdf-rescue-config-status" class="config-status">Docling está desactivado. Si lo activas, se usará solo como rescate PDF.</div>
              </section>

                <section class="config-section-card">
                  <div class="config-section-head">
                    <h3>Benchmark IA</h3>
                    <p>Este bloque controla solo la b?squeda IA del benchmark. Puedes dejar DeepSeek en el resto de la app y usar Gemini, OpenAI o Claude solo para encontrar art?culos.</p>
                  </div>
                <div class="summary-grid">
                  <div class="metric"><strong>Proveedor recomendado</strong><span>Gemini</span></div>
                  <div class="metric"><strong>Proveedor</strong><span>
                    <select id="benchmark-ai-provider">
                      <option value="gemini">Gemini + Google Search</option>
                      <option value="openai">OpenAI + Web Search</option>
                      <option value="claude">Claude + Web Search</option>
                      <option value="deepseek">DeepSeek</option>
                      <option value="disabled">Desactivado</option>
                    </select>
                  </span></div>
                </div>
                <div class="split">
                  <label>API Key
                    <input id="benchmark-ai-api-key" type="password" placeholder="Pega la API key del proveedor de benchmark" autocomplete="off" />
                  </label>
                  <label>Modelo
                    <select id="benchmark-ai-model"></select>
                  </label>
                </div>
                <label>Base URL
                  <input id="benchmark-ai-base-url" type="text" value="https://generativelanguage.googleapis.com" />
                </label>
                <div class="config-grid-3">
                  <label>Pa?s principal
                    <input id="benchmark-country-focus" type="text" value="Colombia" />
                  </label>
                  <label>Pa?ses alternos
                    <input id="benchmark-alt-countries" type="text" placeholder="USA, China" />
                  </label>
                  <label>Recargo importaci?n (%)
                    <input id="benchmark-import-markup" type="text" value="30" />
                  </label>
                  <label>Compatibilidad m?nima
                    <select id="benchmark-minimum-compatibility">
                      <option value="exacto">Exacto</option>
                      <option value="equivalente">Equivalente</option>
                      <option value="aproximado">Aproximado</option>
                    </select>
                  </label>
                  <label>Confianza m?nima
                    <input id="benchmark-confidence-threshold" type="text" value="0.55" />
                  </label>
                  <label>Lote IA
                    <input id="benchmark-ai-batch-size" type="text" value="20" />
                  </label>
                </div>
                <div class="button-row">
                  <label><input id="benchmark-allow-international" type="checkbox" /> Permitir referencias internacionales</label>
                  <label><input id="benchmark-allow-marketplace" type="checkbox" checked /> Permitir marketplace</label>
                  </div>
                  <div class="button-row">
                    <button id="refresh-benchmark-models-btn" class="secondary" type="button">Actualizar modelos</button>
                    <button id="test-benchmark-ai-btn" class="secondary" type="button">Probar conexi?n Benchmark IA</button>
                  </div>
                  <div id="benchmark-config-status" class="config-status">Todav?a no hay una configuraci?n de benchmark cargada.</div>
                </section>

              <section class="config-section-card">
                <div class="config-section-head">
                  <h3>Configuraci?n regional</h3>
                  <p>Estos datos sirven para adaptar formato, contexto y presentaci?n de salida al entorno del usuario.</p>
                </div>
                <div class="config-grid-3">
                  <label>Pa?s
                    <input id="regional-country" type="text" placeholder="Ej. Colombia" />
                  </label>
                  <label>Estado / departamento
                    <input id="regional-state" type="text" placeholder="Ej. Bogot? D.C." />
                  </label>
                  <label>Ciudad
                    <input id="regional-city" type="text" placeholder="Ej. Bogot?" />
                  </label>
                  <label>Moneda
                    <input id="regional-currency" type="text" placeholder="Ej. COP" />
                  </label>
                  <label>Uso horario
                    <select id="regional-timezone">
                      __TIMEZONE_OPTIONS__
                    </select>
                  </label>
                  <label>Idioma
                    <select id="regional-language">
                      <option value="es">Espa?ol</option>
                      <option value="en">English</option>
                    </select>
                  </label>
                </div>
                <div class="split">
                  <label>Separador decimal
                    <select id="number-decimal-separator">
                      <option value=",">Coma (,)</option>
                      <option value=".">Punto (.)</option>
                    </select>
                  </label>
                  <label>Separador de miles
                    <select id="number-thousand-separator">
                      <option value="">Sin separador</option>
                      <option value=".">Punto (.)</option>
                      <option value=",">Coma (,)</option>
                    </select>
                  </label>
                </div>
                <div class="split">
                  <label>Texto para vac?os
                    <input id="number-null-label" type="text" value="null" />
                  </label>
                  <label style="display:flex;align-items:center;gap:10px;align-self:end;">
                    <input id="number-hide-decimals" type="checkbox" checked />
                    <span>Ocultar decimales por defecto</span>
                  </label>
                </div>
                <div id="number-format-status" class="config-status">Todav?a no hay una configuraci?n regional cargada.</div>
              </section>

              <section class="config-section-card">
                <div class="config-section-head">
                  <h3>Usuario</h3>
                  <p>Datos base del usuario y su organizaci?n para futuras etapas del flujo y personalizaci?n de la app.</p>
                </div>
                <div class="config-grid-3">
                  <label>Nombre
                    <input id="user-first-name" type="text" placeholder="Nombre" />
                  </label>
                  <label>Apellido
                    <input id="user-last-name" type="text" placeholder="Apellido" />
                  </label>
                  <label>Empresa
                    <input id="user-company" type="text" placeholder="Empresa" />
                  </label>
                </div>
                <label>Correo
                  <input id="user-email" type="text" placeholder="correo@empresa.com" />
                </label>
                <div id="user-profile-status" class="config-status">Todav?a no hay datos de usuario cargados.</div>
              </section>
            </div>
              <div class="button-row">
                <button id="save-general-settings-btn" type="button">Guardar configuraci?n general</button>
              </div>
              </div>
            </div>
          </details>
      </div>

      <div class="topbar-main">
        <div class="eyebrow" id="app-eyebrow">Workspace modular</div>
        <!-- Cambio visual: se elimina el subtítulo estático bajo el título principal -->
        <h1 class="title">Proyectos de extracciÃ³n documental</h1>
      </div>
    </div>

    <div class="layout landing" id="app-layout">
      <aside class="panel" id="project-sidebar">
        <div class="panel-inner">
          <div class="stack">
            <p class="section-label" id="new-project-label">Nuevo proyecto</p>
            <label>Archivo o lote inicial
              <!-- Cambio visual: dropzone más grande, sin tocar id/onChange/accept del input -->
              <div class="file-dropzone">
                <span class="dropzone-icon" aria-hidden="true">&#8682;</span>
                <div class="dropzone-title">Arrastra tu archivo aqu&#237; o haz clic para explorar</div>
                <div class="dropzone-caption">Sube el archivo fuente del proyecto usando el mismo flujo actual de carga.</div>
                <input id="quick-project-files" type="file" accept=".xlsx,.xls,.csv,.xlsm,.xltx,.xltm,.pdf" multiple />
              </div>
            </label>
            <label>Nombre del proyecto
              <input id="project-name" type="text" placeholder="Opcional: si lo dejas vacÃ­o, usamos el nombre del archivo" />
            </label>
            <div class="button-row">
              <button id="create-project-btn" type="button">Procesar archivo / Crear proyecto</button>
            </div>
            <div id="quick-processing-indicator" class="processing-indicator" aria-live="polite">
              <span class="processing-ring" aria-hidden="true"></span>
              <div>
                <strong>Procesando archivo</strong>
                <small>La app estÃ¡ leyendo y organizando el lote.</small>
              </div>
            </div>
            <div class="note"></div>
            <div class="status" id="project-status"></div>
          </div>
        </div>
      </aside>

      <section class="panel">
        <div class="workspace-header" id="workspace-header" hidden>
          <div class="workspace-heading-row">
            <div>
              <p class="section-label">Proyecto activo</p>
              <h2 class="workspace-title" id="workspace-title">Selecciona un proyecto</h2>
              <p class="subtle" id="workspace-subtitle">Cuando elijas un proyecto, aquÃ­ aparecerÃ¡n sus mÃ³dulos y corridas de extracciÃ³n.</p>
            </div>
            <div class="workspace-top-actions" id="workspace-header-actions"></div>
          </div>
          <div class="workspace-meta" id="workspace-metrics">
            <div class="mini-metric"><strong>Estado</strong><span>Sin proyecto</span></div>
            <div class="mini-metric"><strong>MÃ³dulo</strong><span>ExtracciÃ³n</span></div>
            <div class="mini-metric"><strong>Corridas guardadas</strong><span>0</span></div>
          </div>
          <div id="workspace-processing-slot"></div>
        </div>
        <div class="workspace-body" id="workspace-body">
          <div class="welcome-shell">
            <article class="hero-card">
              <div>
                <p class="card-kicker">Bienvenida</p>
                <h3 class="hero-title">Cargando proyectos...</h3>
                <p class="hero-subtitle">En un momento verÃ¡s aquÃ­ tus proyectos existentes o la opciÃ³n para crear uno nuevo.</p>
              </div>
            </article>
          </div>
        </div>
      </section>
    </div>

    <footer class="app-footer">
        <div class="version-chip">Versión 1.1 · Publicada para usuario</div>
    </footer>
  </div>

  <script>
    const projectNameInput = document.getElementById("project-name");
    const quickProjectFilesInput = document.getElementById("quick-project-files");
    const createProjectBtn = document.getElementById("create-project-btn");
    const quickProcessBtn = document.getElementById("quick-process-btn");
    const projectStatus = document.getElementById("project-status");
    const appLayout = document.getElementById("app-layout");
    const projectSidebar = document.getElementById("project-sidebar");
    const workspaceHeader = document.getElementById("workspace-header");
    const moduleTabs = document.getElementById("module-tabs");
    const workspaceTitle = document.getElementById("workspace-title");
    const workspaceSubtitle = document.getElementById("workspace-subtitle");
    const workspaceHeaderActions = document.getElementById("workspace-header-actions");
    const workspaceMetrics = document.getElementById("workspace-metrics");
    const workspaceProcessingSlot = document.getElementById("workspace-processing-slot");
    const workspaceBody = document.getElementById("workspace-body");
    const aiProviderInput = document.getElementById("user-ai-provider");
    const aiApiKeyInput = document.getElementById("user-ai-api-key");
    const aiModelInput = document.getElementById("user-ai-model");
    const aiBaseUrlInput = document.getElementById("user-ai-base-url");
    const aiConfigStatus = document.getElementById("ai-config-status");
    const benchmarkProviderInput = document.getElementById("benchmark-ai-provider");
    const benchmarkApiKeyInput = document.getElementById("benchmark-ai-api-key");
    const benchmarkModelInput = document.getElementById("benchmark-ai-model");
    const benchmarkBaseUrlInput = document.getElementById("benchmark-ai-base-url");
    const benchmarkCountryFocusInput = document.getElementById("benchmark-country-focus");
    const benchmarkAltCountriesInput = document.getElementById("benchmark-alt-countries");
    const benchmarkImportMarkupInput = document.getElementById("benchmark-import-markup");
    const benchmarkMinimumCompatibilityInput = document.getElementById("benchmark-minimum-compatibility");
    const benchmarkConfidenceThresholdInput = document.getElementById("benchmark-confidence-threshold");
      const benchmarkBatchSizeInput = document.getElementById("benchmark-ai-batch-size");
      const benchmarkAllowInternationalInput = document.getElementById("benchmark-allow-international");
      const benchmarkAllowMarketplaceInput = document.getElementById("benchmark-allow-marketplace");
      const benchmarkConfigStatus = document.getElementById("benchmark-config-status");
      const pdfRescueEnabledInput = document.getElementById("pdf-rescue-enabled");
      const doclingBaseUrlInput = document.getElementById("docling-base-url");
      const doclingApiKeyInput = document.getElementById("docling-api-key");
      const doclingTimeoutSecondsInput = document.getElementById("docling-timeout-seconds");
      const doclingOcrModeInput = document.getElementById("docling-ocr-mode");
      const doclingTableModeInput = document.getElementById("docling-table-mode");
      const pdfRescueConfigStatus = document.getElementById("pdf-rescue-config-status");
      const refreshBenchmarkModelsBtn = document.getElementById("refresh-benchmark-models-btn");
      const testBenchmarkAiBtn = document.getElementById("test-benchmark-ai-btn");
      const testPdfRescueBtn = document.getElementById("test-pdf-rescue-btn");
    const generalSettingsPill = document.getElementById("general-settings-pill");
    const generalSettingsCard = document.getElementById("general-settings-card");
    const generalSettingsSummary = generalSettingsCard?.querySelector("summary");
    const closeGeneralSettingsBtn = document.getElementById("close-general-settings-btn");
    const testAiBtn = document.getElementById("test-ai-btn");
    const numberDecimalSeparatorInput = document.getElementById("number-decimal-separator");
    const numberThousandSeparatorInput = document.getElementById("number-thousand-separator");
    const numberNullLabelInput = document.getElementById("number-null-label");
    const numberHideDecimalsInput = document.getElementById("number-hide-decimals");
    const numberFormatStatus = document.getElementById("number-format-status");
    const regionalCountryInput = document.getElementById("regional-country");
    const regionalStateInput = document.getElementById("regional-state");
    const regionalCityInput = document.getElementById("regional-city");
    const regionalCurrencyInput = document.getElementById("regional-currency");
    const regionalTimezoneInput = document.getElementById("regional-timezone");
    const regionalLanguageInput = document.getElementById("regional-language");
    const userFirstNameInput = document.getElementById("user-first-name");
    const userLastNameInput = document.getElementById("user-last-name");
    const userCompanyInput = document.getElementById("user-company");
    const userEmailInput = document.getElementById("user-email");
    const userProfileStatus = document.getElementById("user-profile-status");
    const saveGeneralSettingsBtn = document.getElementById("save-general-settings-btn");
    const quickProcessingIndicator = document.getElementById("quick-processing-indicator");
    const contextTimezonePill = document.getElementById("context-timezone-pill");
    const contextClockDate = document.getElementById("context-clock-date");
    const contextClockTime = document.getElementById("context-clock-time");
    const fxTargetPill = document.getElementById("fx-target-pill");
    const fxUsdValue = document.getElementById("fx-usd-value");
    const fxEurValue = document.getElementById("fx-eur-value");

    let currentProject = null;
    let lastBatchPayload = null;
    let lastNormalizationPayload = null;
    let lastBenchmarkPayload = null;
    let lastBudgetStudyPayload = null;
    let currentBudgetRawRows = [];
    let currentBudgetDisplayRows = [];
    let currentBudgetSort = { key: null, direction: "asc" };
      let currentBudgetColumnWidths = {};
      let currentWorkspaceSection = "overview";
      let currentRegionalSettings = {};
      let clockTimer = null;
      let fxRefreshTimer = null;
    let currentLanguage = "es";
    let landingCreateVisible = false;
    let latestProjects = [];
    let workspaceDirty = false;
    let projectCardStates = {};
    let projectProcessingMeta = {};
    let projectPipelineCache = {};
    let normalizationRecoveryAttempts = {};
    let benchmarkStatusPollers = {};
      let benchmarkBuildInFlight = false;
      let activeBenchmarkProjectId = null;
      let currentProcessingActive = false;
      let currentProcessingProjectId = null;
      let currentProcessingDetail = "El sistema está preparando el proyecto.";
      let processingTickerId = null;
      let moduleAbortControllers = {
        extraction: null,
        normalization: null,
        manualNormalization: null,
        budget: null,
      };
      const WORKSPACE_STAGE_SEQUENCE = ["extraction", "normalization", "benchmark", "budget"];
      const PROJECT_BENCHMARK_BATCH_SIZE = 20;

    function getCurrentProjectProcessingMeta() {
      if (!currentProject?.project_id) {
        return null;
      }
      return projectProcessingMeta[currentProject.project_id] || null;
    }

    function isCurrentProject(projectId) {
      return Boolean(projectId) && currentProject?.project_id === projectId;
    }

    function createModuleAbortController(stage) {
      if (!stage) {
        return null;
      }
      if (moduleAbortControllers[stage]) {
        moduleAbortControllers[stage].abort();
      }
      const controller = new AbortController();
      moduleAbortControllers[stage] = controller;
      return controller;
    }

    function clearModuleAbortController(stage, controller = null) {
      if (!stage) {
        return;
      }
      if (!controller || moduleAbortControllers[stage] === controller) {
        moduleAbortControllers[stage] = null;
      }
    }

    function abortModuleRequest(stage) {
      if (!stage) {
        return false;
      }
      const controller = moduleAbortControllers[stage];
      if (!controller) {
        return false;
      }
      moduleAbortControllers[stage] = null;
      controller.abort();
      return true;
    }

    function isAbortError(error) {
      return error?.name === "AbortError";
    }

    async function stopModuleProcess(stage, options = {}) {
      const projectId = options.projectId || currentProject?.project_id || null;
      if (!projectId) {
        return false;
      }
      const normalizedStage = normalizeWorkspaceStageKey(stage);
      const extractionStatus = document.getElementById("extraction-status");
      const normalizationStatus = document.getElementById("normalization-status");
      const benchmarkStatus = document.getElementById("benchmark-status");
      const budgetStatus = document.getElementById("budget-study-status");
      const statusMap = {
        extraction: extractionStatus,
        normalization: normalizationStatus,
        benchmark: benchmarkStatus,
        budget: budgetStatus,
      };
      const detailMap = {
        extraction: "Extracción detenida manualmente.",
        normalization: "Normalización detenida manualmente.",
        benchmark: "Benchmark detenido manualmente.",
        budget: "Construcción de presupuesto detenida manualmente.",
      };
      const stageMap = {
        extraction: "Extracción",
        normalization: "Normalización",
        benchmark: "Benchmark",
        budget: "Presupuesto",
      };
      let stopped = false;
      if (normalizedStage === "benchmark") {
        try {
          const payload = await cancelBenchmarkForProject(projectId, { force: true });
          if (payload) {
            applyProjectRuntimeSnapshot(projectId, payload);
          }
          stopped = true;
        } catch (error) {
          if (!options.silent) {
            throw error;
          }
        }
      } else if (normalizedStage === "normalization") {
        const normalizationAborted = abortModuleRequest("normalization");
        const manualAborted = abortModuleRequest("manualNormalization");
        stopped = normalizationAborted || manualAborted;
      } else if (normalizedStage === "extraction") {
        stopped = abortModuleRequest("extraction");
      } else if (normalizedStage === "budget") {
        stopped = abortModuleRequest("budget");
      }
      if (!stopped && !options.force) {
        return false;
      }
      updateProjectProcessingMeta(projectId, "ready", detailMap[normalizedStage] || "Proceso detenido manualmente.", stageMap[normalizedStage] || "Proceso");
      if (isCurrentProject(projectId) && statusMap[normalizedStage]) {
        statusMap[normalizedStage].textContent = detailMap[normalizedStage] || "Proceso detenido manualmente.";
        statusMap[normalizedStage].classList.remove("error");
      }
      setProcessingState(false, "La app está leyendo y organizando el lote.", "project", projectId);
      return true;
    }

    function getProjectPipelineCache(projectId) {
      return projectPipelineCache[projectId] || {};
    }

    function setProjectPipelineData(projectId, updates = {}) {
      if (!projectId) {
        return;
      }
      const nextCache = {
        ...(projectPipelineCache[projectId] || {}),
      };
      Object.keys(updates).forEach((key) => {
        if (Object.prototype.hasOwnProperty.call(updates, key)) {
          nextCache[key] = updates[key];
          if (isCurrentProject(projectId)) {
            if (key === "batch") {
              lastBatchPayload = updates[key];
            } else if (key === "normalization") {
              lastNormalizationPayload = updates[key];
            } else if (key === "benchmark") {
              lastBenchmarkPayload = updates[key];
            } else if (key === "budget") {
              lastBudgetStudyPayload = updates[key];
            }
          }
        }
      });
      projectPipelineCache[projectId] = nextCache;
    }

    async function syncProjectPipelineStateToBackend(projectId, updates = {}) {
      if (!projectId) {
        return;
      }
      const payload = {};
      if (Object.prototype.hasOwnProperty.call(updates, "batch")) {
        payload.batch_payload = updates.batch;
      }
      if (Object.prototype.hasOwnProperty.call(updates, "normalization")) {
        payload.normalized_payload = updates.normalization;
      }
      if (Object.prototype.hasOwnProperty.call(updates, "benchmark")) {
        payload.benchmark_payload = updates.benchmark;
      }
      if (Object.prototype.hasOwnProperty.call(updates, "budget")) {
        payload.budget_payload = updates.budget;
      }
      if (Object.prototype.hasOwnProperty.call(updates, "processing")) {
        payload.processing = updates.processing;
      }
      if (Object.prototype.hasOwnProperty.call(updates, "benchmarkSettings")) {
        payload.benchmark_settings = updates.benchmarkSettings;
      }
      if (!Object.keys(payload).length) {
        return;
      }
      try {
        await fetch(`/api/projects/${encodeURIComponent(projectId)}/pipeline-state`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
      } catch (error) {
      }
    }

    function isProjectBenchmarkActive(projectId) {
      return Boolean(projectId) && benchmarkBuildInFlight && activeBenchmarkProjectId === projectId;
    }

    function getProjectBenchmarkProgress(projectId) {
      if (!projectId) {
        return null;
      }
      return getProjectPipelineCache(projectId).benchmarkProgress || null;
    }

    function isBenchmarkPayloadComplete(payload) {
      if (!payload || typeof payload !== "object") {
        return false;
      }
      const summary = payload.summary || {};
      const processedRows = Number(summary.processed_rows || payload.rows?.length || 0);
      const totalRows = Number(summary.rows_total || payload.prepared_rows?.length || processedRows);
      return totalRows > 0 && processedRows >= totalRows;
    }

    function isProjectBenchmarkRunning(projectId) {
      const meta = projectId ? projectProcessingMeta[projectId] || null : null;
      return isProjectBenchmarkActive(projectId) || Boolean(meta?.status === "processing" && normalizeWorkspaceStageKey(meta?.stage) === "benchmark");
    }

    function projectHasPendingBenchmark(projectId) {
      const cache = getProjectPipelineCache(projectId);
      return Boolean(hasNormalizedRows(cache.normalization) && !isBenchmarkPayloadComplete(cache.benchmark));
    }

    function getNormalizationRowCount(payload) {
      return Number(payload?.summary?.rows_total || payload?.display_rows?.length || payload?.rows?.length || 0);
    }

    function getBenchmarkProjectBatchSize() {
      const configured = Number.parseInt(benchmarkBatchSizeInput?.value || `${PROJECT_BENCHMARK_BATCH_SIZE}`, 10);
      const resolved = Number.isFinite(configured) && configured > 0 ? configured : PROJECT_BENCHMARK_BATCH_SIZE;
      return Math.max(1, Math.min(20, resolved));
    }

    function chunkItemUidsForBenchmark(normalizedPayload, batchSize = getBenchmarkProjectBatchSize()) {
      const rows = Array.isArray(normalizedPayload?.rows) ? normalizedPayload.rows : [];
      const validRows = rows.filter((row) => String(row?.item_uid || "").trim());
      const chunks = [];
      for (let index = 0; index < validRows.length; index += batchSize) {
        chunks.push(validRows.slice(index, index + batchSize).map((row) => String(row.item_uid).trim()));
      }
      return chunks;
    }

    function getCompletedBenchmarkItemUids(payload) {
      return new Set(
        (Array.isArray(payload?.rows) ? payload.rows : [])
          .map((row) => String(row?.item_uid || "").trim())
          .filter(Boolean)
      );
    }

    function chunkPendingItemUidsForBenchmark(normalizedPayload, existingPayload, batchSize = getBenchmarkProjectBatchSize()) {
      const rows = Array.isArray(normalizedPayload?.rows) ? normalizedPayload.rows : [];
      const validRows = rows.filter((row) => String(row?.item_uid || "").trim());
      if (!validRows.length) {
        return [];
      }
      if (!existingPayload || isBenchmarkPayloadComplete(existingPayload)) {
        return chunkItemUidsForBenchmark(normalizedPayload, batchSize);
      }
      const completed = getCompletedBenchmarkItemUids(existingPayload);
      const pendingRows = validRows.filter((row) => !completed.has(String(row.item_uid).trim()));
      const chunks = [];
      for (let index = 0; index < pendingRows.length; index += batchSize) {
        chunks.push(pendingRows.slice(index, index + batchSize).map((row) => String(row.item_uid).trim()));
      }
      return chunks;
    }

    function mergeUniqueStrings(values = []) {
      const output = [];
      const seen = new Set();
      values.forEach((value) => {
        const text = String(value || "").trim();
        if (!text || seen.has(text)) {
          return;
        }
        seen.add(text);
        output.push(text);
      });
      return output;
    }

    function mergeBenchmarkPayloads(existingPayload, batchPayload, normalizedPayload, progress = {}) {
      const fullPreparedRows = buildBenchmarkPreparedPreviewRows(normalizedPayload);
      const preparedLookup = new Map(fullPreparedRows.map((row) => [String(row.item_uid || row.benchmark_code || ""), row]));
      const existingRows = Array.isArray(existingPayload?.rows) ? existingPayload.rows : [];
      const incomingRows = Array.isArray(batchPayload?.rows) ? batchPayload.rows : [];
      const mergedRowsMap = new Map();
      existingRows.forEach((row) => {
        mergedRowsMap.set(String(row.item_uid || row.benchmark_code || ""), row);
      });
      incomingRows.forEach((row) => {
        mergedRowsMap.set(String(row.item_uid || row.benchmark_code || ""), row);
      });
      const mergedRows = Array.from(mergedRowsMap.values()).sort((left, right) => Number(left?.benchmark_index || 0) - Number(right?.benchmark_index || 0));
      const preparedRows = fullPreparedRows.map((prepared) => {
        const key = String(prepared.item_uid || prepared.benchmark_code || "");
        const batchPrepared = (batchPayload?.prepared_rows || []).find((row) => String(row?.item_uid || row?.benchmark_code || "") === key);
        return batchPrepared || preparedLookup.get(key) || prepared;
      });
      const rowsWithCost = mergedRows.filter((row) => typeof row?.costo_unitario_mercado === "number" && Number.isFinite(row.costo_unitario_mercado)).length;
      const processedRows = mergedRows.length;
      const totalRows = getNormalizationRowCount(normalizedPayload);
      const reviewRows = Math.max(0, totalRows - rowsWithCost);
      const marketTotal = mergedRows.reduce((total, row) => total + (Number(row?.costo_total_mercado || 0) || 0), 0);
      const averageConfidenceValues = mergedRows
        .map((row) => Number(row?.confidence))
        .filter((value) => Number.isFinite(value));
      const averageConfidence = averageConfidenceValues.length
        ? averageConfidenceValues.reduce((acc, value) => acc + value, 0) / averageConfidenceValues.length
        : 0;
      const mergedBatchRuns = [
        ...(Array.isArray(existingPayload?.batch_runs) ? existingPayload.batch_runs : []),
        ...(Array.isArray(batchPayload?.batch_runs) ? batchPayload.batch_runs : []),
      ];
      const globalNotes = mergeUniqueStrings([
        ...((existingPayload?.summary?.global_notes) || []),
        ...((batchPayload?.summary?.global_notes) || []),
      ]);
      const aiResolvedRows = mergedRows.filter((row) => Boolean((row?.trace || {}).ai_used)).length;
      const fallbackRows = processedRows - aiResolvedRows;
      const nextPayload = {
        module: "benchmark",
        version: batchPayload?.version || existingPayload?.version || "1.0",
        source_module: "normalization",
        benchmark_mode: batchPayload?.benchmark_mode || existingPayload?.benchmark_mode || "moderado",
        columns: batchPayload?.columns || existingPayload?.columns || [],
        prepared_rows: preparedRows,
        batch_runs: mergedBatchRuns,
        rows: mergedRows,
        summary: {
          ...(existingPayload?.summary || {}),
          ...(batchPayload?.summary || {}),
          rows_total: totalRows,
          processed_rows: processedRows,
          pending_rows: Math.max(0, totalRows - processedRows),
          rows_with_cost: rowsWithCost,
          review_rows: reviewRows,
          market_total: marketTotal,
          average_confidence: Number(averageConfidence.toFixed(4)),
          ai_batches: mergedBatchRuns.length,
          ai_resolved_rows: aiResolvedRows,
          fallback_rows: fallbackRows,
          global_notes: globalNotes,
          progress: {
            current_batch: progress.currentBatch || 0,
            total_batches: progress.totalBatches || 0,
          },
        },
      };
      nextPayload.display_rows = (batchPayload?.display_rows || existingPayload?.display_rows)
        ? mergedRows.map((row) => {
            const key = String(row.item_uid || row.benchmark_code || "");
            const incomingDisplay = (batchPayload?.display_rows || []).find((displayRow) => String(displayRow?.item_uid || displayRow?.benchmark_code || "") === key);
            const existingDisplay = (existingPayload?.display_rows || []).find((displayRow) => String(displayRow?.item_uid || displayRow?.benchmark_code || "") === key);
            return incomingDisplay || existingDisplay || row;
          })
        : mergedRows;
      return nextPayload;
    }

    function normalizeWorkspaceStageKey(value) {
      const normalized = String(value || "").toLowerCase();
      if (normalized.includes("extr")) {
        return "extraction";
      }
      if (normalized.includes("normal")) {
        return "normalization";
      }
      if (normalized.includes("bench")) {
        return "benchmark";
      }
      if (normalized.includes("presu") || normalized.includes("budget")) {
        return "budget";
      }
      return "";
    }

    function isWorkspaceStageProcessing(stage) {
      const meta = getCurrentProjectProcessingMeta();
      return meta?.status === "processing" && normalizeWorkspaceStageKey(meta.stage) === stage;
    }

    function formatElapsedClock(startedAt) {
      const started = Number(startedAt || 0);
      if (!started) {
        return "";
      }
      const elapsedMs = Math.max(0, Date.now() - started);
      const totalSeconds = Math.floor(elapsedMs / 1000);
      const hours = Math.floor(totalSeconds / 3600);
      const minutes = Math.floor((totalSeconds % 3600) / 60);
      const seconds = totalSeconds % 60;
      if (hours > 0) {
        return `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
      }
      return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
    }

    function hasAnyProjectProcessing() {
      return Object.values(projectProcessingMeta).some((meta) => meta?.status === "processing");
    }

    function getProjectCardPresentation(project) {
      const projectId = project?.project_id;
      const processingMeta = projectId ? projectProcessingMeta[projectId] || null : null;
      const cachedPipeline = projectId ? getProjectPipelineCache(projectId) : {};
      const runtimeSummary = project?.runtime?.benchmark_summary || {};
      const runtimeProcessing = project?.runtime?.processing || null;
      const runtimeHasPendingBenchmark = Number(runtimeSummary.rows_total || 0) > 0
        && Number(runtimeSummary.processed_rows || 0) < Number(runtimeSummary.rows_total || 0);
      if (processingMeta?.status === "processing") {
        const elapsed = formatElapsedClock(processingMeta.startedAt);
        return {
          label: "Procesando...",
          labelClass: "partial_review",
          copy: `${processingMeta.stage || "Procesando"} · ${processingMeta.detail || "Procesando proyecto"}${elapsed ? ` · ${elapsed}` : ""}`,
        };
      }
      if (runtimeProcessing?.status === "processing") {
        const elapsed = formatElapsedClock(coerceProcessingStartedAt(runtimeProcessing.started_at));
        return {
          label: "Procesando...",
          labelClass: "partial_review",
          copy: `${runtimeProcessing.stage || "Procesando"} · ${runtimeProcessing.detail || "Procesando proyecto"}${elapsed ? ` · ${elapsed}` : ""}`,
        };
      }
      if (cachedPipeline.batch && !hasUsableExtractionPayload(cachedPipeline.batch)) {
        return {
          label: "Revisar extracción",
          labelClass: "partial_review",
          copy: "El archivo no produjo ítems utilizables en extracción.",
        };
      }
      if (projectHasPendingBenchmark(projectId)) {
        return {
          label: "Benchmark pendiente",
          labelClass: "partial_review",
          copy: "Falta completar benchmark para cerrar el flujo.",
        };
      }
      if (runtimeHasPendingBenchmark) {
        return {
          label: "Benchmark pendiente",
          labelClass: "partial_review",
          copy: `Benchmark parcial: ${runtimeSummary.processed_rows || 0} / ${runtimeSummary.rows_total || 0} ítems procesados.`,
        };
      }
      if (hasUsableExtractionPayload(cachedPipeline.batch) && !hasNormalizedRows(cachedPipeline.normalization)) {
        return {
          label: "Normalización pendiente",
          labelClass: "partial_review",
          copy: "La extracción está lista, pero la normalización sigue pendiente.",
        };
      }
      if (hasNormalizedRows(cachedPipeline.normalization) && !hasBudgetRows(cachedPipeline.budget)) {
        return {
          label: "Presupuesto pendiente",
          labelClass: "partial_review",
          copy: "La normalización está lista, pero falta construir presupuesto.",
        };
      }
      return {
        label: "Listo",
        labelClass: "accepted",
        copy: "Proyecto procesado y disponible.",
      };
    }

    function updateWelcomeProjectCards() {
      document.querySelectorAll("[data-project-card]").forEach((card) => {
        const projectId = card.getAttribute("data-project-card");
        const statusNode = card.querySelector("[data-project-card-status]");
        const copyNode = card.querySelector("[data-project-card-copy]");
        const project = latestProjects.find((item) => item.project_id === projectId);
        if (!project || !statusNode || !copyNode) {
          return;
        }
        const presentation = getProjectCardPresentation(project);
        statusNode.textContent = presentation.label;
        statusNode.className = `pill ${presentation.labelClass}`;
        copyNode.textContent = presentation.copy;
      });
    }

    function syncProcessingTicker() {
      const shouldRun = hasAnyProjectProcessing();
      if (shouldRun && !processingTickerId) {
        processingTickerId = window.setInterval(() => {
          updateWelcomeProjectCards();
          renderProjectProcessingSummary();
        }, 1000);
        return;
      }
      if (!shouldRun && processingTickerId) {
        window.clearInterval(processingTickerId);
        processingTickerId = null;
      }
    }

    const uiTranslations = {
      es: {
        documentTitle: "Workspace de Proyectos · Versión 1.1",
        eyebrow: "Workspace modular",
        versionChip: "Versión 1.1 · Publicada para usuario",
        appTitle: "Proyectos de extracciÃ³n documental",
        appSubtitle: "",
        navUser: "Usuario",
        navAdmin: "Admin / Laboratorio",
        settingsTitle: "ConfiguraciÃ³n general",
        settingsSubtitle: "Preferencias personales, regionales y conexiÃ³n IA",
        settingsNote: "AquÃ­ defines la configuraciÃ³n especÃ­fica del usuario. Se guarda por secciones para que la app recuerde cÃ³mo quieres trabajar y cÃ³mo quieres ver los datos.",
        newProjectLabel: "Nuevo proyecto",
        createProject: "Procesar archivo / Crear proyecto",
        quickProcess: "Procesar archivo",
        refresh: "Recargar",
        newProjectNote: "Puedes crear el proyecto manualmente o simplemente cargar archivos y procesarlos. Si no escribes nombre, la app usa el nombre del archivo y evita duplicados automÃ¡ticamente.",
      },
      en: {
        documentTitle: "Project Workspace · Version 1.1",
        eyebrow: "Modular workspace",
        versionChip: "Version 1.1 · Published for users",
        appTitle: "Document extraction projects",
        appSubtitle: "",
        navUser: "User",
        navAdmin: "Admin / Lab",
        settingsTitle: "General settings",
        settingsSubtitle: "Personal, regional and AI connection preferences",
        settingsNote: "Here you define user-specific settings. The app stores them by section so it remembers how you want to work and how you want data displayed.",
        newProjectLabel: "New project",
        createProject: "Process file / Create project",
        quickProcess: "Process file",
        refresh: "Refresh",
        newProjectNote: "You can create the project manually or simply upload files and process them. If you leave the name empty, the app uses the file name and avoids duplicates automatically.",
      },
    };

    function escapeHtml(value) {
      return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#39;");
    }

    function formatPills(values, emptyLabel = "Sin datos") {
      const cleanValues = Array.isArray(values)
        ? values
            .map((value) => String(value ?? "").trim())
            .filter(Boolean)
        : [];
      if (!cleanValues.length) {
        return `<span class="pill">${escapeHtml(emptyLabel)}</span>`;
      }
      return cleanValues.map((value) => `<span class="pill">${escapeHtml(value)}</span>`).join("");
    }

    function renderBadge(tone, label) {
      return `<span class="badge ${escapeHtml(tone || "")}">${escapeHtml(label || "-")}</span>`;
    }

    function normalizeFileKey(value) {
      return String(value || "").trim().toLowerCase();
    }

    function prettyDetailJson(value) {
      return escapeHtml(JSON.stringify(value ?? {}, null, 2));
    }

    function resolveBudgetDetailPayload(index) {
      const budgetRawRow = currentBudgetRawRows[index] || {};
      const budgetDisplayRow = currentBudgetDisplayRows[index] || budgetRawRow || {};
      const trace = budgetRawRow.trace || budgetDisplayRow.trace || {};
      const normalizedRows = lastNormalizationPayload?.rows || [];
      const extractionResults = lastBatchPayload?.results || [];
      const normalizedRow = normalizedRows.find((row) => {
        const traceItemUid = String(trace.item_uid || "").trim();
        if (traceItemUid && String(row.item_uid || "").trim() === traceItemUid) {
          return true;
        }
        const traceIndex = Number(trace.normalized_index);
        return Number(row.normalized_index) === traceIndex;
      }) || null;
      const fileKey = normalizeFileKey(
        budgetRawRow.file_name
        || budgetDisplayRow.file_name
        || normalizedRow?.file_name
      );
      const extractionResult = extractionResults.find((result) => {
        const candidate = normalizeFileKey(result?.uploaded_file_name || result?.file_name);
        return candidate && candidate === fileKey;
      }) || null;
      const sourceRow = Number(trace.source_row ?? normalizedRow?.source_row);
      const structuredRow = extractionResult?.structured_rows?.find((row) => Number(row?.source?.row ?? row?.row) === sourceRow) || null;
      const extractedEntities = (extractionResult?.extracted_entities || []).filter((entity) => Number(entity?.source?.row) === sourceRow);
      return {
        budgetRawRow,
        budgetDisplayRow,
        normalizedRow,
        extractionResult,
        structuredRow,
        extractedEntities,
      };
    }

    function buildBudgetDetailHtml(index) {
      const detail = resolveBudgetDetailPayload(index);
      const budgetRow = detail.budgetDisplayRow || {};
      const itemLabel = budgetRow.numero_item || budgetRow.study_index || String(index + 1);
      const title = budgetRow.descripcion_bien_servicio || budgetRow.file_name || `Ítem ${itemLabel}`;
      const extractionPayload = {
        archivo: detail.extractionResult?.uploaded_file_name || detail.extractionResult?.file_name || budgetRow.file_name || null,
        fila_origen: detail.budgetRawRow?.trace?.source_row || detail.normalizedRow?.source_row || null,
        fila_estructural: detail.structuredRow,
        entidades_relacionadas: detail.extractedEntities,
      };
      const normalizationPayload = detail.normalizedRow || {
        mensaje: "No se encontró la fila normalizada asociada a este ítem.",
      };
      const budgetPayload = detail.budgetRawRow || budgetRow || {
        mensaje: "No hay datos del presupuesto para este ítem.",
      };
      return `
        <div class="budget-detail-head">
          <div>
            <h3>Detalle del ítem ${escapeHtml(itemLabel)}</h3>
            <div class="budget-detail-meta">
              <span class="pill">${escapeHtml(title)}</span>
              ${budgetRow.file_name ? `<span class="pill">${escapeHtml(budgetRow.file_name)}</span>` : ""}
            </div>
          </div>
          <button class="modal-close-btn" type="button" data-budget-detail-close>Cerrar</button>
        </div>
        <div class="budget-detail-grid">
          <section class="budget-detail-card">
            <h4>Extracción</h4>
            <pre>${prettyDetailJson(extractionPayload)}</pre>
          </section>
          <section class="budget-detail-card">
            <h4>Normalización</h4>
            <pre>${prettyDetailJson(normalizationPayload)}</pre>
          </section>
          <section class="budget-detail-card">
            <h4>Presupuesto</h4>
            <pre>${prettyDetailJson(budgetPayload)}</pre>
          </section>
        </div>
      `;
    }

    function openBudgetItemDetail(root, index) {
      const modal = root.querySelector("[data-budget-detail-modal]");
      const body = root.querySelector("[data-budget-detail-body]");
      if (!modal || !body) {
        return;
      }
      body.innerHTML = buildBudgetDetailHtml(index);
      modal.classList.add("open");
      modal.removeAttribute("hidden");
      body.querySelector("[data-budget-detail-close]")?.addEventListener("click", () => closeBudgetItemDetail(root));
    }

    function closeBudgetItemDetail(root) {
      const modal = root.querySelector("[data-budget-detail-modal]");
      if (!modal) {
        return;
      }
      modal.classList.remove("open");
      modal.setAttribute("hidden", "hidden");
    }

    function makeTableColumnsResizable(table) {
      if (!table || table.dataset.resizeBound === "true") {
        return;
      }
      const headerRow = table.tHead?.rows?.[0];
      if (!headerRow) {
        return;
      }
      const bodyRows = Array.from(table.tBodies?.[0]?.rows || []);
      Array.from(headerRow.cells).forEach((th, columnIndex) => {
        const columnKey = th.dataset.columnKey || `col-${columnIndex}`;
        th.classList.add("resizable");
        th.style.position = "sticky";
        const storedWidth = Number(currentBudgetColumnWidths[columnKey] || 0);
        const initialWidth = Math.max(storedWidth || th.getBoundingClientRect().width || th.offsetWidth, 88);
        const applyWidth = (width) => {
          const nextWidth = Math.max(72, width);
          currentBudgetColumnWidths[columnKey] = nextWidth;
          th.style.width = `${nextWidth}px`;
          th.style.minWidth = `${nextWidth}px`;
          bodyRows.forEach((row) => {
            const cell = row.cells[columnIndex];
            if (cell) {
              cell.style.width = `${nextWidth}px`;
              cell.style.minWidth = `${nextWidth}px`;
            }
          });
        };
        applyWidth(initialWidth);
        if (th.querySelector(".table-resize-handle")) {
          return;
        }
        const handle = document.createElement("span");
        handle.className = "table-resize-handle";
        handle.setAttribute("aria-hidden", "true");
        handle.addEventListener("mousedown", (event) => {
          event.preventDefault();
          const startX = event.clientX;
          const startWidth = th.getBoundingClientRect().width;
          const onMove = (moveEvent) => applyWidth(startWidth + (moveEvent.clientX - startX));
          const onUp = () => {
            document.removeEventListener("mousemove", onMove);
            document.removeEventListener("mouseup", onUp);
          };
          document.addEventListener("mousemove", onMove);
          document.addEventListener("mouseup", onUp);
        });
        th.appendChild(handle);
      });
      table.dataset.resizeBound = "true";
    }

    function formatAiState(runtime = {}) {
      if (!runtime || typeof runtime !== "object") {
        return "No usada";
      }
      const provider = String(runtime.provider || runtime.ai_provider || "").trim();
      const enabled = Boolean(
        runtime.used
        || runtime.ai_used
        || runtime.available
        || runtime.ai_available
        || runtime.enabled
        || runtime.ai_enabled
      );
      if (!enabled && !provider) {
        return "No usada";
      }
      if (!enabled) {
        return provider && provider !== "disabled" ? `${provider} no configurada` : "No usada";
      }
      return provider ? `${provider} activa` : "IA activa";
    }

    function renderAiRuntimeNotice(runtime = {}) {
      const warnings = Array.isArray(runtime?.warnings) ? runtime.warnings.filter(Boolean) : [];
      if (!warnings.length) return "";
      const requested = runtime.requested_provider || runtime.ai_provider || "—";
      const effective = runtime.provider || runtime.selected_provider || "—";
      return `
        <article class="note warning-note">
          <strong>Advertencia IA</strong>
          <div>Solicitado: ${escapeHtml(requested)}. Usado: ${escapeHtml(effective)}.</div>
          <div>${formatPills(warnings, "")}</div>
        </article>
      `;
    }

    function renderReconciliationAlerts(summary = {}) {
      const alerts = Array.isArray(summary?.reconciliation_alerts) ? summary.reconciliation_alerts : [];
      if (!alerts.length) {
        return "";
      }
      const renderedAlerts = alerts.map((alert) => {
        const severity = String(alert?.severity || alert?.level || "info").toLowerCase();
        const title = escapeHtml(alert?.title || "Novedad detectada");
        const message = escapeHtml(alert?.message || alert?.detail || "");
        const metadataBits = [];
        if (alert?.declared_total !== undefined && alert?.declared_total !== null) {
          metadataBits.push(`Documento: ${alert.declared_total}`);
        }
        if (alert?.computed_total !== undefined && alert?.computed_total !== null) {
          metadataBits.push(`Sistema: ${alert.computed_total}`);
        }
        if (alert?.difference !== undefined && alert?.difference !== null) {
          metadataBits.push(`Diferencia: ${alert.difference}`);
        }
        const metadata = metadataBits.length ? `<div>${formatPills(metadataBits, "")}</div>` : "";
        return `
          <article class="note ${severity === "warning" ? "warning-note" : ""}">
            <strong>${title}</strong>
            ${message ? `<div>${message}</div>` : ""}
            ${metadata}
          </article>
        `;
      }).join("");
      return `<div class="stack">${renderedAlerts}</div>`;
    }

    function t(key) {
      return (uiTranslations[currentLanguage] && uiTranslations[currentLanguage][key])
        || uiTranslations.es[key]
        || key;
    }

    function applyLanguage(language) {
      currentLanguage = language === "en" ? "en" : "es";
      document.documentElement.lang = currentLanguage;
      document.title = t("documentTitle");
      const appEyebrow = document.getElementById("app-eyebrow");
      const appVersionChip = document.getElementById("app-version-chip");
      const appTitle = document.getElementById("app-title");
      const appSubtitle = document.getElementById("app-subtitle");
      const navUserLink = document.getElementById("nav-user-link");
      const navAdminLink = document.getElementById("nav-admin-link");
      const settingsTitle = document.getElementById("general-settings-title");
      const settingsSubtitle = document.getElementById("general-settings-subtitle");
      const settingsNote = document.getElementById("general-settings-note");
      const newProjectLabel = document.getElementById("new-project-label");
      const newProjectNote = document.getElementById("new-project-note");
      if (appEyebrow) appEyebrow.textContent = t("eyebrow");
      if (appVersionChip) appVersionChip.textContent = t("versionChip");
      if (appTitle) appTitle.textContent = t("appTitle");
      if (appSubtitle) appSubtitle.innerHTML = t("appSubtitle");
      if (navUserLink) navUserLink.textContent = t("navUser");
      if (navAdminLink) navAdminLink.textContent = t("navAdmin");
      if (settingsTitle) settingsTitle.textContent = t("settingsTitle");
      if (settingsSubtitle) settingsSubtitle.textContent = t("settingsSubtitle");
      if (settingsNote) settingsNote.textContent = t("settingsNote");
      if (newProjectLabel) newProjectLabel.textContent = t("newProjectLabel");
      if (createProjectBtn) createProjectBtn.textContent = t("createProject");
      if (quickProcessBtn) quickProcessBtn.textContent = t("quickProcess");
      if (newProjectNote) newProjectNote.textContent = t("newProjectNote");
    }

    function setProjectStatus(message, isError = false) {
      projectStatus.textContent = message;
      projectStatus.classList.toggle("error", Boolean(isError));
    }

    function markWorkspaceDirty(isDirty = true) {
      workspaceDirty = Boolean(isDirty);
    }

    function hasUnsavedWorkspaceWork() {
      return Boolean(workspaceDirty && lastBatchPayload);
    }

    const ACTIVE_PROJECT_STORAGE_KEY = "docpipe-active-project";

    function readStoredActiveProject() {
      try {
        const raw = window.localStorage.getItem(ACTIVE_PROJECT_STORAGE_KEY);
        if (!raw) {
          return null;
        }
        const parsed = JSON.parse(raw);
        const projectId = String(parsed?.projectId || "").trim();
        const section = String(parsed?.section || "").trim();
        if (!projectId) {
          return null;
        }
        return { projectId, section };
      } catch (error) {
        return null;
      }
    }

    function storeActiveProject(projectId, section = currentWorkspaceSection) {
      try {
        if (!projectId) {
          window.localStorage.removeItem(ACTIVE_PROJECT_STORAGE_KEY);
          return;
        }
        window.localStorage.setItem(
          ACTIVE_PROJECT_STORAGE_KEY,
          JSON.stringify({
            projectId,
            section: section || "overview",
          }),
        );
      } catch (error) {
      }
    }

    function clearStoredActiveProject(projectId = null) {
      try {
        const current = readStoredActiveProject();
        if (!projectId || current?.projectId === projectId) {
          window.localStorage.removeItem(ACTIVE_PROJECT_STORAGE_KEY);
        }
      } catch (error) {
      }
    }

    function clearWorkspacePayloads() {
      lastBatchPayload = null;
      lastNormalizationPayload = null;
      lastBenchmarkPayload = null;
      lastBudgetStudyPayload = null;
      currentBudgetRawRows = [];
      currentBudgetDisplayRows = [];
      markWorkspaceDirty(false);
    }

    function syncProjectPipelineCache(projectId) {
      if (!projectId) {
        return;
      }
      setProjectPipelineData(projectId, {
        batch: lastBatchPayload,
        normalization: lastNormalizationPayload,
        benchmark: lastBenchmarkPayload,
        budget: lastBudgetStudyPayload,
      });
    }

    function applyProjectPipelineCache(projectId, options = {}) {
      const { keepSection = false } = options;
      const cache = projectPipelineCache[projectId];
      if (!cache) {
        return false;
      }
      lastBatchPayload = cache.batch || null;
      lastNormalizationPayload = cache.normalization || null;
      lastBenchmarkPayload = cache.benchmark || null;
      lastBudgetStudyPayload = cache.budget || null;
      renderCurrentRun(lastBatchPayload);
      renderNormalizationResult(lastNormalizationPayload);
      if (lastBenchmarkPayload) {
        renderBenchmarkResult(lastBenchmarkPayload);
      } else if (hasNormalizedRows(lastNormalizationPayload)) {
        const benchmarkProgress = getProjectBenchmarkProgress(projectId);
        const processingMeta = projectProcessingMeta[projectId] || null;
        const benchmarkIsProcessing = isProjectBenchmarkRunning(projectId)
          || (processingMeta?.status === "processing" && normalizeWorkspaceStageKey(processingMeta?.stage) === "benchmark");
        renderBenchmarkPending(
          lastNormalizationPayload,
          benchmarkIsProcessing
            ? (processingMeta?.detail || benchmarkProgress?.detail || "Buscando benchmark de mercado...")
            : "Benchmark pendiente desde la normalización."
        );
      } else {
        renderBenchmarkPending(null, "Primero necesitas una normalización con filas utilizables.");
      }
      renderBudgetStudyResult(lastBudgetStudyPayload);
      if (keepSection) {
        switchWorkspaceSection(currentWorkspaceSection);
      } else {
        syncWorkspaceSectionAfterPipeline();
      }
      return Boolean(lastBatchPayload || lastNormalizationPayload || lastBenchmarkPayload || lastBudgetStudyPayload);
    }

    async function prepareProjectForFreshReprocess(projectId, detail = "Leyendo archivos y armando extracción.") {
      if (!projectId) {
        return;
      }
      await stopModuleProcess("extraction", { projectId, silent: true, force: true });
      await stopModuleProcess("normalization", { projectId, silent: true, force: true });
      await stopModuleProcess("budget", { projectId, silent: true, force: true });
      await stopModuleProcess("benchmark", { projectId, silent: true, force: true });
      stopBenchmarkStatusPolling(projectId);
      setProjectPipelineData(projectId, {
        batch: null,
        normalization: null,
        benchmark: null,
        benchmarkProgress: null,
        budget: null,
      });
      await syncProjectPipelineStateToBackend(projectId, {
        batch: null,
        normalization: null,
        benchmark: null,
        budget: null,
        processing: {
          status: "processing",
          stage: "Extracción",
          detail,
        },
      });
      if (isCurrentProject(projectId)) {
        applyProjectPipelineCache(projectId, { keepSection: true });
      }
    }

    function coerceProcessingStartedAt(value) {
      if (value === null || value === undefined || value === "") {
        return null;
      }
      if (typeof value === "number" && Number.isFinite(value)) {
        return value;
      }
      const parsed = Date.parse(String(value));
      return Number.isFinite(parsed) ? parsed : null;
    }

    function updateProjectProcessingMeta(projectId, status = "ready", detail = "", stage = "", startedAtOverride = null) {
      if (!projectId) {
        return;
      }
      const previous = projectProcessingMeta[projectId] || null;
      const normalizedStage = stage || previous?.stage || "";
      const preserveStart = status === "processing" && previous?.status === "processing" && previous?.stage === normalizedStage;
      const resolvedStartedAt = coerceProcessingStartedAt(startedAtOverride);
      projectProcessingMeta[projectId] = {
        status,
        detail,
        stage: normalizedStage,
        startedAt: status === "processing"
          ? (resolvedStartedAt || (preserveStart ? previous?.startedAt : Date.now()))
          : null,
      };
      projectCardStates[projectId] = status === "processing" ? "processing" : "ready";
      syncProcessingTicker();
      if (currentProject?.project_id === projectId) {
        refreshWorkspaceNavigation();
        renderProjectProcessingSummary();
        return;
      }
      if (appLayout?.classList.contains("landing")) {
        updateWelcomeProjectCards();
      }
    }

    function applyProjectRuntimeSnapshot(projectId, runtime = {}) {
      if (!projectId || !runtime || typeof runtime !== "object") {
        return;
      }
      const updates = {};
      if (Object.prototype.hasOwnProperty.call(runtime, "batch_payload")) {
        updates.batch = runtime.batch_payload;
      }
      if (Object.prototype.hasOwnProperty.call(runtime, "normalized_payload")) {
        updates.normalization = runtime.normalized_payload;
      }
      if (Object.prototype.hasOwnProperty.call(runtime, "benchmark_payload")) {
        updates.benchmark = runtime.benchmark_payload;
      }
      if (Object.prototype.hasOwnProperty.call(runtime, "benchmark_progress")) {
        updates.benchmarkProgress = runtime.benchmark_progress;
      }
      if (Object.prototype.hasOwnProperty.call(runtime, "budget_payload")) {
        updates.budget = runtime.budget_payload;
      }
      if (Object.prototype.hasOwnProperty.call(runtime, "benchmark_settings")) {
        updates.benchmarkSettings = runtime.benchmark_settings;
      }
      if (
        Object.prototype.hasOwnProperty.call(runtime, "processing")
        || Object.prototype.hasOwnProperty.call(runtime, "batch_payload")
        || Object.prototype.hasOwnProperty.call(runtime, "normalized_payload")
        || Object.prototype.hasOwnProperty.call(runtime, "benchmark_payload")
        || Object.prototype.hasOwnProperty.call(runtime, "benchmark_progress")
        || Object.prototype.hasOwnProperty.call(runtime, "budget_payload")
        || Object.prototype.hasOwnProperty.call(runtime, "benchmark_settings")
      ) {
        setProjectPipelineData(projectId, updates);
      }
      const processing = runtime.processing || null;
      if (processing && processing.status) {
        updateProjectProcessingMeta(
          projectId,
          processing.status,
          processing.detail || "",
          processing.stage || "",
          processing.started_at || null,
        );
      } else if (Object.prototype.hasOwnProperty.call(runtime, "processing")) {
        delete projectProcessingMeta[projectId];
        projectCardStates[projectId] = "ready";
        setProjectPipelineData(projectId, { benchmarkProgress: null });
        syncProcessingTicker();
        if (currentProject?.project_id === projectId) {
          refreshWorkspaceNavigation();
          renderProjectProcessingSummary();
        } else if (appLayout?.classList.contains("landing")) {
          updateWelcomeProjectCards();
        }
      } else if (runtime.benchmark_payload && isBenchmarkPayloadComplete(runtime.benchmark_payload)) {
        updateProjectProcessingMeta(projectId, "ready", "Proyecto procesado", "Listo");
      }
      latestProjects = latestProjects.map((project) => (
        project?.project_id === projectId ? mergeProjectRuntimeSnapshot(project, runtime) : project
      ));
      if (currentProject?.project_id === projectId) {
        currentProject = mergeProjectRuntimeSnapshot(currentProject, runtime);
      }
    }

    function mergeProjectRuntimeSnapshot(project, runtime = {}) {
      if (!project || !runtime || typeof runtime !== "object") {
        return project;
      }
      const nextRuntime = { ...(project.runtime || {}) };
      if (Object.prototype.hasOwnProperty.call(runtime, "processing")) {
        nextRuntime.processing = runtime.processing || null;
      }
      if (Object.prototype.hasOwnProperty.call(runtime, "benchmark_summary")) {
        nextRuntime.benchmark_summary = runtime.benchmark_summary || null;
      }
      if (Object.prototype.hasOwnProperty.call(runtime, "updated_at")) {
        nextRuntime.updated_at = runtime.updated_at || nextRuntime.updated_at || null;
      }
      if (Object.prototype.hasOwnProperty.call(runtime, "batch_payload")) {
        nextRuntime.has_batch = Boolean(runtime.batch_payload);
      }
      if (Object.prototype.hasOwnProperty.call(runtime, "normalized_payload")) {
        nextRuntime.has_normalized = Boolean(runtime.normalized_payload);
      }
      if (Object.prototype.hasOwnProperty.call(runtime, "benchmark_payload")) {
        nextRuntime.has_benchmark = Boolean(runtime.benchmark_payload);
      }
      if (Object.prototype.hasOwnProperty.call(runtime, "budget_payload")) {
        nextRuntime.has_budget = Boolean(runtime.budget_payload);
      }
      return {
        ...project,
        runtime: nextRuntime,
      };
    }

    function stopBenchmarkStatusPolling(projectId) {
      const timerId = benchmarkStatusPollers[projectId];
      if (timerId) {
        window.clearInterval(timerId);
        delete benchmarkStatusPollers[projectId];
      }
    }

    async function fetchBenchmarkStatus(projectId) {
      if (!projectId) {
        return;
      }
      const response = await fetch(`/api/projects/${encodeURIComponent(projectId)}/benchmark/status`);
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        throw new Error(payload.detail || "No fue posible consultar el benchmark.");
      }
      const stillRunning = Boolean(payload.running) || payload.processing?.status === "processing";
      applyProjectRuntimeSnapshot(projectId, payload);
      if (isCurrentProject(projectId)) {
        applyProjectPipelineCache(projectId, { keepSection: true });
        if (stillRunning) {
          setProcessingState(true, payload.processing?.detail || "Buscando referencias de mercado para el benchmark.", "project", projectId);
        } else {
          setProcessingState(false, "La app está leyendo y organizando el lote.", "project", projectId);
        }
      } else {
        updateWelcomeProjectCards();
      }
      if (!stillRunning) {
        stopBenchmarkStatusPolling(projectId);
      }
    }

    function startBenchmarkStatusPolling(projectId, options = {}) {
      if (!projectId) {
        return;
      }
      if (benchmarkStatusPollers[projectId]) {
        return;
      }
      const runImmediately = options.runImmediately ?? true;
      const tick = () => {
        fetchBenchmarkStatus(projectId).catch(() => {});
      };
      benchmarkStatusPollers[projectId] = window.setInterval(tick, 3000);
      if (runImmediately) {
        tick();
      }
    }

    function confirmWorkspaceReset(message = "Hay resultados sin guardar en esta vista. Si continÃºas, se perderÃ¡n los cambios no guardados. Â¿Deseas seguir?") {
      if (!hasUnsavedWorkspaceWork()) {
        return true;
      }
      return window.confirm(message);
    }

    function setLandingLayout(isLanding, showCreate = false) {
      if (!appLayout) {
        return;
      }
      appLayout.classList.toggle("landing", Boolean(isLanding));
      appLayout.classList.toggle("show-create", false);
      if (projectSidebar) {
        projectSidebar.hidden = !Boolean(isLanding);
      }
      if (workspaceHeader) {
        workspaceHeader.hidden = Boolean(isLanding);
      }
      if (moduleTabs) {
        moduleTabs.hidden = true;
      }
    }

    function renderWelcomeWorkspace(projects = latestProjects, options = {}) {
      const { force = false, preserveProcessing = false } = options;
      if (!force && !confirmWorkspaceReset()) {
        return false;
      }
      latestProjects = projects || [];
      currentProject = null;
      clearStoredActiveProject();
      if (!preserveProcessing) {
        clearWorkspacePayloads();
      }
      currentWorkspaceSection = "overview";
      setLandingLayout(true, false);
      setProjectStatus("");
      workspaceBody.innerHTML = `
        <div class="welcome-shell">
          <article class="action-card">
            <h3>Proyectos</h3>
            ${
              latestProjects.length
                ? `
                  <!-- Cambio visual: buscador preparado para escalabilidad futura -->
                  <div class="search-shell">
                    <input class="search-input" type="text" placeholder="Buscar proyecto..." />
                  </div>
                  <div class="welcome-projects">
                    ${latestProjects.map((project) => {
                      const presentation = getProjectCardPresentation(project);
                      return `
                      <article class="project-card welcome-card" data-project-card="${escapeHtml(project.project_id)}">
                        <div class="project-card-head">
                          <div>
                            <p class="project-name">${escapeHtml(project.name)}</p>
                            <div class="welcome-card-status">
                              <span class="pill ${presentation.labelClass}" data-project-card-status>
                                ${presentation.label}
                              </span>
                            </div>
                            <p class="card-copy" data-project-card-copy>${escapeHtml(presentation.copy)}</p>
                            <div class="welcome-card-status">
                              <span class="status-dot" aria-hidden="true"></span>
                              <span>Activo</span>
                              <span>&bull;</span>
                              <span>${escapeHtml(project.saved_runs || 0)} ${Number(project.saved_runs || 0) === 1 ? "ejecuci&#243;n" : "ejecuciones"}</span>
                            </div>
                          </div>
                          <div class="project-menu-wrap">
                            <button class="project-kebab-btn" type="button" onclick="toggleProjectMenu(event, '${escapeHtml(project.project_id)}')" aria-label="Opciones del proyecto" aria-expanded="false">&#8942;</button>
                            <div class="project-menu" id="project-menu-${escapeHtml(project.project_id)}">
                              <button class="project-menu-item" type="button" onclick="deleteProject(event, '${escapeHtml(project.project_id)}', '${escapeHtml(project.name)}')">Eliminar proyecto</button>
                            </div>
                          </div>
                        </div>
                        <div class="project-card-actions">
                          <button class="secondary" type="button" onclick="selectProject('${escapeHtml(project.project_id)}')">Abrir</button>
                        </div>
                      </article>
                    `;
                    }).join("")}
                   </div>`
                : '<div class="welcome-empty">Todavía no hay proyectos creados.</div>'
            }
          </article>
        </div>
        `;
      updateWelcomeProjectCards();
      syncProcessingTicker();
      return true;
    }

    function openProjectCreator() {
      landingCreateVisible = false;
      setLandingLayout(true, false);
      setProjectStatus("Completa el nombre si quieres o carga el archivo para crear y procesar el proyecto.");
      projectNameInput.focus();
    }

    function renderProjectProcessingSummary() {
      const root = document.getElementById("project-processing-summary");
      if (!root) {
        return;
      }
      const processingMeta = getCurrentProjectProcessingMeta();
      const shouldShow = Boolean(
        (currentProcessingActive && currentProcessingProjectId && currentProcessingProjectId === currentProject?.project_id)
        || processingMeta?.status === "processing"
      );
      root.classList.toggle("active", shouldShow);
      if (!shouldShow) {
        return;
      }
      const titleNode = root.querySelector("[data-project-processing-title]");
      const detailNode = root.querySelector("[data-project-processing-detail]");
      const elapsedNode = root.querySelector("[data-project-processing-elapsed]");
      const stagesNode = root.querySelector("[data-project-processing-stages]");
      const extractionState = getOverviewStageState("extraction");
      const normalizationState = getOverviewStageState("normalization");
      const benchmarkState = getOverviewStageState("benchmark");
      const budgetState = getOverviewStageState("budget");
      const activeStage = normalizeWorkspaceStageKey(processingMeta?.stage);
      const currentTitle = activeStage === "benchmark"
        ? "Procesando benchmark"
        : activeStage === "budget"
          ? "Construyendo presupuesto"
          : activeStage === "normalization"
            ? "Procesando normalización"
            : activeStage === "extraction"
              ? "Procesando extracción"
              : budgetState === "Listo"
                ? "Procesamiento del proyecto"
                : "Actualizando proyecto";
      if (titleNode) {
        titleNode.textContent = currentTitle;
      }
      if (detailNode) {
        detailNode.textContent = processingMeta?.detail || currentProcessingDetail || "El sistema está procesando el proyecto.";
      }
      if (elapsedNode) {
        const elapsed = formatElapsedClock(processingMeta?.startedAt);
        elapsedNode.textContent = elapsed ? `Tiempo: ${elapsed}` : "Tiempo: 00:00";
      }
      if (stagesNode) {
        const stages = [
          ["Extracción", extractionState],
          ["Normalización", normalizationState],
          ["Benchmark", benchmarkState],
          ["Presupuesto", budgetState],
        ];
        stagesNode.innerHTML = stages.map(([label, state]) => {
          const variant = state === "Listo" ? "ready" : state === "Procesando" ? "processing" : state === "Disponible" ? "available" : "pending";
          const mark = state === "Listo"
            ? '<span class="stage-mark ready" aria-hidden="true">&#10003;</span>'
            : '<span class="stage-mark stage-spinner" aria-hidden="true"></span>';
          return `<span class="project-stage-pill ${variant}">${mark}<span>${escapeHtml(label)}</span></span>`;
        }).join("");
      }
    }

    function setProcessingState(isProcessing, detail = "La app estÃ¡ leyendo y organizando el lote.", scope = "project", projectId = currentProject?.project_id || null) {
      const affectQuick = scope === "global";
      currentProcessingActive = Boolean(isProcessing) && scope === "project";
      if (scope === "project") {
        if (isProcessing) {
          currentProcessingProjectId = projectId || currentProject?.project_id || null;
        } else if (!projectId || currentProcessingProjectId === projectId) {
          currentProcessingProjectId = null;
        }
      }
      currentProcessingDetail = detail;
      if (quickProcessingIndicator) {
        quickProcessingIndicator.classList.toggle("active", Boolean(isProcessing && affectQuick));
        const detailNode = quickProcessingIndicator.querySelector("small");
        if (detailNode && affectQuick) {
          detailNode.textContent = detail;
        }
      }
      const runProcessingIndicator = document.getElementById("run-processing-indicator");
      if (runProcessingIndicator) {
        runProcessingIndicator.classList.toggle("active", Boolean(isProcessing));
        const detailNode = runProcessingIndicator.querySelector("small");
        if (detailNode) {
          detailNode.textContent = detail;
        }
      }
      const buttons = scope === "global"
        ? [createProjectBtn, quickProcessBtn, document.getElementById("process-run-btn"), document.getElementById("rerun-ai-btn")]
        : [document.getElementById("process-run-btn"), document.getElementById("rerun-ai-btn"), document.getElementById("rerun-ai-measured-btn"), document.getElementById("rerun-ai-aggressive-btn")];
      const currentStage = scope === "global" ? "" : normalizeWorkspaceStageKey(getCurrentProjectProcessingMeta()?.stage);
      const allowReprocessDuringBenchmark = scope !== "global" && currentStage === "benchmark";
      buttons
        .filter(Boolean)
        .forEach((button) => {
          button.disabled = Boolean(isProcessing && !allowReprocessDuringBenchmark);
        });
      renderProjectProcessingSummary();
      syncProcessingTicker();
    }

    function switchWorkspaceSection(section) {
      currentWorkspaceSection = section;
      if (currentProject?.project_id) {
        storeActiveProject(currentProject.project_id, section);
      }
      document.querySelectorAll("[data-workspace-nav]").forEach((button) => {
        button.classList.toggle("active", button.dataset.workspaceNav === section);
      });
      document.querySelectorAll("[data-workspace-pane]").forEach((pane) => {
        pane.classList.toggle("active", pane.dataset.workspacePane === section);
      });
      renderProjectProcessingSummary();
    }

    function renderWorkspaceNavButton(section, label, trackStage = false) {
      const active = currentWorkspaceSection === section;
      const shouldTrackStage = Boolean(trackStage);
      const state = shouldTrackStage ? getOverviewStageState(section) : "";
      let statusMarkup = "";
      if (shouldTrackStage) {
        if (state === "Listo") {
          statusMarkup = '<span class="nav-stage-status ready" aria-hidden="true">&#10003;</span>';
        } else if (state === "Procesando") {
          statusMarkup = '<span class="nav-stage-status processing" aria-hidden="true"></span>';
        } else if (state === "Revisión") {
          statusMarkup = '<span class="nav-stage-status review" aria-hidden="true">!</span>';
        } else if (state === "Disponible") {
          statusMarkup = '<span class="nav-stage-status available" aria-hidden="true"></span>';
        } else {
          statusMarkup = '<span class="nav-stage-status pending" aria-hidden="true"></span>';
        }
      }
      return `<button class="workspace-nav-btn ${active ? "active" : ""}" data-workspace-nav="${section}" type="button">${statusMarkup}<span>${label}</span></button>`;
    }

    function refreshWorkspaceNavigation() {
      const navRoot = workspaceBody?.querySelector(".workspace-nav");
      if (!navRoot) {
        renderProjectProcessingSummary();
        return;
      }
      navRoot.innerHTML = `
        ${renderWorkspaceNavButton("overview", "Archivos fuente")}
        ${renderWorkspaceNavButton("extraction", "Extracción", true)}
        ${renderWorkspaceNavButton("normalization", "Normalización", true)}
        ${renderWorkspaceNavButton("benchmark", "Benchmark", true)}
        ${renderWorkspaceNavButton("budget", "Estudio de presupuestos", true)}
        ${renderWorkspaceNavButton("saved", "Guardados")}
      `;
      navRoot.querySelectorAll("[data-workspace-nav]").forEach((button) => {
        button.addEventListener("click", () => switchWorkspaceSection(button.dataset.workspaceNav));
      });
      renderProjectProcessingSummary();
    }

    function syncWorkspaceSectionAfterPipeline() {
      if ((lastBenchmarkPayload && !isBenchmarkPayloadComplete(lastBenchmarkPayload)) || projectHasPendingBenchmark(currentProject?.project_id)) {
        switchWorkspaceSection("benchmark");
        return;
      }
      if (hasBudgetRows(lastBudgetStudyPayload)) {
        switchWorkspaceSection("budget");
        return;
      }
      if ((lastBenchmarkPayload && isBenchmarkPayloadComplete(lastBenchmarkPayload)) || (benchmarkBuildInFlight && activeBenchmarkProjectId === currentProject?.project_id)) {
        switchWorkspaceSection("benchmark");
        return;
      }
      if (hasNormalizedRows(lastNormalizationPayload)) {
        switchWorkspaceSection("normalization");
        return;
      }
      if (lastBatchPayload) {
        switchWorkspaceSection("extraction");
        return;
      }
      switchWorkspaceSection("overview");
    }

    function getOverviewStageState(stage) {
      if (isWorkspaceStageProcessing(stage)) {
        return "Procesando";
      }
      if (stage === "extraction") {
        if (hasUsableExtractionPayload(lastBatchPayload)) {
          return "Listo";
        }
        return lastBatchPayload ? "Revisión" : "Pendiente";
      }
      if (stage === "normalization") {
        if (hasNormalizedRows(lastNormalizationPayload)) {
          return "Listo";
        }
        return hasUsableExtractionPayload(lastBatchPayload) ? "Disponible" : "Pendiente";
      }
      if (stage === "benchmark") {
        if (lastBenchmarkPayload && isBenchmarkPayloadComplete(lastBenchmarkPayload)) {
          const summary = lastBenchmarkPayload.summary || {};
          const processedRows = Number(summary.processed_rows || lastBenchmarkPayload.rows?.length || 0);
          const rowsWithCost = Number(summary.rows_with_cost || 0);
          if (processedRows > 0 && rowsWithCost === 0) {
            return "Revisión";
          }
          return "Listo";
        }
        if (hasNormalizedRows(lastNormalizationPayload) && ((benchmarkBuildInFlight && activeBenchmarkProjectId === currentProject?.project_id) || projectHasPendingBenchmark(currentProject?.project_id))) {
          return "Procesando";
        }
        return hasNormalizedRows(lastNormalizationPayload) ? "Disponible" : "Pendiente";
      }
      if (stage === "budget") {
        if (hasBudgetRows(lastBudgetStudyPayload)) {
          return "Listo";
        }
        return hasNormalizedRows(lastNormalizationPayload) ? "Disponible" : "Pendiente";
      }
      return "Pendiente";
    }

    function getOverviewStageVariant(stage) {
      const state = getOverviewStageState(stage);
      if (state === "Listo") {
        return "ready";
      }
      if (state === "Disponible") {
        return "available";
      }
      if (state === "Revisión") {
        return "partial_review";
      }
      if (state === "Procesando") {
        return "partial_review";
      }
      return "pending";
    }

    function updateOverviewPane() {
      const extractionEl = document.querySelector("[data-overview-state='extraction']");
      const normalizationEl = document.querySelector("[data-overview-state='normalization']");
      const benchmarkEl = document.querySelector("[data-overview-state='benchmark']");
      const budgetEl = document.querySelector("[data-overview-state='budget']");
      if (extractionEl) {
        const state = getOverviewStageState("extraction");
        extractionEl.className = `stage-status ${getOverviewStageVariant("extraction")}`;
        extractionEl.innerHTML = `<span class="stage-status-dot" aria-hidden="true">${state === "Listo" ? "✓" : state === "Disponible" ? "•" : ""}</span><span>${escapeHtml(state)}</span>`;
      }
      if (normalizationEl) {
        const state = getOverviewStageState("normalization");
        normalizationEl.className = `stage-status ${getOverviewStageVariant("normalization")}`;
        normalizationEl.innerHTML = `<span class="stage-status-dot" aria-hidden="true">${state === "Listo" ? "✓" : state === "Disponible" ? "•" : ""}</span><span>${escapeHtml(state)}</span>`;
      }
      if (benchmarkEl) {
        const state = getOverviewStageState("benchmark");
        benchmarkEl.className = `stage-status ${getOverviewStageVariant("benchmark")}`;
        benchmarkEl.innerHTML = `<span class="stage-status-dot" aria-hidden="true">${state === "Listo" ? "✓" : state === "Disponible" ? "•" : ""}</span><span>${escapeHtml(state)}</span>`;
      }
      if (budgetEl) {
        const state = getOverviewStageState("budget");
        budgetEl.className = `stage-status ${getOverviewStageVariant("budget")}`;
        budgetEl.innerHTML = `<span class="stage-status-dot" aria-hidden="true">${state === "Listo" ? "✓" : state === "Disponible" ? "•" : ""}</span><span>${escapeHtml(state)}</span>`;
      }
      renderProjectProcessingSummary();
    }

    function currentRunNameValue() {
      return document.getElementById("run-name")?.value.trim() || "";
    }

    function closeProjectMenus() {
      document.querySelectorAll(".project-menu.open").forEach((menu) => {
        menu.classList.remove("open");
      });
      document.querySelectorAll(".project-kebab-btn[aria-expanded='true']").forEach((button) => {
        button.setAttribute("aria-expanded", "false");
      });
    }

    function toggleProjectMenu(event, projectId) {
      event.preventDefault();
      event.stopPropagation();
      const menu = document.getElementById(`project-menu-${projectId}`);
      const button = event.currentTarget;
      if (!menu || !button) {
        return;
      }
      const willOpen = !menu.classList.contains("open");
      closeProjectMenus();
      if (willOpen) {
        menu.classList.add("open");
        button.setAttribute("aria-expanded", "true");
      }
    }

    function shouldShowButtonBusyFeedback(button) {
      if (!button) return false;
      if (button.classList.contains("workspace-nav-btn")) return false;
      if (button.classList.contains("project-kebab-btn")) return false;
      if (button.classList.contains("budget-sort-btn")) return false;
      if (button.classList.contains("budget-expandable-toggle")) return false;
      if (button.classList.contains("modal-close-btn")) return false;
      if (button.classList.contains("config-close-btn")) return false;
      return true;
    }

    function triggerButtonFeedback(button) {
      if (!button) return;
      button.classList.remove("btn-feedback-tap");
      void button.offsetWidth;
      button.classList.add("btn-feedback-tap");
      window.clearTimeout(button._tapFeedbackTimer);
      button._tapFeedbackTimer = window.setTimeout(() => {
        button.classList.remove("btn-feedback-tap");
      }, 180);
      if (!shouldShowButtonBusyFeedback(button)) return;
      button.classList.add("btn-feedback-working");
      window.clearTimeout(button._busyFeedbackTimer);
      const holdMs = Number(button.dataset.feedbackMs || 900);
      button._busyFeedbackTimer = window.setTimeout(() => {
        button.classList.remove("btn-feedback-working");
      }, holdMs);
    }

    function installGlobalButtonFeedback() {
      document.addEventListener("click", (event) => {
        const button = event.target.closest("button");
        if (!button) return;
        triggerButtonFeedback(button);
      }, true);
    }

    function readJsonResponse(response) {
      return response.text().then((text) => {
        if (!text) {
          return {};
        }
        try {
          return JSON.parse(text);
        } catch (error) {
          throw new Error(text);
        }
      });
    }

    function currentAiPayload() {
      const pdfRescue = currentPdfRescuePayload();
      return {
        ai_available: "true",
        ai_manual: "false",
        ai_auto: "true",
        ai_provider: aiProviderInput.value,
        ai_api_key: aiApiKeyInput.value,
        ai_model: aiModelInput.value,
        ai_base_url: aiBaseUrlInput.value,
        pdf_rescue_enabled: String(Boolean(pdfRescue.enabled)),
        pdf_rescue_provider: pdfRescue.provider,
        docling_base_url: pdfRescue.base_url,
        docling_api_key: pdfRescue.api_key,
        docling_timeout_seconds: String(pdfRescue.timeout_seconds),
        docling_ocr_mode: pdfRescue.ocr_mode,
        docling_table_mode: pdfRescue.table_mode,
      };
    }

    function currentPdfRescuePayload() {
      return {
        enabled: Boolean(pdfRescueEnabledInput?.checked),
        provider: "docling",
        base_url: doclingBaseUrlInput?.value || "http://127.0.0.1:5001",
        api_key: doclingApiKeyInput?.value || "",
        timeout_seconds: Number(doclingTimeoutSecondsInput?.value || 120),
        ocr_mode: doclingOcrModeInput?.value || "auto",
        table_mode: doclingTableModeInput?.value || "accurate",
      };
    }

    function normalizationModeForProcessOptions(options = {}) {
      if (options.normalizationMode) {
        return options.normalizationMode;
      }
      if (options.forceManual && options.pdfPolicy === "ai_aggressive") {
        return "ai_aggressive";
      }
      if (options.forceManual) {
        return "ai_measured";
      }
      return "auto";
    }

      const pipelineAiProviderDefaults = {
        deepseek: {
          model: "deepseek-chat",
          base_url: "https://api.deepseek.com",
        },
        gemini: {
          model: "gemini-3-flash-preview",
          base_url: "https://generativelanguage.googleapis.com",
        },
        openai: {
          model: "gpt-4o-mini",
          base_url: "https://api.openai.com/v1",
        },
        claude: {
          model: "claude-sonnet-4-20250514",
          base_url: "https://api.anthropic.com/v1",
        },
        disabled: {
          model: "",
          base_url: "",
        },
      };

      function applyPipelineAiProviderDefaults(provider, options = {}) {
        const defaults = pipelineAiProviderDefaults[provider] || pipelineAiProviderDefaults.deepseek;
        if (!options.keepModelIfFilled || !aiModelInput.value.trim()) {
          aiModelInput.value = options.preferredModel || defaults.model;
        }
        if (!options.keepBaseUrlIfFilled || !aiBaseUrlInput.value.trim()) {
          aiBaseUrlInput.value = options.preferredBaseUrl || defaults.base_url;
        }
        if (provider === "disabled") {
          aiModelInput.value = "";
          aiBaseUrlInput.value = "";
        }
      }

      const benchmarkProviderDefaults = {
        gemini: {
          model: "gemini-3-flash-preview",
          base_url: "https://generativelanguage.googleapis.com",
        },
      openai: {
        model: "gpt-4o-mini-search-preview",
        base_url: "https://api.openai.com/v1",
      },
      claude: {
        model: "claude-sonnet-4-20250514",
        base_url: "https://api.anthropic.com/v1",
      },
      deepseek: {
        model: "deepseek-chat",
        base_url: "https://api.deepseek.com",
      },
      disabled: {
        model: "",
        base_url: "",
      },
    };

    function benchmarkUsesHostedSearchProvider(provider = "") {
      return ["gemini", "openai", "claude"].includes(String(provider || "").trim().toLowerCase());
    }

      const staticBenchmarkModelChoices = {
        gemini: [
          { name: "gemini-2.5-pro", label: "Gemini 2.5 Pro", group: "Estables" },
          { name: "gemini-2.5-flash", label: "Gemini 2.5 Flash", group: "Estables" },
          { name: "gemini-pro-latest", label: "Gemini Pro Latest", group: "Latest" },
          { name: "gemini-flash-latest", label: "Gemini Flash Latest", group: "Latest" },
        { name: "gemini-flash-lite-latest", label: "Gemini Flash-Lite Latest", group: "Latest" },
        { name: "gemini-3-pro-preview", label: "Gemini 3 Pro Preview", group: "Preview" },
        { name: "gemini-3-flash-preview", label: "Gemini 3 Flash Preview", group: "Preview" },
        { name: "gemini-3.1-pro-preview", label: "Gemini 3.1 Pro Preview", group: "Preview" },
        { name: "gemini-3.1-flash-lite-preview", label: "Gemini 3.1 Flash Lite Preview", group: "Preview" },
      ],
      openai: [
        { name: "gpt-4o-mini-search-preview", label: "GPT-4o Mini Search Preview", group: "Preview" },
        { name: "gpt-4o-search-preview", label: "GPT-4o Search Preview", group: "Preview" },
      ],
      claude: [
        { name: "claude-sonnet-4-20250514", label: "Claude Sonnet 4", group: "Estables" },
        { name: "claude-3-7-sonnet-latest", label: "Claude 3.7 Sonnet", group: "Latest" },
      ],
      deepseek: [
        { name: "deepseek-chat", label: "DeepSeek Chat", group: "Estables" },
        { name: "deepseek-reasoner", label: "DeepSeek Reasoner", group: "Estables" },
      ],
      disabled: [],
    };

    function currentBenchmarkSettingsPayload() {
      return {
        provider: benchmarkProviderInput.value,
        api_key: benchmarkApiKeyInput.value,
        model: benchmarkModelInput.value.trim(),
        base_url: benchmarkBaseUrlInput.value.trim(),
        country_focus: benchmarkCountryFocusInput.value.trim(),
        alternate_countries: benchmarkAltCountriesInput.value
          .split(",")
          .map((value) => value.trim())
          .filter(Boolean),
        allow_international_refs: benchmarkAllowInternationalInput.checked,
        import_markup_percent: benchmarkImportMarkupInput.value.trim(),
        allow_marketplace: benchmarkAllowMarketplaceInput.checked,
        minimum_compatibility: benchmarkMinimumCompatibilityInput.value,
        confidence_threshold: benchmarkConfidenceThresholdInput.value.trim(),
        ai_batch_size: benchmarkBatchSizeInput.value.trim(),
      };
    }

    function applyBenchmarkProviderDefaults(provider, options = {}) {
      const defaults = benchmarkProviderDefaults[provider] || benchmarkProviderDefaults.gemini;
      ensureBenchmarkModelOptions(staticBenchmarkModelChoices[provider] || [], options.preferredModel || defaults.model);
      if (!options.keepModelIfFilled || !benchmarkModelInput.value.trim()) {
        benchmarkModelInput.value = defaults.model;
      }
      if (!options.keepBaseUrlIfFilled || !benchmarkBaseUrlInput.value.trim()) {
        benchmarkBaseUrlInput.value = defaults.base_url;
      }
    }

    function ensureBenchmarkModelOptions(models, preferredValue = "") {
      const modelList = Array.isArray(models) ? models : [];
      benchmarkModelInput.innerHTML = "";
      const normalizedModels = modelList.length ? modelList : [{ name: preferredValue || "", label: preferredValue || "Modelo" }];
      const groupedModels = new Map();
      normalizedModels.forEach((model) => {
        const groupName = model.group || "Otros";
        if (!groupedModels.has(groupName)) {
          groupedModels.set(groupName, []);
        }
        groupedModels.get(groupName).push(model);
      });
      groupedModels.forEach((items, groupName) => {
        const useOptgroup = groupName && groupName !== "Otros";
        const container = useOptgroup ? document.createElement("optgroup") : benchmarkModelInput;
        if (useOptgroup) {
          container.label = groupName;
        }
        items.forEach((model) => {
          const option = document.createElement("option");
          option.value = model.name || "";
          option.textContent = model.label || model.name || "Modelo";
          container.appendChild(option);
        });
        if (useOptgroup) {
          benchmarkModelInput.appendChild(container);
        }
      });
      if (preferredValue) {
        const exists = normalizedModels.some((model) => model.name === preferredValue);
        if (!exists) {
          const option = document.createElement("option");
          option.value = preferredValue;
          option.textContent = preferredValue;
          benchmarkModelInput.appendChild(option);
        }
        benchmarkModelInput.value = preferredValue;
      } else if (normalizedModels[0]) {
        benchmarkModelInput.value = normalizedModels[0].name || "";
      }
    }

    async function refreshBenchmarkModelOptions(options = {}) {
      const provider = options.provider || benchmarkProviderInput.value;
      const preferredModel = options.preferredModel || benchmarkModelInput.value || (benchmarkProviderDefaults[provider] || {}).model || "";
      try {
        const response = await fetch("/api/benchmark/models", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            benchmark_settings: currentBenchmarkSettingsPayload(),
          }),
        });
        const payload = await readJsonResponse(response);
        if (!response.ok) {
          throw new Error(payload.detail || "No fue posible cargar los modelos de benchmark.");
        }
        ensureBenchmarkModelOptions(payload.models || staticBenchmarkModelChoices[provider] || [], preferredModel || payload.recommended_model || "");
        if (provider === "gemini") {
          setBenchmarkConfigStatus(`Modelos Gemini cargados: ${payload.models?.length || 0} opciones disponibles entre estables, latest y preview.`);
        }
      } catch (error) {
        ensureBenchmarkModelOptions(staticBenchmarkModelChoices[provider] || [], preferredModel);
        setBenchmarkConfigStatus(error.message || "No fue posible cargar los modelos del proveedor.", true);
      }
    }

    function currentNumberFormatPayload() {
      return {
        decimal_separator: numberDecimalSeparatorInput.value,
        thousand_separator: numberThousandSeparatorInput.value,
        null_label: numberNullLabelInput.value || "null",
        hide_decimals: numberHideDecimalsInput.checked,
      };
    }

    function currentRegionalPayload() {
      return {
        country: regionalCountryInput.value.trim(),
        state: regionalStateInput.value.trim(),
        city: regionalCityInput.value.trim(),
        currency: regionalCurrencyInput.value.trim(),
        timezone: regionalTimezoneInput.value.trim(),
        language: regionalLanguageInput.value,
        ...currentNumberFormatPayload(),
      };
    }

    function currentUserProfilePayload() {
      return {
        first_name: userFirstNameInput.value.trim(),
        last_name: userLastNameInput.value.trim(),
        company: userCompanyInput.value.trim(),
        email: userEmailInput.value.trim(),
      };
    }

    function formatConfiguredNumber(value, options = {}) {
      if (value === null || value === undefined || value === "") {
        return currentRegionalSettings.null_label || "â€”";
      }
      const parsed = Number(value);
      if (!Number.isFinite(parsed)) {
        return String(value);
      }
      const hideDecimals = options.hideDecimals ?? Boolean(currentRegionalSettings.hide_decimals);
      const minimumFractionDigits = hideDecimals ? 0 : (options.minimumFractionDigits ?? 2);
      const maximumFractionDigits = hideDecimals ? 0 : (options.maximumFractionDigits ?? 2);
      const normalized = parsed.toLocaleString("en-US", {
        minimumFractionDigits,
        maximumFractionDigits,
      });
      const thousandSeparator = currentRegionalSettings.thousand_separator ?? "";
      const decimalSeparator = currentRegionalSettings.decimal_separator || ",";
      let [integerPart, decimalPart] = normalized.split(".");
      integerPart = integerPart.replaceAll(",", thousandSeparator);
      if (!decimalPart || hideDecimals) {
        return integerPart;
      }
      return `${integerPart}${decimalSeparator}${decimalPart}`;
    }

    function renderClock() {
      const timezone = currentRegionalSettings.timezone || "America/Bogota";
      const now = new Date();
      const offsetParts = new Intl.DateTimeFormat("en-US", {
        timeZone: timezone,
        timeZoneName: "shortOffset",
      }).formatToParts(now);
      const offsetLabel = offsetParts.find((part) => part.type === "timeZoneName")?.value?.replace("GMT", "UTC") || "UTC";
      contextTimezonePill.textContent = `${offsetLabel} · ${timezone}`;
      contextClockDate.textContent = new Intl.DateTimeFormat("es-CO", {
        dateStyle: "full",
        timeZone: timezone,
      }).format(now);
      contextClockTime.textContent = new Intl.DateTimeFormat("es-CO", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false,
        timeZone: timezone,
      }).format(now);
    }

    function startClock() {
      if (clockTimer) {
        clearInterval(clockTimer);
      }
      renderClock();
      clockTimer = setInterval(renderClock, 1000);
    }

    async function loadFxSummary() {
      const currency = (currentRegionalSettings.currency || "COP").toUpperCase();
      fxTargetPill.textContent = currency;
      fxUsdValue.textContent = "Cargandoâ€¦";
      fxEurValue.textContent = "Cargandoâ€¦";
      try {
        const response = await fetch(`/api/fx/summary?currency=${encodeURIComponent(currency)}`);
        const payload = await readJsonResponse(response);
        if (!response.ok || payload.supported === false) {
          fxUsdValue.textContent = "No disponible";
          fxEurValue.textContent = "No disponible";
          return;
        }
        fxUsdValue.textContent = `${formatConfiguredNumber(payload.usd_to_target, { hideDecimals: true })} ${currency}`;
        fxEurValue.textContent = `${formatConfiguredNumber(payload.eur_to_target, { hideDecimals: true })} ${currency}`;
      } catch (error) {
        fxUsdValue.textContent = "No disponible";
        fxEurValue.textContent = "No disponible";
      }
    }

    function scheduleFxRefresh() {
      if (fxRefreshTimer) {
        clearInterval(fxRefreshTimer);
      }
      loadFxSummary();
      fxRefreshTimer = setInterval(loadFxSummary, 15 * 60 * 1000);
    }

    function updateGeneralSettingsPill(payload) {
      const configured = Boolean(
        payload?.ai?.api_key_configured
        || payload?.benchmark?.api_key_configured
        || payload?.pdf_rescue?.enabled
        || payload?.user?.first_name
        || payload?.user?.company
        || payload?.regional?.country
      );
      generalSettingsPill.textContent = configured ? "Guardada" : "Pendiente";
      generalSettingsPill.className = configured ? "badge accepted" : "badge";
    }

    function applyAiSettings(settings) {
      const provider = settings.ai_provider || "deepseek";
      aiProviderInput.value = provider;
      applyPipelineAiProviderDefaults(provider, {
        keepModelIfFilled: false,
        keepBaseUrlIfFilled: false,
        preferredModel: settings.ai_model || "",
        preferredBaseUrl: settings.ai_base_url || "",
      });
      aiApiKeyInput.value = "";
      aiApiKeyInput.placeholder = settings.api_key_configured
        ? "API key ya guardada. Pega otra solo si deseas reemplazarla."
        : "Pega aquí tu API key";
      setAiConfigStatus(
        settings.api_key_configured
          ? `Configuración cargada: ${settings.ai_provider || "deepseek"} / automático por defecto`
          : "Todavía no hay una configuración IA guardada para este proveedor."
      );
    }

    function applyBenchmarkSettings(settings) {
      const provider = settings.provider || "gemini";
      benchmarkProviderInput.value = provider;
      applyBenchmarkProviderDefaults(provider, {
        keepModelIfFilled: false,
        keepBaseUrlIfFilled: false,
        preferredModel: settings.model || "",
      });
      benchmarkModelInput.value = settings.model || benchmarkModelInput.value;
      benchmarkBaseUrlInput.value = settings.base_url || benchmarkBaseUrlInput.value;
      benchmarkCountryFocusInput.value = settings.country_focus || "Colombia";
      benchmarkAltCountriesInput.value = Array.isArray(settings.alternate_countries)
        ? settings.alternate_countries.join(", ")
        : "";
      benchmarkImportMarkupInput.value = settings.import_markup_percent ?? "30";
      benchmarkMinimumCompatibilityInput.value = settings.minimum_compatibility || "equivalente";
      benchmarkConfidenceThresholdInput.value = settings.confidence_threshold ?? "0.55";
      benchmarkBatchSizeInput.value = settings.ai_batch_size ?? "10";
      benchmarkAllowInternationalInput.checked = Boolean(settings.allow_international_refs);
      benchmarkAllowMarketplaceInput.checked = Boolean(settings.allow_marketplace ?? true);
      benchmarkApiKeyInput.value = "";
      benchmarkApiKeyInput.placeholder = settings.api_key_configured
        ? "API key ya guardada. Pega otra solo si deseas reemplazarla."
        : "Pega aqu? la API key del benchmark";
      setBenchmarkConfigStatus(
        settings.api_key_configured
          ? `Benchmark cargado: ${provider} / ${benchmarkModelInput.value || "modelo por defecto"}`
          : "Todav?a no hay una configuraci?n de benchmark guardada."
      );
    }

    function applyPdfRescueSettings(settings) {
      if (pdfRescueEnabledInput) pdfRescueEnabledInput.checked = Boolean(settings.enabled);
      if (doclingBaseUrlInput) doclingBaseUrlInput.value = settings.base_url || "http://127.0.0.1:5001";
      if (doclingTimeoutSecondsInput) doclingTimeoutSecondsInput.value = settings.timeout_seconds ?? "120";
      if (doclingOcrModeInput) doclingOcrModeInput.value = settings.ocr_mode || "auto";
      if (doclingTableModeInput) doclingTableModeInput.value = settings.table_mode || "accurate";
      if (doclingApiKeyInput) {
        doclingApiKeyInput.value = "";
        doclingApiKeyInput.placeholder = settings.api_key_configured
          ? "API key ya guardada. Pega otra solo si deseas reemplazarla."
          : "Solo si tu Docling Serve la exige";
      }
      setPdfRescueConfigStatus(
        settings.enabled
          ? `Docling activo en ${settings.base_url || "http://127.0.0.1:5001"}. Se usará solo como rescate PDF.`
          : "Docling está desactivado. Si lo activas, se usará solo como rescate PDF."
      );
    }

    function setAiConfigStatus(message, isError = false) {
      aiConfigStatus.textContent = message;
      aiConfigStatus.style.color = isError ? "#9a3412" : "";
    }

    function setBenchmarkConfigStatus(message, isError = false) {
      benchmarkConfigStatus.textContent = message;
      benchmarkConfigStatus.style.color = isError ? "#9a3412" : "";
    }

    function setPdfRescueConfigStatus(message, isError = false) {
      if (!pdfRescueConfigStatus) return;
      pdfRescueConfigStatus.textContent = message;
      pdfRescueConfigStatus.style.color = isError ? "#9a3412" : "";
    }

    function setNumberFormatStatus(message, isError = false) {
      numberFormatStatus.textContent = message;
      numberFormatStatus.style.color = isError ? "#9a3412" : "";
    }

    function applyNumberFormatSettings(settings) {
      numberDecimalSeparatorInput.value = settings.decimal_separator || ",";
      numberThousandSeparatorInput.value = settings.thousand_separator ?? "";
      numberNullLabelInput.value = settings.null_label || "null";
      numberHideDecimalsInput.checked = Boolean(settings.hide_decimals ?? true);
      setNumberFormatStatus(`Formato cargado: decimal ${settings.decimal_separator || ","}, miles ${settings.thousand_separator ? settings.thousand_separator : "sin miles"}, ${numberHideDecimalsInput.checked ? "decimales ocultos" : "decimales visibles"}.`);
    }

    function applyRegionalSettings(settings) {
      currentRegionalSettings = {
        country: settings.country || "",
        state: settings.state || "",
        city: settings.city || "",
        currency: (settings.currency || "COP").toUpperCase(),
        timezone: settings.timezone || "America/Bogota",
        language: settings.language || "es",
        decimal_separator: settings.decimal_separator || ",",
        thousand_separator: settings.thousand_separator ?? "",
        null_label: settings.null_label || "null",
        hide_decimals: Boolean(settings.hide_decimals ?? true),
      };
      regionalCountryInput.value = settings.country || "";
      regionalStateInput.value = settings.state || "";
      regionalCityInput.value = settings.city || "";
      regionalCurrencyInput.value = currentRegionalSettings.currency;
      regionalTimezoneInput.value = currentRegionalSettings.timezone;
      regionalLanguageInput.value = currentRegionalSettings.language;
      applyNumberFormatSettings(settings);
      applyLanguage(currentRegionalSettings.language);
      startClock();
      scheduleFxRefresh();
    }

    function setUserProfileStatus(message, isError = false) {
      userProfileStatus.textContent = message;
      userProfileStatus.style.color = isError ? "#9a3412" : "";
    }

    function applyUserProfileSettings(settings) {
      userFirstNameInput.value = settings.first_name || "";
      userLastNameInput.value = settings.last_name || "";
      userCompanyInput.value = settings.company || "";
      userEmailInput.value = settings.email || "";
      const summaryBits = [settings.first_name, settings.last_name, settings.company].filter(Boolean);
      setUserProfileStatus(summaryBits.length ? `Perfil cargado: ${summaryBits.join(" ? ")}` : "Todav?a no hay datos de usuario guardados.");
    }

    async function loadGeneralSettings() {
      const response = await fetch("/api/user-settings");
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        throw new Error(payload.detail || "No fue posible cargar la configuraciÃ³n general.");
      }
      applyAiSettings(payload.ai || {});
      applyBenchmarkSettings(payload.benchmark || {});
      applyPdfRescueSettings(payload.pdf_rescue || {});
      await refreshBenchmarkModelOptions({
        provider: (payload.benchmark || {}).provider || "gemini",
        preferredModel: (payload.benchmark || {}).model || "",
      });
      applyRegionalSettings(payload.regional || {});
      applyUserProfileSettings(payload.user || {});
      updateGeneralSettingsPill(payload);
    }

    async function saveGeneralSettings() {
      const response = await fetch("/api/user-settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ai: {
            ...currentAiPayload(),
            ai_available: true,
            ai_manual: false,
            ai_auto: true,
          },
          benchmark: currentBenchmarkSettingsPayload(),
          pdf_rescue: currentPdfRescuePayload(),
          regional: currentRegionalPayload(),
          user: currentUserProfilePayload(),
        }),
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        const detail = payload.detail || "No fue posible guardar la configuraci?n general.";
        setAiConfigStatus(detail, true);
        setBenchmarkConfigStatus(detail, true);
        setPdfRescueConfigStatus(detail, true);
        setNumberFormatStatus(detail, true);
        setUserProfileStatus(detail, true);
        return;
      }
      applyAiSettings(payload.ai || {});
      applyBenchmarkSettings(payload.benchmark || {});
      applyPdfRescueSettings(payload.pdf_rescue || {});
      await refreshBenchmarkModelOptions({
        provider: (payload.benchmark || {}).provider || "gemini",
        preferredModel: (payload.benchmark || {}).model || "",
      });
      applyRegionalSettings(payload.regional || {});
      applyUserProfileSettings(payload.user || {});
      updateGeneralSettingsPill(payload);
      setAiConfigStatus("Configuraci?n IA guardada correctamente.");
      setBenchmarkConfigStatus("Configuraci?n de benchmark guardada correctamente.");
      setPdfRescueConfigStatus("Configuración de rescate PDF guardada correctamente.");
      setNumberFormatStatus("Configuraci?n regional guardada correctamente.");
      setUserProfileStatus("Datos de usuario guardados correctamente.");
      if (lastBatchPayload) {
        await normalizeCurrentRun(false);
      }
    }

    async function testAiConnection() {
      setAiConfigStatus("Probando conexi?n IA...");
      const response = await fetch("/api/ai/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(currentAiPayload()),
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        setAiConfigStatus(payload.detail || "No se pudo probar la IA.", true);
        return;
      }
      setAiConfigStatus(`IA conectada: ${payload.provider} / ${payload.model}`);
    }

    async function testBenchmarkAiConnection() {
      setBenchmarkConfigStatus("Probando conexi?n Benchmark IA...");
      const response = await fetch("/api/benchmark/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          benchmark_settings: currentBenchmarkSettingsPayload(),
        }),
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        setBenchmarkConfigStatus(payload.detail || "No se pudo probar Benchmark IA.", true);
        return;
      }
      const parsed = payload.parsed_response || {};
      const note = parsed.market_note || parsed.source_summary || parsed.decision_summary || "Respuesta recibida.";
      const queriesCount = Array.isArray(payload.queries) ? payload.queries.length : 0;
      const sourcesCount = Array.isArray(payload.sources) ? payload.sources.length : 0;
      setBenchmarkConfigStatus(
        `Benchmark IA conectado: ${payload.provider} / ${payload.model}. ${note} Consultas: ${queriesCount}. Fuentes: ${sourcesCount}.`
      );
    }

    async function testPdfRescueConnection() {
      setPdfRescueConfigStatus("Probando Docling Serve...");
      const response = await fetch("/api/pdf-rescue/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pdf_rescue: currentPdfRescuePayload() }),
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        setPdfRescueConfigStatus(payload.detail || "No se pudo conectar con Docling Serve.", true);
        return;
      }
      setPdfRescueConfigStatus(`Docling conectado: ${payload.base_url} (${payload.checked_path}).`);
    }

    async function loadProjects(selectProjectId = null) {
      const response = await fetch("/api/projects");
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        throw new Error(payload.detail || "No fue posible cargar los proyectos.");
      }
      const projects = payload.projects || [];
      const nextStates = {};
      projects.forEach((project) => {
        nextStates[project.project_id] = projectCardStates[project.project_id] || "ready";
        if (project.runtime?.processing?.status) {
          updateProjectProcessingMeta(
            project.project_id,
            project.runtime.processing.status,
            project.runtime.processing.detail || "",
            project.runtime.processing.stage || "",
            project.runtime.processing.started_at || null
          );
          const runtimeStageKey = normalizeWorkspaceStageKey(project.runtime.processing.stage);
          if (project.runtime.processing.status === "processing" && runtimeStageKey === "benchmark") {
            startBenchmarkStatusPolling(project.project_id, { runImmediately: false });
          } else {
            stopBenchmarkStatusPolling(project.project_id);
          }
        } else {
          stopBenchmarkStatusPolling(project.project_id);
        }
      });
      projectCardStates = nextStates;
      latestProjects = projects;
      if (!projects.length) {
        if (!currentProject) {
          renderWelcomeWorkspace([]);
        }
        return;
      }
      if (selectProjectId) {
        await selectProject(selectProjectId, { refreshProjectList: false });
      } else if (!currentProject) {
        const remembered = readStoredActiveProject();
        const rememberedProject = remembered?.projectId
          ? projects.find((project) => project.project_id === remembered.projectId) || null
          : null;
        if (rememberedProject) {
          await selectProject(rememberedProject.project_id, {
            preserveCurrent: true,
            keepSection: true,
            refreshProjectList: false,
            preferredSection: remembered.section || "overview",
          });
          return;
        }
        renderWelcomeWorkspace(projects);
      }
    }

    function getPreferredFileInput() {
      const stageInput = document.getElementById("project-files");
      const quickFiles = Array.from(quickProjectFilesInput?.files || []);
      if (quickFiles.length) {
        return quickProjectFilesInput;
      }
      const stageFiles = Array.from(stageInput?.files || []);
      if (stageFiles.length) {
        return stageInput;
      }
      return quickProjectFilesInput || stageInput;
    }

    function buildAutomaticRunName(files) {
      const firstFile = files[0]?.name || "lote";
      const baseName = firstFile.replace(/[.][^.]+$/, "");
      const suffix = files.length > 1 ? ` + ${files.length - 1} archivo(s)` : "";
      return `${baseName}${suffix}`.trim();
    }

    async function ensureProjectForFiles(files) {
      if (currentProject) {
        return currentProject;
      }
      const suggestedName = projectNameInput.value.trim();
      const sourceName = files[0]?.name || "";
      setProjectStatus("Creando proyecto automÃ¡ticamente...");
      const response = await fetch("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: suggestedName,
          source_name: sourceName,
        }),
      });
      const payload = await readJsonResponse(response);
        if (!response.ok) {
          throw new Error(payload.detail || "No fue posible crear el proyecto automÃ¡ticamente.");
        }
        currentProject = payload;
        landingCreateVisible = false;
        projectNameInput.value = "";
        setProjectStatus(`Proyecto creado: ${payload.name}. Ahora procesando el archivo...`);
        return payload;
      }

    async function autoSaveCurrentRun(runName) {
      if (!currentProject || !lastBatchPayload) {
        return null;
      }
      const response = await fetch("/api/saved-results", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: runName,
          project_id: currentProject.project_id,
          payload: lastBatchPayload,
          normalized_payload: lastNormalizationPayload,
          benchmark_payload: lastBenchmarkPayload,
          budget_study_payload: lastBudgetStudyPayload,
        }),
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        throw new Error(payload.detail || "No fue posible guardar automÃ¡ticamente la corrida.");
      }
      markWorkspaceDirty(false);
      return payload;
    }

    async function createProject() {
      const name = projectNameInput.value.trim();
      setProjectStatus("Creando proyecto...");
      const response = await fetch("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name,
          source_name: (quickProjectFilesInput.files && quickProjectFilesInput.files[0]?.name) || "",
        }),
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        setProjectStatus(payload.detail || "No fue posible crear el proyecto.", true);
        return;
      }
      currentProject = payload;
      landingCreateVisible = false;
      projectNameInput.value = "";
      setProjectStatus(`Proyecto creado: ${payload.name}`);
      await selectProject(payload.project_id, { preserveCurrent: true, keepSection: true, refreshProjectList: false });
      await loadProjects();
    }

    async function cancelBenchmarkForProject(projectId, options = {}) {
      if (!projectId) {
        return null;
      }
      const processingMeta = projectProcessingMeta[projectId] || null;
      const shouldCancel = options.force === true
        || isProjectBenchmarkRunning(projectId)
        || (processingMeta?.status === "processing" && normalizeWorkspaceStageKey(processingMeta?.stage) === "benchmark");
      if (!shouldCancel) {
        return null;
      }
      stopBenchmarkStatusPolling(projectId);
      benchmarkBuildInFlight = false;
      if (activeBenchmarkProjectId === projectId) {
        activeBenchmarkProjectId = null;
      }
      const response = await fetch(`/api/projects/${encodeURIComponent(projectId)}/benchmark/cancel`, {
        method: "POST",
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        throw new Error(payload.detail || "No fue posible interrumpir el benchmark en curso.");
      }
      applyProjectRuntimeSnapshot(projectId, payload);
      if (isCurrentProject(projectId)) {
        applyProjectPipelineCache(projectId, { keepSection: true });
      }
      return payload;
    }

    async function selectProject(projectId, options = {}) {
      const {
        preserveCurrent = false,
        keepSection = false,
        refreshProjectList = true,
        preferredSection = "",
      } = options;
      if (!preserveCurrent && !confirmWorkspaceReset("Hay resultados sin guardar en esta vista. Si cambias de proyecto, perderÃ¡s esos cambios. Â¿Deseas continuar?")) {
        return;
      }
      const response = await fetch(`/api/projects/${encodeURIComponent(projectId)}`);
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        setProjectStatus(payload.detail || "No se pudo cargar el proyecto.", true);
        return;
      }
      currentProject = payload.project;
      landingCreateVisible = false;
      if (!preserveCurrent) {
        clearWorkspacePayloads();
      }
      if (preferredSection) {
        currentWorkspaceSection = preferredSection;
      } else if (!keepSection) {
        currentWorkspaceSection = "overview";
      }
      setLandingLayout(false, false);
      renderWorkspace(payload);
      storeActiveProject(projectId, currentWorkspaceSection);
      applyProjectRuntimeSnapshot(projectId, payload.runtime || {});
      const hydratedFromCache = applyProjectPipelineCache(projectId, { keepSection: true });
      if (
        payload.runtime?.processing?.status === "processing"
        && normalizeWorkspaceStageKey(payload.runtime?.processing?.stage) === "benchmark"
      ) {
        startBenchmarkStatusPolling(projectId, { runImmediately: true });
      }
      await maybeResumeProjectNormalization(projectId);
      if (!hydratedFromCache && !preserveCurrent && !lastBatchPayload) {
        const latestRun = payload.modules?.extraction?.saved_runs?.[0];
        if (latestRun?.run_id) {
          await openSavedRun(latestRun.run_id, { skipConfirm: true, keepCurrentSection: true });
        }
      } else if (hydratedFromCache && !keepSection) {
        syncWorkspaceSectionAfterPipeline();
      }
      if (refreshProjectList) {
        await loadProjects();
      }
      setProjectStatus(`Proyecto activo: ${payload.project.name}`);
    }

    async function deleteProject(event, projectId, projectName) {
      event.stopPropagation();
      closeProjectMenus();
      stopBenchmarkStatusPolling(projectId);
      const confirmed = window.confirm(`Â¿Eliminar el proyecto "${projectName}"? Las corridas guardadas se conservarÃ¡n por separado.`);
      if (!confirmed) {
        return;
      }
      setProjectStatus(`Eliminando proyecto: ${projectName}...`);
      const response = await fetch(`/api/projects/${encodeURIComponent(projectId)}`, {
        method: "DELETE",
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        setProjectStatus(payload.detail || "No fue posible eliminar el proyecto.", true);
        return;
      }
      clearStoredActiveProject(projectId);
      if (currentProject && currentProject.project_id === projectId) {
        renderWelcomeWorkspace(latestProjects, { force: true });
      }
      await loadProjects();
      setProjectStatus(`Proyecto eliminado: ${payload.name}`);
    }

    function downloadSourceFile(fileId) {
      if (!currentProject?.project_id || !fileId) {
        return;
      }
      const anchor = document.createElement("a");
      anchor.href = `/api/projects/${encodeURIComponent(currentProject.project_id)}/source-files/${encodeURIComponent(fileId)}/download`;
      anchor.click();
    }

    async function deleteSourceFile(fileId) {
      if (!currentProject?.project_id || !fileId) {
        return;
      }
      const confirmed = window.confirm("¿Borrar este archivo fuente del proyecto?");
      if (!confirmed) {
        return;
      }
      const statusEl = document.getElementById("run-status") || projectStatus;
      const response = await fetch(`/api/projects/${encodeURIComponent(currentProject.project_id)}/source-files/${encodeURIComponent(fileId)}`, {
        method: "DELETE",
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        statusEl.textContent = payload.detail || "No fue posible borrar el archivo fuente.";
        statusEl.classList.add("error");
        return;
      }
      await selectProject(currentProject.project_id, { preserveCurrent: true, keepSection: true });
      await loadProjects();
      const freshStatusEl = document.getElementById("run-status") || projectStatus;
      freshStatusEl.textContent = `Archivo borrado: ${payload.name}`;
      freshStatusEl.classList.remove("error");
    }

    function renderEmptyWorkspace() {
        renderWelcomeWorkspace(latestProjects, { preserveProcessing: true });
    }

    function extractBatchFileNames(payload) {
      const results = payload?.results || [];
      const names = results
        .map((result) => String(result?.uploaded_file_name || result?.file_name || "").trim())
        .filter(Boolean);
      return Array.from(new Set(names));
    }

    function hasUsableExtractionPayload(payload) {
      if (!payload || typeof payload !== "object") {
        return false;
      }
      const batchSummary = payload.batch_summary || {};
      const extractedCount = Number(batchSummary.entities_extracted || 0);
      if (extractedCount > 0) {
        return true;
      }
      const results = Array.isArray(payload.results) ? payload.results : [];
      return results.some((result) => {
        const summary = result?.processing_summary || {};
        const entities = Array.isArray(result?.extracted_entities) ? result.extracted_entities.length : 0;
        return Number(summary.entities_extracted || 0) > 0 || entities > 0;
      });
    }

    function hasNormalizedRows(payload) {
      return getNormalizationRowCount(payload) > 0;
    }

    function hasBudgetRows(payload) {
      return Number(payload?.summary?.rows_total || payload?.display_rows?.length || payload?.rows?.length || 0) > 0;
    }

    function getProjectSourceFiles(savedRuns) {
      return currentProject?.source_files || [];
    }

    function currentProjectHasStoredSourceFiles() {
      return Array.isArray(currentProject?.source_files) && currentProject.source_files.length > 0;
    }

    async function uploadSourceFilesToProject(files, projectId = currentProject?.project_id || null, options = {}) {
      if (!projectId || !files.length) {
        return [];
      }
      const formData = new FormData();
      files.forEach((file) => formData.append("files", file));
      const response = await fetch(`/api/projects/${encodeURIComponent(projectId)}/source-files`, {
        method: "POST",
        body: formData,
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        throw new Error(payload.detail || "No fue posible guardar los archivos fuente del proyecto.");
      }
      if (currentProject?.project_id === projectId) {
        currentProject.source_files = payload.source_files || [];
      }
      if (options.refreshProject !== false) {
        await selectProject(projectId, {
          preserveCurrent: true,
          keepSection: true,
          refreshProjectList: false,
        });
      }
      return payload.source_files || [];
    }

    async function reprocessStoredProjectFiles(options = {}) {
      const normalizedOptions = typeof options === "boolean" ? { forceManual: options } : (options || {});
      const forceManual = Boolean(normalizedOptions.forceManual);
      const pdfPolicy = normalizedOptions.pdfPolicy || "deterministic_focused";
      const statusEl = document.getElementById("run-status") || projectStatus;
      if (!currentProject?.project_id) {
        statusEl.textContent = "Primero debes abrir un proyecto.";
        statusEl.classList.add("error");
        return;
      }
      if (!currentProjectHasStoredSourceFiles()) {
        statusEl.textContent = "Este proyecto aún no tiene archivos fuente guardados. Carga al menos un archivo antes de reprocesar.";
        statusEl.classList.add("error");
        updateProjectProcessingMeta(currentProject.project_id, "ready", "Faltan archivos fuente para iniciar el proceso.", "Archivos fuente");
        setProcessingState(false, "La app está leyendo y organizando el lote.", "project", currentProject.project_id);
        return;
      }
      try {
        await prepareProjectForFreshReprocess(currentProject.project_id, "Leyendo archivos y armando extracción.");
      } catch (error) {
        statusEl.textContent = error.message || "No fue posible reiniciar el proyecto antes del reproceso.";
        statusEl.classList.add("error");
        return;
      }
      updateProjectProcessingMeta(currentProject.project_id, "processing", "Leyendo archivos y armando extracción.", "Extracción");
      setProcessingState(true, "La app está reprocesando los archivos fuente del proyecto.", "project", currentProject.project_id);
      const aiPayload = currentAiPayload();
      if (forceManual) {
        aiPayload.ai_manual = "true";
      }
      const extractionController = createModuleAbortController("extraction");
      try {
        const response = await fetch(`/api/projects/${encodeURIComponent(currentProject.project_id)}/reprocess`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          signal: extractionController.signal,
          body: JSON.stringify({
            ...aiPayload,
            pdf_lab_policy: pdfPolicy,
          }),
        });
        const payload = await readJsonResponse(response);
        if (!response.ok) {
          statusEl.textContent = payload.detail || "No fue posible reprocesar los archivos fuente.";
          statusEl.classList.add("error");
          return;
        }
        lastBatchPayload = payload;
        setProjectPipelineData(currentProject?.project_id, {
          batch: payload,
          normalization: null,
          benchmark: null,
          benchmarkProgress: null,
          budget: null,
        });
        await syncProjectPipelineStateToBackend(currentProject?.project_id, {
          batch: payload,
          normalization: null,
          benchmark: null,
          budget: null,
        });
        markWorkspaceDirty(true);
        renderCurrentRun(payload);
        if (hasUsableExtractionPayload(payload)) {
          await normalizeExtractionPayload(payload, {
            showStatus: false,
            targetProjectId: currentProject?.project_id,
            normalizationMode: normalizationModeForProcessOptions(normalizedOptions),
          });
        } else {
          updateProjectProcessingMeta(currentProject.project_id, "ready", "Extracción con revisión pendiente", "Extracción");
        }
        const autoRunName = buildAutomaticRunName((currentProject.source_files || []).map((item) => ({ name: item.name })));
        let autoSaveError = null;
        try {
          await autoSaveCurrentRun(autoRunName);
        } catch (error) {
          autoSaveError = error;
        }
        await selectProject(currentProject.project_id, { preserveCurrent: true, keepSection: true });
        await loadProjects();
        const benchmarkPending = projectHasPendingBenchmark(currentProject.project_id);
        const benchmarkRunning = isProjectBenchmarkRunning(currentProject.project_id);
        const extractionReady = hasUsableExtractionPayload(payload);
        updateProjectProcessingMeta(
          currentProject.project_id,
          benchmarkRunning ? "processing" : "ready",
            benchmarkRunning ? "Buscando referencias de mercado." : extractionReady ? "Proyecto procesado" : "Extracción con revisión pendiente",
            benchmarkRunning ? "Benchmark" : extractionReady ? "Listo" : "Extracción"
        );
        syncWorkspaceSectionAfterPipeline();
        const freshStatusEl = document.getElementById("run-status") || projectStatus;
        freshStatusEl.textContent = !extractionReady
          ? "La extracción no produjo ítems utilizables. Revisa ese archivo antes de continuar."
          : benchmarkRunning
          ? "Extracción y normalización listas. El benchmark de mercado sigue en proceso."
          : benchmarkPending
          ? "Proyecto base listo. El benchmark quedó en cola y la interfaz lo actualizará automáticamente."
          : autoSaveError
          ? "Proyecto reprocesado, pero la corrida no se pudo guardar automáticamente."
          : forceManual && pdfPolicy === "ai_aggressive"
            ? "Proyecto reprocesado con IA avanzada."
            : forceManual && pdfPolicy === "ai_measured"
              ? "Proyecto reprocesado con IA estándar."
              : "Proyecto reprocesado con archivos fuente guardados.";
        freshStatusEl.classList.toggle("error", Boolean(autoSaveError));
      } catch (error) {
        if (isAbortError(error)) {
          statusEl.textContent = "Extracción detenida manualmente.";
          statusEl.classList.remove("error");
          updateProjectProcessingMeta(currentProject.project_id, "ready", "Extracción detenida manualmente.", "Extracción");
          return;
        }
        statusEl.textContent = error.message || "No fue posible reprocesar los archivos fuente.";
        statusEl.classList.add("error");
      } finally {
        clearModuleAbortController("extraction", extractionController);
        if (projectHasPendingBenchmark(currentProject?.project_id)) {
          setProcessingState(true, "Buscando referencias de mercado para el benchmark.", "project", currentProject?.project_id);
        } else {
          setProcessingState(false, "La app está leyendo y organizando el lote.", "project", currentProject?.project_id);
        }
      }
    }

    async function processProjectFiles(options = {}) {
      const normalizedOptions = typeof options === "boolean" ? { forceManual: options } : (options || {});
      const forceManual = Boolean(normalizedOptions.forceManual);
      const pdfPolicy = normalizedOptions.pdfPolicy || "deterministic_focused";
      const fileInput = getPreferredFileInput();
      let statusEl = document.getElementById("run-status") || projectStatus;
      const files = Array.from(fileInput.files || []);
      const hadProjectOpen = Boolean(currentProject?.project_id);
      let targetProjectId = currentProject?.project_id || null;
      if (!files.length) {
        if (!currentProject?.project_id) {
          await createProject();
          return;
        }
        if (!currentProjectHasStoredSourceFiles()) {
          statusEl.textContent = "Selecciona al menos un archivo o carga primero un archivo fuente en este proyecto.";
          statusEl.classList.add("error");
          updateProjectProcessingMeta(currentProject.project_id, "ready", "Faltan archivos fuente para iniciar el proceso.", "Archivos fuente");
          setProcessingState(false, "La app está leyendo y organizando el lote.", "project", currentProject.project_id);
          return;
        }
        await reprocessStoredProjectFiles(normalizedOptions);
        return;
      }
      try {
        if (currentProject?.project_id) {
          await prepareProjectForFreshReprocess(currentProject.project_id, "Cargando nuevos archivos y armando extracción.");
        }
        const ensuredProject = await ensureProjectForFiles(files);
        targetProjectId = ensuredProject?.project_id || targetProjectId;
        if (currentProject?.project_id) {
          updateProjectProcessingMeta(currentProject.project_id, "processing", "Cargando nuevos archivos y armando extracción.", "Extracción");
        }
        const savedSourceFiles = await uploadSourceFilesToProject(files, targetProjectId, { refreshProject: true });
        if (!Array.isArray(savedSourceFiles) || !savedSourceFiles.length) {
          throw new Error("No fue posible asociar los archivos fuente al proyecto.");
        }
        if (!hadProjectOpen && ensuredProject?.project_id && currentProject?.project_id !== ensuredProject.project_id) {
          await selectProject(ensuredProject.project_id, {
            preserveCurrent: true,
            keepSection: true,
            refreshProjectList: true,
          });
        }
        statusEl = document.getElementById("run-status") || projectStatus;
        setProcessingState(true, "El proyecto está procesando sus archivos fuente y construyendo los módulos.", "project", targetProjectId);
      } catch (error) {
        if (targetProjectId) {
          updateProjectProcessingMeta(targetProjectId, "ready", error.message || "No fue posible preparar el proyecto.", "Archivos fuente");
        }
        setProcessingState(false, "La app está leyendo y organizando el lote.", "project", targetProjectId);
        statusEl.textContent = error.message || "No fue posible preparar el proyecto.";
        statusEl.classList.add("error");
        setProjectStatus(statusEl.textContent, true);
        return;
      }
      const formData = new FormData();
      files.forEach((file) => formData.append("files", file));
      const aiPayload = currentAiPayload();
      if (forceManual) {
        aiPayload.ai_manual = "true";
      }
      Object.entries(aiPayload).forEach(([key, value]) => formData.append(key, value));
      formData.append("pdf_lab_policy", pdfPolicy);
      statusEl.textContent = "Procesando lote de extracción...";
      statusEl.classList.remove("error");
      const extractionController = createModuleAbortController("extraction");
      try {
        const response = await fetch("/api/process-batch", {
          method: "POST",
          signal: extractionController.signal,
          body: formData,
        });
        const payload = await readJsonResponse(response);
        if (!response.ok) {
          statusEl.textContent = payload.detail || "FallÃ³ el procesamiento del lote.";
          statusEl.classList.add("error");
          return;
        }
        lastBatchPayload = payload;
        setProjectPipelineData(targetProjectId, {
          batch: payload,
          normalization: null,
          benchmark: null,
          benchmarkProgress: null,
          budget: null,
        });
        syncProjectPipelineCache(targetProjectId);
        await syncProjectPipelineStateToBackend(targetProjectId, {
          batch: payload,
          normalization: null,
          benchmark: null,
          budget: null,
        });
        markWorkspaceDirty(true);
        renderCurrentRun(payload);
        if (hasUsableExtractionPayload(payload)) {
          await normalizeExtractionPayload(payload, {
            showStatus: false,
            targetProjectId,
            normalizationMode: normalizationModeForProcessOptions(normalizedOptions),
          });
        } else {
          updateProjectProcessingMeta(targetProjectId, "ready", "Extracción con revisión pendiente", "Extracción");
        }
        const autoRunName = buildAutomaticRunName(files);
        let autoSaveError = null;
        try {
          await autoSaveCurrentRun(autoRunName);
        } catch (error) {
          autoSaveError = error;
        }
        syncProjectPipelineCache(targetProjectId);
        if (currentProject?.project_id === targetProjectId) {
          await selectProject(targetProjectId, { preserveCurrent: true, keepSection: true });
        }
        await loadProjects();
        const benchmarkPending = projectHasPendingBenchmark(targetProjectId);
        const benchmarkRunning = isProjectBenchmarkRunning(targetProjectId);
        const extractionReady = hasUsableExtractionPayload(payload);
        updateProjectProcessingMeta(
          targetProjectId,
          benchmarkRunning ? "processing" : "ready",
            benchmarkRunning ? "Buscando referencias de mercado." : extractionReady ? "Proyecto procesado" : "Extracción con revisión pendiente",
            benchmarkRunning ? "Benchmark" : extractionReady ? "Listo" : "Extracción"
        );
        syncWorkspaceSectionAfterPipeline();
        statusEl = document.getElementById("run-status") || projectStatus;
        statusEl.textContent = !extractionReady
          ? "La extracción no produjo ítems utilizables. Revisa ese archivo antes de continuar."
          : benchmarkRunning
          ? "Extracción y normalización listas. El benchmark de mercado sigue en proceso."
          : benchmarkPending
          ? "Proyecto base listo. El benchmark quedó en cola y la interfaz lo actualizará automáticamente."
          : autoSaveError
          ? "Proyecto procesado, pero la corrida no se pudo guardar automáticamente."
          : forceManual && pdfPolicy === "ai_aggressive"
          ? "Proyecto reprocesado con IA alta y guardado."
          : forceManual && pdfPolicy === "ai_measured"
            ? "Proyecto reprocesado con IA media y guardado."
            : forceManual
              ? "Lote reprocesado con apoyo IA y guardado en el proyecto."
          : "Lote procesado y guardado automÃ¡ticamente en el proyecto.";
        if (autoSaveError) {
          statusEl.classList.add("error");
        } else {
          statusEl.classList.remove("error");
        }
        setProjectStatus(`Proyecto actualizado: ${currentProject?.name || ensuredProject?.name || targetProjectId || ""}`);
      } catch (error) {
        if (isAbortError(error)) {
          updateProjectProcessingMeta(targetProjectId, "ready", "Extracción detenida manualmente.", "Extracción");
          statusEl.textContent = "Extracción detenida manualmente.";
          statusEl.classList.remove("error");
          return;
        }
        updateProjectProcessingMeta(targetProjectId, "ready", "Proyecto con error de procesamiento", "Error");
        statusEl.textContent = error.message || "Falló el procesamiento del lote.";
        statusEl.classList.add("error");
        switchWorkspaceSection("extraction");
      } finally {
        clearModuleAbortController("extraction", extractionController);
        if (projectHasPendingBenchmark(targetProjectId)) {
          setProcessingState(true, "Buscando referencias de mercado para el benchmark.", "project", targetProjectId);
        } else {
          setProcessingState(false, "La app está leyendo y organizando el lote.", "project", targetProjectId);
        }
      }
    }

    async function saveCurrentRun() {
      if (!currentProject) {
        setProjectStatus("Selecciona un proyecto antes de guardar una corrida.", true);
        return;
      }
      if (!lastBatchPayload) {
        document.getElementById("run-status").textContent = "No hay resultado actual para guardar.";
        document.getElementById("run-status").classList.add("error");
        return;
      }
      const runName = currentRunNameValue() || `corrida-${new Date().toISOString()}`;
      const response = await fetch("/api/saved-results", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: runName,
          project_id: currentProject.project_id,
          payload: lastBatchPayload,
          normalized_payload: lastNormalizationPayload,
          benchmark_payload: lastBenchmarkPayload,
          budget_study_payload: lastBudgetStudyPayload,
        }),
      });
      const payload = await readJsonResponse(response);
      if (!response.ok) {
        document.getElementById("run-status").textContent = payload.detail || "No fue posible guardar la corrida.";
        document.getElementById("run-status").classList.add("error");
        return;
      }
      document.getElementById("run-status").textContent = `Corrida guardada: ${payload.name}`;
      document.getElementById("run-status").classList.remove("error");
      markWorkspaceDirty(false);
      await selectProject(currentProject.project_id);
    }

    async function exportCurrentRun() {
      if (!lastBatchPayload) {
        document.getElementById("run-status").textContent = "Primero procesa un resultado para exportar.";
        document.getElementById("run-status").classList.add("error");
        return;
      }
      const exportName = currentRunNameValue() || currentProject?.name || "resultado_extraccion";
      const response = await fetch("/api/export/current/final-table", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ export_name: exportName, payload: lastBatchPayload }),
      });
      if (!response.ok) {
        const payload = await readJsonResponse(response);
        document.getElementById("run-status").textContent = payload.detail || "No fue posible exportar.";
        document.getElementById("run-status").classList.add("error");
        return;
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${exportName}_tabla_final.xlsx`;
      anchor.click();
      URL.revokeObjectURL(url);
    }

    async function openSavedRun(runId, options = {}) {
      const { skipConfirm = false, keepCurrentSection = false } = options;
      if (!skipConfirm && !confirmWorkspaceReset("Hay resultados no guardados en pantalla. Si abres otra corrida, perderÃ¡s esos cambios. Â¿Deseas continuar?")) {
        return;
      }
      try {
        const response = await fetch(`/api/saved-results/${encodeURIComponent(runId)}`);
        const payload = await readJsonResponse(response);
        if (!response.ok) {
          document.getElementById("run-status").textContent = payload.detail || "No se pudo abrir la corrida.";
          document.getElementById("run-status").classList.add("error");
          return;
        }
        lastBatchPayload = payload.payload;
        renderCurrentRun(payload.payload);
        if (payload.normalized_payload) {
          setProjectPipelineData(currentProject?.project_id, { normalization: payload.normalized_payload });
          await syncProjectPipelineStateToBackend(currentProject?.project_id, { normalization: payload.normalized_payload });
          renderNormalizationResult(payload.normalized_payload);
        } else {
          await normalizeCurrentRun(false);
        }
        if (payload.benchmark_payload) {
          setProjectPipelineData(currentProject?.project_id, {
            benchmark: payload.benchmark_payload,
            benchmarkProgress: isBenchmarkPayloadComplete(payload.benchmark_payload)
              ? null
              : {
                  status: "processing",
                  currentBatch: Number(payload.benchmark_payload?.summary?.progress?.current_batch || 0),
                  totalBatches: Number(payload.benchmark_payload?.summary?.progress?.total_batches || 0),
                  processedRows: Number(payload.benchmark_payload?.summary?.processed_rows || 0),
                  totalRows: Number(payload.benchmark_payload?.summary?.rows_total || 0),
                  detail: `Procesando lote ${Number(payload.benchmark_payload?.summary?.progress?.current_batch || 0) || 1} de ${Number(payload.benchmark_payload?.summary?.progress?.total_batches || 0) || "?"}.`,
                },
        });
          await syncProjectPipelineStateToBackend(currentProject?.project_id, {
            benchmark: payload.benchmark_payload,
            benchmarkSettings: currentBenchmarkSettingsPayload(),
          });
          renderBenchmarkResult(payload.benchmark_payload);
        } else if (lastNormalizationPayload) {
          setProjectPipelineData(currentProject?.project_id, { benchmark: null });
          await syncProjectPipelineStateToBackend(currentProject?.project_id, {
            benchmark: null,
            benchmarkSettings: currentBenchmarkSettingsPayload(),
          });
          renderBenchmarkPending(
            lastNormalizationPayload,
            "Buscando benchmark de mercado..."
          );
        }
        if (payload.budget_study_payload) {
          setProjectPipelineData(currentProject?.project_id, { budget: payload.budget_study_payload });
          await syncProjectPipelineStateToBackend(currentProject?.project_id, { budget: payload.budget_study_payload });
          renderBudgetStudyResult(payload.budget_study_payload);
        } else if (lastNormalizationPayload) {
          await buildBudgetStudy(false, {
            switchSectionOnSuccess: false,
            projectId: currentProject?.project_id,
            normalizedPayload: lastNormalizationPayload,
            benchmarkPayload: lastBenchmarkPayload,
            deferProjectCompletion: projectHasPendingBenchmark(currentProject?.project_id),
          });
        }
        markWorkspaceDirty(false);
        if (keepCurrentSection) {
          switchWorkspaceSection(currentWorkspaceSection);
        } else {
          syncWorkspaceSectionAfterPipeline();
        }
        document.getElementById("run-status").textContent = `Corrida cargada: ${payload.name || runId}`;
        document.getElementById("run-status").classList.remove("error");
      } catch (error) {
        document.getElementById("run-status").textContent = error.message || "No se pudo abrir la corrida.";
        document.getElementById("run-status").classList.add("error");
        switchWorkspaceSection("extraction");
      }
    }

    function formatSavedRunDate(value) {
      if (!value) {
        return "-";
      }
      const parsed = new Date(value);
      if (Number.isNaN(parsed.getTime())) {
        return String(value);
      }
      return parsed.toLocaleString("es-CO", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      });
    }

    function renderSavedRuns(savedRuns) {
      if (!savedRuns.length) {
        return '<div class="empty">Este proyecto aÃºn no tiene corridas guardadas del mÃ³dulo de extracciÃ³n.</div>';
      }
      return `
        <div class="saved-grid">
          ${savedRuns.map((run) => `
            <article class="saved-card">
              <!-- Ajuste visual: título del historial -->
              <p class="card-kicker">Ejecución guardada</p>
              <h3>${escapeHtml(run.name)}</h3>
              <p class="card-copy">Guardada el ${escapeHtml(formatSavedRunDate(run.saved_at))}. Úsala para comparar resultados sin volver a procesar los archivos.</p>
              <div class="inline-stats">
                <span class="inline-stat">Archivos ${escapeHtml(run.files_processed || 0)}</span>
                <span class="inline-stat">Entidades ${escapeHtml(run.entities_extracted || 0)}</span>
                <span class="inline-stat">Warnings ${escapeHtml(run.warnings_count || 0)}</span>
              </div>
              <div class="button-row">
                <button class="secondary" type="button" onclick="openSavedRun('${escapeHtml(run.run_id)}')">Abrir corrida</button>
                <button class="secondary" type="button" onclick="window.open('/api/saved-results/${encodeURIComponent(run.run_id)}/export-final-table', '_blank')">Exportar tabla</button>
              </div>
            </article>
          `).join("")}
        </div>
      `;
    }

    function renderEntityTable(entities) {
      if (!entities.length) {
        return '<div class="empty">Sin entidades extraÃ­das.</div>';
      }
      return `
        <div class="table-shell">
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Fila</th>
                <th>ClasificaciÃ³n</th>
                <th>Columnas originales</th>
                <th>Confianza</th>
              </tr>
            </thead>
            <tbody>
              ${entities.map((entity) => {
                const rawColumns = Object.entries(entity.raw_original_columns || {})
                  .filter(([, value]) => value !== null && value !== undefined && String(value).trim() !== "")
                  .map(([key, value]) => `<span class="pill"><strong>${escapeHtml(key)}:</strong> ${escapeHtml(value)}</span>`)
                  .join("");
                return `
                  <tr>
                    <td>${escapeHtml(entity.entity_index || "-")}</td>
                    <td>${escapeHtml(entity.source?.row || "-")}</td>
                    <td>${renderBadge(entity.classification || "unknown", entity.classification || "-")}</td>
                    <td>${rawColumns || '<span class="pill">Sin datos</span>'}</td>
                    <td>${escapeHtml(entity.resolution_metadata?.confidence ?? "-")}</td>
                  </tr>
                `;
              }).join("")}
            </tbody>
          </table>
        </div>
      `;
    }

    function renderStructuredRowsTable(rows) {
      if (!rows.length) {
        return '<div class="empty">Sin filas estructurales registradas.</div>';
      }
      return `
        <div class="table-shell">
          <table>
            <thead>
              <tr>
                <th>Fila</th>
                <th>Rol</th>
                <th>Rango</th>
                <th>Datos</th>
              </tr>
            </thead>
            <tbody>
              ${rows.map((row) => {
                const originalHeaders = row.source?.headers || {};
                const rawData = Object.entries(row.raw_data || {})
                  .filter(([, value]) => value !== null && value !== undefined && String(value).trim() !== "")
                  .map(([key, value]) => {
                    const label = originalHeaders[key] || key;
                    return `<span class="pill"><strong>${escapeHtml(label)}:</strong> ${escapeHtml(value)}</span>`;
                  })
                  .join("");
                return `
                  <tr>
                    <td>${escapeHtml(row.row_index || "-")}</td>
                    <td>${renderBadge(row.row_role || "unknown", row.row_role || "-")}</td>
                    <td>${escapeHtml(row.source?.range || "-")}</td>
                    <td>${rawData || '<span class="pill">Sin datos visibles</span>'}</td>
                  </tr>
                `;
              }).join("")}
            </tbody>
          </table>
        </div>
      `;
    }

    function renderExtractionClues(result) {
      const pages = result.pages || [];
      const clueBlocks = [];
      pages.forEach((page) => {
        (page.detected_regions || []).forEach((region) => {
          const clues = region.extraction_clues || {};
          const hasSignals = (clues.signals || []).length || (clues.footer_totals || []).length || (clues.declared_totals || []).length || (clues.suggested_rebindings || []).length;
          if (!hasSignals) {
            return;
          }
          const signals = formatPills(clues.signals || [], "Sin seÃ±ales");
          const footerTotals = (clues.footer_totals || []).length
            ? (clues.footer_totals || []).map((item) => `<span class="pill"><strong>Footer:</strong> ${escapeHtml(item.label || "-")} = ${escapeHtml(item.value ?? "-")}</span>`).join("")
            : '<span class="pill">Sin totales al pie</span>';
          const declaredTotals = (clues.declared_totals || []).length
            ? (clues.declared_totals || []).map((item) => `<span class="pill"><strong>Total declarado:</strong> pÃ¡g. ${escapeHtml(item.page_number ?? "-")} = ${escapeHtml(item.amount ?? "-")} (${escapeHtml((item.matched_keywords || []).join(", ") || "sin keyword")})</span>`).join("")
            : '<span class="pill">Sin total declarado encontrado</span>';
          const rebindings = (clues.suggested_rebindings || []).length
            ? (clues.suggested_rebindings || []).map((item) => `<span class="pill"><strong>${escapeHtml(item.from || "-")} â†’ ${escapeHtml(item.to || "-")}:</strong> ${escapeHtml(item.reason || "-")}</span>`).join("")
            : '<span class="pill">Sin sugerencias de reclasificaciÃ³n</span>';
          clueBlocks.push(`
            <details class="box">
              <summary>
                      <span>Página ${escapeHtml(page.page_number || "-")} · ${escapeHtml(region.range || "-")}</span>
                <span class="badge">${escapeHtml(region.table_id || region.region_type || "region")}</span>
              </summary>
              <div class="box-body">
                <div><strong>SeÃ±ales detectadas</strong><div>${signals}</div></div>
                <div><strong>Totales / pies encontrados</strong><div>${footerTotals}</div></div>
                <div><strong>Totales declarados en el documento</strong><div>${declaredTotals}</div></div>
                <div><strong>Pistas para normalizaciÃ³n</strong><div>${rebindings}</div></div>
              </div>
            </details>
          `);
        });
      });
      if (!clueBlocks.length) {
        return '<div class="empty">No se detectaron pistas estructurales adicionales en extracciÃ³n.</div>';
      }
      return `<div class="data-preview">${clueBlocks.join("")}</div>`;
    }

    function renderResultFiles(results) {
      if (!results.length) {
        return '<div class="empty">TodavÃ­a no hay resultados del lote actual.</div>';
      }
      return results.map((result, index) => {
        const summary = result.processing_summary || {};
        const acceptance = result.acceptance_summary || {};
        const structuredRows = result.structured_rows || [];
        const entityRows = result.extracted_entities || [];
        const fileWarnings = result.global_warnings || [];
        return `
          <details class="file-card" ${index === 0 ? "open" : ""}>
            <summary>
              <span>${escapeHtml(result.uploaded_file_name || result.file_name || `Archivo ${index + 1}`)}</span>
              <span>${renderBadge(acceptance.overall_status || "pending", acceptance.overall_status || "sin estado")}</span>
            </summary>
            <div class="file-card-body">
              <div class="summary-grid">
                <div class="metric"><strong>Entidades</strong><span>${escapeHtml(summary.entities_extracted || 0)}</span></div>
                <div class="metric"><strong>Filas estructurales</strong><span>${escapeHtml(summary.structured_rows_detected || 0)}</span></div>
                <div class="metric"><strong>Warnings</strong><span>${escapeHtml(summary.warnings_count || 0)}</span></div>
                <div class="metric"><strong>IA Soft</strong><span>${escapeHtml(formatAiState(result.ai_runtime || {}))}</span></div>
              </div>
              ${renderAiRuntimeNotice(result.ai_runtime || {})}
              <div>
                <strong>Observaciones</strong>
                <div>${formatPills(fileWarnings, "Sin warnings globales")}</div>
              </div>
              <div>
                <strong>Pistas detectadas</strong>
                ${renderExtractionClues(result)}
              </div>
              <div class="split">
                <div>
                  <strong>Entidades extraÃ­das</strong>
                  ${renderEntityTable(entityRows)}
                </div>
                <div>
                  <strong>Filas estructurales</strong>
                  ${renderStructuredRowsTable(structuredRows)}
                </div>
              </div>
            </div>
          </details>
        `;
      }).join("");
    }

    function renderCurrentRun(payload) {
      const batchSummary = payload?.batch_summary || {};
      const results = payload?.results || [];
      const errors = payload?.errors || [];
      const currentRunRoot = document.getElementById("current-run-root");
      if (!currentRunRoot) {
        return;
      }
      if (!payload) {
        currentRunRoot.innerHTML = '<div class="empty">Todavía no hay una corrida de extracción visible en este proyecto.</div>';
        const extractionStatus = document.getElementById("extraction-status");
        if (extractionStatus) {
          extractionStatus.textContent = "Carga o reprocesa archivos para ver aquí la extracción.";
          extractionStatus.classList.remove("error");
        }
        refreshWorkspaceNavigation();
        updateOverviewPane();
        return;
      }
      currentRunRoot.innerHTML = `
          <div class="result-frame">
            <div class="summary-grid">
              <div class="metric"><strong>Archivos</strong><span>${escapeHtml(batchSummary.files_processed || 0)}</span></div>
              <div class="metric"><strong>Entidades</strong><span>${escapeHtml(batchSummary.entities_extracted || 0)}</span></div>
              <div class="metric"><strong>Warnings</strong><span>${escapeHtml(batchSummary.warnings_count || 0)}</span></div>
              <div class="metric"><strong>IA</strong><span>${escapeHtml(formatAiState(payload?.ai_runtime || {}))}</span></div>
            </div>
          ${renderAiRuntimeNotice(payload?.ai_runtime || {})}
          <div class="result-toolbar">
            <button id="save-run-btn" class="secondary" type="button">Guardar corrida</button>
            <button id="export-run-btn" class="secondary" type="button">Exportar tabla final</button>
          </div>
          ${errors.length ? `<div><strong>Errores del lote</strong>${formatPills(errors.map((item) => `${item.file_name}: ${item.error}`), "Sin errores")}</div>` : ""}
          <div class="data-preview">
            <div>${renderResultFiles(results)}</div>
          </div>
        </div>
      `;
      document.getElementById("save-run-btn")?.addEventListener("click", saveCurrentRun);
      document.getElementById("export-run-btn")?.addEventListener("click", exportCurrentRun);
      const extractionStatus = document.getElementById("extraction-status");
      if (extractionStatus) {
        extractionStatus.textContent = `Extracción lista: ${batchSummary.entities_extracted || 0} entidades.`;
        extractionStatus.classList.remove("error");
      }
      refreshWorkspaceNavigation();
      updateOverviewPane();
    }

    function renderNormalizationResult(payload) {
      const root = document.getElementById("normalization-root");
      if (!root) {
        return;
      }
      const summary = payload?.summary || {};
      const normalizationAi = summary.ai_assist || {};
      const rows = payload?.display_rows || payload?.rows || [];
      if (!rows.length) {
        root.innerHTML = '<div class="empty">TodavÃ­a no hay filas normalizadas para mostrar.</div>';
        return;
      }
      root.innerHTML = `
        <div class="result-frame">
          <div class="summary-grid">
            <div class="metric"><strong>Filas</strong><span>${escapeHtml(summary.rows_total || 0)}</span></div>
            <div class="metric"><strong>Listas</strong><span>${escapeHtml(summary.ready_rows || 0)}</span></div>
            <div class="metric"><strong>RevisiÃ³n</strong><span>${escapeHtml(summary.review_rows || 0)}</span></div>
            <div class="metric"><strong>Archivos</strong><span>${escapeHtml(summary.files_processed || 0)}</span></div>
            <div class="metric"><strong>IA apoyo</strong><span>${escapeHtml(normalizationAi.rows_adjusted || 0)}</span></div>
          </div>
          ${renderAiRuntimeNotice(payload?.ai_runtime || {})}
          ${renderReconciliationAlerts(summary)}
          <div class="result-toolbar">
            <button id="export-normalized-excel-btn" class="secondary" type="button">Exportar normalización Excel</button>
            <button id="export-normalized-json-btn" class="secondary" type="button">Exportar normalización JSON</button>
          </div>
          <div class="table-shell">
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>Archivo</th>
                  <th>No. item</th>
                  <th>No. lote</th>
                  <th>Nombre o descripciÃ³n</th>
                  <th>Ficha tÃ©cnica</th>
                  <th>Und</th>
                  <th>Cant</th>
                  <th>Valor unitario</th>
                  <th>IVA</th>
                  <th>Valor unitario con IVA</th>
                  <th>Valor total</th>
                  <th>Estado</th>
                  <th>Notas</th>
                </tr>
              </thead>
              <tbody>
                ${rows.map((row) => `
                  <tr>
                    <td>${escapeHtml(row.normalized_index)}</td>
                    <td>${escapeHtml(row.file_name || "-")}</td>
                    <td>${escapeHtml(row.numero_item ?? "null")}</td>
                    <td>${escapeHtml(row.numero_lote ?? "null")}</td>
                    <td>${escapeHtml(row.nombre_descripcion ?? "null")}</td>
                    <td>${escapeHtml(row.descripcion_detallada_ficha_tecnica ?? "null")}</td>
                    <td>${escapeHtml(row.unidad_medida ?? "null")}</td>
                    <td>${escapeHtml(row.cantidad ?? "null")}</td>
                    <td>${escapeHtml(row.valor_unitario ?? "null")}</td>
                    <td>${escapeHtml(row.tipo_valor_unitario ?? "null")}</td>
                    <td>${escapeHtml(row.valor_unitario_con_iva ?? "null")}</td>
                    <td>${escapeHtml(row.valor_total ?? "null")}</td>
                    <td>${renderBadge(row.estado === "ready" ? "accepted" : "partial_review", row.estado)}</td>
                    <td>${formatPills(row.notas || [], "Sin notas")}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      `;
      document.getElementById("export-normalized-excel-btn")?.addEventListener("click", exportNormalizedExcel);
      document.getElementById("export-normalized-json-btn")?.addEventListener("click", exportNormalizedJson);
      const normalizationStatus = document.getElementById("normalization-status");
      if (normalizationStatus) {
        normalizationStatus.textContent = normalizationAi.rows_adjusted
          ? `Normalización lista: ${summary.rows_total || 0} filas. IA apoyó ${normalizationAi.rows_adjusted} decisiones ambiguas.`
          : `Normalización lista: ${summary.rows_total || 0} filas.`;
        normalizationStatus.classList.remove("error");
      }
      refreshWorkspaceNavigation();
      updateOverviewPane();
    }

    function formatBudgetCell(value) {
      if (value === null || value === undefined || value === "null") {
        return "";
      }
      return escapeHtml(value);
    }

    function formatVatIndicator(value) {
      const normalized = String(value || "").trim().toLowerCase();
      if (!normalized) {
        return "";
      }
      if (normalized === "sin_iva") {
        return "Sin IVA";
      }
      if (normalized === "con_iva") {
        return "Con IVA";
      }
      if (normalized === "no_visible") {
        return "No visible";
      }
      return escapeHtml(value);
    }

    function formatBudgetNumericCell(value, rawValue = undefined) {
      const candidate = rawValue ?? value;
      if (candidate === null || candidate === undefined || candidate === "" || candidate === "null") {
        return "";
      }
      if (typeof candidate === "number") {
        return escapeHtml(formatConfiguredNumber(candidate));
      }
      return formatBudgetCell(value);
    }

    function formatConfiguredPercent(value, options = {}) {
      if (value === null || value === undefined || value === "" || value === "null") {
        return "";
      }
      const parsed = Number(value);
      if (!Number.isFinite(parsed)) {
        return String(value);
      }
      return `${formatConfiguredNumber(parsed * 100, {
        hideDecimals: false,
        minimumFractionDigits: options.minimumFractionDigits ?? 0,
        maximumFractionDigits: options.maximumFractionDigits ?? 2,
      })}%`;
    }

    function formatBudgetPercentCell(value, rawValue = undefined) {
      const candidate = rawValue ?? value;
      if (candidate === null || candidate === undefined || candidate === "" || candidate === "null") {
        return "";
      }
      return escapeHtml(formatConfiguredPercent(candidate));
    }

    function formatBudgetPercentInputValue(value) {
      if (value === null || value === undefined || value === "" || value === "null") {
        return "";
      }
      return formatConfiguredPercent(value);
    }

    function parseBudgetPercentInput(value) {
      let text = String(value || "").trim();
      if (!text) {
        return null;
      }
      const hasPercent = text.includes("%");
      text = text.replace(/%/g, "").replace(/\\s+/g, "");
      const thousandSeparator = currentRegionalSettings.thousand_separator ?? "";
      const decimalSeparator = currentRegionalSettings.decimal_separator || ",";
      if (thousandSeparator) {
        text = text.split(thousandSeparator).join("");
      }
      if (decimalSeparator && decimalSeparator !== ".") {
        text = text.replace(decimalSeparator, ".");
      }
      const parsed = Number(text);
      if (!Number.isFinite(parsed)) {
        return null;
      }
      if (hasPercent || parsed > 3) {
        return parsed / 100;
      }
      return parsed;
    }

    function getBudgetManualMultiplier(row) {
      const trace = row?.trace && typeof row.trace === "object" ? row.trace : {};
      const manual = normalizeBudgetNumber(trace.manual_offer_multiplier);
      if (manual !== null) {
        return manual;
      }
      return normalizeBudgetNumber(row?.aumento_ganancia_pct);
    }

    function normalizeBudgetNumber(value) {
      if (typeof value === "number" && Number.isFinite(value)) {
        return value;
      }
      if (value === null || value === undefined || value === "" || value === "null") {
        return null;
      }
      const parsed = Number(value);
      return Number.isFinite(parsed) ? parsed : null;
    }

    function multiplyBudgetNullable(left, right) {
      const leftValue = normalizeBudgetNumber(left);
      const rightValue = normalizeBudgetNumber(right);
      if (leftValue === null || rightValue === null) {
        return null;
      }
      return leftValue * rightValue;
    }

    function divideBudgetNullable(numerator, denominator) {
      const numeratorValue = normalizeBudgetNumber(numerator);
      const denominatorValue = normalizeBudgetNumber(denominator);
      if (numeratorValue === null || denominatorValue === null || denominatorValue === 0) {
        return null;
      }
      return numeratorValue / denominatorValue;
    }

    function recalculateBudgetRowLocally(row) {
      const nextRow = { ...(row || {}) };
      const manualMultiplier = getBudgetManualMultiplier(nextRow);
      nextRow.referencia_total = multiplyBudgetNullable(nextRow.precio_referencia, nextRow.cantidad);
      nextRow.costo_total = multiplyBudgetNullable(nextRow.costo_unit, nextRow.cantidad);
      nextRow.porcentaje_costo_x_ref = divideBudgetNullable(nextRow.costo_unit, nextRow.precio_referencia);
      const computedPctMaxUp = divideBudgetNullable(nextRow.precio_referencia, nextRow.costo_unit);
      nextRow.porcentaje_maximo_a_subir = manualMultiplier ?? computedPctMaxUp;
      nextRow.aumento_ganancia_pct = manualMultiplier;
      nextRow.precio_oferta_unit = multiplyBudgetNullable(nextRow.costo_unit, manualMultiplier);
      nextRow.precio_oferta_total = multiplyBudgetNullable(nextRow.precio_oferta_unit, nextRow.cantidad);
      nextRow.porcentaje_descuento = divideBudgetNullable(nextRow.precio_oferta_unit, nextRow.precio_referencia);
      nextRow.mayor_o_igual = nextRow.precio_referencia !== null && nextRow.precio_referencia !== undefined
        && nextRow.precio_oferta_unit !== null && nextRow.precio_oferta_unit !== undefined
        ? (Number(nextRow.precio_referencia) >= Number(nextRow.precio_oferta_unit) ? "Sí" : "No")
        : null;
      if (nextRow.trace && typeof nextRow.trace === "object") {
        nextRow.trace = {
          ...nextRow.trace,
          aumento_ganancia_pct: nextRow.aumento_ganancia_pct,
          manual_offer_multiplier: manualMultiplier,
          computed_pct_maximo_a_subir: computedPctMaxUp,
        };
      }
      return nextRow;
    }

    function budgetSortIndicator(key) {
      if (currentBudgetSort.key !== key) {
        return "↕";
      }
      return currentBudgetSort.direction === "asc" ? "↑" : "↓";
    }

    function getBudgetSortValue(row, key) {
      const rawValue = row?.[key];
      if ([
        "study_index",
        "cantidad",
        "costo_unit",
        "costo_total",
        "precio_referencia",
        "referencia_total",
        "porcentaje_costo_x_ref",
        "porcentaje_maximo_a_subir",
        "aumento_ganancia_pct",
        "precio_oferta_unit",
        "precio_oferta_total",
        "porcentaje_descuento",
      ].includes(key)) {
        const numeric = normalizeBudgetNumber(rawValue);
        return numeric === null ? Number.POSITIVE_INFINITY : numeric;
      }
      return String(rawValue ?? "").trim().toLowerCase();
    }

    function sortBudgetEntries(entries) {
      if (!currentBudgetSort.key) {
        return entries;
      }
      const direction = currentBudgetSort.direction === "desc" ? -1 : 1;
      return [...entries].sort((left, right) => {
        const leftValue = getBudgetSortValue(left.rawRow, currentBudgetSort.key);
        const rightValue = getBudgetSortValue(right.rawRow, currentBudgetSort.key);
        if (leftValue < rightValue) {
          return -1 * direction;
        }
        if (leftValue > rightValue) {
          return 1 * direction;
        }
        return left.originalIndex - right.originalIndex;
      });
    }

    function recalculateBudgetPayloadLocally(payload) {
      if (!payload || typeof payload !== "object") {
        return payload;
      }
      const rawRows = Array.isArray(payload.rows) ? payload.rows.map((row) => recalculateBudgetRowLocally(row)) : [];
      let totalReference = 0;
      let totalCost = 0;
      let totalOffer = 0;
      let rowsWithReference = 0;
      let rowsWithMarketCost = 0;
      let rowsWithOffer = 0;
      let manualAdjustmentRows = 0;
      let reviewRows = 0;
      rawRows.forEach((row) => {
        if (row.estado !== "ready") {
          reviewRows += 1;
        }
        if (typeof row.precio_referencia === "number") {
          rowsWithReference += 1;
        }
        if (typeof row.costo_unit === "number") {
          rowsWithMarketCost += 1;
        }
        if (typeof row.aumento_ganancia_pct === "number") {
          manualAdjustmentRows += 1;
        }
        if (typeof row.referencia_total === "number") {
          totalReference += row.referencia_total;
        }
        if (typeof row.costo_total === "number") {
          totalCost += row.costo_total;
        }
        if (typeof row.precio_oferta_total === "number") {
          totalOffer += row.precio_oferta_total;
          rowsWithOffer += 1;
        }
      });
      payload.rows = rawRows;
      payload.display_rows = rawRows;
      payload.summary = {
        ...(payload.summary || {}),
        rows_total: rawRows.length,
        rows_with_reference: rowsWithReference,
        review_rows: reviewRows,
        rows_with_market_cost: rowsWithMarketCost,
        rows_with_offer: rowsWithOffer,
        manual_adjustment_rows: manualAdjustmentRows,
        total_reference: totalReference,
        total_cost: totalCost,
        total_offer: totalOffer,
        offer_vs_reference: totalReference ? totalOffer / totalReference : null,
      };
      return payload;
    }

    function renderBudgetExpandableCell(value, { emptyLabel = "", threshold = 96, variant = "text" } = {}) {
      const text = Array.isArray(value)
        ? value.map((item) => String(item || "").trim()).filter(Boolean).join(" â€¢ ")
        : String(value ?? "").trim();
      if (!text) {
        return emptyLabel ? `<span class="budget-note-empty">${escapeHtml(emptyLabel)}</span>` : "";
      }
      const needsToggle = text.length > threshold || text.includes("\\n");
      const variantClass = variant === "notes" ? " notes" : "";
      return `
        <div class="budget-expandable">
          <div class="budget-expandable-content${variantClass}" data-budget-content title="${escapeHtml(text)}">${escapeHtml(text)}</div>
          ${needsToggle ? '<button class="budget-expandable-toggle" type="button" data-budget-toggle>+ ver mÃ¡s</button>' : ""}
        </div>
      `;
    }

    function setBudgetCellsExpanded(root, expanded) {
      root.querySelectorAll("[data-budget-content]").forEach((content) => {
        content.classList.toggle("expanded", expanded);
      });
      root.querySelectorAll("[data-budget-toggle]").forEach((button) => {
        button.textContent = expanded ? "âˆ’ ver menos" : "+ ver mÃ¡s";
      });
      const state = expanded ? "true" : "false";
      const expandAllBtn = root.querySelector("[data-budget-expand-all]");
      const collapseAllBtn = root.querySelector("[data-budget-collapse-all]");
      if (expandAllBtn) {
        expandAllBtn.disabled = expanded;
      }
      if (collapseAllBtn) {
        collapseAllBtn.disabled = !expanded;
      }
      root.dataset.budgetExpanded = state;
    }

    function bindBudgetStudyInteractions(root) {
      root.querySelectorAll("[data-budget-toggle]").forEach((button) => {
        button.addEventListener("click", () => {
          const content = button.parentElement?.querySelector("[data-budget-content]");
          if (!content) {
            return;
          }
          const expanded = !content.classList.contains("expanded");
          content.classList.toggle("expanded", expanded);
          button.textContent = expanded ? "âˆ’ ver menos" : "+ ver mÃ¡s";
        });
      });
      const expandAllBtn = root.querySelector("[data-budget-expand-all]");
      const collapseAllBtn = root.querySelector("[data-budget-collapse-all]");
      if (expandAllBtn) {
        expandAllBtn.addEventListener("click", () => setBudgetCellsExpanded(root, true));
      }
      if (collapseAllBtn) {
        collapseAllBtn.addEventListener("click", () => setBudgetCellsExpanded(root, false));
      }
      root.querySelectorAll("[data-budget-detail]").forEach((button) => {
        button.addEventListener("click", () => {
          const index = Number(button.dataset.budgetDetail);
          if (!Number.isFinite(index)) {
            return;
          }
          openBudgetItemDetail(root, index);
        });
      });
      root.querySelector("[data-budget-detail-modal]")?.addEventListener("click", (event) => {
        if (event.target?.matches?.("[data-budget-detail-modal]")) {
          closeBudgetItemDetail(root);
        }
      });
      root.querySelectorAll("[data-budget-gain]").forEach((input) => {
        const applyChange = () => {
          const index = Number(input.dataset.budgetGain);
          if (!Number.isFinite(index) || !lastBudgetStudyPayload?.rows?.[index]) {
            return;
          }
          const parsed = parseBudgetPercentInput(input.value);
          const existingTrace = (lastBudgetStudyPayload.rows[index]?.trace && typeof lastBudgetStudyPayload.rows[index].trace === "object")
            ? lastBudgetStudyPayload.rows[index].trace
            : {};
          lastBudgetStudyPayload.rows[index] = {
            ...lastBudgetStudyPayload.rows[index],
            porcentaje_maximo_a_subir: parsed,
            aumento_ganancia_pct: parsed,
            trace: {
              ...existingTrace,
              manual_offer_multiplier: parsed,
            },
          };
          lastBudgetStudyPayload = recalculateBudgetPayloadLocally(lastBudgetStudyPayload);
          currentBudgetRawRows = lastBudgetStudyPayload.rows || [];
          currentBudgetDisplayRows = lastBudgetStudyPayload.display_rows || currentBudgetRawRows;
          if (currentProject?.project_id) {
            setProjectPipelineData(currentProject.project_id, { budget: lastBudgetStudyPayload });
            syncProjectPipelineStateToBackend(currentProject.project_id, { budget: lastBudgetStudyPayload }).catch(() => {});
          }
          renderBudgetStudyResult(lastBudgetStudyPayload);
        };
        input.addEventListener("change", applyChange);
        input.addEventListener("blur", applyChange);
      });
      root.querySelectorAll("[data-budget-sort]").forEach((button) => {
        button.addEventListener("click", () => {
          const key = button.dataset.budgetSort;
          if (!key) {
            return;
          }
          if (currentBudgetSort.key === key) {
            currentBudgetSort.direction = currentBudgetSort.direction === "asc" ? "desc" : "asc";
          } else {
            currentBudgetSort = { key, direction: "asc" };
          }
          renderBudgetStudyResult(lastBudgetStudyPayload);
        });
      });
      makeTableColumnsResizable(root.querySelector(".budget-table"));
      setBudgetCellsExpanded(root, false);
    }

    function getBenchmarkItemKey(row) {
      return String(row?.item_uid || row?.benchmark_code || "").trim();
    }

    function getBenchmarkRowState(rawRow) {
      if (!rawRow || typeof rawRow !== "object") {
        return "pending";
      }
      if (typeof rawRow.costo_unitario_mercado === "number" && Number.isFinite(rawRow.costo_unitario_mercado)) {
        return "resolved";
      }
      const trace = rawRow.trace || {};
      if (String(trace.ai_validation_error || "").trim()) {
        return "error";
      }
      const searchStatus = String(trace.search_status || rawRow.search_status || "").trim().toLowerCase();
      const compatibility = String(rawRow.compatibility_level || "").trim().toLowerCase();
      if (searchStatus === "not_found" || compatibility === "sin_match") {
        return "no_match";
      }
      if (rawRow.needs_human_review) {
        return "review";
      }
      return "processed";
    }

    function getBenchmarkStatePresentation(state, row = {}) {
      const stateKey = String(state || "pending").trim().toLowerCase();
      if (stateKey === "processing") {
        return {
          label: "Procesando",
          note: row.benchmark_state_note || "Este ítem está en el lote actual del benchmark.",
          badge: renderBadge("pending", "Procesando"),
        };
      }
      if (stateKey === "resolved") {
        return {
          label: "Con costo",
          note: row.benchmark_state_note || "Benchmark completado con costo utilizable.",
          badge: renderBadge("accepted", "Con costo"),
        };
      }
      if (stateKey === "review") {
        return {
          label: "Revisar",
          note: row.benchmark_state_note || row.observaciones || "Procesado con hallazgos que requieren revisión humana.",
          badge: renderBadge("partial_review", "Revisar"),
        };
      }
      if (stateKey === "no_match") {
        return {
          label: "Sin match",
          note: row.benchmark_state_note || row.observaciones || "Procesado sin referencia con precio utilizable.",
          badge: renderBadge("partial_review", "Sin match"),
        };
      }
      if (stateKey === "error") {
        return {
          label: "Error",
          note: row.benchmark_state_note || row.observaciones || "El benchmark encontró un error en este ítem.",
          badge: renderBadge("partial_review", "Error"),
        };
      }
      return {
        label: "Pendiente",
        note: row.benchmark_state_note || "Aún no se ha procesado este ítem en benchmark.",
        badge: renderBadge("pending", "Pendiente"),
      };
    }

    function buildBenchmarkStatusRows(normalizedPayload, benchmarkPayload = null, benchmarkProgress = null) {
      const preparedRows = (Array.isArray(benchmarkPayload?.prepared_rows) && benchmarkPayload.prepared_rows.length)
        ? benchmarkPayload.prepared_rows
        : buildBenchmarkPreparedPreviewRows(normalizedPayload);
      const rawRows = Array.isArray(benchmarkPayload?.rows) ? benchmarkPayload.rows : [];
      const displayRows = Array.isArray(benchmarkPayload?.display_status_rows) && benchmarkPayload.display_status_rows.length
        ? benchmarkPayload.display_status_rows
        : (Array.isArray(benchmarkPayload?.display_rows) ? benchmarkPayload.display_rows : rawRows);
      const rawByKey = new Map(rawRows.map((row) => [getBenchmarkItemKey(row), row]));
      const displayByKey = new Map(displayRows.map((row) => [getBenchmarkItemKey(row), row]));
      const currentItemUids = new Set(Array.isArray(benchmarkProgress?.currentItemUids) ? benchmarkProgress.currentItemUids.map((value) => String(value || "").trim()) : []);
      const batchSize = getBenchmarkProjectBatchSize();
      return preparedRows.map((prepared, index) => {
        const itemKey = getBenchmarkItemKey(prepared);
        const raw = rawByKey.get(itemKey) || null;
        const display = displayByKey.get(itemKey) || raw || {};
        const plannedBatch = Math.floor(index / batchSize) + 1;
        let benchmarkState = "pending";
        let benchmarkStateNote = `Pendiente de benchmark. Programado para el lote ${plannedBatch}.`;
        if (raw) {
          benchmarkState = getBenchmarkRowState(raw);
          benchmarkStateNote = String(display.observaciones || raw.observaciones || "").trim();
          if (!benchmarkStateNote) {
            benchmarkStateNote = getBenchmarkStatePresentation(benchmarkState).note;
          }
        } else if (currentItemUids.has(itemKey)) {
          benchmarkState = "processing";
          benchmarkStateNote = `Procesando este ítem en el lote ${benchmarkProgress?.currentBatch || plannedBatch}.`;
        }
        return {
          ...prepared,
          ...display,
          benchmark_state: benchmarkState,
          benchmark_state_note: benchmarkStateNote,
          planned_batch: plannedBatch,
          source_summary: raw ? (display.source_summary || raw.source_summary || "") : "",
          observaciones: raw ? (display.observaciones || raw.observaciones || "") : "",
          compatibility_level: raw ? (display.compatibility_level || raw.compatibility_level || "") : "",
          viabilidad: raw ? (display.viabilidad || raw.viabilidad || "") : "",
          vat_info: raw ? (display.vat_info || raw.vat_info || "") : "",
          costo_unitario_mercado: raw ? display.costo_unitario_mercado : "",
          confidence: raw ? display.confidence : "",
          needs_human_review: Boolean(raw?.needs_human_review),
          raw_row: raw,
        };
      });
    }

    function renderBenchmarkPreparedRows(rows) {
      if (!rows.length) {
        return '<div class="empty">No hay datos preparados para benchmark.</div>';
      }
      return `
        <div class="table-shell">
          <table class="benchmark-prepared-table">
            <thead>
              <tr>
                <th>#</th>
                <th>ID</th>
                <th>Lote</th>
                <th>Estado</th>
                <th>Archivo</th>
                <th>No. item</th>
                <th>Descripción base</th>
                <th>Descripción enviada a IA</th>
                <th>Ficha técnica</th>
                <th>IVA referencia</th>
                <th>Consultas preparadas</th>
              </tr>
            </thead>
            <tbody>
              ${rows.map((row) => `
                <tr>
                  <td>${escapeHtml(row.benchmark_index || "")}</td>
                  <td title="${escapeHtml(row.item_uid || row.benchmark_code || "")}" class="clamp-2">${escapeHtml(row.benchmark_code || row.item_uid || "")}</td>
                  <td>${escapeHtml(row.planned_batch || "")}</td>
                  <td>${getBenchmarkStatePresentation(row.benchmark_state, row).badge}</td>
                  <td>${escapeHtml(row.file_name || "")}</td>
                  <td>${escapeHtml(row.numero_item || "")}</td>
                  <td title="${escapeHtml(row.descripcion || "")}" class="clamp-2">${escapeHtml(row.descripcion || "")}</td>
                  <td title="${escapeHtml(row.search_description || row.descripcion || "")}" class="clamp-2">${escapeHtml(row.search_description || row.descripcion || "")}</td>
                  <td title="${escapeHtml(row.ficha_tecnica || "")}" class="clamp-2">${escapeHtml(row.ficha_tecnica || "")}</td>
                  <td>${formatVatIndicator(row.tipo_valor_referencia_entidad)}</td>
                  <td>${formatPills(
                    row.search_queries && row.search_queries.length
                      ? row.search_queries
                      : (benchmarkUsesHostedSearchProvider(currentBenchmarkSettingsPayload().provider)
                          ? ["Búsqueda delegada a IA"]
                          : []),
                    benchmarkUsesHostedSearchProvider(currentBenchmarkSettingsPayload().provider)
                      ? "Búsqueda delegada a IA"
                      : "Sin consultas"
                  )}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      `;
    }

    function renderBenchmarkProcessingRows(rows) {
      if (!rows.length) {
        return '<div class="empty">No hay trazabilidad de procesamiento para benchmark.</div>';
      }
      return `
        <div class="table-shell">
          <table class="benchmark-processing-table">
            <thead>
              <tr>
                <th>#</th>
                <th>ID</th>
                <th>Lote IA</th>
                <th>Estado</th>
                <th>Item</th>
                <th>Descripción enviada a IA</th>
                <th>IVA ref.</th>
                <th>Fuentes detectadas</th>
                <th>IA</th>
                <th>IVA costo</th>
                <th>Fuente elegida</th>
                <th>Auditoría IA</th>
                <th>Confianza</th>
                <th>Revisión</th>
              </tr>
            </thead>
            <tbody>
              ${rows.map((row) => {
                const trace = row.raw_row?.trace || row.trace || {};
                const prepared = trace.prepared_item || {};
                const sources = row.raw_row?.sources || row.sources || [];
                const audit = trace.audit || {};
                const chosenIndex = Number(trace.chosen_source_index);
                const chosen = Number.isFinite(chosenIndex) && chosenIndex >= 0 ? sources[chosenIndex] : null;
                const auditSummary = [audit.decision_summary || audit.selection_reason || "", (audit.search_terms_used || []).join(" · ")].filter(Boolean).join(" | ");
                const statePresentation = getBenchmarkStatePresentation(row.benchmark_state, row);
                return `
                  <tr>
                    <td>${escapeHtml(row.benchmark_index || "")}</td>
                    <td title="${escapeHtml(row.item_uid || row.benchmark_code || prepared.benchmark_code || "")}" class="clamp-2">${escapeHtml(row.benchmark_code || prepared.benchmark_code || row.item_uid || "")}</td>
                    <td>${escapeHtml(trace.batch_index || row.planned_batch || "")}</td>
                    <td>${statePresentation.badge}</td>
                    <td>${escapeHtml(row.numero_item || "")}</td>
                    <td title="${escapeHtml(prepared.search_description || row.search_description || row.descripcion || "")}" class="clamp-2">${escapeHtml(prepared.search_description || row.search_description || row.descripcion || "")}</td>
                    <td>${formatVatIndicator(prepared.tipo_valor_referencia_entidad || row.tipo_valor_referencia_entidad)}</td>
                    <td>${escapeHtml(sources.length || 0)}</td>
                    <td>${row.benchmark_state === "pending" ? renderBadge("pending", "Sin ejecutar") : row.benchmark_state === "processing" ? renderBadge("pending", "En curso") : (trace.ai_used ? renderBadge("accepted", "IA usada") : renderBadge("pending", "Fallback"))}</td>
                    <td>${formatVatIndicator(row.vat_info)}</td>
                    <td title="${escapeHtml(chosen?.product_title || chosen?.source_name || "")}" class="clamp-2">${escapeHtml(chosen?.source_name || "Sin fuente elegida")}</td>
                    <td title="${escapeHtml(auditSummary || trace.ai_validation_error || row.benchmark_state_note || "")}" class="clamp-2">${escapeHtml(auditSummary || trace.ai_validation_error || row.benchmark_state_note || "Sin auditoría")}</td>
                    <td class="numeric-cell">${escapeHtml(row.benchmark_state === "pending" || row.benchmark_state === "processing" ? "" : formatBudgetMetric(row.confidence || ""))}</td>
                    <td>${row.benchmark_state === "pending" ? renderBadge("pending", "Pendiente") : row.benchmark_state === "processing" ? renderBadge("pending", "Procesando") : row.needs_human_review ? renderBadge("partial_review", "Revisar") : renderBadge("accepted", "OK")}</td>
                  </tr>
                `;
              }).join("")}
            </tbody>
          </table>
        </div>
      `;
    }

    function renderBenchmarkFinalRows(rows, rawRows) {
      if (!rows.length) {
        return '<div class="empty">Todavía no hay resultados de benchmark para mostrar.</div>';
      }
      return `
        <div class="table-shell">
          <table class="benchmark-final-table">
            <thead>
              <tr>
                <th>#</th>
                <th>ID</th>
                <th>Estado</th>
                <th>Archivo</th>
                <th>No. item</th>
                <th>Descripción</th>
                <th>Descripción enviada a IA</th>
                <th>Und</th>
                <th class="numeric-cell">Cantidad</th>
                <th>IVA ref.</th>
                <th class="numeric-cell">Costo mercado</th>
                <th>IVA costo</th>
                <th>Compatibilidad</th>
                <th>Viabilidad</th>
                <th>Fuentes</th>
                <th>Observaciones</th>
              </tr>
            </thead>
            <tbody>
              ${rows.map((row, index) => {
                const rawRow = row.raw_row || rawRows[index] || {};
                const prepared = (rawRow.trace || {}).prepared_item || {};
                const statePresentation = getBenchmarkStatePresentation(row.benchmark_state, row);
                const effectiveObservation = row.benchmark_state === "pending" || row.benchmark_state === "processing"
                  ? row.benchmark_state_note
                  : (row.observaciones || statePresentation.note);
                return `
                  <tr>
                    <td>${escapeHtml(row.benchmark_index || "")}</td>
                    <td title="${escapeHtml(row.item_uid || row.benchmark_code || prepared.benchmark_code || "")}" class="clamp-2">${escapeHtml(row.benchmark_code || prepared.benchmark_code || row.item_uid || "")}</td>
                    <td>${statePresentation.badge}</td>
                    <td>${escapeHtml(row.file_name || "")}</td>
                    <td>${escapeHtml(row.numero_item || "")}</td>
                    <td title="${escapeHtml(row.descripcion || "")}" class="clamp-2">${escapeHtml(row.descripcion || "")}</td>
                    <td title="${escapeHtml(row.search_description || prepared.search_description || row.descripcion || "")}" class="clamp-2">${escapeHtml(row.search_description || prepared.search_description || row.descripcion || "")}</td>
                    <td>${escapeHtml(row.unidad_medida || "")}</td>
                    <td class="numeric-cell">${escapeHtml(row.cantidad || "")}</td>
                    <td>${formatVatIndicator(row.tipo_valor_referencia_entidad || prepared.tipo_valor_referencia_entidad)}</td>
                    <td class="numeric-cell">${row.benchmark_state === "pending" || row.benchmark_state === "processing" ? "" : formatBudgetNumericCell(row.costo_unitario_mercado, rawRow.costo_unitario_mercado)}</td>
                    <td>${formatVatIndicator(row.vat_info)}</td>
                    <td>${escapeHtml(row.compatibility_level || "")}</td>
                    <td>${escapeHtml(row.viabilidad || "")}</td>
                    <td title="${escapeHtml(row.source_summary || "")}" class="clamp-2">${escapeHtml(row.source_summary || (row.benchmark_state === "pending" ? "Pendiente" : row.benchmark_state === "processing" ? "Procesando" : ""))}</td>
                    <td title="${escapeHtml(effectiveObservation || "")}" class="clamp-2">${escapeHtml(effectiveObservation || "")}</td>
                  </tr>
                `;
              }).join("")}
            </tbody>
          </table>
        </div>
      `;
    }

    function buildBenchmarkPreparedPreviewRows(normalizedPayload) {
      const rows = normalizedPayload?.rows || [];
      const hostedSearch = benchmarkUsesHostedSearchProvider(currentBenchmarkSettingsPayload().provider);
      return rows.map((row, index) => ({
        benchmark_index: index + 1,
        benchmark_code: `BM${String(index + 1).padStart(4, "0")}`,
        item_uid: row.item_uid || "",
        file_name: row.file_name || "",
        numero_lote: row.numero_lote || "",
        numero_item: row.numero_item || "",
        descripcion: row.nombre_descripcion || "",
        search_description: [row.nombre_descripcion || "", row.descripcion_detallada_ficha_tecnica ? `Ficha técnica: ${row.descripcion_detallada_ficha_tecnica}` : "", row.unidad_medida ? `Unidad: ${row.unidad_medida}` : ""].filter(Boolean).join(". "),
        ficha_tecnica: row.descripcion_detallada_ficha_tecnica || "",
        unidad_medida: row.unidad_medida || "",
        cantidad: row.cantidad || "",
        precio_referencia_entidad: row.valor_unitario ?? row.valor_total ?? "",
        tipo_valor_referencia_entidad: row.tipo_valor_unitario || "",
        benchmark_mode: "moderado",
        search_queries: hostedSearch ? ["Búsqueda delegada a IA"] : [],
      }));
    }

    function renderBenchmarkPending(normalizedPayload, message = "Benchmark pendiente desde la normalización.") {
      const root = document.getElementById("benchmark-root");
      if (!root) {
        return;
      }
      const benchmarkProgress = getProjectBenchmarkProgress(currentProject?.project_id);
      const benchmarkIsProcessing = isProjectBenchmarkRunning(currentProject?.project_id);
      const preparedRows = buildBenchmarkStatusRows(normalizedPayload, null, benchmarkProgress);
      const totalRows = preparedRows.length || getNormalizationRowCount(normalizedPayload);
      const processedRows = Number(benchmarkProgress?.processedRows || 0);
      const pendingRows = Math.max(0, totalRows - processedRows);
      const processingRows = preparedRows.filter((row) => row.benchmark_state === "processing").length;
      const progressLabel = benchmarkProgress?.totalBatches
        ? `Lote ${escapeHtml(benchmarkProgress.currentBatch || 0)} de ${escapeHtml(benchmarkProgress.totalBatches || 0)}`
        : "";
      root.innerHTML = `
        <div class="result-frame">
          <div class="summary-grid">
            <div class="metric"><strong>Procesados</strong><span>${escapeHtml(processedRows)} / ${escapeHtml(totalRows)}</span></div>
            <div class="metric"><strong>Con costo</strong><span>0</span></div>
            <div class="metric"><strong>En proceso</strong><span>${escapeHtml(processingRows)}</span></div>
            <div class="metric"><strong>Pendientes</strong><span>${escapeHtml(pendingRows)}</span></div>
            <div class="metric"><strong>Total mercado</strong><span></span></div>
          </div>
          ${progressLabel ? `<div class="inline-stats"><span class="inline-stat">${progressLabel}</span><span class="inline-stat">Tandas de ${escapeHtml(getBenchmarkProjectBatchSize())} ítems</span></div>` : ""}
          <article class="note">
            <strong>Estado</strong>
            <div>${escapeHtml(message)}</div>
          </article>
          <details class="file-card" open>
            <summary>
              <span>Submódulo 1 · Preparación de datos para IA</span>
              <span>${escapeHtml(preparedRows.length || 0)} ítems · ${escapeHtml(processingRows)} en proceso · ${escapeHtml(pendingRows)} pendientes</span>
            </summary>
            <div class="file-card-body">
              ${renderBenchmarkPreparedRows(preparedRows)}
            </div>
          </details>
          <details class="file-card" open>
            <summary>
              <span>Submódulo 2 · Procesamiento web + IA</span>
              <span>${benchmarkIsProcessing ? "En proceso" : "Pendiente"}</span>
            </summary>
            <div class="file-card-body">
              <div class="empty">${benchmarkIsProcessing ? `El sistema está procesando el benchmark por tandas de ${getBenchmarkProjectBatchSize()} ítems y actualizando presupuesto con cada lote.` : `Genera el benchmark para ver aquí las fuentes encontradas y la trazabilidad del análisis. Se ejecutará por tandas de ${getBenchmarkProjectBatchSize()} ítems.`}</div>
            </div>
          </details>
          <details class="file-card" open>
            <summary>
              <span>Submódulo 3 · Resultado normalizado</span>
              <span>${benchmarkIsProcessing ? "Parcial" : "Pendiente"}</span>
            </summary>
            <div class="file-card-body">
              ${renderBenchmarkFinalRows(preparedRows, [])}
            </div>
          </details>
        </div>
      `;
      root.querySelectorAll(".benchmark-prepared-table, .benchmark-final-table").forEach((table) => makeTableColumnsResizable(table));
      const benchmarkStatus = document.getElementById("benchmark-status");
      if (benchmarkStatus) {
        benchmarkStatus.textContent = message;
        benchmarkStatus.classList.remove("error");
      }
      refreshWorkspaceNavigation();
      updateOverviewPane();
    }

    function renderBenchmarkResult(payload) {
      const root = document.getElementById("benchmark-root");
      if (!root) {
        return;
      }
      const summary = payload?.summary || {};
      const rawRows = payload?.rows || [];
      const benchmarkProgress = getProjectBenchmarkProgress(currentProject?.project_id);
      const statusRows = buildBenchmarkStatusRows(lastNormalizationPayload, payload, benchmarkProgress);
      if (!statusRows.length) {
        root.innerHTML = '<div class="empty">Todavía no hay resultados de benchmark para mostrar.</div>';
        return;
      }
      const sourceCount = rawRows.reduce((total, row) => total + ((row.sources || []).length || 0), 0);
      const aiUsedCount = rawRows.filter((row) => Boolean(row?.trace?.ai_used)).length;
      const matchedCount = rawRows.filter((row) => String(row?.trace?.search_status || "") === "matched").length;
      const validationErrorRows = rawRows.filter((row) => String(row?.trace?.ai_validation_error || "").trim()).length;
      const rowsWithFicha = statusRows.filter((row) => String(row?.ficha_tecnica || "").trim()).length;
      const batchRuns = payload?.batch_runs || [];
      const globalNotes = payload?.summary?.global_notes || [];
      const processedRows = Number(summary.processed_rows || rawRows.length || 0);
      const totalRows = Number(summary.rows_total || statusRows.length || processedRows);
      const pendingRows = Number(summary.pending_rows || Math.max(0, totalRows - processedRows));
      const noMatchRows = Number(summary.no_match_rows || statusRows.filter((row) => ["no_match", "error"].includes(row.benchmark_state)).length);
      const processingRows = statusRows.filter((row) => row.benchmark_state === "processing").length;
      const benchmarkStillProcessing = isProjectBenchmarkRunning(currentProject?.project_id);
      const progress = benchmarkStillProcessing && benchmarkProgress
        ? {
            current_batch: benchmarkProgress.currentBatch || summary?.progress?.current_batch || 0,
            total_batches: benchmarkProgress.totalBatches || summary?.progress?.total_batches || 0,
          }
        : (summary.progress || {});
      root.innerHTML = `
        <div class="result-frame">
          <div class="summary-grid">
            <div class="metric"><strong>Procesados</strong><span>${escapeHtml(processedRows)} / ${escapeHtml(totalRows)}</span></div>
            <div class="metric"><strong>Con costo</strong><span>${escapeHtml(summary.rows_with_cost || 0)}</span></div>
            <div class="metric"><strong>Sin resultado útil</strong><span>${escapeHtml(noMatchRows)}</span></div>
            <div class="metric"><strong>En proceso</strong><span>${escapeHtml(processingRows)}</span></div>
            <div class="metric"><strong>Pendientes</strong><span>${escapeHtml(pendingRows)}</span></div>
            <div class="metric"><strong>Total mercado</strong><span>${escapeHtml(formatBudgetMetric(summary.market_total))}</span></div>
          </div>
          ${progress.total_batches ? `<div class="inline-stats"><span class="inline-stat">Lote ${escapeHtml(progress.current_batch || 0)} de ${escapeHtml(progress.total_batches || 0)}</span><span class="inline-stat">Tandas de ${escapeHtml(getBenchmarkProjectBatchSize())} ítems</span></div>` : ""}
          ${globalNotes.length ? `<div class="inline-stats">${globalNotes.map((note) => `<span class="inline-stat">${escapeHtml(note)}</span>`).join("")}</div>` : ""}
          ${validationErrorRows ? `<article class="note"><strong>Lectura del resultado</strong><div>El benchmark sí se ejecutó, pero en ${escapeHtml(validationErrorRows)} ítems la IA devolvió datos incompletos y el sistema aplicó fallback o marcó revisión.</div></article>` : ""}
          <div class="result-toolbar">
            <button id="export-benchmark-excel-btn" class="secondary" type="button">Exportar benchmark Excel</button>
            <button id="export-benchmark-json-btn" class="secondary" type="button">Exportar benchmark JSON</button>
          </div>
          <details class="file-card" open>
            <summary>
              <span>Submódulo 1 · Preparación de datos para IA</span>
              <span>${escapeHtml(statusRows.length || 0)} ítems · ${escapeHtml(rowsWithFicha || 0)} con ficha</span>
            </summary>
            <div class="file-card-body">
              ${renderBenchmarkPreparedRows(statusRows)}
            </div>
          </details>
          <details class="file-card" open>
            <summary>
              <span>Submódulo 2 · Procesamiento web + IA</span>
              <span>${escapeHtml(sourceCount || 0)} fuentes · ${escapeHtml(aiUsedCount || 0)} con IA · ${escapeHtml(matchedCount || 0)} con match · ${escapeHtml(summary.fallback_rows || 0)} fallback · ${escapeHtml(batchRuns.length || 0)} lotes IA</span>
            </summary>
            <div class="file-card-body">
              ${batchRuns.length ? `<div class="inline-stats">${batchRuns.map((batch) => `<span class="inline-stat">Lote ${escapeHtml(batch.batch_index || "")}: ${escapeHtml(batch.status || "")}${batch.reason ? ` · ${escapeHtml(batch.reason)}` : ""}</span>`).join("")}</div>` : ""}
              ${renderBenchmarkProcessingRows(statusRows)}
            </div>
          </details>
          <details class="file-card" open>
            <summary>
              <span>Submódulo 3 · Resultado normalizado</span>
              <span>${escapeHtml(summary.rows_with_cost || 0)} con costo · ${escapeHtml(pendingRows)} pendientes</span>
            </summary>
            <div class="file-card-body">
              ${renderBenchmarkFinalRows(statusRows, rawRows)}
            </div>
          </details>
        </div>
      `;
      root.querySelectorAll(".benchmark-prepared-table, .benchmark-processing-table, .benchmark-final-table").forEach((table) => makeTableColumnsResizable(table));
      document.getElementById("export-benchmark-excel-btn")?.addEventListener("click", exportBenchmarkExcel);
      document.getElementById("export-benchmark-json-btn")?.addEventListener("click", exportBenchmarkJson);
      const benchmarkStatus = document.getElementById("benchmark-status");
      if (benchmarkStatus) {
        benchmarkStatus.textContent = benchmarkStillProcessing
          ? `Benchmark en progreso: ${processedRows} / ${totalRows} ítems procesados.`
          : (processedRows > 0 && Number(summary.rows_with_cost || 0) === 0
              ? `Benchmark procesado: ${processedRows} ítems evaluados, 0 con costo utilizable.`
              : `Benchmark listo: ${summary.rows_with_cost || 0} ítems con costo.`);
        benchmarkStatus.classList.remove("error");
      }
      refreshWorkspaceNavigation();
      updateOverviewPane();
    }

    function renderBudgetStudyResult(payload) {
      const root = document.getElementById("budget-study-root");
      if (!root) {
        return;
      }
      const normalizedPayload = recalculateBudgetPayloadLocally(payload);
      const summary = normalizedPayload?.summary || {};
      const rawRows = normalizedPayload?.rows || [];
      const rows = rawRows.length ? rawRows : (normalizedPayload?.display_rows || []);
      currentBudgetRawRows = rawRows;
      currentBudgetDisplayRows = rows;
      const globalNotes = summary.global_notes || [];
      if (!rows.length) {
        root.innerHTML = '<div class="empty">TodavÃ­a no hay filas del estudio de presupuestos para mostrar.</div>';
        return;
      }
      const sortableRows = sortBudgetEntries(
        rawRows.map((rawRow, originalIndex) => ({
          rawRow,
          displayRow: rows[originalIndex] || rawRow,
          originalIndex,
        }))
      );
      const descriptionCell = (value) => renderBudgetExpandableCell(value, { emptyLabel: "", threshold: 110, variant: "text" });
      const notesCell = (value) => renderBudgetExpandableCell(value, { emptyLabel: "", threshold: 90, variant: "notes" });
      const sortableHeader = (label, key) => `<button class="budget-sort-btn" type="button" data-budget-sort="${escapeHtml(key)}"><span>${escapeHtml(label)}</span><span class="budget-sort-icon">${escapeHtml(budgetSortIndicator(key))}</span></button>`;
      root.innerHTML = `
          <div class="result-frame">
          <!-- Ajuste visual: la cinta de totales queda más enmarcada y con foco en el total -->
          <div class="summary-grid budget-summary-strip">
            <div class="metric"><strong>Filas</strong><span>${escapeHtml(summary.rows_total || 0)}</span></div>
            <div class="metric"><strong>Con referencia</strong><span>${escapeHtml(summary.rows_with_reference || 0)}</span></div>
            <div class="metric"><strong>Con costo</strong><span>${escapeHtml(summary.rows_with_market_cost || 0)}</span></div>
            <div class="metric"><strong>Con oferta</strong><span>${escapeHtml(summary.rows_with_offer || 0)}</span></div>
            <div class="metric budget-total-metric"><strong>Total referencia</strong><span>${escapeHtml(formatBudgetMetric(summary.total_reference))}</span></div>
            <div class="metric"><strong>Total costo</strong><span>${escapeHtml(formatBudgetMetric(summary.total_cost))}</span></div>
            <div class="metric budget-total-metric"><strong>Total oferta</strong><span>${escapeHtml(formatBudgetMetric(summary.total_offer))}</span></div>
            <div class="metric"><strong>% ofer vs REF</strong><span>${escapeHtml(formatConfiguredPercent(summary.offer_vs_reference))}</span></div>
          </div>
            ${summary.auto_item_rows ? `<div class="inline-stats"><span class="inline-stat">${escapeHtml(summary.auto_item_rows)} ítems fueron numerados automáticamente</span></div>` : ""}
            ${summary.manual_adjustment_rows ? `<div class="inline-stats"><span class="inline-stat">${escapeHtml(summary.manual_adjustment_rows)} ítems con porcentaje manual de oferta</span></div>` : ""}
            ${globalNotes.length ? `<div class="inline-stats"><span class="inline-stat"><strong>Notas generales</strong></span>${globalNotes.map((note) => `<span class="inline-stat">${escapeHtml(note)}</span>`).join("")}</div>` : ""}
            ${renderReconciliationAlerts(summary)}
            <div class="budget-toolbar">
              <div class="button-row">
                <button class="secondary" type="button" data-budget-expand-all>Desplegar todo el lote</button>
                <button class="secondary" type="button" data-budget-collapse-all>Compactar todo</button>
                <button id="export-budget-study-excel-btn" class="secondary" type="button">Exportar estudio Excel</button>
                <button id="export-budget-study-json-btn" class="secondary" type="button">Exportar estudio JSON</button>
              </div>
            </div>
            <div class="table-shell">
              <table class="budget-table">
                <thead>
                  <tr>
                    <th data-column-key="study_index">${sortableHeader("#", "study_index")}</th>
                  <th data-column-key="file_name">${sortableHeader("Archivo fuente", "file_name")}</th>
                  <th data-column-key="numero_lote">${sortableHeader("No. lote", "numero_lote")}</th>
                  <th data-column-key="numero_item">${sortableHeader(summary.item_header_label || "No. item", "numero_item")}</th>
                  <th data-column-key="descripcion_bien_servicio">${sortableHeader("DescripciÃ³n", "descripcion_bien_servicio")}</th>
                  <th data-column-key="unidad_medida">${sortableHeader("Und", "unidad_medida")}</th>
                  <th data-column-key="cantidad" class="numeric-cell">${sortableHeader("Cantidad", "cantidad")}</th>
                  <th data-column-key="costo_unit" class="numeric-cell">${sortableHeader("Costo unit", "costo_unit")}</th>
                  <th data-column-key="costo_total" class="numeric-cell">${sortableHeader("Costo total", "costo_total")}</th>
                  <th data-column-key="tipo_costo_mercado">IVA costo</th>
                  <th data-column-key="precio_referencia" class="numeric-cell">${sortableHeader("Precio referencia", "precio_referencia")}</th>
                  <th data-column-key="tipo_valor_referencia">IVA ref.</th>
                  <th data-column-key="referencia_total" class="numeric-cell">${sortableHeader("Referencia total", "referencia_total")}</th>
                  <th data-column-key="porcentaje_costo_x_ref" class="numeric-cell">${sortableHeader("% costo x Ref", "porcentaje_costo_x_ref")}</th>
                  <th data-column-key="porcentaje_maximo_a_subir" class="numeric-cell">${sortableHeader("% rentabilidad máxima teórica", "porcentaje_maximo_a_subir")}</th>
                  <th data-column-key="aumento_ganancia_pct" class="numeric-cell">${sortableHeader("Aumento ganancia %", "aumento_ganancia_pct")}</th>
                  <th data-column-key="precio_oferta_unit" class="numeric-cell">${sortableHeader("Precio oferta unit", "precio_oferta_unit")}</th>
                  <th data-column-key="precio_oferta_total" class="numeric-cell">${sortableHeader("Precio oferta total", "precio_oferta_total")}</th>
                  <th data-column-key="mayor_o_igual">Mayor o igual</th>
                  <th data-column-key="porcentaje_descuento" class="numeric-cell">${sortableHeader("Porcentaje de descuento", "porcentaje_descuento")}</th>
                  <th data-column-key="estado">RevisiÃ³n</th>
                  <th data-column-key="novedad">Novedad</th>
                  <th data-column-key="detalle">Detalle</th>
                </tr>
              </thead>
                <tbody>
                  ${sortableRows.map((entry) => {
                    const row = entry.displayRow || {};
                    const rawRow = entry.rawRow || {};
                    const index = entry.originalIndex;
                    return `
                    <tr>
                      <td class="compact-cell">${escapeHtml(row.study_index)}</td>
                      <td class="compact-cell">${escapeHtml(row.file_name || "-")}</td>
                      <td class="compact-cell">${formatBudgetCell(row.numero_lote)}</td>
                      <td class="compact-cell">${formatBudgetCell(row.numero_item)}</td>
                      <td class="expandable-col">${descriptionCell(row.descripcion_bien_servicio)}</td>
                      <td class="compact-cell">${formatBudgetCell(row.unidad_medida)}</td>
                      <td class="compact-cell numeric-cell">${formatBudgetNumericCell(row.cantidad, rawRow.cantidad)}</td>
                      <td class="compact-cell numeric-cell">${formatBudgetNumericCell(row.costo_unit, rawRow.costo_unit)}</td>
                      <td class="compact-cell numeric-cell">${formatBudgetNumericCell(row.costo_total, rawRow.costo_total)}</td>
                      <td class="compact-cell">${formatVatIndicator(row.tipo_costo_mercado)}</td>
                      <td class="compact-cell numeric-cell">${formatBudgetNumericCell(row.precio_referencia, rawRow.precio_referencia)}</td>
                      <td class="compact-cell">${formatVatIndicator(row.tipo_valor_referencia)}</td>
                      <td class="compact-cell numeric-cell">${formatBudgetNumericCell(row.referencia_total, rawRow.referencia_total)}</td>
                      <td class="compact-cell numeric-cell">${formatBudgetPercentCell(row.porcentaje_costo_x_ref, rawRow.porcentaje_costo_x_ref)}</td>
                      <td class="compact-cell numeric-cell">
                        <div class="budget-percent-input-wrap">
                          <input
                            class="budget-percent-input"
                            type="text"
                            inputmode="decimal"
                            data-budget-gain="${index}"
                            value="${escapeHtml(formatBudgetPercentInputValue(rawRow.trace?.manual_offer_multiplier ?? rawRow.aumento_ganancia_pct))}"
                            placeholder="${escapeHtml(formatBudgetPercentInputValue(rawRow.trace?.computed_pct_maximo_a_subir ?? rawRow.porcentaje_maximo_a_subir) || '110%')}"
                            ${rawRow.costo_unit === null || rawRow.costo_unit === undefined ? "disabled" : ""}
                          />
                          <span class="budget-percent-hint">Editable por usuario</span>
                        </div>
                      </td>
                      <td class="compact-cell numeric-cell">
                        <div class="budget-percent-input-wrap">
                          <input
                            class="budget-percent-input"
                            type="text"
                            inputmode="decimal"
                            data-budget-gain="${index}"
                            value="${escapeHtml(formatBudgetPercentInputValue(rawRow.trace?.manual_offer_multiplier ?? rawRow.aumento_ganancia_pct))}"
                            placeholder="${escapeHtml(formatBudgetPercentInputValue(rawRow.trace?.computed_pct_maximo_a_subir ?? rawRow.porcentaje_maximo_a_subir) || '110%')}"
                            ${rawRow.costo_unit === null || rawRow.costo_unit === undefined ? "disabled" : ""}
                          />
                          <span class="budget-percent-hint">Editable por usuario</span>
                        </div>
                      </td>
                      <td class="compact-cell numeric-cell">${formatBudgetNumericCell(row.precio_oferta_unit, rawRow.precio_oferta_unit)}</td>
                      <td class="compact-cell numeric-cell">${formatBudgetNumericCell(row.precio_oferta_total, rawRow.precio_oferta_total)}</td>
                      <td class="compact-cell">${formatBudgetCell(row.mayor_o_igual)}</td>
                      <td class="compact-cell numeric-cell">${formatBudgetPercentCell(row.porcentaje_descuento, rawRow.porcentaje_descuento)}</td>
                      <td class="compact-cell">${row.estado === "ready" ? "" : renderBadge("partial_review", row.estado)}</td>
                      <td class="notes-col">${notesCell(row.notas || [])}</td>
                      <td class="compact-cell"><button class="budget-detail-btn" type="button" data-budget-detail="${index}">Detalle</button></td>
                    </tr>
                  `;
                  }).join("")}
                </tbody>
              </table>
            </div>
            <div class="budget-detail-modal" data-budget-detail-modal hidden>
              <div class="budget-detail-dialog" role="dialog" aria-modal="true" aria-label="Detalle del ítem">
                <div data-budget-detail-body></div>
              </div>
            </div>
          </div>
        `;
        bindBudgetStudyInteractions(root);
        const budgetStatus = document.getElementById("budget-study-status");
        if (budgetStatus) {
          budgetStatus.textContent = `Estudio listo: ${summary.rows_total || 0} filas.`;
          budgetStatus.classList.remove("error");
        }
        refreshWorkspaceNavigation();
        updateOverviewPane();
      }

    function formatBudgetMetric(value) {
      if (value === null || value === undefined || value === "") {
        return numberNullLabelInput.value || "null";
      }
      const decimal = numberDecimalSeparatorInput.value || ",";
      const thousand = numberThousandSeparatorInput.value || "";
      const parts = String(Number(value)).split(".");
      let integerPart = parts[0];
      if (thousand) {
        integerPart = integerPart.replace(/\\B(?=(\\d{3})+(?!\\d))/g, thousand);
      }
      return parts[1] ? `${integerPart}${decimal}${parts[1]}` : integerPart;
    }

    async function normalizeExtractionPayload(extractionPayload, options = {}) {
      const statusEl = options.statusEl || document.getElementById("normalization-status");
      const showStatus = options.showStatus ?? true;
      const targetProjectId = options.targetProjectId || currentProject?.project_id;
      const normalizationMode = options.normalizationMode || "auto";
      if (!extractionPayload) {
        if (statusEl && showStatus) {
          statusEl.textContent = "Primero debes tener un resultado de extracción.";
          statusEl.classList.add("error");
        }
        return null;
      }
      if (!hasUsableExtractionPayload(extractionPayload)) {
        if (statusEl && showStatus) {
          statusEl.textContent = "La extracción no produjo ítems utilizables. Revisa el archivo antes de continuar.";
          statusEl.classList.add("error");
        }
        if (targetProjectId) {
          updateProjectProcessingMeta(targetProjectId, "ready", "Extracción con revisión pendiente", "Extracción");
        }
        if (isCurrentProject(targetProjectId)) {
          switchWorkspaceSection("extraction");
        }
        return null;
      }
      if (statusEl && showStatus) {
        statusEl.textContent = "Normalizando datos extraÃ­dos...";
        statusEl.classList.remove("error");
      }
      if (targetProjectId) {
        updateProjectProcessingMeta(targetProjectId, "processing", "Ordenando la salida normalizada.", "Normalización");
      }
      if (currentProcessingActive) {
        setProcessingState(true, "Normalizando los datos extraídos del proyecto.", "project", targetProjectId);
      }
      const normalizationController = createModuleAbortController("normalization");
      try {
        const response = await fetch("/api/normalize/current", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          signal: normalizationController.signal,
          body: JSON.stringify({
            payload: extractionPayload,
            number_format: currentNumberFormatPayload(),
            normalization_mode: normalizationMode,
            ...currentAiPayload(),
          }),
        });
        const payload = await readJsonResponse(response);
        if (!response.ok) {
          if (statusEl) {
            statusEl.textContent = payload.detail || "No fue posible normalizar.";
            statusEl.classList.add("error");
          }
          return null;
        }
        await applyNormalizationPayloadToProject(payload, {
          statusEl,
          showStatus,
          targetProjectId,
          successMessage: `Normalización lista: ${payload.summary?.rows_total || 0} filas. Benchmark en progreso por tandas.`,
        });
        return payload;
      } catch (error) {
        if (isAbortError(error)) {
          if (statusEl) {
            statusEl.textContent = "Normalización detenida manualmente.";
            statusEl.classList.remove("error");
          }
          if (targetProjectId) {
            updateProjectProcessingMeta(targetProjectId, "ready", "Normalización detenida manualmente.", "Normalización");
          }
          return null;
        }
        if (statusEl) {
          statusEl.textContent = error.message || "No fue posible normalizar.";
          statusEl.classList.add("error");
        }
        if (targetProjectId) {
          updateProjectProcessingMeta(targetProjectId, "ready", "Normalización con error", "Normalización");
        }
        if (isCurrentProject(targetProjectId)) {
          switchWorkspaceSection("extraction");
        }
        return null;
      } finally {
        clearModuleAbortController("normalization", normalizationController);
      }
    }

    async function normalizeCurrentRun(showStatus = true) {
      return normalizeExtractionPayload(lastBatchPayload, {
        showStatus,
        statusEl: document.getElementById("normalization-status"),
        targetProjectId: currentProject?.project_id,
      });
    }

    async function maybeResumeProjectNormalization(projectId) {
      if (!projectId || normalizationRecoveryAttempts[projectId]) {
        return false;
      }
      const cachedPipeline = getProjectPipelineCache(projectId);
      const processingMeta = projectProcessingMeta[projectId] || null;
      if (!hasUsableExtractionPayload(cachedPipeline.batch) || hasNormalizedRows(cachedPipeline.normalization)) {
        return false;
      }
      if (processingMeta?.status === "processing") {
        return false;
      }
      normalizationRecoveryAttempts[projectId] = true;
      try {
        await normalizeExtractionPayload(cachedPipeline.batch, {
          showStatus: false,
          targetProjectId: projectId,
        });
        return true;
      } finally {
        delete normalizationRecoveryAttempts[projectId];
      }
    }

    async function applyNormalizationPayloadToProject(payload, options = {}) {
      const statusEl = options.statusEl || document.getElementById("normalization-status");
      const showStatus = options.showStatus ?? true;
      const targetProjectId = options.targetProjectId || currentProject?.project_id;
      const successMessage = options.successMessage || `Normalización lista: ${payload?.summary?.rows_total || 0} filas.`;
      lastNormalizationPayload = payload;
      if (!hasNormalizedRows(payload)) {
        setProjectPipelineData(targetProjectId, {
          normalization: payload,
          benchmark: null,
          benchmarkProgress: null,
          budget: null,
        });
        await syncProjectPipelineStateToBackend(targetProjectId, {
          normalization: payload,
          benchmark: null,
          budget: null,
          processing: {
            status: "ready",
            stage: "Normalización",
            detail: "La normalización no produjo filas utilizables.",
          },
        });
        if (isCurrentProject(targetProjectId)) {
          renderNormalizationResult(payload);
          renderBenchmarkPending(null, "Primero necesitas una normalización con filas utilizables.");
          switchWorkspaceSection("normalization");
        }
        if (targetProjectId) {
          updateProjectProcessingMeta(targetProjectId, "ready", "Normalización sin filas utilizables", "Normalización");
        }
        if (statusEl && showStatus) {
          statusEl.textContent = "La normalización no produjo filas utilizables.";
          statusEl.classList.add("error");
        }
        return;
      }
      setProjectPipelineData(targetProjectId, {
        normalization: payload,
        benchmark: null,
        benchmarkProgress: null,
        budget: null,
      });
      await syncProjectPipelineStateToBackend(targetProjectId, {
        normalization: payload,
        benchmark: null,
        budget: null,
        processing: {
          status: "processing",
          stage: "Benchmark",
          detail: "Buscando referencias de mercado.",
        },
        benchmarkSettings: currentBenchmarkSettingsPayload(),
      });
      if (isCurrentProject(targetProjectId)) {
        renderNormalizationResult(payload);
        renderBenchmarkPending(payload, "Buscando benchmark de mercado...");
      }
      markWorkspaceDirty(true);
      if (targetProjectId) {
        updateProjectProcessingMeta(targetProjectId, "processing", "Buscando referencias de mercado.", "Benchmark");
      }
        await buildBudgetStudy(false, {
          switchSectionOnSuccess: false,
          deferProjectCompletion: true,
          projectId: targetProjectId,
          normalizedPayload: payload,
          benchmarkPayload: null,
        });
        startBenchmarkBuildInBackground({
          projectId: targetProjectId,
          normalizedPayload: payload,
        });
        if (isCurrentProject(targetProjectId)) {
          switchWorkspaceSection("benchmark");
        }
      if (statusEl && showStatus) {
        statusEl.textContent = successMessage;
        statusEl.classList.remove("error");
      }
    }

    async function downloadNormalizationTemplate() {
      const statusEl = document.getElementById("normalization-status");
      try {
        const response = await fetch("/api/normalize/template/excel");
        if (!response.ok) {
          const payload = await readJsonResponse(response);
          throw new Error(payload.detail || "No fue posible descargar la plantilla.");
        }
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = "plantilla_normalizacion_manual.xlsx";
        anchor.click();
        URL.revokeObjectURL(url);
        if (statusEl) {
          statusEl.textContent = "Plantilla de normalización lista para descargar.";
          statusEl.classList.remove("error");
        }
      } catch (error) {
        if (statusEl) {
          statusEl.textContent = error.message || "No fue posible descargar la plantilla.";
          statusEl.classList.add("error");
        }
      }
    }

    async function uploadManualNormalizationTemplate(event) {
      const input = event?.target;
      const file = input?.files?.[0];
      const statusEl = document.getElementById("normalization-status");
      const targetProjectId = currentProject?.project_id;
      if (!file) {
        return;
      }
      try {
        await stopModuleProcess("extraction", { projectId: targetProjectId, silent: true });
        await stopModuleProcess("normalization", { projectId: targetProjectId, silent: true });
        await stopModuleProcess("budget", { projectId: targetProjectId, silent: true });
        await stopModuleProcess("benchmark", { projectId: targetProjectId, silent: true });
        if (statusEl) {
          statusEl.textContent = "Cargando plantilla manual de normalización...";
          statusEl.classList.remove("error");
        }
        const formData = new FormData();
        formData.append("file", file);
        formData.append("number_format", JSON.stringify(currentNumberFormatPayload()));
        const manualNormalizationController = createModuleAbortController("manualNormalization");
        const response = await fetch("/api/normalize/manual", {
          method: "POST",
          signal: manualNormalizationController.signal,
          body: formData,
        });
        const payload = await readJsonResponse(response);
        if (!response.ok) {
          throw new Error(payload.detail || "No fue posible cargar la plantilla manual.");
        }
        await applyNormalizationPayloadToProject(payload, {
          statusEl,
          showStatus: true,
          targetProjectId,
          successMessage: `Carga manual lista: ${payload.summary?.rows_total || 0} filas. Benchmark en progreso por tandas.`,
        });
      } catch (error) {
        if (isAbortError(error)) {
          if (statusEl) {
            statusEl.textContent = "Carga manual detenida manualmente.";
            statusEl.classList.remove("error");
          }
          if (targetProjectId) {
            updateProjectProcessingMeta(targetProjectId, "ready", "Carga manual detenida manualmente.", "Normalización");
          }
          return;
        }
        if (statusEl) {
          statusEl.textContent = error.message || "No fue posible cargar la plantilla manual.";
          statusEl.classList.add("error");
        }
      } finally {
        clearModuleAbortController("manualNormalization");
        if (input) {
          input.value = "";
        }
      }
    }

    async function buildBudgetStudy(showStatus = true, options = {}) {
      const statusEl = document.getElementById("budget-study-status");
      const switchSectionOnSuccess = options.switchSectionOnSuccess ?? showStatus;
      const targetProjectId = options.projectId || currentProject?.project_id;
      const deferProjectCompletion = Boolean(options.deferProjectCompletion);
      const normalizedPayload = options.normalizedPayload || (targetProjectId ? getProjectPipelineCache(targetProjectId).normalization : null) || lastNormalizationPayload;
      const benchmarkPayload = Object.prototype.hasOwnProperty.call(options, "benchmarkPayload")
        ? options.benchmarkPayload
        : ((targetProjectId ? getProjectPipelineCache(targetProjectId).benchmark : null) || lastBenchmarkPayload);
      if (!normalizedPayload || !hasNormalizedRows(normalizedPayload)) {
        if (statusEl && showStatus) {
          statusEl.textContent = "Primero debes generar una normalización con filas utilizables.";
          statusEl.classList.add("error");
        }
        return;
      }
      if (statusEl && showStatus) {
        statusEl.textContent = "Construyendo estudio de presupuestos...";
        statusEl.classList.remove("error");
      }
      if (targetProjectId && !benchmarkBuildInFlight && !deferProjectCompletion) {
        updateProjectProcessingMeta(targetProjectId, "processing", "Construyendo el estudio de presupuestos.", "Presupuesto");
      }
      if (currentProcessingActive) {
        setProcessingState(true, "Construyendo el estudio de presupuestos con la normalización disponible.", "project", targetProjectId);
      }
      const budgetController = createModuleAbortController("budget");
      try {
        const response = await fetch("/api/budget-study/current", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          signal: budgetController.signal,
          body: JSON.stringify({
            normalized_payload: normalizedPayload,
            benchmark_payload: benchmarkPayload,
            budget_payload: options.budgetPayload || (targetProjectId ? getProjectPipelineCache(targetProjectId).budget : null) || lastBudgetStudyPayload,
            number_format: currentNumberFormatPayload(),
          }),
        });
        const payload = await readJsonResponse(response);
        if (!response.ok) {
          if (statusEl) {
            statusEl.textContent = payload.detail || "No fue posible construir el estudio de presupuestos.";
            statusEl.classList.add("error");
          }
          return;
        }
        setProjectPipelineData(targetProjectId, {
          normalization: normalizedPayload,
          benchmark: benchmarkPayload,
          budget: payload,
        });
        await syncProjectPipelineStateToBackend(targetProjectId, {
          normalization: normalizedPayload,
          benchmark: benchmarkPayload,
          budget: payload,
        });
        if (isCurrentProject(targetProjectId)) {
          renderBudgetStudyResult(payload);
        }
        if (showStatus) {
          markWorkspaceDirty(true);
        }
        if (switchSectionOnSuccess && isCurrentProject(targetProjectId)) {
          switchWorkspaceSection("budget");
        }
        if (statusEl && showStatus) {
          statusEl.textContent = `Estudio de presupuestos listo: ${payload.summary?.rows_total || 0} filas.`;
          statusEl.classList.remove("error");
        }
        if (targetProjectId && !benchmarkBuildInFlight && !deferProjectCompletion && !projectHasPendingBenchmark(targetProjectId)) {
          updateProjectProcessingMeta(targetProjectId, "ready", "Proyecto procesado", "Listo");
        }
      } catch (error) {
        if (isAbortError(error)) {
          if (statusEl && (showStatus || isCurrentProject(targetProjectId))) {
            statusEl.textContent = "Construcción del presupuesto detenida manualmente.";
            statusEl.classList.remove("error");
          }
          if (targetProjectId && !benchmarkBuildInFlight && !deferProjectCompletion) {
            updateProjectProcessingMeta(targetProjectId, "ready", "Presupuesto detenido manualmente.", "Presupuesto");
          }
          return;
        }
        if (statusEl && (showStatus || isCurrentProject(targetProjectId))) {
          statusEl.textContent = error.message || "No fue posible construir el estudio de presupuestos.";
          statusEl.classList.add("error");
        }
        if (targetProjectId && !benchmarkBuildInFlight && !deferProjectCompletion) {
          updateProjectProcessingMeta(targetProjectId, "ready", "Presupuesto con error", "Presupuesto");
        }
        if (isCurrentProject(targetProjectId)) {
          switchWorkspaceSection("normalization");
        }
      } finally {
        clearModuleAbortController("budget", budgetController);
      }
    }

    async function buildBenchmark(showStatus = true, options = {}) {
      const statusEl = document.getElementById("benchmark-status");
      const switchSectionOnSuccess = options.switchSectionOnSuccess ?? showStatus;
      const useAi = options.useAi ?? true;
      const benchmarkProjectId = options.projectId || currentProject?.project_id;
      const normalizedPayload = options.normalizedPayload || (benchmarkProjectId ? getProjectPipelineCache(benchmarkProjectId).normalization : null) || lastNormalizationPayload;
      if (!normalizedPayload || !hasNormalizedRows(normalizedPayload)) {
        if (statusEl && showStatus) {
          statusEl.textContent = "Primero debes generar una normalización con filas utilizables.";
          statusEl.classList.add("error");
        }
        return;
      }
      if (benchmarkBuildInFlight) {
        if (statusEl && showStatus) {
          statusEl.textContent = "El benchmark ya está en proceso.";
          statusEl.classList.remove("error");
        }
        return;
      }
      benchmarkBuildInFlight = true;
      activeBenchmarkProjectId = benchmarkProjectId;
      const existingBenchmarkPayload = getProjectPipelineCache(benchmarkProjectId).benchmark || null;
      const totalBenchmarkChunks = chunkItemUidsForBenchmark(normalizedPayload, getBenchmarkProjectBatchSize()).length;
      const pendingBenchmarkChunks = chunkPendingItemUidsForBenchmark(normalizedPayload, existingBenchmarkPayload, getBenchmarkProjectBatchSize());
      const completedBenchmarkBatches = Math.max(0, totalBenchmarkChunks - pendingBenchmarkChunks.length);
      const currentBenchmarkChunk = pendingBenchmarkChunks[0] || [];
      setProjectPipelineData(benchmarkProjectId, {
        benchmarkProgress: {
          status: "processing",
          currentBatch: Math.min(totalBenchmarkChunks || 1, completedBenchmarkBatches + 1),
          totalBatches: totalBenchmarkChunks,
          processedRows: Number(existingBenchmarkPayload?.summary?.processed_rows || 0),
          totalRows: getNormalizationRowCount(normalizedPayload),
          currentItemUids: currentBenchmarkChunk,
          detail: `Procesando lote ${Math.min(totalBenchmarkChunks || 1, completedBenchmarkBatches + 1)} de ${totalBenchmarkChunks || 1}.`,
        },
      });
      updateProjectProcessingMeta(benchmarkProjectId, "processing", "Buscando referencias de mercado.", "Benchmark");
      if (isCurrentProject(benchmarkProjectId)) {
        renderBenchmarkPending(normalizedPayload, `Buscando benchmark de mercado por tandas de ${getBenchmarkProjectBatchSize()} ítems.`);
      }
      if (statusEl && showStatus) {
        statusEl.textContent = "Buscando benchmark de mercado por tandas...";
        statusEl.classList.remove("error");
      }
      setProcessingState(true, "Buscando referencias de mercado para el benchmark.", "project", benchmarkProjectId);
      try {
        const response = await fetch(`/api/projects/${encodeURIComponent(benchmarkProjectId)}/benchmark/start`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            normalized_payload: normalizedPayload,
            benchmark_payload: getProjectPipelineCache(benchmarkProjectId).benchmark || null,
            budget_payload: getProjectPipelineCache(benchmarkProjectId).budget || null,
            benchmark_settings: useAi
              ? currentBenchmarkSettingsPayload()
              : { provider: "disabled", api_key: "" },
          }),
        });
        const payload = await readJsonResponse(response);
        if (!response.ok) {
          throw new Error(payload.detail || "No fue posible iniciar el benchmark.");
        }
        applyProjectRuntimeSnapshot(benchmarkProjectId, payload);
        if (isCurrentProject(benchmarkProjectId)) {
          applyProjectPipelineCache(benchmarkProjectId, { keepSection: true });
        }
          startBenchmarkStatusPolling(benchmarkProjectId, { runImmediately: true });
        if (switchSectionOnSuccess && isCurrentProject(benchmarkProjectId)) {
          switchWorkspaceSection("benchmark");
        }
        if (statusEl && showStatus) {
          statusEl.textContent = "Benchmark iniciado. El sistema irá cargando resultados por tandas.";
          statusEl.classList.remove("error");
        }
      } catch (error) {
        setProjectPipelineData(benchmarkProjectId, { benchmarkProgress: null });
        if (isCurrentProject(benchmarkProjectId)) {
          renderBenchmarkPending(normalizedPayload, error.message || "No fue posible construir el benchmark.");
        }
        if (statusEl && (showStatus || isCurrentProject(benchmarkProjectId))) {
          statusEl.textContent = error.message || "No fue posible construir el benchmark.";
          statusEl.classList.add("error");
        }
        if (showStatus && isCurrentProject(benchmarkProjectId)) {
          switchWorkspaceSection("benchmark");
        }
        updateProjectProcessingMeta(benchmarkProjectId, "ready", "Benchmark con revisión pendiente", "Benchmark");
      } finally {
        benchmarkBuildInFlight = false;
        activeBenchmarkProjectId = null;
      }
    }

      function startBenchmarkBuildInBackground(options = {}) {
        const normalizedPayload = options.normalizedPayload || lastNormalizationPayload;
        const projectId = options.projectId || currentProject?.project_id;
        const existingBenchmark = getProjectPipelineCache(projectId).benchmark;
        if (!normalizedPayload || !hasNormalizedRows(normalizedPayload) || !projectId || benchmarkBuildInFlight || isBenchmarkPayloadComplete(existingBenchmark) || benchmarkStatusPollers[projectId]) {
          return;
        }
        buildBenchmark(false, {
          switchSectionOnSuccess: false,
          useAi: true,
          projectId,
          normalizedPayload,
        }).catch(() => {});
      }

    async function exportNormalizedExcel() {
      const statusEl = document.getElementById("normalization-status");
      if (!lastNormalizationPayload && !lastBatchPayload) {
        statusEl.textContent = "Primero genera o carga una normalización.";
        statusEl.classList.add("error");
        return;
      }
      const exportName = currentRunNameValue() || currentProject?.name || "resultado_normalizado";
      const response = await fetch("/api/normalize/export/excel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          export_name: exportName,
          normalized_payload: lastNormalizationPayload,
          payload: lastBatchPayload,
          number_format: currentNumberFormatPayload(),
        }),
      });
      if (!response.ok) {
        const payload = await readJsonResponse(response);
        statusEl.textContent = payload.detail || "No fue posible exportar la normalizaciÃ³n.";
        statusEl.classList.add("error");
        return;
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${exportName}_normalizado.xlsx`;
      anchor.click();
      URL.revokeObjectURL(url);
      statusEl.textContent = "NormalizaciÃ³n exportada a Excel.";
      statusEl.classList.remove("error");
    }

    async function exportNormalizedJson() {
      const statusEl = document.getElementById("normalization-status");
      if (!lastNormalizationPayload && !lastBatchPayload) {
        statusEl.textContent = "Primero genera o carga una normalización.";
        statusEl.classList.add("error");
        return;
      }
      const exportName = currentRunNameValue() || currentProject?.name || "resultado_normalizado";
      const response = await fetch("/api/normalize/export/json", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          export_name: exportName,
          normalized_payload: lastNormalizationPayload,
          payload: lastBatchPayload,
          number_format: currentNumberFormatPayload(),
        }),
      });
      if (!response.ok) {
        const payload = await readJsonResponse(response);
        statusEl.textContent = payload.detail || "No fue posible exportar el JSON normalizado.";
        statusEl.classList.add("error");
        return;
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${exportName}_normalizado.json`;
      anchor.click();
      URL.revokeObjectURL(url);
      statusEl.textContent = "NormalizaciÃ³n exportada a JSON.";
      statusEl.classList.remove("error");
    }

    async function exportBenchmarkExcel() {
      const statusEl = document.getElementById("benchmark-status");
      if (!lastNormalizationPayload) {
        statusEl.textContent = "Primero genera la normalización.";
        statusEl.classList.add("error");
        return;
      }
      const exportName = currentRunNameValue() || currentProject?.name || "benchmark_mercado";
      const response = await fetch("/api/benchmark/export/excel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            export_name: exportName,
            normalized_payload: lastNormalizationPayload,
            benchmark_mode: "moderado",
            number_format: currentNumberFormatPayload(),
            benchmark_settings: currentBenchmarkSettingsPayload(),
          }),
        });
      if (!response.ok) {
        const payload = await readJsonResponse(response);
        statusEl.textContent = payload.detail || "No fue posible exportar el benchmark.";
        statusEl.classList.add("error");
        return;
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${exportName}_benchmark.xlsx`;
      anchor.click();
      URL.revokeObjectURL(url);
      statusEl.textContent = "Benchmark exportado a Excel.";
      statusEl.classList.remove("error");
    }

    async function exportBenchmarkJson() {
      const statusEl = document.getElementById("benchmark-status");
      if (!lastNormalizationPayload) {
        statusEl.textContent = "Primero genera la normalización.";
        statusEl.classList.add("error");
        return;
      }
      const exportName = currentRunNameValue() || currentProject?.name || "benchmark_mercado";
      const response = await fetch("/api/benchmark/export/json", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            export_name: exportName,
            normalized_payload: lastNormalizationPayload,
            benchmark_mode: "moderado",
            number_format: currentNumberFormatPayload(),
            benchmark_settings: currentBenchmarkSettingsPayload(),
          }),
        });
      if (!response.ok) {
        const payload = await readJsonResponse(response);
        statusEl.textContent = payload.detail || "No fue posible exportar el benchmark JSON.";
        statusEl.classList.add("error");
        return;
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${exportName}_benchmark.json`;
      anchor.click();
      URL.revokeObjectURL(url);
      statusEl.textContent = "Benchmark exportado a JSON.";
      statusEl.classList.remove("error");
    }

    async function exportBudgetStudyExcel() {
      const statusEl = document.getElementById("budget-study-status");
      if (!lastNormalizationPayload) {
        statusEl.textContent = "Primero genera la normalizaciÃ³n.";
        statusEl.classList.add("error");
        return;
      }
      const exportName = currentRunNameValue() || currentProject?.name || "estudio_presupuestos";
      const response = await fetch("/api/budget-study/export/excel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          export_name: exportName,
          normalized_payload: lastNormalizationPayload,
          benchmark_payload: lastBenchmarkPayload,
          budget_payload: lastBudgetStudyPayload,
          number_format: currentNumberFormatPayload(),
        }),
      });
      if (!response.ok) {
        const payload = await readJsonResponse(response);
        statusEl.textContent = payload.detail || "No fue posible exportar el estudio de presupuestos.";
        statusEl.classList.add("error");
        return;
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${exportName}_estudio_presupuestos.xlsx`;
      anchor.click();
      URL.revokeObjectURL(url);
      statusEl.textContent = "Estudio de presupuestos exportado a Excel.";
      statusEl.classList.remove("error");
    }

    async function exportBudgetStudyJson() {
      const statusEl = document.getElementById("budget-study-status");
      if (!lastNormalizationPayload) {
        statusEl.textContent = "Primero genera la normalizaciÃ³n.";
        statusEl.classList.add("error");
        return;
      }
      const exportName = currentRunNameValue() || currentProject?.name || "estudio_presupuestos";
      const response = await fetch("/api/budget-study/export/json", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          export_name: exportName,
          normalized_payload: lastNormalizationPayload,
          benchmark_payload: lastBenchmarkPayload,
          budget_payload: lastBudgetStudyPayload,
          number_format: currentNumberFormatPayload(),
        }),
      });
      if (!response.ok) {
        const payload = await readJsonResponse(response);
        statusEl.textContent = payload.detail || "No fue posible exportar el estudio de presupuestos JSON.";
        statusEl.classList.add("error");
        return;
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${exportName}_estudio_presupuestos.json`;
      anchor.click();
      URL.revokeObjectURL(url);
      statusEl.textContent = "Estudio de presupuestos exportado a JSON.";
      statusEl.classList.remove("error");
    }

    function renderWorkspace(detail) {
      const project = detail.project;
      const currentStage = normalizeWorkspaceStageKey((projectProcessingMeta[project.project_id] || {}).stage);
      const extractionProcessing = currentStage === "extraction";
      const normalizationProcessing = currentStage === "normalization";
      const benchmarkProcessing = currentStage === "benchmark";
      const budgetProcessing = currentStage === "budget";
      const savedRuns = detail.modules?.extraction?.saved_runs || [];
      const sourceFiles = getProjectSourceFiles(savedRuns);
      const sourceFilesCount = sourceFiles.length;
      const sourceFilesMarkup = sourceFiles.length
        ? `<div class="saved-grid">${sourceFiles.map((file) => `
            <article class="saved-card">
              <h3>${escapeHtml(file.name || "Archivo")}</h3>
              <div class="button-row">
                <button class="secondary" type="button" onclick="downloadSourceFile('${escapeHtml(file.file_id)}')">Descargar</button>
                <button class="secondary danger-btn" type="button" onclick="deleteSourceFile('${escapeHtml(file.file_id)}')">Borrar</button>
              </div>
            </article>
          `).join("")}</div>`
        : `<div class="empty">Todavía no hay archivos fuente visibles en este proyecto.</div>`;
      workspaceTitle.textContent = project.name;
      workspaceSubtitle.textContent = "Revisa el proyecto, sus archivos fuente y los resultados de cada etapa desde un solo lugar.";
      if (workspaceHeaderActions) {
        workspaceHeaderActions.innerHTML = `
          <button class="secondary" id="back-home-btn" type="button">Volver al inicio</button>
          <button class="secondary danger-btn" id="delete-project-btn" type="button">Eliminar proyecto</button>
        `;
      }
      workspaceMetrics.innerHTML = `
        <div class="mini-metric"><strong>Estado</strong><span>${escapeHtml(project.status || "active")}</span></div>
        <div class="mini-metric"><strong>Archivos fuente</strong><span>${escapeHtml(sourceFilesCount)}</span></div>
        <div class="mini-metric"><strong>Corridas guardadas</strong><span>${escapeHtml(savedRuns.length)}</span></div>
      `;
      if (workspaceProcessingSlot) {
        workspaceProcessingSlot.innerHTML = `
          <div id="project-processing-summary" class="project-processing-summary" aria-live="polite">
            <div class="project-processing-main">
              <span class="processing-ring" aria-hidden="true"></span>
              <div class="project-processing-copy">
                <strong data-project-processing-title>Procesando proyecto</strong>
                <small data-project-processing-detail>El sistema está actualizando los módulos del proyecto.</small>
                <span class="processing-elapsed" data-project-processing-elapsed>Tiempo: 00:00</span>
              </div>
            </div>
            <div class="project-stage-row" data-project-processing-stages></div>
          </div>
        `;
      }
      if (moduleTabs) {
        moduleTabs.hidden = true;
      }
      workspaceBody.innerHTML = `
        <div class="workspace-nav">
          ${renderWorkspaceNavButton("overview", "Archivos fuente")}
          ${renderWorkspaceNavButton("extraction", "Extracción", true)}
          ${renderWorkspaceNavButton("normalization", "Normalización", true)}
          ${renderWorkspaceNavButton("benchmark", "Benchmark", true)}
          ${renderWorkspaceNavButton("budget", "Estudio de presupuestos", true)}
          ${renderWorkspaceNavButton("saved", "Guardados")}
        </div>

        <section class="workspace-pane ${currentWorkspaceSection === "overview" ? "active" : ""}" data-workspace-pane="overview">
          <div class="saved-grid">
            <article class="action-card" style="grid-column: 1 / -1;">
              <p class="card-kicker">Archivos fuente</p>
              <h3>Lote actual del proyecto</h3>
              ${sourceFilesMarkup}
              <label>Archivos del proyecto
                <input id="project-files" type="file" accept=".xlsx,.xls,.csv,.xlsm,.xltx,.xltm,.pdf" multiple />
              </label>
              <div class="button-row">
                <button id="process-run-btn" type="button">Reprocesar proyecto</button>
                <!-- Ajuste visual: microcopy más claro para niveles de IA -->
                <button id="rerun-ai-measured-btn" class="secondary" type="button">IA Est&#225;ndar</button>
                <button id="rerun-ai-aggressive-btn" class="secondary" type="button">IA Avanzada</button>
              </div>
              <div class="status" id="run-status">${lastBatchPayload ? "Proyecto listo para reprocesar si cambias el lote o quieres más ayuda IA." : "Carga archivos para generar la primera corrida del proyecto."}</div>
            </article>
          </div>
        </section>

        <section class="workspace-pane ${currentWorkspaceSection === "extraction" ? "active" : ""}" data-workspace-pane="extraction">
          <div class="process-grid">
            <article class="action-card module-header-card">
              <div class="module-header-copy">
                <h3>Extracción</h3>
                <div class="status module-header-status" id="extraction-status">${lastBatchPayload ? "Extracción lista para revisar." : "Todavía no hay extracción cargada en este proyecto."}</div>
              </div>
              <div class="button-row">
                <button id="rerun-ai-btn" class="secondary" type="button">Pedir reproceso con IA</button>
                ${extractionProcessing ? '<button id="stop-extraction-btn" class="secondary danger-btn" type="button">Detener proceso</button>' : ""}
              </div>
            </article>
            <article class="module-frame">
              <div id="current-run-root">
                ${lastBatchPayload ? "" : '<div class="empty">Procesa un lote nuevo o abre una corrida guardada para ver aquÃ­ el resultado.</div>'}
              </div>
            </article>
          </div>
        </section>

        <section class="workspace-pane ${currentWorkspaceSection === "normalization" ? "active" : ""}" data-workspace-pane="normalization">
          <article class="action-card module-header-card">
            <div class="module-header-copy">
              <h3>Normalización</h3>
              <div class="status module-header-status" id="normalization-status">${lastNormalizationPayload ? `Normalización lista: ${escapeHtml(lastNormalizationPayload?.summary?.rows_total || 0)} filas.` : lastBatchPayload ? "Normalización pendiente desde la extracción." : "Primero procesa una extracción."}</div>
            </div>
            <div class="button-row">
              <button id="normalize-run-btn" type="button">Generar normalizaciÃ³n</button>
              <button id="download-normalization-template-btn" class="secondary" type="button">Descargar plantilla</button>
              <button id="upload-normalization-template-btn" class="secondary" type="button">Cargar plantilla completada</button>
              ${normalizationProcessing ? '<button id="stop-normalization-btn" class="secondary danger-btn" type="button">Detener proceso</button>' : ""}
              <input id="normalization-template-input" type="file" accept=".xlsx,.xlsm" hidden />
            </div>
          </article>
          <div id="normalization-root">
            ${lastNormalizationPayload ? "" : '<div class="empty">Procesa o abre una corrida de extracciÃ³n para ver aquÃ­ la tabla normalizada.</div>'}
          </div>
        </section>

        <section class="workspace-pane ${currentWorkspaceSection === "benchmark" ? "active" : ""}" data-workspace-pane="benchmark">
          <article class="action-card module-header-card">
            <div class="module-header-copy">
              <h3>Benchmark de mercado</h3>
              <div class="status module-header-status" id="benchmark-status">${lastBenchmarkPayload && isBenchmarkPayloadComplete(lastBenchmarkPayload) ? (Number(lastBenchmarkPayload?.summary?.processed_rows || lastBenchmarkPayload?.rows?.length || 0) > 0 && Number(lastBenchmarkPayload?.summary?.rows_with_cost || 0) === 0 ? `Benchmark procesado: ${escapeHtml(lastBenchmarkPayload?.summary?.processed_rows || lastBenchmarkPayload?.rows?.length || 0)} ítems evaluados, sin costos utilizables.` : `Benchmark listo: ${escapeHtml(lastBenchmarkPayload?.summary?.rows_with_cost || 0)} ítems con costo.`) : lastBenchmarkPayload && Number(lastBenchmarkPayload?.summary?.processed_rows || 0) > 0 ? `Benchmark parcial: ${escapeHtml(lastBenchmarkPayload?.summary?.processed_rows || 0)} / ${escapeHtml(lastBenchmarkPayload?.summary?.rows_total || 0)} ítems procesados.` : hasNormalizedRows(lastNormalizationPayload) && isProjectBenchmarkRunning(project.project_id) ? "Buscando benchmark de mercado..." : hasNormalizedRows(lastNormalizationPayload) ? "Benchmark pendiente desde la normalización." : "Primero genera una normalización con filas utilizables."}</div>
            </div>
            <div class="button-row">
              <button id="build-benchmark-btn" type="button">Generar benchmark</button>
              ${benchmarkProcessing ? '<button id="stop-benchmark-btn" class="secondary danger-btn" type="button">Detener proceso</button>' : ""}
            </div>
          </article>
          <div id="benchmark-root">
            ${lastBenchmarkPayload ? "" : '<div class="empty">Primero genera o carga una normalización para ver aquí el benchmark de mercado.</div>'}
          </div>
        </section>

        <section class="workspace-pane ${currentWorkspaceSection === "budget" ? "active" : ""}" data-workspace-pane="budget">
          <article class="action-card module-header-card">
            <div class="module-header-copy">
              <h3>Estudio de presupuestos</h3>
              <div class="status module-header-status" id="budget-study-status">${hasBudgetRows(lastBudgetStudyPayload) ? `Estudio listo: ${escapeHtml(lastBudgetStudyPayload?.summary?.rows_total || 0)} filas.` : hasNormalizedRows(lastNormalizationPayload) ? "Presupuesto construido desde la normalización en cuanto esté disponible." : "Primero genera una normalización con filas utilizables."}</div>
            </div>
            <div class="button-row">
              <button id="build-budget-study-btn" type="button">Generar estudio</button>
              ${budgetProcessing ? '<button id="stop-budget-btn" class="secondary danger-btn" type="button">Detener proceso</button>' : ""}
            </div>
          </article>
          <div id="budget-study-root">
            ${hasBudgetRows(lastBudgetStudyPayload) ? "" : '<div class="empty">Primero genera o carga una normalización con filas utilizables para ver aquí la tabla del estudio de presupuestos.</div>'}
          </div>
        </section>

        <section class="workspace-pane ${currentWorkspaceSection === "saved" ? "active" : ""}" data-workspace-pane="saved">
          <article class="hero-card">
            <div>
              <p class="card-kicker">Historial del proyecto</p>
              <h3 class="hero-title">Corridas guardadas</h3>
              <p class="hero-subtitle">AquÃ­ puedes reabrir resultados anteriores para compararlos sin volver a procesar los archivos.</p>
            </div>
          </article>
          <div>${renderSavedRuns(savedRuns)}</div>
        </section>
      `;
      document.getElementById("back-home-btn").addEventListener("click", () => renderWelcomeWorkspace(latestProjects, { preserveProcessing: true }));
      document.getElementById("delete-project-btn").addEventListener("click", (event) => deleteProject(event, project.project_id, project.name));
      document.getElementById("process-run-btn").addEventListener("click", () => processProjectFiles({ forceManual: false, pdfPolicy: "deterministic_focused" }));
      document.getElementById("rerun-ai-measured-btn").addEventListener("click", () => processProjectFiles({ forceManual: true, pdfPolicy: "ai_measured" }));
      document.getElementById("rerun-ai-aggressive-btn").addEventListener("click", () => processProjectFiles({ forceManual: true, pdfPolicy: "ai_aggressive" }));
      document.getElementById("rerun-ai-btn").addEventListener("click", () => processProjectFiles(true));
      document.getElementById("normalize-run-btn").addEventListener("click", () => normalizeCurrentRun(true));
      document.getElementById("download-normalization-template-btn").addEventListener("click", downloadNormalizationTemplate);
      document.getElementById("upload-normalization-template-btn").addEventListener("click", () => document.getElementById("normalization-template-input")?.click());
      document.getElementById("normalization-template-input").addEventListener("change", uploadManualNormalizationTemplate);
      document.getElementById("build-benchmark-btn").addEventListener("click", () => buildBenchmark(true));
      document.getElementById("build-budget-study-btn").addEventListener("click", () => buildBudgetStudy(true));
      document.getElementById("stop-extraction-btn")?.addEventListener("click", () => stopModuleProcess("extraction"));
      document.getElementById("stop-normalization-btn")?.addEventListener("click", () => stopModuleProcess("normalization"));
      document.getElementById("stop-benchmark-btn")?.addEventListener("click", () => stopModuleProcess("benchmark"));
      document.getElementById("stop-budget-btn")?.addEventListener("click", () => stopModuleProcess("budget"));
      if (lastBatchPayload) {
        renderCurrentRun(lastBatchPayload);
      }
      if (hasNormalizedRows(lastNormalizationPayload)) {
        renderNormalizationResult(lastNormalizationPayload);
      }
      if (lastBenchmarkPayload) {
        renderBenchmarkResult(lastBenchmarkPayload);
      } else if (hasNormalizedRows(lastNormalizationPayload)) {
        renderBenchmarkPending(
          lastNormalizationPayload,
          isProjectBenchmarkActive(project.project_id)
            ? "Buscando benchmark de mercado..."
            : "Benchmark pendiente desde la normalización."
        );
      }
      if (hasBudgetRows(lastBudgetStudyPayload)) {
        renderBudgetStudyResult(lastBudgetStudyPayload);
      }
      document.getElementById("export-budget-study-excel-btn")?.addEventListener("click", exportBudgetStudyExcel);
      document.getElementById("export-budget-study-json-btn")?.addEventListener("click", exportBudgetStudyJson);
      document.querySelectorAll("[data-open-section]").forEach((button) => {
        button.addEventListener("click", () => switchWorkspaceSection(button.dataset.openSection));
      });
      refreshWorkspaceNavigation();
      switchWorkspaceSection(currentWorkspaceSection);
      updateOverviewPane();
    }

    createProjectBtn.addEventListener("click", () => processProjectFiles({ forceManual: false, pdfPolicy: "deterministic_focused" }));
    if (quickProcessBtn) {
      quickProcessBtn.addEventListener("click", () => processProjectFiles(false));
    }
    if (generalSettingsSummary && generalSettingsCard) {
      generalSettingsSummary.addEventListener("click", (event) => {
        event.preventDefault();
        generalSettingsCard.open = !generalSettingsCard.open;
      });
    }
    saveGeneralSettingsBtn.addEventListener("click", saveGeneralSettings);
    testAiBtn.addEventListener("click", testAiConnection);
    aiProviderInput?.addEventListener("change", () => {
      applyPipelineAiProviderDefaults(aiProviderInput.value, { keepModelIfFilled: false, keepBaseUrlIfFilled: false });
      aiApiKeyInput.value = "";
      aiApiKeyInput.placeholder = "Pega aquí la API key de este proveedor";
      setAiConfigStatus(`Proveedor de extracción/normalización seleccionado: ${aiProviderInput.value}. Guarda una API key válida para usarlo.`);
    });
    benchmarkProviderInput?.addEventListener("change", () => {
      applyBenchmarkProviderDefaults(benchmarkProviderInput.value, { keepModelIfFilled: false, keepBaseUrlIfFilled: false });
      refreshBenchmarkModelOptions({ provider: benchmarkProviderInput.value }).catch(() => {});
    });
    refreshBenchmarkModelsBtn?.addEventListener("click", () => {
      refreshBenchmarkModelOptions({ provider: benchmarkProviderInput.value }).catch(() => {});
    });
    testBenchmarkAiBtn?.addEventListener("click", testBenchmarkAiConnection);
    testPdfRescueBtn?.addEventListener("click", testPdfRescueConnection);
    closeGeneralSettingsBtn.addEventListener("click", () => {
      generalSettingsCard.open = false;
    });
    const closeProjectCreatorBtn = document.getElementById("close-project-creator-btn");
    if (closeProjectCreatorBtn) {
      closeProjectCreatorBtn.addEventListener("click", () => {
        landingCreateVisible = false;
        renderWelcomeWorkspace(latestProjects, { preserveProcessing: true });
      });
    }
    window.openProjectCreator = openProjectCreator;
    window.selectProject = selectProject;
    window.deleteProject = deleteProject;
    window.toggleProjectMenu = toggleProjectMenu;
    window.openSavedRun = openSavedRun;

    installGlobalButtonFeedback();
    document.addEventListener("click", (event) => {
      if (!event.target.closest(".project-menu-wrap")) {
        closeProjectMenus();
      }
      if (generalSettingsCard?.open && !event.target.closest("#general-settings-card")) {
        generalSettingsCard.open = false;
      }
    });

    startClock();
    scheduleFxRefresh();
    loadGeneralSettings();
    loadProjects();
  </script>
</body>
</html>""").replace("__TIMEZONE_OPTIONS__", timezone_options)

