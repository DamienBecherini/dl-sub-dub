/* The Conversation tab: someone in front of you, in another language. Each one speaks in turn: a button held (or the
   space bar for you, Enter for the other person) records the turn, released it is sent to the service, which
   transcribes it and translates it into the other's language (service: web/conversation.py). One screen: the turns
   before in small at the top, the last one in large (its translation, for the one who listens), a button per person
   at the bottom, yours on the left, theirs on the right; « Full screen » puts it over the whole display, never needed.

   The microphone is the browser's (allowed on a page of 127.0.0.1). The translated voice is the next step: its box is
   shown, not yet usable. */
/* global loadTranslations, translatePage, I18N */
import { render, useEffect, useLayoutEffect, useRef, useState } from "/static/vendor/preact-htm.js";
import { CloneUnlock } from "./cloning.js";
import { HeaderButtons } from "./header.js";
import { api, html, languageName, T, useStore } from "./lib.js";
import { ModeFrame } from "./modes.js";

const LANGS = ["fr", "en", "es", "de", "it", "pt", "nl", "ar", "zh", "ja", "ru", "pl", "tr", "uk"];
/* The button of the other person, in their language (the page's own language otherwise). */
const TURN = { fr: "À vous", en: "Your turn", es: "Su turno", de: "Sie sind dran", it: "Tocca a lei", pt: "Sua vez", nl: "Uw beurt" };
const SPEAKING = { fr: "Je vous écoute…", en: "Listening…", es: "Le escucho…", de: "Ich höre zu…", it: "La ascolto…", pt: "Estou a ouvir…", nl: "Ik luister…" };
const MIN_TURN_MS = 400;                   // a press shorter than this: a mistake, not a turn
const SOUND_BITS = 32000;                  // Opus at 32 kbit/s: clear for a voice, about 15 MB an hour of speech kept

const MIC = html`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>`;
const SWAP = html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 7h12l-3-3M17 17H5l3 3" /></svg>`;
const PLAY = html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" /></svg>`;
const STOP = html`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="7" y="7" width="10" height="10" rx="1.5" /></svg>`;
const SPEAKER = html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9h4l5-4v14l-5-4H4z" /><path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12" /></svg>`;
const TRASH = html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" /></svg>`;
const SHARE = html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15V4M8 8l4-4 4 4M6 12v7h12v-7" /></svg>`;

const nameOf = (code) => (code ? languageName(code) || code : T("v2.conv.detected"));
/* A language named in itself ("English", "español"), for the person who speaks it: on their side of the screen. */
const ownName = (code) => { try { return new Intl.DisplayNames([code], { type: "language" }).of(code) || nameOf(code); } catch (e) { return nameOf(code); } };
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

function LanguageSelect({ value, onChange, detect }) {
  return html`
    <select value=${value} onChange=${(e) => onChange(e.target.value)}>
      ${detect && html`<option value="">${T("v2.conv.detected")}</option>`}
      ${LANGS.map((c) => html`<option value=${c}>${languageName(c) || c}</option>`)}
    </select>`;
}

/* The choices of the last conversation (the languages, the translator, the microphone), kept by this browser: a
   convenience, the screen works the same without them. The agreement to a paid translator is never kept. */
const LAST_KEY = "dsd.conversation.last";
function lastChoices() {
  try { return JSON.parse(localStorage.getItem(LAST_KEY) || "{}") || {}; } catch (e) { return {}; }
}
function keepChoices(choices) {
  try { localStorage.setItem(LAST_KEY, JSON.stringify(choices)); } catch (e) { /* private window: not kept */ }
}
/* The boxes of the start screen while one looks at the Settings (this tab only, read once on the way back). */
const AWAY_KEY = "dsd.conversation.away";
function cameBack() {
  try {
    const d = JSON.parse(sessionStorage.getItem(AWAY_KEY) || "null");
    sessionStorage.removeItem(AWAY_KEY);
    return d && d.defaults && d.state ? d : null;
  } catch (e) { return null; }
}

