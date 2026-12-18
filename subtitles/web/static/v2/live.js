/* The Video calls and listening tab: your microphone and the sound of the computer (a video call, a video) listened to
   by the service, each sentence shown as soon as it ends, then its translation as it is written (service:
   web/live.py). Start screen: who speaks which language, what is listened to (a microphone for you, an output of the
   computer for the others; either may be left out), the translator; then the lines, the original in small and the
   translation larger, the newest at the bottom; at the end, what was kept.

   The sound is the service's (SoundCard, the optional dependency `live`), not the browser's: a video call application
   (Zoom, Teams) is heard as well as a page, and the page may be reduced or closed without stopping anything. */
/* global loadTranslations, translatePage, I18N */
import { render, useEffect, useRef, useState } from "/static/vendor/preact-htm.js";
import { HeaderButtons } from "./header.js";
import { api, Confirm, html, languageName, T, useStore } from "./lib.js";
import { Subtitles } from "./live-subtitles-view.js";
import { ModeFrame } from "./modes.js";

const LANGS = ["fr", "en", "es", "de", "it", "pt", "nl", "ar", "zh", "ja", "ru", "pl", "tr", "uk"];
const SWAP = html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 7h12l-3-3M17 17H5l3 3" /></svg>`;
const NONE = "none";                       // a source not listened to
const WINDOWS = "";                        // the device of Windows when the listening starts (the service takes "" so)

const nameOf = (code) => languageName(code) || code;
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const hour = (t) => new Date(t * 1000).toLocaleTimeString(I18N.language, { hour: "2-digit", minute: "2-digit", second: "2-digit" });

/* The choices of the last listening (languages, devices, translator), kept by this browser: a convenience, the screen
   works the same without them. The agreement to a paid translator is never kept. */
const LAST_KEY = "dsd.live.last";
function lastChoices() {
  try { return JSON.parse(localStorage.getItem(LAST_KEY) || "{}") || {}; } catch (e) { return {}; }
}
function keepChoices(choices) {
  try { localStorage.setItem(LAST_KEY, JSON.stringify(choices)); } catch (e) { /* private window: not kept */ }
}

function LanguageSelect({ value, onChange }) {
  return html`
    <select value=${value} onChange=${(e) => onChange(e.target.value)}>
      ${LANGS.map((c) => html`<option value=${c}>${nameOf(c)}</option>`)}
    </select>`;
}

function DeviceSelect({ value, onChange, devices, none }) {
  return html`
    <select value=${value} onChange=${(e) => onChange(e.target.value)}>
      <option value=${WINDOWS}>${T("v2.live.windows", { name: devices.find((d) => d.default)?.name || "?" })}</option>
      ${devices.map((d) => html`<option value=${d.id}>${d.name}</option>`)}
      <option value=${NONE}>${none}</option>
    </select>`;
}

