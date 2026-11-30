"""« Subtitles on top » as a window of its own: the subtitles of a listening kept above the other windows, the video
call's too, seen through. Started by the service when the page asks for it (web/live_window.py, POST
/api/live/window/open), from any browser:

    python -m subtitles.overlay --port 4420 [--title "Subtitles · dl-sub-dub"] [--language fr]

Drawn by Qt (PySide6-Essentials, `pip install ".[overlay]"`): a window without a frame whose background is seen
through as much as chosen, the letters opaque, a halo of the background's color around them; a web view could not be
seen through on Windows (pywebview: its background stayed opaque whatever was set, 28/11/2026). The same settings
and behaviour as the view of the page (static/v2/live-subtitles-view.js, which the picture-in-picture window and the
preview of the Settings show): the others' sentences translated, the newest at the bottom, each one gone `linger_s`
after its translation, the top of the text fading out, the animation chosen; while the mouse is over it, a frame and
its controls in a bar along its top, the text stopping under it; moved by dragging it, resized by its edges and
corners. Its size and place kept; it closes with the
listening it was opened for, and by itself when the service no longer answers.

`Animator` decides what each sentence shows at a given time (pure, tested without a screen); `SubtitlesWindow` draws
it; `Feed` follows the service in threads of its own."""
import argparse
import json
import threading
import time
import urllib.request
from dataclasses import dataclass, field

from . import config, i18n

GEOMETRY = "subtitles-window.json"
SIZE = (640, 220)
MIN = (360, 100)                   # its bar of controls fits in it
EDGE = 6                           # this close to an edge, the mouse resizes it (no frame to take)
BAR = (8, 26)                      # the bar of its controls, along its top: where it starts, its height
WAIT_S = 2.0                       # no listening: asked again this often
SETTINGS_S = 3.0                   # the settings read again this often
GONE_S = 15.0                      # the service not answering this long: gone (stopped, or after an hour idle)
LEAVING_S = 0.8                    # a sentence fades out this long before it goes
APPEAR_S = 0.28                    # rise and fade: how long a sentence takes to appear
WORD_S = 0.22                      # words: how long a word takes to appear
TYPE_CPS = 70                      # typewriter: letters a second at least
TYPE_CATCH_S = 0.35                #   what is left to type when more comes, typed within this time
OLD_S = 1.0                        # a sentence already done this long when first seen: shown whole at once
DEFAULTS = {"animation": "typewriter", "size": 28, "original": False, "colors": "light", "opacity": 0.75, "linger_s": 10,
            "mine": False, "controls": True}
COLORS = {"light": {"bg": (16, 16, 16), "fg": (255, 255, 255, 255), "said": (255, 255, 255, 184), "mine": (159, 211, 230, 255)},
          "dark": {"bg": (250, 250, 250), "fg": (17, 17, 17, 255), "said": (0, 0, 0, 158), "mine": (20, 90, 115, 255)}}


def goes_at(line: dict, linger: float) -> float:
    """When a sentence goes: `linger` after its translation ended (the service's clock), never before it is done."""
    return line["t_end"] + (line.get("seconds") or 0) + linger if line.get("done") and line.get("t_end") else float("inf")


@dataclass
class Shown:
    """What a sentence shows at a time: its original (small, above) when asked, its translation (`chars` of it typed, or
    each word's opacity), its opacity and how far below its place it still is (rising), in sizes of the text."""
    n: int
    who: str
    original: str
    text: str
    chars: int = -1                # -1: all of it
    words: list = field(default_factory=list)      # the opacity of each word ("words"), or empty: all at 1
    alpha: float = 1.0
    rise: float = 0.0
    typing: bool = False


