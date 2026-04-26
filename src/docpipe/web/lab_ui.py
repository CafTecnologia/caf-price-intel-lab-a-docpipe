from __future__ import annotations

from docpipe.web.user_ui import _repair_mojibake


def render_lab_page() -> str:
    return _repair_mojibake("""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Laboratorio · Document Pipeline</title>
  <style>
    :root {
      --bg: #f5f4ef;
      --panel: #fffdf8;
      --panel-soft: #f8f6ef;
      --ink: #1f2430;
      --muted: #677084;
      --line: #d8deea;
      --line-strong: #c4cce0;
      --primary: #6f6ab0;
      --primary-soft: #eeeaff;
      --success: #1f8f5f;
      --success-soft: #e8f8f0;
      --warn: #c97312;
      --warn-soft: #fff3df;
      --danger: #b54444;
      --danger-soft: #ffe8e8;
      --shadow: 0 20px 48px rgba(24, 31, 52, 0.08);
      --radius: 18px;
      --mono: "Cascadia Mono", "SFMono-Regular", Consolas, monospace;
      --sans: "Segoe UI", Tahoma, sans-serif;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: var(--sans);
      color: var(--ink);
      background:
        radial-gradient(circle at top right, rgba(111, 106, 176, 0.14), transparent 28%),
        linear-gradient(180deg, #f6f3ed 0%, #f8f9f7 100%);
    }
    button, input, select, textarea {
      font: inherit;
    }
    button {
      border: 1px solid var(--line-strong);
      border-radius: 12px;
      background: white;
      color: var(--ink);
      font-weight: 700;
      cursor: pointer;
      padding: 10px 14px;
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
      border: 2px solid rgba(70, 85, 115, 0.22);
      border-top-color: currentColor;
      animation: spin 0.7s linear infinite;
      pointer-events: none;
    }
    button.primary {
      background: var(--primary);
      color: white;
      border-color: transparent;
    }
    button.success {
      background: var(--success-soft);
      color: var(--success);
      border-color: #bee5d2;
    }
    button.warn {
      background: var(--warn-soft);
      color: #8a5000;
      border-color: #efd8ae;
    }
    button.danger {
      background: var(--danger-soft);
      color: var(--danger);
      border-color: #efc6c6;
    }
    button:disabled {
      opacity: 0.56;
      cursor: not-allowed;
    }
    input[type="text"], input[type="file"], select, textarea {
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 11px 13px;
      background: #fff;
      color: var(--ink);
    }
    textarea {
      min-height: 124px;
      resize: vertical;
      line-height: 1.5;
    }
    .shell {
      width: 100%;
      max-width: none;
      margin: 0 auto;
      padding: 18px 18px 38px;
    }
    .topbar {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 16px;
      margin-bottom: 16px;
      flex-wrap: wrap;
    }
    .eyebrow {
      font-size: 12px;
      font-weight: 800;
      color: var(--primary);
      text-transform: uppercase;
      letter-spacing: 0.16em;
      margin-bottom: 8px;
    }
    .title {
      margin: 0;
      font-size: clamp(2rem, 3vw, 3rem);
      line-height: 1.04;
    }
    .subtle {
      margin: 8px 0 0;
      color: var(--muted);
      max-width: 72ch;
      line-height: 1.55;
    }
    .top-actions {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: flex-start;
    }
    .settings-card {
      position: relative;
      min-width: min(420px, 100%);
    }
    .settings-card > summary {
      list-style: none;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      min-width: 360px;
      padding: 14px 16px;
      border: 1px solid var(--line);
      border-radius: 18px;
      background: rgba(255,255,255,0.92);
      box-shadow: var(--shadow);
      cursor: pointer;
    }
    .settings-card > summary::-webkit-details-marker { display: none; }
    .settings-summary-main {
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }
    .settings-gear {
      width: 34px;
      height: 34px;
      border-radius: 50%;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 16px;
      color: var(--primary);
      background: var(--primary-soft);
      border: 1px solid #d6cffd;
      flex: 0 0 auto;
    }
    .settings-summary-copy {
      display: grid;
      gap: 2px;
      min-width: 0;
    }
    .settings-summary-copy span {
      font-weight: 800;
      line-height: 1.2;
    }
    .settings-summary-copy small {
      color: var(--muted);
      font-size: 0.8rem;
      font-weight: 600;
      line-height: 1.35;
    }
    .settings-pill {
      white-space: nowrap;
    }
    .settings-card > .settings-overlay {
      display: none;
      position: fixed;
      inset: 0;
      z-index: 95;
      padding: 24px;
      overflow: auto;
      background: rgba(15, 23, 42, 0.22);
      backdrop-filter: blur(8px);
      align-items: flex-start;
      justify-content: center;
    }
    .settings-card[open] > .settings-overlay {
      display: flex;
    }
    .settings-modal-panel {
      width: min(980px, calc(100vw - 36px));
      max-height: min(88vh, 980px);
      overflow: auto;
      border: 1px solid var(--line);
      border-radius: 20px;
      background: color-mix(in srgb, var(--panel) 96%, white 4%);
      box-shadow: 0 28px 60px rgba(32, 41, 62, 0.18);
      padding: 18px;
      display: grid;
      gap: 14px;
    }
    .settings-modal-topbar {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
    }
    .settings-modal-note {
      color: var(--muted);
      line-height: 1.45;
      font-size: 0.92rem;
      max-width: 72ch;
    }
    .settings-close-btn {
      border: 1px solid var(--line);
      background: white;
      color: var(--muted);
      padding: 8px 12px;
      border-radius: 12px;
      font-weight: 700;
    }
    .settings-sections {
      display: grid;
      gap: 14px;
    }
    .settings-section-card {
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 16px;
      background: linear-gradient(180deg, #fffdfa 0%, #ffffff 100%);
      display: grid;
      gap: 12px;
    }
    .settings-section-card h3 {
      margin: 0;
      font-size: 1rem;
    }
    .settings-section-head {
      display: grid;
      gap: 4px;
    }
    .settings-section-head p {
      margin: 0;
      color: var(--muted);
      line-height: 1.45;
      font-size: 0.9rem;
    }
    .layout {
      display: grid;
      grid-template-columns: 360px minmax(0, 1fr);
      gap: 18px;
      align-items: start;
    }
    .layout.project-open {
      grid-template-columns: minmax(0, 1fr);
    }
    .layout.project-open .sidebar {
      display: none;
    }
    .card {
      background: color-mix(in srgb, var(--panel) 92%, white 8%);
      border: 1px solid color-mix(in srgb, var(--line) 86%, white 14%);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
    }
    .sidebar, .workspace {
      min-width: 0;
    }
    .section {
      padding: 18px;
      display: grid;
      gap: 14px;
    }
    .section-title {
      margin: 0;
      font-size: 1rem;
      font-weight: 800;
    }
    .section-copy {
      margin: 0;
      color: var(--muted);
      font-size: 0.92rem;
      line-height: 1.45;
    }
    .field-grid {
      display: grid;
      gap: 12px;
    }
    .inline-actions {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
    }
    .module-toggle-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }
    .module-toggle {
      display: flex;
      gap: 10px;
      align-items: flex-start;
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 10px 12px;
      background: #fff;
    }
    .module-toggle input[type="checkbox"] {
      width: 18px;
      height: 18px;
      margin-top: 2px;
    }
    .module-toggle strong {
      display: block;
      font-size: 0.9rem;
    }
    .module-toggle span {
      display: block;
      color: var(--muted);
      font-size: 0.82rem;
      line-height: 1.4;
    }
    .project-list {
      display: grid;
      gap: 12px;
      max-height: calc(100vh - 290px);
      overflow: auto;
      padding-right: 4px;
    }
    .config-grid-3 {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
    }
    .button-row {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
    }
    .config-status {
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 10px 12px;
      background: #fff;
      color: var(--muted);
      font-size: 0.85rem;
      line-height: 1.45;
    }
    .config-status.error {
      border-color: #efc6c6;
      background: #fff4f4;
      color: var(--danger);
    }
    .project-card {
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 14px;
      display: grid;
      gap: 10px;
      background: #fff;
    }
    .project-card.active {
      border-color: #bcb7ff;
      box-shadow: 0 0 0 4px rgba(111, 106, 176, 0.08);
    }
    .project-name {
      font-weight: 800;
      font-size: 1rem;
      line-height: 1.25;
      word-break: break-word;
    }
    .project-meta, .pill-row {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      align-items: center;
    }
    .pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 5px 10px;
      border-radius: 999px;
      background: var(--panel-soft);
      border: 1px solid var(--line);
      color: var(--muted);
      font-size: 0.78rem;
      font-weight: 700;
    }
    .spinner-dot {
      width: 12px;
      height: 12px;
      border-radius: 999px;
      border: 2px solid rgba(95, 83, 199, 0.18);
      border-top-color: #6f6ab0;
      animation: lab-spin 0.8s linear infinite;
      flex: 0 0 auto;
    }
    .spinner-dot.light {
      border-color: rgba(255,255,255,0.22);
      border-top-color: #ffffff;
    }
    @keyframes lab-spin {
      to { transform: rotate(360deg); }
    }
    .pill.good { background: var(--success-soft); color: var(--success); border-color: #bee5d2; }
    .pill.warn { background: var(--warn-soft); color: #946015; border-color: #efd8ae; }
    .pill.bad { background: var(--danger-soft); color: var(--danger); border-color: #efc6c6; }
    .workspace-header {
      padding: 20px 22px 14px;
      border-bottom: 1px solid #edf0f7;
      display: grid;
      gap: 14px;
    }
    .workspace-headline {
      display: flex;
      justify-content: space-between;
      gap: 14px;
      align-items: flex-start;
      flex-wrap: wrap;
    }
    .workspace-title {
      margin: 0;
      font-size: clamp(1.5rem, 2vw, 2.3rem);
      line-height: 1.1;
    }
    .workspace-actions {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }
    .metrics {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 12px;
    }
    .metric {
      border: 1px solid var(--line);
      border-radius: 14px;
      background: #fafbff;
      padding: 12px 14px;
      display: grid;
      gap: 4px;
    }
    .metric-label {
      color: #687086;
      font-size: 0.72rem;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.12em;
    }
    .metric-value {
      font-weight: 800;
      font-size: 1rem;
      word-break: break-word;
    }
    .processing-banner {
      border: 1px solid #dbe1f0;
      border-radius: 14px;
      background: linear-gradient(135deg, #fbfbff, #f3f6fd);
      padding: 14px 16px;
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: center;
      flex-wrap: wrap;
    }
    .processing-copy {
      display: grid;
      gap: 3px;
    }
    .processing-title {
      font-weight: 800;
      display: inline-flex;
      align-items: center;
      gap: 8px;
    }
    .processing-detail {
      color: var(--muted);
      font-size: 0.92rem;
    }
    .project-config-panel {
      position: relative;
      border: 2px solid #cfc3ff;
      border-radius: 22px;
      background:
        radial-gradient(circle at top right, rgba(111, 106, 176, 0.16), transparent 24%),
        linear-gradient(180deg, #f5f1ff 0%, #fffaf7 100%);
      padding: 22px;
      display: grid;
      gap: 18px;
      box-shadow: 0 16px 34px rgba(69, 56, 161, 0.10);
      width: min(100%, 1180px);
      justify-self: start;
    }
    .project-config-panel::before {
      content: "";
      position: absolute;
      inset: 0 auto 0 0;
      width: 8px;
      border-radius: 22px 0 0 22px;
      background: linear-gradient(180deg, #7b6bf1, #a68dff);
    }
    .project-config-header {
      display: grid;
      gap: 8px;
      padding-left: 8px;
    }
    .project-config-header h3 {
      margin: 0;
      font-size: 1.28rem;
      line-height: 1.15;
    }
    .project-config-header .section-copy {
      max-width: 82ch;
    }
    .project-config-grid {
      display: grid;
      grid-template-columns: minmax(320px, 460px) minmax(360px, 1fr);
      gap: 14px;
      align-items: start;
      justify-content: start;
    }
    .project-config-actions {
      display: grid;
      gap: 10px;
      align-content: start;
    }
    .section-subtitle {
      margin: 0;
      display: inline-flex;
      width: fit-content;
      padding: 6px 10px;
      border-radius: 999px;
      background: rgba(123, 107, 241, 0.12);
      border: 1px solid rgba(123, 107, 241, 0.18);
      font-size: 0.78rem;
      font-weight: 900;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: #5f53c7;
    }
    .mode-choice-group {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
    }
    .mode-choice {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 8px 12px;
      border-radius: 999px;
      border: 1px solid #d7ddef;
      background: #fff;
      color: var(--muted);
      font-size: 0.85rem;
      font-weight: 800;
      cursor: pointer;
    }
    .mode-choice input {
      margin: 0;
      accent-color: var(--accent);
    }
    .config-box {
      background:
        linear-gradient(180deg, rgba(255,255,255,0.96), rgba(255,255,255,0.99));
      border-color: #d7cff9;
      box-shadow: inset 0 1px 0 rgba(255,255,255,0.7);
    }
    .project-config-panel .box {
      padding: 12px 14px;
    }
    .project-config-panel textarea {
      min-height: 84px;
    }
    .project-config-panel .note-editor {
      gap: 10px;
    }
    .tabs {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      padding: 16px 22px 0;
    }
    .tab-btn {
      border-radius: 999px;
      padding: 9px 14px;
      border: 1px solid #d6dcef;
      background: #fff;
      color: #546078;
      font-weight: 800;
      display: inline-flex;
      align-items: center;
      gap: 8px;
    }
    .tab-btn.active {
      background: var(--primary-soft);
      color: var(--primary);
      border-color: #c8c0ff;
    }
    .tab-btn.off {
      opacity: 0.58;
    }
    .workspace-body {
      padding: 18px 22px 22px;
      display: grid;
      gap: 16px;
    }
    .module-shell {
      border: 1px solid #dfe5f1;
      border-radius: 18px;
      background: linear-gradient(180deg, #ffffff 0%, #fbfcff 100%);
      overflow: hidden;
      box-shadow: 0 8px 18px rgba(37, 47, 83, 0.04);
    }
    .module-header {
      padding: 16px 18px;
      border-bottom: 1px solid #eef1f7;
      background: linear-gradient(180deg, #fcfdff 0%, #f7f9fd 100%);
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: flex-start;
      flex-wrap: wrap;
    }
    .module-title {
      margin: 0;
      font-size: 1.08rem;
      font-weight: 800;
    }
    .module-copy {
      margin: 4px 0 0;
      color: var(--muted);
      font-size: 0.92rem;
      line-height: 1.45;
      max-width: 74ch;
    }
    .module-actions {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      justify-content: flex-end;
    }
    .module-actions-stack {
      display: grid;
      gap: 10px;
      justify-items: end;
    }
    @media (max-width: 1220px) {
      .project-config-panel {
        width: 100%;
      }
      .project-config-grid {
        grid-template-columns: 1fr;
      }
    }
    .module-content {
      padding: 16px 18px 18px;
      display: grid;
      gap: 16px;
    }
    .split {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(340px, 420px);
      gap: 16px;
      align-items: start;
    }
    .detail-split {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
      align-items: start;
    }
    .stack {
      display: grid;
      gap: 14px;
      min-width: 0;
    }
    .box {
      border: 1px solid var(--line);
      border-radius: 14px;
      background: #fcfcff;
      padding: 14px;
      display: grid;
      gap: 10px;
      min-width: 0;
    }
    .box h3 {
      margin: 0;
      font-size: 0.95rem;
      font-weight: 800;
    }
    .summary-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
      gap: 10px;
    }
    .file-card {
      border: 1px solid var(--line);
      border-radius: 16px;
      background: #fff;
      overflow: hidden;
    }
    .file-card > summary {
      list-style: none;
      cursor: pointer;
      padding: 14px 16px;
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: center;
      font-weight: 800;
    }
    .file-card > summary::-webkit-details-marker {
      display: none;
    }
    .file-card-body {
      padding: 0 16px 16px;
      display: grid;
      gap: 14px;
    }
    .extraction-file-body {
      padding: 0 10px 16px;
    }
    .note-editor {
      display: grid;
      gap: 10px;
    }
    .note-actions {
      display: flex;
      justify-content: flex-end;
      gap: 10px;
      flex-wrap: wrap;
    }
    .empty {
      color: var(--muted);
      border: 1px dashed #cfd6e7;
      border-radius: 14px;
      padding: 16px;
      background: #fdfdfd;
    }
    .table-shell {
      width: 100%;
      max-width: 100%;
      overflow-x: auto;
      overflow-y: auto;
      scrollbar-gutter: stable both-edges;
      overscroll-behavior-x: contain;
      border: 1px solid var(--line);
      border-radius: 14px;
      background: white;
    }
    table {
      width: max-content;
      min-width: 100%;
      border-collapse: collapse;
      table-layout: auto;
      font-size: 0.88rem;
    }
    th, td {
      padding: 10px 12px;
      border-bottom: 1px solid #edf0f7;
      border-right: 1px solid #f0f2f8;
      text-align: left;
      vertical-align: top;
      white-space: normal;
      word-break: break-word;
      overflow-wrap: anywhere;
    }
    th {
      position: sticky;
      top: 0;
      background: #f8f9ff;
      color: #677086;
      font-size: 0.75rem;
      font-weight: 900;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      z-index: 1;
    }
    .resizable-table th {
      position: sticky;
    }
    .th-inner {
      display: flex;
      align-items: stretch;
      justify-content: space-between;
      gap: 10px;
      min-height: 22px;
      width: 100%;
    }
    .th-label {
      min-width: 0;
      line-height: 1.35;
      word-break: break-word;
    }
    .resize-handle {
      width: 14px;
      flex: 0 0 14px;
      cursor: col-resize;
      position: relative;
      user-select: none;
      touch-action: none;
    }
    .resize-handle::after {
      content: "";
      position: absolute;
      top: 1px;
      bottom: 1px;
      left: 6px;
      width: 2px;
      border-radius: 999px;
      background: #c8d0e2;
    }
    .resize-handle:hover::after {
      background: var(--primary);
    }
    .resizing-cols,
    .resizing-cols * {
      cursor: col-resize !important;
      user-select: none !important;
    }
    td:last-child, th:last-child {
      border-right: none;
    }
    .entity-table {
      min-width: 1180px;
    }
    .entity-table th:nth-child(1),
    .entity-table td:nth-child(1) {
      min-width: 56px;
      width: 56px;
    }
    .entity-table th:nth-child(2),
    .entity-table td:nth-child(2) {
      min-width: 84px;
      width: 84px;
    }
    .entity-table th:nth-child(3),
    .entity-table td:nth-child(3) {
      min-width: 126px;
      width: 126px;
    }
    .entity-table th:nth-child(4),
    .entity-table td:nth-child(4) {
      min-width: 820px;
    }
    .entity-table th:nth-child(5),
    .entity-table td:nth-child(5) {
      min-width: 96px;
      width: 96px;
      text-align: right;
    }
    .entity-originals {
      display: grid;
      gap: 10px;
      min-width: 0;
    }
    .entity-original-row {
      display: grid;
      grid-template-columns: minmax(220px, 320px) minmax(0, 1fr);
      gap: 10px;
      align-items: start;
      border: 1px solid #eadfcb;
      border-radius: 999px;
      background: linear-gradient(180deg, #fffdfa 0%, #fff9f1 100%);
      padding: 10px 14px;
    }
    .entity-original-label {
      color: #584f42;
      font-size: 0.78rem;
      font-weight: 900;
      line-height: 1.35;
      letter-spacing: 0.02em;
      text-transform: uppercase;
      word-break: break-word;
    }
    .entity-original-value {
      color: var(--ink);
      font-size: 0.9rem;
      line-height: 1.45;
      white-space: pre-wrap;
      word-break: break-word;
      min-width: 0;
    }
    .entity-confidence {
      font-weight: 800;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }
    .module-content.extraction-layout {
      display: grid;
      gap: 16px;
    }
    .module-content.wide-layout {
      display: grid;
      gap: 16px;
    }
    .module-content.wide-layout > .stack:last-child {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
    }
    table[data-table-key="lab-benchmark-table"] {
      min-width: 1960px;
    }
    table[data-table-key="lab-benchmark-table"] th:nth-child(2),
    table[data-table-key="lab-benchmark-table"] td:nth-child(2) {
      min-width: 220px;
    }
    table[data-table-key="lab-benchmark-table"] th:nth-child(3),
    table[data-table-key="lab-benchmark-table"] td:nth-child(3) {
      min-width: 420px;
      max-width: 560px;
    }
    table[data-table-key="lab-benchmark-table"] th:nth-child(7),
    table[data-table-key="lab-benchmark-table"] td:nth-child(7) {
      min-width: 220px;
    }
    table[data-table-key="lab-benchmark-table"] th:nth-child(9),
    table[data-table-key="lab-benchmark-table"] td:nth-child(9) {
      min-width: 260px;
      max-width: 420px;
    }
    table[data-table-key="lab-benchmark-table"] th:nth-child(10),
    table[data-table-key="lab-benchmark-table"] td:nth-child(10) {
      min-width: 360px;
      max-width: 520px;
    }
    table[data-table-key="lab-budget-table"] {
      min-width: 1320px;
    }
    table[data-table-key="lab-budget-table"] th:nth-child(2),
    table[data-table-key="lab-budget-table"] td:nth-child(2) {
      min-width: 420px;
      max-width: 560px;
    }
    table[data-table-key="lab-budget-table"] th:nth-child(8),
    table[data-table-key="lab-budget-table"] td:nth-child(8) {
      min-width: 320px;
      max-width: 460px;
    }
    .scroll-note {
      color: var(--muted);
      font-size: 0.82rem;
    }
    .log-list {
      display: grid;
      gap: 10px;
    }
    .log-entry {
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 12px 14px;
      background: #fff;
      display: grid;
      gap: 6px;
    }
    .log-top {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
    }
    .log-module {
      font-weight: 800;
      font-size: 0.82rem;
      text-transform: uppercase;
      letter-spacing: 0.12em;
      color: #64708a;
    }
    .log-text {
      line-height: 1.5;
      word-break: break-word;
    }
    .log-meta {
      color: var(--muted);
      font-size: 0.8rem;
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }
    pre.json {
      margin: 0;
      padding: 14px;
      border-radius: 14px;
      background: #101521;
      color: #dce6ff;
      overflow: auto;
      font: 12px/1.55 var(--mono);
      max-height: 420px;
    }
    .status-line {
      position: fixed;
      right: 18px;
      bottom: 18px;
      max-width: min(560px, calc(100vw - 36px));
      z-index: 60;
      padding: 13px 16px;
      border-radius: 14px;
      border: 1px solid #d4d9e8;
      background: rgba(255,255,255,0.96);
      color: var(--ink);
      box-shadow: var(--shadow);
      display: none;
    }
    .status-line.show { display: block; }
    .status-line.error {
      border-color: #efc6c6;
      background: rgba(255, 247, 247, 0.98);
      color: var(--danger);
    }
    @media (max-width: 1180px) {
      .layout { grid-template-columns: 1fr; }
      .project-list { max-height: none; }
      .split { grid-template-columns: 1fr; }
      .detail-split { grid-template-columns: 1fr; }
      .module-content.wide-layout > .stack:last-child { grid-template-columns: 1fr; }
      .config-grid-3 { grid-template-columns: 1fr; }
      .settings-card > summary {
        min-width: 0;
        width: 100%;
      }
      .settings-card {
        width: 100%;
      }
      .entity-original-row {
        grid-template-columns: 1fr;
        border-radius: 18px;
      }
    }
  </style>
</head>
<body>
  <div class="shell">
    <header class="topbar">
      <div>
        <div class="eyebrow">Admin / Laboratorio</div>
        <h1 class="title">Flujos de laboratorio por proyecto</h1>
        <p class="subtle">Este espacio queda alineado con la app de usuario para probar archivos, reprocesos y salidas por módulo. También muestra una bitácora de lo que hizo cada etapa para poder depurar sin perder el hilo.</p>
      </div>
      <div class="top-actions">
        <button type="button" onclick="window.location.href='/'">Ir a usuario</button>
        <button type="button" onclick="window.location.href='/agent'">Ir a agente</button>
        <details class="settings-card" id="lab-settings-card">
          <summary>
            <span class="settings-summary-main">
              <span class="settings-gear">&#9881;</span>
              <span class="settings-summary-copy">
                <span>Configuración de laboratorio</span>
                <small>IA, benchmark y regional para probar flujos sin salir del laboratorio</small>
              </span>
            </span>
            <span id="lab-settings-pill" class="pill good settings-pill">Lista</span>
          </summary>
          <div class="settings-overlay" onclick="handleLabSettingsOverlay(event)">
            <div class="settings-modal-panel">
              <div class="settings-modal-topbar">
                <div class="settings-modal-note">Aquí usas las mismas opciones base de la app de usuario para probar conexiones, benchmark y formato regional sin perder el foco del proyecto que estás analizando.</div>
                <button class="settings-close-btn" type="button" onclick="closeLabSettings()">Cerrar</button>
              </div>
              <div class="settings-sections">
                <section class="settings-section-card">
                  <div class="settings-section-head">
                    <h3>Configuración IA de extracción y normalización</h3>
                    <p>Esta configuración controla solo extracción y normalización. No usa la clave de Benchmark; cada proveedor necesita su propia API key.</p>
                  </div>
                  <div class="box">
                    <div class="split">
                      <label>Proveedor
                        <select id="lab-ai-provider" onchange="handlePipelineAiProviderChange()">
                          <option value="disabled">Desactivado</option>
                          <option value="deepseek">DeepSeek</option>
                          <option value="gemini">Gemini</option>
                          <option value="openai">OpenAI</option>
                          <option value="claude">Claude</option>
                        </select>
                      </label>
                      <label>Modelo
                        <input id="lab-ai-model" type="text" value="deepseek-chat" />
                      </label>
                    </div>
                    <label>API Key
                      <input id="lab-ai-api-key" type="password" placeholder="Pega aquí la API key principal" autocomplete="off" />
                    </label>
                    <label>Base URL
                      <input id="lab-ai-base-url" type="text" value="https://api.deepseek.com" />
                    </label>
                    <div class="button-row">
                      <button type="button" onclick="testLabAiConnection()">Probar conexión IA</button>
                    </div>
                    <div id="lab-ai-config-status" class="config-status">Carga la configuración para revisar o probar la conexión IA. Puedes usar DeepSeek, Gemini, OpenAI o Claude para extracción/normalización.</div>
                  </div>
                </section>

                <section class="settings-section-card">
                  <div class="settings-section-head">
                    <h3>Rescate PDF con Docling</h3>
                    <p>Servicio opcional para PDF: si la extracción local o IA queda débil, Docling intenta devolver tablas más estructuradas para el sistema.</p>
                  </div>
                  <div class="box">
                    <div class="split">
                      <label><input id="lab-pdf-rescue-enabled" type="checkbox" /> Activar rescate PDF</label>
                      <label>URL Docling Serve
                        <input id="lab-docling-base-url" type="text" value="http://127.0.0.1:5001" />
                      </label>
                    </div>
                    <div class="split">
                      <label>API Key opcional
                        <input id="lab-docling-api-key" type="password" placeholder="Solo si Docling la exige" autocomplete="off" />
                      </label>
                      <label>Timeout segundos
                        <input id="lab-docling-timeout-seconds" type="text" value="120" />
                      </label>
                    </div>
                    <div class="split">
                      <label>OCR
                        <select id="lab-docling-ocr-mode">
                          <option value="auto">Auto</option>
                          <option value="on">Encendido</option>
                          <option value="force">Forzar OCR</option>
                          <option value="off">Apagado</option>
                        </select>
                      </label>
                      <label>Tablas
                        <select id="lab-docling-table-mode">
                          <option value="accurate">Preciso</option>
                          <option value="fast">Rápido</option>
                        </select>
                      </label>
                    </div>
                    <div class="button-row">
                      <button type="button" onclick="testLabPdfRescueConnection()">Probar Docling</button>
                    </div>
                    <div id="lab-pdf-rescue-config-status" class="config-status">Docling está desactivado. Si lo activas, solo rescata PDFs débiles.</div>
                  </div>
                </section>

                <section class="settings-section-card">
                  <div class="settings-section-head">
                    <h3>Benchmark IA</h3>
                    <p>Este bloque controla solo la búsqueda IA del benchmark. Puedes dejar DeepSeek en el resto y usar Gemini, OpenAI o Claude solo para encontrar artículos.</p>
                  </div>
                  <div class="box">
                    <div class="split">
                      <label>Proveedor
                        <select id="lab-benchmark-ai-provider">
                          <option value="gemini">Gemini + Google Search</option>
                          <option value="openai">OpenAI + Web Search</option>
                          <option value="claude">Claude + Web Search</option>
                          <option value="deepseek">DeepSeek</option>
                          <option value="disabled">Desactivado</option>
                        </select>
                      </label>
                      <label>Modelo
                        <select id="lab-benchmark-ai-model"></select>
                      </label>
                    </div>
                    <label>API Key
                      <input id="lab-benchmark-ai-api-key" type="password" placeholder="Pega la API key del proveedor de benchmark" autocomplete="off" />
                    </label>
                    <label>Base URL
                      <input id="lab-benchmark-ai-base-url" type="text" value="https://generativelanguage.googleapis.com" />
                    </label>
                    <div class="config-grid-3">
                      <label>País principal
                        <input id="lab-benchmark-country-focus" type="text" value="Colombia" />
                      </label>
                      <label>Países alternos
                        <input id="lab-benchmark-alt-countries" type="text" placeholder="USA, China" />
                      </label>
                      <label>Recargo importación (%)
                        <input id="lab-benchmark-import-markup" type="text" value="30" />
                      </label>
                      <label>Compatibilidad mínima
                        <select id="lab-benchmark-minimum-compatibility">
                          <option value="exacto">Exacto</option>
                          <option value="equivalente">Equivalente</option>
                          <option value="aproximado">Aproximado</option>
                        </select>
                      </label>
                      <label>Confianza mínima
                        <input id="lab-benchmark-confidence-threshold" type="text" value="0.55" />
                      </label>
                      <label>Lote IA
                        <input id="lab-benchmark-ai-batch-size" type="text" value="10" />
                      </label>
                    </div>
                    <div class="button-row">
                      <label><input id="lab-benchmark-allow-international" type="checkbox" /> Permitir referencias internacionales</label>
                      <label><input id="lab-benchmark-allow-marketplace" type="checkbox" checked /> Permitir marketplace</label>
                    </div>
                    <div class="button-row">
                      <button type="button" onclick="refreshLabBenchmarkModelOptions()">Actualizar modelos</button>
                      <button type="button" onclick="testLabBenchmarkAiConnection()">Probar conexión Benchmark IA</button>
                    </div>
                    <div id="lab-benchmark-config-status" class="config-status">Carga la configuración para revisar o probar Benchmark IA.</div>
                  </div>
                </section>

                <section class="settings-section-card">
                  <div class="settings-section-head">
                    <h3>Configuración regional</h3>
                    <p>Usa aquí el mismo bloque regional de usuario para probar moneda, idioma y formato numérico dentro del laboratorio.</p>
                  </div>
                  <div class="box">
                    <div class="config-grid-3">
                      <label>País
                        <input id="lab-regional-country" type="text" />
                      </label>
                      <label>Estado / departamento
                        <input id="lab-regional-state" type="text" />
                      </label>
                      <label>Ciudad
                        <input id="lab-regional-city" type="text" />
                      </label>
                      <label>Moneda
                        <input id="lab-regional-currency" type="text" />
                      </label>
                      <label>Uso horario
                        <input id="lab-regional-timezone" type="text" />
                      </label>
                      <label>Idioma
                        <select id="lab-regional-language">
                          <option value="es">Español</option>
                          <option value="en">English</option>
                        </select>
                      </label>
                    </div>
                    <div class="split">
                      <label>Separador decimal
                        <select id="lab-number-decimal-separator">
                          <option value=",">Coma (,)</option>
                          <option value=".">Punto (.)</option>
                        </select>
                      </label>
                      <label>Separador de miles
                        <select id="lab-number-thousand-separator">
                          <option value="">Sin separador</option>
                          <option value=".">Punto (.)</option>
                          <option value=",">Coma (,)</option>
                        </select>
                      </label>
                    </div>
                  </div>
                </section>
              </div>
              <div class="inline-actions">
                <button class="primary" type="button" onclick="saveLabSettings()">Guardar configuración de laboratorio</button>
              </div>
            </div>
          </div>
        </details>
      </div>
    </header>

    <div id="lab-layout" class="layout">
      <aside class="sidebar">
        <div class="card section">
          <div>
            <h2 class="section-title">Crear proyecto de laboratorio</h2>
            <p class="section-copy">Puedes crear un proyecto vacío o crear uno y cargarle archivos desde aquí para reproducir el flujo real de la app.</p>
          </div>
          <div class="field-grid">
            <input id="new-project-name" type="text" placeholder="Nombre del proyecto (opcional)" />
            <input id="new-project-files" type="file" multiple />
            <div class="box">
              <h3>Módulos activos por defecto</h3>
              <div class="section-copy">Escoge qué etapas quieres dejar habilitadas para este proyecto desde el arranque. Luego podrás cambiarlas dentro del proyecto antes de reprocesar.</div>
              <div class="module-toggle-grid">
                <label class="module-toggle"><input id="new-module-extraction" type="checkbox" checked /><span><strong>Extracción</strong>Usa archivos fuente y genera entidades.</span></label>
                <label class="module-toggle"><input id="new-module-normalization" type="checkbox" checked /><span><strong>Normalización</strong>Construye la tabla objetivo a partir de extracción o carga manual.</span></label>
                <label class="module-toggle"><input id="new-module-benchmark" type="checkbox" checked /><span><strong>Benchmark</strong>Permite lanzar benchmark sobre la normalización disponible.</span></label>
                <label class="module-toggle"><input id="new-module-budget" type="checkbox" checked /><span><strong>Presupuesto</strong>Calcula el presupuesto con los datos disponibles.</span></label>
              </div>
            </div>
          </div>
          <div class="inline-actions">
            <button class="primary" type="button" onclick="createLabProject(true)">Crear y procesar</button>
            <button type="button" onclick="createLabProject(false)">Crear vacío</button>
          </div>
        </div>

        <div class="card section">
          <div>
            <h2 class="section-title">Proyectos</h2>
            <p class="section-copy">Abre un proyecto para ver archivos, resultados y bitácora por módulo.</p>
          </div>
          <div id="project-list" class="project-list">
            <div class="empty">Cargando proyectos…</div>
          </div>
        </div>
      </aside>

      <main id="workspace-root" class="workspace card">
        <div class="section">
          <div class="empty">Abre un proyecto para comenzar a probar el flujo en laboratorio.</div>
        </div>
      </main>
    </div>
  </div>

  <div id="status-line" class="status-line"></div>

  <script>
    const layoutEl = document.getElementById("lab-layout");
    const projectListEl = document.getElementById("project-list");
    const workspaceRoot = document.getElementById("workspace-root");
    const statusLine = document.getElementById("status-line");
    const projectNameInput = document.getElementById("new-project-name");
    const projectFilesInput = document.getElementById("new-project-files");
    const DEFAULT_MODULE_SETTINGS = {
      extraction: true,
      normalization: true,
      benchmark: true,
      budget: true,
    };

    let settingsCache = null;
    let projectsCache = [];
    const LAB_VIEW_STATE_STORAGE_KEY = "docpipe_lab_view_state_v1";
    const initialLabViewState = loadLabViewState();
    let currentProjectId = initialLabViewState.projectId || "";
    let currentTab = initialLabViewState.tab || "source";
    let currentDetail = null;
    let benchmarkPollTimer = null;
    const LAB_TABLE_WIDTHS_STORAGE_KEY = "docpipe_lab_table_widths_v1";
    let labTableWidths = loadLabTableWidths();

    function loadLabViewState() {
      try {
        const raw = window.localStorage.getItem(LAB_VIEW_STATE_STORAGE_KEY);
        if (!raw) return { projectId: "", tab: "source" };
        const parsed = JSON.parse(raw);
        return {
          projectId: String(parsed?.projectId || ""),
          tab: String(parsed?.tab || "source"),
        };
      } catch (error) {
        return { projectId: "", tab: "source" };
      }
    }

    function saveLabViewState() {
      try {
        if (!currentProjectId) {
          window.localStorage.removeItem(LAB_VIEW_STATE_STORAGE_KEY);
          return;
        }
        window.localStorage.setItem(LAB_VIEW_STATE_STORAGE_KEY, JSON.stringify({
          projectId: currentProjectId,
          tab: currentTab || "source",
        }));
      } catch (error) {
        // noop
      }
    }

    function clearLabViewState() {
      try {
        window.localStorage.removeItem(LAB_VIEW_STATE_STORAGE_KEY);
      } catch (error) {
        // noop
      }
    }

    function loadLabTableWidths() {
      try {
        const raw = window.localStorage.getItem(LAB_TABLE_WIDTHS_STORAGE_KEY);
        if (!raw) return {};
        const parsed = JSON.parse(raw);
        return parsed && typeof parsed === "object" ? parsed : {};
      } catch (error) {
        return {};
      }
    }

    function saveLabTableWidths() {
      try {
        window.localStorage.setItem(LAB_TABLE_WIDTHS_STORAGE_KEY, JSON.stringify(labTableWidths || {}));
      } catch (error) {
        // ignore storage issues in lab
      }
    }

    function syncLayoutMode() {
      if (!layoutEl) return;
      layoutEl.classList.toggle("project-open", Boolean(currentDetail && currentProjectId));
    }

    function columnWidthKey(th, index) {
      return th?.dataset?.colKey || `col_${index + 1}`;
    }

    function setTableColumnWidth(table, columnIndex, widthPx) {
      Array.from(table.rows || []).forEach((row) => {
        const cell = row.cells?.[columnIndex];
        if (!cell) return;
        cell.style.width = `${widthPx}px`;
        cell.style.minWidth = `${widthPx}px`;
      });
    }

    function applyStoredTableWidths(table) {
      const tableKey = table?.dataset?.tableKey;
      if (!tableKey) return;
      const stored = labTableWidths?.[tableKey] || {};
      const headerCells = Array.from(table.tHead?.rows?.[0]?.cells || []);
      headerCells.forEach((th, index) => {
        const key = columnWidthKey(th, index);
        const width = Number(stored[key]);
        if (Number.isFinite(width) && width > 0) {
          setTableColumnWidth(table, index, width);
        }
      });
    }

    function makeTableResizable(table) {
      if (!table) return;
      if (table.dataset.resizableReady === "true") {
        applyStoredTableWidths(table);
        return;
      }
      const tableKey = table.dataset.tableKey || "table";
      const headerCells = Array.from(table.tHead?.rows?.[0]?.cells || []);
      headerCells.forEach((th, index) => {
        const label = th.textContent || `Columna ${index + 1}`;
        th.dataset.colKey = th.dataset.colKey || `col_${index + 1}`;
        th.textContent = "";
        const inner = document.createElement("div");
        inner.className = "th-inner";
        const labelSpan = document.createElement("span");
        labelSpan.className = "th-label";
        labelSpan.textContent = label;
        const handle = document.createElement("span");
        handle.className = "resize-handle";
        handle.title = "Arrastra para ajustar el ancho";
        handle.addEventListener("mousedown", (event) => {
          event.preventDefault();
          event.stopPropagation();
          const startX = event.clientX;
          const startWidth = th.getBoundingClientRect().width;
          const key = columnWidthKey(th, index);
          document.body.classList.add("resizing-cols");
          const onMove = (moveEvent) => {
            const nextWidth = Math.max(72, Math.round(startWidth + (moveEvent.clientX - startX)));
            setTableColumnWidth(table, index, nextWidth);
          };
          const onUp = (upEvent) => {
            const finalWidth = Math.max(72, Math.round(startWidth + (upEvent.clientX - startX)));
            setTableColumnWidth(table, index, finalWidth);
            if (!labTableWidths[tableKey]) labTableWidths[tableKey] = {};
            labTableWidths[tableKey][key] = finalWidth;
            saveLabTableWidths();
            document.body.classList.remove("resizing-cols");
            document.removeEventListener("mousemove", onMove);
            document.removeEventListener("mouseup", onUp);
          };
          document.addEventListener("mousemove", onMove);
          document.addEventListener("mouseup", onUp);
        });
        inner.appendChild(labelSpan);
        inner.appendChild(handle);
        th.appendChild(inner);
      });
      table.dataset.resizableReady = "true";
      applyStoredTableWidths(table);
    }

    function initResizableTables() {
      document.querySelectorAll(".resizable-table").forEach((table) => makeTableResizable(table));
    }

    function escapeHtml(value) {
      return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
    }

    function showStatus(message, isError = false) {
      statusLine.textContent = message;
      statusLine.classList.add("show");
      statusLine.classList.toggle("error", Boolean(isError));
      window.clearTimeout(showStatus._timer);
      showStatus._timer = window.setTimeout(() => {
        statusLine.classList.remove("show");
        statusLine.classList.remove("error");
      }, isError ? 6500 : 3600);
    }

    function shouldShowButtonBusyFeedback(button) {
      if (!button) return false;
      if (button.classList.contains("tab-btn")) return false;
      if (button.classList.contains("project-kebab-btn")) return false;
      if (button.classList.contains("budget-sort-btn")) return false;
      if (button.classList.contains("budget-expandable-toggle")) return false;
      if (button.classList.contains("settings-close-btn")) return false;
      if (button.classList.contains("config-close-btn")) return false;
      if (button.classList.contains("modal-close-btn")) return false;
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

    async function readJsonResponse(response) {
      const text = await response.text();
      let payload = {};
      if (text) {
        try {
          payload = JSON.parse(text);
        } catch (error) {
          payload = { detail: text };
        }
      }
      if (!response.ok) {
        throw new Error(payload.detail || payload.error || response.statusText || "Error de red");
      }
      return payload;
    }

    function formatNumber(value) {
      if (typeof value !== "number" || Number.isNaN(value)) return "—";
      return new Intl.NumberFormat("es-CO").format(value);
    }

    function renderPill(label, tone = "") {
      return `<span class="pill ${tone}">${escapeHtml(label)}</span>`;
    }

    function stageModuleKey(stage) {
      const value = String(stage || "").toLowerCase();
      if (value.includes("archivo")) return "source";
      if (value.includes("extracci")) return "extraction";
      if (value.includes("normaliz")) return "normalization";
      if (value.includes("benchmark")) return "benchmark";
      if (value.includes("presupuesto")) return "budget";
      if (value.includes("bit")) return "log";
      return "";
    }

    function renderProcessingIndicator(active = false, light = false) {
      if (!active) return "";
      return `<span class="spinner-dot ${light ? "light" : ""}" aria-hidden="true"></span>`;
    }

    function setLocalProcessing(stage, detail) {
      if (!currentDetail) return;
      if (!currentDetail.runtime) currentDetail.runtime = {};
      currentDetail.runtime.processing = {
        status: "processing",
        stage,
        detail,
        started_at: new Date().toISOString(),
      };
      renderProjectListFromRuntime(currentProjectId, currentDetail.runtime);
      renderWorkspace();
    }

    function normalizeModuleSettings(settings) {
      return {
        extraction: settings?.extraction !== false,
        normalization: settings?.normalization !== false,
        benchmark: settings?.benchmark !== false,
        budget: settings?.budget !== false,
      };
    }

    function currentModuleSettings() {
      return normalizeModuleSettings(currentDetail?.runtime?.module_settings || DEFAULT_MODULE_SETTINGS);
    }

    function createFormModuleSettings() {
      return normalizeModuleSettings({
        extraction: document.getElementById("new-module-extraction")?.checked,
        normalization: document.getElementById("new-module-normalization")?.checked,
        benchmark: document.getElementById("new-module-benchmark")?.checked,
        budget: document.getElementById("new-module-budget")?.checked,
      });
    }

    function workspaceFormModuleSettings() {
      return normalizeModuleSettings({
        extraction: document.getElementById("project-module-extraction")?.checked,
        normalization: document.getElementById("project-module-normalization")?.checked,
        benchmark: document.getElementById("project-module-benchmark")?.checked,
        budget: document.getElementById("project-module-budget")?.checked,
      });
    }

    function renderModuleToggles(prefix, settings) {
      const current = normalizeModuleSettings(settings);
      const items = [
        ["extraction", "Extracción", "Lee archivos y genera entidades."],
        ["normalization", "Normalización", "Arma la tabla objetivo del proyecto."],
        ["benchmark", "Benchmark", "Permite correr benchmark sobre la normalización."],
        ["budget", "Presupuesto", "Calcula el presupuesto con lo disponible."],
      ];
      return `
        <div class="module-toggle-grid">
          ${items.map(([key, label, copy]) => `
            <label class="module-toggle">
              <input id="${prefix}-${key}" type="checkbox" ${current[key] ? "checked" : ""} />
              <span><strong>${escapeHtml(label)}</strong>${escapeHtml(copy)}</span>
            </label>
          `).join("")}
        </div>
      `;
    }

    function setLabConfigStatus(elementId, message, isError = false) {
      const el = document.getElementById(elementId);
      if (!el) return;
      el.textContent = message;
      el.classList.toggle("error", Boolean(isError));
    }

    function setLabSettingsPill(message = "Lista", tone = "good") {
      const pill = document.getElementById("lab-settings-pill");
      if (!pill) return;
      pill.textContent = message;
      pill.className = `pill settings-pill ${tone}`.trim();
    }

    function closeLabSettings() {
      document.getElementById("lab-settings-card")?.removeAttribute("open");
    }

    function handleLabSettingsOverlay(event) {
      if (event.target?.classList?.contains("settings-overlay")) {
        closeLabSettings();
      }
    }

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        closeLabSettings();
      }
    });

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
      const modelInput = document.getElementById("lab-ai-model");
      const baseUrlInput = document.getElementById("lab-ai-base-url");
      if (modelInput && (!options.keepModelIfFilled || !modelInput.value.trim())) {
        modelInput.value = options.preferredModel || defaults.model;
      }
      if (baseUrlInput && (!options.keepBaseUrlIfFilled || !baseUrlInput.value.trim())) {
        baseUrlInput.value = options.preferredBaseUrl || defaults.base_url;
      }
      if (provider === "disabled") {
        if (modelInput) modelInput.value = "";
        if (baseUrlInput) baseUrlInput.value = "";
      }
    }

    function handlePipelineAiProviderChange() {
      const providerInput = document.getElementById("lab-ai-provider");
      const apiKeyInput = document.getElementById("lab-ai-api-key");
      const provider = providerInput?.value || "deepseek";
      applyPipelineAiProviderDefaults(provider, { keepModelIfFilled: false, keepBaseUrlIfFilled: false });
      if (apiKeyInput) {
        apiKeyInput.value = "";
        apiKeyInput.placeholder = "Pega aquí la API key de este proveedor";
      }
      setLabConfigStatus("lab-ai-config-status", `Proveedor de extracción/normalización seleccionado: ${provider}. Guarda una API key válida para usarlo.`);
    }

    function currentAiPayload() {
      const pdfRescue = currentPdfRescuePayload();
      return {
        ai_available: true,
        ai_manual: false,
        ai_auto: true,
        ai_provider: document.getElementById("lab-ai-provider")?.value || "deepseek",
        ai_api_key: document.getElementById("lab-ai-api-key")?.value || "",
        ai_model: document.getElementById("lab-ai-model")?.value || "deepseek-chat",
        ai_base_url: document.getElementById("lab-ai-base-url")?.value || "https://api.deepseek.com",
        pdf_rescue_enabled: Boolean(pdfRescue.enabled),
        pdf_rescue_provider: pdfRescue.provider,
        docling_base_url: pdfRescue.base_url,
        docling_api_key: pdfRescue.api_key,
        docling_timeout_seconds: pdfRescue.timeout_seconds,
        docling_ocr_mode: pdfRescue.ocr_mode,
        docling_table_mode: pdfRescue.table_mode,
      };
    }

    function currentPdfRescuePayload() {
      return {
        enabled: Boolean(document.getElementById("lab-pdf-rescue-enabled")?.checked),
        provider: "docling",
        base_url: document.getElementById("lab-docling-base-url")?.value || "http://127.0.0.1:5001",
        api_key: document.getElementById("lab-docling-api-key")?.value || "",
        timeout_seconds: Number(document.getElementById("lab-docling-timeout-seconds")?.value || 120),
        ocr_mode: document.getElementById("lab-docling-ocr-mode")?.value || "auto",
        table_mode: document.getElementById("lab-docling-table-mode")?.value || "accurate",
      };
    }

    function currentBenchmarkSettingsPayload() {
      const altCountries = (document.getElementById("lab-benchmark-alt-countries")?.value || "")
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);
      return {
        provider: document.getElementById("lab-benchmark-ai-provider")?.value || "gemini",
        api_key: document.getElementById("lab-benchmark-ai-api-key")?.value || "",
        model: document.getElementById("lab-benchmark-ai-model")?.value || "",
        base_url: document.getElementById("lab-benchmark-ai-base-url")?.value || "https://generativelanguage.googleapis.com",
        country_focus: document.getElementById("lab-benchmark-country-focus")?.value || "Colombia",
        alternate_countries: altCountries,
        allow_international_refs: Boolean(document.getElementById("lab-benchmark-allow-international")?.checked),
        import_markup_percent: Number(document.getElementById("lab-benchmark-import-markup")?.value || 30),
        allow_marketplace: Boolean(document.getElementById("lab-benchmark-allow-marketplace")?.checked),
        minimum_compatibility: document.getElementById("lab-benchmark-minimum-compatibility")?.value || "equivalente",
        confidence_threshold: Number(document.getElementById("lab-benchmark-confidence-threshold")?.value || 0.55),
        ai_batch_size: Number(document.getElementById("lab-benchmark-ai-batch-size")?.value || 10),
      };
    }

    function currentProjectSequence() {
      const index = projectsCache.findIndex((project) => project.project_id === currentProjectId);
      return index >= 0 ? index + 1 : 1;
    }

    function currentProjectShortCode() {
      return `P${String(currentProjectSequence()).padStart(3, "0")}`;
    }

    function resolveItemSequence(row, fallback = 1) {
      const candidates = [
        row?.numero_item,
        row?.study_index,
        row?.benchmark_index,
        row?.normalized_index,
        row?.entity_index,
        fallback,
      ];
      for (const candidate of candidates) {
        if (candidate === null || candidate === undefined || candidate === "") continue;
        const text = String(candidate).trim();
        if (!text) continue;
        if (/^\\d+$/.test(text)) return Number(text);
        const normalized = Number(text.replace(",", "."));
        if (Number.isFinite(normalized)) return Math.round(normalized);
        const match = text.match(/\\d+/);
        if (match) return Number(match[0]);
      }
      return fallback;
    }

    function formatLabShortItemId(row, fallback = 1) {
      return `${currentProjectShortCode()}-${String(resolveItemSequence(row, fallback)).padStart(3, "0")}`;
    }

    function countBenchmarkUsableSources(row) {
      if (typeof row?.sources_usable_count === "number") return row.sources_usable_count;
      return (row?.sources || []).filter((source) => Boolean(source?.usable_for_pricing)).length;
    }

    function countBenchmarkSources(row) {
      if (typeof row?.sources_count === "number") return row.sources_count;
      return (row?.sources || []).length;
    }

    function countBenchmarkDiscardedSources(row) {
      if (typeof row?.sources_discarded_count === "number") return row.sources_discarded_count;
      const total = countBenchmarkSources(row);
      const usable = countBenchmarkUsableSources(row);
      return Math.max(total - usable, 0);
    }

    function benchmarkRowStatus(row) {
      const trace = row?.trace || {};
      const aiError = String(trace.ai_validation_error || "").trim();
      const outcome = String(row?.benchmark_outcome || trace.benchmark_outcome || "").trim();
      const outcomeDetail = String(row?.benchmark_outcome_detail || trace.benchmark_outcome_detail || "").trim();
      const hasCost = typeof row?.costo_unitario_mercado === "number" && !Number.isNaN(row.costo_unitario_mercado);
      const usableSources = countBenchmarkUsableSources(row);
      const totalSources = countBenchmarkSources(row);
      if (hasCost && trace.source_rescue_used) {
        return {
          label: "Rescate del sistema",
          tone: "warn",
          detail: outcomeDetail || "La IA no entregó una fuente utilizable y el sistema rescató una referencia preliminar.",
        };
      }
      if (hasCost) {
        return {
          label: "Con costo",
          tone: "good",
          detail: outcomeDetail || "Se encontró una referencia con precio utilizable.",
        };
      }
      if (aiError) {
        const lower = aiError.toLowerCase();
        return {
          label: lower.includes("timed out") ? "Timeout IA" : "Error IA",
          tone: "bad",
          detail: aiError,
        };
      }
      if (totalSources > 0 && usableSources === 0) {
        return {
          label: "Fuentes descartadas",
          tone: "warn",
          detail: outcomeDetail || "Se hallaron fuentes, pero ninguna fue utilizable para costeo.",
        };
      }
      if (row?.search_status === "inconclusive" || outcome === "inconcluso") {
        return {
          label: "Inconcluso",
          tone: "warn",
          detail: outcomeDetail || "La evidencia encontrada no permitió cerrar un benchmark confiable.",
        };
      }
      if (row?.search_status === "not_found") {
        return {
          label: "Sin evidencia",
          tone: "bad",
          detail: outcomeDetail || "No se encontró evidencia web utilizable para este ítem.",
        };
      }
      return {
        label: "En revisión",
        tone: "warn",
        detail: outcomeDetail || row?.observaciones || "Pendiente de revisión.",
      };
    }

    function buildBenchmarkDiagnostics(benchmark) {
      const rows = benchmark?.rows || [];
      const summary = benchmark?.summary || {};
      const diagnostics = {
        rowsTotal: Number(summary.rows_total || rows.length || 0),
        rowsWithCost: Number(summary.rows_with_cost || 0),
        reviewRows: Number(summary.review_rows || 0),
        aiBatches: Number(summary.ai_batches || 0),
        aiResolvedRows: Number(summary.ai_resolved_rows || 0),
        fallbackRows: Number(summary.fallback_rows || 0),
        aiErrorRows: Number(summary.ai_error_rows || 0),
        timeoutRows: Number(summary.timeout_rows || 0),
        rowsWithUsableSources: Number(summary.rows_with_usable_sources || 0),
        rowsWithDiscardedSources: Number(summary.rows_with_discarded_sources || 0),
        rowsWithoutEvidence: Number(summary.rows_without_evidence || 0),
        rescuedRows: Number(summary.rescued_rows || 0),
        globalNotes: Array.isArray(summary.global_notes) ? summary.global_notes.filter(Boolean) : [],
      };
      if (!rows.length) return diagnostics;
      if (!summary.ai_error_rows) diagnostics.aiErrorRows = rows.filter((row) => String(row?.trace?.ai_validation_error || "").trim()).length;
      if (!summary.timeout_rows) diagnostics.timeoutRows = rows.filter((row) => String(row?.trace?.ai_validation_error || "").toLowerCase().includes("timed out")).length;
      if (!summary.rows_with_usable_sources) diagnostics.rowsWithUsableSources = rows.filter((row) => countBenchmarkUsableSources(row) > 0).length;
      if (!summary.rows_with_discarded_sources) diagnostics.rowsWithDiscardedSources = rows.filter((row) => countBenchmarkSources(row) > 0 && countBenchmarkUsableSources(row) === 0).length;
      if (!summary.rows_without_evidence) diagnostics.rowsWithoutEvidence = rows.filter((row) => countBenchmarkSources(row) === 0 && !String(row?.trace?.ai_validation_error || "").trim() && !(typeof row?.costo_unitario_mercado === "number")).length;
      if (!summary.rescued_rows) diagnostics.rescuedRows = rows.filter((row) => Boolean(row?.trace?.source_rescue_used)).length;
      return diagnostics;
    }

    function currentRegionalPayload() {
      return {
        country: document.getElementById("lab-regional-country")?.value || "",
        state: document.getElementById("lab-regional-state")?.value || "",
        city: document.getElementById("lab-regional-city")?.value || "",
        currency: document.getElementById("lab-regional-currency")?.value || "",
        timezone: document.getElementById("lab-regional-timezone")?.value || "",
        language: document.getElementById("lab-regional-language")?.value || "es",
        decimal_separator: document.getElementById("lab-number-decimal-separator")?.value || ",",
        thousand_separator: document.getElementById("lab-number-thousand-separator")?.value || ".",
      };
    }

    function applyAiSettings(settings) {
      const provider = settings.ai_provider || "deepseek";
      document.getElementById("lab-ai-provider").value = provider;
      document.getElementById("lab-ai-api-key").value = settings.ai_api_key || "";
      applyPipelineAiProviderDefaults(provider, {
        keepModelIfFilled: false,
        keepBaseUrlIfFilled: false,
        preferredModel: settings.ai_model || "",
        preferredBaseUrl: settings.ai_base_url || "",
      });
    }

    function applyBenchmarkSettings(settings) {
      document.getElementById("lab-benchmark-ai-provider").value = settings.provider || "gemini";
      document.getElementById("lab-benchmark-ai-api-key").value = settings.api_key || "";
      const benchmarkModelSelect = document.getElementById("lab-benchmark-ai-model");
      if (benchmarkModelSelect) {
        benchmarkModelSelect.dataset.preferredModel = settings.model || "";
        if (settings.model) {
          benchmarkModelSelect.innerHTML = `<option value="${escapeHtml(settings.model)}">${escapeHtml(settings.model)}</option>`;
          benchmarkModelSelect.value = settings.model;
        }
      }
      document.getElementById("lab-benchmark-ai-base-url").value = settings.base_url || "https://generativelanguage.googleapis.com";
      document.getElementById("lab-benchmark-country-focus").value = settings.country_focus || "Colombia";
      document.getElementById("lab-benchmark-alt-countries").value = Array.isArray(settings.alternate_countries) ? settings.alternate_countries.join(", ") : "";
      document.getElementById("lab-benchmark-import-markup").value = String(settings.import_markup_percent ?? 30);
      document.getElementById("lab-benchmark-minimum-compatibility").value = settings.minimum_compatibility || "equivalente";
      document.getElementById("lab-benchmark-confidence-threshold").value = String(settings.confidence_threshold ?? 0.55);
      document.getElementById("lab-benchmark-ai-batch-size").value = String(settings.ai_batch_size ?? 10);
      document.getElementById("lab-benchmark-allow-international").checked = Boolean(settings.allow_international_refs);
      document.getElementById("lab-benchmark-allow-marketplace").checked = settings.allow_marketplace !== false;
    }

    function applyPdfRescueSettings(settings) {
      document.getElementById("lab-pdf-rescue-enabled").checked = Boolean(settings.enabled);
      document.getElementById("lab-docling-base-url").value = settings.base_url || "http://127.0.0.1:5001";
      document.getElementById("lab-docling-api-key").value = settings.api_key || "";
      document.getElementById("lab-docling-timeout-seconds").value = String(settings.timeout_seconds ?? 120);
      document.getElementById("lab-docling-ocr-mode").value = settings.ocr_mode || "auto";
      document.getElementById("lab-docling-table-mode").value = settings.table_mode || "accurate";
      setLabConfigStatus(
        "lab-pdf-rescue-config-status",
        settings.enabled
          ? `Docling activo en ${settings.base_url || "http://127.0.0.1:5001"}.`
          : "Docling está desactivado. Si lo activas, solo rescata PDFs débiles."
      );
    }

    function applyRegionalSettings(settings) {
      document.getElementById("lab-regional-country").value = settings.country || "";
      document.getElementById("lab-regional-state").value = settings.state || "";
      document.getElementById("lab-regional-city").value = settings.city || "";
      document.getElementById("lab-regional-currency").value = settings.currency || "";
      document.getElementById("lab-regional-timezone").value = settings.timezone || "";
      document.getElementById("lab-regional-language").value = settings.language || "es";
      document.getElementById("lab-number-decimal-separator").value = settings.decimal_separator || ",";
      document.getElementById("lab-number-thousand-separator").value = settings.thousand_separator ?? ".";
    }

    async function refreshLabBenchmarkModelOptions() {
      const provider = document.getElementById("lab-benchmark-ai-provider")?.value || "gemini";
      const select = document.getElementById("lab-benchmark-ai-model");
      const preferredModel = select?.dataset.preferredModel || select?.value || "";
      const response = await fetch("/api/benchmark/models", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          benchmark_settings: {
            provider,
            api_key: document.getElementById("lab-benchmark-ai-api-key")?.value || "",
            base_url: document.getElementById("lab-benchmark-ai-base-url")?.value || "",
          },
        }),
      });
      const payload = await readJsonResponse(response);
      const models = Array.isArray(payload.models) ? payload.models : [];
      const fallback = preferredModel || "gemini-3-flash-preview";
      select.innerHTML = "";
      if (!models.length) {
        select.innerHTML = `<option value="${escapeHtml(fallback)}">${escapeHtml(fallback)}</option>`;
        select.value = fallback;
        select.dataset.preferredModel = select.value;
        return;
      }
      models.forEach((model) => {
        const option = document.createElement("option");
        option.value = model.id || model.name || "";
        option.textContent = model.label || model.id || model.name || "";
        select.appendChild(option);
      });
      select.value = Array.from(select.options).some((option) => option.value === preferredModel) ? preferredModel : (select.options[0]?.value || fallback);
      select.dataset.preferredModel = select.value;
    }

    function noteValue(key) {
      return (currentDetail?.runtime?.review_notes || {})[key] || "";
    }

    function renderNotesEditor(key, title, hint, extraClass = "") {
      return `
        <div class="box ${extraClass}">
          <h3>${escapeHtml(title)}</h3>
          ${hint ? `<div class="section-copy">${escapeHtml(hint)}</div>` : ""}
          <div class="note-editor">
            <textarea id="note-${key}" placeholder="Escribe aquí lo que viste, qué falló o qué te gustaría ajustar.">${escapeHtml(noteValue(key))}</textarea>
            <div class="note-actions">
              <button type="button" onclick="saveProjectNote('${key}')">Guardar nota</button>
              <button type="button" onclick="clearProjectNote('${key}')">Borrar nota</button>
              ${key === "general" ? '<button type="button" onclick="clearAllProjectNotes()">Borrar todas</button>' : ""}
            </div>
          </div>
        </div>
      `;
    }

    function renderModuleSettingsBox(settings) {
      return `
        <div class="box config-box">
          <h3>Módulos activos del proyecto</h3>
          <div class="section-copy">Activa o desactiva etapas para aislar problemas. El reproceso y las regeneraciones respetan esta configuración.</div>
          ${renderModuleToggles("project-module", settings)}
          <div class="note-actions">
            <button type="button" onclick="saveProjectModuleSettings()">Guardar módulos</button>
          </div>
        </div>
      `;
    }

    function boolLabel(value, ok = "Sí", no = "No") {
      return value ? ok : no;
    }

    function renderModeChoiceGroup(groupName, selected = "deterministic") {
      const current = ["deterministic", "standard", "advanced"].includes(selected) ? selected : "deterministic";
      const options = [
        ["deterministic", "Normal"],
        ["standard", "IA estÃ¡ndar"],
        ["advanced", "IA avanzada"],
      ];
      return `
        <div class="mode-choice-group">
          ${options.map(([value, label]) => `
            <label class="mode-choice">
              <input type="radio" name="${groupName}" value="${value}" ${current === value ? "checked" : ""} />
              <span>${escapeHtml(label)}</span>
            </label>
          `).join("")}
        </div>
      `;
    }

    function selectedModeValue(groupName) {
      return document.querySelector(`input[name="${groupName}"]:checked`)?.value || "deterministic";
    }

    function renderProjectControlPanel(settings) {
      return `
        <section class="project-config-panel">
          <div class="project-config-header">
            <div class="section-subtitle">Configuraciones generales</div>
            <h3>Controles del proyecto</h3>
            <div class="section-copy">Desde aquÃ­ puedes decidir cÃ³mo reprocesar el proyecto, quÃ© mÃ³dulos deben correr y dejar notas generales para futuras revisiones.</div>
          </div>
          <div class="project-config-grid">
            <div class="project-config-actions">
              <div class="box config-box">
                <h3>Reproceso general</h3>
                <div class="section-copy">Usa estos botones para relanzar el flujo completo del proyecto con el enfoque que necesites.</div>
                <div class="module-actions-stack">
                  <button type="button" onclick="reprocessProject(currentProjectId, 'deterministic')">Reprocesar</button>
                  <button class="success" type="button" onclick="reprocessProject(currentProjectId, 'standard')">IA estÃ¡ndar</button>
                  <button class="warn" type="button" onclick="reprocessProject(currentProjectId, 'advanced')">IA avanzada</button>
                </div>
              </div>
              ${renderModuleSettingsBox(settings)}
            </div>
            ${renderNotesEditor("general", "Notas generales del proyecto", "Este cuadro sirve para registrar observaciones globales del flujo y dejarlas guardadas en el proyecto para revisarlas despuÃ©s.", "config-box")}
          </div>
        </section>
      `;
    }

    function extractionStatusTone(status) {
      const value = String(status || "").toLowerCase();
      if (value.includes("accept") || value.includes("full") || value.includes("ready")) return "good";
      if (value.includes("partial") || value.includes("review") || value.includes("usable")) return "warn";
      if (value.includes("reject") || value.includes("error")) return "bad";
      return "";
    }

    function formatExtractionConfidence(value) {
      const numeric = Number(value);
      if (!Number.isFinite(numeric)) return "—";
      return numeric.toFixed(4);
    }

    function renderAiRuntimeNotice(aiRuntime) {
      const runtime = aiRuntime || {};
      const warnings = Array.isArray(runtime.warnings) ? runtime.warnings.filter(Boolean) : [];
      const requested = runtime.requested_provider || "—";
      const effective = runtime.provider || runtime.selected_provider || "—";
      const source = runtime.config_source || "—";
      if (!warnings.length && !runtime.available) {
        return `
          <div class="notice warn">
            <strong>IA no disponible.</strong>
            <span>Proveedor solicitado: ${escapeHtml(requested)}. Revisa la configuración antes de esperar apoyo IA.</span>
          </div>
        `;
      }
      if (!warnings.length) return "";
      return `
        <div class="notice warn">
          <strong>Advertencia IA</strong>
          <span>Solicitado: ${escapeHtml(requested)} · Usado: ${escapeHtml(effective)} · Fuente: ${escapeHtml(source)}</span>
          <div class="pill-row">${warnings.map((warning) => renderPill(warning, "warn")).join("")}</div>
        </div>
      `;
    }

    function extractionOriginalEntries(entity) {
      const original = entity?.raw_original_columns && typeof entity.raw_original_columns === "object"
        ? Object.entries(entity.raw_original_columns)
        : [];
      if (original.length) return original;
      const mapped = entity?.mapped_data && typeof entity.mapped_data === "object"
        ? Object.entries(entity.mapped_data)
        : [];
      return mapped.filter(([, value]) => value !== null && value !== undefined && String(value).trim() !== "");
    }

    function renderExtractionOriginalColumns(entity) {
      const entries = extractionOriginalEntries(entity);
      if (!entries.length) {
        return '<div class="empty">Sin columnas originales visibles para esta entidad.</div>';
      }
      return `
        <div class="entity-originals">
          ${entries.map(([label, value]) => `
            <div class="entity-original-row">
              <div class="entity-original-label">${escapeHtml(label)}</div>
              <div class="entity-original-value">${escapeHtml(value ?? "—")}</div>
            </div>
          `).join("")}
        </div>
      `;
    }

    function renderExtractionEntityTable(entities) {
      if (!entities.length) {
        return '<div class="empty">Sin entidades extraídas en este archivo.</div>';
      }
      return `
        <div class="table-shell">
          <table class="entity-table resizable-table" data-table-key="lab-extraction-entities">
            <thead>
              <tr>
                <th>#</th>
                <th>Fila</th>
                <th>Clasificación</th>
                <th>Columnas originales</th>
                <th>Confianza</th>
              </tr>
            </thead>
            <tbody>
              ${entities.map((entity) => `
                <tr>
                  <td>${escapeHtml(entity.entity_index ?? "—")}</td>
                  <td>${escapeHtml(entity.source?.row ?? entity.source?.range ?? "—")}</td>
                  <td>${renderPill(entity.classification || "sin clase", extractionStatusTone(entity.classification || ""))}</td>
                  <td>${renderExtractionOriginalColumns(entity)}</td>
                  <td><span class="entity-confidence">${escapeHtml(formatExtractionConfidence(entity.resolution_metadata?.confidence))}</span></td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      `;
    }

    function renderSheetCandidateSummary(sheets) {
      const rows = (sheets || []).map((sheet) => {
        const detected = sheet.detected_regions || [];
        const candidates = sheet.candidate_regions || [];
        const chosen = detected[0] || null;
        const discarded = candidates.filter((item) => !item.selected);
        return `
          <tr>
            <td>${escapeHtml(sheet.sheet_name || "—")}</td>
            <td>${escapeHtml(chosen?.range || "—")}</td>
            <td>${escapeHtml(chosen?.classification || "—")}</td>
            <td>${escapeHtml((chosen?.matched_fields || []).join(", ") || "—")}</td>
            <td>${discarded.length ? discarded.slice(0, 3).map((item) => `${item.range || "—"}: ${item.reason || "Descartado"}`).join(" | ") : "—"}</td>
          </tr>
        `;
      });
      if (!rows.length) {
        return '<div class="empty">No hay hojas ni candidatos registrados para este archivo.</div>';
      }
      return `
        <div class="table-shell">
          <table class="resizable-table" data-table-key="lab-extraction-sheet-candidates">
            <thead>
              <tr>
                <th>Hoja detectada</th>
                <th>Rango usado</th>
                <th>Candidato elegido</th>
                <th>Campos mapeados</th>
                <th>Razones de descarte</th>
              </tr>
            </thead>
            <tbody>
              ${rows.join("")}
            </tbody>
          </table>
        </div>
      `;
    }

    function renderExtractionFiles(results) {
      if (!results.length) {
        return '<div class="empty">La extracción todavía no tiene archivos visibles en este proyecto.</div>';
      }
      return results.map((result, index) => {
        const summary = result.processing_summary || {};
        const acceptance = result.acceptance_summary || {};
        const fileWarnings = result.global_warnings || [];
        const entities = result.extracted_entities || [];
        const fileName = result.uploaded_file_name || result.file_name || `Archivo ${index + 1}`;
        return `
          <details class="file-card" ${index === 0 ? "open" : ""}>
            <summary>
              <span>${escapeHtml(fileName)}</span>
              ${renderPill(acceptance.overall_status || "sin estado", extractionStatusTone(acceptance.overall_status || ""))}
            </summary>
            <div class="file-card-body extraction-file-body">
              <div class="summary-grid">
                <div class="metric"><strong>Entidades</strong><span>${escapeHtml(summary.entities_extracted || 0)}</span></div>
                <div class="metric"><strong>Filas estructurales</strong><span>${escapeHtml(summary.structured_rows_detected || 0)}</span></div>
                <div class="metric"><strong>Warnings</strong><span>${escapeHtml(summary.warnings_count || 0)}</span></div>
                <div class="metric"><strong>IA</strong><span>${escapeHtml(result.ai_runtime?.selected_provider || result.ai_runtime?.policy || "—")}</span></div>
              </div>
              ${renderAiRuntimeNotice(result.ai_runtime)}
              <div>
                <strong>Observaciones</strong>
                <div class="pill-row">
                  ${fileWarnings.length ? fileWarnings.map((warning) => renderPill(warning, "warn")).join("") : renderPill("Sin warnings globales", "good")}
                </div>
              </div>
              <div>
                <strong>Diagnóstico rápido por hoja</strong>
                ${renderSheetCandidateSummary(result.sheets || [])}
              </div>
              <div>
                <strong>Entidades extraídas</strong>
                ${renderExtractionEntityTable(entities)}
              </div>
            </div>
          </details>
        `;
      }).join("");
    }

    async function loadSettings() {
      const response = await fetch("/api/user-settings");
      settingsCache = await readJsonResponse(response);
      applyAiSettings(settingsCache.ai || {});
      applyBenchmarkSettings(settingsCache.benchmark || {});
      applyPdfRescueSettings(settingsCache.pdf_rescue || {});
      applyRegionalSettings(settingsCache.regional || {});
      await refreshLabBenchmarkModelOptions();
      setLabConfigStatus("lab-ai-config-status", "Configuración IA cargada.");
      setLabConfigStatus("lab-benchmark-config-status", "Configuración Benchmark IA cargada.");
      setLabConfigStatus("lab-pdf-rescue-config-status", settingsCache.pdf_rescue?.enabled ? "Configuración Docling cargada." : "Docling está desactivado.");
      setLabSettingsPill("Cargada", "good");
      return settingsCache;
    }

      function aiPayloadForMode(mode) {
        const ai = currentAiPayload();
        if (mode === "deterministic") {
          return {
            ai_available: false,
            ai_manual: false,
          ai_auto: false,
          ai_provider: "disabled",
          ai_api_key: "",
          ai_model: "",
          ai_base_url: "",
          pdf_lab_policy: "deterministic_focused",
          };
        }
        return {
          ai_available: true,
          ai_manual: true,
          ai_auto: true,
          ai_provider: ai.ai_provider || "",
          ai_api_key: ai.ai_api_key || "",
          ai_model: ai.ai_model || "",
          ai_base_url: ai.ai_base_url || "",
          pdf_lab_policy: mode === "advanced" ? "ai_aggressive" : "ai_measured",
        };
      }

    function normalizationModeForSelection(mode) {
      if (mode === "advanced") return "ai_aggressive";
      if (mode === "standard") return "ai_measured";
      return "deterministic";
    }

      function normalizationAiPayload(mode) {
        const ai = currentAiPayload();
        const enabled = mode !== "deterministic";
        return {
          normalization_mode: mode,
          ai_available: enabled ? "true" : "false",
          ai_manual: enabled ? "true" : "false",
          ai_auto: enabled ? "true" : "false",
          ai_provider: enabled ? (ai.ai_provider || "") : "disabled",
          ai_api_key: enabled ? (ai.ai_api_key || "") : "",
          ai_model: enabled ? (ai.ai_model || "") : "",
          ai_base_url: enabled ? (ai.ai_base_url || "") : "",
        };
      }

    function benchmarkSettingsPayload() {
      return { benchmark_settings: currentBenchmarkSettingsPayload() };
    }

    async function loadProjects() {
      const response = await fetch("/api/projects");
      const payload = await readJsonResponse(response);
      projectsCache = payload.projects || [];
      if (currentProjectId && !projectsCache.some((project) => project.project_id === currentProjectId)) {
        currentProjectId = "";
        currentTab = "source";
        currentDetail = null;
        clearLabViewState();
      }
      renderProjectList();
      return projectsCache;
    }

    function renderProjectList() {
      if (!projectsCache.length) {
        projectListEl.innerHTML = '<div class="empty">Todavía no hay proyectos de laboratorio.</div>';
        return;
      }
      projectListEl.innerHTML = projectsCache.map((project) => {
        const active = project.project_id === currentProjectId;
        const processing = project.runtime?.processing || {};
          const isRunning = processing.status === "processing" || Boolean(project.runtime?.running);
        const detail = processing.detail || (isRunning ? "Procesando…" : "Sin actividad");
        return `
          <article class="project-card ${active ? "active" : ""}">
            <div class="project-name">${escapeHtml(project.name || project.project_id)}</div>
            <div class="project-meta">
              ${isRunning
                ? `<span class="pill warn">${renderProcessingIndicator(true)}<span>Procesando</span></span>`
                : renderPill("Listo", "good")}
              ${renderPill((processing.stage || project.status || "activo"), isRunning ? "warn" : "")}
            </div>
            <div class="pill-row">
              ${renderPill(`Archivos ${project.source_files || 0}`)}
              ${renderPill(`Corridas ${project.saved_runs || 0}`)}
            </div>
            <div class="section-copy">${escapeHtml(detail)}</div>
            <div class="inline-actions">
              <button type="button" onclick="openProject('${project.project_id}')">Abrir</button>
              <button class="danger" type="button" onclick="removeProject('${project.project_id}')">Eliminar</button>
            </div>
          </article>
        `;
      }).join("");
    }

    async function createLabProject(withFiles) {
      try {
        const name = projectNameInput.value.trim();
        const moduleSettings = createFormModuleSettings();
        const createResponse = await fetch("/api/projects", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name }),
        });
        const created = await readJsonResponse(createResponse);
        const projectId = created.project_id;
        await savePipelineState(projectId, { module_settings: moduleSettings });
        if (withFiles && projectFilesInput.files && projectFilesInput.files.length) {
          await uploadSourceFiles(projectId, projectFilesInput.files);
          await reprocessProject(projectId, "standard", moduleSettings);
        }
        projectNameInput.value = "";
        projectFilesInput.value = "";
        await loadProjects();
        await openProject(projectId);
        const currentDetailMessage = currentDetail?.runtime?.processing?.detail || "";
        showStatus(withFiles ? (currentDetailMessage || "Proyecto creado y procesamiento iniciado.") : "Proyecto vacío creado.");
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    async function removeProject(projectId) {
      try {
        const response = await fetch(`/api/projects/${projectId}`, { method: "DELETE" });
        await readJsonResponse(response);
        if (currentProjectId === projectId) {
          currentProjectId = "";
          currentDetail = null;
          stopBenchmarkPolling();
          clearLabViewState();
          workspaceRoot.innerHTML = '<div class="section"><div class="empty">Abre un proyecto para comenzar a probar el flujo en laboratorio.</div></div>';
        }
        await loadProjects();
        showStatus("Proyecto eliminado.");
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    async function openProject(projectId, preferredTab = currentTab) {
      try {
        const response = await fetch(`/api/projects/${projectId}`);
        const detail = await readJsonResponse(response);
        currentProjectId = projectId;
        currentDetail = detail;
        currentTab = preferredTab || "source";
        saveLabViewState();
        renderProjectList();
        renderWorkspace();
        syncBenchmarkPolling();
        const detailText = detail?.runtime?.processing?.detail || `Proyecto abierto: ${detail?.project?.name || projectId}`;
        showStatus(detailText);
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    function stopBenchmarkPolling() {
      if (benchmarkPollTimer) {
        window.clearInterval(benchmarkPollTimer);
        benchmarkPollTimer = null;
      }
    }

    function syncBenchmarkPolling(force = false) {
      stopBenchmarkPolling();
      const processing = currentDetail?.runtime?.processing || {};
      const runtime = currentDetail?.runtime || {};
      const shouldPoll = force
        || processing.status === "processing"
        || Boolean(runtime.running)
        || stageModuleKey(processing.stage) === "benchmark";
      if (!currentProjectId || !shouldPoll) return;
      benchmarkPollTimer = window.setInterval(async () => {
        try {
          const response = await fetch(`/api/projects/${currentProjectId}/benchmark/status`);
          const runtime = await readJsonResponse(response);
          if (!currentDetail) return;
          currentDetail.runtime = runtime;
          renderProjectListFromRuntime(currentProjectId, runtime);
          renderWorkspace();
          if ((runtime.processing || {}).status !== "processing") {
            if (runtime?.processing?.detail) {
              showStatus(runtime.processing.detail);
            }
            stopBenchmarkPolling();
          }
        } catch (error) {
          stopBenchmarkPolling();
        }
      }, 3500);
    }

    function renderProjectListFromRuntime(projectId, runtime) {
      projectsCache = projectsCache.map((item) => item.project_id === projectId ? {
        ...item,
        runtime: {
          ...(item.runtime || {}),
          processing: runtime.processing || item.runtime?.processing,
          running: runtime.running ?? item.runtime?.running,
          benchmark_summary: runtime.summary?.benchmark_summary || item.runtime?.benchmark_summary,
          updated_at: runtime.summary?.updated_at || item.runtime?.updated_at,
        },
      } : item);
      renderProjectList();
    }

    function projectMetrics(detail) {
      const project = detail.project || {};
      const runtime = detail.runtime || {};
      const extractionSummary = (((runtime.batch_payload || {}).batch_summary || {}));
      const normalizationSummary = (((runtime.normalized_payload || {}).summary || {}));
      const benchmarkSummary = (((runtime.benchmark_payload || {}).summary || {}));
      const budgetSummary = (((runtime.budget_payload || {}).summary || {}));
      return [
        { label: "Estado", value: project.status || "active" },
        { label: "Archivos fuente", value: (project.source_files || []).length },
        { label: "Corridas guardadas", value: ((detail.modules || {}).extraction || {}).saved_runs?.length || 0 },
        { label: "Extracción", value: extractionSummary.entities_extracted ?? 0 },
        { label: "Normalización", value: normalizationSummary.rows_total ?? 0 },
        { label: "Benchmark", value: benchmarkSummary.processed_rows ?? 0 },
        { label: "Presupuesto", value: budgetSummary.rows_total ?? 0 },
      ];
    }

    function renderWorkspace() {
      if (!currentDetail) {
        syncLayoutMode();
        workspaceRoot.innerHTML = '<div class="section"><div class="empty">Abre un proyecto para comenzar a probar el flujo en laboratorio.</div></div>';
        return;
      }
      const project = currentDetail.project || {};
      const runtime = currentDetail.runtime || {};
      const processing = runtime.processing || {};
      const processingActive = processing.status === "processing" || Boolean(runtime.running);
      const moduleSettings = currentModuleSettings();
      const tabs = [
        ["source", "Archivos fuente"],
        ["extraction", "Extracción"],
        ["normalization", "Normalización"],
        ["benchmark", "Benchmark"],
        ["budget", "Presupuesto"],
        ["log", "Bitácora"],
      ];
      workspaceRoot.innerHTML = `
        <div class="workspace-header">
          <div class="workspace-headline">
            <div>
              <div class="eyebrow">Proyecto de laboratorio</div>
              <h2 class="workspace-title">${escapeHtml(project.name || project.project_id)}</h2>
              <p class="subtle">Prueba el flujo real por módulos, compara resultados y revisa la bitácora técnica del procesamiento.</p>
            </div>
            <div class="workspace-actions">
              <button type="button" onclick="closeProjectView()">Volver a proyectos</button>
              <button type="button" onclick="openProject('${project.project_id}', currentTab)">Recargar</button>
              <button class="danger" type="button" onclick="removeProject('${project.project_id}')">Eliminar</button>
            </div>
          </div>
          <div class="metrics">
            ${projectMetrics(currentDetail).map(metric => `
              <div class="metric">
                <span class="metric-label">${escapeHtml(metric.label)}</span>
                <span class="metric-value">${escapeHtml(metric.value)}</span>
              </div>
            `).join("")}
          </div>
          <div class="processing-banner">
            <div class="processing-copy">
                <div class="processing-title">${renderProcessingIndicator(processingActive, true)}<span>${escapeHtml(processing.stage || "Sin proceso activo")}</span></div>
              <div class="processing-detail">${escapeHtml(processing.detail || "Este proyecto está listo para pruebas manuales por módulo.")}</div>
            </div>
            <div class="pill-row">
                ${processingActive
                  ? `<span class="pill warn">${renderProcessingIndicator(true)}<span>Procesando</span></span>`
                  : renderPill(processing.status || "ready", "good")}
            </div>
          </div>
        </div>
        <div class="workspace-body">
          ${renderProjectControlPanel(moduleSettings)}
        </div>
        <div class="tabs">
          ${tabs.map(([key, label]) => {
            const enabled = key === "source" || key === "log" ? true : moduleSettings[key] !== false;
            const isProcessing = (processing.status === "processing" && stageModuleKey(processing.stage) === key)
              || (key === "benchmark" && Boolean(runtime.running));
            return `<button class="tab-btn ${currentTab === key ? "active" : ""} ${enabled ? "" : "off"}" type="button" onclick="switchTab('${key}')">${renderProcessingIndicator(isProcessing)}<span>${escapeHtml(label)}${enabled ? "" : " · off"}</span></button>`;
          }).join("")}
        </div>
        <div class="workspace-body">
          ${renderCurrentTab()}
        </div>
      `;
      syncLayoutMode();
      initResizableTables();
    }

    function closeProjectView() {
      currentProjectId = "";
      currentDetail = null;
      currentTab = "source";
      stopBenchmarkPolling();
      clearLabViewState();
      syncLayoutMode();
      workspaceRoot.innerHTML = '<div class="section"><div class="empty">Abre un proyecto para comenzar a probar el flujo en laboratorio.</div></div>';
    }

    function switchTab(tab) {
      currentTab = tab;
      saveLabViewState();
      renderWorkspace();
    }

    function renderCurrentTab() {
      const moduleSettings = currentModuleSettings();
      if ((currentTab === "extraction" && moduleSettings.extraction === false)
        || (currentTab === "normalization" && moduleSettings.normalization === false)
        || (currentTab === "benchmark" && moduleSettings.benchmark === false)
        || (currentTab === "budget" && moduleSettings.budget === false)) {
        return `
          <section class="module-shell">
            <div class="module-header">
              <div>
                <h3 class="module-title">Módulo desactivado</h3>
                <p class="module-copy">Esta etapa está apagada para este proyecto. Puedes volver a activarla arriba y guardar la configuración.</p>
              </div>
            </div>
            <div class="module-content">
              <div class="empty">El laboratorio no ejecutará esta etapa mientras siga desactivada.</div>
            </div>
          </section>
        `;
      }
      switch (currentTab) {
        case "source":
          return renderSourceModule();
        case "extraction":
          return renderExtractionModule();
        case "normalization":
          return renderNormalizationModule();
        case "benchmark":
          return renderBenchmarkModuleEnhanced();
        case "budget":
          return renderBudgetModule();
        case "log":
          return renderLogModule();
        default:
          return renderSourceModule();
      }
    }

    function renderSourceModule() {
      const project = currentDetail.project || {};
      const sourceFiles = project.source_files || [];
      return `
        <section class="module-shell">
          <div class="module-header">
            <div>
              <h3 class="module-title">Archivos fuente</h3>
              <p class="module-copy">Carga, reemplaza y reprocesa el proyecto usando el mismo backend que usa la app de usuario.</p>
            </div>
            <div class="module-actions">
              <button type="button" onclick="triggerSourceUpload()">Cargar archivos</button>
              <button type="button" onclick="reprocessProject(currentProjectId, 'deterministic')">Reprocesar proyecto</button>
              <button class="success" type="button" onclick="reprocessProject(currentProjectId, 'standard')">IA estandar</button>
              <button class="warn" type="button" onclick="reprocessProject(currentProjectId, 'advanced')">IA avanzada</button>
            </div>
          </div>
          <div class="module-content">
            <input id="workspace-source-upload" type="file" multiple style="display:none" onchange="handleSourceUpload(this.files)" />
            ${renderNotesEditor("source", "Notas de archivos fuente", "Usa este cuadro para anotar observaciones del documento, del lote o de la carga inicial.")}
            ${sourceFiles.length ? `
              <div class="table-shell">
                <table class="resizable-table" data-table-key="lab-source-files">
                  <thead><tr><th>Archivo</th><th>Tamaño</th><th>Guardado</th><th>Acciones</th></tr></thead>
                  <tbody>
                    ${sourceFiles.map(file => `
                      <tr>
                        <td>${escapeHtml(file.name)}</td>
                        <td>${escapeHtml(file.size_bytes || 0)}</td>
                        <td>${escapeHtml(file.saved_at || "—")}</td>
                        <td>
                          <div class="inline-actions">
                            <button type="button" onclick="downloadSourceFile('${file.file_id}')">Descargar</button>
                            <button class="danger" type="button" onclick="deleteSourceFile('${file.file_id}')">Borrar</button>
                          </div>
                        </td>
                      </tr>
                    `).join("")}
                  </tbody>
                </table>
              </div>
            ` : `<div class="empty">Este proyecto todavía no tiene archivos fuente. Puedes crearlo vacío y luego probar la carga manual en Normalización.</div>`}
          </div>
        </section>
      `;
    }

    function renderExtractionModule() {
      const runtime = currentDetail.runtime || {};
      const batch = runtime.batch_payload || null;
      if (!batch) {
        return `<section class="module-shell"><div class="module-header"><div><h3 class="module-title">Extracción</h3><p class="module-copy">Todavía no hay una corrida de extracción guardada en este proyecto.</p></div></div><div class="module-content"><div class="empty">Carga archivos y reprocesa el proyecto para ver la extracción detallada aquí.</div></div></section>`;
      }
      const results = batch.results || [];
      const entities = [];
      const logs = results.flatMap(result => (result.processing_log || []).map((entry) => ({ ...entry, file_name: result.uploaded_file_name || result.file_name || "-" })));
      return `
        <section class="module-shell">
          <div class="module-header">
            <div>
              <h3 class="module-title">Extracción</h3>
              <p class="module-copy">Aquí ves la salida cruda de extracción antes de normalizar: entidades, regiones y log técnico del pipeline.</p>
            </div>
            <div class="module-actions">
              ${renderModeChoiceGroup("lab-extraction-mode")}
              <button type="button" onclick="rerunExtractionModule()">Reejecutar extracción</button>
            </div>
          </div>
          <div class="module-content extraction-layout">
            <div class="stack">
              ${renderNotesEditor("extraction", "Notas de extracción", "Anota aquí lo que viste en extracción: artículos faltantes, filas basura, columnas mal leídas o cualquier hallazgo útil.")}
              <div class="box">
                <h3>Resumen</h3>
                <div class="pill-row">
                  ${renderPill(`Archivos ${batch.batch_summary?.files_processed || 0}`)}
                  ${renderPill(`Entidades ${batch.batch_summary?.entities_extracted || 0}`)}
                  ${renderPill(`Warnings ${batch.batch_summary?.warnings_count || 0}`, (batch.batch_summary?.warnings_count || 0) ? "warn" : "good")}
                </div>
                ${renderAiRuntimeNotice(batch.ai_runtime)}
              </div>
              <div class="box">
                <h3>Entidades extraídas</h3>
                ${entities.length ? `
                  <div class="table-shell">
                    <table class="resizable-table" data-table-key="lab-extraction-summary">
                      <thead><tr><th>#</th><th>Archivo</th><th>Hoja/Página</th><th>Descripción</th><th>Valor total</th><th>Precio unitario</th><th>Clase</th></tr></thead>
                      <tbody>
                        ${entities.slice(0, 140).map(entity => `
                          <tr>
                            <td>${escapeHtml(entity.entity_index)}</td>
                            <td>${escapeHtml(entity.source?.sheet_name || entity.source?.page_label || "—")}</td>
                            <td>${escapeHtml(entity.source?.range || "—")}</td>
                            <td>${escapeHtml(entity.mapped_data?.descripcion ?? "—")}</td>
                            <td>${escapeHtml(entity.mapped_data?.valor_total ?? "—")}</td>
                            <td>${escapeHtml(entity.mapped_data?.precio_unitario ?? "—")}</td>
                            <td>${escapeHtml(entity.classification || "—")}</td>
                          </tr>
                        `).join("")}
                      </tbody>
                    </table>
                  </div>
                ` : `${renderExtractionFiles(results)}`}
              </div>
            </div>
            <div class="split">
              <div class="box">
                <h3>Bitácora de extracción</h3>
                ${renderLogEntries(logs, "extraction")}
              </div>
              <div class="box">
                <h3>Payload crudo</h3>
                <pre class="json">${escapeHtml(JSON.stringify(batch, null, 2))}</pre>
              </div>
            </div>
          </div>
        </section>
      `;
    }

    function renderNormalizationModule() {
      const runtime = currentDetail.runtime || {};
      const normalized = runtime.normalized_payload || null;
      const normalizationAi = normalized?.summary?.ai_assist || {};
      return `
        <section class="module-shell">
          <div class="module-header">
            <div>
              <h3 class="module-title">Normalización</h3>
              <p class="module-copy">Aquí puedes revisar la tabla objetivo, descargar la plantilla y cargar una normalización manual sin romper el resto del flujo.</p>
            </div>
            <div class="module-actions">
              <button type="button" onclick="downloadNormalizationTemplate()">Descargar plantilla</button>
              <button type="button" onclick="triggerManualNormalization()">Cargar plantilla</button>
              ${renderModeChoiceGroup("lab-normalization-mode")}
              <button type="button" onclick="rerunNormalizationModule()">Reejecutar normalización</button>
            </div>
          </div>
          <div class="module-content wide-layout">
            <div class="stack">
              <input id="manual-normalization-upload" type="file" accept=".xlsx,.xlsm" style="display:none" onchange="uploadManualNormalization(this.files[0])" />
              ${renderNotesEditor("normalization", "Notas de normalización", "Deja aquí criterios, correcciones manuales o hallazgos estructurales que quieras conservar para este proyecto.")}
              ${normalized ? `
                <div class="box">
                  <h3>Resumen</h3>
                  <div class="pill-row">
                    ${renderPill(`Filas ${normalized.summary?.rows_total || 0}`)}
                    ${renderPill(`Listas ${normalized.summary?.ready_rows || 0}`, "good")}
                    ${renderPill(`Parciales ${normalized.summary?.partial_rows || 0}`, (normalized.summary?.partial_rows || 0) ? "warn" : "")}
                    ${renderPill(`IA apoyo ${normalizationAi.rows_adjusted || 0}`, (normalizationAi.rows_adjusted || 0) ? "good" : "")}
                    ${normalizationAi.requested_mode ? renderPill(`IA solicitada ${normalizationAi.requested_mode}`) : ""}
                    ${normalizationAi.executed_mode ? renderPill(`IA ejecutada ${normalizationAi.executed_mode}`) : ""}
                    ${normalized.source_mode ? renderPill(`Modo ${normalized.source_mode}`) : ""}
                  </div>
                  ${renderAiRuntimeNotice(normalized.ai_runtime)}
                </div>
                <div class="box">
                  <h3>Tabla normalizada</h3>
                  <div class="table-shell">
                    <table class="resizable-table" data-table-key="lab-normalization-table">
                      <thead><tr><th>#</th><th>ID</th><th>Descripción</th><th>Ficha técnica</th><th>UND</th><th>Cant.</th><th>Valor unit.</th><th>Valor total</th><th>Notas</th></tr></thead>
                      <tbody>
                        ${(normalized.display_rows || normalized.rows || []).slice(0, 160).map(row => `
                          <tr>
                            <td>${escapeHtml(row.normalized_index ?? "—")}</td>
                            <td>${escapeHtml(formatLabShortItemId(row, row.normalized_index || 1))}</td>
                            <td>${escapeHtml(row.nombre_descripcion ?? row.descripcion ?? "—")}</td>
                            <td>${escapeHtml(row.descripcion_detallada_ficha_tecnica ?? row.ficha_tecnica ?? "—")}</td>
                            <td>${escapeHtml(row.unidad_medida ?? row.unidad ?? "—")}</td>
                            <td>${escapeHtml(row.cantidad ?? "—")}</td>
                            <td>${escapeHtml(row.valor_unitario ?? row.precio_unitario ?? "—")}</td>
                            <td>${escapeHtml(row.valor_total ?? "—")}</td>
                            <td>${escapeHtml((row.notas || []).join(" | ") || "—")}</td>
                          </tr>
                        `).join("")}
                      </tbody>
                    </table>
                  </div>
                </div>
              ` : `<div class="empty">Todavía no hay una normalización guardada en este proyecto.</div>`}
            </div>
            <div class="stack">
              <div class="box">
                <h3>Bitácora de normalización</h3>
                ${renderNormalizationLog(normalized)}
              </div>
              <div class="box">
                <h3>Payload normalizado</h3>
                <pre class="json">${escapeHtml(JSON.stringify(normalized || {}, null, 2))}</pre>
              </div>
            </div>
          </div>
        </section>
      `;
    }

    function renderBenchmarkModule() {
      const runtime = currentDetail.runtime || {};
      const benchmark = runtime.benchmark_payload || null;
      const benchmarkSummary = benchmark?.summary || {};
      return `
        <section class="module-shell">
          <div class="module-header">
            <div>
              <h3 class="module-title">Benchmark</h3>
              <p class="module-copy">Lanza o detén benchmark con la configuración actual, y revisa lotes, auditoría IA, errores y salida parcial.</p>
            </div>
            <div class="module-actions">
              <button class="primary" type="button" onclick="startBenchmark()">Regenerar benchmark</button>
              <button class="danger" type="button" onclick="cancelBenchmark()">Parar benchmark</button>
            </div>
          </div>
          <div class="module-content wide-layout">
            <div class="stack">
              ${renderNotesEditor("benchmark", "Notas de benchmark", "Escribe aquí lo que viste en búsqueda IA, calidad de fuentes, tiempos, costo o decisiones que quieras revisar después.")}
              <div class="box">
                <h3>Resumen</h3>
                <div class="pill-row">
                  ${renderPill(`Items ${benchmarkSummary.rows_total || 0}`)}
                  ${renderPill(`Con costo ${benchmarkSummary.rows_with_cost || 0}`, "good")}
                  ${renderPill(`Revisión ${benchmarkSummary.review_rows || 0}`, (benchmarkSummary.review_rows || 0) ? "warn" : "")}
                  ${renderPill(`Lotes IA ${benchmarkSummary.ai_batches || 0}`)}
                </div>
                ${benchmarkSummary.global_notes?.length ? `<div class="section-copy">${escapeHtml(benchmarkSummary.global_notes.join(" · "))}</div>` : ""}
              </div>
              ${benchmark ? `
                <div class="box">
                  <h3>Auditoría IA del lote</h3>
                  <div class="section-copy">Aquí puedes revisar exactamente qué prompt y payload se enviaron a la IA, y la respuesta raw que devolvió cada lote.</div>
                  <div class="stack">
                    <div class="box">
                      <h4>Solicitud enviada a IA</h4>
                      ${renderBenchmarkAiRequest(benchmark)}
                    </div>
                    <div class="box">
                      <h4>Respuesta raw de IA</h4>
                      ${renderBenchmarkAiRaw(benchmark)}
                    </div>
                  </div>
                </div>
              ` : ""}
              ${benchmark ? `
                <div class="box">
                  <h3>Salida benchmark</h3>
                  <div class="table-shell">
                    <table class="resizable-table" data-table-key="lab-benchmark-table">
                      <thead><tr><th>ID</th><th>Descripción enviada</th><th>Costo mercado</th><th>Compatibilidad</th><th>Fuente</th><th>Confianza</th><th>Observaciones</th></tr></thead>
                      <tbody>
                        ${(benchmark.rows || []).slice(0, 160).map(row => `
                          <tr>
                            <td>${escapeHtml(formatLabShortItemId(row, row.benchmark_index || row.normalized_index || 1))}</td>
                            <td>${escapeHtml(row.search_description || row.descripcion || "—")}</td>
                            <td>${escapeHtml(row.costo_unitario_mercado ?? row.costo_mercado ?? "—")}</td>
                            <td>${escapeHtml(row.compatibility_level || "—")}</td>
                            <td>${escapeHtml(row.source_summary || "—")}</td>
                            <td>${escapeHtml(row.confidence ?? "—")}</td>
                            <td>${escapeHtml(row.observaciones || "—")}</td>
                          </tr>
                        `).join("")}
                      </tbody>
                    </table>
                  </div>
                </div>
              ` : `<div class="empty">Todavía no hay benchmark generado en este proyecto.</div>`}
            </div>
            <div class="stack">
              <div class="box">
                <h3>Bitácora de benchmark</h3>
                ${renderBenchmarkLog(benchmark)}
              </div>
              <div class="box">
                <h3>Respuesta raw de IA</h3>
                ${renderBenchmarkAiRaw(benchmark)}
              </div>
              <div class="box">
                <h3>Solicitud enviada a IA</h3>
                ${renderBenchmarkAiRequest(benchmark)}
              </div>
              <div class="box">
                <h3>Respuesta raw de IA</h3>
                ${renderBenchmarkAiRaw(benchmark)}
              </div>
              <div class="box">
                <h3>Payload benchmark</h3>
                <pre class="json">${escapeHtml(JSON.stringify(benchmark || {}, null, 2))}</pre>
              </div>
            </div>
          </div>
        </section>
      `;
    }

    function renderBenchmarkModuleEnhanced() {
      const runtime = currentDetail.runtime || {};
      const benchmark = runtime.benchmark_payload || null;
      const benchmarkSummary = benchmark?.summary || {};
      const diagnostics = buildBenchmarkDiagnostics(benchmark);
      return `
        <section class="module-shell">
          <div class="module-header">
            <div>
              <h3 class="module-title">Benchmark</h3>
              <p class="module-copy">Lanza o detén benchmark con la configuración actual, y revisa lotes, auditoría IA, errores y salida parcial.</p>
            </div>
            <div class="module-actions">
              <button class="primary" type="button" onclick="startBenchmark()">Regenerar benchmark</button>
              <button class="danger" type="button" onclick="cancelBenchmark()">Parar benchmark</button>
            </div>
          </div>
          <div class="module-content wide-layout">
            <div class="stack">
              ${renderNotesEditor("benchmark", "Notas de benchmark", "Escribe aquí lo que viste en búsqueda IA, calidad de fuentes, tiempos, costo o decisiones que quieras revisar después.")}
              <div class="box">
                <h3>Resumen</h3>
                <div class="pill-row">
                  ${renderPill(`Items ${benchmarkSummary.rows_total || 0}`)}
                  ${renderPill(`Con costo ${benchmarkSummary.rows_with_cost || 0}`, "good")}
                  ${renderPill(`Revisión ${benchmarkSummary.review_rows || 0}`, (benchmarkSummary.review_rows || 0) ? "warn" : "")}
                  ${renderPill(`Lotes IA ${benchmarkSummary.ai_batches || 0}`)}
                  ${renderPill(`Timeout IA ${diagnostics.timeoutRows || 0}`, diagnostics.timeoutRows ? "bad" : "")}
                  ${renderPill(`Fuentes útiles ${diagnostics.rowsWithUsableSources || 0}`, diagnostics.rowsWithUsableSources ? "good" : "")}
                  ${renderPill(`Fuentes descartadas ${diagnostics.rowsWithDiscardedSources || 0}`, diagnostics.rowsWithDiscardedSources ? "warn" : "")}
                  ${renderPill(`Rescates ${diagnostics.rescuedRows || 0}`, diagnostics.rescuedRows ? "warn" : "")}
                </div>
                <div class="pill-row">
                  ${renderPill(`IA resolvió ${diagnostics.aiResolvedRows || 0}`)}
                  ${renderPill(`Fallback ${diagnostics.fallbackRows || 0}`)}
                  ${renderPill(`Errores IA ${diagnostics.aiErrorRows || 0}`, diagnostics.aiErrorRows ? "bad" : "")}
                  ${renderPill(`Sin evidencia ${diagnostics.rowsWithoutEvidence || 0}`, diagnostics.rowsWithoutEvidence ? "warn" : "")}
                </div>
                ${diagnostics.globalNotes?.length ? `<div class="section-copy">${escapeHtml(diagnostics.globalNotes.join(" · "))}</div>` : ""}
              </div>
              <div class="box">
                <h3>Diagnóstico global</h3>
                <div class="log-list">
                  <div class="log-entry">
                    <div class="log-top">
                      <span class="log-module">benchmark</span>
                      <span class="pill ${diagnostics.rowsWithCost ? "good" : diagnostics.timeoutRows ? "bad" : "warn"}">${diagnostics.rowsWithCost ? "con resultado" : "sin cierre útil"}</span>
                    </div>
                    <div class="log-text">${escapeHtml(`El benchmark procesó ${diagnostics.rowsTotal} ítems. ${diagnostics.rowsWithCost} cerraron con costo útil, ${diagnostics.rowsWithDiscardedSources} tuvieron fuentes descartadas, ${diagnostics.rowsWithoutEvidence} quedaron sin evidencia y ${diagnostics.timeoutRows} sufrieron timeout de IA.`)}</div>
                  </div>
                </div>
              </div>
              ${benchmark ? `
                <div class="box">
                  <h3>Salida benchmark</h3>
                  <div class="table-shell">
                    <table class="resizable-table" data-table-key="lab-benchmark-table">
                      <thead><tr><th>ID</th><th>Estado real</th><th>Descripción enviada</th><th>Search status</th><th>Compatibilidad</th><th>Fuentes</th><th>Fuente / resumen</th><th>Costo mercado</th><th>Error IA</th><th>Qué pasó</th></tr></thead>
                      <tbody>
                        ${(benchmark.rows || []).slice(0, 160).map(row => {
                          const status = benchmarkRowStatus(row);
                          const aiError = String(row?.trace?.ai_validation_error || "").trim();
                          const sourceCount = countBenchmarkSources(row);
                          const usableCount = countBenchmarkUsableSources(row);
                          const discardedCount = countBenchmarkDiscardedSources(row);
                          return `
                          <tr>
                            <td>${escapeHtml(formatLabShortItemId(row, row.benchmark_index || row.normalized_index || 1))}</td>
                            <td><span class="pill ${status.tone}">${escapeHtml(status.label)}</span></td>
                            <td>${escapeHtml(row.search_description || row.descripcion || "â€”")}</td>
                            <td>${escapeHtml(row.search_status || "â€”")}</td>
                            <td>${escapeHtml(row.compatibility_level || "â€”")}</td>
                            <td>${escapeHtml(`${usableCount} útiles / ${discardedCount} descartadas / ${sourceCount} total`)}</td>
                            <td>${escapeHtml(row.source_summary || "â€”")}</td>
                            <td>${escapeHtml(typeof row.costo_unitario_mercado === "number" ? formatNumber(row.costo_unitario_mercado) : "â€”")}</td>
                            <td>${escapeHtml(aiError || "â€”")}</td>
                            <td>${escapeHtml([status.detail, row.observaciones, (row.alerts || []).join(" | "), (row.risks || []).join(" | ")].filter(Boolean).join(" | ") || "â€”")}</td>
                          </tr>
                        `; }).join("")}
                      </tbody>
                    </table>
                  </div>
                </div>
              ` : `<div class="empty">Todavía no hay benchmark generado en este proyecto.</div>`}
            </div>
            <div class="stack">
              <div class="box">
                <h3>Bitácora de benchmark</h3>
                ${renderBenchmarkLogEnhanced(benchmark)}
              </div>
              <div class="box">
                <h3>Solicitud enviada a IA</h3>
                ${renderBenchmarkAiRequest(benchmark)}
              </div>
              <div class="box">
                <h3>Respuesta raw de IA</h3>
                ${renderBenchmarkAiRaw(benchmark)}
              </div>
              <div class="box">
                <h3>Payload benchmark</h3>
                <pre class="json">${escapeHtml(JSON.stringify(benchmark || {}, null, 2))}</pre>
              </div>
            </div>
          </div>
        </section>
      `;
    }

    function renderBudgetModule() {
      const runtime = currentDetail.runtime || {};
      const budget = runtime.budget_payload || null;
      const summary = budget?.summary || {};
      return `
        <section class="module-shell">
          <div class="module-header">
            <div>
              <h3 class="module-title">Presupuesto</h3>
              <p class="module-copy">Se alimenta de normalización y benchmark. Aquí puedes revisar cálculos, notas globales y totales mientras pruebas el flujo.</p>
            </div>
            <div class="module-actions">
              <button type="button" onclick="regenerateBudget()">Regenerar presupuesto</button>
            </div>
          </div>
          <div class="module-content wide-layout">
            <div class="stack">
              ${renderNotesEditor("budget", "Notas de presupuesto", "Úsalo para anotar cálculos, reglas comerciales, columnas o incoherencias que veas en el estudio.")}
              ${budget ? `
                <div class="box">
                  <h3>Resumen</h3>
                  <div class="pill-row">
                    ${renderPill(`Filas ${summary.rows_total || 0}`)}
                    ${renderPill(`Con ref ${summary.rows_with_reference || 0}`)}
                    ${renderPill(`Con costo ${summary.rows_with_market_cost || 0}`, "good")}
                    ${renderPill(`Revisión ${summary.review_rows || 0}`, (summary.review_rows || 0) ? "warn" : "")}
                  </div>
                  <div class="pill-row">
                    ${renderPill(`Total ref ${formatNumber(summary.total_reference || 0)}`)}
                    ${renderPill(`Total costo ${formatNumber(summary.total_cost || 0)}`)}
                    ${renderPill(`Total oferta ${formatNumber(summary.total_offer || 0)}`)}
                  </div>
                </div>
                <div class="box">
                  <h3>Tabla presupuesto</h3>
                  <div class="table-shell">
                    <table class="resizable-table" data-table-key="lab-budget-table">
                      <thead><tr><th>#</th><th>Descripción</th><th>Costo unit</th><th>Precio referencia</th><th>Rentabilidad</th><th>Oferta unit</th><th>Oferta total</th><th>Notas</th></tr></thead>
                      <tbody>
                        ${(budget.display_rows || budget.rows || []).slice(0, 160).map(row => `
                          <tr>
                            <td>${escapeHtml(row.study_index ?? "—")}</td>
                            <td>${escapeHtml(row.descripcion_bien_servicio || row.descripcion || "—")}</td>
                            <td>${escapeHtml(row.costo_unit ?? "—")}</td>
                            <td>${escapeHtml(row.precio_referencia ?? "—")}</td>
                            <td>${escapeHtml(row.rentabilidad_maxima_teorica_pct ?? row.maximo_subir_pct ?? "—")}</td>
                            <td>${escapeHtml(row.precio_oferta_unit ?? "—")}</td>
                            <td>${escapeHtml(row.precio_oferta_total ?? "—")}</td>
                            <td>${escapeHtml((row.notas || []).join(" | ") || "—")}</td>
                          </tr>
                        `).join("")}
                      </tbody>
                    </table>
                  </div>
                </div>
              ` : `<div class="empty">Todavía no hay un presupuesto generado para este proyecto.</div>`}
            </div>
            <div class="stack">
              <div class="box">
                <h3>Bitácora de presupuesto</h3>
                ${renderBudgetLog(budget)}
              </div>
              <div class="box">
                <h3>Payload presupuesto</h3>
                <pre class="json">${escapeHtml(JSON.stringify(budget || {}, null, 2))}</pre>
              </div>
            </div>
          </div>
        </section>
      `;
    }

    function renderLogModule() {
      const logs = buildLabBitacora(currentDetail);
      return `
        <section class="module-shell">
          <div class="module-header">
            <div>
              <h3 class="module-title">Bitácora completa</h3>
              <p class="module-copy">Secuencia de lo que fue pasando en cada módulo con los datos que ya guarda el backend del proyecto.</p>
            </div>
          </div>
          <div class="module-content">
            ${renderLogEntries(logs, "all")}
          </div>
        </section>
      `;
    }

    function renderLogEntries(entries, scope) {
      const filtered = scope === "all" ? entries : entries.filter((entry) => entry.module === scope);
      if (!filtered.length) {
        return '<div class="empty">No hay eventos registrados para este módulo todavía.</div>';
      }
      return `<div class="log-list">${filtered.map((entry) => `
        <div class="log-entry">
          <div class="log-top">
            <span class="log-module">${escapeHtml(entry.module || "módulo")}</span>
            <span class="pill ${entry.level === "error" ? "bad" : entry.level === "warning" ? "warn" : "good"}">${escapeHtml(entry.level || "info")}</span>
          </div>
          <div class="log-text">${escapeHtml(entry.message || "—")}</div>
          <div class="log-meta">
            ${entry.stage ? `<span>Etapa: ${escapeHtml(entry.stage)}</span>` : ""}
            ${entry.file_name ? `<span>Archivo: ${escapeHtml(entry.file_name)}</span>` : ""}
            ${entry.context ? `<span>Detalle: ${escapeHtml(entry.context)}</span>` : ""}
          </div>
        </div>
      `).join("")}</div>`;
    }

    function renderNormalizationLog(normalized) {
      if (!normalized) return '<div class="empty">Sin normalización para registrar.</div>';
      const entries = [];
      entries.push({
        module: "normalization",
        level: "info",
        message: `Se generó una normalización con ${normalized.summary?.rows_total || 0} filas.`,
        stage: normalized.source_mode || "pipeline",
      });
      (normalized.summary?.declared_totals || []).forEach((item) => {
        entries.push({
          module: "normalization",
          level: "info",
          message: `Total declarado detectado: ${item.amount || "—"}.`,
          context: `Página/hoja ${item.page_number || "—"}`,
        });
      });
      (normalized.rows || []).slice(0, 18).forEach((row) => {
        if ((row.notas || []).length) {
          entries.push({
            module: "normalization",
            level: row.ready_for_budget ? "info" : "warning",
            message: `${formatLabShortItemId(row, row.normalized_index || 1)} · ${(row.nombre_descripcion || row.descripcion || "Fila")} · ${(row.notas || []).join(" | ")}`,
          });
        }
      });
      return renderLogEntries(entries, "normalization");
    }

    function renderBenchmarkLog(benchmark) {
      if (!benchmark) return '<div class="empty">Sin benchmark para registrar.</div>';
      const entries = [];
      entries.push({
        module: "benchmark",
        level: "info",
        message: `Benchmark en modo ${benchmark.benchmark_mode || "moderado"} con ${benchmark.summary?.rows_total || 0} ítems.`,
        stage: benchmark.summary?.search_provider || "sin proveedor",
      });
      (benchmark.batch_runs || []).forEach((run) => {
        entries.push({
          module: "benchmark",
          level: run.status === "resolved" ? "info" : run.status === "disabled" ? "warning" : "warning",
          message: `Lote ${run.batch_index || "—"} · ${run.item_count || 0} ítems · ${run.status || "—"}.`,
          context: `${run.provider || "sin proveedor"} / queries ${(run.query_count ?? 0)}`,
        });
      });
      (benchmark.summary?.global_notes || []).forEach((note) => {
        entries.push({ module: "benchmark", level: "info", message: note });
      });
      (benchmark.rows || []).slice(0, 20).forEach((row) => {
        if (row.needs_human_review || !row.costo_unitario_mercado) {
          entries.push({
            module: "benchmark",
            level: "warning",
            message: `${formatLabShortItemId(row, row.benchmark_index || row.normalized_index || 1)} · ${(row.descripcion || "Ítem")} · ${row.observaciones || "Pendiente de revisión."}`,
            context: row.source_summary || row.compatibility_level || "",
          });
        }
      });
      return renderLogEntries(entries, "benchmark");
    }

    function renderBenchmarkLogEnhanced(benchmark) {
      if (!benchmark) return '<div class="empty">Sin benchmark para registrar.</div>';
      const entries = [];
      const diagnostics = buildBenchmarkDiagnostics(benchmark);
      entries.push({
        module: "benchmark",
        level: diagnostics.rowsWithCost ? "info" : diagnostics.timeoutRows ? "error" : "warning",
        message: `Benchmark en modo ${benchmark.benchmark_mode || "moderado"} con ${benchmark.summary?.rows_total || 0} ítems. Con costo ${diagnostics.rowsWithCost || 0}, timeout IA ${diagnostics.timeoutRows || 0}, fuentes descartadas ${diagnostics.rowsWithDiscardedSources || 0}.`,
        stage: benchmark.summary?.search_provider || "sin proveedor",
      });
      (benchmark.batch_runs || []).forEach((run) => {
        entries.push({
          module: "benchmark",
          level: run.status === "ok" ? "info" : run.status === "skipped" ? "warning" : "error",
          message: `Lote ${run.batch_index || "—"} · ${run.item_count || 0} ítems · ${run.status || "—"}.`,
          context: `${run.provider || "sin proveedor"} / queries ${(run.queries_count ?? run.query_count ?? 0)} / fuentes ${(run.sources_count ?? 0)}${run.reason ? ` / ${run.reason}` : ""}`,
        });
      });
      diagnostics.globalNotes.forEach((note) => {
        entries.push({ module: "benchmark", level: "info", message: note });
      });
      (benchmark.rows || []).slice(0, 25).forEach((row) => {
        if (row.needs_human_review || typeof row.costo_unitario_mercado !== "number") {
          const status = benchmarkRowStatus(row);
          entries.push({
            module: "benchmark",
            level: status.tone === "bad" ? "error" : "warning",
            message: `${formatLabShortItemId(row, row.benchmark_index || row.normalized_index || 1)} · ${status.label} · ${(row.descripcion || "Ítem")} · ${status.detail || row.observaciones || "Pendiente de revisión."}`,
            context: [row.source_summary, row.compatibility_level, row.search_status].filter(Boolean).join(" / "),
          });
        }
      });
      return renderLogEntries(entries, "benchmark");
    }

    function renderBenchmarkAiRaw(benchmark) {
      if (!benchmark) return '<div class="empty">Sin benchmark para mostrar respuesta IA.</div>';
      const runs = (benchmark.batch_runs || []).filter((run) => run?.raw_response_text || run?.reason);
      if (!runs.length) {
        return '<div class="empty">Todavía no hay respuesta raw de IA guardada para este benchmark.</div>';
      }
      return `<div class="stack">${runs.map((run) => `
        <details class="box" open>
          <summary><strong>Lote ${escapeHtml(run.batch_index ?? "—")}</strong> · ${escapeHtml(run.provider || "sin proveedor")}${run.model ? ` · ${escapeHtml(run.model)}` : ""} · ${escapeHtml(run.status || "—")}</summary>
          ${run.reason ? `<div class="section-copy">Error: ${escapeHtml(run.reason)}</div>` : ""}
          <pre class="json">${escapeHtml(run.raw_response_text || "Sin respuesta raw disponible para este lote.")}</pre>
        </details>
      `).join("")}</div>`;
    }

    function renderBenchmarkAiRequest(benchmark) {
      if (!benchmark) return '<div class="empty">Sin benchmark para mostrar la solicitud enviada.</div>';
      const runs = (benchmark.batch_runs || []).filter((run) => run?.system_prompt || run?.request_payload_text || run?.request_payload);
      if (!runs.length) {
        return '<div class="empty">Todavía no hay prompt ni payload guardados para este benchmark.</div>';
      }
      return `<div class="stack">${runs.map((run) => `
        <details class="box" open>
          <summary><strong>Lote ${escapeHtml(run.batch_index ?? "—")}</strong> · ${escapeHtml(run.provider || "sin proveedor")}${run.model ? ` · ${escapeHtml(run.model)}` : ""} · ${escapeHtml(run.prompt_label || "prompt")}</summary>
          <div class="section-copy"><strong>Prompt exacto</strong></div>
          <pre class="json">${escapeHtml(run.system_prompt || "Sin prompt guardado para este lote.")}</pre>
          <div class="section-copy"><strong>Payload / adjuntos exactos</strong></div>
          <pre class="json">${escapeHtml(run.request_payload_text || JSON.stringify(run.request_payload || {}, null, 2) || "Sin payload guardado para este lote.")}</pre>
        </details>
      `).join("")}</div>`;
    }

    function renderBudgetLog(budget) {
      if (!budget) return '<div class="empty">Sin presupuesto para registrar.</div>';
      const entries = [];
      entries.push({
        module: "budget",
        level: "info",
        message: `Presupuesto generado con ${budget.summary?.rows_total || 0} filas.`,
      });
      (budget.summary?.global_notes || []).forEach((note) => {
        entries.push({ module: "budget", level: "info", message: note });
      });
      (budget.summary?.reconciliation_alerts || []).forEach((alert) => {
        entries.push({
          module: "budget",
          level: "warning",
          message: alert.message || "Alerta de conciliación",
          context: alert.label || "",
        });
      });
      return renderLogEntries(entries, "budget");
    }

    function buildLabBitacora(detail) {
      const runtime = detail?.runtime || {};
      const entries = [];
      const processing = runtime.processing || {};
      if (processing.stage || processing.detail) {
        entries.push({
          module: "runtime",
          level: processing.status === "error" ? "error" : processing.status === "processing" ? "warning" : "info",
          message: processing.detail || "Sin detalle",
          stage: processing.stage || "",
        });
      }
      const batch = runtime.batch_payload || {};
      (batch.results || []).forEach((result) => {
        (result.processing_log || []).forEach((event) => {
          entries.push({
            module: "extraction",
            level: event.level || "info",
            message: event.message || "Evento de extracción",
            stage: event.stage || "",
            file_name: result.uploaded_file_name || result.file_name || "",
            context: JSON.stringify(event.context || {}),
          });
        });
      });
      const normalized = runtime.normalized_payload || null;
      if (normalized) {
        entries.push({
          module: "normalization",
          level: "info",
          message: `Normalización lista: ${normalized.summary?.rows_total || 0} filas.`,
        });
      }
      const benchmark = runtime.benchmark_payload || null;
      if (benchmark) {
        (benchmark.batch_runs || []).forEach((run) => {
          entries.push({
            module: "benchmark",
            level: run.status === "resolved" ? "info" : "warning",
            message: `Lote ${run.batch_index || "—"} terminó en estado ${run.status || "—"}.`,
            context: `${run.provider || "sin proveedor"} / ${run.item_count || 0} ítems`,
          });
        });
      }
      const budget = runtime.budget_payload || null;
      if (budget) {
        entries.push({
          module: "budget",
          level: "info",
          message: `Presupuesto disponible con ${budget.summary?.rows_total || 0} filas.`,
        });
      }
      return entries;
    }

    function triggerSourceUpload() {
      const input = document.getElementById("workspace-source-upload");
      if (input) input.click();
    }

    async function handleSourceUpload(files) {
      if (!files || !files.length || !currentProjectId) return;
      try {
        await uploadSourceFiles(currentProjectId, files);
        await openProject(currentProjectId, "source");
        showStatus("Archivos fuente cargados.");
      } catch (error) {
        showStatus(error.message, true);
      } finally {
        const input = document.getElementById("workspace-source-upload");
        if (input) input.value = "";
      }
    }

    async function uploadSourceFiles(projectId, files) {
      const formData = new FormData();
      Array.from(files).forEach((file) => formData.append("files", file));
      const response = await fetch(`/api/projects/${projectId}/source-files`, {
        method: "POST",
        body: formData,
      });
      return readJsonResponse(response);
    }

    async function cancelBenchmarkSilently(projectId) {
      try {
        await fetch(`/api/projects/${projectId}/benchmark/cancel`, { method: "POST" });
      } catch (error) {
        // noop
      }
    }

    async function reprocessProject(projectId, mode, overrideModuleSettings = null) {
      try {
        const moduleSettings = normalizeModuleSettings(overrideModuleSettings || (currentProjectId === projectId ? workspaceFormModuleSettings() : currentModuleSettings()));
        await cancelBenchmarkSilently(projectId);
        setLocalProcessing("Extracción", `Reprocesando proyecto en modo ${mode === "advanced" ? "IA avanzada" : mode === "standard" ? "IA estandar" : "normal"}...`);
        const payload = aiPayloadForMode(mode);
        await savePipelineState(projectId, {
          module_settings: moduleSettings,
          benchmark_payload: null,
          processing: {
            status: "processing",
            stage: "Extracción",
            detail: `Reprocesando proyecto en modo ${mode === "advanced" ? "IA avanzada" : mode === "standard" ? "IA estandar" : "normal"}...`,
            started_at: new Date().toISOString(),
          },
        });
        if (moduleSettings.extraction === false) {
          await savePipelineState(projectId, {
            batch_payload: null,
            normalized_payload: null,
            benchmark_payload: null,
            budget_payload: null,
            module_settings: moduleSettings,
            processing: {
              status: "ready",
              stage: "Archivos fuente",
              detail: "Extracción desactivada para este proyecto. El reproceso terminó antes de procesar archivos.",
              started_at: null,
            },
          });
          await loadProjects();
          await openProject(projectId, "source");
          showStatus("Proyecto actualizado sin ejecutar extracción.");
          return;
        }
        const response = await fetch(`/api/projects/${projectId}/reprocess`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const batchPayload = await readJsonResponse(response);
        let normalized = null;
        let budget = null;
        let stage = "Extracción";
        let detail = "Extracción actualizada en laboratorio.";
        if (moduleSettings.normalization !== false) {
          setLocalProcessing("Normalización", "Regenerando normalización desde la extracción...");
          normalized = await normalizePayload(batchPayload, normalizationModeForSelection(mode));
          stage = "Normalización";
          detail = "Extracción y normalización actualizadas en laboratorio.";
          if (moduleSettings.benchmark !== false) {
            await savePipelineState(projectId, {
              batch_payload: batchPayload,
              normalized_payload: normalized,
              benchmark_payload: null,
              budget_payload: null,
              module_settings: moduleSettings,
              processing: {
                status: "processing",
                stage: "Benchmark",
                detail: "Iniciando benchmark desde la normalizaciÃ³n...",
                started_at: new Date().toISOString(),
              },
            });
            await startBenchmarkForProject(projectId, {
              normalizedPayload: normalized,
              benchmarkPayload: null,
              budgetPayload: null,
              moduleSettings,
              processingDetail: "Iniciando benchmark desde la normalizaciÃ³n...",
            });
            await loadProjects();
            await openProject(projectId, "benchmark");
            const currentDetailMessage = currentDetail?.runtime?.processing?.detail || "";
            showStatus(currentDetailMessage || "Proyecto reprocesado y benchmark iniciado.");
            return;
          }
          if (moduleSettings.budget !== false) {
            setLocalProcessing("Presupuesto", "Regenerando presupuesto desde la normalización...");
            budget = await buildBudget(normalized, null, null);
            stage = "Presupuesto";
            detail = "Extracción, normalización y presupuesto actualizados en laboratorio.";
          }
        }
        await savePipelineState(projectId, {
          batch_payload: batchPayload,
          normalized_payload: normalized,
          benchmark_payload: null,
          budget_payload: budget,
          module_settings: moduleSettings,
          processing: {
            status: "ready",
            stage,
            detail,
            started_at: null,
          },
        });
        await loadProjects();
        await openProject(projectId, "extraction");
        const currentDetailMessage = currentDetail?.runtime?.processing?.detail || "";
        showStatus(currentDetailMessage || "Proyecto reprocesado en laboratorio.");
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    async function normalizePayload(batchPayload, normalizationMode = "deterministic") {
      const response = await fetch("/api/normalize/current", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          payload: batchPayload,
          ...normalizationAiPayload(normalizationMode),
        }),
      });
      return readJsonResponse(response);
    }

    async function buildBudget(normalizedPayload, benchmarkPayload, budgetPayload) {
      const response = await fetch("/api/budget-study/current", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          normalized_payload: normalizedPayload,
          benchmark_payload: benchmarkPayload,
          budget_payload: budgetPayload,
        }),
      });
      return readJsonResponse(response);
    }

    async function savePipelineState(projectId, updates) {
      const response = await fetch(`/api/projects/${projectId}/pipeline-state`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updates),
      });
      return readJsonResponse(response);
    }

    async function startBenchmarkForProject(projectId, options = {}) {
      const normalizedPayload = options.normalizedPayload || (projectId === currentProjectId ? currentDetail?.runtime?.normalized_payload : null);
      if (!projectId || !normalizedPayload) {
        throw new Error("No hay normalización lista para benchmark.");
      }
      const moduleSettings = normalizeModuleSettings(options.moduleSettings || (projectId === currentProjectId ? workspaceFormModuleSettings() : currentModuleSettings()));
      if (moduleSettings.benchmark === false) {
        throw new Error("El benchmark está desactivado para este proyecto.");
      }
      if (projectId === currentProjectId) {
        setLocalProcessing("Benchmark", options.processingDetail || "Iniciando benchmark...");
      }
      const response = await fetch(`/api/projects/${projectId}/benchmark/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          normalized_payload: normalizedPayload,
          benchmark_payload: options.benchmarkPayload ?? (projectId === currentProjectId ? currentDetail?.runtime?.benchmark_payload : null),
          budget_payload: options.budgetPayload ?? (projectId === currentProjectId ? currentDetail?.runtime?.budget_payload : null),
          benchmark_settings: currentBenchmarkSettingsPayload(),
        }),
      });
      const runtime = await readJsonResponse(response);
      renderProjectListFromRuntime(projectId, runtime);
      if (projectId === currentProjectId && currentDetail) {
        currentDetail.runtime = runtime;
        if ((currentDetail.runtime?.processing || {}).status !== "processing") {
          currentDetail.runtime.processing = {
            status: "processing",
            stage: "Benchmark",
            detail: options.processingDetail || "Iniciando benchmark...",
            started_at: new Date().toISOString(),
          };
        }
        renderWorkspace();
        syncBenchmarkPolling(true);
      }
      return runtime;
    }

    function downloadNormalizationTemplate() {
      window.open("/api/normalize/template/excel", "_blank");
    }

    function triggerManualNormalization() {
      const input = document.getElementById("manual-normalization-upload");
      if (input) input.click();
    }

    async function rerunExtractionModule() {
      if (!currentProjectId) {
        showStatus("No hay proyecto abierto para reprocesar.", true);
        return;
      }
      await reprocessProject(currentProjectId, selectedModeValue("lab-extraction-mode"));
    }

    async function rerunNormalizationModule() {
      if (!currentProjectId) {
        showStatus("No hay proyecto abierto para regenerar.", true);
        return;
      }
      const mode = normalizationModeForSelection(selectedModeValue("lab-normalization-mode"));
      await regenerateNormalization(mode);
    }

    async function uploadManualNormalization(file) {
      if (!file || !currentProjectId) return;
      try {
        const moduleSettings = workspaceFormModuleSettings();
        if (moduleSettings.normalization === false) {
          showStatus("La normalización está desactivada para este proyecto.", true);
          return;
        }
        await cancelBenchmarkSilently(currentProjectId);
        setLocalProcessing("Normalización", "Cargando normalización manual...");
        const formData = new FormData();
        formData.append("file", file);
        const response = await fetch("/api/normalize/manual", {
          method: "POST",
          body: formData,
        });
        const normalized = await readJsonResponse(response);
        const budget = moduleSettings.budget === false ? null : (setLocalProcessing("Presupuesto", "Regenerando presupuesto desde la carga manual..."), await buildBudget(normalized, null, null));
        await savePipelineState(currentProjectId, {
          batch_payload: null,
          normalized_payload: normalized,
          benchmark_payload: null,
          budget_payload: budget,
          module_settings: moduleSettings,
          processing: {
            status: "ready",
            stage: "Normalización",
            detail: moduleSettings.budget === false ? "Normalización manual cargada. Presupuesto desactivado para este proyecto." : "Normalización manual cargada y presupuesto regenerado.",
            started_at: null,
          },
        });
        await loadProjects();
        await openProject(currentProjectId, "normalization");
        showStatus("Normalización manual cargada.");
      } catch (error) {
        showStatus(error.message, true);
      } finally {
        const input = document.getElementById("manual-normalization-upload");
        if (input) input.value = "";
      }
    }

    async function regenerateNormalization(normalizationMode = "deterministic") {
      if (!currentProjectId || !currentDetail?.runtime?.batch_payload) {
        showStatus("No hay extracción guardada para regenerar.", true);
        return;
      }
      try {
        const moduleSettings = workspaceFormModuleSettings();
        if (moduleSettings.normalization === false) {
          showStatus("La normalización está desactivada para este proyecto.", true);
          return;
        }
        await cancelBenchmarkSilently(currentProjectId);
        const modeLabel = normalizationMode === "ai_aggressive" ? "IA avanzada" : normalizationMode === "ai_measured" ? "IA estándar" : "normal";
        setLocalProcessing("Normalización", `Regenerando normalización en modo ${modeLabel}...`);
        const normalized = await normalizePayload(currentDetail.runtime.batch_payload, normalizationMode);
        const budget = moduleSettings.budget === false ? null : (setLocalProcessing("Presupuesto", "Regenerando presupuesto..."), await buildBudget(normalized, currentDetail.runtime.benchmark_payload || null, currentDetail.runtime.budget_payload || null));
        await savePipelineState(currentProjectId, {
          normalized_payload: normalized,
          benchmark_payload: moduleSettings.benchmark === false ? null : currentDetail.runtime.benchmark_payload || null,
          budget_payload: budget,
          module_settings: moduleSettings,
          processing: {
            status: "ready",
            stage: "Normalización",
            detail: moduleSettings.budget === false ? `Normalización regenerada en modo ${modeLabel}. Presupuesto desactivado para este proyecto.` : `Normalización regenerada en modo ${modeLabel} desde la extracción guardada.`,
            started_at: null,
          },
        });
        await openProject(currentProjectId, "normalization");
        showStatus(`Normalización regenerada en modo ${modeLabel}.`);
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    async function startBenchmark() {
      if (!currentProjectId || !currentDetail?.runtime?.normalized_payload) {
        showStatus("No hay normalización lista para benchmark.", true);
        return;
      }
      try {
        const moduleSettings = workspaceFormModuleSettings();
        if (moduleSettings.benchmark === false) {
          showStatus("El benchmark está desactivado para este proyecto.", true);
          return;
        }
        await savePipelineState(currentProjectId, { module_settings: moduleSettings });
        await startBenchmarkForProject(currentProjectId, {
          normalizedPayload: currentDetail.runtime.normalized_payload,
          benchmarkPayload: currentDetail.runtime.benchmark_payload,
          budgetPayload: currentDetail.runtime.budget_payload,
          moduleSettings,
          processingDetail: "Iniciando benchmark...",
        });
        await loadProjects();
        showStatus("Benchmark iniciado.");
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    async function cancelBenchmark() {
      if (!currentProjectId) return;
      try {
        const response = await fetch(`/api/projects/${currentProjectId}/benchmark/cancel`, {
          method: "POST",
        });
        const runtime = await readJsonResponse(response);
        currentDetail.runtime = runtime;
        stopBenchmarkPolling();
        renderWorkspace();
        renderProjectListFromRuntime(currentProjectId, runtime);
        showStatus("Benchmark detenido manualmente.");
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    async function regenerateBudget() {
      if (!currentProjectId || !currentDetail?.runtime?.normalized_payload) {
        showStatus("No hay normalización para regenerar presupuesto.", true);
        return;
      }
      try {
        const moduleSettings = workspaceFormModuleSettings();
        if (moduleSettings.budget === false) {
          showStatus("El presupuesto está desactivado para este proyecto.", true);
          return;
        }
        setLocalProcessing("Presupuesto", "Regenerando presupuesto...");
        const budget = await buildBudget(
          currentDetail.runtime.normalized_payload,
          currentDetail.runtime.benchmark_payload || null,
          currentDetail.runtime.budget_payload || null,
        );
        await savePipelineState(currentProjectId, {
          budget_payload: budget,
          module_settings: moduleSettings,
          processing: {
            status: "ready",
            stage: "Presupuesto",
            detail: "Presupuesto regenerado en laboratorio.",
            started_at: null,
          },
        });
        await openProject(currentProjectId, "budget");
        showStatus("Presupuesto regenerado.");
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    async function saveProjectModuleSettings() {
      if (!currentProjectId) return;
      try {
        const moduleSettings = workspaceFormModuleSettings();
        if (moduleSettings.benchmark === false) {
          await cancelBenchmarkSilently(currentProjectId);
        }
        const response = await savePipelineState(currentProjectId, { module_settings: moduleSettings });
        if (!currentDetail.runtime) currentDetail.runtime = {};
        currentDetail.runtime.module_settings = response.state?.module_settings || moduleSettings;
        await loadProjects();
        renderWorkspace();
        showStatus("Configuración de módulos guardada.");
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    async function saveLabSettings() {
      try {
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
          }),
        });
        settingsCache = await readJsonResponse(response);
        applyAiSettings(settingsCache.ai || {});
        applyBenchmarkSettings(settingsCache.benchmark || {});
        applyPdfRescueSettings(settingsCache.pdf_rescue || {});
        applyRegionalSettings(settingsCache.regional || {});
        await refreshLabBenchmarkModelOptions();
        setLabConfigStatus("lab-ai-config-status", "Configuración IA guardada.");
        setLabConfigStatus("lab-benchmark-config-status", "Configuración Benchmark IA guardada.");
        setLabConfigStatus("lab-pdf-rescue-config-status", "Configuración Docling guardada.");
        setLabSettingsPill("Guardada", "good");
        showStatus("Configuración de laboratorio guardada.");
      } catch (error) {
        setLabConfigStatus("lab-ai-config-status", error.message, true);
        setLabConfigStatus("lab-benchmark-config-status", error.message, true);
        setLabConfigStatus("lab-pdf-rescue-config-status", error.message, true);
        setLabSettingsPill("Error", "bad");
        showStatus(error.message, true);
      }
    }

    async function testLabAiConnection() {
      try {
        setLabConfigStatus("lab-ai-config-status", "Probando conexión IA...");
        const response = await fetch("/api/ai/test", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(currentAiPayload()),
        });
        const payload = await readJsonResponse(response);
        setLabConfigStatus("lab-ai-config-status", `IA conectada: ${payload.provider} / ${payload.model}`);
      } catch (error) {
        setLabConfigStatus("lab-ai-config-status", error.message, true);
      }
    }

    async function testLabBenchmarkAiConnection() {
      try {
        setLabConfigStatus("lab-benchmark-config-status", "Probando conexión Benchmark IA...");
        const response = await fetch("/api/benchmark/test", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ benchmark_settings: currentBenchmarkSettingsPayload() }),
        });
        const payload = await readJsonResponse(response);
        const parsed = payload.parsed_response || {};
        const note = parsed.market_note || parsed.source_summary || parsed.decision_summary || "Respuesta recibida.";
        const queriesCount = Array.isArray(payload.queries) ? payload.queries.length : 0;
        const sourcesCount = Array.isArray(payload.sources) ? payload.sources.length : 0;
        setLabConfigStatus("lab-benchmark-config-status", `Benchmark IA conectado: ${payload.provider} / ${payload.model}. ${note} Consultas: ${queriesCount}. Fuentes: ${sourcesCount}.`);
      } catch (error) {
        setLabConfigStatus("lab-benchmark-config-status", error.message, true);
      }
    }

    async function testLabPdfRescueConnection() {
      try {
        setLabConfigStatus("lab-pdf-rescue-config-status", "Probando Docling Serve...");
        const response = await fetch("/api/pdf-rescue/test", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ pdf_rescue: currentPdfRescuePayload() }),
        });
        const payload = await readJsonResponse(response);
        const baseUrl = payload.pdf_rescue?.base_url || currentPdfRescuePayload().base_url;
        setLabConfigStatus("lab-pdf-rescue-config-status", `Docling conectado en ${baseUrl}.`);
      } catch (error) {
        setLabConfigStatus("lab-pdf-rescue-config-status", error.message, true);
      }
    }

    async function saveProjectNote(key) {
      if (!currentProjectId) return;
      try {
        const textarea = document.getElementById(`note-${key}`);
        const value = textarea ? textarea.value : "";
        const reviewNotes = {
          ...(currentDetail?.runtime?.review_notes || {}),
          [key]: value,
        };
        const response = await fetch(`/api/projects/${currentProjectId}/notes`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ review_notes: reviewNotes }),
        });
        const payload = await readJsonResponse(response);
        if (!currentDetail.runtime) currentDetail.runtime = {};
        currentDetail.runtime.review_notes = payload.review_notes || reviewNotes;
        showStatus("Nota guardada en el proyecto.");
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    async function clearProjectNote(key) {
      if (!currentProjectId) return;
      try {
        const reviewNotes = {
          ...(currentDetail?.runtime?.review_notes || {}),
          [key]: "",
        };
        const response = await fetch(`/api/projects/${currentProjectId}/notes`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ review_notes: reviewNotes }),
        });
        const payload = await readJsonResponse(response);
        if (!currentDetail.runtime) currentDetail.runtime = {};
        currentDetail.runtime.review_notes = payload.review_notes || reviewNotes;
        const textarea = document.getElementById(`note-${key}`);
        if (textarea) textarea.value = "";
        showStatus("Nota borrada del proyecto.");
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    async function clearAllProjectNotes() {
      if (!currentProjectId) return;
      try {
        const reviewNotes = {
          general: "",
          source: "",
          extraction: "",
          normalization: "",
          benchmark: "",
          budget: "",
        };
        const response = await fetch(`/api/projects/${currentProjectId}/notes`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ review_notes: reviewNotes }),
        });
        const payload = await readJsonResponse(response);
        if (!currentDetail.runtime) currentDetail.runtime = {};
        currentDetail.runtime.review_notes = payload.review_notes || reviewNotes;
        Object.keys(reviewNotes).forEach((itemKey) => {
          const textarea = document.getElementById(`note-${itemKey}`);
          if (textarea) textarea.value = "";
        });
        showStatus("Se borraron todas las notas del proyecto.");
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    function downloadSourceFile(fileId) {
      if (!currentProjectId) return;
      window.open(`/api/projects/${currentProjectId}/source-files/${fileId}/download`, "_blank");
    }

    async function deleteSourceFile(fileId) {
      if (!currentProjectId) return;
      try {
        const response = await fetch(`/api/projects/${currentProjectId}/source-files/${fileId}`, { method: "DELETE" });
        await readJsonResponse(response);
        await openProject(currentProjectId, "source");
        showStatus("Archivo fuente eliminado.");
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    async function bootstrap() {
      try {
        await loadSettings();
        await loadProjects();
        if (currentProjectId) {
          await openProject(currentProjectId, currentTab);
        }
      } catch (error) {
        showStatus(error.message, true);
      }
    }

    installGlobalButtonFeedback();
    bootstrap();
  </script>
</body>
</html>""")