function Choice({ info, start, error }) {
  const ui = (I18N.language || "fr").split("-")[0];
  const last = lastChoices();
  const known = (code, detect) => (detect && code === "") || LANGS.includes(code);
  const [me, setMe] = useState(known(last.me) ? last.me : LANGS.includes(ui) ? ui : "fr");
  const [other, setOther] = useState(known(last.other, true) ? last.other : ui === "en" ? "fr" : "en");
  const [translator, setTranslator] = useState(info.translators.some((m) => m.id === last.translator) ? last.translator : info.translators[0]?.id || "");
  const [agreed, setAgreed] = useState(false);
  /* The boxes start as the Settings say; back from a look at the Settings, each as it was left, unless the Settings
     changed its own default meanwhile (then the new default). */
  const defaults = { keep: info.keep !== false, keepSounds: info.keep_sounds === true,      // Settings, Conversation, What is kept
                     voice: !!(info.voice_possible && info.voice), otherVoice: info.other_voice };   // …, The translated voice
  const [away] = useState(cameBack);
  const box = (name, fallback) => (away && away.defaults[name] === defaults[name] && name in away.state ? away.state[name] : fallback);
  const [keep, setKeep] = useState(box("keep", defaults.keep));
  const [keepSounds, setKeepSounds] = useState(box("keepSounds", defaults.keepSounds));
  const [voice, setVoice] = useState(box("voice", defaults.voice));
  const [cloneOther, setCloneOther] = useState(away?.defaults.otherVoice === defaults.otherVoice && away.state.cloneOther === true);   // « neutral »: their voice only with their agreement
  useEffect(() => {                                        // a link to the Settings followed: the boxes as they are
    const leave = (e) => {
      if (!e.target.closest?.('a[href^="/settings"]')) return;
      try { sessionStorage.setItem(AWAY_KEY, JSON.stringify({ defaults, state: { keep, keepSounds, voice, cloneOther } })); } catch (err) { /* not kept */ }
    };
    document.addEventListener("click", leave, true);
    return () => document.removeEventListener("click", leave, true);
  }, [keep, keepSounds, voice, cloneOther, info]);
  const engines = info.voice_engines || [];                 // the Conversation's, in order (Settings, Engines, Voice)
  const [voiceEngine, setVoiceEngine] = useState(engines.some((e) => e.id === last.voiceEngine) ? last.voiceEngine : "auto");
  const [devices, setDevices] = useState(null);           // null: not looked for yet
  const [device, setDevice] = useState("");
  useEffect(() => {
    navigator.mediaDevices?.enumerateDevices?.().then((all) => {
      const mics = all.filter((d) => d.kind === "audioinput" && d.deviceId);
      setDevices(mics);
      if (last.device && mics.some((d) => d.deviceId === last.device && d.label)) setDevice(last.device);   // still plugged in
    }).catch(() => setDevices([]));
  }, []);
  /* Kept as soon as changed, not only at the start: after a look at the Settings, the screen comes back as it was left
     (its boxes take the Settings, which may just have changed them). The microphone, not before it is found. */
  useEffect(() => keepChoices({ me, other, translator, device: devices ? device : last.device, voiceEngine }),
            [me, other, translator, device, devices, voiceEngine]);
  const chosen = info.translators.find((m) => m.id === translator);
  const same = me === other;
  return html`
    <section class="card conv-choice">
      <h2>${T("v2.conv.who")}</h2>
      <div class="conv-people">
        <div class="conv-person"><strong>${T("v2.conv.you")}</strong>
          <label>${T("v2.conv.language")} <${LanguageSelect} value=${me} onChange=${setMe} /></label>
          <span class="help">${T("v2.conv.you_help")}</span></div>
        <button type="button" class="secondary conv-swap" title=${T("v2.conv.swap")} aria-label=${T("v2.conv.swap")}
                disabled=${!other} onClick=${() => { setMe(other); setOther(me); }}>${SWAP}</button>
        <div class="conv-person"><strong>${T("v2.conv.other_person")}</strong>
          <label>${T("v2.conv.language")} <${LanguageSelect} value=${other} onChange=${setOther} detect /></label>
          <span class="help">${T("v2.conv.other_help")}</span></div>
      </div>
      ${same && html`<p class="attention">${T("v2.conv.same")}</p>`}

      <h2>${T("v2.conv.how")}</h2>
      <div class="conv-grid">
        <label>${T("v2.conv.mic")}
          <select value=${device} onChange=${(e) => setDevice(e.target.value)}>
            <option value="">${T("v2.conv.mic_default")}</option>
            ${(devices || []).filter((d) => d.label).map((d) => html`<option value=${d.deviceId}>${d.label}</option>`)}
          </select></label>
        <label>${T("v2.conv.translator")}
          <select value=${translator} onChange=${(e) => { setTranslator(e.target.value); setAgreed(false); }}>
            ${info.translators.map((m) => html`<option value=${m.id}>${m.name}${m.paid ? ` (${T("v2.conv.paid")})` : ""}</option>`)}
          </select></label>
      </div>
      ${chosen?.paid && html`
        <label class="check attention conv-spend"><input type="checkbox" checked=${agreed} onChange=${(e) => setAgreed(e.target.checked)} />
          <span>${T("v2.conv.spend", { name: chosen.name, cost: chosen.cost || "?", n: chosen.estimate_turns })}</span></label>`}
      <div class="live-outputs">
        <label class="check"><input type="radio" name="turns" checked />
          <span><strong>${T("v2.conv.turns")}</strong> ${T("v2.conv.turns_text")}
          <span class="help">${T("v2.conv.turns_help")}</span></span></label>
        <label class="check disabled"><input type="radio" name="turns" disabled />
          <span><strong>${T("v2.conv.continuous")}</strong> ${T("v2.conv.continuous_text")} <span class="chip subtle">${T("v2.conv.later")}</span></span></label>
      </div>

      <h2 class="conv-h-link">${T("v2.conv.gets")} ${!info.remote && html`<a class="conv-settings" href="/settings?back=conversation#conversation">${T("v2.conv.settings")}</a>`}</h2>
      <div class="live-outputs">
        <label class="check"><input type="checkbox" checked disabled /> <span><strong>${T("v2.conv.text")}</strong> ${T("v2.conv.text_more")}
          <span class="help">${T("v2.conv.engines", { transcription: info.transcription || "—", translator: chosen?.name || "—" })}</span></span></label>
        <label class=${`check ${info.voice_possible ? "" : "disabled"}`}>
          <input type="checkbox" checked=${voice} disabled=${!info.voice_possible} onChange=${(e) => setVoice(e.target.checked)} />
          <span><strong>${T("v2.conv.voice")}</strong> ${T("v2.conv.voice_more")}
          <span class="help">${T(info.voice_possible ? "v2.conv.voice_help" : "v2.conv.voice_missing")}</span>
          ${voice && info.other_voice === "cloned" && html`<span class="attention conv-warn">${T("v2.conv.clone_warn")}</span>`}</span></label>
        ${voice && engines.length > 1 && html`
          <label class="check conv-sub conv-engine"><strong>${T("v2.conv.voice_engine")}</strong>
            <select class="inline" value=${voiceEngine} onChange=${(e) => setVoiceEngine(e.target.value)}>
              <option value="auto">${T("v2.conv.voice_auto", { first: engines[0].name, second: engines[1].name })}</option>
              ${engines.map((e) => html`<option value=${e.id}>${T("v2.conv.voice_only", { name: e.name })}</option>`)}
            </select></label>`}
        ${voice && engines.length > 0 && html`<${CloneUnlock} engine=${voiceEngine === "auto" ? engines[0].id : voiceEngine} quiet=${true} />`}
        ${voice && info.other_voice === "neutral" && html`
          <label class="check conv-sub"><input type="checkbox" checked=${cloneOther} onChange=${(e) => setCloneOther(e.target.checked)} />
            <span><strong>${T("v2.conv.clone_agreed")}</strong> <span class="help">${T("v2.conv.clone_agreed_help")}</span>
            ${cloneOther && html`<span class="attention conv-warn">${T("v2.conv.clone_warn")}</span>`}</span></label>`}
        <label class="check"><input type="checkbox" checked=${keep} onChange=${(e) => setKeep(e.target.checked)} />
          <span><strong>${T("v2.conv.keep")}</strong> ${info.hand_name ? T("v2.conv.keep_more_hand", { name: info.hand_name }) : T("v2.conv.keep_more")}</span></label>
        <label class=${`check conv-sub ${keep ? "" : "disabled"}`}>
          <input type="checkbox" checked=${keep && keepSounds} disabled=${!keep} onChange=${(e) => setKeepSounds(e.target.checked)} />
          <span><strong>${T("v2.conv.keep_sounds")}</strong> ${T("v2.conv.keep_sounds_more")}
          ${keep && keepSounds && html`<span class="attention conv-warn">${T("v2.conv.keep_sounds_help")}</span>`}</span></label>
      </div>

      ${error && html`<p class="error">${error}</p>`}
      <p class="help">${T("v2.conv.rights")}</p>
      <div class="live-actions"><span class="spacer"></span>
        <button type="button" class="primary live-start" disabled=${same || !translator || (chosen?.paid && !agreed)}
                onClick=${() => { start({ me, other, translator, keep, keep_sounds: keep && keepSounds, voice, voice_engine: voiceEngine,
                                          clone_other: info.other_voice === "cloned" || cloneOther, spend_agreed: !!(chosen?.paid && agreed) }, device); }}>
          ${T("v2.conv.start")}</button></div>
    </section>`;
}

