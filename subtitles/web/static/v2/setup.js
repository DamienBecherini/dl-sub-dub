/* Settings > Installation (/api/setup): what this machine has, what each tab has ready, the models advised for it, the
   model servers already answering (Use), the small models installed from here (their size and licence shown and agreed
   to first). What it changes is saved by the service: the page is loaded again after, so that the form of the other
   settings never writes over it. */
import { render, useEffect, useState } from "/static/vendor/preact-htm.js";
import { CloneUnlock } from "./cloning.js";
import { api, Confirm, html, T } from "./lib.js";

/* global I18N */
/* A number, and a memory given in MiB, as the language of the page writes them (i18n.number and i18n.gb of the
   service: one decimal at most, none from 10 GB). */
const decimal = (x) => String(Math.round(x * 10) / 10).replace(".", T("est.decimal"));
const gb = (mib) => decimal(mib >= 10240 ? Math.round(mib / 1024) : mib / 1024);
/* A day ("2026-12-17") as the language of the page writes it. Read as a day of this place: `new Date("2026-12-17")`
   is midnight in UTC, the day before anywhere west of Greenwich. */
const day = (iso) => { const [y, m, d] = iso.split("-").map(Number); return new Date(y, m - 1, d).toLocaleDateString(I18N.language); };

function useSetup(filters) {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let stop = false, timer;
    const query = `?commercial=${filters.commercial ? 1 : 0}&offline=${filters.offline ? 1 : 0}`;
    const read = async () => {
      try {
        const got = await api("GET", "/api/setup" + query);
        if (stop) return;
        setD(got); setError("");
        if (got.job.state === "running") timer = setTimeout(follow, 1500);
      } catch (e) { if (!stop) setError(e.message); }
    };
    const follow = async () => {                       // an installation under way: its state alone, until it ends
      try {
        const job = await api("GET", "/api/setup/install");
        if (stop) return;
        if (job.state === "running") { setD((old) => old && { ...old, job }); timer = setTimeout(follow, 1500); } else read();
      } catch (e) { if (!stop) timer = setTimeout(follow, 4000); }
    };
    read();
    return () => { stop = true; clearTimeout(timer); };
  }, [tick, filters.commercial, filters.offline]);
  /* Read again. `job`: the installation the service has just said it started. The page takes it from that answer:
     a short one is over before the next reading, and would never have been seen running. */
  const again = (job) => { if (job) setD((old) => old && { ...old, job }); setTick((n) => n + 1); };
  return [d, error, again];
}

function Machine({ m }) {
  return html`
    <ul class="setup-machine">
      <li>${m.processor || "?"} · ${T("setup.cores", { n: m.cores })} · ${T("setup.ram", { gb: gb(m.ram_mib) })}</li>
      ${m.chips.map((c) => html`<li key=${c.name}>${c.name}${c.vram_mib ? ` · ${T("setup.vram", { gb: gb(c.vram_mib) })}` : ""}</li>`)}
      <li>${T("setup.disk", { gb: m.disk_free_gb })}</li>
    </ul>`;
}

/* Where a part that is not ready is set up: its page of the Settings. */
const WHERE = { transcription: "#transcription", translation: "#translation", voice: "#dubbing" };

function Ready({ state }) {
  return html`
    <div class="setup-tabs">
      ${state.map((tab) => html`
        <div class=${"setup-tab" + (tab.ready ? " ok" : "")} key=${tab.tab}>
          <strong>${T("setup.tab." + tab.tab)}</strong> <span class="setup-mark">${tab.ready ? T("setup.ready") : T("setup.not_ready")}</span>
          <ul>
            ${tab.parts.map((p) => html`
              <li key=${p.role} class=${p.ready ? "ok" : p.optional ? "optional" : "missing"}>
                <span class="setup-sign" aria-hidden="true">${p.ready ? "✓" : p.optional ? "–" : "!"}</span>
                <span>${!p.ready && WHERE[p.role] ? html`<a href=${WHERE[p.role]}>${T("setup.role." + p.role)}</a>` : T("setup.role." + p.role)}${p.name ? ` : ${p.name}` : ""}${p.why ? html` <span class="help">· ${T(p.why)}</span>` : ""}${p.optional && !p.ready ? html` <span class="help">(${T("ui.setup.optional")})</span>` : ""}</span>
              </li>`)}
          </ul>
        </div>`)}
    </div>`;
}

