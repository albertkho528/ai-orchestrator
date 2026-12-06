"""Restrained, high-density, zero-emoji desktop web UI for ai-orchestrator v0.2.0."""

from __future__ import annotations

import json


def render_dashboard_html(session_token: str) -> str:
    token_js = json.dumps(session_token)
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ai-orchestrator — Local Control Plane</title>
<style>
:root {{
  --bg: #F8FAFC;
  --surface: #FFFFFF;
  --surface-alt: #F1F5F9;
  --border: #CBD5E1;
  --border-subtle: #E2E8F0;
  --ink: #0F172A;
  --ink-2: #334155;
  --mute: #64748B;
  --accent: #1D4ED8;
  --accent-hover: #1E40AF;
  --ok: #047857;
  --ok-bg: #ECFDF5;
  --warn: #B45309;
  --warn-bg: #FFFBEB;
  --err: #B91C1C;
  --err-bg: #FEF2F2;
  --skip: #475569;
  --skip-bg: #F1F5F9;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
}}
[data-theme="dark"] {{
  --bg: #0B0F14;
  --surface: #111820;
  --surface-alt: #18222F;
  --border: #2B394A;
  --border-subtle: #1E293B;
  --ink: #F1F5F9;
  --ink-2: #CBD5E1;
  --mute: #94A3B8;
  --accent: #3B82F6;
  --accent-hover: #60A5FA;
  --ok: #34D399;
  --ok-bg: #064E3B;
  --warn: #FBBF24;
  --warn-bg: #451A03;
  --err: #F87171;
  --err-bg: #450A0A;
  --skip: #94A3B8;
  --skip-bg: #1E293B;
}}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; background: var(--bg); color: var(--ink); font-family: var(--sans); font-size: 14px; line-height: 1.5; }}
.shell {{ display: grid; grid-template-columns: 228px 1fr; min-height: 100vh; }}
.sidebar {{ background: var(--surface); border-right: 1px solid var(--border); padding: 16px 12px; display: flex; flex-direction: column; gap: 6px; }}
.brand {{ padding: 6px 10px 14px; border-bottom: 1px solid var(--border-subtle); margin-bottom: 8px; }}
.brand-title {{ font-weight: 700; font-size: 15px; letter-spacing: -0.01em; }}
.brand-sub {{ font-family: var(--mono); font-size: 11px; color: var(--mute); }}
.nav-btn {{ display: flex; align-items: center; gap: 10px; width: 100%; background: transparent; border: 1px solid transparent; color: var(--ink-2); padding: 8px 10px; text-align: left; cursor: pointer; font-size: 13.5px; font-weight: 500; border-radius: 4px; }}
.nav-btn:hover {{ background: var(--surface-alt); color: var(--ink); }}
.nav-btn.active {{ background: var(--surface-alt); border-color: var(--border); color: var(--ink); font-weight: 600; }}
.nav-btn svg {{ width: 16px; height: 16px; stroke: currentColor; fill: none; stroke-width: 1.8; flex-shrink: 0; }}
.sidebar-foot {{ margin-top: auto; padding-top: 12px; border-top: 1px solid var(--border-subtle); display: flex; flex-direction: column; gap: 8px; }}
.main {{ padding: 20px 28px 40px; max-width: 1440px; width: 100%; }}
.topbar {{ display: flex; justify-content: space-between; align-items: center; padding-bottom: 14px; border-bottom: 1px solid var(--border); margin-bottom: 20px; gap: 12px; }}
.topbar h1 {{ margin: 0; font-size: 20px; font-weight: 650; letter-spacing: -0.01em; }}
.toolbar {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
.btn {{ display: inline-flex; align-items: center; gap: 6px; padding: 7px 12px; border: 1px solid var(--border); background: var(--surface); color: var(--ink); font-size: 13px; font-weight: 500; border-radius: 4px; cursor: pointer; text-decoration: none; }}
.btn:hover {{ background: var(--surface-alt); }}
.btn-primary {{ background: var(--accent); border-color: var(--accent); color: #FFFFFF; }}
.btn-primary:hover {{ background: var(--accent-hover); }}
.btn-ok {{ background: var(--ok); border-color: var(--ok); color: #FFFFFF; }}
.btn-danger {{ border-color: var(--err); color: var(--err); }}
.btn:disabled {{ opacity: 0.45; cursor: not-allowed; }}
.view {{ display: none; }}
.view.active {{ display: block; }}
.kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 12px; margin-bottom: 20px; }}
.kpi {{ background: var(--surface); border: 1px solid var(--border); padding: 12px 14px; border-radius: 4px; }}
.kpi-label {{ font-size: 12px; color: var(--mute); display: flex; justify-content: space-between; }}
.kpi-val {{ font-family: var(--mono); font-size: 22px; font-weight: 600; margin-top: 4px; color: var(--ink); }}
.panel {{ background: var(--surface); border: 1px solid var(--border); border-radius: 4px; padding: 16px; margin-bottom: 16px; }}
.panel-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; gap: 10px; }}
.panel-title {{ font-size: 14px; font-weight: 600; margin: 0; }}
.split {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
@media (max-width: 1024px) {{ .shell {{ grid-template-columns: 1fr; }} .split {{ grid-template-columns: 1fr; }} }}
table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
th {{ text-align: left; font-family: var(--mono); font-size: 11.5px; color: var(--mute); font-weight: 600; border-bottom: 1px solid var(--border); padding: 8px 8px 8px 0; }}
td {{ border-bottom: 1px solid var(--border-subtle); padding: 9px 8px 9px 0; vertical-align: top; color: var(--ink-2); }}
td.mono, th.mono {{ font-family: var(--mono); }}
.badge {{ display: inline-block; padding: 2px 7px; font-family: var(--mono); font-size: 11.5px; font-weight: 600; border-radius: 3px; border: 1px solid transparent; }}
.b-ok {{ background: var(--ok-bg); color: var(--ok); border-color: var(--ok); }}
.b-warn {{ background: var(--warn-bg); color: var(--warn); border-color: var(--warn); }}
.b-err {{ background: var(--err-bg); color: var(--err); border-color: var(--err); }}
.b-skip {{ background: var(--skip-bg); color: var(--skip); border-color: var(--border); }}
.banner {{ padding: 10px 14px; border-radius: 4px; border-left: 3px solid var(--accent); background: var(--surface-alt); margin-bottom: 14px; font-size: 13.5px; }}
.banner.warn {{ border-left-color: var(--warn); background: var(--warn-bg); color: var(--ink); }}
.banner.err {{ border-left-color: var(--err); background: var(--err-bg); color: var(--ink); }}
.banner.ok {{ border-left-color: var(--ok); background: var(--ok-bg); color: var(--ink); }}
label {{ display: block; font-size: 12.5px; font-weight: 600; color: var(--ink-2); margin-bottom: 4px; }}
input[type="text"], input[type="number"], select, textarea {{ width: 100%; padding: 7px 9px; border: 1px solid var(--border); border-radius: 4px; background: var(--bg); color: var(--ink); font-family: var(--sans); font-size: 13px; }}
textarea.code, pre.code {{ font-family: var(--mono); font-size: 12.5px; line-height: 1.5; white-space: pre; overflow: auto; background: var(--bg); border: 1px solid var(--border); border-radius: 4px; padding: 10px; max-height: 360px; margin: 0; }}
.dropzone {{ border: 1.5px dashed var(--border); border-radius: 4px; padding: 14px; text-align: center; color: var(--mute); cursor: pointer; margin-bottom: 10px; background: var(--bg); }}
.dropzone.drag {{ border-color: var(--accent); color: var(--ink); }}
.form-row {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 10px; margin-bottom: 10px; }}
.toast {{ position: fixed; right: 20px; bottom: 20px; background: var(--ink); color: var(--surface); padding: 10px 14px; border-radius: 4px; font-size: 13px; display: none; z-index: 100; max-width: 420px; }}
.check-item {{ border: 1px solid var(--border-subtle); border-radius: 4px; padding: 10px 12px; margin-bottom: 8px; background: var(--bg); }}
details summary {{ cursor: pointer; font-family: var(--mono); font-size: 12px; color: var(--mute); margin-top: 6px; }}
.muted {{ color: var(--mute); font-size: 12.5px; }}
</style>
</head>
<body>
<div class="shell">
  <nav class="sidebar" aria-label="Main navigation">
    <div class="brand">
      <div class="brand-title">ai-orchestrator</div>
      <div class="brand-sub">v0.2.0 · localhost only</div>
    </div>
    <button class="nav-btn active" data-view="overview" title="Shortcut: 1">
      <svg viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/></svg>
      Overview
    </button>
    <button class="nav-btn" data-view="workspace" title="Shortcut: 2">
      <svg viewBox="0 0 24 24"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>
      Active Workspace
    </button>
    <button class="nav-btn" data-view="tasks" title="Shortcut: 3">
      <svg viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
      Task Builder
    </button>
    <button class="nav-btn" data-view="benchmarks" title="Shortcut: 4">
      <svg viewBox="0 0 24 24"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>
      Providers &amp; Benchmarks
    </button>
    <button class="nav-btn" data-view="deliverables" title="Shortcut: 5">
      <svg viewBox="0 0 24 24"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
      Deliverables &amp; Health
    </button>
    <div class="sidebar-foot">
      <button class="btn" id="theme-toggle" type="button">Toggle Dark / Light</button>
      <button class="btn" id="refresh-all" type="button">Refresh Data</button>
    </div>
  </nav>

  <main class="main">
    <header class="topbar">
      <h1 id="page-title">Overview</h1>
      <div class="toolbar">
        <label style="display:inline-flex;align-items:center;gap:6px;margin:0;font-weight:500;">
          <input type="checkbox" id="include-demo-toggle"> Include demo/test runs
        </label>
        <label style="display:inline-flex;align-items:center;gap:6px;margin:0;font-weight:500;">
          Hourly rate ($)
          <input type="number" id="hourly-rate" value="25" min="0" step="5" style="width:72px;">
        </label>
      </div>
    </header>

    <!-- VIEW 1: OVERVIEW -->
    <section id="view-overview" class="view active">
      <div class="kpi-grid" id="overview-kpis"></div>
      <div class="panel">
        <div class="panel-head">
          <h2 class="panel-title">Recent Runs</h2>
          <button class="btn btn-primary" type="button" onclick="switchView('workspace')">Open Active Workspace</button>
        </div>
        <table>
          <thead>
            <tr>
              <th>Run ID</th>
              <th>Kind</th>
              <th>Status</th>
              <th>Active Worker</th>
              <th class="mono">Attempts</th>
              <th class="mono">Human Min</th>
              <th>Next Action</th>
              <th></th>
            </tr>
          </thead>
          <tbody id="overview-runs-body"></tbody>
        </table>
      </div>
    </section>

    <!-- VIEW 2: ACTIVE WORKSPACE & VERIFICATION CENTER -->
    <section id="view-workspace" class="view">
      <div class="panel">
        <div class="form-row">
          <div>
            <label for="ws-run-select">Active Run</label>
            <select id="ws-run-select"></select>
          </div>
          <div>
            <label for="ws-new-task">Or Start New Run From Task</label>
            <select id="ws-new-task"></select>
          </div>
          <div>
            <label for="ws-new-kind">Run Kind</label>
            <select id="ws-new-kind">
              <option value="real">real (production workload)</option>
              <option value="benchmark">benchmark (controlled test)</option>
              <option value="demo">demo (excluded from benchmarks)</option>
            </select>
          </div>
          <div style="display:flex;align-items:flex-end;">
            <button class="btn btn-primary" id="btn-start-run" type="button" style="width:100%;">Start New Run</button>
          </div>
        </div>
      </div>

      <div id="ws-empty" class="panel muted">Select an existing run or start a new run from a task specification above.</div>

      <div id="ws-active" style="display:none;">
        <div id="ws-next-banner" class="banner"></div>

        <div class="split">
          <!-- Left: Prompt & Import -->
          <div>
            <div class="panel">
              <div class="panel-head">
                <h2 class="panel-title" id="ws-task-title">Prompt Packet</h2>
                <div class="toolbar">
                  <button class="btn btn-primary" id="btn-copy-prompt" type="button">Copy Prompt</button>
                  <a class="btn" id="btn-provider-link" href="https://chat.deepseek.com" target="_blank" rel="noopener noreferrer">Open Provider Web</a>
                </div>
              </div>
              <div class="muted" id="ws-meta-line" style="margin-bottom:8px;"></div>
              <pre class="code" id="ws-prompt-text"></pre>
            </div>

            <div class="panel">
              <div class="panel-head">
                <h2 class="panel-title">Import Worker Response</h2>
                <span class="muted">Never auto-executed on import</span>
              </div>
              <div class="dropzone" id="ws-dropzone">
                Drag and drop a downloaded source file (.py, .json, .md, .txt) here, or click to select a file.
                <input type="file" id="ws-file-input" style="display:none;">
              </div>
              <div class="form-row">
                <div>
                  <label for="ws-import-mode">Import Mode</label>
                  <select id="ws-import-mode">
                    <option value="auto">Auto (delimiters / fenced / raw fallback)</option>
                    <option value="raw">Raw Source (Copy-Code button or file upload)</option>
                    <option value="fenced">Markdown Fenced Code Block</option>
                    <option value="delimiter">Legacy Delimiters</option>
                  </select>
                </div>
                <div>
                  <label for="ws-human-min">Human Minutes Spent</label>
                  <input type="number" id="ws-human-min" value="1.5" min="0" step="0.5">
                </div>
                <div>
                  <label for="ws-author-worker">Attributed Author Worker</label>
                  <input type="text" id="ws-author-worker" placeholder="Defaults to active worker">
                </div>
              </div>
              <label for="ws-response-input">Paste AI Reply or Raw Code</label>
              <textarea id="ws-response-input" class="code" rows="8" placeholder="Paste full AI chat reply or raw source code here..."></textarea>
              <div id="ws-preview-box" style="margin-top:10px;"></div>
              <div class="toolbar" style="margin-top:10px;">
                <button class="btn" id="btn-preview-extract" type="button">Preview Extraction</button>
                <button class="btn btn-primary" id="btn-import-response" type="button">Import Attempt</button>
              </div>
            </div>
          </div>

          <!-- Right: Verification Center, Actions & Artifact Preview -->
          <div>
            <div class="panel">
              <div class="panel-head">
                <h2 class="panel-title">Verification Center &amp; Workflow Controls</h2>
                <div class="toolbar">
                  <select id="ws-sandbox-mode" style="width:auto;">
                    <option value="subprocess">Subprocess (reduced isolation)</option>
                    <option value="docker">Docker container (isolated)</option>
                  </select>
                  <button class="btn btn-primary" id="btn-verify" type="button">Run Verification</button>
                </div>
              </div>
              <div id="ws-checks-list" class="muted">No verification run on the current attempt yet.</div>
              <div class="toolbar" style="margin-top:12px;padding-top:12px;border-top:1px solid var(--border-subtle);">
                <button class="btn" id="btn-repair" type="button">Generate Repair / Escalate</button>
                <button class="btn" id="btn-transport-retry" type="button">Retry Transport Only</button>
                <button class="btn btn-ok" id="btn-approve" type="button">Approve Deliverable</button>
                <a class="btn" id="btn-download-approved" style="display:none;">Download Approved</a>
                <button class="btn btn-danger" id="btn-cancel-run" type="button">Cancel Run</button>
              </div>
            </div>

            <div class="panel">
              <div class="panel-head">
                <h2 class="panel-title">Extracted Artifact Preview</h2>
                <span class="muted mono" id="ws-artifact-hash"></span>
              </div>
              <pre class="code" id="ws-artifact-preview">(No artifact imported for current attempt)</pre>
            </div>

            <div class="panel">
              <div class="panel-head">
                <h2 class="panel-title">Attempt History &amp; Diff</h2>
                <button class="btn" id="btn-diff-latest" type="button">Diff Last 2 Attempts</button>
              </div>
              <table>
                <thead>
                  <tr><th>#</th><th>Author</th><th>Mode</th><th>Status</th><th class="mono">SHA-256</th></tr>
                </thead>
                <tbody id="ws-attempts-body"></tbody>
              </table>
              <pre class="code" id="ws-diff-output" style="display:none;margin-top:10px;"></pre>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- VIEW 3: TASK BUILDER -->
    <section id="view-tasks" class="view">
      <div class="split">
        <div class="panel">
          <div class="panel-head">
            <h2 class="panel-title">Create Task Specification</h2>
            <select id="tb-template" style="width:auto;">
              <option value="">Load Starter Template...</option>
              <option value="microecon">Microeconomics Question Generator</option>
              <option value="quant">Quantitative Finance Signal Validator</option>
              <option value="general">General Python Module</option>
            </select>
          </div>
          <div class="form-row">
            <div><label>Task ID</label><input type="text" id="tb-id" placeholder="e.g. investment-capm-gen-v1"></div>
            <div><label>Domain</label><input type="text" id="tb-domain" value="general"></div>
          </div>
          <div class="form-row">
            <div><label>Title</label><input type="text" id="tb-title" placeholder="Short descriptive title"></div>
            <div><label>Output Format</label><select id="tb-format"><option value="python_module">python_module</option><option value="json">json</option><option value="markdown">markdown</option></select></div>
            <div><label>Output Filename</label><input type="text" id="tb-filename" placeholder="module.py"></div>
          </div>
          <div style="margin-bottom:10px;"><label>Objective</label><textarea id="tb-objective" rows="2"></textarea></div>
          <div style="margin-bottom:10px;"><label>Detailed Instructions</label><textarea id="tb-instructions" rows="4"></textarea></div>
          <div style="margin-bottom:10px;"><label>Acceptance Criteria (one per line)</label><textarea id="tb-criteria" rows="3"></textarea></div>
          <div class="form-row">
            <div><label>Default Worker</label><input type="text" id="tb-worker" value="manual_gui:deepseek-free"></div>
            <div><label>Escalation Worker</label><input type="text" id="tb-escalation" value="manual_gui:gemini-4-neon"></div>
            <div><label>Max Retries</label><input type="number" id="tb-retries" value="2" min="0" max="10"></div>
            <div><label>Max Cost (USD)</label><input type="number" id="tb-cost" value="0.0" min="0" step="0.05"></div>
          </div>
          <button class="btn btn-primary" id="btn-save-task" type="button">Save Task Specification</button>
        </div>

        <div class="panel">
          <div class="panel-head">
            <h2 class="panel-title">Live JSON Specification Preview / Advanced Editor</h2>
            <button class="btn" id="btn-save-raw-json" type="button">Save Raw JSON</button>
          </div>
          <textarea id="tb-json" class="code" rows="20"></textarea>
          <h3 style="font-size:13.5px;margin:16px 0 8px;">Existing Tasks</h3>
          <table>
            <thead><tr><th>Task ID</th><th>Domain</th><th>Format</th><th>Default Worker</th></tr></thead>
            <tbody id="tb-existing-body"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- VIEW 4: PROVIDERS & BENCHMARKS -->
    <section id="view-benchmarks" class="view">
      <div class="panel">
        <div class="panel-head">
          <h2 class="panel-title">Model &amp; Workflow Benchmarks (Demo/Test Runs Excluded by Default)</h2>
          <span class="muted" id="bm-filter-note"></span>
        </div>
        <div id="bm-chart-wrap" style="margin-bottom:14px;"></div>
        <table>
          <thead>
            <tr>
              <th>Attributed Worker</th>
              <th class="mono">Runs</th>
              <th class="mono">Approved</th>
              <th class="mono">First-Pass</th>
              <th class="mono">Transport Fails</th>
              <th class="mono">Impl Fails</th>
              <th class="mono">Human Min</th>
              <th class="mono">API USD</th>
              <th class="mono">Cost / Approved</th>
            </tr>
          </thead>
          <tbody id="bm-worker-body"></tbody>
        </table>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h2 class="panel-title">Configured Providers &amp; Adapters</h2>
          <span class="muted">User-configured rates; no fabricated live quotas</span>
        </div>
        <table>
          <thead>
            <tr><th>Provider ID</th><th>Mode</th><th>Endpoint / URL</th><th class="mono">Configured In / Out ($/1M)</th><th>Pricing Basis</th><th>Notes</th></tr>
          </thead>
          <tbody id="providers-body"></tbody>
        </table>
      </div>
    </section>

    <!-- VIEW 5: DELIVERABLES & SYSTEM HEALTH -->
    <section id="view-deliverables" class="view">
      <div class="panel">
        <div class="panel-head">
          <h2 class="panel-title">Approved Deliverables &amp; Provenance</h2>
          <input type="text" id="deliv-search" placeholder="Filter by run ID, task, or worker..." style="width:260px;">
        </div>
        <table>
          <thead>
            <tr><th>Run ID</th><th>Task</th><th>Author Worker</th><th>Kind</th><th class="mono">SHA-256</th><th>Updated</th><th>Export</th></tr>
          </thead>
          <tbody id="deliv-body"></tbody>
        </table>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h2 class="panel-title">System Health &amp; Sandbox Diagnostics</h2>
          <button class="btn" type="button" onclick="loadDoctor()">Re-check</button>
        </div>
        <div id="doctor-banner"></div>
        <table id="doctor-table"><tbody></tbody></table>
      </div>
    </section>
  </main>
</div>
<div class="toast" id="toast"></div>

<script>
const TOKEN = {token_js};
let STATE = {{ runs: [], tasks: [], providers: [], currentRunId: null, currentDetail: null }};

function toast(msg) {{
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.style.display = 'block';
  setTimeout(() => {{ el.style.display = 'none'; }}, 3600);
}}

async function api(path, opts = {{}}) {{
  const headers = Object.assign({{ 'Content-Type': 'application/json' }}, opts.headers || {{}});
  if ((opts.method || 'GET').toUpperCase() !== 'GET') {{
    headers['X-Orchestrator-Token'] = TOKEN;
  }}
  const res = await fetch(path, Object.assign({{}}, opts, {{ headers }}));
  const data = await res.json().catch(() => ({{}}));
  if (!res.ok) throw new Error(data.error || `HTTP ${{res.status}}`);
  return data;
}}

function switchView(name) {{
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.view === name));
  document.getElementById('view-' + name).classList.add('active');
  const titles = {{
    overview: 'Overview',
    workspace: 'Active Execution Workspace & Verification Center',
    tasks: 'Task Builder',
    benchmarks: 'Providers & Cost Benchmarks',
    deliverables: 'Approved Deliverables & System Health'
  }};
  document.getElementById('page-title').textContent = titles[name] || name;
}}

