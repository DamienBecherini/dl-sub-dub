/* The subtitles of a listening as a page of their own (live-subtitles.html): a small window of the browser, opened by
   the listening when the service cannot open the window of its own (subtitles/overlay.py). The view:
   live-subtitles-view.js. Opened by the listening, it closes with it; opened by hand, it waits for the next one. */
/* global loadTranslations */
import { render } from "/static/vendor/preact-htm.js";
import { html, T } from "./lib.js";
import { Subtitles } from "./live-subtitles-view.js";

(async () => {
  await loadTranslations();
  document.title = T("v2.live.window_title");
  render(html`<${Subtitles} onEnded=${() => { if (window.opener) window.close(); }} />`, document.getElementById("app"));
})();
