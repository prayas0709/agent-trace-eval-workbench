const state = { data: null, view: "runs", selected: null, step: 0 };

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const ms = (n) => (n >= 1000 ? `${(n / 1000).toFixed(2)}s` : `${n.toFixed(0)}ms`);
const num = (n) => n.toLocaleString("en-US");

const FAILURE_TEXT = {
  tool_error: "The tool rejected the call (unknown id, bad amount, no such tracking number).",
  wrong_tool_sequence: "The agent skipped a check it needed, or called tools in an order that cannot answer the ticket.",
  incomplete_answer: "The reply went out without a fact the customer asked for.",
  step_limit: "The agent repeated itself until the step budget ran out.",
};

function renderKpis() {
  const s = state.data.summary;
  const cards = [
    { label: "Runs", value: s.runs, sub: "support tickets in the eval set", cls: "" },
    { label: "Pass rate", value: `${s.pass_rate}%`, sub: `${s.passed} of ${s.runs} met every check`, cls: s.pass_rate >= 80 ? "good" : "warn" },
    { label: "p50 latency", value: ms(s.p50_ms), sub: "per run, modelled steps", cls: "" },
    { label: "p95 latency", value: ms(s.p95_ms), sub: "slowest tenth", cls: "" },
    { label: "Tokens", value: num(s.total_tokens), sub: "estimated at 4 chars per token", cls: "" },
    { label: "Cost", value: `$${s.cost_usd.toFixed(4)}`, sub: `at $${s.price_per_mtok_usd}/M tokens`, cls: "" },
  ];
  $("#kpis").innerHTML = cards
    .map((c) => `<div class="kpi ${c.cls}"><div class="label">${c.label}</div><div class="value">${c.value}</div><div class="sub">${c.sub}</div></div>`)
    .join("");
}

function renderRunList() {
  $("#runlist").innerHTML = state.data.runs
    .map(
      (r) => `<div class="run ${state.selected === r.id ? "selected" : ""}" data-run="${esc(r.id)}">
        <span class="dot ${r.status}"></span>
        <span><span class="name">${esc(r.scenario.replace(/-/g, " "))}</span><br /><span class="sub">${esc(r.ticket)} · ${esc(r.category)}</span></span>
        <span class="dur">${ms(r.duration_ms)}</span>
      </div>`,
    )
    .join("");
}

function renderTrace() {
  const run = state.data.runs.find((r) => r.id === state.selected);
  const el = $("#trace");
  if (!run) {
    el.innerHTML = `<p class="empty">Pick a run on the left.</p>`;
    return;
  }
  const max = Math.max(run.duration_ms, 0.001);
  const step = run.steps[Math.min(state.step, run.steps.length - 1)];
  const toolChips = run.tools_called
    .map((t, i) => `<span class="chip ${run.expected_tools[i] === t ? "ok" : "bad"}">${i + 1}. ${esc(t)}</span>`)
    .join("");
  const expected = run.expected_tools.map((t, i) => `<span class="chip ${run.tools_called[i] === t ? "" : "warn"}">${i + 1}. ${esc(t)}</span>`).join("");
  const verdict =
    run.status === "passed"
      ? `<span class="chip ok">passed</span>`
      : `<span class="chip bad">failed · ${esc(run.failure)}</span>`;

  el.innerHTML = `
    <h2>${esc(run.scenario.replace(/-/g, " "))}</h2>
    <p class="req">"${esc(run.request)}"</p>
    <div class="chips">${verdict}<span class="chip">${esc(run.ticket)}</span><span class="chip">${esc(run.category)}</span>
      <span class="chip">${run.steps.length} steps</span><span class="chip">${num(run.tokens)} tokens</span><span class="chip">${ms(run.duration_ms)}</span></div>

    <h3 class="section">Waterfall</h3>
    <div class="wf">
      ${run.steps
        .map((s) => {
          const left = (s.start_ms / max) * 100;
          const width = Math.max(0.8, (s.duration_ms / max) * 100);
          return `<div class="wf-row ${state.step === s.index ? "selected" : ""}" data-step="${s.index}">
            <span class="nm ${s.ok ? "" : "err"}">${esc(s.name)}</span>
            <span class="track"><span class="${s.type} ${s.ok ? "" : "err"}" style="left:${left}%;width:${width}%"></span></span>
            <span class="ms">${s.duration_ms.toFixed(1)}ms</span>
          </div>`;
        })
        .join("")}
    </div>

    <h3 class="section">Step ${step.index + 1} · ${esc(step.name)}</h3>
    <pre class="io">input  ${esc(JSON.stringify(step.input, null, 1))}

output ${esc(JSON.stringify(step.output, null, 1))}</pre>

    <h3 class="section">Tool calls</h3>
    <div class="chips">${toolChips}</div>
    <div class="chips"><span class="chip">expected</span>${expected}</div>

    <h3 class="section">${run.status === "passed" ? "Customer reply" : "What went wrong"}</h3>
    ${
      run.status === "passed"
        ? `<div class="answer">${esc(run.final_answer || "(escalated without a customer reply)")}</div>`
        : `<div class="answer bad">${esc(FAILURE_TEXT[run.failure] || run.failure)}
             ${run.missing_facts.length ? `<br /><br />Missing from the reply: <strong>${esc(run.missing_facts.join(", "))}</strong>` : ""}</div>`
    }`;
}

