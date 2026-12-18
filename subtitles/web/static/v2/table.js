/* The Around the table tab: people around you speak another language, the service listens without a break (web/table.py);
   each sentence is a bubble in the order they come, what was said, then its translation as it is written, in the colour
   of who said it. A click on the name of a bubble names its voice. The button at the bottom (or the space bar), held:
   you speak, and the translation is said aloud.

   The screen is made for a laptop put on a table: the tabs and the footer leave while it listens, the text has its own
   size, the newest bubble stays in view. The service sends only the bubbles that changed (`rev`). */
/* global loadTranslations, translatePage, I18N */
import { render, useEffect, useLayoutEffect, useRef, useState } from "/static/vendor/preact-htm.js";
import { HeaderButtons } from "./header.js";
import { api, Confirm, html, languageName, T, useStore } from "./lib.js";
import { ModeFrame } from "./modes.js";

const LANGS = ["fr", "en", "es", "de", "it", "pt", "nl", "ar", "zh", "ja", "ru", "pl", "tr", "uk"];
const COLOURS = 10;                        // the classes c0 to c9 of table.css
const SIZES = [16, 18, 20, 23, 26, 30, 35];
const MIC = html`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>`;

const nameOf = (code) => languageName(code) || code;
const clock = (s) => `${Math.floor(s / 3600) ? `${Math.floor(s / 3600)}:` : ""}${String(Math.floor(s / 60) % 60).padStart(s >= 3600 ? 2 : 1, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const day = (t) => new Date(t * 1000).toLocaleDateString(I18N.language, { weekday: "long", day: "numeric", month: "long" });

/* The choices of the last table, kept by this browser: a convenience. The agreement to a paid translator is never kept. */
const LAST_KEY = "dsd.table.last";
function lastChoices() {
  try { return JSON.parse(localStorage.getItem(LAST_KEY) || "{}") || {}; } catch (e) { return {}; }
}
function keepChoices(choices) {
  try { localStorage.setItem(LAST_KEY, JSON.stringify({ ...lastChoices(), ...choices })); } catch (e) { /* private window: not kept */ }
}

function LanguageSelect({ value, onChange }) {
  return html`<select value=${value} onChange=${(e) => onChange(e.target.value)}>${LANGS.map((c) => html`<option value=${c}>${nameOf(c)}</option>`)}</select>`;
}

function DeviceSelect({ value, onChange, devices }) {
  return html`
    <select value=${value} onChange=${(e) => onChange(e.target.value)}>
      <option value="">${T("v2.live.windows", { name: devices.find((d) => d.default)?.name || "?" })}</option>
      ${devices.map((d) => html`<option value=${d.id}>${d.name}</option>`)}
    </select>`;
}

/* The voice that says what you say: the neutral one, or the one the settings add (recorded: with the name of whose it is). */
function VoiceChoice({ own, name, value, onChange }) {
  const label = (kind) => (kind === "recorded" && name ? T("v2.table.voice_named", { name }) : T(`v2.table.voice_${kind}`));
  return html`
    <div class="table-voice-choice" role="group" aria-label=${T("v2.table.voice_choice")}><span>${T("v2.table.voice_choice")}</span>
      ${["neutral", own].map((kind) => html`
        <button type="button" class="secondary" aria-pressed=${value === kind ? "true" : "false"}
                onClick=${(e) => { e.currentTarget.blur(); if (value !== kind) onChange(kind); }}>${label(kind)}</button>`)}
    </div>`;
}

/* The voices kept from the days before, and the button that removes them all at once. */
function KnownVoices({ known, onForgotten }) {
  const [asking, setAsking] = useState(false);
  const [said, setSaid] = useState("");
  async function forget() {
    setAsking(false);
    try {
      const d = await api("POST", "/api/table/voices/forget", {});
      setSaid(T("v2.table.forgotten", { n: d.removed }));
      onForgotten();
    } catch (e) { setSaid(e.message); }
  }
  if (!known.names.length) return said ? html`<p class="help table-known">${said}</p>` : null;
  return html`
    <p class="table-known"><span>${T("v2.table.known", { names: known.names.join(", "), date: day(known.until) })}</span>
      <button type="button" class="secondary danger table-forget" onClick=${() => setAsking(true)}>${T("v2.table.forget")}</button></p>
    ${asking && html`<${Confirm} title=${T("v2.table.forget_title")} text=${T("v2.table.forget_text")} yes=${T("v2.table.forget")}
                                 onYes=${forget} onNo=${() => setAsking(false)} />`}`;
}

function Choice({ info, start, error, reload }) {
  const ui = (I18N.language || "fr").split("-")[0];
  const last = lastChoices();
  const mics = info.devices.microphones, outputs = info.devices.outputs;
  const still = (list, id) => (list.some((d) => d.id === id) ? id : "");
  const [me, setMe] = useState(LANGS.includes(last.me) ? last.me : LANGS.includes(ui) ? ui : "fr");
  const [other, setOther] = useState(LANGS.includes(last.other) ? last.other : ui === "de" ? "fr" : "de");
  const [name, setName] = useState(last.name || "");
  const [familiar, setFamiliar] = useState(last.familiar !== false);
  const [mic, setMic] = useState(still(mics, last.mic));
  const [output, setOutput] = useState(still(outputs, last.output));
  const [translator, setTranslator] = useState(info.translators.some((m) => m.id === last.translator) ? last.translator : info.translator || info.translators[0]?.id || "");
  const [agreed, setAgreed] = useState(false);
  const [say, setSay] = useState(last.say !== false);
  const [myVoice, setMyVoice] = useState(info.my_voice === info.own_voice && info.own_voice ? info.own_voice : "neutral");   // not kept: the next person may not be you
  const [keep, setKeep] = useState("keep" in last ? last.keep === true : info.keep);
  const [keepVoices, setKeepVoices] = useState(last.keepVoices === true);
  useEffect(() => keepChoices({ me, other, name, familiar, mic, output, translator, say, keep, keepVoices }),
            [me, other, name, familiar, mic, output, translator, say, keep, keepVoices]);
  const chosen = info.translators.find((m) => m.id === translator);
  const away = [!info.transcription_here && T("v2.table.w_transcription"), !chosen?.here && T("v2.table.w_translation")].filter(Boolean);
  const same = me === other;
  return html`
    <section class="card conv-choice table-choice">
      ${!info.available && html`<p class="attention">${T("table.err.not_installed")}</p>`}
      <h2>${T("v2.table.who")}</h2>
      <div class="table-people">
        <div class="conv-person"><strong>${T("v2.table.you")}</strong>
          <label>${T("v2.conv.language")} <${LanguageSelect} value=${me} onChange=${setMe} /></label>
          <label>${T("v2.table.name")} <input type="text" class="table-my-name" maxlength="40" autocomplete="off" value=${name} onInput=${(e) => setName(e.target.value)} /></label>
          <span class="help">${T("v2.table.name_help")}</span></div>
        <div class="conv-person"><strong>${T("v2.table.them")}</strong>
          <label>${T("v2.conv.language")} <${LanguageSelect} value=${other} onChange=${setOther} /></label>
          <span class="help">${T("v2.table.them_help")}</span></div>
      </div>
      ${same && html`<p class="attention">${T("v2.conv.same")}</p>`}
      ${!info.speakers && html`<p class="attention">${T("v2.table.no_speakers")}</p>`}

      <h2>${T("v2.table.how")}</h2>
      <div class="conv-grid">
        <label>${T("v2.table.mic")} <${DeviceSelect} value=${mic} onChange=${setMic} devices=${mics} /></label>
        <label>${T("v2.conv.translator")}
          <select value=${translator} onChange=${(e) => { setTranslator(e.target.value); setAgreed(false); }}>
            ${info.translators.map((m) => html`<option value=${m.id}>${m.name}${m.paid ? ` (${T("v2.conv.paid")})` : ""}</option>`)}
          </select></label>
        ${info.voice && say && html`<label>${T("v2.table.output")} <${DeviceSelect} value=${output} onChange=${setOutput} devices=${outputs} /></label>`}
      </div>
      ${chosen?.paid && html`
        <label class="check attention conv-spend"><input type="checkbox" checked=${agreed} onChange=${(e) => setAgreed(e.target.checked)} />
          <span>${T("v2.conv.spend", { name: chosen.name, cost: chosen.cost || "?", n: chosen.estimate_turns })}</span></label>`}
      <p class=${`table-where ${away.length ? "away" : "here"}`}>${away.length ? T("v2.table.not_here", { what: away.join(", ") }) : T("v2.table.here")}</p>
      <div class="live-outputs">
        <label class="check"><input type="checkbox" checked=${info.voice && say} disabled=${!info.voice} onChange=${(e) => setSay(e.target.checked)} />
          <span><strong>${T("v2.table.say")}</strong> ${T("v2.table.say_more")}
            ${!info.voice && html`<span class="help">${T("v2.live.say_no_voice")}</span>`}</span></label>
        ${info.voice && say && info.own_voice && html`<${VoiceChoice} own=${info.own_voice} name=${info.own_voice_name} value=${myVoice} onChange=${setMyVoice} />`}
        <label class="check"><input type="checkbox" checked=${familiar} onChange=${(e) => setFamiliar(e.target.checked)} />
          <span><strong>${T("v2.table.familiar")}</strong> ${T("v2.table.familiar_more")}</span></label>
        <label class="check"><input type="checkbox" checked=${keep} onChange=${(e) => setKeep(e.target.checked)} />
          <span><strong>${T("v2.table.keep")}</strong> ${T("v2.table.keep_more")}</span></label>
        <label class="check"><input type="checkbox" class="table-keep-voices" checked=${keepVoices} onChange=${(e) => setKeepVoices(e.target.checked)} />
          <span><strong>${T("v2.table.keep_voices")}</strong> ${T("v2.table.keep_voices_more", { days: info.known.days })}</span></label>
      </div>
      <${KnownVoices} known=${info.known} onForgotten=${reload} />

      ${error && html`<p class="error">${error}</p>`}
      <p class="help">${T("v2.table.rights")}</p>
      <div class="live-actions"><span class="spacer"></span>
        <button type="button" class="primary live-start" disabled=${!info.available || same || !translator || (chosen?.paid && !agreed)}
                onClick=${() => start({ me, other, name, familiar, translator, mic, output, say: info.voice && say, my_voice: myVoice, keep, keep_voices: keepVoices,
                                        spend_agreed: !!(chosen?.paid && agreed) })}>${T("v2.table.start")}</button></div>
    </section>`;
}

const personName = (p) => (p ? p.name || T("v2.table.voice_n", { i: p.place + 1 }) : "?");
const colour = (p) => (p ? `c${p.place % COLOURS}` : "unknown");

/* Who a voice is: typed, or chosen among the names already given. A bubble that already has a name: all of theirs, or
   this one only (it was given to the wrong person). */
function NameForm({ line, person, people, save, close }) {
  const field = useRef(null);
  const [name, setName] = useState(person?.name || "");
  useLayoutEffect(() => { field.current.focus(); field.current.select(); }, []);      // at once: what is typed first is kept
  const ok = name.trim() && name.trim() !== person?.name;
  const others = people.filter((p) => p.name && p.id !== person?.id);
  const submit = (alone) => ok && save(line.n, name.trim(), alone);
  return html`
    <form class="table-name-form" onSubmit=${(e) => { e.preventDefault(); submit(false); }} onKeyDown=${(e) => { if (e.key === "Escape") close(); }}>
      <label>${T("v2.table.who_is_it")}
        <input ref=${field} type="text" maxlength="40" autocomplete="off" value=${name} onInput=${(e) => setName(e.target.value)} /></label>
      ${others.length > 0 && html`<div class="table-names">${others.map((p) => html`
        <button type="button" class=${`table-chip ${colour(p)}`} aria-pressed=${name.trim() === p.name ? "true" : "false"} onClick=${() => setName(p.name)}>${p.name}</button>`)}</div>`}
      <div class="table-name-actions">
        ${person?.name
          ? html`<button type="submit" class="secondary" disabled=${!ok}>${T("v2.table.name_all")}</button>
                 <button type="button" class="secondary" disabled=${!ok} onClick=${() => submit(true)}>${T("v2.table.name_one")}</button>`
          : html`<button type="submit" class="primary" disabled=${!ok}>${T("v2.table.name_ok")}</button>`}
        <button type="button" class="secondary" onClick=${close}>${T("v2.table.cancel")}</button>
      </div>
      <span class="help">${T("v2.table.same_name")}</span>
    </form>`;
}

function MyVoice({ line, again }) {
  if (!line.voice) return null;
  if (line.voice === "said") return again && html`<button type="button" class="table-again" onClick=${() => again(line.n)}>${T("v2.table.again_say")}</button>`;
  return html`<span class=${`table-voice ${line.voice}`}>${line.voice === "failed" ? T("v2.table.not_said", { error: line.voice_error || "?" })
    : T(line.voice === "playing" ? "v2.table.saying" : "v2.table.making")}</span>`;
}

function Bubble({ line, person, people, naming, setNaming, save, again, name }) {
  const mine = line.who === "me";
  return html`
    <li class=${`table-bubble ${mine ? "me" : colour(person)}`} data-n=${line.n}>
      ${mine ? html`<span class="table-who">${name || T("v2.table.you")}</span>`
        : html`<button type="button" class="table-who" title=${T("v2.table.name_them")} onClick=${() => setNaming(naming === line.n ? null : line.n)}>${personName(person)}</button>`}
      ${naming === line.n && html`<${NameForm} line=${line} person=${person} people=${people} save=${save} close=${() => setNaming(null)} />`}
      <span class="table-said" lang=${line.language}>${line.said}</span>
      ${line.translated ? html`<span class=${`table-tr${line.done ? "" : " writing"}`} lang=${line.target}>${line.translated}</span>`
        : line.unclear ? html`<span class="table-tr waiting">${T("v2.table.unclear")}</span>`
        : line.error ? html`<span class="table-tr failed">${T("v2.table.failed")}</span>`
        : !line.done && html`<span class="table-tr waiting">${T("v2.table.translating")}</span>`}
      ${mine && html`<${MyVoice} line=${line} again=${again} />`}
    </li>`;
}

function Bubbles({ table, lines, act }) {
  const [naming, setNaming] = useState(null);
  const byId = new Map(table.people.map((p) => [p.id, p]));
  const save = async (n, name, alone) => { if (await act("name", { n, name, ...(alone ? { alone: true } : {}) })) setNaming(null); };
  return html`
    <ol class="table-bubbles">
      ${lines.map((l) => html`<${Bubble} key=${l.n} line=${l} person=${byId.get(l.person)} people=${table.people} name=${table.name}
                                         naming=${naming} setNaming=${setNaming} save=${save} again=${table.ended ? null : (n) => act(`say/${n}`, {})} />`)}
    </ol>`;
}

/* The button to speak: held with the mouse, the finger or the space bar (not while a name is typed). */
function Talk({ table, act, voiceName }) {
  const held = useRef(false);
  const hold = (on) => {
    if (held.current === on) return;
    held.current = on;
    act("talk", { on });
  };
  useEffect(() => {
    const typing = (e) => e.target.closest?.("input, select, textarea, dialog, button:not(.table-talk)");
    const down = (e) => { if (e.code === "Space" && !typing(e)) { e.preventDefault(); if (!e.repeat) hold(true); } };
    const up = (e) => { if (e.code === "Space" && held.current) { e.preventDefault(); hold(false); } };
    const away = () => hold(false);                    // the window left while it is held: never left listening to you
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    window.addEventListener("blur", away);
    return () => { window.removeEventListener("keydown", down); window.removeEventListener("keyup", up); window.removeEventListener("blur", away); };
  }, []);
  const press = (e) => {
    if (e.button > 0) return;
    e.preventDefault();
    try { e.currentTarget.setPointerCapture(e.pointerId); } catch (err) { /* an old browser: pointerup still ends it */ }
    hold(true);
  };
  return html`
    <div class="table-bottom">
      ${table.notes.mine && html`<p class="attention">${table.notes.mine}</p>`}
      ${table.voice && table.own_voice && html`<${VoiceChoice} own=${table.own_voice} name=${voiceName} value=${table.my_voice} onChange=${(voice) => act("voice", { voice })} />`}
      <button type="button" class=${`table-talk${table.talking ? " on" : ""}`} aria-pressed=${table.talking ? "true" : "false"}
              onPointerDown=${press} onPointerUp=${() => hold(false)} onPointerCancel=${() => hold(false)} onLostPointerCapture=${() => hold(false)}
              onContextMenu=${(e) => e.preventDefault()}>
        ${MIC}<span><strong>${T(table.talking ? "v2.table.talk_on" : "v2.table.talk")}</strong>
        <span>${T(table.voice ? "v2.table.talk_help" : "v2.table.talk_help_text", { me: nameOf(table.me), other: nameOf(table.other) })}</span></span></button>
    </div>`;
}

function Running({ table, lines, act, stop, error, voiceName }) {
  const [now, setNow] = useState(Date.now() / 1000);
  useEffect(() => { const t = setInterval(() => setNow(Date.now() / 1000), 1000); return () => clearInterval(t); }, []);
  const [size, setSize] = useState(SIZES.includes(lastChoices().size) ? lastChoices().size : 20);
  const step = (by) => { const s = SIZES[Math.min(SIZES.length - 1, Math.max(0, SIZES.indexOf(size) + by))]; setSize(s); keepChoices({ size: s }); };
  const [asking, setAsking] = useState(false);
  /* The newest bubble in view while one is at the bottom; scrolled up to read, it no longer moves (as live.js). */
  const follow = useRef(true);
  useEffect(() => {
    const scrolled = () => { const d = document.documentElement; follow.current = d.scrollHeight - window.scrollY - window.innerHeight < 120; };
    window.addEventListener("scroll", scrolled, { passive: true });
    return () => window.removeEventListener("scroll", scrolled);
  }, []);
  useEffect(() => { if (follow.current) window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "instant" }); });
  const waits = [["transcription", "v2.live.p_transcription"], ["translation", "v2.live.p_translation"], ["speakers", "v2.table.p_speakers"], ["voice", "v2.table.p_voice"]]
    .filter(([k]) => !table.ready[k] && !table.notes[k] && !(k === "voice" && !table.voice)).map(([, label]) => T(label));
  const state = table.paused ? "paused" : table.speaking ? "hears" : "on";
  return html`
    <section class="card live-status table-status">
      <div class="live-row">
        <span class=${`live-dot ${state}`}>${T(`v2.table.${state}`)}</span>
        <span class="live-time">${clock(now - table.started)}</span>
        <span class="table-people-chips">${table.people.map((p) => html`<span class=${`table-chip ${colour(p)}`}>${personName(p)}</span>`)}</span>
        <button type="button" class="secondary table-size" onClick=${() => step(-1)} title=${T("v2.table.smaller")} aria-label=${T("v2.table.smaller")}>A−</button>
        <button type="button" class="secondary table-size" onClick=${() => step(1)} title=${T("v2.table.larger")} aria-label=${T("v2.table.larger")}>A+</button>
        <button type="button" class="secondary table-pause" aria-pressed=${table.paused ? "true" : "false"} onClick=${() => act("pause", { on: !table.paused })}>
          ${T(table.paused ? "v2.table.resume" : "v2.table.pause")}</button>
        <button type="button" class="primary danger-primary table-stop" onClick=${() => setAsking(true)}>${T("v2.table.stop")}</button>
      </div>
      ${asking && html`<${Confirm} title=${T("v2.table.stop_title")} text=${T("v2.table.stop_text")} yes=${T("v2.table.stop")}
                                   onYes=${() => { setAsking(false); stop(); }} onNo=${() => setAsking(false)} />`}
      ${waits.length > 0 && !table.error && html`<p class="help table-preparing">${T("v2.table.preparing", { what: waits.join(", ") })}</p>`}
      ${(error || table.error) && html`<p class="error">${error || table.error}</p>`}
      ${table.notes.speakers && html`<p class="attention">${T("v2.table.note_speakers", { detail: table.notes.speakers })}</p>`}
      ${table.notes.voiceprint && html`<p class="attention">${T("v2.table.note_voiceprint", { detail: table.notes.voiceprint })}</p>`}
      ${["translation", "transcription", "voice", "my_voice"].filter((k) => table.notes[k]).map((k) => html`<p class="attention">${table.notes[k]}</p>`)}
      ${table.silent && html`<p class="attention">${T("v2.table.silent", { name: table.mic })}</p>`}
    </section>
    <section class="card table-text" aria-live="polite" style=${{ fontSize: `${size}px` }}>
      ${lines.length ? html`<${Bubbles} table=${table} lines=${lines} act=${act} />` : html`<p class="help table-empty">${T("v2.table.empty")}</p>`}
    </section>
    <${Talk} table=${table} act=${act} voiceName=${voiceName} />`;
}

function Done({ table, lines, act, again, error }) {
  const [known, setKnown] = useState(null);
  const load = () => api("GET", "/api/table").then((d) => setKnown(d.known)).catch(() => {});
  useEffect(() => { if (table.closed) load(); }, [table.closed, table.rev]);      // the voices named, kept once it is closed
  return html`
    <section class="card live-done">
      <h2>${T("v2.table.done")}</h2>
      ${!table.closed && html`<p class="help">${T("v2.table.closing")}</p>`}
      <p>${T("v2.table.done_summary", { time: clock((table.ended || Date.now() / 1000) - table.started), n: table.count })}</p>
      ${table.file ? html`<p>${T("v2.table.done_file")} <code class="path">${table.file}</code></p>` : lines.length > 0 && html`<p class="help">${T("v2.table.done_lost")}</p>`}
      ${error && html`<p class="error">${error}</p>`}
      ${known && html`<${KnownVoices} known=${known} onForgotten=${load} />`}
      <div class="live-actions"><span class="spacer"></span><button type="button" class="primary" onClick=${again}>${T("v2.table.again")}</button></div>
    </section>
    ${lines.length > 0 && html`<section class="card table-text"><${Bubbles} table=${table} lines=${lines} act=${act} /></section>`}`;
}

function App() {
  useStore();                                         // drawn again when the language changes (header.js)
  const [info, setInfo] = useState(null);
  const [table, setTable] = useState(null);
  const [error, setError] = useState("");
  const lines = useRef(new Map());                      // n → line: the service sends those that changed
  const take = (d, whole = false) => {
    if (whole) lines.current = new Map();
    for (const l of d.lines) lines.current.set(l.n, l);
    setTable({ ...d, lines: undefined });
  };
  const load = () => api("GET", "/api/table").then((d) => { setInfo(d); if (d.table) take(d.table, true); window.pageReady(); })
    .catch((e) => { setError(e.message); window.pageReady(); });
  useEffect(() => { load(); }, []);
  useEffect(() => {
    if (!table?.id || table.closed) return undefined;
    const source = new EventSource(`/api/table/${table.id}/events`);
    source.onmessage = (e) => { try { take(JSON.parse(e.data)); } catch (err) { /* a broken event: the next one */ } };
    source.addEventListener("gone", () => source.close());
    return () => source.close();
  }, [table?.id]);
  useEffect(() => { document.documentElement.classList.toggle("table-listening", !!table && !table.ended); }, [table?.id, table?.ended]);
  async function start(body) {
    setError("");
    try { take(await api("POST", "/api/table", body), true); } catch (e) { setError(e.message); }
  }
  /* → done; an error is said, the page goes on */
  async function act(what, body) {
    try {
      const d = await api("POST", `/api/table/${table.id}/${what}`, body);
      if (d.lines) take(d);
      setError("");
      return true;
    } catch (e) { setError(e.message); return false; }
  }
  const stop = () => act("stop", {});
  const shown = [...lines.current.values()].sort((a, b) => a.n - b.n);
  const listening = table && !table.ended;
  const body = !info ? html`<p class="help">${error || T("v2.table.loading")}</p>`
    : listening ? html`<${Running} table=${table} lines=${shown} act=${act} stop=${stop} error=${error} voiceName=${info.own_voice_name} />`
    : table ? html`<${Done} table=${table} lines=${shown} act=${act} error=${error} again=${() => { setTable(null); setError(""); load(); }} />`
    : html`<${Choice} info=${info} start=${start} error=${error} reload=${load} />`;
  return html`
    <header><h1>dl-sub-dub</h1><span class="spacer"></span><${HeaderButtons} notify=${false} feedback=${false} /></header>
    <main><${ModeFrame} active="table" alone=${listening}>${body}</${ModeFrame}></main>`;
}

(async () => {
  await loadTranslations();
  translatePage(document.querySelector("footer.signature"));
  render(html`<${App} />`, document.getElementById("app"));
})();