function Choice({ info, start, error }) {
  const ui = (I18N.language || "fr").split("-")[0];
  const last = lastChoices();
  const mics = info.devices.microphones, outputs = info.devices.outputs;
  // the one chosen last if it is still there, otherwise the one of Windows (which follows a headset plugged in since)
  const pick = (list, wanted) => (wanted === NONE || list.some((d) => d.id === wanted) ? wanted : WINDOWS);
  const [me, setMe] = useState(LANGS.includes(last.me) ? last.me : LANGS.includes(ui) ? ui : "fr");
  const [other, setOther] = useState(LANGS.includes(last.other) ? last.other : ui === "en" ? "fr" : "en");
  const [mic, setMic] = useState(pick(mics, last.mic));
  const [output, setOutput] = useState(pick(outputs, last.output));
  const [translator, setTranslator] = useState(info.translators.some((m) => m.id === last.translator) ? last.translator : info.translators[0]?.id || "");
  const [agreed, setAgreed] = useState(false);
  const [keep, setKeep] = useState(info.keep !== false);
  // Your translation said to the others: your voice into the virtual cable (the meeting app's microphone)
  const [say, setSay] = useState(last.say === true);
  const [sayTo, setSayTo] = useState(outputs.some((d) => d.id === last.sayTo) ? last.sayTo : info.cable || "");
  // Their translation said in your headset: ticked as the Settings say (Video calls and listening, Their voice)
  const [sayOthers, setSayOthers] = useState(info.say_others === true);
  useEffect(() => keepChoices({ me, other, mic, output, translator, say, sayTo }), [me, other, mic, output, translator, say, sayTo]);
  const chosen = info.translators.find((m) => m.id === translator);
  const same = me === other;
  const nothing = mic === NONE && output === NONE;
  const sayWhyNot = !info.voice ? T("v2.live.say_no_voice") : !sayTo ? T("v2.live.say_no_cable") : mic === NONE ? T("v2.live.say_no_mic") : "";
  const saying = say && !sayWhyNot;
  const othersWhyNot = !info.voice ? T("v2.live.say_no_voice") : output === NONE ? T("v2.live.others_say_no_output") : "";
  const sayingOthers = sayOthers && !othersWhyNot;
  return html`
    <section class="card conv-choice live-choice">
      ${!info.available && html`<p class="attention">${T("v2.live.not_installed")}
        <a href="https://github.com/DamienBecherini/dl-sub-dub/blob/main/docs/video-calls.md" target="_blank" rel="noopener">${T("v2.live.how_install")}</a></p>`}
      <h2>${T("v2.live.who")}</h2>
      <div class="conv-people">
        <div class="conv-person"><strong>${T("v2.live.you")}</strong>
          <label>${T("v2.conv.language")} <${LanguageSelect} value=${me} onChange=${setMe} /></label>
          <label>${T("v2.live.mic")} <${DeviceSelect} value=${mic} onChange=${setMic} devices=${mics} none=${T("v2.live.mic_none")} /></label>
          <span class="help">${T("v2.live.you_help")}</span></div>
        <button type="button" class="secondary conv-swap" title=${T("v2.conv.swap")} aria-label=${T("v2.conv.swap")}
                onClick=${() => { setMe(other); setOther(me); }}>${SWAP}</button>
        <div class="conv-person"><strong>${T("v2.live.others")}</strong>
          <label>${T("v2.conv.language")} <${LanguageSelect} value=${other} onChange=${setOther} /></label>
          <label>${T("v2.live.output")} <${DeviceSelect} value=${output} onChange=${setOutput} devices=${outputs} none=${T("v2.live.output_none")} /></label>
          <span class="help">${T("v2.live.others_help")}</span></div>
      </div>
      ${same && html`<p class="attention">${T("v2.conv.same")}</p>`}
      ${mic !== NONE && output !== NONE && html`<p class="help live-headset">${T("v2.live.headset")}</p>`}

      <h2>${T("v2.live.gets")}</h2>
      <div class="conv-grid">
        <label>${T("v2.conv.translator")}
          <select value=${translator} onChange=${(e) => { setTranslator(e.target.value); setAgreed(false); }}>
            ${info.translators.map((m) => html`<option value=${m.id}>${m.name}${m.paid ? ` (${T("v2.conv.paid")})` : ""}</option>`)}
          </select></label>
      </div>
      ${chosen?.paid && html`
        <label class="check attention conv-spend"><input type="checkbox" checked=${agreed} onChange=${(e) => setAgreed(e.target.checked)} />
          <span>${T("v2.conv.spend", { name: chosen.name, cost: chosen.cost || "?", n: chosen.estimate_turns })}</span></label>`}
      <div class="live-outputs">
        <label class="check"><input type="checkbox" checked disabled /> <span><strong>${T("v2.live.text")}</strong> ${T("v2.live.text_more")}
          <span class="help">${T("v2.conv.engines", { transcription: info.transcription || "—", translator: chosen?.name || "—" })}</span></span></label>
        <label class="check"><input type="checkbox" checked=${keep} onChange=${(e) => setKeep(e.target.checked)} />
          <span><strong>${T("v2.live.keep")}</strong> ${T("v2.live.keep_more")}</span></label>
        <label class="check"><input type="checkbox" checked=${saying} disabled=${!!sayWhyNot} onChange=${(e) => setSay(e.target.checked)} />
          <span><strong>${T("v2.live.say")}</strong> ${T(info.default_mic && sayTo === info.cable ? "v2.live.say_more_auto" : "v2.live.say_more")}
            ${sayWhyNot && html`<span class="help">${sayWhyNot}</span>`}</span></label>
        ${saying && html`
          <label class="live-say-to">${T("v2.live.say_to")}
            <select value=${sayTo} onChange=${(e) => setSayTo(e.target.value)}>
              ${outputs.map((d) => html`<option value=${d.id}>${d.name}</option>`)}
            </select></label>`}
        <label class="check"><input type="checkbox" checked=${sayingOthers} disabled=${!!othersWhyNot} onChange=${(e) => setSayOthers(e.target.checked)} />
          <span><strong>${T("v2.live.others_say")}</strong> ${T("v2.live.others_say_more")}
            ${othersWhyNot ? html`<span class="help">${othersWhyNot}</span>`
              : sayingOthers && info.others_voice === "cloned" && html`<span class="help live-cloned">${T("v2.live.others_say_cloned")}</span>`}</span></label>
      </div>
      <p class="help">${T("v2.live.later")}</p>

      ${error && html`<p class="error">${error}</p>`}
      <p class="help">${T("v2.live.rights")}</p>
      <div class="live-actions"><span class="spacer"></span>
        <button type="button" class="primary live-start" disabled=${!info.available || same || nothing || !translator || (chosen?.paid && !agreed)}
                onClick=${() => start({ me, other, translator, keep, spend_agreed: !!(chosen?.paid && agreed),
                                        ...(saying ? { say: true, say_to: sayTo } : {}), ...(sayingOthers ? { say_others: true } : {}),
                                        ...(mic !== NONE ? { mic } : {}), ...(output !== NONE ? { output } : {}) })}>
          ${T("v2.live.start")}</button></div>
    </section>`;
}

