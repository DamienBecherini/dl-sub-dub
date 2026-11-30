/* The preview of « Subtitles on top » in the Settings (Video calls and listening): the view of the window itself
   (live-subtitles-view.js), a short conversation played again and again with the settings as they are being chosen,
   before they are saved (settings.js gives them: window.liveWindowSettings, and says when it filled them). */
import { render } from "/static/vendor/preact-htm.js";
import { html } from "./lib.js";
import { SubtitlesPreview } from "./live-subtitles-view.js";

const box = document.getElementById("live-preview");
const page = document.getElementById("cat-live");
function draw() {
  if (window.liveWindowSettings) render(html`<${SubtitlesPreview} settings=${window.liveWindowSettings()} />`, box);
}
page.addEventListener("input", draw);
page.addEventListener("change", draw);
document.addEventListener("live-settings", draw);
draw();