class Animator:
    """The sentences to show at `now`, each with where its animation is (kept from one frame to the next)."""

    def __init__(self):
        self.state: dict[int, dict] = {}

    def frame(self, lines: list, settings: dict, now: float) -> list[Shown]:
        s = {**DEFAULTS, **settings}
        out, seen = [], set()
        for line in lines:
            if line.get("who") != "other" and not s["mine"]:
                continue
            end = goes_at(line, s["linger_s"])
            text = line.get("translated") or ""
            if end <= now or (not s["original"] and not text and not line.get("error")):
                continue
            n = line["n"]
            seen.add(n)
            st = self.state.get(n)
            if st is None:                              # first seen: an old sentence is shown whole
                old = end - s["linger_s"] < now - OLD_S
                st = self.state[n] = {"t0": now - 10 if old and text else (now if text else None), "typed": float(len(text)) if old else 0.0,
                                      "text": text, "last": now, "words": [now - 10 if old else now] * len(text.split())}
            if text and st["t0"] is None:
                st["t0"] = now
            if not text.startswith(st["text"][:int(st["typed"])]):                 # rewritten: from where they part
                i = 0
                while i < min(len(text), len(st["text"])) and text[i] == st["text"][i]:
                    i += 1
                st["typed"] = float(min(i, st["typed"]))
            st["text"] = text
            dt = min(0.1, max(0.0, now - st["last"]))
            st["last"] = now
            left = len(text) - st["typed"]
            if left > st.get("left", 0.0):                  # more to type: what is left, typed within TYPE_CATCH_S
                st["speed"] = max(TYPE_CPS, left / TYPE_CATCH_S)
            if left > 0:
                st["typed"] = min(float(len(text)), st["typed"] + st.get("speed", TYPE_CPS) * dt)
            st["left"] = len(text) - st["typed"]
            words = text.split()
            st["words"] += [now] * (len(words) - len(st["words"]))
            p = 1.0 if st["t0"] is None else min(1.0, max(0.0, (now - st["t0"]) / APPEAR_S))
            leaving = min(1.0, max(0.0, (end - now) / LEAVING_S))
            shown = Shown(n=n, who=line.get("who", "other"), original=line.get("said", "") if s["original"] or (not text and line.get("error")) else "",
                          text=text, alpha=leaving)
            if s["animation"] == "typewriter":
                shown.chars = int(st["typed"])
                shown.typing = shown.chars < len(text)
            elif s["animation"] == "words":
                shown.words = [min(1.0, max(0.0, (now - t) / WORD_S)) for t in st["words"][:len(words)]]
            elif s["animation"] in ("rise", "fade"):
                shown.alpha *= p
                shown.rise = (1 - p) * 0.6 if s["animation"] == "rise" else 0.0
            out.append(shown)
        for n in list(self.state):
            if n not in seen:
                del self.state[n]
        return out

    @staticmethod
    def moving(shown: list[Shown]) -> bool:
        """Whether something still moves (drawn often then; otherwise a few times a second, to make sentences go)."""
        return any(x.typing or x.rise or x.alpha < 1 or any(w < 1 for w in x.words) for x in shown)


def wrap(words: list[str], width: float, advance, space: float) -> list[list[tuple[int, float]]]:
    """Words in rows no wider than `width` (a word wider alone has its own row): each row, its words' (index, x)."""
    rows, row, x = [], [], 0.0
    for i, w in enumerate(words):
        a = advance(w)
        if row and x + space + a > width:
            rows.append(row)
            row, x = [], 0.0
        if row:
            x += space
        row.append((i, x))
        x += a
    if row:
        rows.append(row)
    return rows


def edges_at(x: float, y: float, width: float, height: float, near: float = EDGE) -> tuple[str, ...]:
    """The edges of the window the mouse is near, ("left", "top") at a corner, () inside: it resizes from there, as a
    window with a frame does."""
    return tuple(name for name, close in (("left", x < near), ("right", x >= width - near),
                                          ("top", y < near), ("bottom", y >= height - near)) if close)


def text_top(hover: bool) -> float:
    """Where the text may go from: below the bar of the controls while it is shown (they covered its words, 28/11/2026),
    otherwise from the top. The newest sentences, at the bottom, do not move."""
    return BAR[0] + BAR[1] + 4.0 if hover else 0.0