function Line({ line }) {
  const who = line.who === "me" ? T("v2.live.you") : T("v2.live.others");
  return html`
    <li class=${`live-line ${line.who}`}>
      <span class="live-who">${who} · ${hour(line.at)}</span>
      <span class="live-orig" lang=${line.language}>${line.said}</span>
      ${line.translated ? html`<span class=${`live-tr${line.done ? "" : " writing"}`} lang=${line.target}>${line.translated}</span>`
        : line.error ? html`<span class="live-tr failed">${T("v2.live.failed")}</span>`
        : html`<span class="live-tr waiting">${T("v2.live.translating")}</span>`}
      ${line.voice && html`<span class=${`live-voice ${line.voice}`}>${T(line.who === "other" && ["playing", "said"].includes(line.voice)
        ? `v2.live.voice_heard_${line.voice}` : `v2.live.voice_${line.voice}`, { error: line.voice_error || "" })}</span>`}
    </li>`;
}

/* The subtitles in a small window kept above the others, the video call's too (live-subtitles-view.js): a window of
   its own, opened by the service (subtitles/overlay.py: no frame, a background one can see through), from any browser;
   without pywebview, in Chrome and Edge a picture-in-picture window (Document Picture-in-Picture: always on top, closed
   with this page), the view drawn in it from here: a page of the service in a frame there is refused (the service is
   never shown in a frame, and the blank window has the rules of this page); elsewhere a small window, not on top. */
const WINDOW_PAGE = "/static/v2/live-subtitles.html";
const WINDOW_STYLE = "/static/v2/live-subtitles.css";
async function openOnTop() {
  try {
    if ((await api("POST", "/api/live/window/open", {})).opened) return;
  } catch (e) { /* the service could not: the browser's own window instead */ }
  if (window.documentPictureInPicture) {
    try {
      const pip = await window.documentPictureInPicture.requestWindow({ width: 560, height: 200 });
      pip.document.title = T("v2.live.window_title");
      pip.document.documentElement.classList.add("sub-page");
      // its style sheet read here and given to it: a <link> in its blank document never loaded (Chrome, 27/11/2026)
      const sheet = new pip.CSSStyleSheet();
      sheet.replaceSync(await (await fetch(WINDOW_STYLE)).text());
      pip.document.adoptedStyleSheets = [sheet];
      const root = pip.document.createElement("div");
      root.id = "app";
      pip.document.body.append(root);
      render(html`<${Subtitles} onEnded=${() => pip.close()} />`, root);      // closed with the listening
      pip.addEventListener("pagehide", () => render(null, root));   // closed: the view stops following the listening
      return;
    } catch (e) { /* refused (a picture-in-picture window not allowed here): a small window instead */ }
  }
  window.open(WINDOW_PAGE, "dsd-subtitles", "popup,width=560,height=200");
}

