<div align="center">

# dl-sub-dub: reference

**The detail of what the [README](../README.md) sums up: the chain of one video, the steps, the page, the command line, the service.**

**English** · [Français](reference.fr.md) · [README](../README.md) · [How the code fits together](code.md)

</div>

---

## The chain of one video

What happens to one video, from its source to the files:

```mermaid
flowchart TD
  src["1. Source<br/>address: yt-dlp<br/>file: as it is"]
  tr["2. Transcription<br/>each word with<br/>its start and end"]
  cut["3. Cutting<br/>sentences, then subtitles<br/>of 2 lines × 42 characters"]
  tl["4. Translation<br/>one per language,<br/>timings unchanged"]
  files["5. Files<br/>.srt and .vtt next to the video<br/>and/or in the output folder"]
  clean["6. Cleanup<br/>of the working folder"]
  server[("Your transcription<br/>server")]
  llm[("Translator")]
  src -->|"audio extracted<br/>by ffmpeg"| tr
  tr -->|"transcription.json"| cut
  cut -->|"spoken language"| files
  cut --> tl
  tl -->|"translation.fr.json"| files
  files --> clean
  tr <--> server
  tl <--> llm
```

1. **Source.**
   - An address is downloaded by `yt-dlp` (the command can be set, also through WSL), into the download folder and in the format chosen in the settings (`-f`, `--merge-output-format`, retries).
   - The configuration file of yt-dlp is still read for the rest (cookies, JavaScript runtime…).
   - The file is named after the title of the video, with its number first in a project (`001 - Title.mp4`). yt-dlp replaces the characters a disk refuses, and the tool cuts a title too long for a file name (180 bytes at most; less on Windows when the path of the folder is long).
   - A video already there under that name is not downloaded again.
   - Then, as for a file, `ffmpeg` extracts the audio track into `<output_dir>/.work/<name>/` (the stream is copied, without re-encoding when the container allows it).
2. **Transcription.**
   - The audio goes to the transcription server (`POST /v1/audio/transcriptions`, `response_format=verbose_json`).
   - It returns each **word with its start and its end** on the timeline of the video (repository `transcription-handy-like` ≥ 0.2, timestamped mode).
   - Result: `transcription.json`.
3. **Cutting.**
   - The words are grouped into sentences (final punctuation, or a pause of 0.6 s or more).
   - The sentences become subtitles of 2 lines × 42 characters and 6 s at most, cut preferably after a punctuation mark or in a pause.
   - Each subtitle stays at least 1 s (or the time to read it at 17 characters/s), without running over the next one.
   - Result: `<name>.<language>.srt`, the subtitles in the spoken language (to check the timing).
