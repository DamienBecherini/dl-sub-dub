/* Cloning a voice with an engine whose model waits for conditions on Hugging Face (Pocket TTS): what is missing on
   this machine, said where the cloning is asked for (the quick settings of a project, the Dubbing tab of a video,
   the start of a Conversation, Settings > Installation), with the page to open for each step, the field for the
   token and a button to check again. The service says it (/api/voices/cloning, hub_access.py), asked once for each
   engine and kept in the store, so that every place shows the same thing. From another device these routes are not
   served: nothing is shown there, and the token is only ever typed on the machine itself. */
import { useEffect, useState } from "/static/vendor/preact-htm.js";
import { api, html, T, update, useStore } from "./lib.js";

const HUB = "https://huggingface.co";
const asked = new Set();                 // the engines already asked about, by their key

/* The key of an engine in the store: by its id, or by the role it has ("dubbing", "conversation"). */
export const cloningKey = ({ engine = "", role = "" }) => (engine ? `engine=${encodeURIComponent(engine)}` : `role=${role}`);

async function ask(key, fresh = false) {
  let status = null;
  try { status = await api("GET", `/api/voices/cloning?${key}${fresh ? "&fresh=1" : ""}`); } catch (e) { /* not for this device, or no such engine */ }
  update((st) => ({ cloning: { ...st.cloning, [key]: status } }));
  return status;
}

/* What the service says of the cloning of an engine (undefined until it answers; null when it does not say).
   `wanted`: asked only where a cloning is asked for. */
export function useCloning(key, wanted = true) {
  const s = useStore();
  useEffect(() => { if (wanted && !asked.has(key)) { asked.add(key); ask(key); } }, [key, wanted]);
  return (s.cloning || {})[key];
}

/* The engine cannot clone here yet: a neutral voice will speak, whatever was ticked. */
export const cloningLocked = (status) => !!(status && status.needed && status.state !== "ready");

const TROUBLE = { offline: "v2.clone.offline", error: "v2.clone.error", no_library: "v2.clone.error" };

/* `quiet`: nothing is shown when the engine can clone (the place has no room for a « ready » line). */
export function CloneUnlock({ engine = "", role = "", quiet = false }) {
  const key = cloningKey({ engine, role });
  const s = useCloning(key);
  const [busy, setBusy] = useState(false);
  const [token, setToken] = useState("");
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  if (!s || !s.needed) return null;
  if (s.state === "ready") return quiet ? null : html`<p class="clone-ready" role="status">✓ ${T("v2.clone.ready", { engine: s.name })}</p>`;
  const check = async () => { setBusy(true); setError(""); await ask(key, true); setBusy(false); };
  const give = async () => {
    setBusy(true); setError("");
    try {
      const status = await api("POST", "/api/voices/cloning/token", { engine: s.engine, token: token.trim() });
      update((st) => ({ cloning: { ...st.cloning, [key]: status } }));
      setToken("");                                // typed once: not left in the page
    } catch (e) { setError(e.message); }
    setBusy(false);
  };
  const signed = s.state === "terms";              // signed in: only the conditions are missing
  return html`
    <div class="clone-unlock" role="status">
      <strong>${T("v2.clone.locked", { engine: s.name })}</strong>
      ${TROUBLE[s.state] ? html`<p class="help">${T(TROUBLE[s.state], { engine: s.name, detail: s.detail || s.state })}</p>` : html`
        <p class="help">${T("v2.clone.meanwhile")}</p>
        <ol class="clone-steps">
          <li class=${signed ? "done" : ""}>
            <strong>${T("v2.clone.step_sign_in")}</strong>
            ${signed ? html` <span class="setup-mark ok">✓ ${T("v2.clone.signed_in")}</span>` : html`
              <p class="help">${T("v2.clone.sign_in_help")} <a href=${`${HUB}/join`} target="_blank" rel="noopener">${T("v2.clone.join")}</a>${" · "}
                <a href=${`${HUB}/settings/tokens`} target="_blank" rel="noopener">${T("v2.clone.new_token")}</a></p>
              <div class="clone-token">
                <label class="inline-field">${T("v2.clone.token")}
                  <input type="password" autocomplete="off" spellcheck=${false} value=${token} disabled=${busy}
                         onInput=${(e) => setToken(e.target.value)} onKeyDown=${(e) => { if (e.key === "Enter" && token.trim()) give(); }} /></label>
                <button type="button" class="secondary small" disabled=${busy || !token.trim()} onClick=${give}>${T("v2.clone.save_token")}</button>
              </div>
              ${s.state === "bad_token" && html`<p class="error" role="alert">${T("v2.clone.bad_token")}</p>`}
              ${error && html`<p class="error" role="alert">${error}</p>`}
              <p class="help">${T("v2.clone.token_note", { engine: s.name })}</p>
              <p class="help clone-terminal">${T("v2.clone.or_terminal")} <code>${s.login}</code>
                <button type="button" class="secondary small" onClick=${() => navigator.clipboard?.writeText(s.login).then(() => setCopied(true))}>
                  ${T(copied ? "v2.clone.copied" : "v2.clone.copy")}</button></p>`}
          </li>
          <li>
            <strong>${T("v2.clone.step_terms", { repo: s.repo })}</strong>
            <p class="help">${T("v2.clone.terms_help")} <a href=${`${HUB}/${s.repo}`} target="_blank" rel="noopener">${T("v2.clone.open_terms")}</a></p>
          </li>
        </ol>`}
      <button type="button" class="secondary small" disabled=${busy} onClick=${check}>${T(busy ? "v2.clone.checking" : "v2.clone.check")}</button>
    </div>`;
}
