/* The subtitles of a listening in a small window kept above the other windows, the video call's too: the others'
   sentences translated into your language, the newest at the bottom; each one goes away `linger_s` after its
   translation, sooner when the next ones push it out at the top, where they fade (no scrolling: subtitles follow the
   conversation). The translation appears as it is written, with the animation chosen (typewriter, words, rise, fade,
   none); alone, shown from its first words, or under what was said, in small. Opened from the listening (live.js,
   « Subtitles on top »): the window of its own the service starts is drawn by Qt the same way (subtitles/overlay.py:
   no frame, a background one can see through); without it, this view in a picture-in-picture window (Chrome, Edge)
   or a small window.

   The settings are the service's ([live.window], web/live_window.py): Settings › Video calls and listening, with a
   preview (SubtitlesPreview), and the window's own controls in a bar along its top while the mouse is over it (background,
   colors, size, your sentences too), saved as they change. This module is the view: live-subtitles.js shows it as a
   page, live.js draws it in a picture-in-picture window, settings-live.js shows the preview. */
import { useEffect, useRef, useState } from "/static/vendor/preact-htm.js";
import { api, html, T } from "./lib.js";

export const ANIMATIONS = ["typewriter", "words", "rise", "fade", "none"];
export const DEFAULTS = { animation: "typewriter", size: 28, original: false, colors: "light", opacity: 0.75, linger_s: 10,
                          mine: false, controls: true };
const SIZES = [16, 20, 24, 28, 34, 40, 48];
const BACKGROUND = { light: "16, 16, 16", dark: "250, 250, 250" };     // the background of each, its text the other
const WAIT_MS = 2000;                      // no listening: asked again this often
const SETTINGS_MS = 3000;                  // the settings read again this often (changed in the Settings page meanwhile)
const LEAVING_S = 0.8;                     // a sentence fades out this long before it goes
const TYPE_CPS = 70;                       // the typewriter: letters a second at least, faster to catch up
const TYPE_CATCH_S = 0.35;                 //   what is left to type, typed within this time at most
const still = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

/* The listening going on, followed by its events: undefined until the service answered, null while there is none.
   `onEnded` is called when the listening followed ends (not when the service restarts). */
function useListening(onEnded) {
  const [listening, setListening] = useState(undefined);
  const ended = useRef(onEnded);
  ended.current = onEnded;
  useEffect(() => {
    let source = null, timer = null, stopped = false;
    const later = () => { if (!stopped) timer = setTimeout(look, WAIT_MS); };
    const over = () => { source?.close(); source = null; setListening(null); later(); };
    const end = () => { over(); ended.current?.(); };
    function look() {
      api("GET", "/api/live").then((d) => {
        if (stopped) return;
        setListening(d.listening || null);
        if (!d.listening || !window.EventSource) { later(); return; }
        source = new EventSource(`/api/live/${d.listening.id}/events`);
        source.onmessage = (e) => {
          try {
            const x = JSON.parse(e.data);
            if (x.ended) end(); else setListening(x);
          } catch (err) { /* a broken event: the next one */ }
        };
        source.addEventListener("gone", over);
        source.onerror = () => { if (source?.readyState === EventSource.CLOSED) over(); };   // the service restarted
      }).catch(() => { if (!stopped) { setListening(null); later(); } });
    }
    look();
    return () => { stopped = true; clearTimeout(timer); source?.close(); };
  }, []);
  return listening;
}

/* The settings of the window, read again now and then; `change` shows a change at once and saves it. */
function useSettings() {
  const [state, setState] = useState({ settings: DEFAULTS, own: false });
  useEffect(() => {
    let stopped = false;
    const read = () => api("GET", "/api/live/window")
      .then((d) => { if (!stopped) setState({ settings: d.settings, own: d.own_window }); }).catch(() => {});
    read();
    const t = setInterval(read, SETTINGS_MS);
    return () => { stopped = true; clearInterval(t); };
  }, []);
  const change = (part) => {
    setState((s) => ({ ...s, settings: { ...s.settings, ...part } }));
    api("PUT", "/api/live/window", part).catch(() => {});
  };
  return [state.settings, change];
}

