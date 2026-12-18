/* yt-dlp too old: video sites change often and an old yt-dlp fails on them. The page says so past 60 days (or past 14
   when a download of the project failed), and offers the update: yt-dlp's own builds update themselves (`yt-dlp -U`,
   run by the service, its log shown live); installed otherwise (pip, a package), the command to run is shown. "Later"
   hides the notice for this version.
   Downloads on hold (`hold`, from the project): yt-dlp said it cannot solve YouTube's challenge, so a download was
   stopped before it ran slowed down or in a poorer format, and none starts until the user chooses: update yt-dlp and
   resume (if it was already up to date: no fix yet, said so), or go on all the same. Its message is shown. */
import { useEffect, useRef, useState } from "/static/vendor/preact-htm.js";
import { api, html, T } from "./lib.js";

const HIDDEN = "ytdlp-hidden";                         // the version whose notice was put off
const hiddenFor = () => { try { return localStorage.getItem(HIDDEN); } catch (e) { return null; } };

function UpdateDialog({ close, done }) {
  const ref = useRef(null);
  const log = useRef(null);
  const [u, setU] = useState({ state: "running", lines: [] });
  const [error, setError] = useState("");
  const [after, setAfter] = useState(null);
  useEffect(() => {
    ref.current.showModal();
    let stop = false, timer;
    const poll = async () => {
      try {
        const d = await api("GET", "/api/ytdlp/update");
        if (stop) return;
        setU(d);
        if (d.state === "running") timer = setTimeout(poll, 700);
        else { const i = await api("GET", "/api/ytdlp?fresh=1"); if (!stop) { setAfter(i); done(i, d.state); } }
      } catch (e) { if (!stop) setError(e.message); }
    };
    api("POST", "/api/ytdlp/update", {}).then((d) => { setU(d); poll(); }).catch((e) => setError(e.message));
    return () => { stop = true; clearTimeout(timer); };
  }, []);
  useEffect(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight; }, [u.lines.length]);
  const end = () => { ref.current.close(); close(); };
  return html`
    <dialog ref=${ref} class="ytdlp-dialog" onClose=${close} aria-labelledby="ytdlp-title">
      <div class="head dialog-bar">
        <h2 id="ytdlp-title" tabindex="-1">${T("v2.ytdlp.update_title")}</h2>
        <button type="button" class="close" aria-label=${T("ui.close")} onClick=${end}>×</button>
      </div>
      ${u.command && html`<p class="help"><code>${u.command}</code></p>`}
      <pre class="terminal" ref=${log} aria-live="polite">${u.lines.join("\n") || " "}</pre>
      ${error ? html`<p class="error" role="alert">${error}</p>`
        : u.state === "running" ? html`<p class="busy"><span class="spinner inline"></span> ${T("v2.ytdlp.updating")}</p>`
        : u.state === "done" ? html`<p role="status">${T("v2.ytdlp.updated", { version: after?.version || "…" })}</p>`
        : html`<p class="error" role="alert">${T("v2.ytdlp.failed", { code: u.code })}</p>`}
      <div class="actions"><button type="button" class="secondary" onClick=${end}>${T("ui.close")}</button></div>
    </dialog>`;
}

/* The downloads on hold: what yt-dlp said, and the choice. `note`: what the last choice gave (resumed, no fix yet). */
function HoldNotice({ hold, info, setInfo, keep }) {
  const [open, setOpenState] = useState(false);
  const setOpen = (o) => { setOpenState(o); keep(o ? hold : null); };     // shown until its dialog closes, even released
  const [note, setNote] = useState("");
  const [noFix, setNoFix] = useState(false);
  const [error, setError] = useState("");
  const release = (goOn) => api("POST", "/api/ytdlp/hold", goOn ? { go_on: true } : {}).catch((e) => setError(e.message));
  const updated = (after, state) => {
    setInfo(after);
    if (state !== "done") return;                                   // the dialog says why
    if (after.version && after.version !== info.version) { setNote(T("v2.ytdlp.resuming", { version: after.version })); release(false); }
    else { setNoFix(true); setNote(T("v2.ytdlp.no_fix_yet", { version: after.version || info.version })); }
  };
  const titles = (hold.titles || []).join(", ");
  return html`
    <div class="attention ytdlp-notice" role="alert">
      <p>${T("v2.ytdlp.degraded", { version: info.version })}</p>
      ${titles && html`<p class="help">${T("v2.ytdlp.degraded_videos", { titles })}</p>`}
      ${hold.lines?.length > 0 && html`<details><summary>${T("v2.ytdlp.degraded_message")}</summary>
        <pre class="terminal">${hold.lines.join("\n")}</pre></details>`}
      ${note && html`<p role="status">${note}</p>`}
      ${error && html`<p class="error">${error}</p>`}
      ${!info.self_update && html`<p class="help">${info.hint}</p>`}
      <p class="row">
        ${info.self_update && !noFix && html`<button type="button" class="primary small" onClick=${() => setOpen(true)}>${T("v2.ytdlp.update_resume")}</button>`}
        ${(noFix || !info.self_update) && html`<button type="button" class="primary small" onClick=${() => release(false)}>${T("v2.ytdlp.retry")}</button>`}
        <button type="button" class="secondary small" title=${T("v2.ytdlp.go_on_tip")} onClick=${() => release(true)}>${T("v2.ytdlp.go_on")}</button>
      </p>
      ${open && html`<${UpdateDialog} close=${() => setOpen(false)} done=${updated} />`}
    </div>`;
}

export function YtdlpNotice({ items, hold }) {
  const [info, setInfo] = useState(null);
  const [open, setOpen] = useState(false);
  const [kept, keep] = useState(null);                 // the hold whose update dialog is open (released meanwhile)
  const [, redraw] = useState(0);
  useEffect(() => { api("GET", "/api/ytdlp").then(setInfo).catch(() => {}); }, []);
  if (!info?.found) return null;
  if (hold || kept) return html`<${HoldNotice} hold=${hold || kept} info=${info} setInfo=${setInfo} keep=${keep} />`;
  const failed = items.some((i) => i.stages?.download?.state === "error");
  const show = info.old || (failed && info.age_days > 14);
  if (!open && (!show || (!failed && hiddenFor() === info.version))) return null;      // open: until the window is closed
  const later = () => { try { localStorage.setItem(HIDDEN, info.version); } catch (e) { /* this page only */ } redraw((n) => n + 1); };
  return html`
    <div class="attention ytdlp-notice" role="status">
      <p>${T(failed && !info.old ? "v2.ytdlp.failed_download" : "v2.ytdlp.old", { version: info.version, days: info.age_days })}</p>
      ${info.self_update
        ? html`<p class="row">
            <button type="button" class="primary small" onClick=${() => setOpen(true)}>${T("v2.ytdlp.update")}</button>
            ${!failed && html`<button type="button" class="secondary small" onClick=${later}>${T("v2.ytdlp.later")}</button>`}
          </p>`
        : html`<p class="help">${info.hint}</p>`}
      ${open && html`<${UpdateDialog} close=${() => setOpen(false)} done=${setInfo} />`}
    </div>`;
}