const Meter = ({ level }) => html`
  <span class="meter" aria-hidden="true">${[...Array(12)].map((_, i) => html`<i class=${i < level ? "on" : ""}></i>`)}</span>`;

/* The button of one person, in their language. Held: the pointer is captured, so the button keeps it until it is
   released even if the screen moves under it (a turn added above pushes the buttons down). */
function TalkButton({ who, conv, recording, level, press, release }) {
  const lang = who === "me" ? conv.me : conv.other;
  const on = recording === who;
  const label = who === "me" ? T(on ? "v2.conv.speaking" : "v2.conv.i_speak")
    : (on ? SPEAKING : TURN)[lang] || T(on ? "v2.conv.speaking" : "v2.conv.their_turn");
  const key = who === "me" ? T("v2.conv.key_space") : T("v2.conv.key_enter");
  const down = (e) => {
    if (e.button > 0) return;
    e.preventDefault();
    try { e.currentTarget.setPointerCapture(e.pointerId); } catch (err) { /* an old browser: pointerup still ends it */ }
    press(who);
  };
  return html`
    <button type="button" class=${`conv-talk ${who} ${on ? "on" : ""}`} aria-pressed=${on}
            onPointerDown=${down} onPointerUp=${() => release(who)} onPointerCancel=${() => release(who)}
            onLostPointerCapture=${() => release(who)} onContextMenu=${(e) => e.preventDefault()}>
      ${MIC}<span><strong>${label}</strong><span>${lang ? ownName(lang) : nameOf(lang)} · ${key}</span></span>
      ${on && html`<${Meter} level=${level} />`}
    </button>`;
}

/* A sound heard again: ▶, ■ while it plays (a click stops it). What was really said into the microphone (kept by the
   page while it is open), or the translation said. `auto`: the translated voice playing by itself, just made: the
   speaker, its waves moving, a click cuts it; then ▶ like the others. One player for the page: a sound started stops
   the one before. */
const player = new Audio();
/* The sounds the page holds (the recordings of the turns, the translations said), by the address that plays them:
   « Share » sends the sound itself (the page's security policy lets it fetch the service only, not a blob: address). */