document.querySelectorAll('.nav-btn').forEach(btn => {{
  btn.addEventListener('click', () => switchView(btn.dataset.view));
}});

document.addEventListener('keydown', (e) => {{
  if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)) return;
  const map = {{ '1': 'overview', '2': 'workspace', '3': 'tasks', '4': 'benchmarks', '5': 'deliverables' }};
  if (map[e.key]) switchView(map[e.key]);
}});

document.getElementById('theme-toggle').addEventListener('click', () => {{
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
}});

function badge(status) {{
  const cls = {{
    approved: 'b-ok', verified: 'b-ok', passed: 'b-ok',
    awaiting_response: 'b-warn', artifact_imported: 'b-warn', escalated: 'b-warn',
    verification_failed: 'b-err', failed: 'b-err', blocked: 'b-err',
    skipped: 'b-skip', cancelled: 'b-skip'
  }}[status] || 'b-skip';
  return `<span class="badge ${{cls}}">${{status}}</span>`;
}}

async function loadAll() {{
  const inc = document.getElementById('include-demo-toggle').checked ? '1' : '0';
  const rate = document.getElementById('hourly-rate').value || '25';
  const [ov, tk, pr] = await Promise.all([
    api(`/api/overview?include_demo=${{inc}}&hourly_rate=${{rate}}`),
    api('/api/tasks'),
    api('/api/providers')
  ]);
  STATE.runs = ov.runs || [];
  STATE.tasks = tk.tasks || [];
  STATE.providers = pr.providers || [];
  renderOverview(ov);
  renderWorkspaceSelectors();
  renderTasksList();
  renderBenchmarks(ov.report);
  renderProviders();
  renderDeliverables();
  if (STATE.currentRunId) {{
    await loadRunDetail(STATE.currentRunId);
  }} else if (STATE.runs.length > 0) {{
    STATE.currentRunId = STATE.runs[0].run_id;
    document.getElementById('ws-run-select').value = STATE.currentRunId;
    await loadRunDetail(STATE.currentRunId);
  }}
}}