class Feed:
    """The service followed in threads of its own: the listening going on (its events) and the settings; `listening`,
    `settings`, `gone` and `ended` (the listening followed ended: the window opened for it closes) are called from
    those threads (the window turns them into Qt signals)."""

    def __init__(self, base: str, listening, settings, gone, ended=None):
        self.base, self.on_listening, self.on_settings, self.on_gone = base, listening, settings, gone
        self.on_ended = ended
        self.answered = time.monotonic()

    def start(self):
        threading.Thread(target=self._follow, daemon=True, name="overlay-listening").start()
        threading.Thread(target=self._settings, daemon=True, name="overlay-settings").start()

    def get(self, path: str):
        with urllib.request.urlopen(self.base + path, timeout=5) as r:
            self.answered = time.monotonic()
            return json.loads(r.read())

    def put(self, path: str, body: dict, method: str = "PUT"):
        """Sent in a thread of its own (the window does not wait): a setting changed, their voice switched."""
        def send():
            req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(), method=method,
                                         headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=5).close()
            except OSError:
                pass
        threading.Thread(target=send, daemon=True).start()

    def _missed(self):
        if time.monotonic() - self.answered > GONE_S:
            self.on_gone()
            return True
        return False

    def _settings(self):
        while True:
            try:
                self.on_settings(self.get("/api/live/window")["settings"])
            except (OSError, ValueError, KeyError):
                if self._missed():
                    return
            time.sleep(SETTINGS_S)

    def _follow(self):
        while True:
            try:
                listening = self.get("/api/live").get("listening")
            except (OSError, ValueError):
                if self._missed():
                    return
                time.sleep(WAIT_S)
                continue
            self.on_listening(listening)
            if listening:
                if self._events(listening["id"]) and self.on_ended:
                    self.on_ended()
                    return
                self.on_listening(None)
            time.sleep(WAIT_S)

    def _events(self, ident: str) -> bool:
        """Server-Sent Events of the listening until it ends (True), is replaced, or the service stops."""
        try:
            with urllib.request.urlopen(f"{self.base}/api/live/{ident}/events", timeout=30) as r:
                for raw in r:
                    self.answered = time.monotonic()
                    line = raw.decode("utf-8", "replace").rstrip("\r\n")
                    if line.startswith("event: gone"):
                        return False
                    if line.startswith("data: "):
                        try:
                            d = json.loads(line[6:])
                        except ValueError:
                            continue
                        if d.get("ended"):
                            return True
                        self.on_listening(d)
        except OSError:
            pass
        return False


