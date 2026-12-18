"""Makes the diagrams of the documentation, in each language and for a light and a dark page:

    python docs/diagrams.py          → docs/images/<fr|en>/who-starts-what-<light|dark>.svg, card-room-<light|dark>.svg

Each file stands alone (its colours inside, no font to load), so that GitHub shows it as an image. The texts are below,
one entry a language: change them here and run it again, never in the SVG files. What each model takes on the card is
read where the advice reads it (subtitles/models.toml): a figure changed there changes the diagram, and the tests ask
for it to be made again."""
import tomllib
from html import escape as e
from pathlib import Path

OUT = Path(__file__).resolve().parent / "images"
MODELS = {m["id"]: m for m in tomllib.loads((OUT.parent.parent / "subtitles" / "models.toml").read_text(encoding="utf-8"))["models"]}
CARD_GB = 8                             # the card of the example
THEMES = {
    "light": {"bg": "#ffffff", "fg": "#1b2430", "mut": "#566273", "ln": "#d3d9e1", "in": "#d8e6fb", "ins": "#2f66b3", "co": "#ffdf9e", "cos": "#a86a00",
              "ex": "#e4e8ed", "exs": "#6b7787", "mo": "#d3f0df", "mos": "#22804f", "no": "#fbd9d6", "nos": "#b43a30"},
    "dark": {"bg": "#161c24", "fg": "#e6ebf1", "mut": "#9eabba", "ln": "#303a47", "in": "#1d3557", "ins": "#7db0f5", "co": "#55400f", "cos": "#f0b545",
             "ex": "#2b3440", "exs": "#93a1b2", "mo": "#173f2b", "mos": "#62c893", "no": "#4f2320", "nos": "#f0867b"},
}
T = {
    "en": {
        "who": "dl-sub-dub starts the transcription and the voices itself; a big translation model is started by its own server, with or without a supervisor",
        "app": "dl-sub-dub · this machine, port 4420", "tabs": "4 tabs", "tabs1": "Videos · Conversation", "tabs2": "Video calls · Around the table",
        "listen": "Listen", "listen1": "sound → text", "f_tr": "Transcription server · another program", "tr_srv": "transcription server",
        "tr_srv1": "OpenAI-compatible HTTP", "tr_model": "Parakeet, Cohere, Whisper…", "tr_model1": "processor or graphics chip",
        "a_tr": "starts it when asked, then talks to it over HTTP",
        "translate": "Translate", "translate1": "text → another language", "sup": "Supervisor", "sup1": "optional", "sup2": "starts the big models,", "sup3": "one at a time",
        "ask": "1. asks", "starts": "2. starts", "f_big": "Model server · another program · one big model at a time",
        "srv": "llama.cpp, PolyStrata,", "srv1": "Ollama, LM Studio…", "srv2": "OpenAI-compatible API", "big": "a language model", "big1": "Qwen and the like", "big2": "graphics card + RAM",
        "a_send": "3. sends the sentences (HTTP)", "no_sup": "Without a supervisor: dl-sub-dub starts the server itself, or uses the one already running.",
        "f_env": "A Python environment of its own · Settings › Installation",
        "speak": "Speak", "speak1": "text → voice", "v_model": "OmniVoice or Pocket TTS", "v_model1": "graphics card or processor",
        "dub": "Dub a video", "dub1": "the voices of the people", "d_model": "OmniVoice, HTDemucs, WavLM", "d_model1": "graphics card",
        "who_sp": "Know who speaks", "who_sp1": "Around the table", "s_model": "Nemotron 3 Diarization", "s_model1": "graphics card or processor",
        "code": "code of dl-sub-dub", "a_env": "starts the program, talks over standard input / output", "same": "the same",
        "print": "Recognise a voice", "print1": "a name on its bubble", "p_model": "ResNet34 (voiceprint)", "p_model1": "processor",
        "a_print": "loaded in dl-sub-dub itself (ONNX), no other program",
        "claude": "Translate with Claude", "claude1": "instead of a local model", "anthropic": "Claude, at Anthropic", "anthropic1": "over the internet",
        "a_claude": "API with a key, or « claude -p » (subscription)",
        "k_in": "in dl-sub-dub", "k_co": "optional supervisor", "k_ex": "another program", "k_mo": "a model (a file on the disk)",
        "room": "On a card of 8 GB, a big translation model and who speaks fit together; the same model and the cloned voice do not",
        "gb": "GB", "r_table": "Around the table", "r_table1": "N. = Nemotron, {n} GB; the rest: the system", "r_videos": "Videos, with Qwen 3.6",
        "r_videos1": "stopped before the dubbing", "r_voice": "Dubbing, or a cloned voice", "r_voice1": "with a translation over the internet",
        "r_no": "Refused: both together", "r_no1": "{n} GB asked for", "limit": "the card: 8 GB", "too": "too much", "dot": ".",
    },
    "fr": {
        "who": "dl-sub-dub lance lui-même la transcription et les voix ; un gros modèle de traduction est lancé par son propre serveur, avec ou sans superviseur",
        "app": "dl-sub-dub · cette machine, port 4420", "tabs": "4 onglets", "tabs1": "Vidéos · Conversation", "tabs2": "Visio · Autour de la table",
        "listen": "Écouter", "listen1": "son → texte", "f_tr": "Serveur de transcription · un autre programme", "tr_srv": "serveur de transcription",
        "tr_srv1": "HTTP, format OpenAI", "tr_model": "Parakeet, Cohere, Whisper…", "tr_model1": "processeur ou puce graphique",
        "a_tr": "le lance si on le lui demande, puis lui parle en HTTP",
        "translate": "Traduire", "translate1": "texte → autre langue", "sup": "Superviseur", "sup1": "facultatif", "sup2": "lance les gros modèles,", "sup3": "un seul à la fois",
        "ask": "1. demande", "starts": "2. démarre", "f_big": "Serveur de modèle · un autre programme · un seul gros modèle à la fois",
        "srv": "llama.cpp, PolyStrata,", "srv1": "Ollama, LM Studio…", "srv2": "API au format OpenAI", "big": "un modèle de langage", "big1": "Qwen et ses semblables", "big2": "carte graphique + RAM",
        "a_send": "3. envoie les phrases (HTTP)", "no_sup": "Sans superviseur : dl-sub-dub lance lui-même le serveur, ou utilise celui qui tourne déjà.",
        "f_env": "Un environnement Python à part · Réglages › Installation",
        "speak": "Parler", "speak1": "texte → voix", "v_model": "OmniVoice ou Pocket TTS", "v_model1": "carte graphique ou processeur",
        "dub": "Doubler une vidéo", "dub1": "la voix des personnes", "d_model": "OmniVoice, HTDemucs, WavLM", "d_model1": "carte graphique",
        "who_sp": "Savoir qui parle", "who_sp1": "Autour de la table", "s_model": "Nemotron 3 Diarization", "s_model1": "carte graphique ou processeur",
        "code": "code de dl-sub-dub", "a_env": "lance le programme, lui parle par entrée / sortie standard", "same": "idem",
        "print": "Reconnaître une voix", "print1": "un nom sur sa bulle", "p_model": "ResNet34 (empreinte)", "p_model1": "processeur",
        "a_print": "chargé dans dl-sub-dub lui-même (ONNX), sans autre programme",
        "claude": "Traduire avec Claude", "claude1": "à la place d'un modèle local", "anthropic": "Claude, chez Anthropic", "anthropic1": "par internet",
        "a_claude": "API avec clé, ou « claude -p » (abonnement)",
        "k_in": "dans dl-sub-dub", "k_co": "superviseur facultatif", "k_ex": "un autre programme", "k_mo": "un modèle (un fichier sur le disque)",
        "room": "Sur une carte de 8 Go, un gros modèle de traduction et « qui parle » tiennent ensemble ; le même modèle et la voix imitée, non",
        "gb": "Go", "r_table": "Autour de la table", "r_table1": "N. = Nemotron, {n} Go ; le reste : le système", "r_videos": "Vidéos, avec Qwen 3.6",
        "r_videos1": "arrêté avant le doublage", "r_voice": "Doublage, ou voix imitée", "r_voice1": "avec une traduction par internet",
        "r_no": "Refusé : les deux ensemble", "r_no1": "{n} Go demandés", "limit": "la carte : 8 Go", "too": "trop", "dot": ",",
    },
}
TOO_LONG = []                           # the texts that would not fit their box, said at the end


