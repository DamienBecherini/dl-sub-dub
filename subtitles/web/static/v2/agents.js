/* The requests of other programs for the text of a video (/api/transcripts): the band of the main page while one
   works, with Stop (it works even if that program no longer answers), and the page Settings > Other programs: their
   tokens (created, revoked: the value is never shown, only the file that holds it), the request at work and the
   journal of the last ones. */
import { render, useEffect, useState } from "/static/vendor/preact-htm.js";
import { api, html, T } from "./lib.js";

const minutes = (s) => (s >= 90 ? T("v2.agents.minutes", { n: Math.round(s / 60) }) : T("v2.agents.seconds", { n: Math.max(1, Math.round(s)) }));

/* /api/agents, asked again every few seconds (more often while a request works). */
function useAgents(every = 4000) {
  const [d, setD] = useState(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let stop = false, timer;
    const poll = async () => {
      try {
        const got = await api("GET", "/api/agents");
        if (stop) return;
        setD(got);
        timer = setTimeout(poll, got.running ? 1500 : every);
      } catch (e) { if (!stop) timer = setTimeout(poll, every * 2); }
    };
    poll();
    return () => { stop = true; clearTimeout(timer); };
  }, [tick]);
  return [d, () => setTick((n) => n + 1)];
}

function Running({ r, again }) {
  const [stopping, setStopping] = useState(false);
  const percent = r.progress != null ? Math.round(r.progress * 100) : null;
  const stop = async () => {
    setStopping(true);
    try { await api("POST", `/api/agents/${r.id}/stop`, {}); } catch (e) { /* finished meanwhile */ }
    again();
  };
  return html`
    <div class="attention agent-band" role="status">
      <p>
        <strong>${T("v2.agents.band", { client: r.client })}</strong><br />
        ${T("v2.agents.asks")} · ${r.message.replace(/\.$/, "")}${percent != null ? ` ${percent} %` : ""}${r.remaining_s ? ` · ${T("v2.agents.left", { time: minutes(r.remaining_s) })}` : ""}
      </p>
      ${percent != null && html`<progress max="100" value=${percent} aria-label=${T("v2.agents.progress")}></progress>`}
      <p class="help agent-url">${r.request.url}</p>
      <p class="row"><button type="button" class="secondary small danger" disabled=${stopping} onClick=${stop}>${T("v2.agents.stop")}</button></p>
    </div>`;
}

/* The main page: a band while another program has a request at work. */
export function AgentBand() {
  const [d, again] = useAgents(5000);
  return d?.running ? html`<${Running} r=${d.running} again=${again} />` : null;
}

function Clients({ clients, again }) {
  const [name, setName] = useState("");
  const [made, setMade] = useState(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const create = async () => {
    setError(""); setCopied(false);
    try { const r = await api("POST", "/api/agents/token", { name: name.trim() }); setMade(r); setName(""); again(); }
    catch (e) { setError(e.message); }
  };
  const revoke = async (n) => { await api("POST", "/api/agents/revoke", { name: n }).catch(() => {}); setMade(null); again(); };
  const reference = (file) => `file:${file.replaceAll("\\", "/")}`;
  const copy = async (text) => { try { await navigator.clipboard.writeText(text); setCopied(true); } catch (e) { /* select it by hand */ } };
  return html`
    <h4>${T("v2.agents.clients")}</h4>
    ${clients.length ? html`
      <ul class="agent-clients">
        ${clients.map((c) => html`
          <li key=${c.name}>
            <strong>${c.name}</strong> <span class="help">${T("v2.agents.created", { date: (c.created || "").slice(0, 10) })}</span>
            <code class="agent-ref">${reference(c.file)}</code>
            <button type="button" class="secondary small danger" onClick=${() => revoke(c.name)}>${T("v2.agents.revoke")}</button>
          </li>`)}
      </ul>` : html`<p class="help">${T("v2.agents.no_client")}</p>`}
    <div class="row agent-add">
      <label>${T("v2.agents.name")} <input type="text" value=${name} spellcheck="false" placeholder=${T("v2.agents.name_example")} maxlength="40"
        onInput=${(e) => setName(e.target.value.toLowerCase())} onKeyDown=${(e) => { if (e.key === "Enter") { e.preventDefault(); create(); } }} /></label>
      <button type="button" class="secondary small" disabled=${!name.trim()} onClick=${create}>${T("v2.agents.create")}</button>
    </div>
    <p class="help">${T("v2.agents.create_help")}</p>
    ${error && html`<p class="error" role="alert">${error}</p>`}
    ${made && html`
      <div class="attention" role="status">
        <p>${T("v2.agents.made", { name: made.name })}</p>
        <p class="row"><code class="agent-ref">${reference(made.file)}</code>
          <button type="button" class="secondary small" onClick=${() => copy(reference(made.file))}>${copied ? T("v2.feedback.copied") : T("v2.agents.copy")}</button></p>
      </div>`}`;
}

function Journal({ journal }) {
  if (!journal.length) return html`<h4>${T("v2.agents.journal")}</h4><p class="help">${T("v2.agents.journal_empty")}</p>`;
  return html`
    <h4>${T("v2.agents.journal")}</h4>
    <div class="table-wrap"><table class="agent-journal">
      <thead><tr><th>${T("v2.agents.when")}</th><th>${T("v2.agents.client")}</th><th>${T("v2.agents.video")}</th>
        <th>${T("v2.agents.origin")}</th><th>${T("v2.agents.work")}</th><th>${T("v2.agents.outcome")}</th></tr></thead>
      <tbody>${journal.slice(0, 30).map((e, i) => html`
        <tr key=${i}>
          <td class="agent-nowrap">${e.at ? new Date(e.at).toLocaleString(undefined, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : ""}</td>
          <td class="agent-nowrap">${e.client}</td>
          <td class="agent-video" title=${e.url}>${e.title || e.url}</td>
          <td>${e.cached ? T("v2.agents.cached") : e.origin_text || ""}</td>
          <td>${e.work_s != null ? minutes(e.work_s) : ""}</td>
          <td class=${e.outcome === "done" ? "" : "agent-failed"} title=${e.outcome_text}>${e.outcome_short || e.outcome}</td>
        </tr>`)}</tbody>
    </table></div>`;
}

function Programs() {
  const [d, again] = useAgents(4000);
  if (!d) return html`<p class="help">…</p>`;
  return html`
    ${d.running && html`<${Running} r=${d.running} again=${again} />`}
    <${Clients} clients=${d.clients} again=${again} />
    <${Journal} journal=${d.journal} />`;
}

/* Settings > Other programs (settings.js mounts it). */
export function mountPrograms(root) {
  render(html`<${Programs} />`, root);
}