def window_class():
    """The Qt window, made when PySide6 is there (it is optional: `pip install ".[overlay]"`)."""
    from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, Signal
    from PySide6.QtGui import QColor, QCursor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen
    from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QSlider, QToolButton, QWidget

    EDGES = {"left": Qt.Edge.LeftEdge, "right": Qt.Edge.RightEdge, "top": Qt.Edge.TopEdge, "bottom": Qt.Edge.BottomEdge}
    CURSORS = {("left",): Qt.CursorShape.SizeHorCursor, ("right",): Qt.CursorShape.SizeHorCursor,
               ("top",): Qt.CursorShape.SizeVerCursor, ("bottom",): Qt.CursorShape.SizeVerCursor,
               ("left", "top"): Qt.CursorShape.SizeFDiagCursor, ("right", "bottom"): Qt.CursorShape.SizeFDiagCursor,
               ("right", "top"): Qt.CursorShape.SizeBDiagCursor, ("left", "bottom"): Qt.CursorShape.SizeBDiagCursor}

    class Bridge(QObject):
        listening = Signal(object)
        settings = Signal(object)
        gone = Signal()
        ended = Signal()

    def color(rgb, alpha=255):
        c = QColor(*rgb[:3])
        c.setAlpha(int(rgb[3] if len(rgb) > 3 else alpha))
        return c

    class SubtitlesWindow(QWidget):
        SIZES = (16, 20, 24, 28, 34, 40, 48)

        def __init__(self, title: str, feed_base: str | None = None):
            super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setWindowTitle(title)
            self.setMinimumSize(*MIN)
            self.settings = dict(DEFAULTS)
            self.listening = None          # undefined until the service answered: None
            self.asked = False
            self.lines: list = []
            self.animator = Animator()
            self.hover = False
            self.clock = time.time
            self._controls()
            self.bridge = Bridge()
            self.bridge.listening.connect(self.set_listening)
            self.bridge.settings.connect(self.set_settings)
            self.bridge.gone.connect(self.close)
            self.bridge.ended.connect(self.close)          # opened for a listening: closed with it
            self.feed = Feed(feed_base, self.bridge.listening.emit, self.bridge.settings.emit, self.bridge.gone.emit,
                             self.bridge.ended.emit) if feed_base else None
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.tick)
            self.timer.start(33)

        # --- its controls, in a bar along its top, while the mouse is over it ---
        def _controls(self):
            self.tools = QFrame(self)
            self.tools.setObjectName("tools")
            box = QHBoxLayout(self.tools)
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(4)

            def button(text, tip, act, name=""):
                b = QToolButton(self.tools)
                b.setText(text)
                b.setToolTip(tip)
                b.setAccessibleName(tip)
                b.setObjectName(name)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.clicked.connect(act)
                box.addWidget(b)
                return b
            self.others = button(i18n.t("v2.live.others_toggle"), i18n.t("v2.live.others_toggle_help"), self.switch_others)
            self.others.setCheckable(True)
            self.others.hide()                              # shown when the listening has their sound and its switch
            self.mine = button(i18n.t("v2.live.window_mine"), i18n.t("v2.live.window_mine_help"), lambda: self.change(mine=not self.settings["mine"]))
            self.mine.setCheckable(True)
            self.smaller = button("A−", i18n.t("v2.live.window_smaller"), lambda: self.size_by(-1))
            self.larger = button("A+", i18n.t("v2.live.window_larger"), lambda: self.size_by(1))
            self.invert = button("◐", i18n.t("v2.live.window_invert"),
                                 lambda: self.change(colors="light" if self.settings["colors"] == "dark" else "dark"))
            self.opacity = QSlider(Qt.Orientation.Horizontal, self.tools)
            self.opacity.setRange(0, 100)
            self.opacity.setSingleStep(5)
            self.opacity.setMaximumWidth(120)
            self.opacity.setToolTip(i18n.t("v2.live.window_opacity"))
            self.opacity.setAccessibleName(i18n.t("v2.live.window_opacity"))
            self.opacity.valueChanged.connect(lambda v: self.change(opacity=v / 100))    # not when set from the settings (blocked)
            box.addWidget(self.opacity)
            box.addStretch(1)
            self.close_button = button("×", i18n.t("v2.live.window_close"), self.close, "close")
            self.tools.setStyleSheet(
                "QToolButton { font: 600 12px 'Segoe UI'; color: #fff; background: #2a2a2a; border: 1px solid #555; border-radius: 6px; padding: 2px 7px; }"
                "QToolButton:hover { background: #3a3a3a; } QToolButton:disabled { color: #777; }"
                "QToolButton:checked { background: #1f4a5a; border-color: #9fd3e6; } QToolButton#close:hover { background: #a3262b; }"
                "QSlider { background: #2a2a2a; border: 1px solid #555; border-radius: 6px; padding: 3px 6px; min-width: 48px; }")
            self.tools.hide()
            self.setMouseTracking(True)                             # the cursor shows where it resizes

        def resizeEvent(self, e):                                   # noqa: N802 (Qt's name)
            self.tools.setGeometry(8, BAR[0], self.width() - 16, BAR[1])
            super().resizeEvent(e)

        def closeEvent(self, e):                                     # noqa: N802
            QApplication.quit()                                     # a tool window: Qt would not end with it
            super().closeEvent(e)

        def edges(self, pos) -> tuple[str, ...]:
            return edges_at(pos.x(), pos.y(), self.width(), self.height())

        def mousePressEvent(self, e):                                # noqa: N802
            if e.button() != Qt.MouseButton.LeftButton or not self.windowHandle():
                return
            near = self.edges(e.position())
            if near:                                                # resized by its edges and corners, as with a frame
                edges = Qt.Edge(0)
                for name in near:
                    edges |= EDGES[name]
                self.windowHandle().startSystemResize(edges)
            else:
                self.windowHandle().startSystemMove()               # moved by dragging it

        def mouseMoveEvent(self, e):                                 # noqa: N802
            self.setCursor(CURSORS.get(self.edges(e.position()), Qt.CursorShape.ArrowCursor))

        def size_by(self, d: int):
            sizes = self.SIZES
            i = sizes.index(self.settings["size"]) if self.settings["size"] in sizes else sizes.index(28)
            self.change(size=sizes[min(len(sizes) - 1, max(0, i + d))])

        def change(self, **part):
            self.settings = {**self.settings, **part}
            if self.feed:
                self.feed.put("/api/live/window", part)
            self._show_settings()
            self.update()

        # --- what the service says ---
        def set_listening(self, listening):
            self.asked = True
            self.listening = listening
            self.lines = (listening or {}).get("lines") or []
            voice = (listening or {}).get("others_voice") or {}
            self.others.setVisible(bool(voice.get("toggle")))
            self.others.setChecked(bool(voice.get("on")))
            self.update()

        def switch_others(self):
            """Their translated voice in your headset switched on or off (the page has the same switch)."""
            if not self.listening or not self.feed:
                return
            on = not bool((self.listening.get("others_voice") or {}).get("on"))
            self.listening = {**self.listening, "others_voice": {**(self.listening.get("others_voice") or {}), "on": on}}
            self.others.setChecked(on)
            self.feed.put(f"/api/live/{self.listening['id']}/others-voice", {"on": on}, method="POST")

        def set_settings(self, settings: dict):
            self.settings = {**DEFAULTS, **settings}
            self._show_settings()
            self.update()

        def empty_text(self) -> str:
            """What it says while no sentence is shown: no listening; your sentences left out (« You too » off: a
            trial alone showed nothing, 28/11/2026); waiting for the others."""
            if not self.asked:
                return ""
            if self.listening is None:
                return i18n.t("v2.live.window_none")
            if not self.settings["mine"] and any(line.get("who") == "me" for line in self.lines):
                return i18n.t("v2.live.window_mine_hidden")
            return i18n.t("v2.live.window_empty")

        def _show_settings(self):
            s = self.settings
            self.smaller.setEnabled(s["size"] > self.SIZES[0])
            self.larger.setEnabled(s["size"] < self.SIZES[-1])
            self.mine.setChecked(bool(s["mine"]))
            if not self.opacity.isSliderDown():
                self.opacity.blockSignals(True)
                self.opacity.setValue(round(s["opacity"] * 100))
                self.opacity.blockSignals(False)
            for w in (self.smaller, self.larger, self.invert, self.opacity, self.mine):
                w.setVisible(bool(s["controls"]))

        def pointer_inside(self) -> bool:
            return self.isVisible() and self.rect().contains(self.mapFromGlobal(QCursor.pos()))

        def tick(self):
            hover = self.pointer_inside()
            if hover != self.hover:
                self.hover = hover
                self.tools.setVisible(hover)
                self.update()
            self.shown = self.animator.frame(self.lines, self.settings, self.clock())
            self.timer.setInterval(33 if Animator.moving(self.shown) else 250)
            self.update()

        # --- drawing ---
        def paintEvent(self, e):                                     # noqa: N802
            s = self.settings
            colors = COLORS.get(s["colors"], COLORS["light"])
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            p.fillRect(self.rect(), Qt.GlobalColor.transparent)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            box = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color(colors["bg"], round(255 * s["opacity"])))
            p.drawRoundedRect(box, 10, 10)
            if self.hover:                                          # where it is, to take it
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(160, 160, 160, 170), 1))
                p.drawRoundedRect(box, 10, 10)
            p.drawImage(0, 0, self.text_layer(colors))
            p.end()

        def text_layer(self, colors) -> "QImage":
            """The sentences, the newest at the bottom, the top fading out (the background does not)."""
            ratio = self.devicePixelRatioF()
            img = QImage(int(self.width() * ratio), int(self.height() * ratio), QImage.Format.Format_ARGB32_Premultiplied)
            img.setDevicePixelRatio(ratio)
            img.fill(Qt.GlobalColor.transparent)
            p = QPainter(img)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            s = self.settings
            size = float(s["size"])
            left, right, bottom = 14.0, self.width() - 14.0, self.height() - 10.0
            shown = getattr(self, "shown", [])
            top = text_top(self.hover)                                     # nothing under the bar of the controls
            if not shown:
                text = self.empty_text()
                if text:
                    self.draw_rows(p, text.split(), [], -1, 16.0, colors["said"], colors, left, right, bottom, 1.0, limit=top)
            y = bottom
            for x in reversed(shown):
                if y < top:
                    break
                y += x.rise * size
                if x.text:
                    fg = colors["mine"] if x.who == "me" else colors["fg"]
                    words = x.text.split()
                    if x.who == "me":
                        words = [i18n.t("v2.live.you") + " ·"] + words
                        alphas = [1.0] + x.words if x.words else []
                        chars = x.chars + len(words[0]) + 1 if x.chars >= 0 else -1
                    else:
                        alphas, chars = x.words, x.chars
                    y = self.draw_rows(p, words, alphas, chars, size, fg, colors, left, right, y, x.alpha, caret=x.typing, limit=top)
                if x.original:
                    y = self.draw_rows(p, x.original.split(), [], -1, size * 0.55, colors["said"], colors, left, right, y,
                                       x.alpha, limit=top)
                y -= x.rise * size + size * 0.2
            fade = QLinearGradient(0, top, 0, top + self.height() * 0.2)    # the top fades out
            fade.setColorAt(0, QColor(0, 0, 0, 0))
            fade.setColorAt(1, QColor(0, 0, 0, 255))
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            p.fillRect(QRectF(0, 0, self.width(), top + self.height() * 0.2), fade)
            p.end()
            return img

        def draw_rows(self, p, words, alphas, chars, size, fg, colors, left, right, bottom, alpha, caret=False,
                      limit=float("-inf")) -> float:
            """Words wrapped in rows from `bottom` up; `chars` of them shown (-1: all), each word at its opacity, a halo
            of the background's color around the letters; a row going above `limit` is not drawn (cut in half under
            the bar of the controls). → the top of the first row."""
            font = QFont(QApplication.font().family())
            font.setPixelSize(max(1, round(size)))
            fm = QFontMetricsF(font)
            rows = wrap(words, right - left, fm.horizontalAdvance, fm.horizontalAdvance(" "))
            line_h = fm.height() * 1.05
            top = bottom - line_h * len(rows)
            halo = QPen(color(colors["bg"], 230), max(2.0, size * 0.14))
            halo.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            left_chars = chars
            for r, row in enumerate(rows):
                base = top + r * line_h + fm.ascent()
                hidden = top + r * line_h < limit
                for i, x in row:
                    w = words[i]
                    if left_chars == 0:
                        break
                    if left_chars > 0:
                        w = w[:left_chars]
                        left_chars = max(0, left_chars - len(words[i]) - 1)
                    a = alpha * (alphas[i] if i < len(alphas) else 1.0)
                    if a <= 0 or not w or hidden:
                        continue
                    path = QPainterPath()
                    path.addText(QPointF(left + x, base), font, w)
                    p.setOpacity(a)
                    p.strokePath(path, halo)
                    p.fillPath(path, color(fg))
                    if caret and left_chars == 0:
                        cx = left + x + fm.horizontalAdvance(w) + size * 0.04
                        p.fillRect(QRectF(cx, base - fm.ascent() * 0.85, max(1.5, size * 0.08), fm.ascent() * 0.95), color(fg, 180))
            p.setOpacity(1.0)
            return top

        def start(self):
            if self.feed:
                self.feed.start()

    return SubtitlesWindow