def box(x, y, w, h, cls, lines, small=()):
    n = len(lines) + len(small)
    top = y + h / 2 - (n - 1) * 8 + 4
    s = f'<rect class="b {cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>'
    for i, line in enumerate([*lines, *small]):
        bold = i < len(lines)
        if len(line) * (7.0 if bold else 6.1) > w - 6:
            TOO_LONG.append((line, w))
        s += f'<text class="{"t" if bold else "s"}" x="{x + w / 2}" y="{top + i * 16:.0f}" text-anchor="middle">{e(line)}</text>'
    return s


def frame(x, y, w, h, cls, title):
    return f'<rect class="f {cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="10"/><text class="ft" x="{x + 12}" y="{y + 18}">{e(title)}</text>'


def arrow(x1, y1, x2, y2, label="", cls="", dy=-6):
    s = f'<line class="a {cls}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" marker-end="url(#head)"/>'
    return s + (f'<text class="l" x="{(x1 + x2) / 2}" y="{(y1 + y2) / 2 + dy}" text-anchor="middle">{e(label)}</text>' if label else "")


def svg(w, h, label, body, c):
    style = (f'text{{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;fill:{c["fg"]}}}.t{{font-size:13px;font-weight:600}}'
             f'.s,.l{{font-size:12px;fill:{c["mut"]}}}.ft{{font-size:12.5px;font-weight:600;fill:{c["mut"]}}}.b{{stroke-width:1.5}}'
             f'.in{{fill:{c["in"]};stroke:{c["ins"]}}}.wk{{stroke-dasharray:5 3}}.co{{fill:{c["co"]};stroke:{c["cos"]};stroke-dasharray:6 3}}'
             f'.ex{{fill:{c["ex"]};stroke:{c["exs"]}}}.mo{{fill:{c["mo"]};stroke:{c["mos"]}}}.no{{fill:{c["no"]};stroke:{c["nos"]}}}'
             f'.f{{fill:none;stroke:{c["ln"]};stroke-width:1.5}}.fi{{stroke:{c["ins"]}}}.a{{stroke:{c["mut"]};stroke-width:1.5}}.da{{stroke-dasharray:5 4}}'
             f'.gr{{stroke:{c["ln"]}}}.lim{{stroke:{c["nos"]};stroke-width:2.5}}')
    head = (f'<defs><marker id="head" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">'
            f'<path d="M0 0L8 4L0 8z" fill="{c["mut"]}"/></marker></defs>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{e(label)}">'
            f'<title>{e(label)}</title><style>{style}</style>{head}<rect width="{w}" height="{h}" fill="{c["bg"]}"/>{body}</svg>\n')