function Advised({ advice }) {
  return html`
    ${advice.stale && html`<p class="attention" role="status">${T("setup.stale")}</p>`}
    <div class="table-wrap"><table class="setup-advice">
      <thead><tr><th>${T("ui.setup.use")}</th><th>${T("ui.setup.part")}</th><th>${T("ui.setup.model")}</th><th>${T("ui.setup.where")}</th></tr></thead>
      <tbody>
        ${advice.uses.map((use) => use.choices.map((c, i) => html`
          <tr key=${use.use + c.role} class=${i === 0 ? "first" : ""}>
            ${i === 0 && html`<th rowspan=${use.choices.length} scope="rowgroup">${T("setup.use." + use.use)}<br /><span class=${"setup-level " + use.level}>${T("setup.level." + use.level)}</span></th>`}
            <td>${T("setup.role." + c.role)}</td>
            <td>${c.model ? c.name : html`<span class="help">${T("setup.nothing_fits")}</span>`}${c.online ? html` <span class="help">${T("ui.setup.online")}</span>` : ""}${c.slow ? html` <span class="help">${T("ui.setup.slow")}</span>` : ""}${c.download_gb ? html` <span class="help">· ${T("ui.setup.size", { gb: decimal(c.download_gb) })}</span>` : ""}</td>
            <td>${c.model ? T("setup.chip." + c.chip) + (c.vram_mib ? `, ${T("setup.vram", { gb: gb(c.vram_mib) })}` : "") : ""}</td>
          </tr>`))}
      </tbody>
    </table></div>`;
}

function Servers({ servers, changed }) {
  const [error, setError] = useState("");
  const [model, setModel] = useState({});
  const use = async (s) => {
    setError("");
    try { await api("POST", "/api/setup/use", { server: s.id, model: model[s.id] || "" }); changed(); } catch (e) { setError(e.message); }
  };
  if (!servers.length) return html`<p class="help">${T("ui.setup.no_server")}</p>`;
  return html`
    <ul class="setup-list">
      ${servers.map((s) => html`
        <li key=${s.id}>
          <span><strong>${s.name}</strong> <span class="help">${T("setup.role." + s.role)} · ${s.url}</span></span>
          ${s.used ? html`<span class="help">${T("setup.used")}</span>` : html`
            <span class="row">
              ${s.models.length > 1 && html`<select aria-label=${T("ui.setup.model")} onChange=${(e) => setModel({ ...model, [s.id]: e.target.value })}>
                ${s.models.map((m) => html`<option key=${m} value=${m}>${m}</option>`)}</select>`}
              <button type="button" class="secondary small" onClick=${() => use(s)}>${T("ui.setup.use_it")}</button>
            </span>`}
        </li>`)}
    </ul>
    ${error && html`<p class="error" role="alert">${error}</p>`}`;
}