4. **Translation**, one per target language (`target_languages`, the spoken language being skipped).
   - A spoken language not given is found from its function words ([the lists](#the-lists-of-function-words): the 25 languages of Parakeet, and yours); not recognised that way, it is asked to the translator first, from a sample of the subtitles, and kept for the next pass.
   - The text goes in batches of 25 numbered lines, with the two lines before as context.
   - The model must return the same numbers. An incomplete batch is sent again, then cut into smaller ones; as a last resort the line stays in its language, and it is reported.
   - The **timings do not change**. A text that became too long for two lines is shared between two subtitles, in proportion to the characters.
   - Result: `translation.<code>.json`, `<name>.<code>.srt`, `<name>.<code>.vtt`.
5. **Files.**
   - Each `.srt` (spoken language and target languages) is copied under the name of the video followed by the language code: `My video.en.srt`, `My video.fr.srt`.
   - It goes **next to the video** (VLC and most players load it by themselves) and/or **into the output folder**, as the `[destination]` table or the boxes of the page say.
6. **Cleanup** of the working folder, by the `[cleanup]` table.
   - Deleted by default: the extracted audio (at the end of a task, and when a video is cancelled or stopped) and the `.srt` and `.vtt` copies.
   - A stopped dubbing keeps only the voice separated from the background, taken again as it is afterwards; its other temporary files go when it is stopped. "Clean now" removes that separated voice too (it will be made again, a few minutes).
   - Kept: `transcription.json` and `translation.<code>.json` (to add a language or change the layout without transcribing or translating again), and the dubbed voices (`dubbing/`).
   - The logs are kept too, but those older than 48 h (`logs_age_h`, in hours, days or months on the page) are purged when the service starts.
   - Two optional limits of the whole folder, `max_age_days` and `max_size_mb`, delete the working folders of the oldest videos. Nothing next to the videos is touched.
   - If no destination is ticked, the `.srt` of the working folder are kept: they are the only copy.
   - `--no-cleanup`, on the command line, keeps everything.

Each step is skipped if its result already exists (the "Redo…" box or `--redo` to start over); a video whose audio was
cleaned but whose `transcription.json` exists is neither extracted nor transcribed again.

A `.srt` edited by hand since it was made is not overwritten (unless "Redo…"); the dubbing and the MKV then use that version.

## The steps in detail

What is done is read from the disk: a finished step is not redone, even after a restart, and a project made again over videos already worked on shows them done.

### One video, one step

- **The box of a video for one step** ticks that step, and the steps it needs that are not done (the dubbing its subtitles, the subtitles of an address its download). Unticked, it unticks the steps that need it.
- **Run** runs every step ticked for at least one video, each for the videos ticked for it, and the steps before that they still need. Nothing else chooses the steps: tick the column of the dubbing (or the box of one video) and Run dubs, once the subtitles are made.
- **A new video** is ticked for the steps of the project (download and subtitles if nothing is ticked); a new project ticks the dubbing if the Settings say so (**New projects**). The other choices of **New projects** (order of the work, AI review and its model, pause before a free translation, MKV) are written in a project when the page or an assistant makes it: the project changes them after, and a change of the Settings does not reach the projects already made.
- **The ▾ next to Run** (**Only download**, Only subtitle, Only dub) runs that step alone for the ticked videos.
- **The ▾ of a line** lists everything that can be done for that video alone:
  - the steps left, in a row (Download + subtitle + dub, Subtitle + dub, Download + subtitle): each starts when the one before ends, an error stops the rest;
  - download again (with the quality and tracks of its Download tab), add tracks;
  - subtitle again (a language added: only its translation), dub;
  - open the video, the dubbed MKV or its folder.
- A language added to a video already done puts its subtitles back to do.
- While a video is being subtitled or dubbed, the languages (of the project, and its own) are locked: it keeps those it started with. They can be changed once the video has finished, or after Stop. A video waiting for the go-ahead of its translation takes the languages when it is translated.
- Downloaded videos keep their address inside (shown as Source in Information).

### AI review (optional)

Before the translation, a model can read the transcription again and propose fixes. Nothing is fixed without your decision (unless you ask a project to apply the sure fixes by itself, see below), and `transcription.json` is never rewritten. The review is chosen per project (Subtitles settings, **AI review**), with a default for new projects in the Settings.

- **The proper names.** The names the transcription distorted, with their context. A name is submitted only once per project. The accepted ones go to `subtitles.glossary.json`: they fix every video of the project and guide the translation.
- **Full.** The names, then every subtitle of each video, read in order with its context: a word heard wrong, a number, a date, a sentence that was never said (made up during a silence, in another language). Each line to fix comes with its reason, the doubtful ones unticked; you accept, retouch or refuse. The accepted fixes are kept in the working folder of the video (`corrections.json`) and replace the words of the line before the subtitles are cut and translated. A video is reviewed once.
- **The model that reviews** is one of the translators of the Settings: Claude, a local model, a model on another machine, any OpenAI-compatible API. Automatic: a Claude translator if there is one (the project's own; else Claude Code, on your subscription, before the paid Claude API), otherwise the translator of the project. Claude reads 800 subtitles per request (most episodes at once), another model 120. For Claude, the effort of the review is set on the translator (Settings, **Effort for the AI review**, medium by default): on a noisy dialogue a higher effort, or a stronger model, finds several times more mistakes, for a few cents more per episode (the estimate follows it). A small local model proposes less, and sometimes wrongly: its fixes are advice to check, applied by themselves only if you ask for it (below).
- **Claude Code as the model** (translator of type `claude_code`, for the review and for the translation): when Claude Code is installed on the machine and signed in with a Claude subscription, the Settings propose to add it. It is then run once per request, without a terminal, on your subscription: no API key, nothing billed, so the project does not stop for a cost; the usage counts in the limits of your plan, and the estimate is given in tokens. It runs bare: no tools, none of your hooks, instructions, skills or MCP servers, and no conversation is kept. The service checks first that Claude Code is signed in with a subscription and removes the API keys from its environment: signed in otherwise (a Console account, a key, another provider), it would be billed, so it is refused with a message. When the limits of the plan are reached, the review or the translation stops with the message of Claude Code and resumes later where it stopped. Fields: `model` (an alias, `sonnet` or `opus`, or a full name), `effort`, `review_effort`, `program` (its path when it is not in the `PATH`). Tried on Windows with Claude Code 2.1.326 (17/11/2026: the full review of 613 subtitles in 8 s, about 14,000 tokens); not tried on Linux or macOS. Anthropic's terms for this use of a subscription apply, and they changed several times in 2026: check them (["Use the Claude Agent SDK with your Claude plan"](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan)).
- **A doubtful language is said before anything is spent.** After the transcription, the share of the words that are function words of the language found (or chosen) is measured: a right transcription has 15 % or more, and under 12 % the engine probably does not know the language spoken and wrote it by ear (a video in Arabic through an engine for European languages comes out as "Italian" with 7 %). The video then waits, even before free models, and the go-ahead panel shows the measure first: **Cancel this video**, ask a model of the Settings which language it hears (one short request, its cost shown in the list), or go on anyway with the button of the panel. Not judged: a transcription of fewer than 200 words, and a language without a word list that you chose or that the engine gave. The lists that come with the tool are those of the 25 languages of Parakeet; an engine that knows other languages needs theirs (see "The lists of function words" below). A video outside a project (a script) only has the warning in its log.
- **A paid model always asks first.** Whatever the order of the work, the project stops before a review or a translation by a paid model and shows its estimated cost for each model; the review can be given to another model there, or dropped. One go-ahead covers the review and the translation of the videos that wait. A video run on its own from its line stops the same way and the same panel is shown (**See the request**, at the bottom of the page, brings it into sight); the button of its line, **Give the go-ahead…**, first shows what it starts and its cost for that video. **Do not ask me again before spending in this project, until the service stops**, in that panel, ends the questions for this project while the service runs (a box of its Subtitles settings brings them back); it is not written in the project, so a restart of the service, or its own stop after a while without activity, asks again. A go-ahead given for videos run on their own, from their line, gives the model chosen to these videos (their own choice), not to the project.
- **What the review proposes waits for your decision**, then the translation goes on. Step by step, every video is transcribed first (and reviewed, when the model is free), then the project stops once for all of them. Video by video, the project stops at each video, and the next ones wait for it.
- **Apply the sure fixes without asking me** (a box under the AI review of the project, off by default; Settings, **New projects**, for the default): for a video in a language you do not read, where you could not judge the proposals, or for a long project. The names and the lines the model says sure (`confidence` high) are accepted without stopping the project. Never a removed line (nobody would see it gone), nor a name the model could not identify. The other proposals are not applied: they stay to decide on the page, and the project does not wait for them. What was applied is listed above the videos (**N fixes applied without asking you**, folded), with the reason of each one; **Undo** takes one back, and the original text returns the next time the video is subtitled (its menu, **Subtitle again**: only the changed lines are translated again). A paid model still asks for its cost first. The confidence is what the model says of itself, not something measured: a small local model is also wrong with confidence, so prefer a strong model for this. In the files: `review_auto` in the settings of the project and in `[projects]`, `auto` on what was applied in `corrections.json` and in `subtitles.glossary.json`.
- **For one video** (its Subtitles tab): its own review, for instance full for a difficult episode, or none.
- A fix accepted after the translation applies the next time the video is subtitled (run its Subtitles step again): its subtitles are cut again and the lines whose original changed are translated again, alone, the others kept (a paid translator asks first, with an estimate that counts the whole video: an upper bound). A translation made by an earlier version, without its originals kept (`translation.<language>.source.json`), stays as it is: redo it.
- On the page, what the review proposes comes first: its panel is shown alone. Once you have validated (**Validate and go on**), a video whose proposals are all decided goes on by itself when what follows is free; a paid translation, or the pause asked before a free one, still asks for the go-ahead. A project you paused waits for **Resume**. **Later** shows the go-ahead at once and leaves the proposals under it: nothing is fixed without a decision. A project that applies the sure fixes without asking shows the go-ahead at once too, what is left to decide under it.
- **An assistant as the reviewer** (the MCP server, see the README): it reads the subtitles of a video (`get_subtitles`; `GET /api/projects/<id>/items/<video>/subtitles`, `?language=` for a translation) and proposes lines to fix (`propose_corrections`; `POST …/items/<video>/corrections` with `{corrections: [{line, corrected, reason, confidence}], by, complete}`). They are kept under the same rules as those of a model (a line of the video, really changed, not grown by its neighbours; the refused ones are said with the reason), wait for your decision on the page, and a video read whole this way is not read again by the AI review of the project. Not while the subtitles of the video are being made.
- A review that fails (model stopped, answer that cannot be read) does not stop the video: it goes on from where it stopped the next time.
- The estimate of a review uses constants measured on two videos (`review_*` in `[estimation]` of `subtitles/config.toml`).

### Dubbing (optional, off by default)

- **What it does.** It says the translation sentence by sentence, in one or several languages, and keeps the background sound. One voice per language, all in the MKV.
- **The voice: neutral, or cloned with the agreement of the people heard.** By default one neutral voice says the translation, whatever the engine. **Clone the original voices** (settings of a project, always in sight above its list, `clone`) says you have the agreement of the people heard, and the voice of each speaker is then cloned; a video can do otherwise than its project (its Dubbing tab), and its line says the voice it will have. On the command line: `--clone-voices`, with `--stages`. A dubbing run again after this choice changed says every sentence again, with the other kind of voice.
- **Two engines.** OmniVoice, on a graphics card: it gives each sentence the length of its subtitle. Pocket TTS, on the processor, without a graphics card, in seven languages (English, French, German, Spanish, Italian, Portuguese, Dutch; a project in another language is refused before any work): it does not set the length of a sentence, so one longer than its room before the next is said faster, up to 1.35 times, its pitch kept; the log counts those that still run over. A dubbing on the processor does not wait for the graphics card, and leaves it to the translation model.
- **The engine of a project.** **Dubbing engine**, in the dubbing settings of a project, picks one of the engines of Settings › Voice that can dub (by default, the one of Settings › Voice; `dub_engine`, `--dub-engine <id>` on the command line): a project can dub on the processor with Pocket TTS while another dubs on the card with OmniVoice. Whether the project waits for the graphics card, and the title of the dubbed track, follow the engine chosen.
- **Cloning with Pocket TTS.** Its neutral voice needs no account. Its cloning model is given by Hugging Face once its conditions are accepted (`kyutai/pocket-tts`; they forbid cloning a voice without the agreement of the person), to a machine signed in to that account. Where the cloning is asked for (settings of a project, Dubbing tab of a video, start of a Conversation, Settings › Installation), the page says which step is missing, with its link, the command to type in a terminal (`hf auth login`, in the environment of the engine), a field for a read token and **Check**. The token is handed to that environment (`huggingface_hub` keeps it in its own folder), written neither in the settings nor in a log, and the field is only served to the machine itself. Until then the neutral voice speaks, and the log says so. Routes: `GET /api/voices/cloning?role=dubbing` (or `?engine=<id>`, `&fresh=1` to ask again) → `{needed, state, repo, login…}`, `state` being `ready`, `signed_out`, `terms`, `offline` or `error`; `POST /api/voices/cloning/token` (`{engine, token}`).
- **Which languages.** By default, every language of the subtitles but the video's own; otherwise those ticked or typed for the project or a video. A language missing from the subtitles is translated first.
- **Which videos.** Only those already subtitled and translated. The dubbing never starts a translation by itself: a translation may cost money.
- **Its settings**, for the project or for one video: the dubbed languages, an MKV with every track or the dubbed voice alone, and the MKV in place of the video.
- **Short sentences** (cloned voices). Each sentence is cloned from its own original passage. A sentence under 3 s is completed only with nearby lines spoken by the same voice, which a speaker-verification model recognises (`microsoft/wavlm-base-plus-sv`, about 380 MB, downloaded from Hugging Face on the first dubbing). In a dialogue, a man's line therefore no longer takes the voice of the woman who answers him.
- **What it needs.** A separate Python environment with `torch`, `demucs`, `omnivoice`, `transformers`, `soundfile` and `num2words`, plus `ffmpeg`. Preferably an NVIDIA graphics card: about 4.3 GB of video memory, and 8 min 30 for 30 min of video on the test machine (8 GB card). Without one, the models run on the chip of an Apple Silicon Mac (not tried) or on the processor, about 30 times slower ([hardware tried](../README.md#dubbing)).
- **Where to set it.** Settings › Engines › Voice: the voice engines in a list, like the translators (`voices`: `id`, `type` `omnivoice` or `pocket`, `name`, `command` (the Python of its environment), `wsl` (the command goes through WSL); OmniVoice: `model` (a Hugging Face id or a local folder), `device` (`auto`, `cuda`, `mps` or `cpu`: where the voice models run), `steps` (a dubbing, 32), `conversation_steps` (a sentence of the Conversation, 16); Pocket TTS: `neutral_voice`), each with **Test**, which says a sentence with it (its time to load, then the sentence's). **Who does what**: `[dubbing] engine`, the engine of the dubbing (an OmniVoice or a Pocket TTS; "" = no dubbing), `[conversation] voice_engine` and `voice_fallback` (the voice of the Conversation, and the one when the first cannot; the voice of the Conversation does not need the dubbing). Settings written before the list: the `[dubbing]` table (`enabled`, `command`, `model`, `wsl`, `device`, `steps`) gives OmniVoice, and Pocket TTS in the same environment, until the list is saved; then that table takes them from the engine of the dubbing (with its `type`).
- **Your rights.** Only clone a voice and dub content you have the right to use: the box of the project is your word that the people heard agree.

#### A translation model on the same graphics card

- A local translation model (llama.cpp, Ollama, LM Studio…) keeps its memory on the card after translating, and the dubbing needs its own.
- **Check the graphics card**, in the settings of the project, loads the translation model, dubs a few seconds of a video of the project while it stays loaded, and measures the memory of the card (about a minute; NVIDIA cards, through `nvidia-smi`).
- Both "fit" only with at least 512 MiB left at the peak. With a full card, Windows does not always fail: it overflows into the RAM, and the dubbing becomes several times slower.
- The setting "Graphics card" (`gpu_sharing` of `[dubbing]`): "Automatic" (the result of the check, otherwise one AI at a time), "together" or "One AI at a time".
- With one AI at a time, the card is freed before the dubbing of a project, by the first way available:
  1. the addresses of `free_gpu` if you give them (for instance the service that runs your model: `stop` before the dubbing, `start` once it is over);
  2. the `supervision` of the translator if it has one, or the stop of the server this tool started by its `command` (its model starts again with the next translation);
  3. unloading an Ollama model;
  4. otherwise the project waits, and the page asks you to stop the model, then to click "Done, dub".
- A dubbing that runs out of memory says so on its line, with a button "One AI at a time".

**The MKV.** `<video>.multi.mkv` is made next to the video, without re-encoding and without touching the original: the original tracks, the dubbed track and the subtitles of each language. An option puts it in place of the video, as `<video>.mkv`, once its tracks and its duration are checked; the original goes to the recycle bin, and without a recycle bin both files are kept.

**An audio file** (`.mp3`, `.m4a`, `.opus`, `.ogg`, `.flac`, `.wav`: a podcast, an interview) goes through the same steps; a folder takes its audio files too, but not those that belong to another file of the folder (`Talk.en.m4a` next to `Talk.mp4`, `Episode.en.m4a` next to `Episode.mp3`). Its line says **audio**, and its Information its codec, rate and sample rate.

- **Its text.** Besides its subtitles, the plain text of each language, without the times, in paragraphs (a new one after a silence of 2 s): `<name>.<language>.txt`, next to its subtitles. A box of the Subtitles settings of the project (`audio_text`), ticked by default (Settings, **New projects**: `audio_text = false` in `[projects]` to untick it).
- **Its dubbing.** An MKV without picture would be of little use: by default its dubbed versions go next to it, one per language, `<name>.<language>.m4a`, which any player or phone opens. Or one `<name>.multi.mka` with every track (original voice, dubbed voices, subtitles: VLC lets you choose; few phones do). The setting **Audio files** of the Dubbing of the project or of the file (`audio_output`: `m4a` or `mka`; `audio_output = "mka"` in `[projects]` for the default). An audio file dubbed always goes to that final file, and it is never replaced.

## The page

Each setting of the page has a **?** that explains it, and each state its bubble: this part keeps only what cannot be seen at a glance.

### The project

Above the list:

- **The project**: its name, its folder, **Change**, **Open**.
- **+ Add videos**: open while the list is being made, folded once work starts; dragging a file over the page opens it.
- **Settings of the project**: the languages and the order of the work are always shown, the rest is folded. On a phone, their title stays at the top while you go through them.
- **A follow-up row**: the number of videos, those ticked, once started where it stands (1 of 2 finished, the time left), and Tick all or Untick all.

**Adding videos**

- Type or paste addresses and paths, one per line. Or use **File…**, **Folder…**, **List of addresses…**, or drop videos and `.txt` lists on the page.
- Addresses of videos and playlists, files, folders and lists mix in one project.
- Each line shows at once, with its title within a second for YouTube, Dailymotion and Vimeo, then its details.
- A line that could not be read (the service stopped or restarting, a site that does not answer) says why and has **Retry**: the line is read again and its videos take its place.
- A video already in the project is not added a second time: the page says which line holds it, also when the address pasted is the one a file of the project comes from.
- The first video read creates the project, so its settings can be set at once.
- A run (**Run**) takes the videos ticked when it is launched, to the end, even paused then resumed. A video added or ticked while it goes on waits for the next run ("next run" on its line); run from its line, it starts at once and the run takes it to the end with the others.

**Naming and placing the project**

- From the start, before adding anything: its name and its folder (typed or with **Browse…**, with a subfolder named after the project or not; the final folder is shown).
- Later, **Change** renames it. It moves it too as long as nothing has started; afterwards its videos and subtitles are in its folder, and only the name changes.

**Opening a project again**

- **Open a project…** opens a `dl-sub-dub.project.json` again (or an older `subtitles.batch.json`).
- A project left unfinished at the previous session is offered at the top: **Resume** reopens it as it was, without starting anything (Run goes on with it); **Ignore** stops offering it.

**The settings of the project**

| Group | What is set there |
|---|---|
| Languages, order of the work, AI review | Always shown (see the next table for the order, and [AI review](#ai-review-optional)). |
| Dubbing | The dubbed languages, an MKV with every track or the dubbed voice alone, the MKV in place of the video. |
| Subtitles | The engines (those marked "Default" in the Settings, unless the project or a video chooses another), the spoken language, whether a free translation waits for your go-ahead too (a paid model always does), where the files go (next to the video and/or in the output folder). |
| Download | The quality of the videos of the project. |
| Graphics card | Translation and dubbing together or one AI at a time (see [Dubbing](#dubbing-optional-off-by-default)). |

**The order of the work** (for this project; for every new project, in the Settings)

| Order | What it does | Why |
|---|---|---|
| *Step by step* (the default) | Every video goes through one step, then the next. | The cost of every translation is shown before any is paid; each AI is loaded only once. |
| *Video by video* | Each video goes to its end, then the next. | A first video finished sooner; with one AI at a time, the graphics card is freed for each video. |

### Run, follow, stop

- **Run: Download + Subtitles + Dubbing**, at the bottom, runs the steps ticked in the list; its name says which.
- **Its ▾** runs one step only for the videos ticked for it. Example: "Only dub (1 to do · 2 ⧗)", where the hourglass counts those waiting for the step before.
- **Pause** and **Stop** take the place of the button while the project runs. Pause: the videos in progress finish, then it waits. Stop: at once; what is finished is kept, and a download keeps its partial files to resume where it stopped.
- **Resume: …**, with its steps, comes back in its place afterwards: only on a project you ran then paused or stopped (or interrupted by a restart). A video run on its own, from its line, does not make the project "started": its button still says **Run**. While a paused project finishes its videos, **Stop now** frees the processor and the graphics card at once.
- A step can still be run while the project runs (its videos left to do join the work), and a video ticked for download starts at once.
- **The state of the project**, next to these buttons, also tells what a video run from its line does while the project itself does not run: "in progress" while it is at work (Run then waits, **Nothing else to run**, unless something else is ticked), "waiting for your go-ahead" when it stops before a paid model or for a doubtful language. A project you paused says "paused" while its videos in progress finish.
- Each line also has its button and its ▾, for one video alone: see [One video, one step](#one-video-one-step).

What the page shows while at work:

- **A dubbing in several languages**: the voice under way ("Dubbing (voice 2 of 3)"), and the time left for all the voices.
- **A download**: its parts (video, audio, finishing) and its step in plain words (reading the site, video, audio, merging, thumbnail), with the speed and the time left.
- **An AI review or a translation waiting for your go-ahead**: its estimate per model (price or duration; constants in `[estimation]` of `subtitles/config.toml`), with **Review, then translate** or **Translate**.
- **What the AI review proposes**: the names and the lines to check, with **Validate**.
- **The time left**, computed by the service. It starts from the duration of each video (or the number of lines for a translation) and the speed seen on the videos of the project. Before the first measure, it takes the speed kept from earlier sessions (`speeds.json`, next to `config.json`), otherwise the `speed` field of the transcription server. A video resumed in a few seconds is not counted.

**Open** plays a video in the default player, which loads the subtitles next to it. The page follows the work as the service pushes it (Server-Sent Events).

### Conversation

The second tab of the page (`/static/v2/conversation.html`), for someone in front of you who speaks another language.

- **Before**: your language and the other person's ("detected": found at their first turn), the microphone, the translator (the active one first; a paid one asks your agreement, with the cost of a hundred sentences), and whether the conversation is kept.
- **Each turn**: a button held, or the space bar (you) and Enter (the other person). The page records it with the microphone of the browser (allowed on a page of `127.0.0.1`, or on an `https://` page: the phone, through its proxy) and sends it when released (`POST /api/conversation/<id>/turn?who=me|other`, the sound as the body). The service converts it (ffmpeg, 16 kHz mono), has it transcribed by the transcription server of the settings in the language of the speaker, then translated into the other's language, with the four turns before as context. A turn where nothing was understood is said and not kept.
- **One screen**, at the height of the window: a line on top (the languages, the time, « kept as .txt »; the engines and the file in tooltips), one thread, the two buttons at the bottom, yours on the left, theirs on the right, each in the language of its person. In the thread, the turns before in small and the last one in large (its translation, in the language of the one who listens, on the side of the one who spoke); the last one comes first: whole at the bottom with the end of the one before above it, or, too long for the screen, its start at the top, the rest further down. Each person has a colour, the one of their button (yours: the accent of the palette). **Full screen** puts it over the whole display (Escape to come back); it is never needed, and not offered on a phone.
- **Kept**: `<output folder>/Conversations/<date>.txt`, each turn in both languages, written as it goes. The two boxes start as Settings › Conversation says (`[conversation]` table: `keep`, true; `keep_sounds`, false); the languages, the microphone and the translator start as the last conversation of this browser left them (never the agreement to a paid one). **Keep the sound of each turn too** (off by default: the voice of the person in front of you is kept, tell them) adds a folder beside it, `<date>/001-me.webm`…, one sound a turn (Opus at 32 kbit/s, about 15 MB an hour of speech); the end screen sends them to the recycle bin in two clicks, the text staying (`POST /api/conversation/<id>/sounds/trash`); Settings › Conversation › On the disk counts those of every conversation and sends them all there the same way. Only the folders named as a conversation, beside its `.txt`, holding only sounds of turns, are taken for them.
- **▶ before a name**: the turn heard again, as it was said into the microphone, while the page is open (the page holds the sounds, nothing written for that).
- **Sharing a sound** (the end screen): next to each ▶ (what was said, its translation said), a button hands that sound to another application (a messaging one…) through the share sheet of the device, with the sentence as its text; a browser that cannot share a file saves it. The service makes an M4A of it first, which these applications play (`POST /api/conversation/shareable`, the sound as the body, 20 MB at most; nothing is kept): a turn recorded by the page is WebM, a translation said is WAV. Sharing must follow a touch closely: when the preparation took too long for the browser, the button says the sound is ready, and the next touch shares. Someone's voice: only with their agreement. Tried on a computer (the file saved) and from an Android phone (shared with a messaging application, 30/11/2026).
- **The translated voice** (« Say the translation aloud », ticked as Settings › Conversation says): a program (`voice_worker.py`) in the environment of each voice engine of the Conversation starts with the conversation, keeps its model loaded until it ends (about 15 s the first time: WSL, the model), and says each translation with the voice of the one who spoke, cloned from their longest turn so far (10 s at most). What it needs of their voices lives in a temporary folder of the conversation: the turn being handled (removed once handled), the recording each voice is cloned from (none for a person said with the neutral voice) and the sentences said; the folder is removed two minutes after the end of the conversation, or at once when another one starts. The engines of Settings › Engines › Voice for the Conversation, in their order (the start screen may choose one alone; one program per environment, all started at once): OmniVoice on the graphics card, at 16 steps (under a second a sentence); Pocket TTS on the processor when OmniVoice cannot (not installed, no card, the card full: a dubbing, a local AI translating), for the 7 languages it knows (English, French, German, Spanish, Italian, Portuguese, Dutch; `pip install pocket-tts` in its environment, its models downloaded from Hugging Face at first use, about 220 MB a language, after accepting its terms and `hf auth login`). Never a synthetic voice of the system: a sentence neither can say is not said, and the page says why. The page plays it as soon as it is made (not while someone holds their button: it would go into the microphone): its speaker pulses before the translation while it is made (do not speak over it), moves while it plays (a click cuts it), then gives way to ▶, as for every sound heard again (■ while it plays). The voice of the person in front of you: `other_voice` of the `[conversation]` table, « neutral » (the default: a neutral voice, the same for the whole conversation, unless the box « they agree to their voice being cloned » is ticked at the start) or « cloned » (theirs; the start screen reminds you to ask them first). Your own voice is always cloned. `GET /api/conversation/<id>/voice/<n>`: the translation of turn n said (a WAV), waited for while it is being said.
- **Its end**: the « End » button, or closing the page (it sends the end as it closes), or by itself after `idle_end_min` without a turn (`[conversation]` table, 15 by default, 0 never): the translated voice frees the graphics card, a local translator its process. The end screen says when it ended by itself.
- **The text handed on** (`hand_to`, off by default): at the end, the `.txt` is given to that command on its standard input, as a list of arguments (`{start}`: the date of the conversation, `2026-11-29_190700`; `{id}`: its identifier; `{name}`: the name of the `.txt`; `{sounds}`: the folder of its sounds, `""` when none are kept), then removed once the command succeeded, its sounds too when the command was given them (`{sounds}`); otherwise the sounds and the `.txt` beside them stay, as everything when the command failed (the end screen says why). For a notes inbox on another machine, for instance: `hand_to = ["ssh", "notes", "{start}-conversation.md"]`. `hand_to_name` is what the page calls it (« sent to the notes inbox at the end », under the box). A conversation without a turn hands nothing on, and its `.txt` goes.
- **One at a time**: a new conversation ends the one before. It does not take the turn of the task queue: a project at work goes on, and a turn may then wait a little behind it on the shared servers.
- **The routes**: `GET /api/conversation` (the engines, the conversation open), `POST /api/conversation` (`{me, other, translator?, keep?, keep_sounds?, voice?, voice_engine?, clone_other?, spend_agreed?}`; `voice`: the translation said aloud, by `voice_engine` (an id of `voices`; absent: the first, then the fallback); `clone_other: true`: the voice of the other person cloned, with their agreement (otherwise the neutral voice); 402 for a paid translator without the agreement), `POST /api/conversation/<id>/turn`, `POST /api/conversation/<id>/end`, `POST /api/conversation/<id>/sounds/trash`, `GET /api/conversation/sounds` (the sounds kept by every conversation: `{conversations, files, bytes, folder}`), `POST /api/conversation/sounds/trash` (all of them to the recycle bin, the texts and the conversation going on left alone: `{trashed, left}`).

### Around the table

The third tab of the page (`/static/v2/table.html`): several people around you who speak another language, listened to without a break. What it needs, its settings, how to use it and what it keeps: [table.md](table.md). **Being tried.**

- **Before**: your language and theirs, your name, the microphone and the output, the translator (a paid one asks your agreement), whether what you say is said aloud, and what is kept (the text; the prints of the voices you name, 7 days).
- **Each sentence**: a bubble, in the order they come, with what was said then its translation. With "who speaks" installed, the sentences are cut where the voice changes and each person has a colour, which a click names; without it, they are cut at the silences and stay grey.
- **Speaking**: a button held, or the space bar; your sentence is translated and said aloud, by the voice chosen above the button.
- **Kept**: `<output folder>/Table/<date>.txt` when the box is ticked. The sound is never kept.
- **One at a time**. A local translator started with the listening is stopped with it.
- **The routes**: `GET /api/table` (the devices, the engines, the voices kept, the table going on), `POST /api/table` (`{me, other, name?, familiar?, translator?, mic?, output?, say?, keep?, keep_voices?, spend_agreed?}`), `GET /api/table/<id>/events` (Server-Sent Events: the table each time it changes), `POST /api/table/<id>/talk` (`{on}`: the button held or released), `…/voice` (`{voice}`), `…/pause` (`{on}`), `…/name` (`{n, name, alone?}`), `…/say/<n>` (your sentence said once more), `…/stop`, and `POST /api/table/voices/forget` (every voice kept removed at once).

### Video calls and listening

The fourth tab of the page (`/static/v2/live.html`): a video call, a video, a talk, subtitled and translated while it speaks. The tools it may need (SoundCard, a virtual cable, OBS, a headset), step by step: [video-calls.md](video-calls.md).

- **Before**: your language and the others', and what is listened to: **your microphone** (what you say, translated for the others) and **the sound of the computer** (an output listened to: the speakers or the headset where the video call application or the video plays: Zoom, Teams, Meet, a player); either may be left out. The translator (the active one first; a paid one asks your agreement), and whether the text is kept. The sound is listened to by the service, not by the page (SoundCard, the optional dependency `live`: `pip install ".[live]"`): an application is heard as well as a page, and the page may be reduced or closed without stopping anything. Both listened to: wear a headset, otherwise your microphone picks up the others from the speakers.
- **Each sentence**: cut at the silences (the noise of the room measured in the first half second, then followed; a sentence ends after 0.6 s of silence, a sentence of more than 12 s is cut at its quietest moment), transcribed by the transcription server of the settings (the local one started if needed), shown at once, then translated into the language of the one who listens, its translation shown as it is written. **The echo**: the sound of a headset leaks into its microphone, and speakers are heard by it, so the others may be heard again on your side. When both are listened to, their sound is taken out of your microphone before the cutting by the echo cancellation of WebRTC (the one of the browsers, through pywebrtc-audio): it knows what they said and learns how it comes back into the microphone; your voice stays, even over theirs (your microphone is heard 60 ms later for it). This cleaned microphone cuts your sentences; each one is transcribed as it came: over their voice, the cancellation takes out of yours what sounds like theirs, and the transcription found nothing left where the raw sound gave the whole sentence (their sound, much quieter than your voice, does not trouble it). Measured on a headset whose leak reached half a quiet voice: the leak falls by about 37 dB, no sentence of it left. Then, and without pywebrtc-audio, a sentence of your microphone in the others' language while their sound played (each side keeps its language: what language a sentence is in counts only from 8 words; on a shorter one the engine guesses, « Laissez-moi qu'on va parler. » taken for English was dropped, 28/11/2026), or saying almost what the others said (or a piece of their sentence) within 20 s, is dropped (taken away from the page and the .txt when the others' one comes after it). Measured with Parakeet on the PC and Claude Code (Sonnet): the sentence shown 0.4 to 0.7 s after its end, its translation finished 1.0 to 1.3 s after.
- **The translation**: with Claude Code, one `claude` kept open per direction for the whole listening, each sentence a message of the same conversation (the sentences before are its context): about 0.6 s a sentence, its first words in 0.4 s, against 1.5 to 1.8 s when `claude -p` is started for each one. Sonnet by default (`live_model` of the translator, `live_effort`, low): as good as Opus on these sentences, a little faster. After 40 sentences a relief, started in the background with the last ten sentences and their translations as context, takes over between two sentences; it takes over at once when a `claude` stops or does not answer. Another translator (a local model, an API) is asked once a sentence, with the three before.
- **On the screen**: one bubble a sentence, you on the left, the others on the right, each with who spoke and when, the original in small and the translation larger, all of the same size; a translation appears with a short fade (none when the system asks for less motion). The page follows the newest while one is at its bottom, and no longer moves once one scrolled up to read. The devices: "The one of Windows" by default (the one Windows uses when the listening starts: a headset plugged in since is taken), or a given device; a source that gives nothing at all for 10 s is said (the sound probably plays elsewhere). The page follows the listening by its events (`GET /api/live/<id>/events`).
- **Subtitles on top** (button of a listening): what the others say, translated, in a small window kept above the others, the video call's too: the newest at the bottom; a sentence goes away 10 s after its translation, sooner when the next ones push it out at the top, where the text fades (nothing to scroll). The translation alone, shown from its first words, or under what was said, in small (which stays in its place: no blink); it appears letter by letter (typewriter, the default), word by word, the line rising, faded in, or at once. White text on a dark background or black on a light one, the background from transparent to opaque, a halo around the letters to read them over a picture. **Settings › Video calls and listening**, with a preview played again and again; while the mouse is over the window, its own controls in a bar along its top (your sentences too, size, colors, background), the text stopping under it, change the same settings. The service opens it as a window of its own, from any browser (`python -m subtitles.overlay`, drawn by Qt: `pip install ".[overlay]"`, PySide6-Essentials, about 80 MB): no frame, its background seen through as much as chosen while the letters stay opaque, moved by dragging it, resized by its edges and corners as a window with a frame, closed by its button (shown while the mouse is over it, with a thin frame to find it), its size and place kept; it closes with the listening, and once the service is gone. Tried on Windows; not on macOS nor Linux, where under Wayland a window can neither keep itself on top nor choose its place (the desktop decides: X11 lets it). A window of the browser cannot be seen through on Windows, nor pywebview's (its web view kept an opaque background whatever was set, 28/11/2026). Without PySide6, a picture-in-picture window in Chrome and Edge (always on top, closed with the page of the listening), elsewhere a small window that Windows does not keep on top (PowerToys « Always on top », Win+Ctrl+T, can); neither can be seen through. Each closes with the listening (`/static/v2/live-subtitles.html` opened by hand waits for the next one). Your own sentences are left out unless « You too »: while it shows nothing else, the window says so. **Stop** asks first (a click slipped on the touchpad would end the listening of a meeting).
- **Your voice for the others** (box "Say your translation to the others"): each of your sentences, once translated, is said with your voice cloned (from your longest sentence so far, 10 s at most) into the virtual microphone **CABLE Input** (VB-CABLE, docs/video-calls.md), that the meeting app takes as its microphone (**CABLE Output**): the others hear only your translated voice. The engines are those of the Conversation (Settings › Engines › Voice: OmniVoice on the graphics card, Pocket TTS on the processor otherwise), loaded at the start of the listening (about 10 s); each sentence is brought to a normal speech level (a voice cloned from a quiet microphone is as quiet) and played with half a second of sound queued ahead (with the 10 ms of SoundCard, a busy PC left holes in it). Measured in a trial of 27/11/2026, CABLE Output recorded by the Sound Recorder of Windows: the five sentences there word for word, the same sound as made, at about -23 dBFS; each said 1.7 to 2.1 s after the end of yours (0.6 s of silence to cut it, 0.1 to 0.2 s of transcription, 0.6 to 0.7 s of translation with Claude Code, the voice made in 0.4 to 0.7 s), 4.2 s for the first one (its voice made in 2.4 s); a sentence ended while the one before is said waits for it. Never into the output listened to as the others (your voice would come back as theirs). On Windows, while your voice is said into CABLE Input, **CABLE Output is made the microphone of the computer** (`subtitles/live_mic.py`, pycaw's `SetDefaultDevice`, the interface EarTrumpet and SoundSwitch use): its three default microphones (console, multimedia, communications: Teams takes this one), each given back at the end to its microphone before, once your last sentence is said, unless you changed it meanwhile; a meeting app left on its default microphone then hears your translation without being set up, from when it joins the call (one already in a call keeps its microphone until it leaves and joins again: Damien's trial, 29/11/2026). The microphones before are kept in `<state folder>/default_mic.json` while it lasts: the service stopped during a listening gives them back at the next listening or opening of the tab. Your microphone listened to cannot be CABLE Output then (refused: your translation would come back as your words). Off: `live.default_mic = false` (Settings › Video calls and listening › Your voice); macOS and Linux: not switched.
- **Their voice in your headset** (box "Say their translation in your headset", ticked at the start as Settings › Video calls and listening › Their voice says; switched on and off during the listening by the button « Their voice » of the page and of the subtitles window, unless the settings hide it): each of their sentences, once translated, said in your language into the output listened to as theirs (your headset), with a neutral voice, or theirs cloned from their longest sentence so far (Settings: only if they agreed). The same voice engines as yours, one model for both. The voice played is in what the headset plays, and would come back as their words. **On Windows 10 version 2004 or later**, when the others are the default output (« The one of Windows »), it is never in what is listened to: the service listens to the sound of every program but itself (the process loopback of Windows, subtitles/process_loopback.py, through comtypes), so the effects of the headset's driver (audio enhancements, spatial sound) do not matter; it listens to the programs whatever output they play into. Measured on 28/11/2026 with the audio enhancements of a headset on: the video transcribed whole, our sentence played over it not in it. Your microphone is still cleaned of all the headset plays, our voice included (the headset's own loopback is given to the canceller), and a sentence of yours said while our voice spoke is given on cleaned: our voice, in your language, leaks into the microphone and was mixed with your words. **Another output, Linux and macOS**: it is taken out of the listening of that output by subtraction. The way from the player to that listening is digital, so each voice is found in what comes (by correlation), how it comes back is fitted (a short filter, least squares) and it is subtracted, their sound left as it came; the voice is resampled by soxr as the mixer does. The listening of the headset is heard 0.3 s later for it. The echo cancellation of WebRTC did it first: where both spoke it took their words too, and the holes it left cut their sentences into bits. When the listening stops, their voice stops too: the sentence being said ends, those waiting are not said. The voice engine says a sentence not played as soon as it is loaded (its first sentence took 9.7 s, the next ones under a second); a sentence whose voice would start more than 3 s after its end is said faster (OmniVoice: 6 % more for each second more, 1.35 times at most), so that it catches up when they speak without a pause. A sentence on their side in your language, or like what our voice just said, while that voice played, is dropped: the voice came back, not taken out (the audio enhancements of a headset driver change it: on Windows, Settings › Sound › the headset › Audio enhancements; with them on, it was said again and again, 28/11/2026). On Windows the video call is lowered to half while it speaks (the volume of each application but the service's, pycaw; given back a little after the last sentence, and at the next start if the service stopped meanwhile). Measured on 28/11/2026 on Windows, on the virtual cable, another program playing a video and the service its voice over it: the voice alone fell by 31 to 53 dB, their sentences under it were transcribed whole, no sentence of the voice came back as theirs (8 voices out of 8 found, twice). **Not tried on macOS nor on Linux**: there the video call is not lowered while the voice speaks (no volume of each application on macOS; pulsectl could do it on Linux, not done), their sound louder under the voice may be transcribed less well, and whether the voice comes back as it was played depends on the virtual device (BlackHole, the monitor of PulseAudio or PipeWire). Your microphone hearing their translated voice (a headset that leaks) is not taken for you: a sentence of yours like the translation of theirs just said is dropped.
- **Kept**: `<output folder>/Visio/<date>.txt`, each sentence in both languages, written as it goes (box ticked by default, `[live] keep`). The sound is never kept.
- **One at a time**; the service does not stop while it listens.
- **The routes**: `GET /api/live` (SoundCard installed or not, the microphones and the outputs, the engines, the listening going on), `POST /api/live` (`{me, other, mic?, output?, translator?, keep?, spend_agreed?, say?, say_to?, say_others?, others_voice?, voice_engine?}`; `mic` and `output`: a device id, `""` for the one of Windows, absent: not listened to; `say`: your voice for the others, into `say_to` (an output, the cable by default); `say_others`: their voice in your headset, `others_voice` `"neutral"` or `"cloned"`; 402 for a paid translator without the agreement, 503 without SoundCard), `GET /api/live/<id>/events`, `POST /api/live/<id>/others-voice` (`{on}`: their voice in your headset, on or off), `POST /api/live/<id>/stop`, `GET` and `PUT /api/live/window` (the settings of « Subtitles on top »), `POST /api/live/window/open` (the window opened by the service).
- **Coming next**: a tab of the browser as a source, the page for OBS (your words translated on your webcam).

### Settings › Installation

This category of the Settings reads the machine and says what it could run. The command line gives the same as text or as data: [`python -m subtitles.setup`](#what-the-machine-could-run).

- **This machine**: the processor, the memory, the graphics chips and what each one has, the room left on the disk.
- **The models advised for it**, one set a use (Videos; Conversation and video calls; Around the table): for each part, the model, where it runs, what it takes on the card and what there is to download. Each set says how sure it is: measured on a machine like this one, published by the authors of the model, or computed (it should fit, nobody tried it). Two boxes leave out the models that forbid a commercial use and what needs the internet. The date the choice was last reviewed is shown, and said old after four months. The sets, and what was really tried: [models.md](models.md).
- **What each tab has ready**: for each tab, each part it needs (transcription, translation, voice, who speaks…), ready or why not.
- **The model servers that answer on this machine** (llama.cpp or PolyStrata, Ollama, LM Studio, a transcription server): **Use** writes one into the settings, and makes it the active one when nothing usable was chosen.
- **The small models** (Pocket TTS, OmniVoice, who speaks): **Install** says the size, the folder and the licence first, and asks. The installation runs in the background, shows its steps and can be stopped; at its end the settings use the model. Pocket TTS comes with what a dubbing needs (demucs) and becomes the voice of the dubbing when no other engine is; on a machine where demucs does not install (Linux on ARM), it is installed all the same and speaks in the Conversation only, which the installation says. Under its row, what its cloning waits for on Hugging Face. Everything goes into the `models` folder beside the settings, never into the environment of dl-sub-dub.
- **The routes**: `GET /api/setup` (everything above), `POST /api/setup/use` (`{server, model?}`), `POST /api/setup/install` (`{brick, agreed: true}`: nothing starts without the agreement), `GET /api/setup/install` (where it stands: `state` is `idle`, `running`, `done`, `stopped` or `error`), `POST /api/setup/install/stop`.

### Where the settings are

On the page, **Settings** lists its categories in four groups: **Videos and files** (New projects, Downloads, Subtitle layout, Other programs), **Conversation and video calls** (Conversation: what is kept and the translated voice; Video calls and listening: Subtitles on top and what is kept), **Engines**, shared by every tab (Transcription, Translation, Voice: the voice engines, and which one does the dubbing and the Conversation) and **General** (Folders and cleanup, Application). The address opens a category (`/settings#conversation`); the start screen of the Conversation tab links to its own.

In `config.json` in the user folder: `%LOCALAPPDATA%\subtitles` on Windows, `$XDG_CONFIG_HOME/subtitles` or `~/.config/subtitles` elsewhere. This file overrides the defaults of `subtitles/config.toml`, which only contains examples. The application (`python -m subtitles.app`) keeps its things there too: `window.json` (size and place of the window), `window/` (the storage of its page: theme, view) and `app-service.log` (the log of the service it starts).

The data of the user (`config.json`, `history.json`, `speeds.json`, `last_project.json`, and the folder `function_words` of [your lists](#the-lists-of-function-words)) can live elsewhere, in a folder that is backed up for instance: Settings > Folders > "Folder of the settings and the history", "Move here". The files are copied, checked, then deleted from the old folder, and the service uses the new one at once (refused while a task or a project runs). A folder that already holds settings is never overwritten: they can be used instead. The user folder above keeps the rest (log, window, thumbnails) and `location.json`, which names the data folder (`{"data": "D:\\Data\\Subtitles"}`); without it, the data is in the user folder.

The downloads (`[youtube]` table): the folder of the downloaded videos (a Windows path such as `D:/Videos` even when yt-dlp runs in WSL: the tool converts it), the maximum quality (1080p by default, with sound up to 128 kb/s), other yt-dlp options such as `--cookies-from-browser firefox`, and the yt-dlp command. Also in that table: `merge_format` (`mp4`), `retries` (10, for the passing 403 errors of YouTube), `max_audio_kbps`. Your own yt-dlp configuration file is still read (cookies, JavaScript runtime…): these settings replace only its output folder and its format.

## Command line

```
.venv/bin/python -m subtitles "https://www.youtube.com/watch?v=..."
.venv/bin/python -m subtitles "https://www.youtube.com/playlist?list=..."   # the whole playlist, as a project
.venv/bin/python -m subtitles "https://youtu.be/..." "https://www.dailymotion.com/video/..."   # several addresses, as one project
.venv/bin/python -m subtitles "my list.txt"           # one address per line, as one project
.venv/bin/python -m subtitles "my video.mp4" --transcription local --translator claude
.venv/bin/python -m subtitles "D:/Series/Season 1"    # every video of the folder, as a project
.venv/bin/python -m subtitles --list           # configured engines
.venv/bin/python -m subtitles "https://youtu.be/..." "D:/Series/Season 1" --stages dl,sub,dub   # the four steps, as on the page
```

Options: `--output-dir`, `--language en` (spoken language), `--languages fr,de` (target languages), `--transcription <id>`,
`--translator <id>`, `--redo`, `--no-cleanup`, `--lang en` (language of the messages). The Claude translator needs the `anthropic` SDK (`pip install ".[claude]"`).

**`--stages dl,sub,dub`** (or `download,subtitles,dubbing`, any of them) runs the steps of the page: the entries, mixed
(addresses, playlists, files, folders, `.txt` lists), make one project, in the download folder and a subfolder named
after it when there are addresses, otherwise in the folder the files share; `--project-dir` and `--name` choose another
place, `--no-mkv` the dubbed voice alone, `--clone-voices` the voices of the videos cloned (by it you say the people
heard agree; without it, a neutral voice), `--dub-engine <id>` the voice engine that dubs (one of Settings › Voice), `--order videos` takes each video to its end before the next (step by step by
default). The downloads show their steps, then the log of each video follows. There is no pause before a translation;
when the dubbing waits for the graphics card, the command asks you to press Enter. Ctrl+C suspends it; the same command
resumes it.

Without `--stages`, a folder becomes a project, as in the web page: `dl-sub-dub.project.json` records its progress, and
running the same command after an interruption (Ctrl+C, power cut) resumes the project. Finished videos are skipped, the
others start again from their saved transcription. The command does not pause before the translation. Options of a folder:
`--until translation|dubbing|mux` (last step, the translation by default), `--new-project` (ignores the existing project
file and lists the folder again), `--no-subfolders`. A `.project.json` file (or an older `.batch.json`) can be given
too. Exit code: 0 if every video is done, 1 otherwise. Do not run the same project in the web page at the same time.

The command is the go-ahead: nothing is asked, with or without `--stages`. A paid translator is used without a pause,
and a video whose language is doubtful (see [AI review](#ai-review-optional)) is translated all the same, with the
warning in what the command prints.

A playlist address is downloaded into a folder named after it (in the download folder), then that folder is processed
as a project; running the command again resumes the download, then the project. The address of one video of a playlist
(`watch?v=…&list=…`) processes that video only, or the whole list with `--playlist`.

Several addresses (videos or playlists) make one project: give them one after the other on the command line, or one per
line in a `.txt` file (blank lines and lines starting with `#` are ignored). On the page: one per line in the address
field (Shift+Enter for a new line), or a `.txt` loaded with **List of addresses…** or dropped on the page. The videos
are downloaded into one folder, named after the file or "List <date>", numbered in the order of the list, then
processed as a project.

### What the machine could run

```
.venv/bin/python -m subtitles.setup                                   # the machine, the models advised for it, what each tab has ready
.venv/bin/python -m subtitles.setup --json                            # the same as data, for a program or an AI agent
.venv/bin/python -m subtitles.setup --commercial --offline            # without the models that forbid a commercial use, without what needs the internet
.venv/bin/python -m subtitles.setup --measure table                   # or videos, conversation, live: the engines of a tab run on this machine
.venv/bin/python -m subtitles.setup --install pocket-tts              # says what it would download, where, under which licence
.venv/bin/python -m subtitles.setup --install pocket-tts --yes        # does it, then writes the settings
```

The report is what **Settings › Installation** shows. `--measure` runs the engines of a tab as the tab runs them (a minute or two; it loads the graphics card) and gives the time of each and the memory of the card at its highest: [models.md](models.md#measure-on-your-machine). `--install` takes `pocket-tts`, `omnivoice` or `nemotron-3-diarization` (who speaks, Around the table), and does nothing without `--yes`. `--help` lists the options, in the language of the settings.

To check in VLC: open the video, the `.fr.srt` of the same name loads by itself (otherwise Subtitle > Add Subtitle
File). Look at the beginning, the middle and the end: a shift that would grow along the video would point to a rate
problem (the timings come from the model, not from an estimate).

## The service

- **One at a time.** A second `python -m subtitles.web` on the same folder of the application (`%LOCALAPPDATA%\subtitles`, `~/.config/subtitles`), even on another port, refuses to start: two services would not know each other (the project of the page, the requests of the other programs, the graphics card). It says which one is there (`http://127.0.0.1:<port>/`, its pid) on the error output and ends with the code 4; with `--open`, it opens that one. The lock is `service.lock` in that folder, released by the system when the service ends, even killed. The application (`python -m subtitles.app`) uses the service already there, whatever its port.
- **Automatic stop.** After 60 min without activity (`[web] idle_min`, which can be changed in the Settings, 0 = never), the service stops, and stops the local transcription server it had started.
  - The delay runs from the end of the work: a task or a project that is running is never interrupted.
  - A tab left open does not count as activity.
  - A task or a project **waiting** (pause before translation, Pause) can be cut: the project is resumed from its file, a single video is run again, and in both cases `transcription.json` avoids transcribing again.
- **State of the service.** `GET /api/health` follows the "local service" contract: busy or not, the activity under way (`video 3/22`), the time before the end of the work and before the stop. `app` is true when the application started it.
- **The window of the application.** `python -m subtitles.app` starts the service with `--app` if it does not run,
  then tells it `POST /api/window {"open": true}`; closed, `{"open": false}`: the service stops as soon as its work is
  done, at once if it has none, whatever `idle_min` (also 0). A service it did not start is never told.
- **Local AI.** An OpenAI-compatible translator can give a supervision address (`POST /api/ai/start`) that starts the model on demand and stops it at the end of the task; `engine` says which of its models, when it has several. It runs one at a time: another one running is left alone, and the page says which. Instead of it, or for when it does not answer, a `command` in the entry of the translator: this tool starts the server itself. Both are optional: without them, the server must already run.
- **The voice beside a local translator.** In the Conversation and the video calls, OmniVoice leaves the graphics card to a local translation model when the card has less than 16 GB and another voice engine can speak (`gpu_sharing` "together": both). It also steps aside when less than 4.3 GB of the card is free.
- **File pickers.** They use the dialog of the system: PowerShell on Windows, `osascript` on macOS, `zenity` or `kdialog` on Linux. Without them, type the path.

### The Conversation from a phone

The Conversation tab alone can be opened from another device, a phone, when the service runs on a machine of the
home (a home server, the PC). The service does neither the encryption nor the sign-in: a reverse proxy in front of
it does both (Caddy with Authelia, for example), reached through a VPN such as WireGuard rather than from the
Internet. The whole installation step by step, the proxy, the VPN and the phone included: [phone.md](phone.md).
Nothing changes until `[web]` says so:

```toml
[web]
listen = "0.0.0.0"                         # or the address of the machine
only = "conversation"
names = ["conversation.example.invalid"]   # the name the phone opens, served by the proxy
proxies = ["192.0.2.10"]                   # the address of the proxy
idle_min = 0                               # always there
```

- **All of it or nothing.** Listening elsewhere than `127.0.0.1` needs `only = "conversation"`, at least one proxy
  and one name: otherwise the service does not start, and says what is missing.
- **The Conversation tab alone.** `/` is its page; its routes (`/api/conversation…`), the files of the page, the
  catalogs, `/api/languages` and `/api/health` answer. The projects, the settings, the files of the machine, the other
  tabs and the sounds of every conversation answer 404, to this machine too. The page shows no tabs, no Settings and
  no « Open the folder »; its language is the phone's.
- **The proxy alone.** Any other address gets 403 (this machine excepted), and a proxy only with the user it signed
  in, in `Remote-User`: a proxy left without its sign-in opens nothing. The names of `names` count as the service's
  own for `Host` and `Origin` (`https://` only); any other name is still refused (DNS rebinding).
- **A proxy on the machine itself** (Tailscale beside the service in a container: [phone.md](phone.md), "The short
  way", files in `docker/`): `listen` stays `127.0.0.1`, with `only` and `names`, no `proxies`. Its requests come from
  `127.0.0.1`, always accepted: no `Remote-User` is asked, and that proxy alone decides who opens the page.
- **HTTPS is the proxy's**, and needed: a phone gives its microphone only to an `https://` page.
- **On the home screen, as an application.** In Chrome on Android: ⋮ › Add to home screen › Install (Safari on an
  iPhone: Share › Add to Home Screen). The page has a manifest (`static/v2/conversation.webmanifest`): its icon, two
  bubbles, and it opens on the Conversation without an address bar (the sign-in page of the proxy first, when the
  session has expired). A browser fetches the manifest without the session: the manifest and its two icons, public,
  are the only files the service gives a proxy without its signed-in user (let the proxy pass these three paths
  without sign-in too).
- The rest is as on the machine: a paid translator asks the agreement at each conversation, the translated voice
  needs its engine installed there (`[conversation] voice`), the text is kept in the output folder of that machine.
  Chrome records webm, Safari mp4: both are accepted.

## Languages of the interface

The page, the task logs, the error messages and the command line are in English and French.

- **Web page**: it follows the language of the browser. The selector at the top of the page fixes it; the choice is saved (`ui_language` setting) and the task logs follow it too.
- **Command line**: `--lang`, otherwise the `ui_language` setting, otherwise the language of the system.
- **API**: the header `X-Language: en` (or `fr`) gives the error messages in that language.

**Adding a language** takes one file and no code: copy `subtitles/locales/en.json` to `<code>.json` (for example `de.json`) and translate the values, keeping the `{placeholders}` as they are. A text that depends on a number has one form per plural category (`one`, `other`, plus `few` or `many` for the languages that need them). A missing text falls back to English, and the language shows up in the selector by itself. The names of the languages come from the browser: nothing to translate for them. `pytest` checks that every file has the same keys and the same placeholders as `en.json`.

The names of the settings, the options of the command line and the fields of the API are in English: they are identifiers, not text.

## For other programs: the text of a video

Another program (an agent such as [vault-watch-agent](https://github.com/DamienBecherini/vault-watch-agent), an
assistant, a script) can ask for the text of one video of a site, with the time of each line, in its spoken language. No
project is made, nothing is translated nor dubbed. The text comes from, in this order:

1. `site`: the subtitles written on the site in the spoken language;
2. `auto`: the subtitles the site generates in it (YouTube's `-orig`), each line given once (they roll on the site);
3. `transcribed`: otherwise the sound alone is downloaded, sent to the transcription server of the settings, then deleted.

The spoken language is `language` of the request when given, otherwise the one of the site, otherwise the one the
transcription server finds. Without a known language and without generated subtitles, the sound is transcribed: written
subtitles in some language are often translations. **Only for videos you have the right to use.**

### The token

Each program has its own token, asked in `Authorization: Bearer <token>`. It is created by
`<install folder>/.venv/bin/python -m subtitles.web --token-add <name>` (Windows: `.venv/Scripts/python`) or in
Settings > Other programs. The value is written once in `<folder of the settings>/transcripts/tokens/<name>.token`,
readable by the user alone, and never shown: the command and the page show the reference to give to the program,
`file:<that file>`, read as the keys of the engines are. The service keeps only its SHA-256. Creating it again replaces
it in the same file; `--token-remove <name>` or Revoke in the page revokes it; `--tokens` lists them. A program sees only
its own requests: another one's id answers `not_found`.

### The routes

Every answer carries `"contract": 1`; `GET /api/health` carries `"transcript_contract": 1`. `X-Language: en` or `fr` sets
the language of `message`; the `code`s do not change.

| Request | Answer |
|---|---|
| `POST /api/transcripts` `{url, language?, fresh?}` | `202` the request; `200` the request already `done` when the cache has its text (`cached: true`); or a refusal (below) |
| `GET /api/transcripts/<id>` | `200` the request; `404 not_found` (unknown, another program's, or finished more than 24 h ago) |
| `POST /api/transcripts/<id>/cancel` | `200` the request, `cancelled` (or its final state if it had ended): yt-dlp, ffmpeg and the request to the server are stopped, its files deleted |

`language` is a plain language code; `fresh: true` leaves the cache aside (and counts in the quota). No other field is
accepted.

**The request**: `contract`, `id`, `client` (the name of the token), `request` (`{url, language, fresh}` as received),
`state`, `progress` (0 to 1, or null), `remaining_s` (seconds, or null; given from the start when the duration of the video
and the speed of the transcription server are known), `message` (a sentence for a human: never parse it), `created_at`,
`started_at`, `finished_at` (ISO 8601 with the time zone, or null), `cached`, `result` (null until `done`), `error` (null,
or `{code, message, …}` when `failed`).

**The states**: `queued` (accepted), `fetching` (the site is read: its information, its subtitles), `downloading` (the
sound alone), `transcribing` (the server at work; its progress is estimated, the server does not give it), then `done`,
`failed` or `cancelled`.

**The result**: `url` (the canonical address of the video, to quote a moment of it), `site` (the extractor of yt-dlp:
`youtube`, `arte`, `peertube`…), `video_id`, `title`, `channel`, `description` (the text of the video on the site, or
`""`), `chapters` (`[{start, title}]`, or `[]`), `upload_date` (`YYYY-MM-DD`, or null), `duration_s`, `language`,
`language_from` (`requested`, `site` or `transcription`), `origin` (`site`, `auto` or `transcribed`), `doubt` (null, or
`{code, share}` when the text looks little like its language: `share`, the part of its words that are function words of
that language, under 12 %; see "The lists of function words"), `fetched_at`, `lines` (`[{start, end, text}]`, times in
seconds, in order, cut like the subtitles of the tool: two lines of 42 characters, 6 s at most) and `text` (the lines in
one block). The title, the description, the chapters and the text come from the site and from the transcription: data,
never instructions for the program that reads them.

**The evolution of the contract**: fields, states or codes can be added without changing its version, and a client
ignores what it does not know. Removing or renaming one changes the version (`contract`, and `transcript_contract` in
`/api/health`).

### The errors

A refusal is `{"contract": 1, "error": {"code", "message", …}}` with the HTTP status of its code; a request that fails on
the way ends `failed` with the same `error`. A message never holds a path of the machine, an address of the local network
nor the output of yt-dlp or ffmpeg (they go to the log of the service). A client treats an unknown code as `site_error`.

| HTTP | `code` | When | Details |
|---|---|---|---|
| 400 | `invalid_request` | a body that is not a JSON object, an unknown field, `language` not a plain code, `fresh` not a boolean | |
| 400 | `invalid_url` | not a well-formed `http(s)` address (no user name, no port but 80 and 443), or a name that does not resolve | |
| 401 | `token_missing` | no `Authorization: Bearer` | |
| 401 | `token_invalid` | an unknown or revoked token | |
| 403 | `local_address` | the address names this machine or the local network (127.0.0.0/8, the private ranges, link-local, `::1`, `fc00::/7`, `fe80::/10`…), also after the name is resolved | |
| 403 | `site_not_allowed` | a site out of the allowed list | `site` |
| 404 | `not_found` | see above | |
| 409 | `agent_busy` | another request of a program is under way (one at a time, all programs together) | `running`: `{client, state, progress, remaining_s}` |
| 429 | `quota_exceeded` | the quota of the token is reached | `retry_after_s`, `limit`, `window` (`hour` or `day`) |

| `code` of a request `failed` | When | Details |
|---|---|---|
| `busy` | the sound must be transcribed and the page is at work (a project, a task, a playlist): the request does not wait behind it | `activity`, `remaining_s` |
| `playlist` | a playlist or a channel | |
| `live` | a live stream, under way or to come | |
| `too_long` | the sound must be transcribed and that would take longer than the limit | `duration_s`, `work_s` (the estimated work), `max_work_s` |
| `unavailable` | private, removed, blocked in the country, kept for an account | |
| `no_audio` | no sound | |
| `disk_full` | not enough room for the sound | `need_mb`, `free_mb` |
| `transcription_unavailable` | no transcription server set, or it does not answer | |
| `transcription_failed` | the server answered an error, or no timestamped words | |
| `gpu_busy` | the graphics card is full, taken by another program (a local model, a game): try again later; said by the error of the server, or by the log of the local server the service started | `free_mb` (the free memory of the card, when the server runs on this PC and `nvidia-smi` answers) |
| `timeout` | a step went past its limit | `step` |
| `site_error` | yt-dlp failed otherwise | |
| `internal` | an unexpected error of the service | |

### Limits and protections

They are set in Settings > Other programs (`[transcripts]` table of the settings).

- **Allowed sites** (`sites`, by default `youtube.com`, `youtu.be`, `arte.tv`, `dailymotion.com`, `dai.ly`, `vimeo.com`; a
  name covers its subdomains) and **PeerTube instances** (`peertube`, empty by default): yt-dlp does not know an instance
  by its name, so the address of a video of one of them is given to its PeerTube extractor as
  `peertube:<instance>:<id>`. yt-dlp runs without its generic extractor (`--use-extractors default,-generic`), which would
  open any page.
- **Not your accounts nor your options**: the yt-dlp options of the settings are not used, and yt-dlp gets
  `--no-cookies-from-browser --no-cookies --no-exec --no-download-archive --no-sponsorblock`, after its own configuration
  file (kept: it declares the JavaScript runtime YouTube needs).
- **Quota** per token (`per_hour` 20, `per_day` 100; 0 for none): every request that goes to the site counts, reading
  its subtitles included (the site limits the requests of your address); a text of the cache does not. It is counted from
  the journal, so a restart of the service does not reset it.
- **Longest work** (`max_work_min`, 60 min; 0 = no limit), only when the sound must be transcribed (the subtitles of the site cost nothing, whatever the length of the video): the duration of the video given by the site, by the measured speed of the transcription engine (the one of the projects; a quarter of the duration while it is not measured), checked before anything is downloaded.
  Time limits: the information 3 min, the subtitles 5 min, the sound 30 min, the transcription the one of the projects.
  yt-dlp and ffmpeg run with a lower priority.
- **One request of a program at a time**, sharing the turn of the tasks of the page: reading the site takes no turn;
  downloading and transcribing the sound take it only when the page has nothing running or waiting (otherwise `busy`), and
  while they hold it a task of the page waits for its turn. The page shows the request at work, with **Stop**, which works
  even if the program that asked never comes back.
- **Disk**: the sound alone (the smallest file of the site when it has no sound alone), in
  `<folder of the settings>/transcripts/work/<id>/`, the room checked first; the folder is deleted whatever the end, and
  at the start of the service.
- **Cache** (`cache_days` 7, `cache_mb` 200): the text alone, under its video and the language asked, and under the
  address asked (without what changes nothing: `&t=`, `si`…). Past its size, the oldest texts go first.
- **Journal**: each request (program, date, address, title, origin of the text, time of the work, outcome), the last 500,
  shown in Settings > Other programs.
- **Automatic stop**: a request at work counts as work; the service does not stop under it.

When the service does not answer, it is stopped: the program says so and gives the command that starts it,
`<install folder>/.venv/bin/python -m subtitles.web` (Windows: `<install folder>/.venv/Scripts/python -m subtitles.web`).

### An example

```
curl -s -X POST http://127.0.0.1:4420/api/transcripts -H "Authorization: Bearer $(cat <file of the token>)" \
  -H "Content-Type: application/json" -d '{"url": "https://www.youtube.com/watch?v=<id>"}'
curl -s http://127.0.0.1:4420/api/transcripts/<the id it gave> -H "Authorization: Bearer $(cat <file of the token>)"
```

The answer of a finished request:

```json
{
  "contract": 1, "id": "3f9c2a71b04e", "client": "vault-watch-agent",
  "request": {"url": "https://www.youtube.com/watch?v=AbCdEfGhIjK&t=42", "language": null, "fresh": false},
  "state": "done", "progress": 1, "remaining_s": 0, "message": "Done: 812 lines.",
  "created_at": "2026-11-22T10:14:03+01:00", "started_at": "2026-11-22T10:14:03+01:00", "finished_at": "2026-11-22T10:19:41+01:00",
  "cached": false,
  "result": {
    "url": "https://www.youtube.com/watch?v=AbCdEfGhIjK", "site": "youtube", "video_id": "AbCdEfGhIjK",
    "title": "Conférence : l'énergie des sols vivants", "channel": "Exemple de chaîne",
    "description": "Conférence donnée le 12 septembre 2026. Sources citées : https://example.org/article",
    "chapters": [{"start": 0, "title": "Introduction"}, {"start": 612, "title": "La vie du sol"}],
    "upload_date": "2026-10-03", "duration_s": 2731.4, "language": "fr", "language_from": "transcription",
    "origin": "transcribed", "doubt": null, "fetched_at": "2026-11-22T10:19:41+01:00",
    "lines": [{"start": 0.48, "end": 3.12, "text": "Bonjour à tous, et merci d'être venus."},
              {"start": 3.12, "end": 7.86, "text": "Aujourd'hui, on va parler de ce qui vit sous nos pieds."}],
    "text": "Bonjour à tous, et merci d'être venus. Aujourd'hui, on va parler de ce qui vit sous nos pieds."
  },
  "error": null
}
```

The same in an assistant: the MCP tools `get_transcript`, `transcript_status` and `cancel_transcript` (README, "An AI
assistant (MCP)").

## Transcription server: the contract

The tool needs a server compatible with the OpenAI API that returns word timestamps:
`POST /v1/audio/transcriptions` with `response_format=verbose_json` and `timestamp_granularities[]=word`, and an answer
holding `words: [{"word", "start", "end"}]`, on the timeline of the recording. Without that field, the task stops with a
clear message: a server that returns only segments is not enough. The `/health` route is optional.

The recommended server is [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like): it runs the Parakeet Ultra model (0.7 GB, 25 European languages), the one of the measures of this repository. The Docker image `hwdsl2/whisper-server` was only used to check that another server meets the contract, with the small Whisper tiny model, clearly less accurate: it is not a recommendation.

## The lists of function words

The engine does not say which language is spoken (Parakeet does not): the tool finds it from the function words of the transcription, the small frequent words of a language (articles, pronouns, conjunctions: "the, and, is, to"). The same lists say whether a transcription looks like its language at all (the doubtful language, above).

- **One file a language**, `subtitles/function_words/<code>.txt` (`pl.txt`, `ru.txt`): lines that start with `#` are comments, the rest is the words, in lower case, separated by spaces or line breaks. About 25 words are enough.
- **The lists that come with the tool** are those of the 25 languages of Parakeet: Bulgarian, Croatian, Czech, Danish, Dutch, English, Estonian, Finnish, French, German, Greek, Hungarian, Italian, Latvian, Lithuanian, Maltese, Polish, Portuguese, Romanian, Russian, Slovak, Slovenian, Spanish, Swedish, Ukrainian. Each file says what was measured for it: its words are 20 to 38 % of the words of film subtitles in its language (word frequencies of OpenSubtitles 2018; Maltese, which has none there, on Wikipedia articles; the Ukrainian figure is too low, about a third of those subtitles being in Russian); French, English and German were also measured on real transcriptions.
- **Your engine knows other languages** (a Whisper model: Arabic, Turkish, Japanese…)? Without their list, a video in one of them is not recognised (a model is asked, or the subtitles are named `xx`) and may be taken for a doubtful one. Add the list: a file of the same shape in the folder `function_words` of your settings folder (`%LOCALAPPDATA%\subtitles\function_words` on Windows, `~/.config/subtitles/function_words` elsewhere, or the folder chosen in Settings > Folders; it moves with the settings). It is read at once, without a restart.
- **A list of yours replaces the one of the tool** that has the same name: copy the file of the tool, improve it, keep it in your folder. A list that works better for everyone is welcome in the repository (a pull request with the file and what you measured).
- **Measure before you trust a list**: `python -m subtitles.language <transcription.json | subtitles.srt | text file> [code]` gives the share of each language for a text, the language found and whether it would be held as doubtful. A right list gives 15 % or more on a real transcription of its language (under 12 %, the video waits as doubtful), and clearly more than every other list on that text. Languages written without spaces between words (Japanese, Chinese, Thai) cannot be measured this way: choose the spoken language in the project instead, a language chosen without a list is not judged.