def who_starts_what(t, c):
    P, M, W = 600, 850, 200                             # the columns of the programs and of the models, their width
    g = frame(10, 10, 260, 730, "fi", t["app"])
    g += box(26, 40, 228, 58, "in", [t["tabs"]], [t["tabs1"], t["tabs2"]])
    g += box(26, 126, 228, 60, "in", [t["listen"]], [t["listen1"]])
    g += frame(588, 110, 474, 86, "fe", t["f_tr"])
    g += box(P, 136, W, 46, "ex", [t["tr_srv"]], [t["tr_srv1"]]) + box(M, 136, W, 46, "mo", [t["tr_model"]], [t["tr_model1"]])
    g += arrow(254, 159, 598, 159, t["a_tr"]) + arrow(800, 159, 848, 159)
    g += box(26, 224, 228, 150, "in", [t["translate"]], [t["translate1"]])
    g += box(340, 224, 170, 92, "co", [t["sup"]], [t["sup1"], t["sup2"], t["sup3"]])
    g += arrow(254, 270, 338, 270) + f'<text class="l" x="296" y="262" text-anchor="middle">{e(t["ask"])}</text>'
    g += frame(588, 212, 474, 124, "fe", t["f_big"])
    g += arrow(510, 270, 598, 270) + f'<text class="l" x="552" y="262" text-anchor="middle">{e(t["starts"])}</text>'
    g += box(P, 240, W, 76, "ex", [t["srv"], t["srv1"]], [t["srv2"]]) + box(M, 240, W, 76, "mo", [t["big"]], [t["big1"], t["big2"]])
    g += arrow(800, 278, 848, 278)
    g += f'<path class="a" fill="none" d="M254 352 H700 V318" marker-end="url(#head)"/><text class="l" x="470" y="346" text-anchor="middle">{e(t["a_send"])}</text>'
    g += f'<text class="l" x="284" y="392">{e(t["no_sup"])}</text>'
    g += frame(588, 410, 474, 196, "fe", t["f_env"])
    rows = ((436, "speak", "voice_worker.py", "v_model"), (492, "dub", "dubbing_worker.py", "d_model"), (548, "who_sp", "speakers_worker.py", "s_model"))
    for y, what, program, model in rows:
        g += box(26, y, 228, 46, "in", [t[what]], [t[what + "1"]]) + box(P, y, W, 46, "in wk", [program], [t["code"]])
        g += box(M, y, W, 46, "mo", [t[model]], [t[model + "1"]])
        g += arrow(254, y + 23, 598, y + 23, t["a_env"] if y == 436 else t["same"]) + arrow(800, y + 23, 848, y + 23)
    g += box(26, 622, 228, 46, "in", [t["print"]], [t["print1"]]) + box(M, 622, W, 46, "mo", [t["p_model"]], [t["p_model1"]])
    g += arrow(254, 645, 848, 645, t["a_print"])
    g += box(26, 680, 228, 46, "in", [t["claude"]], [t["claude1"]]) + box(P, 680, 450, 46, "ex", [t["anthropic"]], [t["anthropic1"]])
    g += arrow(254, 703, 598, 703, t["a_claude"], "da")
    x = 26
    for cls, key in (("in", "k_in"), ("co", "k_co"), ("ex", "k_ex"), ("mo", "k_mo")):
        g += f'<rect class="b {cls}" x="{x}" y="756" width="16" height="16" rx="4"/><text class="s" x="{x + 24}" y="769">{e(t[key])}</text>'
        x += 34 + len(t[key]) * 6.6 + 24
    return svg(1072, 786, t["who"], g, c)