function Bricks({ bricks, job, again }) {
  const [asked, setAsked] = useState(null);
  const [error, setError] = useState("");
  const running = job.state === "running";
  const install = async (b) => {
    setAsked(null); setError("");
    try { again(await api("POST", "/api/setup/install", { brick: b.id, agreed: true })); } catch (e) { setError(e.message); }
  };
  const stop = () => api("POST", "/api/setup/install/stop", {}).catch(() => {});
  const last = bricks.find((b) => b.id === job.brick)?.name || job.brick;      // the model of the last installation, by its name
  return html`
    <ul class="setup-list">
      ${bricks.map((b) => html`
        <li key=${b.id}>
          <span><strong>${b.name}</strong>
            <span class="help"> ${b.installed || b.elsewhere ? "" : `${T("ui.setup.size", { gb: decimal(b.download_gb) })}${b.shared_gb ? ` ${T("ui.setup.size_shared", { gb: decimal(b.shared_gb) })}` : ""} · `}${b.licence}${b.commercial ? "" : ` · ${T("ui.setup.not_commercial")}`}</span></span>
          ${b.installed ? html`<span class="setup-mark ok">✓ ${T("ui.setup.installed")}</span>`
            : b.elsewhere ? html`<span class="setup-mark ok" title=${T("ui.setup.elsewhere_title")}>✓ ${b.elsewhere.name
                ? T("ui.setup.elsewhere", { name: b.elsewhere.name }) : T("ui.setup.elsewhere_plain")}${b.elsewhere.wsl ? ` ${T("ui.setup.by_wsl")}` : ""}</span>`
            : running && job.brick === b.id ? html`<span class="row"><span class="help">${T("ui.setup.step", { i: job.step, n: job.steps })}</span>
                <button type="button" class="secondary small danger" onClick=${stop}>${T("ui.setup.stop")}</button></span>`
            : html`<button type="button" class="secondary small" disabled=${running} onClick=${() => setAsked(b)}>${T("ui.setup.install")}</button>`}
        </li>`)}
    </ul>
    ${bricks.filter((b) => (b.installed && b.voice) || b.elsewhere?.voice)          /* what its cloning waits for: the engine made here, or the one set up otherwise */
      .map((b) => html`<${CloneUnlock} key=${b.id} engine=${b.installed ? b.voice : b.elsewhere.voice} />`)}
    ${running && html`<p class="help setup-line" role="status">${job.line}</p>`}
    ${job.state === "error" && html`<p class="error" role="alert">${T("ui.setup.failed", { name: last })} ${job.error}</p>`}
    ${job.state === "stopped" && html`<p class="help" role="status">${T("ui.setup.stopped", { name: last })}</p>`}
    ${error && html`<p class="error" role="alert">${error}</p>`}
    <p class="help">${T("ui.setup.bricks_help", { folder: bricks[0]?.folder || "" })}</p>
    ${asked && html`<${Confirm} title=${T("ui.setup.ask_title", { name: asked.name })} danger=${false}
      text=${T("ui.setup.ask_text", { gb: decimal(asked.download_gb + asked.shared_gb), licence: asked.licence, folder: asked.folder }) + (asked.shared_gb ? " " + T("ui.setup.ask_first", { gb: decimal(asked.shared_gb) }) : "") + (asked.commercial ? "" : " " + T("ui.setup.ask_not_commercial"))}
      yes=${T("ui.setup.install")} onYes=${() => install(asked)} onNo=${() => setAsked(null)} />`}`;
}

function Setup() {
  const [filters, setFilters] = useState({ commercial: false, offline: false });
  const [d, error, again] = useSetup(filters);
  const [wasRunning, setWasRunning] = useState(false);
  useEffect(() => {                                    // an installation that ended changed the settings: the page reads them again
    if (!d) return;
    if (d.job.state === "running") setWasRunning(true);
    else if (wasRunning && d.job.state === "done") location.reload();
  }, [d?.job.state]);
  if (error && !d) return html`<p class="error" role="alert">${error}</p>`;
  if (!d) return html`<p class="help">…</p>`;
  const tick = (name, label) => html`<label class="check"><input type="checkbox" checked=${filters[name]} onChange=${(e) => setFilters({ ...filters, [name]: e.target.checked })} /> ${label}</label>`;
  return html`
    <h4>${T("setup.state")}</h4>
    <${Ready} state=${d.state} />
    <p class="row"><button type="button" class="secondary small" onClick=${() => again()}>${T("ui.setup.again")}</button></p>
    <h4>${T("setup.machine")}</h4>
    <${Machine} m=${d.machine} />
    <h4>${T("setup.advised", { date: day(d.advice.checked) })}</h4>
    <p class="help">${T("ui.setup.advised_help")}</p>
    <p class="row">${tick("commercial", T("ui.setup.filter_commercial"))} ${tick("offline", T("ui.setup.filter_offline"))}</p>
    <${Advised} advice=${d.advice} />
    <h4>${T("setup.found")}</h4>
    <${Servers} servers=${d.servers} changed=${() => location.reload()} />
    <h4>${T("ui.setup.bricks")}</h4>
    <${Bricks} bricks=${d.bricks} job=${d.job} again=${again} />
    <p class="help">${T("ui.setup.big_help")}</p>`;
}

/* settings.js mounts it. */
export function mountSetup(root) {
  render(html`<${Setup} />`, root);
}