const SOUNDS = new Map();
const held = (blob) => { const url = URL.createObjectURL(blob); SOUNDS.set(url, blob); return url; };
const letGo = (url) => { URL.revokeObjectURL(url); SOUNDS.delete(url); };
const PLAYER_EVENTS = ["play", "pause", "ended", "emptied", "error"];
function Play({ url, label = "v2.conv.play", auto = false }) {
  const [on, setOn] = useState(false);
  useEffect(() => {
    const sync = () => setOn(player.src === url && !player.paused);
    PLAYER_EVENTS.forEach((e) => player.addEventListener(e, sync));
    return () => PLAYER_EVENTS.forEach((e) => player.removeEventListener(e, sync));
  }, [url]);
  const click = () => {
    if (on || auto) { player.pause(); return; }
    if (player.src !== url) player.src = url;
    player.currentTime = 0;
    player.play().catch(() => player.pause());          // refused: the button does not stay lit
  };
  const [cls, icon, tip] = auto ? ["speaking", SPEAKER, "v2.conv.voice_cut"] : on ? ["on", STOP, "v2.conv.stop"] : ["", PLAY, label];
  return html`
    <button type="button" class=${`conv-play ${cls}`} title=${T(tip)} aria-label=${T(tip)}
            onPointerDown=${(e) => e.preventDefault()} onClick=${click}>${icon}</button>`;
}

/* A sound handed to another application (a messaging one…): the service makes an M4A of it, which they play (a
   recording of the page is WebM, a translation said is WAV), then the share sheet of the device takes it, with the
   sentence as its text; a browser that cannot share a file saves it. Sharing must follow a touch closely: when making
   the file took too long for the browser, the button says the sound is ready and the next touch shares at once. */
function Share({ url, name, text, failed }) {
  const [state, setState] = useState("");                 // "", "working", "ready"
  const file = useRef(null);
  function save() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(file.current);
    a.download = file.current.name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  }
  async function give(again) {
    try {
      await navigator.share({ files: [file.current], text });
      setState("");
    } catch (e) {
      if (e.name === "AbortError") setState("");                           // given up in the share sheet
      else if (e.name === "NotAllowedError" && !again) setState("ready");   // too long after the touch: the next one shares
      else { save(); setState(""); }
    }
  }
  async function click() {
    failed("");
    if (state === "ready") { give(true); return; }
    setState("working");
    try {
      const sound = SOUNDS.get(url);
      const r = await fetch("/api/conversation/shareable", { method: "POST", body: sound,
                                                             headers: { "Content-Type": sound.type || "audio/webm", "X-Language": I18N.language } });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || `${r.status}`);
      file.current = new File([await r.blob()], `${name}.m4a`, { type: "audio/x-m4a" });
    } catch (e) {
      setState("");
      failed(T("v2.conv.share_failed", { detail: e.message === "Failed to fetch" ? T("ui.service_down") : e.message }));
      return;
    }
    if (navigator.canShare?.({ files: [file.current] })) give(false);
    else { save(); setState(""); }
  }
  const tip = T(state === "working" ? "v2.conv.share_working" : state === "ready" ? "v2.conv.share_ready" : "v2.conv.share");
  return html`
    <button type="button" class=${`conv-play conv-share ${state}`} title=${tip} aria-label=${tip} disabled=${state === "working"}
            onClick=${click}>${SHARE}</button>`;
}

/* Before a translation, its voice: the speaker pulsing while it is made (it is about to speak: not over it), then
   playing by itself (see Play), then ▶; greyed when no voice could say it. */
const Said = ({ turn, share }) => (turn.voiceUrl ? html`<${Play} url=${turn.voiceUrl} label="v2.conv.hear_voice" auto=${!!turn.auto} />${
  share && html`<${Share} url=${turn.voiceUrl} name=${`${share.name}-${turn.target}`} text=${turn.translated} failed=${share.failed} />`}`
  : turn.voice && !turn.voiceError ? html`<span class="conv-voice-wait" title=${T("v2.conv.voice_coming")}>${SPEAKER}</span>`
    : turn.voiceError ? html`<span class="conv-voice-wait off" title=${turn.voiceError}>${SPEAKER}</span>` : "");

/* Who spoke: their name in their colour (the colour of their button), then the languages; ▶ to hear the turn again
   (and, on the end screen, its sound handed to another application). */
const Who = ({ who, play, share, children }) => html`
  <span class="conv-who">${play && html`<${Play} url=${play} />`}${play && share && html`<${Share} url=${play} ...${share} />`}<b class="conv-name">${T(who === "me" ? "v2.conv.you" : "v2.conv.other_short")}</b> ${children}</span>`;

/* A turn before the last one, in small. */
function Bubble({ turn, share }) {
  return html`
    <div class=${`conv-turn ${turn.who}`}>
      <${Who} who=${turn.who} play=${turn.play} share=${share && { ...share, text: turn.said }}>${nameOf(turn.language)}</${Who}>
      <span class="conv-said">${turn.said}</span>
      ${(turn.translated || turn.note) && html`<span class=${`conv-tr ${turn.translated ? "" : "waiting"}`}><${Said} turn=${turn} share=${share} />${turn.translated || turn.note}</span>`}
    </div>`;
}

