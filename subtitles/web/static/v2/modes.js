/* The ways of using the page, above everything when no project is open: the videos and files (the projects), the
   conversation face to face (conversation.html), the people around a table (table.html), and the video calls and the
   listening of a tab (live.html). Folder
   tabs (modes.css): the active one framed at the top and on its sides, of the same background as its content, without
   a line between them. */
import { html, T } from "./lib.js";

export function ModeFrame({ active, children, alone = false }) {
  if (alone) return html`<div class="mode-frame mode-alone"><div class="mode-body">${children}</div></div>`;   // one tab served (a phone)
  const tab = (key, href) => html`
    <a class=${`mode-tab${active === key ? " active" : ""}`} href=${href} aria-current=${active === key ? "page" : null}>
      <strong>${T(`v2.mode.${key}`)}</strong><span>${T(`v2.mode.${key}_hint`)}</span></a>`;
  return html`
    <div class="mode-frame">
      <nav class="mode-tabs" aria-label=${T("v2.mode.label")}>
        ${tab("files", "/")}
        ${tab("conversation", "/static/v2/conversation.html")}
        ${tab("table", "/static/v2/table.html")}
        ${tab("live", "/static/v2/live.html")}
      </nav>
      <div class="mode-body">${children}</div>
    </div>`;
}
