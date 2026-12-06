/* ai-orchestrator v0.4.0 local control plane — zero-dependency, XSS-safe DOM + SVG client */
(() => {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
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
    tierFilter: "all",
    quickType: "auto",
    quickGoal: "max_quality",
    timerStartMs: null,
    timerHandle: null,
    sse: null,
    tutStep: 0,
  };

  /* Crisp 1.5px-stroke Lucide-style SVG paths (zero external dependencies) */
  const ICONS = {
    grid: ["M3 3h7v7H3z", "M14 3h7v7h-7z", "M14 14h7v7h-7z", "M3 14h7v7H3z"],
    play: ["M6 4l14 8-14 8V4z"],
    layers: ["M12 2L2 7l10 5 10-5-10-5z", "M2 17l10 5 10-5", "M2 12l10 5 10-5"],
    chart: ["M3 3v18h18", "M7 15l4-4 3 3 5-6"],
    shield: ["M12 2l8 4v6c0 5-3.5 9-8 10-4.5-1-8-5-8-10V6l8-4z", "M9 12l2 2 4-4"],
    help: ["M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z", "M9.5 9a2.5 2.5 0 0 1 5 0c0 2-2.5 2-2.5 4", "M12 17h.01"],
    theme: ["M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z"],
    refresh: ["M21 12a9 9 0 1 1-2.6-6.4", "M21 3v6h-6"],
    sparkles: ["M12 3l1.8 4.8L19 9.5l-5.2 1.7L12 16l-1.8-4.8L5 9.5l5.2-1.7L12 3z"],
    trophy: ["M8 21h8", "M12 17v4", "M7 4h10v5a5 5 0 0 1-10 0V4z", "M7 6H4v2a3 3 0 0 0 3 3", "M17 6h3v2a3 3 0 0 1-3 3"],
    copy: ["M9 9h11v11H9z", "M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1"],
    check: ["M20 6L9 17l-5-5"],
    external: ["M14 3h7v7", "M10 14L21 3", "M21 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5"],
    upload: ["M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4", "M17 8l-5-5-5 5", "M12 3v12"],
    download: ["M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4", "M7 10l5 5 5-5", "M12 15V3"],
    leaf: ["M11 20A7 7 0 0 1 4 13C4 7 11 3 20 3c0 9-4 17-9 17z", "M9 15l6-6"],
  };

  const TUTORIAL_STEPS = [
    {
      icon: "trophy",
      title: "1. Pick a Task & Best-Quadrant Model",
      body: "Choose what you want created (code, SQL, JSON, math, or a brief). Our 4-Quadrant Benchmark automatically recommends the highest-ROI model for that domain—and tells you the exact model to pick in the chat.",
    },
    {
      icon: "copy",
      title: "2. Copy Prompt or Click Auto-Run",
      body: "For free web chats (DeepSeek-R1, Gemini 2.5 Flash, Claude 3.7 Sonnet, GPT-4o), click Copy Prompt and paste the reply back. For local Ollama or APIs, click Auto-Run & Escalate to let the engine run hands-free.",
    },
    {
      icon: "shield",
      title: "3. Automatic Deterministic Verification",
      body: "Imported answers are never blindly trusted or auto-executed. Click Run Verification to run real syntax, safety, and domain unit tests. If anything fails, we generate a targeted repair prompt automatically.",
    },
    {
      icon: "chart",
      title: "4. Build Your Own AI Benchmark",
      body: "Every real or benchmark run updates your private 4-Quadrant Matrix. After 3+ runs, your own verified Quality & Cost-per-Approved-Deliverable scores automatically override public priors.",
    },
  ];

  const VIEW_META = {
    overview: ["Overview", "Verification-first AI orchestration with our own 4-Quadrant benchmark."],
    workspace: ["Active Workspace", "Follow the 4-step rail: Prepare, Import, Verify, Approve."],
    tasks: ["Task Builder", "Create verifiable task specs or start from a proven starter pack."],
    benchmarks: ["Benchmarks & 4-Quadrant Matrix", "Compare Quality vs. Efficiency and run our built-in 5-task Benchmark Suite."],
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

  /* XSS-safe DOM + SVG helpers */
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

  function svgEl(tag, attrs = {}) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
    return node;
  }

  function buildIcon(name) {
    const svg = svgEl("svg", {
      viewBox: "0 0 24 24",
      fill: "none",
      stroke: "currentColor",
      "stroke-width": "1.75",
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
      "aria-hidden": "true",
    });
    for (const d of ICONS[name] || ICONS.sparkles) {
      svg.appendChild(svgEl("path", { d }));
    }
    return svg;
  }

  function hydrateIcons() {
    document.querySelectorAll("[data-icon]").forEach((slot) => {
      clear(slot);
      slot.appendChild(buildIcon(slot.dataset.icon));
    });
    const mark = $("brand-mark");
    if (mark) {
      clear(mark);
      mark.appendChild(buildIcon("shield"));
    }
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
    toastTimer = setTimeout(() => t.classList.remove("show"), 2800);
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

  function quadrantBadgeClass(q) {
    if (q === "champion") return "badge badge-ok";
    if (q === "heavy_hitter") return "badge badge-info";
    if (q === "fast_draft") return "badge badge-warn";
    return "badge badge-danger";
  }

  /* Mode & Theme */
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
    if (viewName === "benchmarks") refreshQuadrantChart();
  }

  /* Contextual ? Tooltip Popovers */
  function bindTooltips() {
    const pop = $("tip-popover");
    const show = (btn) => {
      const text = btn.dataset.tip;
      if (!text) return;
      pop.textContent = text;
      pop.classList.remove("hidden");
      const rect = btn.getBoundingClientRect();
      const left = Math.min(window.innerWidth - 310, Math.max(12, rect.left - 20));
      const top = rect.bottom + 8 + pop.offsetHeight > window.innerHeight ? rect.top - pop.offsetHeight - 8 : rect.bottom + 8;
      pop.style.left = `${left}px`;
      pop.style.top = `${Math.max(12, top)}px`;
    };
    const hide = () => pop.classList.add("hidden");
    document.querySelectorAll(".tip-btn").forEach((btn) => {
      btn.addEventListener("mouseenter", () => show(btn));
      btn.addEventListener("focus", () => show(btn));
      btn.addEventListener("mouseleave", hide);
      btn.addEventListener("blur", hide);
      btn.addEventListener("click", (e) => { e.stopPropagation(); show(btn); });
    });
    document.addEventListener("click", hide);
  }

  /* Interactive 4-Step Beginner Tutorial */
  function renderTutorialStep() {
    const step = TUTORIAL_STEPS[state.tutStep];
    $("tut-step-badge").textContent = `Step ${state.tutStep + 1} of ${TUTORIAL_STEPS.length}`;
    $("tut-title").textContent = step.title;
    $("tut-body").textContent = step.body;
    const ill = $("tut-illustration");
    clear(ill);
    ill.appendChild(buildIcon(step.icon));

    const dots = $("tut-dots");
    clear(dots);
    TUTORIAL_STEPS.forEach((_, idx) => {
      dots.appendChild(el("span", { class: `tut-dot${idx === state.tutStep ? " active" : ""}` }));
    });
    $("tut-prev").disabled = state.tutStep === 0;
    $("tut-next").textContent = state.tutStep === TUTORIAL_STEPS.length - 1 ? "Get Started" : "Next";
  }

  function openTutorial() {
    state.tutStep = 0;
    renderTutorialStep();
    $("tutorial-backdrop").classList.remove("hidden");
  }

  function closeTutorial() {
    $("tutorial-backdrop").classList.add("hidden");
    localStorage.setItem("ai_orch_seen_tutorial", "1");
  }

  /* 30-Second Guided Demo */
  async function launchInteractiveDemo() {
    try {
      closeTutorial();
      const res = await api("/api/demo", "POST", {});
      state.activeRunId = res.state.run_id;
      switchView("workspace");
      await loadAll();
      if (res.sample_output) {
        $("ws-response-input").value = res.sample_output;
      }
      showToast("Demo ready! Click Import Attempt -> Run Verification -> Approve.");
    } catch (err) {
      showToast(`Demo error: ${err.message}`);
    }
  }

  /* Stopwatch */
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
    $("ws-stopwatch-label").textContent = `Timer: ${Math.floor(sec / 60)}m ${String(sec % 60).padStart(2, "0")}s`;
  }

  /* Stepper */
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
      if (status === "approved") stepEl.classList.add("done");
      else if (cfg.err === i) stepEl.classList.add("error");
      else if (i < cfg.idx) stepEl.classList.add("done");
      else if (i === cfg.idx) stepEl.classList.add("current");
    });
  }

  /* Data Loading */
  function queryParams() {
    return {
      includeDemo: $("include-demo-toggle").checked ? "1" : "0",
      hourlyRate: Number($("hourly-rate").value || 25),
    };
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
      renderDeliverables(state.runs);
      renderDoctor(docRes);

      if (!state.activeRunId && state.runs.length > 0) state.activeRunId = state.runs[0].run_id;
      if (state.activeRunId) await loadRunDetail(state.activeRunId);
      await refreshWorkspaceRecommendations();
      await refreshQuadrantChart();
      await refreshQuickModelPreview();
    } catch (err) {
      showToast(`Load error: ${err.message}`);
    }
  }

  function renderOverview(ov) {
    const r = ov.report;
    const kpiWrap = $("overview-kpis");
    clear(kpiWrap);
    const avoidedPct = Math.round((r.escalations_avoided_rate || 0) * 100);
    const kpis = [
      ["Approved Runs", String(r.approved_runs), `${r.total_runs} tracked real/benchmark runs`, "check"],
      ["First-Pass Rate", `${Math.round((r.first_pass_acceptance_rate || 0) * 100)}%`, `Acceptance ${Math.round((r.acceptance_rate || 0) * 100)}%`, "trophy"],
      [
        "Cost / Approved",
        r.cost_per_approved_deliverable_usd != null ? `$${r.cost_per_approved_deliverable_usd.toFixed(2)}` : "—",
        `$${(r.total_api_cost_usd || 0).toFixed(3)} API + ${r.total_human_minutes || 0} min`,
        "chart",
      ],
      ["Green AI Efficiency", `${avoidedPct}%`, "Solved without frontier escalation", "leaf"],
    ];
    for (const [label, val, sub, icoName] of kpis) {
      const c = el("div", { class: "kpi-card" });
      const top = el("div", { class: "kpi-top" });
      const ico = el("span", { class: "ico" });
      ico.appendChild(buildIcon(icoName));
      top.append(el("div", { class: "kpi-label" }, label), ico);
      c.append(top, el("div", { class: "kpi-value" }, val), el("div", { class: "kpi-sub" }, sub));
      kpiWrap.appendChild(c);
    }

    const empty = $("overview-empty");
    const wrap = $("overview-table-wrap");
    const tbody = $("overview-runs-body");
    clear(tbody);

    if (!state.runs.length) {
      wrap.classList.add("hidden");
      empty.classList.remove("hidden");
      clear(empty);
      empty.append(
        buildIcon("sparkles"),
        el("h4", {}, "Your workspace is ready"),
        el("p", {}, "Try our 30-second interactive demo to see deterministic verification in action, or pick a Best-Quadrant model in Active Workspace.")
      );
      const demoBtn = el("button", { type: "button", class: "btn btn-primary" }, "Try 30-Second Demo");
      demoBtn.addEventListener("click", launchInteractiveDemo);
      empty.appendChild(demoBtn);
      return;
    }

    empty.classList.add("hidden");
    wrap.classList.remove("hidden");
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
      sel.appendChild(el("option", { value: t.path }, `${t.spec.title} (${t.spec.domain})`));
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

    const listWrap = $("tb-existing-list");
    if (listWrap) {
      clear(listWrap);
      for (const t of state.tasks) {
        const prov = state.providers.find((p) => p.id === t.spec.default_worker);
        const modelLabel = prov ? prov.label : t.spec.default_worker.replace(/^[^:]+:/, "");
        const row = el("div", { class: "task-row" });
        const info = el("div", { class: "task-row-info" });
        const meta = el("div", { class: "task-row-meta" });
        meta.append(
          el("span", { class: "badge badge-info" }, t.spec.domain),
          el("span", { class: "badge" }, t.spec.output_format),
          el("span", { class: "muted" }, modelLabel)
        );
        info.append(el("div", { class: "task-row-title" }, t.spec.title || t.spec.task_id), meta);

        const launchBtn = el("button", { type: "button", class: "btn btn-soft" }, "Launch");
        launchBtn.addEventListener("click", () => {
          $("ws-new-task").value = t.path;
          switchView("workspace");
          refreshWorkspaceRecommendations();
        });
        row.append(info, launchBtn);
        listWrap.appendChild(row);
      }
    }
  }

  function renderProviderSelectors() {
    for (const id of ["ws-new-worker", "tb-worker", "tb-escalation", "bm-suite-worker"]) {
      const sel = $(id);
      if (!sel) continue;
      const prev = sel.value;
      clear(sel);
      for (const p of state.providers) {
        sel.appendChild(el("option", { value: p.id }, `${p.label} (${p.mode})`));
      }
      if (prev && Array.from(sel.options).some((o) => o.value === prev)) {
        sel.value = prev;
      } else if (id === "tb-escalation" && state.providers.length > 2) {
        sel.value = state.providers[2].id;
      }
    }
  }

  /* Best-Quadrant Model Recommender Strip */
  async function refreshWorkspaceRecommendations() {
    const selectedPath = $("ws-new-task").value;
    const taskObj = state.tasks.find((t) => t.path === selectedPath);
    const domain = taskObj?.spec?.domain || "general";
    const maxCost = taskObj?.spec?.budget?.max_cost_usd ?? 0.0;
    const { includeDemo, hourlyRate } = queryParams();

    const rec = await api(
      `/api/recommendations?domain=${encodeURIComponent(domain)}&max_cost=${maxCost}&hourly_rate=${hourlyRate}&include_demo=${includeDemo}&cost_tier=${encodeURIComponent(state.tierFilter)}&top_k=4`
    );
    state.recommendations = rec;
    $("ws-rec-meta").textContent = `Domain: ${rec.domain} · Best Quadrant Champion: ${rec.recommended_primary}`;

    const wrap = $("ws-rec-cards");
    clear(wrap);
    const currentWorker = $("ws-new-worker").value || rec.recommended_primary;

    if (!rec.models.length) {
      wrap.appendChild(el("p", { class: "muted" }, "No models match this cost tier filter. Switch to All."));
      return;
    }

    rec.models.forEach((m, idx) => {
      const card = el("div", { class: `rec-card${m.id === currentWorker ? " selected" : ""}` });
      card.style.animationDelay = `${idx * 40}ms`;

      const top = el("div", { class: "rec-card-top" });
      const chip = el("div", { class: "brand-chip" });
      const mono = el("span", { class: "monogram" }, (m.provider_brand || "AI").slice(0, 2).toUpperCase());
      mono.style.background = m.brand_color || "#2563eb";
      chip.append(mono, el("strong", {}, m.label));
      top.append(chip, el("span", { class: quadrantBadgeClass(m.quadrant) }, `${m.quality_score}Q · ${m.efficiency_score}E`));

      const bar = el("div", { class: "rec-score-bar" });
      const fill = el("div", { class: `rec-score-fill${m.quadrant === "champion" ? " champ" : ""}` });
      fill.style.width = `${m.quality_score}%`;
      bar.appendChild(fill);

      const pills = el("div", { class: "rec-pills" });
      pills.append(
        el("span", { class: quadrantBadgeClass(m.quadrant) }, m.quadrant_label),
        el("span", { class: "badge" }, m.source_badge),
        el("span", { class: "badge" }, m.reasoning_tier)
      );

      card.append(top, bar, el("p", { class: "rec-reason" }, m.reason));
      if (m.web_picker_hint) card.appendChild(el("p", { class: "rec-hint" }, m.web_picker_hint));
      card.appendChild(pills);

      card.addEventListener("click", () => {
        $("ws-new-worker").value = m.id;
        wrap.querySelectorAll(".rec-card").forEach((c) => c.classList.remove("selected"));
        card.classList.add("selected");
        showToast(`Selected ${m.label}`);
      });
      wrap.appendChild(card);
    });
  }

  /* Interactive 4-Quadrant SVG Scatter Plot */
  async function refreshQuadrantChart() {
    const domain = $("bm-domain-select").value || "coding";
    const { includeDemo, hourlyRate } = queryParams();
    const rec = await api(
      `/api/recommendations?domain=${encodeURIComponent(domain)}&max_cost=10&hourly_rate=${hourlyRate}&include_demo=${includeDemo}&top_k=20`
    );

    // Freshness guard update
    const fBadge = $("freshness-badge");
    const fNote = $("freshness-note");
    if (rec.priors_stale) {
      fBadge.className = "badge badge-warn";
      fBadge.textContent = `Stale (${rec.prior_age_days}d)`;
      fNote.textContent = `Cold-start priors are ${rec.prior_age_days} days old (as of ${rec.as_of}). Run our Benchmark Suite or refresh model_priors.json.`;
    } else {
      fBadge.className = "badge badge-ok";
      fBadge.textContent = `Fresh (${rec.as_of})`;
      fNote.textContent = `Priors dated ${rec.as_of} (${rec.prior_age_days ?? 0} days old). Automated monthly GitHub Action keeps this current.`;
    }

    // Populate 16-model catalog table with live quadrant labels
    renderCatalogTable(rec.models);
    if (state.priors) $("priors-json-editor").value = JSON.stringify(state.priors, null, 2);

    const host = $("quadrant-svg-host");
    const tip = $("quadrant-tooltip");
    clear(host);

    const W = 560;
    const H = 340;
    const pad = { l: 48, r: 20, t: 24, b: 36 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;

    const xScale = (eff) => pad.l + (Math.max(40, Math.min(100, eff)) - 40) / 60 * pw;
    const yScale = (qual) => pad.t + (1 - (Math.max(65, Math.min(100, qual)) - 65) / 35) * ph;

    const xSplit = xScale(rec.efficiency_threshold || 80);
    const ySplit = yScale(rec.quality_threshold || 85);

    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "4-Quadrant AI Benchmark Matrix" });

    // Best Quadrant highlight (Top-Right: Champions)
    svg.appendChild(svgEl("rect", {
      x: xSplit, y: pad.t, width: pad.l + pw - xSplit, height: ySplit - pad.t,
      fill: "#10b981", "fill-opacity": "0.10",
    }));

    // Split lines
    svg.appendChild(svgEl("line", { x1: xSplit, y1: pad.t, x2: xSplit, y2: pad.t + ph, stroke: "#94a3b8", "stroke-dasharray": "4 4", "stroke-width": "1" }));
    svg.appendChild(svgEl("line", { x1: pad.l, y1: ySplit, x2: pad.l + pw, y2: ySplit, stroke: "#94a3b8", "stroke-dasharray": "4 4", "stroke-width": "1" }));

    // Quadrant Labels
    const addLabel = (x, y, text, fill, anchor = "start") => {
      const t = svgEl("text", { x, y, fill, "font-size": "10.5", "font-weight": "600", "text-anchor": anchor });
      t.textContent = text;
      svg.appendChild(t);
    };
    addLabel(pad.l + pw - 6, pad.t + 14, "BEST QUADRANT (CHAMPIONS)", "#059669", "end");
    addLabel(pad.l + 6, pad.t + 14, "HEAVY HITTERS (ESCALATION)", "#2563eb", "start");
    addLabel(pad.l + pw - 6, pad.t + ph - 8, "FAST DRAFTS", "#d97706", "end");
    addLabel(pad.l + 6, pad.t + ph - 8, "LOW ROI", "#64748b", "start");

    // Axes
    addLabel(pad.l + pw / 2, H - 8, "Efficiency & Affordability (Higher = Faster / Cheaper / Local) ->", "#64748b", "middle");
    const yLbl = svgEl("text", { x: 14, y: pad.t + ph / 2, fill: "#64748b", "font-size": "10.5", "font-weight": "600", "text-anchor": "middle", transform: `rotate(-90 14 ${pad.t + ph / 2})` });
    yLbl.textContent = "Verified Quality Score ->";
    svg.appendChild(yLbl);

    // Plot model dots
    for (const m of rec.models) {
      const cx = xScale(m.efficiency_score);
      const cy = yScale(m.quality_score);
      const isChamp = m.id === rec.recommended_primary;
      if (isChamp) {
        svg.appendChild(svgEl("circle", { cx, cy, r: 12, fill: m.brand_color || "#059669", "fill-opacity": "0.22" }));
      }
      const dot = svgEl("circle", {
        cx, cy, r: isChamp ? 7 : 5.5,
        fill: m.brand_color || "#2563eb",
        stroke: "#ffffff",
        "stroke-width": "1.8",
        class: "quadrant-dot",
      });
      dot.addEventListener("mouseenter", () => {
        clear(tip);
        tip.classList.remove("hidden");
        tip.append(
          el("strong", {}, m.label),
          el("div", { class: "muted" }, `${m.quadrant_label}`),
          el("div", { class: "mono" }, `Quality: ${m.quality_score} · Efficiency: ${m.efficiency_score}`),
          el("div", { class: "muted" }, m.source_badge),
          el("div", { class: "muted" }, m.web_picker_hint || "")
        );
      });
      dot.addEventListener("mouseleave", () => tip.classList.add("hidden"));
      dot.addEventListener("click", () => {
        $("ws-new-worker").value = m.id;
        switchView("workspace");
        refreshWorkspaceRecommendations();
        showToast(`Selected ${m.label} from 4-Quadrant Matrix`);
      });
      svg.appendChild(dot);
    }

    host.appendChild(svg);
    $("quadrant-caption").textContent = `Auto-Pick Primary: ${rec.recommended_primary} (${rec.recommended_primary_quadrant}) · Escalation: ${rec.recommended_escalation}`;
  }

  function renderCatalogTable(models) {
    const tbody = $("priors-table-body");
    clear(tbody);
    for (const m of models) {
      const r = m.ratings || {};
      const tr = el("tr");
      tr.append(
        el("td", {}, m.label),
        el("td", {}, (m.cost_tier || "").replace("_", " ")),
        (() => {
          const td = el("td");
          td.appendChild(el("span", { class: quadrantBadgeClass(m.quadrant) }, m.quadrant_label));
          return td;
        })(),
        el("td", { class: "mono" }, String(r.coding ?? "—")),
        el("td", { class: "mono" }, String(r.quant_math ?? "—")),
        el("td", { class: "mono" }, String(r.structured_json ?? "—")),
        el("td", { class: "mono" }, String(r.writing_general ?? "—")),
        el("td", { class: "mono" }, String(m.efficiency_score ?? "—"))
      );
      tbody.appendChild(tr);
    }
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

    // Show exact Web Picker Hint for active model
    const priorEntry = (state.priors?.models || []).find((m) => m.id === st.active_worker);
    const hintEl = $("ws-picker-hint");
    if (priorEntry?.web_picker_hint) {
      hintEl.textContent = `Model hint: ${priorEntry.web_picker_hint}`;
      hintEl.classList.remove("hidden");
    } else {
      hintEl.classList.add("hidden");
    }

    const prov = state.providers.find((p) => p.id === st.active_worker);
    $("btn-provider-link").href = prov?.url || "https://chat.deepseek.com";
    $("btn-provider-label").textContent = prov ? `Open ${prov.label}` : "Open Model";

    const isAutomated = prov && prov.mode === "automated";
    $("btn-auto-run").classList.toggle("hidden", !(isAutomated && ["awaiting_response", "escalated"].includes(st.status)));

    $("btn-import-response").disabled = !["awaiting_response", "escalated"].includes(st.status);
    $("btn-verify").disabled = st.status !== "artifact_imported";
    $("btn-repair").disabled = !["verification_failed", "blocked"].includes(st.status);
    $("btn-transport-retry").disabled = !["verification_failed", "blocked"].includes(st.status);
    $("btn-approve").disabled = st.status !== "verified";
    $("btn-cancel-run").disabled = st.status === "approved" || st.status === "cancelled";

    const dlBtn = $("btn-download-approved");
    if (st.status === "approved") {
      dlBtn.classList.remove("hidden");
      dlBtn.href = `/api/runs/${encodeURIComponent(st.run_id)}/download`;
    } else {
      dlBtn.classList.add("hidden");
    }

    $("ws-artifact-hash").textContent = latest?.artifact_sha256 ? `SHA-256: ${latest.artifact_sha256}` : "SHA-256: —";
    $("ws-artifact-preview").textContent = detail.artifact_text || "No extracted artifact yet.";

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
        head.append(
          el("span", {}, c.file_line ? `${c.name} (${c.file_line})` : c.name),
          el("span", { class: c.status === "passed" ? "badge badge-ok" : c.status === "skipped" ? "badge badge-warn" : "badge badge-danger" }, c.status.toUpperCase())
        );
        item.append(head, el("p", { class: "check-msg" }, c.message));
        if (c.status !== "passed" && c.recommended_action) {
          item.appendChild(el("p", { class: "check-action" }, `Next: ${c.recommended_action}`));
        }
        checksWrap.appendChild(item);
      });
    }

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
      chart.appendChild(el("p", { class: "muted" }, "Run our Built-In Benchmark Suite or complete a real run to populate verified local metrics."));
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
        (() => { const td = el("td"); td.appendChild(dl); return td; })()
      );
      tbody.appendChild(tr);
    }
  }

  function renderDoctor(doc) {
    const banner = $("doctor-banner");
    clear(banner);
    const ok = Boolean(doc.sandbox?.available);
    banner.appendChild(
      el("span", {}, ok ? `Docker sandbox available (${doc.sandbox.mode}).` : doc.sandbox?.warning || "Docker not detected; Python verifiers run in isolated subprocess mode.")
    );
    const tbody = $("doctor-table");
    clear(tbody);
    for (const [k, v] of [
      ["Version", `v${doc.orchestrator_version}`],
      ["Python", doc.python_version],
      ["Platform", doc.platform],
      ["Runs Directory", `${doc.runs_dir} (${doc.storage_kb} KB)`],
      ["Git Available", String(doc.git_available)],
      ["Sandbox Mode", doc.sandbox?.mode || "subprocess"],
    ]) {
      const tr = el("tr");
      tr.append(el("th", {}, k), el("td", { class: "mono" }, v));
      tbody.appendChild(tr);
    }
  }

  function inferDomainAndFormat(promptText, chosenType) {
    if (chosenType && chosenType !== "auto") {
      if (chosenType === "sql") return { domain: "sql", format: "markdown", ext: ".sql" };
      if (chosenType === "json") return { domain: "json", format: "json", ext: ".json" };
      if (chosenType === "quant_finance") return { domain: "quant_finance", format: "python_module", ext: ".py" };
      if (chosenType === "general") return { domain: "general", format: "markdown", ext: ".md" };
      return { domain: "coding", format: "python_module", ext: ".py" };
    }
    const low = (promptText || "").toLowerCase();
    if (/\b(sql|sqlite|postgres|select |query|cohort|table)\b/.test(low)) return { domain: "sql", format: "markdown", ext: ".sql" };
    if (/\b(json|schema|extract|invoice|payload|api response)\b/.test(low)) return { domain: "json", format: "json", ext: ".json" };
    if (/\b(backtest|sharpe|cobb|douglas|quant|portfolio|math|equation|finance)\b/.test(low)) return { domain: "quant_finance", format: "python_module", ext: ".py" };
    if (/\b(memo|brief|essay|report|blog|article|markdown|summary|email)\b/.test(low)) return { domain: "general", format: "markdown", ext: ".md" };
    return { domain: "coding", format: "python_module", ext: ".py" };
  }

  function slugify(text) {
    return (text || "task").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 28) || "quick_task";
  }

  function defaultCriteriaFor(domain, format) {
    if (format === "json") return ["Strict RFC 8259 valid JSON", "Includes all requested fields with accurate values"];
    if (domain === "sql") return ["Valid read-only SELECT SQL query", "Matches requested aggregations and filters"];
    if (format === "python_module") return ["Clean, runnable Python 3.11+ syntax", "No unsafe eval/exec/network calls", "Handles edge cases cleanly"];
    return ["Clear, structured, complete Markdown output", "Directly answers the objective without filler"];
  }

  function buildTaskJsonFromForm() {
    const quickPrompt = ($("tb-quick-prompt")?.value || "").trim();
    const inferred = inferDomainAndFormat(quickPrompt, state.quickType);
    const domain = $("tb-customize-drawer")?.open ? $("tb-domain").value : inferred.domain;
    const format = $("tb-customize-drawer")?.open ? $("tb-format").value : inferred.format;
    const ext = format === "json" ? ".json" : format === "python_module" ? ".py" : domain === "sql" ? ".sql" : ".md";
    const shortTitle = quickPrompt ? quickPrompt.split(/[.!?\n]/)[0].trim().slice(0, 64) : "Custom Task";
    const slug = slugify(shortTitle);
    const maxCost = state.quickGoal === "free_only" ? 0.0 : Number($("tb-cost").value || 0.5);
    const rawCriteria = $("tb-criteria").value.split("\n").map((s) => s.trim()).filter(Boolean);

    const verifiers = [];
    if (format === "python_module") {
      verifiers.push({ kind: "regex_absent", name: "no_unsafe_calls", params: { pattern: "\\b(eval|exec|subprocess)\\b" } });
    } else if (domain === "sql") {
      verifiers.push({ kind: "regex_absent", name: "read_only_sql_guard", params: { pattern: "\\b(DROP|DELETE|UPDATE|INSERT|ALTER)\\b" } });
    }

    return {
      task_id: $("tb-id").value.trim() || `${slug}_v1`,
      domain,
      title: $("tb-title").value.trim() || shortTitle,
      output_format: format,
      output_filename: $("tb-filename").value.trim() || `${slug}${ext}`,
      objective: $("tb-objective").value.trim() || quickPrompt || "Produce a verified high-quality deliverable.",
      instructions: $("tb-instructions").value.trim() || quickPrompt || "Follow all acceptance criteria with maximum accuracy.",
      acceptance_criteria: rawCriteria.length ? rawCriteria : defaultCriteriaFor(domain, format),
      default_worker: $("tb-worker").value || "manual_gui:claude-3.7-sonnet",
      escalation_worker: $("tb-escalation").value || "manual_gui:openai-o3",
      budget: {
        max_retries: Number($("tb-retries").value || 2),
        max_cost_usd: maxCost,
        require_approval_above_usd: state.quickGoal === "max_quality" ? 0.5 : 0.05,
        max_human_minutes: 30.0,
      },
      verifiers,
    };
  }

  async function refreshQuickModelPreview() {
    try {
      const quickPrompt = ($("tb-quick-prompt")?.value || "").trim();
      const inferred = inferDomainAndFormat(quickPrompt, state.quickType);
      const maxCost = state.quickGoal === "free_only" ? 0 : 1.0;
      const rec = await api(`/api/recommendations?domain=${encodeURIComponent(inferred.domain)}&max_cost=${maxCost}&goal=${encodeURIComponent(state.quickGoal)}&top_k=3`);
      if ($("tb-worker")) $("tb-worker").value = rec.recommended_primary;
      if ($("tb-escalation")) $("tb-escalation").value = rec.recommended_escalation;
      const primaryObj = rec.models.find((m) => m.id === rec.recommended_primary) || rec.models[0];
      const badge = $("tb-picked-badge");
      if (badge && primaryObj) badge.textContent = `Auto-Model: ${primaryObj.label} (${primaryObj.quality_score}Q)`;
      const meta = $("tb-auto-meta");
      if (meta) meta.textContent = `Detected: ${inferred.domain} (${inferred.format}) · Escalation: ${rec.recommended_escalation}`;
      syncTaskJsonPreview();
    } catch {}
  }

  function syncTaskJsonPreview() {
    $("tb-json").value = JSON.stringify(buildTaskJsonFromForm(), null, 2);
  }

  function connectSse() {
    if (typeof EventSource === "undefined") return;
    if (state.sse) state.sse.close();
    const es = new EventSource("/api/events");
    state.sse = es;
    es.onopen = () => $("sse-dot").classList.add("live");
    es.onerror = () => $("sse-dot").classList.remove("live");
    es.addEventListener("run_updated", () => loadAll());
    es.addEventListener("priors_updated", () => loadAll());
  }

  function bindEvents() {
    document.querySelectorAll(".nav-btn").forEach((b) => b.addEventListener("click", () => switchView(b.dataset.view)));
    $("btn-go-workspace").addEventListener("click", () => switchView("workspace"));
    $("btn-go-benchmarks").addEventListener("click", () => switchView("benchmarks"));
    $("btn-try-demo").addEventListener("click", launchInteractiveDemo);
    $("btn-open-tutorial").addEventListener("click", openTutorial);
    $("tut-skip").addEventListener("click", closeTutorial);
    $("tut-demo").addEventListener("click", launchInteractiveDemo);
    $("tut-prev").addEventListener("click", () => { if (state.tutStep > 0) { state.tutStep--; renderTutorialStep(); } });
    $("tut-next").addEventListener("click", () => {
      if (state.tutStep < TUTORIAL_STEPS.length - 1) { state.tutStep++; renderTutorialStep(); }
      else closeTutorial();
    });

    $("mode-simple").addEventListener("click", () => applyUiMode("simple"));
    $("mode-pro").addEventListener("click", () => applyUiMode("pro"));
    $("theme-toggle").addEventListener("click", () => applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
    $("refresh-all").addEventListener("click", () => loadAll().then(() => showToast("Refreshed")));
    $("include-demo-toggle").addEventListener("change", loadAll);
    $("hourly-rate").addEventListener("change", loadAll);
    $("bm-domain-select").addEventListener("change", refreshQuadrantChart);

    document.querySelectorAll("#ws-tier-filters .pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.tierFilter = pill.dataset.tier || "all";
        document.querySelectorAll("#ws-tier-filters .pill").forEach((p) => p.classList.toggle("active", p === pill));
        refreshWorkspaceRecommendations();
      });
    });

    $("btn-autopick-best").addEventListener("click", () => {
      if (!state.recommendations) return;
      const best = state.recommendations.recommended_primary;
      $("ws-new-worker").value = best;
      refreshWorkspaceRecommendations();
      showToast(`Auto-picked Best Quadrant Champion: ${best}`);
    });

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
      } catch (err) { showToast(err.message); }
    });

    $("btn-copy-prompt").addEventListener("click", async () => {
      const txt = $("ws-prompt-text").textContent || "";
      if (!txt) return;
      try { await navigator.clipboard.writeText(txt); } catch {}
      const btn = $("btn-copy-prompt");
      const ico = $("ico-copy-prompt");
      clear(ico);
      ico.appendChild(buildIcon("check"));
      btn.classList.remove("btn-pulse");
      void btn.offsetWidth;
      btn.classList.add("btn-pulse");
      setTimeout(() => { clear(ico); ico.appendChild(buildIcon("copy")); }, 1500);
      startStopwatch();
      showToast("Prompt copied — timer started");
    });

    $("btn-provider-link").addEventListener("click", () => startStopwatch());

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
      } catch (err) { showToast(err.message); }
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
        showToast("Attempt imported — click Run Verification");
        await loadAll();
      } catch (err) { showToast(err.message); }
    });

    $("btn-verify").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      try {
        const res = await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/verify`, "POST", {
          sandbox_mode: $("ws-sandbox-mode").value,
        });
        showToast(res.passed ? "All verification checks passed!" : "Verification failed — review checks");
        await loadAll();
      } catch (err) { showToast(err.message); }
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
      } catch (err) { showToast(err.message); }
    });

    $("btn-repair").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      try {
        const res = await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/repair`, "POST", { transport_only: false });
        showToast(res.escalated ? `Escalated to ${res.state.active_worker}` : "Repair prompt generated");
        await loadAll();
      } catch (err) { showToast(err.message); }
    });

    $("btn-transport-retry").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      try {
        await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/repair`, "POST", { transport_only: true });
        showToast("Transport retry prepared (no model retry consumed)");
        await loadAll();
      } catch (err) { showToast(err.message); }
    });

    $("btn-approve").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      try {
        await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/approve`, "POST", {});
        showToast("Deliverable approved with SHA-256 provenance!");
        await loadAll();
      } catch (err) { showToast(err.message); }
    });

    $("btn-cancel-run").addEventListener("click", async () => {
      if (!state.activeRunId) return;
      try {
        await api(`/api/runs/${encodeURIComponent(state.activeRunId)}/cancel`, "POST", {});
        showToast("Run cancelled");
        await loadAll();
      } catch (err) { showToast(err.message); }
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
      } catch (err) { showToast(err.message); }
    });

    $("btn-run-bench-suite").addEventListener("click", async () => {
      const worker = $("bm-suite-worker").value;
      if (!worker) return;
      try {
        showToast(`Running 5-task Benchmark Suite for ${worker}...`);
        const res = await api("/api/benchmark-suite", "POST", { workers: [worker], approve_spend: true });
        const box = $("bm-suite-result");
        box.classList.remove("hidden");
        box.textContent = `Staged/completed ${res.runs.length} benchmark runs for ${worker}. Best Quadrant Champion: ${res.quadrant_summary.recommended_primary}.`;
        await loadAll();
      } catch (err) { showToast(err.message); }
    });

    $("tb-template").addEventListener("change", (ev) => {
      const tpl = STARTER_TEMPLATES[ev.target.value];
      if (!tpl) return;
      $("tb-quick-prompt").value = `${tpl.title}: ${tpl.objective} ${tpl.instructions}`;
      $("tb-id").value = tpl.task_id;
      $("tb-domain").value = tpl.domain;
      $("tb-title").value = tpl.title;
      $("tb-format").value = tpl.output_format;
      $("tb-filename").value = tpl.output_filename;
      $("tb-objective").value = tpl.objective;
      $("tb-instructions").value = tpl.instructions;
      $("tb-criteria").value = tpl.acceptance_criteria.join("\n");
      refreshQuickModelPreview();
      showToast(`Loaded starter pack: ${tpl.title}`);
    });

    document.querySelectorAll("#tb-type-pills .pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.quickType = pill.dataset.type || "auto";
        document.querySelectorAll("#tb-type-pills .pill").forEach((p) => p.classList.toggle("active", p === pill));
        refreshQuickModelPreview();
      });
    });

    document.querySelectorAll("#tb-goal-pills .pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.quickGoal = pill.dataset.goal || "max_quality";
        document.querySelectorAll("#tb-goal-pills .pill").forEach((p) => p.classList.toggle("active", p === pill));
        refreshQuickModelPreview();
      });
    });

    $("tb-quick-prompt").addEventListener("input", () => refreshQuickModelPreview());
    $("tb-form").addEventListener("input", syncTaskJsonPreview);

    $("tb-form").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      try {
        const spec = buildTaskJsonFromForm();
        const saved = await api("/api/tasks", "POST", spec);
        const started = await api("/api/runs", "POST", {
          task_path: saved.path,
          worker: spec.default_worker,
          run_kind: "real",
        });
        state.activeRunId = started.state.run_id;
        $("ws-response-input").value = "";
        switchView("workspace");
        showToast(`Created & started ${spec.title} with ${spec.default_worker}`);
        await loadAll();
      } catch (err) { showToast(err.message); }
    });

    $("btn-save-task-only").addEventListener("click", async () => {
      try {
        await api("/api/tasks", "POST", buildTaskJsonFromForm());
        showToast("Task saved to Ready-to-Run list!");
        await loadAll();
      } catch (err) { showToast(err.message); }
    });

    $("btn-save-raw-json").addEventListener("click", async () => {
      try {
        await api("/api/tasks", "POST", JSON.parse($("tb-json").value));
        showToast("Raw JSON task saved!");
        await loadAll();
      } catch (err) { showToast(err.message); }
    });

    $("btn-save-priors").addEventListener("click", async () => {
      try {
        await api("/api/priors", "POST", JSON.parse($("priors-json-editor").value));
        showToast("Benchmark priors updated!");
        await loadAll();
      } catch (err) { showToast(err.message); }
    });

    $("deliv-search").addEventListener("input", () => renderDeliverables(state.runs));
    $("btn-doctor-recheck").addEventListener("click", async () => {
      renderDoctor(await api("/api/doctor"));
      showToast("Diagnostics refreshed");
    });
  }

  /* Boot */
  hydrateIcons();
  applyTheme(localStorage.getItem("ai_orch_theme") || "light");
  applyUiMode(localStorage.getItem("ai_orch_ui_mode") || "simple");
  bindEvents();
  bindTooltips();
  syncTaskJsonPreview();
  loadAll();
  connectSse();
  if (!localStorage.getItem("ai_orch_seen_tutorial")) {
    openTutorial();
  }
})();