/* The clock of the page, ticking while sentences are on screen (to make them go). */
function useNow(running) {
  const [now, setNow] = useState(Date.now() / 1000);
  useEffect(() => {
    if (!running) return undefined;
    const t = setInterval(() => setNow(Date.now() / 1000), 250);
    return () => clearInterval(t);
  }, [running]);
  return now;
}

/* Typed letter by letter as it comes, at least TYPE_CPS a second, faster when it lags behind (a translation written by
   whole words at once). A text that changed earlier than what is typed starts again from where they part. */
function Typed({ text }) {
  const [shown, setShown] = useState(() => (still() ? text.length : 0));
  const typed = useRef("");                       // the text the letters shown were typed from
  useEffect(() => {
    if (still()) { setShown(text.length); return undefined; }
    let n = shown;
    const before = typed.current;
    typed.current = text;
    if (!text.startsWith(before.slice(0, n))) {   // rewritten before what was typed: from where they part
      let i = 0;
      while (i < n && text[i] === before[i]) i += 1;
      n = i;
      setShown(n);
    }
    if (n >= text.length) return undefined;
    const speed = Math.max(TYPE_CPS, (text.length - n) / TYPE_CATCH_S);     // what is left, typed within TYPE_CATCH_S
    let frame = 0, last = performance.now(), carry = 0;
    const step = (t) => {
      const dt = Math.min(0.1, (t - last) / 1000);
      last = t;
      carry += speed * dt;
      const add = Math.floor(carry);
      carry -= add;
      n = Math.min(text.length, n + add);
      setShown(n);
      if (n < text.length) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [text]);
  const n = Math.min(shown, text.length);
  return html`<span class=${n < text.length ? "typing" : ""}>${text.slice(0, n)}</span>`;
}

/* Word by word, each one faded in as it comes. */
function Words({ text }) {
  return text.split(/(\s+)/).map((w, i) => (/^\s+$/.test(w) ? w : html`<span class="w" key=${i}>${w}</span>`));
}

function Shown({ text, animation }) {
  if (animation === "typewriter") return html`<${Typed} text=${text} />`;
  if (animation === "words") return html`<${Words} text=${text} />`;
  return text;
}

/* When a sentence goes: `linger` after its translation ended (the service's clock: t_end + seconds), never before it
   is done. */
const goesAt = (line, linger) => (line.done && line.t_end ? line.t_end + (line.seconds || 0) + linger : Infinity);

function Line({ line, settings, now }) {
  const translated = line.translated || "";
  if (!settings.original && !translated && !line.error) return null;          // the translation alone: from its first words
  const leaving = goesAt(line, settings.linger_s) - now < LEAVING_S;
  return html`
    <li class=${`sub-line ${line.who} anim-${settings.animation}${leaving ? " leaving" : ""}`}>
      ${(settings.original || (!translated && line.error)) && html`<span class="sub-orig" lang=${line.language}>${line.said}</span>`}
      ${translated && html`<span class="sub-tr" lang=${line.target}>
        ${line.who === "me" && html`<span class="sub-who">${T("v2.live.you")} · </span>`}<${Shown} text=${translated} animation=${settings.animation} /></span>`}
    </li>`;
}

/* The sentences as the settings show them: no controls, no data of its own (the preview of the Settings uses it). */
export function SubtitlesView({ lines, settings, now, empty = "" }) {
  const s = { ...DEFAULTS, ...settings };
  const shown = lines.filter((l) => (l.who === "other" || s.mine) && goesAt(l, s.linger_s) > now);
  const style = `--size: ${s.size}px; --sub-bg: ${BACKGROUND[s.colors] || BACKGROUND.light}; --sub-opacity: ${s.opacity}`;
  return html`
    <div class=${`sub ${s.colors}`} style=${style}>
      <div class="sub-fade">
        ${shown.length ? html`<ol class="sub-lines" aria-live="polite">${shown.map((l) => html`<${Line} key=${l.n} line=${l} settings=${s} now=${now} />`)}</ol>`
          : empty && html`<p class="sub-wait">${empty}</p>`}</div>
    </div>`;
}

/* What the window says while no sentence is shown: no listening; your sentences left out (« You too » off: a trial
   alone showed nothing, 28/11/2026); waiting for the others. */
function emptyText(listening, settings) {
  if (listening === undefined) return "";
  if (!listening) return T("v2.live.window_none");
  if (!settings.mine && listening.lines.some((l) => l.who === "me")) return T("v2.live.window_mine_hidden");
  return T("v2.live.window_empty");
}

/* The window of the browser (picture-in-picture, small window): the listening going on, the settings, and the
   controls along its top while the mouse is over it; `onEnded` closes it with the listening it was opened for. One
   cannot see through it: the window of its own, which one can, is subtitles/overlay.py. */
export function Subtitles({ onEnded } = {}) {
  const listening = useListening(onEnded);
  const [settings, change] = useSettings();
  const lines = listening?.lines || [];
  const now = useNow(lines.length > 0);
  const i = SIZES.indexOf(settings.size);
  const size = (d) => change({ size: SIZES[Math.min(SIZES.length - 1, Math.max(0, (i < 0 ? SIZES.indexOf(28) : i) + d))] });
  const empty = emptyText(listening, settings);
  const others = listening?.others_voice?.toggle ? listening.others_voice : null;     // their voice, switched here too
  const switchOthers = () => api("POST", `/api/live/${listening.id}/others-voice`, { on: !others.on }).catch(() => {});
  return html`
    <div class="sub-window">
      <${SubtitlesView} lines=${lines} settings=${settings} now=${now} empty=${empty} />
      ${(settings.controls || others) && html`
        <div class="sub-tools" role="toolbar" aria-label=${T("v2.live.window_tools")}>
          ${others && html`<button type="button" aria-pressed=${others.on ? "true" : "false"} onClick=${switchOthers}
                                   title=${T("v2.live.others_toggle_help")}>${T("v2.live.others_toggle")}</button>`}
          ${settings.controls && html`
          <button type="button" aria-pressed=${settings.mine ? "true" : "false"} onClick=${() => change({ mine: !settings.mine })}
                  title=${T("v2.live.window_mine_help")}>${T("v2.live.window_mine")}</button>
          <button type="button" onClick=${() => size(-1)} disabled=${i === 0} title=${T("v2.live.window_smaller")} aria-label=${T("v2.live.window_smaller")}>A−</button>
          <button type="button" onClick=${() => size(1)} disabled=${i === SIZES.length - 1} title=${T("v2.live.window_larger")} aria-label=${T("v2.live.window_larger")}>A+</button>
          <button type="button" onClick=${() => change({ colors: settings.colors === "dark" ? "light" : "dark" })}
                  title=${T("v2.live.window_invert")} aria-label=${T("v2.live.window_invert")}>◐</button>`}
        </div>`}
    </div>`;
}

/* The preview of the Settings: a short conversation played again and again, over a picture standing for a video call,
   with the settings being chosen. */
const DEMO = [
  { who: "other", said: "Thanks everyone for joining, let's get started.", translated: "Merci à tous d'être là, commençons." },
  { who: "me", said: "Bonjour à tous, je vous entends bien.", translated: "Hello everyone, I can hear you well." },
  { who: "other", said: "First point: the new backup plan for the office.", translated: "Premier point : le nouveau plan de sauvegarde du bureau." },
  { who: "other", said: "We keep three copies, one of them off site.", translated: "Nous gardons trois copies, dont une hors site." },
];
const DEMO_EVERY_S = 2.6;
export function SubtitlesPreview({ settings }) {
  const [t0] = useState(() => Date.now() / 1000);
  const now = useNow(true);
  const turn = Math.floor((now - t0) / DEMO_EVERY_S);
  const lines = [];
  for (let k = Math.max(0, turn - 6); k <= turn; k += 1) {                 // the last few turns of the loop
    const d = DEMO[k % DEMO.length], at = t0 + k * DEMO_EVERY_S, words = d.translated.split(" ");
    const written = Math.min(words.length, Math.floor((now - at - 0.4) / 0.07));    // its first words 0.4 s later, as Claude writes
    lines.push({ n: k + 1, who: d.who, language: d.who === "other" ? "en" : "fr", target: d.who === "other" ? "fr" : "en",
                 said: d.said, translated: written > 0 ? words.slice(0, written).join(" ") : "", done: written >= words.length,
                 t_end: at, seconds: words.length * 0.07 + 0.4, error: "" });
  }
  return html`<div class="sub-preview" aria-hidden="true"><${SubtitlesView} lines=${lines} settings=${settings} now=${now} /></div>`;
}