/* The end of the thread, in large: who is speaking while they speak, then « translating », then the last turn, its
   translation for the one who listens; on the side of the one who spoke. */
function Last({ conv, recording, level, pending, last, box }) {
  if (recording) {
    const lang = recording === "me" ? conv.me : conv.other;
    return html`
      <div class=${`conv-turn last ${recording}`} ref=${box}>
        <${Who} who=${recording}>${nameOf(lang)}</${Who}>
        <p class="conv-big waiting">${(recording === "other" && SPEAKING[lang]) || T("v2.conv.speaking")}</p>
        <${Meter} level=${level} />
        <span class="conv-said">${T("v2.conv.on_release")}</span>
      </div>`;
  }
  if (pending.length) {
    const p = pending[pending.length - 1];
    return html`
      <div class=${`conv-turn last ${p.who}`} ref=${box}>
        <${Who} who=${p.who}></${Who}>
        <p class="conv-big waiting">${T("v2.conv.translating")}</p>
      </div>`;
  }
  if (!last) return html`<p class="help conv-empty" ref=${box}>${T("v2.conv.empty")}</p>`;
  const text = last.translated || last.note;
  const size = text.length <= 90 ? "short" : text.length <= 220 ? "medium" : "long";      // a long turn in smaller letters
  return html`
    <div class=${`conv-turn last ${last.who}`} ref=${box}>
      <${Who} who=${last.who} play=${last.play}>${nameOf(last.language)}${last.translated ? ` → ${nameOf(last.target)}` : ""}</${Who}>
      <span class="conv-said">${last.said}</span>
      <p class=${`conv-big ${size} ${last.translated ? "" : "waiting"}`} lang=${last.translated ? last.target : undefined}><${Said} turn=${last} />${text}</p>
    </div>`;
}

/* The display put in full screen, or back; a browser that refuses leaves the page over its whole window. */
function fullscreen(on) {
  try {
    const p = on ? document.documentElement.requestFullscreen?.() : document.fullscreenElement && document.exitFullscreen?.();
    p?.catch?.(() => {});
  } catch (e) { /* the page still covers its window */ }
}

function Running({ conv, info, recording, level, pending, error, press, release, end }) {
  const [now, setNow] = useState(Date.now());
  const [full, setFull] = useState(false);
  const thread = useRef(null);
  const box = useRef(null);
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  useLayoutEffect(() => {                             // the last turn first: whole at the bottom with the end of the one
    const t = thread.current;                         // before above it, or, too long, its start at the top
    const b = box.current;
    if (!t || !b) return;
    t.scrollTop = b.offsetHeight <= t.clientHeight ? t.scrollHeight : b.offsetTop - 2;          // offsetTop: within the thread (positioned)
  }, [conv.turns.length, pending.length, recording, full]);
  useEffect(() => {                                   // Escape, or the browser leaving its full screen: back to the page
    const left = () => { if (!document.fullscreenElement) setFull(false); };
    const esc = (e) => { if (e.key === "Escape") { setFull(false); fullscreen(false); } };
    document.addEventListener("fullscreenchange", left);
    window.addEventListener("keydown", esc);
    return () => { document.removeEventListener("fullscreenchange", left); window.removeEventListener("keydown", esc); fullscreen(false); };
  }, []);
  function toggle(e) {
    e.currentTarget.blur();                           // the space bar stays the one of speaking
    setFull(!full);
    fullscreen(!full);
  }
  const busy = recording || pending.length;
  const last = busy ? null : conv.turns[conv.turns.length - 1];
  const before = busy ? conv.turns : conv.turns.slice(0, -1);
  const talk = (who) => html`<${TalkButton} who=${who} conv=${conv} recording=${recording} level=${level} press=${press} release=${release} />`;
  return html`
    <section class=${`card conv-stage ${full ? "full" : ""}`}>
      <div class="live-row conv-top">
        <span class="live-dot">${T("v2.conv.title")}</span>
        <span class="live-time">${clock((now - conv.started * 1000) / 1000)}</span>
        <span class="live-source" title=${engineNames(info, conv)}>${nameOf(conv.me)} ⇄ ${nameOf(conv.other)}</span>
        ${conv.file && html`<span class="chip subtle" title=${`${T("v2.conv.written")} ${conv.file}`}>${T("v2.conv.kept")}</span>`}
        ${conv.voice && html`<${VoiceChip} voice=${conv.voice} />`}
        <span class="spacer"></span>
        <button type="button" class="secondary conv-full-btn" title=${T("v2.conv.fullscreen_title")} onClick=${toggle}>
          ${T(full ? "v2.conv.leave_fullscreen" : "v2.conv.fullscreen")}</button>
        <button type="button" class="secondary danger-text" onClick=${end}>${T("v2.conv.end")}</button>
      </div>
      <div class="conv-thread" ref=${thread} aria-live="polite">
        ${before.map((t, i) => html`<${Bubble} key=${i} turn=${t} />`)}
        <${Last} conv=${conv} recording=${recording} level=${level} pending=${pending} last=${last} box=${box} />
      </div>
      ${error && html`<p class="error">${error}</p>`}
      <div class="conv-buttons">${talk("me")}${talk("other")}</div>
    </section>`;
}