function renderOverview(ov) {{
  const r = ov.report;
  const c = ov.counts;
  const kpis = [
    ['Active Runs', c.active, 'Runs awaiting import, verification, or repair'],
    ['Pending Human Action', c.pending_human, 'Runs needing prompt copy, import, or approval'],
    ['Approved Deliverables', r.approved_runs, 'Verified and human-approved outputs in included run kinds'],
    ['First-Pass Rate', `${{(r.first_pass_acceptance_rate * 100).toFixed(0)}}%`, 'Share of runs passing on attempt #1'],
    ['Avg Attempts', r.average_attempts_per_run, 'Mean attempts across included runs'],
    ['API Spend', `$${{r.total_api_cost_usd.toFixed(4)}}`, 'Recorded API token spend'],
    ['Human Time', `${{r.total_human_minutes.toFixed(1)}} min`, 'Recorded manual intervention minutes'],
    ['Cost / Approved', r.cost_per_approved_deliverable_usd != null ? `$${{r.cost_per_approved_deliverable_usd.toFixed(2)}}` : 'N/A', 'Effective total cost (API + human time) per approved deliverable']
  ];
  document.getElementById('overview-kpis').innerHTML = kpis.map(([lbl, val, tip]) =>
    `<div class="kpi" title="${{tip}}"><div class="kpi-label">${{lbl}}</div><div class="kpi-val">${{val}}</div></div>`
  ).join('');

  const tbody = document.getElementById('overview-runs-body');
  if (!STATE.runs.length) {{
    tbody.innerHTML = '<tr><td colspan="8" class="muted">No runs recorded yet. Open Active Workspace to start one.</td></tr>';
    return;
  }}
  tbody.innerHTML = STATE.runs.map(run => `
    <tr>
      <td class="mono">${{run.run_id}}</td>
      <td>${{badge(run.run_kind)}}</td>
      <td>${{badge(run.status)}}</td>
      <td class="mono">${{run.active_worker}}</td>
      <td class="mono">${{run.attempts.length}}</td>
      <td class="mono">${{run.total_human_minutes.toFixed(1)}}</td>
      <td>${{run.next_action}}</td>
      <td><button class="btn" onclick="openRun('${{run.run_id}}')">Open</button></td>
    </tr>
  `).join('');
}}