/* Your voice for the others: where it is said, and whether its engine is ready (loading at the start: about 15 s). */
function SpeakerChip({ speaker }) {
  if (speaker.state === "off") return html`<span class="live-source-chip speaker off" title=${speaker.detail}>${T("v2.live.speaker_off", { detail: speaker.detail || "?" })}</span>`;
  return html`<span class=${`live-source-chip speaker${speaker.state === "ready" ? " speaking" : ""}`} title=${speaker.engine || ""}>
    ${T(speaker.state === "ready" ? "v2.live.speaker" : "v2.live.speaker_starting", { name: speaker.device })}</span>`;
}

/* Their voice in your headset: off, loading, or where it is said. */
function OthersChip({ voice }) {
  if (!voice.on) return html`<span class="live-source-chip others off">${T("v2.live.others_chip_off")}</span>`;
  if (voice.state === "off") return html`<span class="live-source-chip speaker off" title=${voice.detail}>${T("v2.live.others_chip_failed", { detail: voice.detail || "?" })}</span>`;
  return html`<span class=${`live-source-chip others${voice.state === "ready" ? " speaking" : ""}`} title=${voice.engine || ""}>
    ${T(voice.state === "ready" ? "v2.live.others_chip" : "v2.live.others_chip_starting", { name: voice.device })}</span>`;
}

/* Their voice switched on or off during the listening (the subtitles window has the same switch). */
async function switchOthers(listening, on) {
  return api("POST", `/api/live/${listening.id}/others-voice`, { on });
}

function Running({ listening, stop }) {
  const [now, setNow] = useState(Date.now() / 1000);
  useEffect(() => { const t = setInterval(() => setNow(Date.now() / 1000), 1000); return () => clearInterval(t); }, []);
  /* The newest line in view: the page follows it while one is at its bottom, and lets one read higher up (scrolled up,
     it no longer moves; back at the bottom, it follows again). The page itself scrolls, under the status kept at the
     top: a list scrolled inside the page ended a little below the window, and not at all at phone width, where the
     page scrolled and nothing scrolled it (measured: essai_visio_defilement.py). The scroll is instant: a smooth one
     was still under way when the next line came. */
  const follow = useRef(true);
  const newest = listening.lines[listening.lines.length - 1];
  useEffect(() => {
    const scrolled = () => {
      const d = document.documentElement;
      follow.current = d.scrollHeight - window.scrollY - window.innerHeight < 80;
    };
    window.addEventListener("scroll", scrolled, { passive: true });
    return () => window.removeEventListener("scroll", scrolled);
  }, []);
  useEffect(() => {
    if (follow.current) window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "instant" });
  }, [listening.lines.length, newest?.said, newest?.translated, listening.error]);
  const ready = listening.ready.transcription && listening.ready.translation;
  // Stopping asks first: a click slipped on the touchpad would end the listening of a meeting
  const [asking, setAsking] = useState(false);
  const others = listening.others_voice;
  const [othersError, setOthersError] = useState("");
  const toggleOthers = () => {
    setOthersError("");
    switchOthers(listening, !others.on).catch((e) => setOthersError(e.message));
  };
  return html`
    <section class="card live-status">
      <div class="live-row live-head">
        <span class="live-dot">${T("v2.live.on")}</span>
        <span class="live-time">${clock(now - listening.started)}</span>
        <span class="spacer"></span>
        ${others?.toggle && html`<button type="button" class="secondary live-others-toggle" aria-pressed=${others.on ? "true" : "false"}
                                         onClick=${toggleOthers} title=${T("v2.live.others_toggle_help")}>${T("v2.live.others_toggle")}</button>`}
        <button type="button" class="secondary live-on-top" onClick=${openOnTop} title=${T("v2.live.on_top_help")}>${T("v2.live.on_top")}</button>
        <button type="button" class="primary danger-primary live-stop" onClick=${() => setAsking(true)}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="2" /></svg>${T("v2.live.stop")}</button>
      </div>
      <div class="live-row live-sources">
        ${Object.entries(listening.sources).map(([who, s]) => html`
          <span class=${`live-source-chip ${who}${s.speaking ? " speaking" : ""}`} title=${s.name}>
            ${who === "me" ? T("v2.live.you") : T("v2.live.others")} : ${s.name}</span>`)}
        ${listening.speaker && html`<${SpeakerChip} speaker=${listening.speaker} />`}
        ${listening.default_mic && html`<span class="live-source-chip speaker" title=${T("v2.live.default_mic_help")}>${T("v2.live.default_mic", { name: listening.default_mic })}</span>`}
        ${others && (others.on || others.state !== "off" || others.toggle) && html`<${OthersChip} voice=${others} />`}
        ${listening.recording && html`<span class="live-source-chip recording" title=${listening.recording}>${T("v2.live.recording")}</span>`}
      </div>
      ${othersError && html`<p class="error">${othersError}</p>`}
      ${asking && html`<${Confirm} title=${T("v2.live.stop_title")} text=${T("v2.live.stop_text")} yes=${T("v2.live.stop")}
                                   onYes=${() => { setAsking(false); stop(); }} onNo=${() => setAsking(false)} />`}
      ${!ready && !listening.error && html`<p class="help live-preparing">${T("v2.live.preparing", {
        what: [!listening.ready.transcription && T("v2.live.p_transcription"), !listening.ready.translation && T("v2.live.p_translation")].filter(Boolean).join(", ") })}</p>`}
      ${listening.error && html`<p class="error">${listening.error}</p>`}
      ${Object.entries(listening.sources).filter(([, s]) => s.silent).map(([who, s]) => html`
        <p class="attention live-silent">${T(who === "me" ? "v2.live.silent_mic" : "v2.live.silent_output", { name: s.name })}</p>`)}
    </section>
    <section class="card live-text" aria-live="polite">
      ${listening.lines.length
        ? html`<ol class="live-lines">
            ${listening.lines.map((l) => html`<${Line} key=${l.n} line=${l} />`)}</ol>`
        : html`<p class="help live-empty">${T("v2.live.empty")}</p>`}
      ${listening.file && html`<p class="help live-saved">${T("v2.live.saved")} <code class="path">${listening.file}</code></p>`}
    </section>`;
}