/* The state of the translated voice in the top line: loading (the first time, WSL and the model: about 15 s), the
   engine saying the sentences (OmniVoice on the card, Pocket TTS on the processor when the card cannot), or off and why. */
const VoiceChip = ({ voice }) => {
  const [cls, key] = voice.state === "starting" ? ["subtle", "v2.conv.voice_loading"]
    : voice.state === "ready" ? ["ok", voice.engine === "pocket" ? "v2.conv.voice_pocket" : "v2.conv.voice_omnivoice"]
      : ["error", "v2.conv.voice_off"];
  return html`<span class=${`chip ${cls}`} title=${voice.detail || ""}>${T(key)}</span>`;
};

/* The engines of the conversation, said in a tooltip and at the end (not on the screen of the turns: chosen before). */
const engineNames = (info, conv) => T("v2.conv.engines", {
  transcription: info.transcription || "—", translator: info.translators.find((m) => m.id === conv.translator)?.name || conv.translator });

const megabytes = (n) => new Intl.NumberFormat(I18N.language, { style: "unit", unit: "megabyte", maximumFractionDigits: 1 })
  .format(Math.max(n / 2 ** 20, 0.1));

/* The end: what it was, the .txt, the actions (the sounds kept, if asked, sent to the recycle bin in two clicks, the
   text staying), then the turns again, under them, as long as they are (each with ▶ while the page is open): the
   actions never pushed out of the screen. Next to each ▶, the sound handed to another application (Share). */
function Done({ conv, info, again, trashSounds }) {
  const seconds = (conv.ended || Date.now() / 1000) - conv.started;
  const text = conv.turns.map((t) => `${t.who === "me" ? T("v2.conv.you") : T("v2.conv.other_short")} : ${t.said}${t.translated ? `\n→ ${t.translated}` : ""}`).join("\n\n");
  const [copied, setCopied] = useState(false);
  const [sure, setSure] = useState(false);
  const [trash, setTrash] = useState(null);                // null, "working", or the answer {trashed, count}
  const [shareError, setShareError] = useState("");        // a sound that could not be made shareable
  async function throwAway() {
    if (!sure) { setSure(true); return; }
    setTrash("working");
    setTrash(await trashSounds());
  }
  return html`
    <section class="card live-done">
      <h2>${T("v2.conv.done")}</h2>
      <p>${T("v2.conv.done_summary", { time: clock(seconds), n: conv.turns.length, me: nameOf(conv.me), other: nameOf(conv.other) })}</p>
      <p class="help">${engineNames(info, conv)}</p>
      ${conv.ended_by === "idle" && html`<p class="help">${T("v2.conv.ended_idle", { min: info.idle_end_min })}</p>`}
      ${conv.ended_by === "gone" && html`<p class="help">${T("conv.err.unknown")}</p>`}
      ${conv.handed?.ok && html`<p class="conv-ok">${T("v2.conv.handed", { name: info.hand_name || T("v2.conv.hand_default") })}</p>`}
      ${conv.handed && !conv.handed.ok && html`<p class="error">${T("v2.conv.hand_failed", { detail: conv.handed.detail })}</p>`}
      ${conv.file && html`<p class="help"><code class="path">${conv.file}</code></p>`}
      ${conv.sounds_count > 0 && !trash?.trashed && html`
        <p class="help">${T("v2.conv.sounds_kept", { n: conv.sounds_count, size: megabytes(conv.sounds_bytes) })} <code class="path">${conv.sounds}</code></p>`}
      ${trash?.trashed && html`<p class="conv-ok">${T("v2.conv.trashed", { n: trash.count })}</p>`}
      ${trash && trash !== "working" && !trash.trashed && html`<p class="error">${trash.error || T("v2.conv.trash_unavailable")}</p>`}
      <div class="live-actions">
        ${conv.file && !info?.remote && html`<button type="button" class="secondary" onClick=${() => api("POST", "/api/open", { path: conv.file.replace(/\/[^/]*$/, "") })}>${T("v2.conv.open_folder")}</button>`}
        <button type="button" class="secondary" disabled=${!conv.turns.length}
                onClick=${() => navigator.clipboard?.writeText(text).then(() => setCopied(true))}>${T(copied ? "v2.conv.copied" : "v2.conv.copy")}</button>
        ${conv.sounds_count > 0 && !trash?.trashed && html`
          <button type="button" class=${`danger-primary conv-trash ${sure ? "sure" : ""}`} disabled=${trash === "working"} onClick=${throwAway}>
            ${TRASH}${sure ? T("v2.conv.trash_confirm", { n: conv.sounds_count, size: megabytes(conv.sounds_bytes) }) : T("v2.conv.trash_sounds")}</button>
          ${sure && trash !== "working" && html`<button type="button" class="secondary" onClick=${() => setSure(false)}>${T("ui.cancel")}</button>`}`}
        <span class="spacer"></span>
        <button type="button" class="primary" onClick=${again}>${T("v2.conv.again")}</button>
      </div>
      ${conv.turns.some((t) => t.play || t.voiceUrl) && html`<p class="help conv-share-help">${T("v2.conv.share_help")}</p>`}
      ${shareError && html`<p class="error">${shareError}</p>`}
      ${conv.turns.length > 0 && html`<div class="conv-thread conv-done-thread">${conv.turns.map((t, i) => html`
        <${Bubble} key=${i} turn=${t} share=${{ name: `conversation-${i + 1}`, failed: setShareError }} />`)}</div>`}
    </section>`;
}