function openRun(runId) {{
  STATE.currentRunId = runId;
  document.getElementById('ws-run-select').value = runId;
  switchView('workspace');
  loadRunDetail(runId);
}}

function renderWorkspaceSelectors() {{
  const runSel = document.getElementById('ws-run-select');
  runSel.innerHTML = STATE.runs.length
    ? STATE.runs.map(r => `<option value="${{r.run_id}}">${{r.run_id}} [${{r.status}}]</option>`).join('')
    : '<option value="">(No runs yet)</option>';
  if (STATE.currentRunId) runSel.value = STATE.currentRunId;

  const taskSel = document.getElementById('ws-new-task');
  taskSel.innerHTML = STATE.tasks.map(t => `<option value="${{t.path}}">${{t.spec.task_id}} — ${{t.spec.title}}</option>`).join('');
}}

async function loadRunDetail(runId) {{
  if (!runId) {{
    document.getElementById('ws-empty').style.display = 'block';
    document.getElementById('ws-active').style.display = 'none';
    return;
  }}
  const detail = await api(`/api/runs/${{encodeURIComponent(runId)}}`);
  STATE.currentDetail = detail;
  const st = detail.state;
  const latest = st.attempts[st.attempts.length - 1];

  document.getElementById('ws-empty').style.display = 'none';
  document.getElementById('ws-active').style.display = 'block';

  const banner = document.getElementById('ws-next-banner');
  banner.className = 'banner ' + (st.status === 'approved' || st.status === 'verified' ? 'ok' : (st.status === 'verification_failed' || st.status === 'blocked' ? 'err' : ''));
  banner.innerHTML = `<strong>Next required action (${{st.status}}):</strong> ${{detail.next_action}}`;

  document.getElementById('ws-task-title').textContent = `${{detail.spec.title || st.task_id}} — Attempt #${{latest.attempt_number}}`;
  document.getElementById('ws-meta-line').textContent = `Worker: ${{st.active_worker}} | Kind: ${{st.run_kind}} | Impl retries: ${{st.implementation_retries_used}} | Transport retries: ${{st.transport_retries_used}}`;
  document.getElementById('ws-prompt-text').textContent = detail.prompt_text || '';

  const prov = STATE.providers.find(p => p.id === st.active_worker);
  const link = document.getElementById('btn-provider-link');
  link.href = (prov && prov.url) ? prov.url : 'https://chat.deepseek.com';

  document.getElementById('ws-artifact-hash').textContent = latest.artifact_sha256 ? `sha256:${{latest.artifact_sha256.slice(0, 16)}}` : '';
  document.getElementById('ws-artifact-preview').textContent = detail.artifact_text || '(No artifact imported for current attempt)';

  // Checks
  const checksEl = document.getElementById('ws-checks-list');
  if (!latest.checks || !latest.checks.length) {{
    checksEl.innerHTML = '<div class="muted">No verification executed for this attempt yet.</div>';
  }} else {{
    checksEl.innerHTML = latest.checks.map(c => `
      <div class="check-item">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong>${{c.name}} <span class="muted">(${{c.kind}} · ${{c.category}})</span></strong>
          ${{badge(c.status)}}
        </div>
        <div style="margin-top:4px;">${{c.message}} ${{c.file_line ? `<span class="mono muted">[${{c.file_line}}]</span>` : ''}}</div>
        ${{c.recommended_action ? `<div class="muted" style="margin-top:4px;">Recommended: ${{c.recommended_action}}</div>` : ''}}
        ${{c.raw_output ? `<details><summary>Raw diagnostic output</summary><pre class="code" style="margin-top:6px;">${{c.raw_output.replace(/</g, '&lt;')}}</pre></details>` : ''}}
      </div>
    `).join('');
  }}

  // Button states driven by state machine
  document.getElementById('btn-import-response').disabled = !['awaiting_response', 'escalated'].includes(st.status);
  document.getElementById('btn-verify').disabled = st.status !== 'artifact_imported';
  document.getElementById('btn-repair').disabled = !['verification_failed', 'blocked'].includes(st.status);
  document.getElementById('btn-transport-retry').disabled = !['verification_failed', 'blocked'].includes(st.status);
  document.getElementById('btn-approve').disabled = st.status !== 'verified';
  document.getElementById('btn-cancel-run').disabled = ['approved', 'cancelled'].includes(st.status);

  const dl = document.getElementById('btn-download-approved');
  if (st.status === 'approved') {{
    dl.style.display = 'inline-flex';
    dl.href = `/api/runs/${{encodeURIComponent(st.run_id)}}/download`;
  }} else {{
    dl.style.display = 'none';
  }}

  document.getElementById('ws-attempts-body').innerHTML = st.attempts.map(a => `
    <tr>
      <td class="mono">#${{a.attempt_number}}</td>
      <td class="mono">${{a.author_worker}}</td>
      <td class="mono">${{a.import_mode}}</td>
      <td>${{a.verified === true ? badge('passed') : (a.verified === false ? badge('failed') : (a.transport_failed ? badge('blocked') : badge('awaiting_response')))}}</td>
      <td class="mono">${{a.artifact_sha256 ? a.artifact_sha256.slice(0, 12) : '—'}}</td>
    </tr>
  `).join('');
}}