function Done({ listening, again }) {
  const seconds = (listening.ended || Date.now() / 1000) - listening.started;
  return html`
    <section class="card live-done">
      <h2>${T("v2.live.done")}</h2>
      <p>${T("v2.live.done_summary", { time: clock(seconds), n: listening.count })}</p>
      ${listening.file && html`<p>${T("v2.live.done_file")} <code class="path">${listening.file}</code></p>`}
      <div class="live-actions"><span class="spacer"></span>
        <button type="button" class="primary" onClick=${again}>${T("v2.live.again")}</button></div>
    </section>
    ${listening.lines.length > 0 && html`
      <section class="card live-text"><ol class="live-lines done">
        ${listening.lines.map((l) => html`<${Line} key=${l.n} line=${l} />`)}</ol></section>`}`;
}

function App() {
  useStore();                                         // drawn again when the language changes (header.js)
  const [info, setInfo] = useState(null);
  const [listening, setListening] = useState(null);
  const [ended, setEnded] = useState(null);
  const [error, setError] = useState("");
  const load = () => api("GET", "/api/live").then((d) => { setInfo(d); setListening(d.listening); }).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);
  useEffect(() => {                                   // the listening followed by its events
    if (!listening?.id || !window.EventSource) return undefined;
    const source = new EventSource(`/api/live/${listening.id}/events`);
    source.onmessage = (e) => {
      try {
        const d = JSON.parse(e.data);
        if (d.ended) { setEnded(d); setListening(null); source.close(); } else setListening(d);
      } catch (err) { /* a broken event: the next one */ }
    };
    source.addEventListener("gone", () => { source.close(); setListening(null); });
    return () => source.close();
  }, [listening?.id]);
  async function start(body) {
    setError("");
    try {
      setEnded(null);
      setListening(await api("POST", "/api/live", body));
    } catch (e) { setError(e.message); }
  }
  async function stop() {
    try { setEnded(await api("POST", `/api/live/${listening.id}/stop`)); setListening(null); } catch (e) { setError(e.message); }
  }
  const body = !info ? html`<p class="help">${error || T("v2.live.loading")}</p>`
    : listening ? html`<${Running} listening=${listening} stop=${stop} />`
    : ended ? html`<${Done} listening=${ended} again=${() => { setEnded(null); load(); }} />`
    : html`<${Choice} info=${info} start=${start} error=${error} />`;
  return html`
    <header>
      <h1>dl-sub-dub</h1>
      <span class="spacer"></span>
      <${HeaderButtons} notify=${false} feedback=${false} />
    </header>
    <main>
      <${ModeFrame} active="live">${body}</${ModeFrame}>
    </main>`;
}

(async () => {
  await loadTranslations();
  translatePage(document.querySelector("footer.signature"));
  render(html`<${App} />`, document.getElementById("app"));
  window.pageReady();
})();