def on_card(model: str) -> float:
    """What a model takes on an NVIDIA card, in GB as the documentation writes it (5800 MiB: 5.8)."""
    return next(p["vram_mib"] for p in MODELS[model]["places"] if p["chip"] == "nvidia") / 1000


def card_room(t, c):
    unit = 85                                           # pixels a GB
    q4, q36, omni, who = (on_card(m) for m in ("qwen4-iq2", "qwen3.6-q4", "omnivoice", "nemotron-3-diarization"))

    def row(y, name, sub, parts):
        s = f'<text class="t" x="10" y="{y + 16}">{e(name)}</text><text class="s" x="10" y="{y + 33}">{e(sub)}</text>'
        x = 300
        for label, gb, cls in parts:
            w = gb * unit
            s += f'<rect class="b {cls}" x="{x:.0f}" y="{y}" width="{w:.0f}" height="38"/>'
            s += f'<text class="t" x="{x + w / 2:.0f}" y="{y + 24}" text-anchor="middle">{e(label)}</text>'
            x += w
        return s
    n = lambda x: f"{x:g}".replace(".", t["dot"])       # noqa: E731
    m = "".join(f'<line class="gr" x1="{300 + i * unit}" y1="26" x2="{300 + i * unit}" y2="282"/>'
                f'<text class="s" x="{300 + i * unit}" y="18" text-anchor="middle">{i} {t["gb"]}</text>' for i in range(0, 9, 2))
    m += row(40, t["r_table"], t["r_table1"].format(n=n(round(who, 1))), [(f'Qwen 4 · {n(q4)} {t["gb"]}', q4, "mo"), ("N.", who, "mo")])
    m += row(102, t["r_videos"], t["r_videos1"], [(f'Qwen 3.6 · {n(q36)} {t["gb"]}', q36, "mo")])
    m += row(164, t["r_voice"], t["r_voice1"], [(f'OmniVoice · {n(omni)} {t["gb"]}', omni, "mo")])
    m += row(226, t["r_no"], t["r_no1"].format(n=n(round(q4 + omni))),
             [(f'Qwen 4 · {n(q4)} {t["gb"]}', q4, "no"), (f'OmniVoice · {n(omni)}', CARD_GB - q4, "no"), (t["too"], q4 + omni - CARD_GB, "no")])
    m += f'<line class="lim" x1="{300 + CARD_GB * unit}" y1="26" x2="{300 + CARD_GB * unit}" y2="282"/><text class="ft" x="{292 + CARD_GB * unit}" y="298" text-anchor="end">{e(t["limit"])}</text>'
    return svg(1180, 306, t["room"], m, c)


def main():
    for language, t in T.items():
        folder = OUT / language
        folder.mkdir(parents=True, exist_ok=True)
        for theme, c in THEMES.items():
            for name, make in (("who-starts-what", who_starts_what), ("card-room", card_room)):
                (folder / f"{name}-{theme}.svg").write_text(make(t, c), encoding="utf-8", newline="\n")
    for line, w in sorted(set(TOO_LONG)):
        print(f"too long for its box of {w}: {line}")
    print("done")


if __name__ == "__main__":
    main()