// Workspace interactions
document.getElementById('ws-run-select').addEventListener('change', (e) => {{
  STATE.currentRunId = e.target.value;
  loadRunDetail(STATE.currentRunId);
}});

document.getElementById('btn-start-run').addEventListener('click', async () => {{
  try {{
    const task_path = document.getElementById('ws-new-task').value;
    const run_kind = document.getElementById('ws-new-kind').value;
    const res = await api('/api/runs', {{ method: 'POST', body: JSON.stringify({{ task_path, run_kind }}) }});
    STATE.currentRunId = res.state.run_id;
    toast(`Started run ${{STATE.currentRunId}}`);
    await loadAll();
  }} catch (err) {{ toast(err.message); }}
}});

document.getElementById('btn-copy-prompt').addEventListener('click', async () => {{
  const text = document.getElementById('ws-prompt-text').textContent;
  await navigator.clipboard.writeText(text);
  toast('Prompt copied to clipboard.');
}});

// Drag & Drop file upload
const dz = document.getElementById('ws-dropzone');
const fi = document.getElementById('ws-file-input');
dz.addEventListener('click', () => fi.click());
dz.addEventListener('dragover', (e) => {{ e.preventDefault(); dz.classList.add('drag'); }});
dz.addEventListener('dragleave', () => dz.classList.remove('drag'));
dz.addEventListener('drop', (e) => {{
  e.preventDefault(); dz.classList.remove('drag');
  if (e.dataTransfer.files[0]) readUploadedFile(e.dataTransfer.files[0]);
}});
fi.addEventListener('change', () => {{ if (fi.files[0]) readUploadedFile(fi.files[0]); }});
function readUploadedFile(file) {{
  const reader = new FileReader();
  reader.onload = () => {{
    document.getElementById('ws-response-input').value = reader.result;
    if (/\\.(py|json|md)$/i.test(file.name)) {{
      document.getElementById('ws-import-mode').value = 'raw';
    }}
    toast(`Loaded ${{file.name}} (${{file.size}} bytes). Click Preview or Import.`);
  }};
  reader.readAsText(file);
}}

