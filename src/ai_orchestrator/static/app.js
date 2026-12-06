/* ai-orchestrator v0.3.0 local control plane — zero-dependency, XSS-safe DOM client */
(() => {
  "use strict";

  const TOKEN =
    document.querySelector('meta[name="orchestrator-token"]')?.getAttribute("content") || "";

  const state = {
    view: "overview",
    runs: [],
    tasks: [],
    providers: [],
    priors: null,
    activeRunId: null,
    activeDetail: null,
    recommendations: null,
    timerStartMs: null,
    timerHandle: null,
    sse: null,
  };

  const VIEW_META = {
    overview: ["Overview", "Verification-first orchestration with benchmark-guided model routing."],
    workspace: ["Active Workspace", "Follow the 4-step rail: Prepare, Import, Verify, Approve."],
    tasks: ["Task Builder", "Create verifiable task specs or start from a proven starter pack."],
    benchmarks: ["Models & Benchmarks", "Compare verified local cost-per-approved-deliverable against editable public priors."],
    deliverables: ["Deliverables & Health", "Download approved artifacts with SHA-256 provenance and inspect sandbox health."],
  };

  const STARTER_TEMPLATES = {
    python_unit: {
      task_id: "rate-limiter-01",
      domain: "coding",
      title: "Token-Bucket Rate Limiter (Unit-Tested)",
      output_format: "python_module",
      output_filename: "rate_limiter.py",
      objective: "Implement a deterministic token-bucket RateLimiter class using stdlib only.",
      instructions: "Implement RateLimiter(capacity, refill_rate_per_sec) with allow(tokens=1.0, now=None) -> bool and tokens_available(now=None) -> float.",
      acceptance_criteria: ["Passes deterministic burst and refill tests", "Uses Python standard library only", "Never allows negative capacity or tokens"],
    },
    sql_validation: {
      task_id: "sql-cohort-01",
      domain: "sql",
      title: "Monthly Revenue Cohort SQL Query",
      output_format: "markdown",
      output_filename: "query.sql",
      objective: "Write a clean SQLite-compatible SELECT query aggregating net revenue by month.",
      instructions: "Return a single SQL query calculating month, order_count, and net_revenue excluding refunded orders, ordered chronologically.",
      acceptance_criteria: ["Valid SQLite syntax", "Excludes status = 'refunded'", "Matches expected cohort totals"],
    },
    json_extraction: {
      task_id: "invoice-json-01",
      domain: "json",
      title: "Structured Invoice JSON Extraction",
      output_format: "json",
      output_filename: "invoice.json",
      objective: "Extract invoice metadata, line items, and verified subtotal/tax/total into strict JSON.",
      instructions: "Return a JSON object with keys invoice_number, vendor, currency, line_items, subtotal, tax, and total.",
      acceptance_criteria: ["Strict RFC 8259 JSON", "All required keys present", "subtotal + tax == total within 0.01"],
    },
    microecon: {
      task_id: "microecon-cd-01",
      domain: "microeconomics",
      title: "Cobb-Douglas Consumer Optimization Generator",
      output_format: "python_module",
      output_filename: "cobb_douglas_generator.py",
      objective: "Generate and grade deterministic Cobb-Douglas utility maximization problems.",
      instructions: "Implement generate_question(seed, difficulty='standard') and grade_submission(question, student_x, student_y, tol=1e-2).",
      acceptance_criteria: ["Satisfies MRS = Px/Py and budget identity", "Classifies budget_violation, swapped_weights, wrong_ratio"],
    },
    quant: {
      task_id: "quant-sma-01",
      domain: "quant_finance",
      title: "SMA Crossover Backtest Engine (No Look-Ahead)",
      output_format: "python_module",
      output_filename: "sma_backtest.py",
      objective: "Implement a causal SMA crossover backtester with explicit transaction costs.",
      instructions: "Implement run_sma_backtest(prices, short_window=5, long_window=20, fee_bps=10.0) returning equity curve and Sharpe.",
      acceptance_criteria: ["Zero look-ahead bias", "Respects warmup window", "Applies fee_bps on every position change"],
    },
    general: {
      task_id: "brief-01",
      domain: "general",
      title: "Structured Executive Brief",
      output_format: "markdown",
      output_filename: "brief.md",
      objective: "Produce a concise decision memo with risks, costs, and recommended action.",
      instructions: "Write a clear Markdown memo under 400 words with sections: Decision, Key Evidence, Risks, Next Step.",
      acceptance_criteria: ["Non-empty Markdown", "Includes all four required headings"],
    },
  };

  /* DOM helpers (XSS-safe: textContent + createElement only) */
  const $ = (id) => document.getElementById(id);

  function el(tag, attrs = {}, text = "") {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") node.className = v;
      else if (k === "dataset") Object.assign(node.dataset, v);
      else node.setAttribute(k, String(v));
    }
    if (text !== "") node.textContent = String(text);
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  let toastTimer = null;
  function showToast(message) {
    const t = $("toast");
    t.textContent = message;
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove("show"), 2600);
  }

  async function api(path, method = "GET", body = null) {
    const headers = { "Content-Type": "application/json" };
    if (method !== "GET") headers["X-Orchestrator-Token"] = TOKEN;
    const res = await fetch(path, {
      method,
      headers,
      body: body !== null ? JSON.stringify(body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
    return data;
  }

  function statusBadgeClass(status) {
    if (status === "approved" || status === "verified") return "badge badge-ok";
    if (status === "verification_failed" || status === "blocked" || status === "cancelled") return "badge badge-danger";
    if (status === "escalated" || status === "artifact_imported") return "badge badge-warn";
    return "badge badge-info";
  }

  /* Mode & Theme Persistence */
  function applyUiMode(mode) {
    const safe = mode === "pro" ? "pro" : "simple";
    document.documentElement.dataset.uiMode = safe;
    localStorage.setItem("ai_orch_ui_mode", safe);
    $("mode-simple").classList.toggle("active", safe === "simple");
    $("mode-pro").classList.toggle("active", safe === "pro");
  }

  function applyTheme(theme) {
    const safe = theme === "dark" ? "dark" : "light";
    document.documentElement.dataset.theme = safe;
    localStorage.setItem("ai_orch_theme", safe);
  }

  function switchView(viewName) {
    state.view = viewName;
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.view === viewName));
    const target = $(`view-${viewName}`);
    if (target) target.classList.add("active");
    const [title, sub] = VIEW_META[viewName] || ["Dashboard", ""];
    $("view-title").textContent = title;
    $("view-subtitle").textContent = sub;
  }

  /* Automatic Human-Time Stopwatch */
  function startStopwatch() {
    if (state.timerStartMs !== null) return;
    state.timerStartMs = Date.now();
    $("ws-stopwatch-dot").classList.add("running");
    state.timerHandle = setInterval(updateStopwatchLabel, 1000);
    updateStopwatchLabel();
  }

  function stopStopwatch(fillInput = true) {
    if (state.timerStartMs === null) return;
    const elapsedSec = Math.max(5, Math.round((Date.now() - state.timerStartMs) / 1000));
    clearInterval(state.timerHandle);
    state.timerHandle = null;
    state.timerStartMs = null;
    $("ws-stopwatch-dot").classList.remove("running");
    const mins = Math.max(0.1, Math.round((elapsedSec / 60) * 10) / 10);
    if (fillInput) $("ws-human-min").value = String(mins);
    $("ws-stopwatch-label").textContent = `Tracked: ${mins}m`;
  }

  function updateStopwatchLabel() {
    if (state.timerStartMs === null) return;
    const sec = Math.floor((Date.now() - state.timerStartMs) / 1000);
    const m = Math.floor(sec / 60);
    const s = String(sec % 60).padStart(2, "0");
    $("ws-stopwatch-label").textContent = `Timer: ${m}m ${s}s`;
  }

  /* Stepper Animation */
  function updateStepper(status) {
    const steps = Array.from(document.querySelectorAll("#ws-stepper-steps .step"));
    const fill = $("ws-stepper-fill");
    fill.className = "stepper-fill";
    steps.forEach((s) => s.classList.remove("done", "current", "error"));

    const map = {
      awaiting_response: { idx: 0, pct: 18, cls: "" },
      escalated: { idx: 0, pct: 25, cls: "warn" },
      blocked: { idx: 1, pct: 35, cls: "danger", err: 1 },
      artifact_imported: { idx: 1, pct: 50, cls: "" },
      verification_failed: { idx: 2, pct: 68, cls: "danger", err: 2 },
      verified: { idx: 2, pct: 82, cls: "ok" },
      approved: { idx: 3, pct: 100, cls: "ok" },
      cancelled: { idx: 0, pct: 0, cls: "danger" },
    };
    const cfg = map[status] || { idx: -1, pct: 0, cls: "" };
    fill.style.width = `${cfg.pct}%`;
    if (cfg.cls) fill.classList.add(cfg.cls);

    steps.forEach((stepEl, i) => {
      if (status === "approved") {
        stepEl.classList.add("done");
      } else if (cfg.err === i) {
        stepEl.classList.add("error");
      } else if (i < cfg.idx) {
        stepEl.classList.add("done");
      } else if (i === cfg.idx) {
        stepEl.classList.add("current");
      }
    });
  }

  /* Data Loading */
  function queryParams() {
    const includeDemo = $("include-demo-toggle").checked ? "1" : "0";
    const hourlyRate = Number($("hourly-rate").value || 25);
    return { includeDemo, hourlyRate };
  }

  async function loadAll() {
    try {
      const { includeDemo, hourlyRate } = queryParams();
      const [ov, tasksRes, provRes, priorsRes, docRes] = await Promise.all([
        api(`/api/overview?include_demo=${includeDemo}&hourly_rate=${hourlyRate}`),
        api("/api/tasks"),
        api("/api/providers"),
        api("/api/priors"),
        api("/api/doctor"),
      ]);
      state.runs = ov.runs || [];
      state.tasks = tasksRes.tasks || [];
      state.providers = provRes.providers || [];
      state.priors = priorsRes;

      renderOverview(ov);
      renderTaskSelectors();
      renderProviderSelectors();
      renderBenchmarks(ov.report);
      renderPriors(priorsRes);
      renderProviders(state.providers);
      renderDeliverables(state.runs);
      renderDoctor(docRes);

      if (!state.activeRunId && state.runs.length > 0) {
        state.activeRunId = state.runs[0].run_id;
      }
      if (state.activeRunId) {
        await loadRunDetail(state.activeRunId);
      }
      await refreshWorkspaceRecommendations();
    } catch (err) {
      showToast(`Load error: ${err.message}`);
    }
  }

  function renderOverview(ov) {
    const r = ov.report;
    const kpiWrap = $("overview-kpis");
    clear(kpiWrap);
    const kpis = [
      ["Approved Runs", String(r.approved_runs), `${r.total_runs} tracked real/benchmark runs`],
      ["First-Pass Rate", `${Math.round((r.first_pass_acceptance_rate || 0) * 100)}%`, `Acceptance ${Math.round((r.acceptance_rate || 0) * 100)}%`],
      [
        "Cost / Approved",
        r.cost_per_approved_deliverable_usd != null ? `$${r.cost_per_approved_deliverable_usd.toFixed(2)}` : "—",
        `$${(r.total_api_cost_usd || 0).toFixed(3)} API + ${r.total_human_minutes || 0} min`,
      ],
      ["Active Queue", String(ov.counts.active), `${ov.counts.pending_human} awaiting human action`],
    ];
    for (const [label, val, sub] of kpis) {
      const c = el("div", { class: "kpi-card" });
      c.append(
        el("div", { class: "kpi-label" }, label),
        el("div", { class: "kpi-value" }, val),
        el("div", { class: "kpi-sub" }, sub)
      );
      kpiWrap.appendChild(c);
    }

    const tbody = $("overview-runs-body");
    clear(tbody);
    if (!state.runs.length) {
      const tr = el("tr");
      const td = el("td", { colspan: "8", class: "muted" }, "No runs yet. Open Active Workspace to start from a recommended model.");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    for (const run of state.runs) {
      const tr = el("tr");
      tr.append(
        el("td", { class: "mono" }, run.run_id),
        el("td", { class: "pro-only" }, run.run_kind),
        (() => {
          const td = el("td");
          td.appendChild(el("span", { class: statusBadgeClass(run.status) }, run.status));
          return td;
        })(),
        el("td", {}, run.active_worker),
        el("td", {}, String((run.attempts || []).length)),
        el("td", {}, String(run.total_human_minutes || 0)),
        el("td", { class: "muted" }, run.next_action || ""),
        (() => {
          const td = el("td");
          const btn = el("button", { type: "button", class: "btn btn-ghost" }, "Open");
          btn.addEventListener("click", () => {
            state.activeRunId = run.run_id;
            switchView("workspace");
            loadRunDetail(run.run_id);
          });
          td.appendChild(btn);
          return td;
        })()
      );
      tbody.appendChild(tr);
    }
  }

  function renderTaskSelectors() {
    const sel = $("ws-new-task");
    const prev = sel.value;
    clear(sel);
    for (const t of state.tasks) {
      const opt = el("option", { value: t.path }, `${t.spec.title} (${t.spec.domain})`);
      sel.appendChild(opt);
    }
    if (prev && Array.from(sel.options).some((o) => o.value === prev)) sel.value = prev;

    const runSel = $("ws-run-select");
    clear(runSel);
    if (!state.runs.length) {
      runSel.appendChild(el("option", { value: "" }, "No runs yet"));
    } else {
      for (const r of state.runs) {
        runSel.appendChild(el("option", { value: r.run_id }, `${r.run_id} [${r.status}]`));
      }
      if (state.activeRunId) runSel.value = state.activeRunId;
    }

    const tbody = $("tb-existing-body");
    clear(tbody);
    for (const t of state.tasks) {
      const tr = el("tr");
      tr.append(
        el("td", { class: "mono" }, t.spec.task_id),
        el("td", {}, t.spec.domain),
        el("td", {}, t.spec.output_format),
        el("td", {}, t.spec.default_worker),
        (() => {
          const td = el("td");
          const b = el("button", { type: "button", class: "btn btn-ghost" }, "Use");
          b.addEventListener("click", () => {
            $("ws-new-task").value = t.path;
            switchView("workspace");
            refreshWorkspaceRecommendations();
          });
          td.appendChild(b);
          return td;
        })()
      );
      tbody.appendChild(tr);
    }
  }

  function renderProviderSelectors() {
    for (const id of ["ws-new-worker", "tb-worker", "tb-escalation"]) {
      const sel = $(id);
      const prev = sel.value;
      clear(sel);
      for (const p of state.providers) {
        sel.appendChild(el("option", { value: p.id }, `${p.label} (${p.mode})`));
      }
      if (prev && Array.from(sel.options).some((o) => o.value === prev)) {
        sel.value = prev;
      } else if (id === "tb-escalation" && state.providers.length > 1) {
        sel.value = state.providers[1].id;
      }
    }
  }

  /* Smart Model Recommender Strip */
  async function refreshWorkspaceRecommendations() {
    const selectedPath = $("ws-new-task").value;
    const taskObj = state.tasks.find((t) => t.path === selectedPath);
    const domain = taskObj?.spec?.domain || "general";
    const maxCost = taskObj?.spec?.budget?.max_cost_usd ?? 0.0;
    const { includeDemo, hourlyRate } = queryParams();

    const rec = await api(
      `/api/recommendations?domain=${encodeURIComponent(domain)}&max_cost=${maxCost}&hourly_rate=${hourlyRate}&include_demo=${includeDemo}&top_k=3`
    );
    state.recommendations = rec;
    $("ws-rec-domain-badge").textContent = `domain: ${rec.domain} (${rec.domain_bucket})`;
    $("ws-rec-meta").textContent = `Top 3 picks · priors as of ${rec.as_of} · local ledger overrides after ${rec.min_local_runs_for_override}+ real runs`;

    const wrap = $("ws-rec-cards");
    clear(wrap);
    const currentWorker = $("ws-new-worker").value || rec.recommended_primary;

    rec.models.forEach((m, idx) => {
      const card = el("div", {
        class: `rec-card${m.id === currentWorker ? " selected" : ""}`,
      });
      card.style.animationDelay = `${idx * 45}ms`;

      const top = el("div", { class: "rec-card-top" });
      top.append(
        el("strong", {}, `#${idx + 1} ${m.label}`),
        el("span", { class: m.rating_source === "local_verified" ? "badge badge-ok" : "badge badge-info" }, `${m.score}/100`)
      );

      const bar = el("div", { class: "rec-score-bar" });
      const fill = el("div", { class: "rec-score-fill" });
      fill.style.width = `${m.score}%`;
      bar.appendChild(fill);

      const pills = el("div", { class: "rec-pills" });
      pills.append(
        el("span", { class: "badge" }, m.source_badge),
        el("span", { class: "badge" }, m.cost_tier.replace("_", " ")),
        el("span", { class: "badge" }, m.mode)
      );

      card.append(top, bar, el("p", { class: "rec-reason" }, m.reason), pills);
      card.addEventListener("click", () => {
        $("ws-new-worker").value = m.id;
        wrap.querySelectorAll(".rec-card").forEach((c) => c.classList.remove("selected"));
        card.classList.add("selected");
        showToast(`Selected ${m.label}`);
      });
      wrap.appendChild(card);
    });
  }

  /* Active Run Detail */
  async function loadRunDetail(runId) {
    if (!runId) return;
    const detail = await api(`/api/runs/${encodeURIComponent(runId)}`);
    state.activeDetail = detail;
    const st = detail.state;
    const latest = (st.attempts || [])[st.attempts.length - 1];

    $("ws-run-select").value = st.run_id;
    $("ws-status-pill").className = statusBadgeClass(st.status);
    $("ws-status-pill").textContent = st.status;
    $("ws-next-text").textContent = detail.next_action;
    updateStepper(st.status);

    $("ws-meta-line").textContent = `Run ${st.run_id} · Task ${st.task_id} · Active Model: ${st.active_worker} · Attempt #${latest ? latest.attempt_number : 0}`;
    $("ws-prompt-text").textContent = detail.prompt_text || "(No prompt available)";
    $("ws-author-worker").placeholder = st.active_worker;

    // Provider link + Auto-Run visibility
    const prov = state.providers.find((p) => p.id === st.active_worker);
    const link = $("btn-provider-link");
    link.href = prov?.url || "https://chat.deepseek.com";
    link.textContent = prov ? `Open ${prov.label}` : "Open Model";

    const isAutomated = prov && prov.mode === "automated";
    const canAutoRun = isAutomated && ["awaiting_response", "escalated"].includes(st.status);
    $("btn-auto-run").classList.toggle("hidden", !canAutoRun);

    // Button states
    const canImport = ["awaiting_response", "escalated"].includes(st.status);
    const canVerify = st.status === "artifact_imported";
    const canRepair = ["verification_failed", "blocked"].includes(st.status);
    const canApprove = st.status === "verified";
    $("btn-import-response").disabled = !canImport;
    $("btn-verify").disabled = !canVerify;
    $("btn-repair").disabled = !canRepair;
    $("btn-transport-retry").disabled = !canRepair;
    $("btn-approve").disabled = !canApprove;
    $("btn-cancel-run").disabled = st.status === "approved" || st.status === "cancelled";

    const dlBtn = $("btn-download-approved");
    if (st.status === "approved") {
      dlBtn.classList.remove("hidden");
      dlBtn.href = `/api/runs/${encodeURIComponent(st.run_id)}/download`;
    } else {
      dlBtn.classList.add("hidden");
    }

    // Artifact preview
    $("ws-artifact-hash").textContent = latest?.artifact_sha256 ? `SHA-256: ${latest.artifact_sha256}` : "SHA-256: —";
    $("ws-artifact-preview").textContent = detail.artifact_text || "No extracted artifact yet.";

    // Verification checks
    const checksWrap = $("ws-checks-list");
    clear(checksWrap);
    const checks = latest?.checks || [];
    if (!checks.length) {
      checksWrap.appendChild(el("p", { class: "muted" }, "No verification checks run on this attempt yet."));
    } else {
      checks.forEach((c, idx) => {
        const item = el("div", { class: `check-item ${c.status}` });
        item.style.animationDelay = `${idx * 40}ms`;
        const head = el("div", { class: "check-head" });
        const title = c.file_line ? `${c.name} (${c.file_line})` : c.name;
        head.append(
          el("span", {}, title),
          el("span", { class: c.status === "passed" ? "badge badge-ok" : c.status === "skipped" ? "badge badge-warn" : "badge badge-danger" }, c.status.toUpperCase())
        );
        item.append(head, el("p", { class: "check-msg" }, c.message));
        if (c.status !== "passed" && c.recommended_action) {
          item.appendChild(el("p", { class: "check-action" }, `Next: ${c.recommended_action}`));
        }
        checksWrap.appendChild(item);
      });
    }

    // Attempts table
    const abody = $("ws-attempts-body");
    clear(abody);
    for (const a of st.attempts || []) {
      const tr = el("tr");
      const statusLabel = a.verified === true ? "verified" : a.verified === false ? (a.transport_failed ? "transport_failed" : "failed") : a.extracted_artifact_file ? "imported" : "awaiting";
      tr.append(
        el("td", {}, `#${a.attempt_number}`),
        el("td", {}, a.author_worker || a.worker),
        el("td", {}, a.import_mode || "—"),
        el("td", {}, statusLabel),
        el("td", { class: "mono" }, a.artifact_sha256 ? a.artifact_sha256.slice(0, 12) : "—")
      );
      abody.appendChild(tr);
    }
  }

  function renderBenchmarks(report) {
    $("bm-filter-note").textContent = `Included kinds: ${(report.included_run_kinds || []).join(", ")} · Excluded demo/test runs: ${report.excluded_demo_or_test_runs || 0}`;
    const chart = $("bm-chart-wrap");
    const tbody = $("bm-worker-body");
    clear(chart);
    clear(tbody);

    const workers = report.by_worker || [];
    if (!workers.length) {
      chart.appendChild(el("p", { class: "muted" }, "Complete a real run to populate verified local model benchmarks."));
      return;
    }
    for (const w of workers) {
      const pct = Math.round((w.acceptance_rate || 0) * 100);
      const row = el("div", { class: "bar-row" });
      const track = el("div", { class: "bar-track" });
      const fill = el("div", { class: "bar-fill" });
      fill.style.width = `${pct}%`;
      track.appendChild(fill);
      row.append(el("span", {}, w.worker), track, el("span", { class: "mono" }, `${pct}% (${w.approved}/${w.runs})`));
      chart.appendChild(row);

      const tr = el("tr");
      tr.append(
        el("td", {}, w.worker),
        el("td", {}, String(w.runs)),
        el("td", {}, String(w.approved)),
        el("td", {}, `${Math.round((w.first_pass_rate || 0) * 100)}%`),
        el("td", {}, String(w.transport_failures)),
        el("td", {}, String(w.impl_failures)),
        el("td", {}, String(w.human_minutes)),
        el("td", {}, `$${(w.api_cost_usd || 0).toFixed(4)}`),
        el("td", {}, w.cost_per_approved_usd != null ? `$${w.cost_per_approved_usd.toFixed(2)}` : "—")
      );
      tbody.appendChild(tr);
    }
  }

  function renderPriors(catalog) {
    if (!catalog) return;
    $("priors-meta").textContent = `As of ${catalog.as_of || "unknown"} · ${catalog.source_note || ""}`;
    $("priors-json-editor").value = JSON.stringify(catalog, null, 2);
    const tbody = $("priors-table-body");
    clear(tbody);
    for (const m of catalog.models || []) {
      const r = m.ratings || {};
      const tr = el("tr");
      tr.append(
        el("td", {}, m.label || m.id),
        el("td", {}, m.mode || "manual"),
        el("td", {}, (m.cost_tier || "").replace("_", " ")),
        el("td", { class: "mono" }, String(r.coding ?? "—")),
        el("td", { class: "mono" }, String(r.quant_math ?? "—")),
        el("td", { class: "mono" }, String(r.structured_json ?? "—")),
        el("td", { class: "mono" }, String(r.writing_general ?? "—"))
      );
      tbody.appendChild(tr);
    }
  }

  function renderProviders(providers) {
    const tbody = $("providers-body");
    clear(tbody);
    for (const p of providers) {
      const tr = el("tr");
      tr.append(
        el("td", { class: "mono" }, p.id),
        el("td", {}, p.mode),
        el("td", { class: "mono" }, p.base_url || p.url || "—"),
        el("td", {}, `$${Number(p.input_price_per_m || 0).toFixed(2)}`),
        el("td", {}, `$${Number(p.output_price_per_m || 0).toFixed(2)}`)
      );
      tbody.appendChild(tr);
    }
  }

  function renderDeliverables(runs) {
    const q = ($("deliv-search").value || "").trim().toLowerCase();
    const tbody = $("deliv-body");
    clear(tbody);
    const approved = runs.filter((r) => {
      if (r.status !== "approved") return false;
      if (!q) return true;
      return [r.run_id, r.task_id, r.approved_author_worker || r.active_worker].join(" ").toLowerCase().includes(q);
    });
    if (!approved.length) {
      const tr = el("tr");
      tr.appendChild(el("td", { colspan: "7", class: "muted" }, "No approved deliverables match your filter."));
      tbody.appendChild(tr);
      return;
    }
    for (const r of approved) {
      const tr = el("tr");
      const dl = el("a", { class: "btn btn-ghost", href: `/api/runs/${encodeURIComponent(r.run_id)}/download` }, "Download");
      tr.append(
        el("td", { class: "mono" }, r.run_id),
        el("td", {}, r.task_id),
        el("td", {}, r.approved_author_worker || r.active_worker),
        el("td", {}, r.run_kind),
        el("td", { class: "mono" }, (r.approved_artifact_sha256 || "").slice(0, 12)),
        el("td", { class: "muted" }, r.updated_at_utc || ""),
        (() => {
          const td = el("td");
          td.appendChild(dl);
          return td;
        })()
      );
      tbody.appendChild(tr);
    }
  }

  function renderDoctor(doc) {
    const banner = $("doctor-banner");
    clear(banner);
    const ok = Boolean(doc.sandbox?.available);
    banner.appendChild(
      el(
        "span",
        {},
        ok
          ? `Docker sandbox available (${doc.sandbox.mode}).`
          : doc.sandbox?.warning || "Docker not detected; Python verifiers run in isolated subprocess mode."
      )
    );
    const tbody = $("doctor-table");
    clear(tbody);
    const rows = [
      ["Version", `v${doc.orchestrator_version}`],
      ["Python", doc.python_version],
      ["Platform", doc.platform],
      ["Runs Directory", `${doc.runs_dir} (${doc.storage_kb} KB)`],
      ["Git Available", String(doc.git_available)],
      ["Sandbox Mode", doc.sandbox?.mode || "subprocess"],
    ];
    for (const [k, v] of rows) {
      const tr = el("tr");
      tr.append(el("th", {}, k), el("td", { class: "mono" }, v));
      tbody.appendChild(tr);
    }
  }

  /* Task Builder Helpers */
  function buildTaskJsonFromForm() {
    return {
      task_id: $("tb-id").value.trim() || "custom-task-01",
      domain: $("tb-domain").value,
      title: $("tb-title").value.trim() || "Custom Task",
      output_format: $("tb-format").value,
      output_filename: $("tb-filename").value.trim() || "output.py",
      objective: $("tb-objective").value.trim() || "Produce verified output.",
      instructions: $("tb-instructions").value.trim() || "Follow acceptance criteria.",
      acceptance_criteria: $("tb-criteria").value.split("\n").map((s) => s.trim()).filter(Boolean),
      default_worker: $("tb-worker").value || "manual_gui:deepseek-free",
      escalation_worker: $("tb-escalation").value || "manual_gui:gemini-4-neon",
      budget: {
        max_retries: Number($("tb-retries").value || 2),
        max_cost_usd: Number($("tb-cost").value || 0),
        require_approval_above_usd: 0.05,
        max_human_minutes: 30.0,
      },
      verifiers: [],
    };
  }

  function syncTaskJsonPreview() {
    $("tb-json").value = JSON.stringify(buildTaskJsonFromForm(), null, 2);
  }

  /* Live SSE Stream */
  function connectSse() {
    if (typeof EventSource === "undefined") return;
    if (state.sse) state.sse.close();
    const es = new EventSource("/api/events");
    state.sse = es;
    es.onopen = () => $("sse-dot").classList.add("live");
    es.onerror = () => $("sse-dot").classList.remove("live");
    es.addEventListener("run_updated", () => {
      loadAll();
    });
    es.addEventListener("priors_updated", () => {
      loadAll();
    });
  }

  /* Event Wiring */
  function bindEvents() {
    document.querySelectorAll(".nav-btn").forEach((b) =>
      b.addEventListener("click", () => switchView(b.dataset.view))
    );
    $("btn-go-workspace").addEventListener("click", () => switchView("workspace"));
    $("mode-simple").addEventListener("click", () => applyUiMode("simple"));
    $("mode-pro").addEventListener("click", () => applyUiMode("pro"));
    $("theme-toggle").addEventListener("click", () => {
      applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
    });
    $("refresh-all").addEventListener("click", () => loadAll().then(() => showToast("Refreshed")));
    $("include-demo-toggle").addEventListener("change", loadAll);
    $("hourly-rate").addEventListener("change", loadAll);

    // Keyboard shortcuts 1-5 (when not typing in an input/textarea)
    document.addEventListener("keydown", (ev) => {
      if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName || "")) return;
      const views = ["overview", "workspace", "tasks", "benchmarks", "deliverables"];
      const idx = Number(ev.key) - 1;
      if (idx >= 0 && idx < views.length) switchView(views[idx]);
    });

    $("ws-new-task").addEventListener("change", refreshWorkspaceRecommendations);
    $("ws-run-select").addEventListener("change", (ev) => {
      state.activeRunId = ev.target.value;
      loadRunDetail(state.activeRunId);
    });

    $("btn-start-run").addEventListener("click", async () => {
      try {
        const taskPath = $("ws-new-task").value;
        if (!taskPath) return showToast("Select a task first.");
        const res = await api("/api/runs", "POST", {
          task_path: taskPath,
          worker: $("ws-new-worker").value || undefined,
          run_kind: $("ws-new-kind").value || "real",
        });
        state.activeRunId = res.state.run_id;
        $("ws-response-input").value = "";
        showToast(`Started run ${state.activeRunId}`);
        await loadAll();
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btn-copy-prompt").addEventListener("click", async () => {
      const txt = $("ws-prompt-text").textContent || "";
      if (!txt) return;
      try {
        await navigator.clipboard.writeText(txt);
      } catch {
        // Fallback when clipboard API is unavailable
      }
      const btn = $("btn-copy-prompt");
      btn.classList.remove("btn-pulse");
      void btn.offsetWidth;
      btn.classList.add("btn-pulse");
      startStopwatch();
      showToast("Prompt copied — timer started");
    });

    $("btn-provider-link").addEventListener("click", () => startStopwatch());

    // Drag and drop file import
    const dz = $("ws-dropzone");
    const fi = $("ws-file-input");
    dz.addEventListener("click", () => fi.click());
    dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("dragover"); });
    dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
    dz.addEventListener("drop", async (e) => {
      e.preventDefault();
      dz.classList.remove("dragover");
      const file = e.dataTransfer?.files?.[0];
      if (!file) return;
      $("ws-response-input").value = await file.text();
      $("ws-import-mode").value = "raw";
      showToast(`Loaded ${file.name} (Raw mode)`);
    });
    fi.addEventListener("change", async () => {
      const file = fi.files?.[0];
      if (!file) return;
      $("ws-response-input").value = await file.text();
      $("ws-import-mode").value = "raw";
      showToast(`Loaded ${file.name} (Raw mode)`);
    });

    $("btn-preview-extract").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      try {
        const res = await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/preview`, "POST", {
          raw_text: $("ws-response-input").value,
          import_mode: $("ws-import-mode").value,
        });
        const box = $("ws-preview-box");
        box.classList.remove("hidden");
        box.textContent = res.report.success
          ? `Ready (${res.report.mode_used}) · SHA-256 ${res.report.artifact_sha256.slice(0, 12)}${res.is_duplicate ? " [DUPLICATE]" : ""}`
          : `Extraction failed: ${res.report.error_message}`;
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btn-import-response").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      stopStopwatch(true);
      try {
        await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/import`, "POST", {
          raw_text: $("ws-response-input").value,
          import_mode: $("ws-import-mode").value,
          human_minutes: Number($("ws-human-min").value || 1.5),
          author_worker: $("ws-author-worker").value.trim() || undefined,
        });
        $("ws-preview-box").classList.add("hidden");
        showToast("Attempt imported — ready for verification");
        await loadAll();
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btn-verify").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      try {
        const res = await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/verify`, "POST", {
          sandbox_mode: $("ws-sandbox-mode").value,
        });
        showToast(res.passed ? "All verification checks passed!" : "Verification failed — review checks");
        await loadAll();
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btn-auto-run").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      try {
        showToast("Running automated verify/repair loop...");
        const res = await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/auto-run`, "POST", {
          sandbox_mode: $("ws-sandbox-mode").value,
          approve_spend: true,
        });
        showToast(`Auto-run finished: ${res.state.status}`);
        await loadAll();
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btn-repair").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      try {
        const res = await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/repair`, "POST", {
          transport_only: false,
        });
        showToast(res.escalated ? `Escalated to ${res.state.active_worker}` : "Repair prompt generated");
        await loadAll();
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btn-transport-retry").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      try {
        await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/repair`, "POST", {
          transport_only: true,
        });
        showToast("Transport retry prepared (no model retry consumed)");
        await loadAll();
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btn-approve").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      try {
        await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/approve`, "POST", {});
        showToast("Deliverable approved with SHA-256 provenance!");
        await loadAll();
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btn-cancel-run").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      try {
        await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/cancel`, "POST", {});
        showToast("Run cancelled");
        await loadAll();
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btn-diff-latest").addEventListener("click", async () => {
      if (!state.activeDetail) return;
      const atts = state.activeDetail.state.attempts || [];
      if (atts.length < 2) return showToast("Need at least 2 imported attempts to diff.");
      try {
        const a = atts[atts.length - 2].attempt_number;
        const b = atts[atts.length - 1].attempt_number;
        const res = await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/diff?a=${a}&b=${b}`);
        const viewer = $("ws-diff-output");
        clear(viewer);
        viewer.classList.remove("hidden");
        for (const line of (res.diff || "").split("\n")) {
          let cls = "diff-line";
          if (line.startsWith("+") && !line.startsWith("+++")) cls += " diff-add";
          else if (line.startsWith("-") && !line.startsWith("---")) cls += " diff-del";
          else if (line.startsWith("@@")) cls += " diff-hunk";
          viewer.appendChild(el("div", { class: cls }, line || " "));
        }
      } catch (err) {
        showToast(err.message);
      }
    });

    // Task Builder
    $("tb-template").addEventListener("change", (ev) => {
      const tpl = STARTER_TEMPLATES[ev.target.value];
      if (!tpl) return;
      $("tb-id").value = tpl.task_id;
      $("tb-domain").value = tpl.domain;
      $("tb-title").value = tpl.title;
      $("tb-format").value = tpl.output_format;
      $("tb-filename").value = tpl.output_filename;
      $("tb-objective").value = tpl.objective;
      $("tb-instructions").value = tpl.instructions;
      $("tb-criteria").value = tpl.acceptance_criteria.join("\n");
      syncTaskJsonPreview();
      showToast(`Loaded template: ${tpl.title}`);
    });

    $("tb-form").addEventListener("input", syncTaskJsonPreview);
    $("tb-form").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      try {
        await api("/api/tasks", "POST", buildTaskJsonFromForm());
        showToast("Task specification saved!");
        await loadAll();
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btn-tb-recommend").addEventListener("click", async () => {
      try {
        const domain = $("tb-domain").value;
        const maxCost = Number($("tb-cost").value || 0);
        const rec = await api(`/api/recommendations?domain=${encodeURIComponent(domain)}&max_cost=${maxCost}&top_k=3`);
        $("tb-worker").value = rec.recommended_primary;
        $("tb-escalation").value = rec.recommended_escalation;
        syncTaskJsonPreview();
        showToast(`Picked ${rec.recommended_primary} (escalation: ${rec.recommended_escalation})`);
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btn-save-raw-json").addEventListener("click", async () => {
      try {
        const parsed = JSON.parse($("tb-json").value);
        await api("/api/tasks", "POST", parsed);
        showToast("Raw JSON task saved!");
        await loadAll();
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btn-save-priors").addEventListener("click", async () => {
      try {
        const parsed = JSON.parse($("priors-json-editor").value);
        await api("/api/priors", "POST", parsed);
        showToast("Benchmark priors updated!");
        await loadAll();
      } catch (err) {
        showToast(err.message);
      }
    });

    $("deliv-search").addEventListener("input", () => renderDeliverables(state.runs));
    $("btn-doctor-recheck").addEventListener("click", async () => {
      renderDoctor(await api("/api/doctor"));
      showToast("Diagnostics refreshed");
    });
  }

  /* Boot */
  applyTheme(localStorage.getItem("ai_orch_theme") || "light");
  applyUiMode(localStorage.getItem("ai_orch_ui_mode") || "simple");
  bindEvents();
  syncTaskJsonPreview();
  loadAll();
  connectSse();
})();