function App() {
  useStore();                                         // drawn again when the language changes (header.js)
  const [info, setInfo] = useState(null);
  const [conv, setConv] = useState(null);
  const [screen, setScreen] = useState("choice");
  const [error, setError] = useState("");
  const [recording, setRecording] = useState(null);
  const [pending, setPending] = useState([]);
  const [level, setLevel] = useState(0);
  const mic = useRef({});                                // stream, recorder, chunks, started, analyser

  useEffect(() => {
    api("GET", "/api/conversation").then((d) => { setInfo(d); window.pageReady(); }).catch((e) => { setError(e.message); window.pageReady(); });
  }, []);

  const stopMic = () => { mic.current.stream?.getTracks().forEach((t) => t.stop()); mic.current.audio?.close?.(); mic.current = {}; };

  async function start(body, device) {
    setError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: device ? { deviceId: { exact: device } } : true });
      const audio = new AudioContext();
      audio.resume?.();                                 // created on the click: running, but some browsers start it suspended
      const analyser = audio.createAnalyser();
      analyser.fftSize = 512;
      audio.createMediaStreamSource(stream).connect(analyser);
      mic.current = { stream, audio, analyser };
    } catch (e) {
      setError(T("v2.conv.no_mic", { detail: e.message || e.name }));
      return;
    }
    try {
      setConv(await api("POST", "/api/conversation", body));
      setPending([]);
      setScreen("running");
    } catch (e) {
      stopMic();
      setError(e.message);
    }
  }

  function press(who) {
    const m = mic.current;
    if (!m.stream || m.recorder) return;
    player.pause();                                     // a voice still playing would go into the microphone
    const type = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4"].find((t) => window.MediaRecorder?.isTypeSupported?.(t)) || "";
    const recorder = new MediaRecorder(m.stream, { audioBitsPerSecond: SOUND_BITS, ...(type ? { mimeType: type } : {}) });
    const chunks = [];
    recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    Object.assign(m, { recorder, chunks, who, started: Date.now() });
    recorder.start();
    setRecording(who);
    const tick = () => {                                 // the level of the voice while it records
      if (!mic.current.recorder) { setLevel(0); return; }
      const data = new Uint8Array(m.analyser.fftSize);
      m.analyser.getByteTimeDomainData(data);
      const rms = Math.sqrt(data.reduce((s, v) => s + ((v - 128) / 128) ** 2, 0) / data.length);
      setLevel(Math.min(12, Math.round(rms * 60)));
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  function release(who) {
    const m = mic.current;
    if (!m.recorder || m.who !== who) return;
    const { recorder, chunks, started } = m;
    m.recorder = null;
    setRecording(null);
    recorder.onstop = () => {
      if (Date.now() - started < MIN_TURN_MS) return;      // a click, not a turn
      const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
      send(who, blob);
    };
    recorder.stop();
  }

  async function send(who, blob) {
    const mark = { who };
    setPending((p) => [...p, mark]);
    try {
      const r = await fetch(`/api/conversation/${conv.id}/turn?who=${who}`, { method: "POST", body: blob,
                                                                            headers: { "Content-Type": blob.type, "X-Language": I18N.language } });
      const d = await r.json().catch(() => ({}));
      if (r.status === 404) { ended("gone"); return; }            // ended meanwhile: by itself, or another one started
      if (!r.ok) throw new Error(d.error || `${r.status}`);
      if (d.said) setConv((c) => ({ ...c, other: c.other || (who === "other" ? d.language : c.other), turns: [...c.turns, { ...d, play: held(blob) }] }));
      else setError(T("v2.conv.nothing_heard"));
      if (d.said) setError("");
      if (d.voice) hear(d.voice);
    } catch (e) {
      setError(e.message === "Failed to fetch" ? T("ui.service_down") : e.message);
    } finally {
      setPending((p) => p.filter((x) => x !== mark));
    }
  }

  /* The translation of turn `n` said aloud: fetched as soon as it is made, played at once (unless someone is
     speaking: it would go into the microphone), kept for ▶. While it plays by itself, `auto`: its speaker. */
  async function hear(n) {
    const mark = (change) => setConv((c) => (c ? { ...c, turns: c.turns.map((t) => (t.voice === n ? { ...t, ...change } : t)) } : c));
    try {
      const r = await fetch(`/api/conversation/${conv.id}/voice/${n}`, { headers: { "X-Language": I18N.language } });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || `${r.status}`);
      const url = held(await r.blob());
      const auto = !mic.current.recorder;
      mark({ voiceUrl: url, auto });
      refreshVoice();                                    // the engine may have changed (the card taken: Pocket TTS)
      if (auto) {
        const over = () => {                             // ended, stopped, or another sound: ▶ from now on
          if (player.src === url && !player.paused) return;
          mark({ auto: false });
          PLAYER_EVENTS.forEach((e) => player.removeEventListener(e, over));
        };
        player.src = url;
        player.play().catch(over);
        PLAYER_EVENTS.forEach((e) => player.addEventListener(e, over));
      }
    } catch (e) {
      mark({ voiceError: e.message === "Failed to fetch" ? T("ui.service_down") : e.message });
    }
  }

  async function refreshVoice() {                        // while the voice loads: its state, for the top line
    try {
      const d = await api("GET", "/api/conversation");
      if (d.conversation?.voice) setConv((c) => (c && c.id === d.conversation.id ? { ...c, voice: d.conversation.voice } : c));
    } catch (e) { /* the next look will tell */ }
  }
  useEffect(() => {
    if (screen !== "running" || conv?.voice?.state !== "starting") return undefined;
    const t = setInterval(refreshVoice, 2000);
    return () => clearInterval(t);
  }, [screen, conv?.voice?.state]);

  async function end(why = "") {
    try {
      const d = await api("POST", `/api/conversation/${conv.id}/end`, {});
      setConv((c) => ({ ...c, ended: d.ended, ended_by: why, file: d.file, handed: d.handed, sounds: d.sounds,
                        sounds_count: d.sounds_count, sounds_bytes: d.sounds_bytes }));
    } catch (e) {
      setConv((c) => ({ ...c, ended: Date.now() / 1000, ended_by: why }));
    }
    stopMic();
    setScreen("done");
  }

  /* Ended by the service, not by this page (by itself after idle_end_min, or another conversation started). */
  function ended(why) {
    setConv((c) => ({ ...c, ended: Date.now() / 1000, ended_by: why }));
    stopMic();
    setScreen("done");
  }

  /* Without a turn for idle_end_min, the page ends it a little before the service would (to show the text handed
     on); the page closed, it ends too (a beacon: the only request a closing page may still send). */
  useEffect(() => {
    const min = info?.idle_end_min;
    if (screen !== "running" || !min) return undefined;
    const t = setTimeout(() => end("idle"), Math.max(min * 60000 - 5000, 1000));
    return () => clearTimeout(t);
  }, [screen, conv?.id, conv?.turns.length, pending.length, recording, info]);
  useEffect(() => {
    if (screen !== "running" || !conv?.id) return undefined;
    const leave = () => navigator.sendBeacon?.(`/api/conversation/${conv.id}/end`);
    window.addEventListener("pagehide", leave);
    return () => window.removeEventListener("pagehide", leave);
  }, [screen, conv?.id]);

  /* The sounds kept on the disk, to the recycle bin; the ones the page holds go with them (nothing left to hear). */
  async function trashSounds() {
    try {
      const d = await api("POST", `/api/conversation/${conv.id}/sounds/trash`, {});
      if (d.trashed) forget();
      return d;
    } catch (e) {
      return { trashed: false, error: e.message };
    }
  }

  /* The sounds the page holds let go: the recordings (thrown away), and the translated voices too (a new conversation). */
  function forget(all = false) {
    player.pause();
    player.removeAttribute("src");
    setConv((c) => {
      if (!c) return c;
      c.turns.forEach((t) => { if (t.play) letGo(t.play); if (all && t.voiceUrl) letGo(t.voiceUrl); });
      return { ...c, turns: c.turns.map(({ play, voiceUrl, ...t }) => (all ? t : { ...t, voiceUrl })) };
    });
  }

  useEffect(() => {                                    // the space bar for you, Enter for the other person
    if (screen !== "running") return undefined;
    const keyOf = (e) => (e.code === "Space" ? "me" : e.key === "Enter" ? "other" : null);
    const inField = (e) => e.target.closest?.("input, select, textarea, button");
    const down = (e) => { const who = keyOf(e); if (!who || inField(e)) return; e.preventDefault(); if (!e.repeat) press(who); };
    const up = (e) => { const who = keyOf(e); if (!who || inField(e)) return; e.preventDefault(); release(who); };
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    return () => { window.removeEventListener("keydown", down); window.removeEventListener("keyup", up); };
  }, [screen, conv?.id]);

  useEffect(() => () => stopMic(), []);

  const body = !info ? html`<p class=${error ? "error" : "help"}>${error || T("v2.conv.loading")}</p>`
    : screen === "running" ? html`<${Running} conv=${conv} info=${info} recording=${recording} level=${level} pending=${pending}
                                             error=${error} press=${press} release=${release} end=${() => end()} />`
      : screen === "done" ? html`<${Done} conv=${conv} info=${info} trashSounds=${trashSounds}
                                          again=${() => { forget(true); setConv(null); setError(""); setScreen("choice"); }} />`
        : html`<${Choice} info=${info} start=${start} error=${error} />`;
  return html`
    <header>
      <h1>${T("ui.title")}</h1>
      <span class="spacer"></span>
      <${HeaderButtons} notify=${false} feedback=${false} settingsHref="/settings?back=conversation"
                        settingsLink=${!info?.remote} language=${!info?.remote} />
    </header>
    <main><${ModeFrame} active="conversation" alone=${info?.remote}>${body}</${ModeFrame}></main>`;
}

(async () => {
  await loadTranslations();
  translatePage(document.querySelector("footer.signature"));
  render(html`<${App} />`, document.getElementById("app"));
})();