document.getElementById('btn-preview-extract').addEventListener('click', async () => {{
  if (!STATE.currentRunId) return;
  try {{
    const res = await api(`/api/runs/${{encodeURIComponent(STATE.currentRunId)}}/preview`, {{
      method: 'POST',
      body: JSON.stringify({{
        raw_text: document.getElementById('ws-response-input').value,
        import_mode: document.getElementById('ws-import-mode').value
      }})
    }});
    const r = res.report;
    let html = `<div class="banner ${{r.success && !r.corruption_suspected && !res.is_duplicate ? 'ok' : 'warn'}}">`;
    html += `<strong>Preview (${{r.mode_used}}):</strong> ${{r.success ? `SHA-256 ${{r.artifact_sha256.slice(0, 14)}}` : r.error_message}}`;
    if (res.is_duplicate) html += '<br><strong>DUPLICATE:</strong> Identical to a previous attempt in this run.';
    if (r.warnings && r.warnings.length) html += '<ul>' + r.warnings.map(w => `<li>${{w}}</li>`).join('') + '</ul>';
    html += '</div>';
    document.getElementById('ws-preview-box').innerHTML = html;
  }} catch (err) {{ toast(err.message); }}
}});

document.getElementById('btn-import-response').addEventListener('click', async () => {{
  if (!STATE.currentRunId) return;
  try {{
    await api(`/api/runs/${{encodeURIComponent(STATE.currentRunId)}}/import`, {{
      method: 'POST',
      body: JSON.stringify({{
        raw_text: document.getElementById('ws-response-input').value,
        import_mode: document.getElementById('ws-import-mode').value,
        human_minutes: parseFloat(document.getElementById('ws-human-min').value || '0'),
        author_worker: document.getElementById('ws-author-worker').value.trim() || null
      }})
    }});
    document.getElementById('ws-response-input').value = '';
    document.getElementById('ws-preview-box').innerHTML = '';
    toast('Artifact imported. Ready for verification.');
    await loadAll();
  }} catch (err) {{ toast(err.message); }}
}});

document.getElementById('btn-verify').addEventListener('click', async () => {{
  if (!STATE.currentRunId) return;
  try {{
    const res = await api(`/api/runs/${{encodeURIComponent(STATE.currentRunId)}}/verify`, {{
      method: 'POST',
      body: JSON.stringify({{ sandbox_mode: document.getElementById('ws-sandbox-mode').value }})
    }});
    toast(res.passed ? 'All deterministic checks passed.' : 'Verification failed — inspect diagnostics.');
    await loadAll();
  }} catch (err) {{ toast(err.message); }}
}});

document.getElementById('btn-repair').addEventListener('click', async () => {{
  if (!STATE.currentRunId) return;
  try {{
    const res = await api(`/api/runs/${{encodeURIComponent(STATE.currentRunId)}}/repair`, {{
      method: 'POST', body: JSON.stringify({{ transport_only: false }})
    }});
    toast(res.escalated ? 'Escalated to frontier worker.' : 'Prepared repair prompt.');
    await loadAll();
  }} catch (err) {{ toast(err.message); }}
}});

document.getElementById('btn-transport-retry').addEventListener('click', async () => {{
  if (!STATE.currentRunId) return;
  try {{
    await api(`/api/runs/${{encodeURIComponent(STATE.currentRunId)}}/repair`, {{
      method: 'POST', body: JSON.stringify({{ transport_only: true }})
    }});
    toast('Prepared transport-only retry (implementation retry preserved).');
    await loadAll();
  }} catch (err) {{ toast(err.message); }}
}});

document.getElementById('btn-approve').addEventListener('click', async () => {{
  if (!STATE.currentRunId) return;
  try {{
    await api(`/api/runs/${{encodeURIComponent(STATE.currentRunId)}}/approve`, {{ method: 'POST', body: '{{}}' }});
    toast('Deliverable approved and provenance manifest saved.');
    await loadAll();
  }} catch (err) {{ toast(err.message); }}
}});

document.getElementById('btn-cancel-run').addEventListener('click', async () => {{
  if (!STATE.currentRunId) return;
  try {{
    await api(`/api/runs/${{encodeURIComponent(STATE.currentRunId)}}/cancel`, {{
      method: 'POST', body: JSON.stringify({{ reason: 'Cancelled via dashboard' }})
    }});
    toast('Run cancelled.');
    await loadAll();
  }} catch (err) {{ toast(err.message); }}
}});