function renderEvals() {
  const s = state.data.summary;
  const cats = Object.entries(s.by_category)
    .map(([name, v]) => {
      const pct = Math.round((v.passed / v.runs) * 100);
      return `<div class="cat"><span>${esc(name)}</span><span class="track"><span style="width:${pct}%"></span></span><span class="num">${v.passed}/${v.runs}</span></div>`;
    })
    .join("");
  const tax = Object.entries(s.failures)
    .sort((a, b) => b[1] - a[1])
    .map(([kind, n]) => `<div class="tax"><span><strong>${esc(kind)}</strong><br /><span class="why">${esc(FAILURE_TEXT[kind] || "")}</span></span><span class="n">${n}</span></div>`)
    .join("");
  $("#view-evals").innerHTML = `
    <div class="card" style="grid-column:1/-1">
      <h2>Pass rate by category</h2>${cats}
      <p class="note">Every run is graded on three things: the tool sequence it chose, whether any tool call errored, and whether the customer reply contains the facts the ticket needed. A run has to clear all three.</p>
    </div>
    <div class="card" style="grid-column:1/-1">
      <h2>Failure taxonomy</h2>${tax || '<p class="note">No failures.</p>'}
    </div>
    <div class="card" style="grid-column:1/-1">
      <h2>What is real and what is modelled</h2>
      <p class="note">${esc(state.data.policy)}. ${esc(state.data.latency_note)}. ${esc(state.data.token_note)}. Each failure mode in the taxonomy is planted in exactly one scenario in <code>agent/scenarios.py</code>, so the harness is tested against known-bad runs rather than whatever a model happened to do.</p>
    </div>`;
}

function renderFailures() {
  const failed = state.data.runs.filter((r) => r.status === "failed");
  $("#view-failures").innerHTML = `<div class="card" style="grid-column:1/-1">
    <h2>${failed.length} runs failed</h2>
    ${failed
      .map(
        (r) => `<div class="failrow" data-run="${esc(r.id)}">
          <span class="t">${esc(r.failure)}</span>
          <span>${esc(r.scenario.replace(/-/g, " "))} <span class="note">· ${esc(r.ticket)}</span></span>
          <span class="t">${ms(r.duration_ms)}</span>
        </div>`,
      )
      .join("")}
    <p class="note" style="margin-top:12px">Click a row to open its trace.</p>
  </div>`;
}

function render() {
  renderKpis();
  renderRunList();
  renderTrace();
  renderEvals();
  renderFailures();
  for (const tab of document.querySelectorAll(".tab")) {
    tab.setAttribute("aria-selected", String(tab.dataset.view === state.view));
  }
  $("#view-runs").hidden = state.view !== "runs";
  $("#view-evals").hidden = state.view !== "evals";
  $("#view-failures").hidden = state.view !== "failures";
}

function selectRun(id) {
  state.selected = id;
  state.step = 0;
  state.view = "runs";
  render();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function boot() {
  state.data = await fetch("data/traces.json", { cache: "no-cache" }).then((r) => r.json());
  const s = state.data.summary;
  $("#meta").innerHTML = `${s.runs} runs · ${s.passed} passed<br />generated by agent/run.py`;
  state.selected = state.data.runs[0].id;

  $("#tabs").addEventListener("click", (e) => {
    const tab = e.target.closest("[data-view]");
    if (!tab) return;
    state.view = tab.dataset.view;
    render();
  });
  $("#runlist").addEventListener("click", (e) => {
    const row = e.target.closest("[data-run]");
    if (row) selectRun(row.dataset.run);
  });
  $("#trace").addEventListener("click", (e) => {
    const row = e.target.closest("[data-step]");
    if (!row) return;
    state.step = Number(row.dataset.step);
    render();
  });
  $("#view-failures").addEventListener("click", (e) => {
    const row = e.target.closest("[data-run]");
    if (row) selectRun(row.dataset.run);
  });
  render();
}

boot();