def read_geometry() -> tuple[int, int, int, int] | None:
    try:
        g = json.loads((config.state_dir() / GEOMETRY).read_text(encoding="utf-8"))
        return tuple(int(g[k]) for k in ("x", "y", "width", "height"))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_geometry(w):
    g = w.geometry()
    (config.state_dir() / GEOMETRY).write_text(json.dumps({"x": g.x(), "y": g.y(), "width": g.width(), "height": g.height()}),
                                              encoding="utf-8")


def main(argv=None):
    a = argparse.ArgumentParser(prog="python -m subtitles.overlay", description=__doc__.split("\n\n")[0])
    a.add_argument("--port", type=int, default=4420)
    a.add_argument("--title", default="")
    a.add_argument("--language", default="")
    args = a.parse_args(argv)
    if args.language:
        i18n.set_language(args.language)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    w = window_class()(args.title or i18n.t("app.subtitles_title"), f"http://127.0.0.1:{args.port}")
    g = read_geometry()
    if g:
        w.setGeometry(*g)
    else:                                                    # at the bottom of the screen, in its middle
        screen = app.primaryScreen().availableGeometry()
        w.setGeometry(screen.x() + (screen.width() - SIZE[0]) // 2, screen.bottom() - SIZE[1] - 40, *SIZE)
    app.aboutToQuit.connect(lambda: save_geometry(w))
    w.show()
    w.start()
    app.exec()


if __name__ == "__main__":
    main()