document.getElementById('btn-diff-latest').addEventListener('click', async () => {{
  if (!STATE.currentDetail) return;
  const atts = STATE.currentDetail.state.attempts.filter(a => a.extracted_artifact_file);
  if (atts.length < 2) {{ toast('Need at least 2 imported attempts to diff.'); return; }}
  const a = atts[atts.length - 2].attempt_number;
  const b = atts[atts.length - 1].attempt_number;
  const res = await api(`/api/runs/${{encodeURIComponent(STATE.currentRunId)}}/diff?a=${{a}}&b=${{b}}`);
  const pre = document.getElementById('ws-diff-output');
  pre.textContent = res.diff;
  pre.style.display = 'block';
}});

// Task Builder
const TEMPLATES = {{
  microecon: {{
    task_id: 'microecon-new-topic-v1', domain: 'academic_question_bank',
    title: 'Intermediate Microeconomics Question Generator', output_format: 'python_module',
    output_filename: 'generator.py',
    objective: 'Build a deterministic Python question generator and grader with randomized valid parameters.',
    instructions: 'Implement generate_question(seed: int) -> dict and grade_submission(question: dict, answer: float) -> dict using stdlib only.',
    acceptance_criteria: ['Deterministic for identical seeds', 'Validates all economic constraints', 'Classifies common student mistakes'],
    constraints: ['Python 3.11+ standard library only', 'No network or eval/exec'],
    default_worker: 'manual_gui:deepseek-free', escalation_worker: 'manual_gui:gemini-4-neon',
    budget: {{ max_retries: 2, max_cost_usd: 0.0, require_approval_above_usd: 0.05, max_human_minutes: 20.0 }},
    verifiers: [{{ kind: 'regex_absent', name: 'no_unsafe_eval', params: {{ pattern: '\\\\b(eval|exec|subprocess)\\\\b' }} }}]
  }},
  quant: {{
    task_id: 'quant-signal-validator-v1', domain: 'quantitative_finance',
    title: 'Look-Ahead-Free Moving Average Signal & Backtest Module', output_format: 'python_module',
    output_filename: 'signal_backtest.py',
    objective: 'Implement a causal moving-average crossover signal generator and net-of-cost backtest engine.',
    instructions: 'Ensure signal at day t uses only prices up to t-1 (zero look-ahead bias) and deducts configurable transaction_cost_bps on every position change.',
    acceptance_criteria: ['Zero look-ahead bias on future price perturbation', 'Accurate transaction cost deduction', 'Deterministic output'],
    constraints: ['Standard library only'],
    default_worker: 'manual_gui:deepseek-free', escalation_worker: 'manual_gui:gemini-4-neon',
    budget: {{ max_retries: 2, max_cost_usd: 0.0, require_approval_above_usd: 0.05, max_human_minutes: 25.0 }},
    verifiers: []
  }},
  general: {{
    task_id: 'python-utility-v1', domain: 'software_engineering',
    title: 'Python Utility Module', output_format: 'python_module', output_filename: 'utility.py',
    objective: 'Implement a clean, typed Python utility module.',
    instructions: 'Write clear functions with docstrings and type annotations.',
    acceptance_criteria: ['Parses cleanly in Python 3.11+', 'Meets all unit test assertions'],
    constraints: ['Standard library only'],
    default_worker: 'manual_gui:deepseek-free', escalation_worker: 'manual_gui:gemini-4-neon',
    budget: {{ max_retries: 2, max_cost_usd: 0.0, require_approval_above_usd: 0.05, max_human_minutes: 20.0 }},
    verifiers: []
  }}
}};

function syncFormToJson() {{
  const obj = {{
    task_id: document.getElementById('tb-id').value.trim(),
    title: document.getElementById('tb-title').value.trim(),
    domain: document.getElementById('tb-domain').value.trim() || 'general',
    objective: document.getElementById('tb-objective').value.trim(),
    output_format: document.getElementById('tb-format').value,
    output_filename: document.getElementById('tb-filename').value.trim(),
    instructions: document.getElementById('tb-instructions').value.trim(),
    acceptance_criteria: document.getElementById('tb-criteria').value.split('\\n').map(s => s.trim()).filter(Boolean),
    constraints: ['Use Python 3.11+ standard library only.'],
    default_worker: document.getElementById('tb-worker').value.trim(),
    escalation_worker: document.getElementById('tb-escalation').value.trim(),
    budget: {{
      max_retries: parseInt(document.getElementById('tb-retries').value || '2', 10),
      max_cost_usd: parseFloat(document.getElementById('tb-cost').value || '0'),
      require_approval_above_usd: 0.05,
      max_human_minutes: 25.0
    }},
    verifiers: []
  }};
  document.getElementById('tb-json').value = JSON.stringify(obj, null, 2);
}}

document.getElementById('tb-template').addEventListener('change', (e) => {{
  const t = TEMPLATES[e.target.value];
  if (!t) return;
  document.getElementById('tb-id').value = t.task_id;
  document.getElementById('tb-domain').value = t.domain;
  document.getElementById('tb-title').value = t.title;
  document.getElementById('tb-format').value = t.output_format;
  document.getElementById('tb-filename').value = t.output_filename;
  document.getElementById('tb-objective').value = t.objective;
  document.getElementById('tb-instructions').value = t.instructions;
  document.getElementById('tb-criteria').value = t.acceptance_criteria.join('\\n');
  document.getElementById('tb-worker').value = t.default_worker;
  document.getElementById('tb-escalation').value = t.escalation_worker;
  document.getElementById('tb-json').value = JSON.stringify(t, null, 2);
}});

['tb-id','tb-domain','tb-title','tb-format','tb-filename','tb-objective','tb-instructions','tb-criteria','tb-worker','tb-escalation','tb-retries','tb-cost'].forEach(id => {{
  document.getElementById(id).addEventListener('input', syncFormToJson);
}});

document.getElementById('btn-save-task').addEventListener('click', async () => {{
  syncFormToJson();
  try {{
    const spec = JSON.parse(document.getElementById('tb-json').value);
    const res = await api('/api/tasks', {{ method: 'POST', body: JSON.stringify(spec) }});
    toast(`Saved task to ${{res.path}}`);
    await loadAll();
  }} catch (err) {{ toast(err.message); }}
}});

document.getElementById('btn-save-raw-json').addEventListener('click', async () => {{
  try {{
    const spec = JSON.parse(document.getElementById('tb-json').value);
    const res = await api('/api/tasks', {{ method: 'POST', body: JSON.stringify(spec) }});
    toast(`Saved task to ${{res.path}}`);
    await loadAll();
  }} catch (err) {{ toast(err.message); }}
}});

function renderTasksList() {{
  document.getElementById('tb-existing-body').innerHTML = STATE.tasks.map(t => `
    <tr>
      <td class="mono">${{t.spec.task_id}}</td>
      <td>${{t.spec.domain}}</td>
      <td class="mono">${{t.spec.output_format}}</td>
      <td class="mono">${{t.spec.default_worker}}</td>
    </tr>
  `).join('');
}}

function renderBenchmarks(rep) {{
  document.getElementById('bm-filter-note').textContent =
    `Included: ${{rep.included_run_kinds.join(', ')}} · Excluded demo/test runs: ${{rep.excluded_demo_or_test_runs}}`;
  const tbody = document.getElementById('bm-worker-body');
  const chartWrap = document.getElementById('bm-chart-wrap');
  if (!rep.by_worker.length) {{
    tbody.innerHTML = '<tr><td colspan="9" class="muted">No real/benchmark runs recorded yet. Complete a real run to populate model analytics.</td></tr>';
    chartWrap.innerHTML = '';
    return;
  }}
  tbody.innerHTML = rep.by_worker.map(w => `
    <tr>
      <td class="mono">${{w.worker}}</td>
      <td class="mono">${{w.runs}}</td>
      <td class="mono">${{w.approved}}</td>
      <td class="mono">${{(w.first_pass_rate * 100).toFixed(0)}}%</td>
      <td class="mono">${{w.transport_failures}}</td>
      <td class="mono">${{w.impl_failures}}</td>
      <td class="mono">${{w.human_minutes.toFixed(1)}}</td>
      <td class="mono">$${{w.api_cost_usd.toFixed(4)}}</td>
      <td class="mono">${{w.cost_per_approved_usd != null ? '$' + w.cost_per_approved_usd.toFixed(2) : 'N/A'}}</td>
    </tr>
  `).join('');

  // Simple SVG bar chart when real data exists
  const maxCost = Math.max(...rep.by_worker.map(w => w.effective_cost_usd), 1);
  const h = rep.by_worker.length * 36 + 20;
  chartWrap.innerHTML = `<svg viewBox="0 0 640 ${{h}}" width="100%" style="max-width:680px;">` +
    rep.by_worker.map((w, i) => {{
      const y = i * 36 + 10;
      const bw = Math.max(4, Math.round((w.effective_cost_usd / maxCost) * 320));
      return `<text x="0" y="${{y + 16}}" font-family="monospace" font-size="12" fill="currentColor">${{w.worker.slice(0, 28)}}</text>` +
             `<rect x="230" y="${{y + 4}}" width="${{bw}}" height="16" fill="var(--accent)"/>` +
             `<text x="${{238 + bw}}" y="${{y + 16}}" font-family="monospace" font-size="12" fill="currentColor">$${{w.effective_cost_usd.toFixed(2)}}</text>`;
    }}).join('') + `</svg>`;
}}

function renderProviders() {{
  document.getElementById('providers-body').innerHTML = STATE.providers.map(p => `
    <tr>
      <td class="mono">${{p.id}}</td>
      <td>${{badge(p.mode)}}</td>
      <td><a href="${{p.url}}" target="_blank" rel="noopener noreferrer">${{p.url}}</a></td>
      <td class="mono">$${{Number(p.input_price_per_m).toFixed(2)}} / $${{Number(p.output_price_per_m).toFixed(2)}}</td>
      <td class="mono">${{p.pricing_source}}</td>
      <td>${{p.notes || ''}}</td>
    </tr>
  `).join('');
}}

function renderDeliverables() {{
  const q = (document.getElementById('deliv-search').value || '').toLowerCase();
  const approved = STATE.runs.filter(r => r.status === 'approved').filter(r =>
    !q || r.run_id.toLowerCase().includes(q) || r.task_id.toLowerCase().includes(q) || (r.approved_author_worker || '').toLowerCase().includes(q)
  );
  const tbody = document.getElementById('deliv-body');
  if (!approved.length) {{
    tbody.innerHTML = '<tr><td colspan="7" class="muted">No approved deliverables match your filter.</td></tr>';
    return;
  }}
  tbody.innerHTML = approved.map(r => `
    <tr>
      <td class="mono">${{r.run_id}}</td>
      <td class="mono">${{r.task_id}}</td>
      <td class="mono">${{r.approved_author_worker || r.active_worker}}</td>
      <td>${{badge(r.run_kind)}}</td>
      <td class="mono">${{(r.approved_artifact_sha256 || '').slice(0, 14)}}</td>
      <td class="mono">${{r.updated_at_utc}}</td>
      <td><a class="btn" href="/api/runs/${{encodeURIComponent(r.run_id)}}/download">Download</a></td>
    </tr>
  `).join('');
}}

async function loadDoctor() {{
  const d = await api('/api/doctor');
  const b = document.getElementById('doctor-banner');
  b.innerHTML = d.sandbox.available
    ? `<div class="banner ok"><strong>Docker Sandbox Available:</strong> Server v${{d.sandbox.server_version}}. Select Docker isolation in Verification Center for untrusted code.</div>`
    : `<div class="banner warn"><strong>Reduced Isolation Notice:</strong> ${{d.sandbox.warning}}</div>`;
  const rows = [
    ['Orchestrator Version', d.orchestrator_version],
    ['Python Version', d.python_version],
    ['Platform', d.platform],
    ['Runs Storage Directory', `${{d.runs_dir}} (${{d.storage_kb}} KB)`],
    ['Git Available', String(d.git_available)],
    ['Sandbox Mode', d.sandbox.mode],
    ['Supported Verifiers', d.verifiers_supported.join(', ')]
  ];
  document.querySelector('#doctor-table tbody').innerHTML = rows.map(([k, v]) => `<tr><th>${{k}}</th><td class="mono">${{v}}</td></tr>`).join('');
}}

document.getElementById('include-demo-toggle').addEventListener('change', loadAll);
document.getElementById('hourly-rate').addEventListener('change', loadAll);
document.getElementById('refresh-all').addEventListener('click', () => {{ loadAll(); loadDoctor(); toast('Refreshed.'); }});
document.getElementById('deliv-search').addEventListener('input', renderDeliverables);

loadAll();
loadDoctor();
</script>
</body>
</html>
"""
