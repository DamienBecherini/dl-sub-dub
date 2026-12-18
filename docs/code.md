<div align="center">

# dl-sub-dub: how the code fits together

**A reading guide for developers: the modules, the project and its steps, how the work is scheduled, how it stops
and resumes, and why it is built this way.**

**English** · [Français](code.fr.md) · [README](../README.md) · [Reference](reference.md)

</div>

---

More than 18,000 lines of Python in [`subtitles/`](../subtitles/), no dependency outside the standard library for the
service itself (the Claude SDK and the dubbing environment are optional), a page of more than 5,000 lines of JavaScript
with no build step, and more than 800 tests that run without a transcription server, a model or a network, with a ruff lint, on every push
and pull request ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)).

> The flow works in four steps (Select → Download → Subtitles → Dubbing), on the page as on the command line
> (`--stages`). The old page of batches and single videos was removed at the end of that redesign, and its
> vocabulary with it: the code, the API (`/api/projects`) and the texts know projects only. What is left of the word:
> an old batch file (`subtitles.batch.json`), still read as a project.

## The work, from the user's side

```mermaid
flowchart LR
  select["1. Select<br/><i>addresses, files, folders</i>"] --> dl["2. Download<br/><i>yt-dlp</i>"]
  dl --> sub["3. Subtitles<br/><i>transcription, names, translation</i>"]
  sub --> dub["4. Dubbing<br/><i>voice, then MKV</i>"]
  select -.->|a file needs no download| sub
```

A **project** gathers what the user selected: an ordered list of **items** (an address to download, or a video
file), its steps (those ticked for at least one item, `rules.ticked_steps`, kept so by
`ProjectRun.follow_ticks` after every change of the ticks), and its settings. Each item knows where it stands in each step. A single
video sent to `POST /api/tasks` (a script) or to the command line without `--stages` is still a lone task (see
[Tasks](#tasks-the-unit-of-work)); on the page, one video already makes a project.

## Modules and their dependencies

```mermaid
flowchart TB
  subgraph entry["Entry points"]
    cli["__main__.py, folder_cli.py, project_cli.py<br/><i>command line</i>"]
    server["web/server.py, routes/<br/><i>HTTP + page</i>"]
  end
  subgraph work["Scheduling (web/)"]
    manager["manager.py<br/><i>queue + orchestrator</i>"]
    orch["orchestrator.py<br/><i>commands of a project</i>"]
    sched["scheduler.py<br/><i>what starts when</i>"]
    fetching["fetching.py<br/><i>downloads, sites</i>"]
    runs["runs.py<br/><i>a project being run</i>"]
    downloads["downloads.py<br/><i>one download</i>"]
    tasks["tasks.py<br/><i>queue of tasks</i>"]
  end
  subgraph project["Project model (project/)"]
    model["model.py<br/><i>Project, Item, Stage</i>"]
    settings["settings.py<br/><i>ChainMap layers</i>"]
    stages["stages.py<br/><i>one strategy per step</i>"]
    rules["rules.py<br/><i>what can be done now</i>"]
    store["store.py<br/><i>project file</i>"]
  end
  subgraph chain["The chain of one video"]
    pipeline["pipeline.py<br/><i>prepare, translate, dub</i>"]
    source["source.py<br/><i>yt-dlp, ffmpeg</i>"]
    transcription["transcription.py"]
    segmentation["segmentation.py"]
    review["review.py, corrections.py, glossary.py"]
    translation["translation.py"]
    dubbing["dubbing.py, muxing.py"]
  end
  cli --> manager
  server --> manager
  manager --> orch --> sched --> runs --> project
  sched --> fetching --> downloads --> source
  sched --> tasks --> pipeline
  pipeline --> source & transcription & segmentation & review & translation & dubbing
```

Read from the bottom: **the chain** turns one video into subtitles and a dubbed track, knowing nothing of projects.
**The project model** is plain data, the state machine of each step and the rules that say what can be done now.
**Scheduling** decides what runs when and
keeps the project file up to date. The **entry points** only translate a command or an HTTP request into calls to
the manager.

| Module | Role |
|---|---|
| `pipeline.py` | The chain of one video: `prepare` (source, audio, transcription, original subtitles), `translate_and_copy`, `dub_and_mux`. Each step reuses what is already on the disk. |
| `source.py` | yt-dlp (also through WSL) and ffmpeg: information, the name of the file (the title cut to what a disk accepts, `name_template`), download that can be cancelled at once or paused, audio extraction. |
| `tracks.py` | What a site offers for a video (summary of `yt-dlp -J`: heights, audio tracks original, dubbed or dubbed by AI, subtitles), the tracks chosen for its download, and those added afterwards without downloading it again. The language code of a track comes from the site and names a file: only a plain code is accepted (`is_language`). |
| `transcription.py`, `local_transcription.py` | Client of the transcription server (words with timestamps); a local server started on demand. |
| `segmentation.py`, `formats.py` | Words → readable subtitles; SRT and WebVTT; the plain text of a sound (its subtitles without the times). |
| `review.py`, `glossary.py` | AI review of proper names, validated by the user, shared by the project; which review a project asks for (`review.mode`) and which model reviews (`review.engine`: any translator). |
| `corrections.py` | Full AI review of a video: every subtitle read in order, the lines to fix proposed (`review`), decided (`decide`) and applied to the words of the transcription in memory before the segmentation (`apply`); `corrections.json` in the working folder. The sure ones accepted without a question when the project asks for it (`accept_sure`, as `review.accept_sure` for the names), listed (`applied_alone`) and taken back (`take_back`). |
| `translation.py`, `estimation.py` | Translation in numbered chunks (local model, Claude API, Claude Code of the machine on the user's subscription, OpenAI-compatible), and a JSON answer of a given shape from any of them (`complete(schema=…)`, `parse_json`); cost of a translation and of an AI review before spending. |
| `dubbing.py`, `dubbing_worker.py`, `dubbing_voices.py`, `muxing.py` | Dubbing in a separate Python environment; the voice that dubs is behind a port (`dubbing_voices.py`: OmniVoice, or Pocket TTS on the processor, which says faster a sentence too long for its time), cloned only when the job says so (`clone`: the setting of the project, or of the video, carried by `pipeline.Request`), neutral otherwise (a short sentence's voice reference completed only with lines of the same voice, `reference_lines`, recognized from speaker vectors of at least 0.5 s of voice, `speaker_bounds`); multi-track MKV, the cover attached. The voice separated from the background (demucs) is made once per video, in `dubbing/separation`, and shared by the dubbed languages; it goes once every voice asked is made (`dubbing.clear_temporary`). Each sentence is written as soon as it is made (`dubbing/sentences-<language>`): a stopped dubbing takes them again (see [Stopping, at once](#stopping-at-once)). |
| `project/` | The project model and the state machine of its steps, its settings, its steps, the rules of what can be done now, its file, and what a choice of the user does (`choices.py`: steps ticked with what they need, how far the work goes, settings written as the work expects them; no disk, no service). |
| `web/tasks.py` | The queue: one task at a time, except parallel translations through an API. |
| `web/orchestrator.py` | The commands of a project (create, load, add, tick, settings, start, stop, translate, continue, goal…): each checks it is possible now, changes the project and wakes the work. |
| `web/scheduler.py` | What starts when: the next tasks of each running project, one step of one video (the buttons of a line, the chains of its ▾), what the end of a task does to its video (the events of the queue). The orchestrator is built on it. |
| `web/fetching.py`, `web/downloads.py` | What is fetched from the sites, beside the queue: the downloads (two at a time), what a site offers, tracks added; one download. |
| `web/runs.py` | A project being run: the project plus what lives only while the service runs (state, phase, graphics card, the signal of its changes). |
| `web/observed.py`, `web/card.py`, `web/last_project.py` | What the disk shows done, and what a file says of itself; the graphics card of a project; the last project offered at the next start. |
| `web/server.py`, `web/router.py` | The checks of each request and its answer; the routing (`@route`, `Request`). Standard library `http.server`. |
| `web/remote.py` | The Conversation tab alone, for another device (a phone, through a proxy: docs/phone.md): the `[web]` settings `listen`, `only`, `names` and `proxies` checked at start (`access`), then asked by `server.py` at each request: which address may connect and with which signed-in user (`client_refused`), under which names (`host_ok`, `origin_ok`), for which routes (`allowed_path`). By default, this machine only and everything. |
| `docker/` (root of the repository) | The same Conversation tab alone in a container: a Dockerfile and two compose files, beside Tailscale or behind a proxy of one's own. No code of the service. |
| `web/routes/` | The routes, one file per family of addresses: `pages.py`, `projects.py`, `videos.py` (a lone video, folders, addresses, files dropped), `system.py` (graphics card, cleaning, yt-dlp, dialog boxes, test of an engine); `conversation.py`, `live.py`, `table.py`, `setup.py` and `transcripts.py`: see their rows. |
| `web/service.py`, `web/desktop.py` | What the routes share (`manager`, the playlist download, the folder inventory, health); the dialog boxes and the opening of a file on the machine. |
| `app.py`, `icons/` | The application: the page in a window (pywebview), the service started without a console and stopped when the window closes and its work is done, one window at a time, the shortcut (Windows Start menu, Linux menu entry); the size and place of a window kept (also the subtitles', overlay.py). |
| `transcripts/` | The text of a video for other programs (contract in the [reference](reference.md#for-other-programs-the-text-of-a-video)): the stable codes of the contract (`errors.py`), the addresses accepted (`addresses.py`: allowed sites, PeerTube rewritten, names resolved and refused when not public), one named token per client (`tokens.py`: the value in a file, the SHA-256 kept), the cache, the journal and the quota counted from it (`store.py`), the subtitles of a site read and given once (`lines.py`), yt-dlp without the user's accounts nor options (`site.py`). No service: tested alone. |
| `voices.py` | The voice engines (Settings › Engines › Voice): the list, who does what (the dubbing, the Conversation and its fallback), drawn from the `[dubbing]` table until the list is saved, then that table filled from the engine of the dubbing (at each load of the settings). Also which engines take the graphics card (`on_card`) and the voices of each tab, in order (`of_tab`): the rule is written once, for the Conversation, the table, the measure and the sharing of the card. |
| `hub_access.py`, `hub_probe.py`, `web/static/v2/cloning.js` | What the cloning of a voice waits for on Hugging Face, for an engine whose model has conditions to accept (`hub_access.GATED`: Pocket TTS). `hub_probe.py` is run with the Python of the engine (behind WSL too) and says `ready`, `signed_out`, `terms` or `offline`; asked once for each environment, then on demand (`GET /api/voices/cloning`). A token typed on the page goes to that program by its standard input (`POST /api/voices/cloning/token`) and is kept by `huggingface_hub` there, never by dl-sub-dub. `cloning.js` shows the same block wherever a cloning is asked for, and keeps the answer in the store so that the line of a video says the voice it will really have. |
| `voice.py`, `voice_worker.py` | The translated voice of a conversation: `voice_worker.py` started in the environment of each voice engine of the Conversation (the first, then its fallback, `voices.chain`; the engines of one environment share one program) and kept for the whole conversation (OmniVoice on the card, Pocket TTS on the processor, alone or when the first cannot), one sentence at a time, each voice's print kept. |
| `web/conversation.py`, `web/routes/conversation.py`, `web/static/v2/conversation.js`, `modes.js` | The Conversation tab: one conversation at a time, each turn (the sound recorded by the page) converted, transcribed, translated with the turns before, written into its .txt; it ends by itself after `[conversation] idle_end_min` without a turn, or when its page is closed; its kept text is then handed to a command (`hand_to`), and the temporary folder of its translated voice is removed two minutes after the end (`WORK_KEPT_S`); its routes; its page, and the tabs of the page (Videos and files, Conversation, Video calls and listening). |
| `live_audio.py`, `live_translation.py`, `web/live.py`, `web/live_voice.py`, `web/routes/live.py`, `web/static/v2/live.js`, `web/live_window.py`, `overlay.py`, `web/static/v2/live-subtitles*`, `web/static/v2/settings-live.js`, `live_mic.py`, `live_duck.py`, `process_loopback.py` | The Video calls and listening tab: the sound of a microphone and of an output of the computer (SoundCard, optional), the others' sound taken out of the microphone (the echo cancellation of WebRTC, pywebrtc-audio, optional), cut into sentences at the silences; the translation of each sentence, with Claude Code a `claude` kept open per direction and its relief; one listening at a time, each source transcribed then translated in order, its .txt; the translated voices (`web/live_voice.py`): yours said with your voice cloned into the virtual cable, made the default microphone of Windows meanwhile (`live_mic.py`); theirs said into your headset while the video call is lowered (`live_duck.py`, Windows) and left out of what is listened to (`process_loopback.py`: the sound of the computer without this program's, Windows); its routes and events; its page, and its subtitles in a small window kept on top: the view (live-subtitles-view.js: the page of its own, the picture-in-picture window drawn by live.js, the preview of the Settings), its settings and the window program the service starts (web/live_window.py; overlay.py: drawn by Qt, no frame, seen through; its Animator says what each sentence shows at a time). A trial listening (the service started with `DL_SUB_DUB_LIVE_RECORD=<folder>`, the page says it) keeps there the sound of each source as received, its blocks (level, noise, threshold) and what became of each sentence, to check the cutting against what was really said. |
| `web/table.py`, `table_cut.py`, `table_people.py`, `table_translation.py`, `web/table_speakers.py`, `speakers_worker.py`, `web/routes/table.py`, `web/static/v2/table.js` | The Around the table tab: the microphone listened to without a break, one table at a time (`web/table.py`, which makes everything ready at the start and stops it at the end). Who speaks when comes from `speakers_worker.py`, a program in an environment of its own (torch, transformers) that `web/table_speakers.py` feeds with the sound and reads back; `table_cut.py` cuts the sound into bubbles where the voice changes (`TurnCutter`), or at the silences without that model (`SilenceCutter`); `table_people.py` makes a print of each stretch of voice (ONNX, in the service itself), groups the prints into people again at each sentence, takes the names the user gives, and keeps the prints of the people named for 7 days when asked (`KnownVoices`); `table_translation.py` translates each sentence with the ones before, read as it is written when the translator can (`stream`). The page gets only the bubbles that changed (Server-Sent Events). The cutters and the grouping are pure, tested without a device. |
| `web/transcript_jobs.py`, `web/routes/transcripts.py`, `web/static/v2/agents.js` | The requests of other programs: their states, their work in a thread of their own, the turn they share with the queue (`TaskQueue.hold`, `release`), their stop; their routes (token, contract) and those of the page (`/api/agents`), drawn by `agents.js`: the band while a request works, and Settings › Other programs. |
| `mcp_server.py` | MCP server (stdio, JSON-RPC by hand, standard library): tools over the API for an AI assistant (`TOOLS`, `project_brief`), among them its own review of a video (`get_subtitles`, `propose_corrections`: `corrections.propose`, the same guards as a model's answer). |
| `programs.py` | Where a program is (ffmpeg, yt-dlp, nvidia-smi…): in the `PATH`, never in the current folder, which Windows would look in first. Every module asks it instead of `shutil.which` (a test holds them to it). |
| `cancellation.py` | The cancellation: a token that is asked (`cancelled()`, between two pieces of work) and that what waits for a program or a connection listens to (yt-dlp, the dubbing program, the transcription request), told the moment Stop is asked. |
| `config.py`, `i18n.py`, `states.py`, `steps.py` | Settings in layers, messages in English and French, states as `StrEnum`, steps found done on the disk. |
| `media.py`, `folder.py` | What a video or audio file holds (ffprobe: picture, audio tracks with their rate, subtitle tracks, the address it came from) and its thumbnail; the videos and sounds of a folder. |
| `gpu.py` | The graphics card shared by a local translation model and the dubbing: together or one at a time, and the check that measures it. |
| `space.py`, `cleanup.py` | Free space checked before a download or an MKV; the working folder cleaned. |
| `ytdlp.py` | The age of yt-dlp and its update on request. |
| `language.py`, `function_words/` | Language codes and names; the language of a transcription found from its function words (one list a language, a file each; the user's own in the folder `function_words` of the settings folder), whether a transcription looks like its language at all (`doubt`), the question asked to a model, and `python -m subtitles.language` to measure a text against the lists. |
| `data_location.py` | The folder of the user's data (settings, history, speeds, last project, lists of function words) moved to a place of their choice: copied, checked, then deleted; `location.json` names it. |
| `web/dlprogress.py`, `web/playlist.py`, `web/idle.py` | The lines of yt-dlp turned into progress; a whole playlist downloaded; the stop after an hour without activity, or once the window of the application closes (`leave`). |
| `web/__main__.py`, `web/single.py` | `python -m subtitles.web` (port, `--open`, `--idle`, the tokens of the other programs: `--token-add`, `--token-remove`, `--tokens`); one service at a time on a folder of data: `service.lock`, a second service refuses to start and names the first. |
| `web/timing.py` | The time left of a piece of work: the speed observed for each pass (preparation, translation, dubbing), remembered from one session to the next (`speeds.json`), otherwise the one of the configuration. |

## The project model

```mermaid
classDiagram
  class Project {
    folder
    title
    stages: list~Stage~
    settings: dict
    status
    ran
    items: list~Item~
  }
  class Item {
    id
    source: address or file
    video: file once known
    selected
    overrides: dict
    facts: dict
  }
  class StageStatus {
    state: StageState
    selected
    task
    error
    started, finished
  }
  Project "1" *-- "many" Item
  Item "1" *-- "3" StageStatus : download, subtitles, dubbing
```

[`project/model.py`](../subtitles/project/model.py) holds only dataclasses and enums, written to JSON and read back
without loss. Three kinds of data are kept apart on purpose:

- **choices** of the user: `Project.settings` for the whole project, `Item.overrides` for one video;
- **states** of the work: one `StageStatus` per step and per item (`todo`, `running`, `paused`, `done`, `error`,
  `cancelled`, `skipped`);
- **facts** learnt about a video (duration, number of subtitles, detected language, steps found done on the disk):
  never a choice, always recomputable.

Keeping them apart means a fact refreshed from the disk never overwrites a choice, and a resume can reset the states
without losing either.

**Ticks per step.** Each step of each item has its own tick (`StageStatus.selected`): four videos can be ticked for
the download and two of them for the subtitles. `Item.selected` is the box of the video on its line: ticking or
unticking it sets every step (`Item.tick(None, on)`), and it stays ticked as long as one step is, so the page
shows it half ticked when only some steps are. A step runs for an item only if the item is ticked for it
(`Item.ticked`).

### A step is a state machine

```mermaid
stateDiagram-v2
  [*] --> todo
  todo --> running : start
  running --> paused : wait
  paused --> running : start
  running --> done : finish
  running --> error : fail
  running --> cancelled : cancel
  paused --> cancelled : cancel
  running --> todo : put_back
  error --> running : start
  cancelled --> running : start
  done --> running : start
  error --> todo : reset
  cancelled --> todo : reset
  done --> todo : reset
  todo --> done : found_done
  todo --> skipped : drop
```

The state of a step is never written directly. It changes through `Item.apply(stage, event)`, and one table,
`TRANSITIONS` in [`project/model.py`](../subtitles/project/model.py), says what each event gives in each state (the
diagram shows the main ones). Whoever reports something (the task queue, a download, the reading of the disk, a
button of the page) says **what happened**, not which state to write.

| Event | What happened | Gives |
|---|---|---|
| `start` | The work begins: Run, Retry, Translate after the pause, a step done made again | `running` |
| `wait` | Subtitles: the video is transcribed and waits for the go-ahead of its translation | `paused` |
| `finish` | The work ended well | `done` |
| `fail` | It failed, or could not start | `error` |
| `cancel` | Cancel | `cancelled` |
| `put_back` | Stop, or a task that ended before reaching the step | `todo` |
| `reset` | To do again: Retry later, a setting changed (a language added) | `todo` |
| `reopen` | The project is read back from its file: nothing runs any more | `todo` (what is done stays done) |
| `found_done` | The disk shows it done (work of a previous project, of the command line) | `done` |
| `drop` | It does not apply: a video file needs no download | `skipped` |

An event that means nothing in the current state changes nothing, and `apply` returns `False`. That settles the late
arrivals, which cannot be avoided when the queue, the downloads and the page each act on their own:

- Stop, then Cancel while the task is still stopping: when the task gives up, it says "put back" (`put_back`), which
  means nothing for a cancelled step. The step stays cancelled.
- A task that fails after its step was cancelled: `fail` is ignored, the cancellation is not replaced by an error.
- A step at work is never "found done" nor reset from outside: only its task or its download says how it ends.
- A step that does not apply never starts (`start` does not exist from `skipped`).

The times follow (`started` when it starts, `finished` when it is settled), and the task that held the step is
forgotten when the step goes back to do.

*Why events, rather than a table "from this state to that state"?* Because two events can ask for the same state
with different meanings: `reset` (Retry) and `put_back` (Stop) both give `todo`, but only the first means something
after a cancellation. States alone cannot tell the two cases apart. *Why ignore an event instead of raising an
error?* The events come from different threads and their order is not guaranteed: a late event is an ordinary case,
not a fault. A real programming fault shows in the tests, which check what `apply` returns
(`tests/test_project_model.py`).

### Settings in layers

[`project/settings.py`](../subtitles/project/settings.py) resolves the settings of an item with
`collections.ChainMap(item.overrides, project.settings, defaults(config))`: a key is looked up in each layer in turn.
Nothing is copied, so changing a setting of the project is seen at once by every item that did not choose otherwise,
and `settings.override(item, key, None)` goes back to the project's value. *Why not copy the settings into each
item?* Because "this video in English, the others in the project's language" must stay true when the project's
language changes.

### The steps as strategies

[`project/stages.py`](../subtitles/project/stages.py) has one class per step with the same small interface:

- `applies(item)`: a video file needs no download;
- `needs(item)`: what it needs that is not there yet, in a word (`download`: the subtitles need the video;
  `subtitles`, `no_translation`: the dubbing speaks the translated subtitles); nothing when it can start
  (`can_start`);
- `resource`: what it occupies (network, transcription server, graphics card).

Whether a step is already done is read from the disk (`steps.observe`, called by `observed.observe`), which gives
the events `found_done` and `reset`. *Why a class per step rather than `if stage == …` branches?* Adding a step, or
changing what one of them needs, touches one class and its tests.

### The rules: what can be done now

[`project/rules.py`](../subtitles/project/rules.py) answers in one place the questions both the service (to decide)
and the page (to show) ask:

| Question | Function |
|---|---|
| What does this step lack to start? | `lacks`: the video (`download`), its subtitles (`subtitles`), a translation (`no_translation`), the dubbing set up (`dub_setup`), another language than the video's own (`nothing_to_dub`) |
| Would "Run" take this video for this step? | `left` (ticked and to do), `ready` (and it lacks nothing) |
| Which buttons on its line? | `actions`: `run`, `translate_left`, `translate`, `retry`, `cancel`, `play`… |
| Can this step be run alone, now? | `can_run` |
| Which steps does "Run" run, and what is left? | `run_steps`, `project_view` |
| Are the languages locked? | `locked`: a video is being subtitled or dubbed |
| Which language is spoken, which languages will it be dubbed in? | `spoken`, `dub_targets` |

The service decides with these functions: `run_item` refuses what `can_run` refuses, `_join` takes what `left` says,
a change of languages is refused when `locked` says so. Then it sends their result with the project (`item_view` and
`project_view`, in the summary: `items[].stages[step].actions`, `.lacks`, `.ready`… and `rules`). The page shows that
result. It chooses the words, the icons and the bubbles; it works nothing out again from the states.

What depends on the machine or on the run (is the dubbing set up, the settings resolved down to the configuration, is
the project cancelled) comes in a `Context`, built by `ProjectRun.context()`. The rules only read, and are tested
without a service (`tests/test_project_rules.py`).

*Why?* These rules were written twice: in Python to decide, in JavaScript to show. Each difference between the two
was a visible defect: a "Resume" button naming steps already done, languages that could be changed during the work
while the service refused the change, a notice counting as "addresses to download" videos that waited for something
else, the spoken language looked for in a different order on each side. A rule written once cannot contradict itself.

## Scheduling: the orchestrator

The scheduling is in three layers, by what each one owns. [`web/orchestrator.py`](../subtitles/web/orchestrator.py)
holds the commands of a project, what the page and the command line ask; it is built on
[`web/scheduler.py`](../subtitles/web/scheduler.py), which decides what starts and when and listens to the queue; the
scheduler hands what is fetched from the sites to [`web/fetching.py`](../subtitles/web/fetching.py), which has its own
threads and its own state (the downloads in progress, the sites being read, the tracks being added). What they read
of the disk is in [`web/observed.py`](../subtitles/web/observed.py), the graphics card in
[`web/card.py`](../subtitles/web/card.py), the last project in [`web/last_project.py`](../subtitles/web/last_project.py);
what a choice does, without the disk nor the service, in [`project/choices.py`](../subtitles/project/choices.py).

The scheduler keeps the projects at work (`ProjectRun`, in
[`web/runs.py`](../subtitles/web/runs.py): the project plus what only lives while the service runs: the state of the
run, the phase, the sharing of the graphics card `card`, the signal `changes`) and, at each turn
of the queue's loop (`tick`, every few seconds or when woken), starts what can start. The downloads and the reading
of the sites have a thread of their own (`Fetching`, every second or when a tick changes): that loop runs one
task at a time, so a video ticked for download during a transcription would otherwise wait for its end. "Run this
step" in a running project (`start(..., only=True)`, `_join`) adds the step's videos left to do to the work.

**Phases.** The subtitles of a project still go phase by phase, because the cost of every
translation must be shown before any of them starts:

```mermaid
stateDiagram-v2
  [*] --> Phase1 : start
  Phase1 : Phase 1, transcription of every video (and downloads at the same time)
  Phase1 --> Awaiting : a paid translation is waiting
  Awaiting : Awaiting translation, total estimate shown
  Awaiting --> Phase2 : Translate all
  Phase2 : Phase 2, translations (several at once through an API)
  Phase1 --> Phase3 : nothing to wait for, dubbing ticked
  Phase2 --> Phase3 : dubbing ticked
  Phase3 : Phase 3, dubbing, one video at a time
  Phase1 --> Done
  Phase2 --> Done
  Phase3 --> Done
  Done --> [*]
```

A video taken to the end on its own (**Continue**) skips the phases, and so does one step run for one video from
the buttons of its line (`run_item`: Run, Retry, the go-ahead when its translation waits, after the page showed what it starts and its cost; `cancel_item`), whatever the
state of the project. Its ▾ runs several steps of that video one after the other (`run_chain`: the first now, the
others kept in the video, `facts["then"]`, and started by `_follow` as each step ends; one the project started
already is waited for, an error or a cancellation ends the chain). "Run this step", from the list, runs that step alone (`ProjectRun.active`). Video by video (setting `order`, `ProjectRun.by_video`), phase 1
takes the first video with a step left, in the order of the list: its dubbing as soon as it is subtitled, otherwise its
subtitles (a video that waits for the user holds the next ones, `next_item`; its go-ahead resumes it at once,
`Orchestrator.translate`); the next translation takes the graphics card back (`_add_task`). Phase 1 does not end while addresses are still
being downloaded: their videos must be transcribed too.

**How many at once.** Each kind of work has its own limit, set by what it occupies:

| Work | At once | Why |
|---|---|---|
| Downloads | 2 (`downloads.MAX_AT_ONCE`) | The network; they run while other videos are transcribed. |
| Transcription | 1 | A transcription server handles one file at a time. |
| Translation, local model | 1 | One model on one graphics card. |
| Translation, API | up to the translator's `parallel` (5 for Claude) | Requests are independent; each runs in its own thread. |
| Dubbing | 1 | One graphics card. |

### Tasks: the unit of work

[`web/tasks.py`](../subtitles/web/tasks.py) runs **tasks**: one video, one pass of the chain. A task is a command
object: its options say what to do, `cancellation` is its cancellation token, its log and result stay with it,
and it is archived in the history when it ends. Nothing in its options is a command: what is done to it afterwards
has fields of its own (`stopped`: stopped rather than cancelled, its video goes back to do; `continued`: it goes
through several steps at once, its duration says nothing of the speed of one pass). *Why?* The options are written
in its log and taken again by a Retry: a "stopped" flag slipped among them was a command dressed as a setting, that
nothing named nor checked. The queue knows nothing of projects: it tells what happens to its tasks through
`QueueEvents` (Observer: `task_changed` at the end of a pass, `task_progressed` when a task starts, changes step or
moves forward), which the orchestrator implements to report the events to the steps of the item (`Item.apply`) and
rewrite the project file. A lone video (`POST /api/tasks`) is a task with nobody listening (`NoEvents`).

A task stops between the transcription and the translation (`paused`, `Task.waits` says for what), four times at
most and each only once (`TaskQueue._pauses_after_preparation`): when its transcription looks little like its
language (`language`, for the video of a project: `language.doubt` measures the share of the function words of that
language, kept in `Prepared.doubt`; the lists are files, `subtitles/function_words/<code>.txt` and the user's own in
`language.USER_LISTS`, read again when they change: `language.word_sets`; an engine that does not know the language spoken writes it by ear, and a review
or a translation of it would be lost, even free; `TaskQueue.language_opinion` asks a model which language it hears),
before an AI review by a paid model (`review`:
its estimate, `estimation.review`), when the review proposes names or lines to decide (`validation`, for the tasks
asked to wait for them: `check_names`, set for every video of a project; not when the project asked for the sure
fixes to be applied without a question, `review_auto`: `TaskQueue._fixes_alone` accepts the names and the lines the
model says sure, marked `auto`, never a removed line, leaves the others to decide, and the subtitles are cut again
in the same pass), before a paid translation
(`translation`, unless the task was already resumed: the estimate of the translation is shown at every pause).
`resume` starts its next pass, possibly with another translator, another model for the review, or none. A decision
that changes the subtitles (a name, a line: `TaskQueue._seen`) makes the next pass cut them again. In a project, a
video paused again after the go-ahead waits for the next one (`ProjectRun.held`), and the project goes back to
`awaiting_translation`. A video run on its own (the button of its line) in a project that does not run pauses the
same way without changing the state of the run: `rules.asks` (sent as `rules.go_ahead`) says the go-ahead is asked
then too, the page shows the same panel, and `Orchestrator.translate` resumes the videos that wait, the project
staying as it is. Two sets of the run keep apart what looks alike in a project that does not run: `agreed`, the
videos that had the go-ahead and wait for their turn to be translated (a project paused meanwhile asks nothing
more), and `finishing`, the videos at work when the project was paused "after the running videos" (it says
"paused" while they end, whereas a video run on its own makes it say "running": `rules.alone`).

### Downloads

A download is a command too ([`web/downloads.py`](../subtitles/web/downloads.py)): its own thread, a cancellation
event, a log, and a callback when it ends. The quality comes from the settings of the item (`max_height`), so one
video can be fetched in 480p and the rest in 1080p. So do its tracks (`audio`, `site_subtitles`): several audio tracks
by language (`--audio-multistreams`), and the subtitles of the site saved as `<name>.site.<language>.srt`, apart from
the ones this tool makes. What the site offers is read in the background for every address of an open project, two
at a time (`yt-dlp -J`, several seconds each), and kept as a short summary in `facts["site"]`. A track can be added
after the download (`add_tracks`): only that track is downloaded, then copied into the video by ffmpeg with its
language, without re-encoding.

The file is named `<number> - <title>` (`source.name_template`): the title is cut in bytes by the template of yt-dlp
(`%(title).180B`, less on Windows when the path of the folder is long), because a file name stops at 255 bytes and
yt-dlp shortens nothing by itself. The same folder and title always give the same name: that is how a video already
downloaded is found again.

### Stopping, at once

```mermaid
sequenceDiagram
  actor U as User
  participant O as Orchestrator
  participant J as DownloadJob / Task
  participant P as yt-dlp / server
  U->>O: Stop
  O->>O: project suspended (nothing new starts)
  O->>J: cancel(stopped)
  J->>P: kill yt-dlp, or close the connection
  P-->>J: ended
  J->>J: partial files kept (download)
  J-->>O: ended, cancelled
  O->>O: step back to todo, project file written
```

**Pause** lets the running videos finish; **Stop** interrupts them: yt-dlp is killed (with ffmpeg, also in WSL) and
its partial files kept (`facts["partial"]`: yt-dlp resumes from them at the next run; they are deleted if the line is
removed or the project cancelled), the transcription server sees the connection close, the translation stops between
two chunks, the dubbing program stops with what it started. The item goes back to `todo` and loses nothing it
finished: the transcription, the translations, the separated voice and the sentences already dubbed stay on the
disk, so the next run takes seconds to come back to where it was. **Cancel** does the same but leaves the steps
`cancelled`, and deletes the partial files of a download.

**A dubbing taken again sentence by sentence.** The dubbing program writes each sentence as soon as it is made, in
`dubbing/sentences-<language>`, under a name worked out from everything it is made from
(`dubbing_worker.sentence_key`: its text, its times, the language, the model, the number of steps, the reference
lines). On a resume, the sentences whose file exists are read back, the others generated; the log says how many are
taken again, and the time left counts only those to make. *Why a name drawn from the content, rather than the number
of the sentence?* A translation corrected in between changes the name of its sentence: it alone is made again, and
no stale sentence is taken by mistake. A file is written under another name then renamed, so that a sentence cut by
the stop is never taken for a whole one. The folder goes once the voice is made, or when it is asked again.

## The project file

[`project/store.py`](../subtitles/project/store.py) is the only code that reads and writes
`dl-sub-dub.project.json` (Repository): next to the videos, or in the output folder when the subtitles go there.

- **Rewritten whole at each change**, through a temporary file renamed over the old one: a crash leaves the previous
  version, never half a file.
- **Versioned** (`schema`): a file written by a newer version is refused with a clear message rather than misread.
  Schema 2 (November 2026): the steps of a project are the ones ticked for its items. A file of schema 1, where every
  item was ticked for every step and only `stages` said what Run ran, has its items unticked for the steps outside
  `stages` that have not started (`Project.untick_outside`), except the ones a ticked step needs.
- **Old batch files** (`subtitles.batch.json`) are read as projects (their videos become items whose download is
  skipped) and continued in a new project file next to them; the old file is left as it was.

A project reopened after a restart waits, suspended (**Resume** on the page reopens it without starting anything);
when it runs again, what was running or paused starts again, errors included: the work already on the disk makes it
fast.

## The web server and the page

[`web/server.py`](../subtitles/web/server.py) is built on the standard library's `http.server`: a small `@route`
decorator, a `Request` with JSON helpers, a check of the `Host` header on every request (against DNS rebinding) and of the `Origin` header on every change
(against another site writing to the API), and of `Sec-Fetch-Site` (a request the browser says another site made is
refused); the details are in [SECURITY.md](../SECURITY.md). *Why no
framework?* The service is installed by people who are not developers, sometimes by an AI agent: no dependency means
nothing to break on install, and the API reads route by route: a file per family of addresses in
[`web/routes/`](../subtitles/web/routes/) (pages, projects, videos, system, conversation, live, transcripts), what they share in `web/service.py`. By default it
listens on `127.0.0.1` only and stops by itself after an hour without activity (`[web] idle_min`); `[web] listen` with
`only = "conversation"` opens the Conversation tab alone to a proxy ([`web/remote.py`](../subtitles/web/remote.py)).

The pages:

- **The page** (`/`, [`web/static/v2/`](../subtitles/web/static/v2/); `/v2` too, for old bookmarks): one list
  ([`workshop.js`](../subtitles/web/static/v2/workshop.js)), each video with its boxes for the steps, its Information
  ([`info.js`](../subtitles/web/static/v2/info.js), from `GET …/items/{item}/media` and `/thumbnail`, see
  [`media.py`](../subtitles/media.py)), its own settings and its log. Lists that fold, per-video overrides, tabs:
  written by hand in the DOM, that is a lot of code. It uses **Preact with htm** ([`static/vendor/preact-htm.js`](../subtitles/web/static/vendor/), 13 KB, copied as is:
  no npm, no build): components are functions that return HTML written in tagged strings, and Preact updates the
  page when the state changes.
- **Settings** (`/settings`, [`settings.html`](../subtitles/web/static/settings.html) and
  [`settings.js`](../subtitles/web/static/settings.js)): one form, in plain JavaScript, saved in one go
  (`PUT /api/config`, which refuses a plain key); the default engine of each list carries a label. Its fields are in
  categories, as a phone's settings (in four groups. Videos and files: New projects, Downloads, Subtitle layout,
  Other programs; Conversation and video calls: Conversation, Video calls and listening; Engines: Transcription,
  Translation, Voice; General: Folders and cleanup, Application): a list with each one's value in a line, one page each (side by side on a
  computer), the page in the hash of the address. New projects writes `[projects]` of the settings (order, Dubbing
  ticked, pause, review, MKV, MKV in place of the video), what a project starts with: written in it when the page
  makes it (`project/settings.py`, `starting`; the route `POST /api/projects`), so that the work does what the page
  shows.
- **The three other tabs**, each a page of its own under the same tabs (`ModeFrame` in `modes.js`: Videos and files,
  Conversation, Around the table, Video calls and listening): [`conversation.html`](../subtitles/web/static/v2/conversation.html) with
  `conversation.js`, which a phone can install on its home screen (`conversation.webmanifest`, two PNG icons;
  `manifest-src 'self'` in the Content Security Policy of `server.py`) and which `/` gives when it is the only tab
  served (`[web] only`, `routes/pages.py`); [`live.html`](../subtitles/web/static/v2/live.html) with `live.js`, its
  subtitles also in a page of their own (`live-subtitles.html`); [`table.html`](../subtitles/web/static/v2/table.html)
  with `table.js`, a screen made for a laptop put on a table (the tabs and the footer leave while it listens).

```mermaid
flowchart LR
  api["API<br/><i>/api/sources, /api/projects…</i>"] -->|"update()"| state["State<br/><i>lib.js: one object</i>"]
  state -->|"useStore()"| main["main.js<br/><i>header, run, follow-up</i>"]
  main --> header["header.js<br/><i>language, zoom, notifications</i>"]
  header --> themes["themes.js<br/><i>palettes, contrast</i>"]
  main --> notify["notify.js<br/><i>browser notifications</i>"]
  header --> feedback["feedback.js<br/><i>Give my opinion</i>"]
  main --> ytdlp["ytdlp.js<br/><i>age, update</i>"]
  main --> agents["agents.js<br/><i>requests of other programs</i>"]
  main --> modes["modes.js<br/><i>the tabs</i>"]
  main --> workshop["workshop.js<br/><i>project settings, the list, its lines</i>"]
  workshop --> select["select.js<br/><i>videos, project, its place</i>"]
  workshop --> common["common.js<br/><i>steps, order, notices</i>"]
  workshop --> info["info.js<br/><i>what a file holds</i>"]
  workshop --> stage["stage.js<br/><i>buttons of a step</i>"]
  stage --> download["download.js<br/><i>site, tracks</i>"]
  stage --> subtitles["subtitles.js<br/><i>engines, languages, cost</i>"]
  stage --> dubbingjs["dubbing.js<br/><i>engine, languages, MKV</i>"]
  workshop --> dllog["dllog.js<br/><i>download bar, log</i>"]
  select -->|"actions"| api
  stage -->|"actions"| api
```

  The state of the page is one plain object in [`lib.js`](../subtitles/web/static/v2/lib.js), changed only through
  `update()` and read by the components through `useStore()`: what is shown is always what the state says. Before
  the project exists, the lines being read live in that state (and the choices in the browser's storage, to survive a
  reload); the first video read creates the project, suspended, so that its settings can be set at once (`select.js`,
  `createWith`; the lines go into it in the order they were added), in the folder chosen (`POST /api/sources/location`
  gives the default base folder and whether a subfolder named after the project is added, `sources.default_location`;
  the page sends a choice as `location: {base, named}`, otherwise the service takes its default for the videos read).
  Until it starts, the page saves its name and folder as they change (`POST /api/projects/{id}/location`). "Run" runs
  the steps ticked (the service says which: `rules.run.steps`). From then on, the project
  read from the service is the truth, pushed to the page as soon as it changes (Server-Sent Events,
  `GET /api/projects/{id}/events`). The stream sleeps until the project says it changed (`ProjectRun.changes`, in
  `web/runs.py`: a counter and a condition, told at each save of the project, each progress of a task or of a
  download, each change of the settings). Changes close together go as one; while a project works, a tick each second
  keeps the times left moving; at rest, nothing is built nor compared (a look every fifteen seconds, for a video file
  gone). The page asks every second only without `EventSource`. The translations are the catalogs of `static/i18n.js` (a classic
  script, shared with the Settings page), read through `T()`.

  The page is shown only once whole ([`boot.js`](../subtitles/web/static/boot.js): the zoom of the page, `--zoom`,
  and `pageReady`, so that it does not draw itself in pieces). Above the list, `ProjectSettings` (`workshop.js`) keeps
  the languages of the project (`ProjectLanguages`, `subtitles.js`; a few shown, the others behind "+ N other
  languages") and the order of the work always in sight, the rest folded; a new project takes its languages from the
  Settings, otherwise the language of the page and English (`config.default_languages`). The compact list
  (`CompactCell`) shows the state of each step as a mark beside its box, no box for a step done, and the action of a
  line as an icon (`ACT_ICON` in `stage.js`, its name in its bubble); the source and duration go under the title or
  after it (`web.compact_meta`). On a phone each line is a card, the states are icons with their legend under the list
  (`StateLegend`). The bubbles (`?`, states) are placed by `static/i18n.js` (`placeTip`) within the visible width of
  the window. When the service does not answer at all, `api()` says so in a sentence (stopped or restarting) instead
  of the browser's network error; a line of the list that could not be read for that reason, or because its site did
  not answer, has Retry (`retryLine` in `select.js`).

  The buttons of a video in a step are those the service says (`actions`, see
  [The rules](#the-rules-what-can-be-done-now)); [`stage.js`](../subtitles/web/static/v2/stage.js) gives them their words, their icon and
  their call (`LineButtons`), and says what a step lacks (`lackShort`, `lackText`). A line unfolds
  on Information (a video file: `info.js`), then a tab per step that applies to it, ticked or not (a choice of its own
  ticks that step):

  - **Download** ([`download.js`](../subtitles/web/static/v2/download.js)): what the site offers and the tracks chosen.
    - A download under way reads the lines of yt-dlp as they come (`--newline`, `source._run_cancellable` with
      `on_line`). [`web/dlprogress.py`](../subtitles/web/dlprogress.py) turns them into the parts and the step under way
      (`downloads` of the project summary, drawn by [`dllog.js`](../subtitles/web/static/v2/dllog.js)), and into a log as a terminal shows it
      (`GET /api/projects/{id}/items/{item}/log`).
    - A video file whose address is known has this tab too (`origin_of`: the address read in the file by `media.info`,
      or given by the user with `POST …/items/{item}/origin`). Its site is read only when asked (`site_wanted`), and
      its tracks are added the same way.
  - **Subtitles** ([`subtitles.js`](../subtitles/web/static/v2/subtitles.js)): the spoken language and the languages of the video. The
    settings of the step hold those of the project as they will apply (`ProjectRun.subtitle_settings`: the engines
    chosen or the default ones, the pause before the translation chosen or the translator's default), the AI review and
    the translation waiting for the go-ahead with their estimates (`TranslationPanel`, `GET …/estimate`: `waits`,
    `review`, and `doubts`, the videos whose language is doubtful, shown first), and what the review proposes to check, names and lines (`NamesPanel`, `GET …/review`, `POST …/validate`).
  - **Dubbing** ([`dubbing.js`](../subtitles/web/static/v2/dubbing.js)): the engine of the settings, or what is missing to use it, and the
    choices of the project or of one video (`ProjectRun.dubbing_settings` gives them as they will apply):
    - the dubbed languages (`dub_language`, a list; by default every language of the subtitles but the spoken one,
      `steps.dub_targets`). One voice each, all in the MKV, which `dubbing/mux.json` lists so that a language added
      makes it again;
    - the MKV with every track, or the dubbed track alone (`mkv`, which sets `stop` to "mux" or "dubbing" while the
      step is ticked, `stop_for`);
    - the MKV in place of the original video (`replace`).

  A translation model on this machine and the dubbing share the graphics card. [`gpu.py`](../subtitles/gpu.py) says
  whether they go together or one at a time (setting, or the check that measures the card), and how the card is freed
  before the dubbing phase (`card.ready`: addresses of `free_gpu`, Ollama unloaded, or the project waits
  for the user until `POST /api/projects/{id}/gpu-freed`). Where that sharing stands (`ProjectRun.card`: card freed,
  model to start again, waiting for the user) only lives while the service runs: after a restart, the card is looked
  at again, nothing is read back from a file.

**The style sheets.** `style.css` (colours, buttons, cards, shared with Settings), then six files of the page, loaded
in this order: [`page.css`](../subtitles/web/static/v2/page.css) (the header, the bar of Run, the menus, the
messages), `project.css` (the project, its settings, adding videos, pieces of form), `list.css` (the list, detailed
and compact, the cards of a phone), `line.css` (a line unfolded: its tabs), `dialogs.css` (the windows) and `modes.css` (the tabs above the page). The other
tabs add `conversation.css` and `live.css`; the subtitles on top have `live-subtitles.css`. They are
written with the nesting of CSS (a rule inside another applies to what is inside it), which browsers read since 2023:
the variants of a part for a phone or a touch screen sit inside its rule, next to what they change. No preprocessor:
nothing to build, as for the scripts.

## The models: advice, installation, measure

The chain of a video does not depend on any of this: these modules help to choose, install and check the models the
tool then talks to. The guide for a person is [models.md](models.md).

| Module | What it does |
|---|---|
| [`machine.py`](../subtitles/machine.py) | Reads the machine: system, processor, RAM, each graphics chip with its video memory, free disk. A reader a system (the registry on Windows, `/sys` and `/proc` on Linux, `sysctl` on macOS, `nvidia-smi` everywhere), one `Machine` returned. |
| [`models.toml`](../subtitles/models.toml) | The models known: what each takes on each kind of chip, its rank for each use, its licence, how far each figure is trusted (`measured`, `published`, `computed`). Also the servers looked for, the small models with their pinned versions and what the settings do with each once installed (`settles`), and the size of card from which a translation model and the dubbing run together (`together_mib`). |
| [`advice.py`](../subtitles/advice.py) | `choose(machine, use)`: the set advised for a use. |
| [`setup.py`](../subtitles/setup.py) | What each tab lacks (`state`: every part of every tab looked at at once, each address asked once, `Asked`), the servers that answer (`servers`), the whole report, and the command line `python -m subtitles.setup`. |
| [`bricks.py`](../subtitles/bricks.py) | Installs a small model in a Python environment of its own: `plan`, `install` (`run`, then `settle`), `installed`. Every pip is given `models-constraints.txt`: the version of each package, as the installer was tried. |
| [`measure.py`](../subtitles/measure.py) | Runs the engines of a tab as the tab runs them (together; for the videos, one step at a time on a card that cannot hold the translation model and the dubbing) and reads the card at its highest. |
| [`heat.py`](../subtitles/heat.py) | Stops a local model this tool started when the card nears the temperature where it slows down. |
| [`web/routes/setup.py`](../subtitles/web/routes/setup.py), [`v2/setup.js`](../subtitles/web/static/v2/setup.js) | The same on the page: Settings › Installation. |

**The models are data, the code only reads them.** The list changes every few months; the way to choose does not.
`advice.choose` fills the jobs in a fixed order, the translation first because it is the biggest: for each job it
takes the best-ranked model of `models.toml` one of whose `places` fits what is left of the card and of the RAM. There
is no `if` per model, per card or per size: a card of 12 GB gets the cloned voice beside the translation model
because the sum of two figures of the file fits, not because a line of code says so. Adding a model is adding a table
to the file, and a test (`tests/test_setup.py`) pins what a few typical machines are advised, so that a change of the
file that changes an advice is seen.

**A table of functions rather than a chain of `if`**, three times:

- `setup.CHECKS` has a function a job (`sound`, `transcription`, `translation`, `voice`, `speakers`), each returning
  the same three things (ready or not, the name of the engine, why not), and `setup.TABS` says which jobs a tab needs.
  A new tab is a line of `TABS`; `setup.TRANSLATORS` does the same for the types of translators, and `setup.ENGINES`
  says where the settings keep the engines of a role: a server of `models.toml` whose role has none is not looked for.
- `bricks.RUNNERS` has a function a kind of step (`venv`, `pip`, `hub`, `file`), and `bricks.SETTLERS` one a kind of model
  (`voice`, `speakers`), which writes it into the settings: which kind, under which id and type, is said by `settles`
  in `models.toml`, so that the names and the folders of a model are in the file and nowhere in the code.
- An installation is first a **plan**, a list of steps as plain data (`bricks.plan`), then its execution
  (`bricks.run`). The page shows the plan (size, folder, licence) before anything is downloaded, and the tests check
  the plans of every model on every kind of machine without a network.
- The page and the command line install through the same `bricks.install`: one installation at a time in the folder
  (a lock of the system on a file, released even when its holder is killed), the settings read after the downloads so
  that what changed meanwhile is kept, and a mark (`<model>.installed`) written after the last step: a model stopped
  half-way, or one that only shares the environment of another, is not said installed. A step that writes nothing for
  minutes (a download) is stopped at once all the same: its output is read on a thread of its own.

**What decides is kept apart from what touches the machine.** `heat.Guard.too_hot(reading, now)` only compares a
reading and a time; reading `nvidia-smi` and stopping a server are given to it. The same for the measure: `measure.Card`
reads, `measure.text` writes. Both are tested without a graphics card.

The watch of the temperature has no threshold of its own: the card says how many degrees are left before it slows
itself down (`temperature.gpu.tlimit`), so one rule (3 °C left for 15 s) holds for every card that says it.
`local_transcription.LocalServer` starts the guard only for a server it started itself, and keeps the reason of the
stop, which the translator gives back instead of "unreachable".

## Choices, and why

| Choice | Why | Instead of |
|---|---|---|
| Standard library only for the service | Nothing to break on install; easy to read | FastAPI, Flask |
| Plain dataclasses + JSON for the project | Readable file, versioned, no database to install | SQLite |
| `ChainMap` for the settings | A project change reaches every item that did not choose otherwise | Copying settings into each item |
| One strategy class per step | A step changes in one place | Branches on the step name everywhere |
| A step changes state through events, by a table (`Item.apply`, `TRANSITIONS`) | One place says what is allowed; an event heard too late undoes nothing | A state written directly from thirty places of the orchestrator |
| The rules of "what can be done now" decided once by the service and sent to the page (`project/rules.py`) | The page can no longer offer what the service refuses, nor the other way round | The same rules written again in JavaScript from the states |
| Named fields for what is done to a task or to a project (`Task.stopped`, `Project.ran`, `ProjectRun.card`) | A command is not mistaken for a setting, and the state of the graphics card is no longer written by mistake in the project file | Flags slipped into option dictionaries |
| Tasks and downloads as command objects with a cancellation token | Stop at once, log and result kept with the work | Threads killed from outside |
| Cancellation by listeners (`Cancellation.listen`) | What waits for a program is told at once, whatever it is doing | A flag looked at several times a second (slow, and forgotten as soon as a wait blocks elsewhere) |
| Observer between the queue and the orchestrator | The queue stays usable alone (single videos, tests) | The queue knowing about projects |
| Phases for the subtitles | The total cost is shown before any paid translation | Each video translated as soon as transcribed |
| Steps found done on the disk | A restart, or another tool, never makes work done twice | Trusting only the saved states |
| Dubbed sentences written one by one, named after their content | A stop or a failure does not cost minutes of graphics card again; a corrected translation makes only its sentence again | Generating everything anew at each resume |
| The stream to the page waits for a signal (`ProjectRun.changes`) | Nothing is built while nothing changes, and a change goes at once | Building and comparing the whole summary twice a second |
| The scheduling cut by what each part owns: the commands on the scheduler, the downloads apart with their own state, the reading of the disk, the graphics card and the last project in modules of their own | Each file reads alone; a part with its own state (the downloads and their threads) is an object of its own | Mixins (one big class spread over several files, all sharing its state), or one file of 1,300 lines |
| The routes by family of addresses, what they share in `service.py` | A route is found from its address; the tests replace the work of the service in one place (`service.manager`) | One file of 1,300 lines |
| The nesting of CSS, a style sheet per part of the page | The variants for a phone or a touch screen sit next to what they change, a property is written once | SCSS (a compiler to install); one file of 700 lines where a later rule silently overrode an earlier one |
| Preact + htm, no build | Components without a toolchain to install | React with a bundler; hand-written DOM |
| One state object for the page | What is shown is always what the state says | Each component fetching and keeping its own data |
| Ideas of domain-driven design taken one by one: the project keeps its own transitions, the rules live in the model and not in the display | They are the ones that remove defects here | The full hexagonal architecture (an interface per dependency: disk, ffmpeg, yt-dlp, configuration) or the full tactical DDD: more layers for a domain of three steps, where each dependency has a single implementation |

What can already be swapped is so through simple contracts rather than declared interfaces: the translator (local
model, Claude, OpenAI-compatible API, none), the transcription server (an HTTP contract), the steps (a class each).
The orchestrator was cut up (November 2026) without the port for the configuration and the disk once planned here:
the configuration is read the same way by the queue and by the chain of a video (`config.load`), so a port in the
scheduling alone would have left the tests replacing that function all the same. What the scheduling reads of the
disk is gathered instead in `web/observed.py` (the steps done, the durations) and `web/last_project.py`: one place
each, which a test replaces when it needs to.

## Tests

`pytest` from the repository (`.venv/Scripts/python -m pytest` on Windows). The tests never touch the user's files
(`tests/conftest.py` moves the history, the speeds and the last project into a temporary folder) and never call a real
server: yt-dlp, the transcription server and the translators are replaced by fakes, and the downloads of a project are
run by hand to control their order. [`tests/helpers.py`](../tests/helpers.py) builds a project at work from a short list of
videos, each in one state (`Run`), and its `at()` places a step in a state, as a project read from its
file would have it: the test starts from there, the code under test then reports events. A test replaces a part of
the service in one place: `service.manager` (the work behind the routes), `observed.measure_durations` (no ffprobe),
`background.spawn` (the work in the background run by hand, or not at all), `last_project.FILE`. Each failure is also written with its date to `tests/failures.log`,
so that a test that fails once in a while leaves a trace.

**The page in a real browser.** The tests named `tests/test_page_*.py` open the page with
[Playwright](https://playwright.dev/python/) and click as a user does: `pip install ".[ui]"`, then `pytest` as usual.
They use the browser Playwright installed (`playwright install chromium`) or, without it, the Chrome or the Edge of
the machine; without Playwright or without any browser they are skipped, and the rest of the suite needs neither.
`PAGE_BROWSER=firefox` runs them in the Firefox of the machine instead (through WebDriver BiDi, with a profile made
for the tests). The CI runs them in a job of its own (`page`), with `PAGE_TESTS=required`: there, a missing Playwright or browser fails
the tests instead of skipping them. The fixture `page` of `tests/conftest.py` gives a page of its own to
each test, in French, and fails the test on an error of the page's code (an exception, a console error): the page is
opened after the service of the test and closed before it stops, otherwise a request still on its way counts as one. The service
behind works for real, on a port of its own: its queue runs the tasks, its scheduler and its routes are the real
ones, on a transcription kept on the disk; only what leaves the machine is replaced (the model asked, the
translation). [`tests/test_page_go_ahead.py`](../tests/test_page_go_ahead.py) covers what waits for the user before
a model works: the warning of a doubtful language (asking a model, cancelling the video, going on, a list of the
user read at once), the cost of a paid model shown before the go-ahead of a line, and Run while a video works on its
own.

The paths of a user go one step further (fixture `studio`, [`tests/page_site.py`](../tests/page_site.py)): real
small videos made by ffmpeg, the settings in a real file of a temporary folder (nothing of the user is read or
written), and the real pipeline up to its files. Only the edge is replaced: the transcription server
(`transcription.transcribe`), the model (`translation.create`: it gives each line back marked, answers the question of
the language, proposes what the test gives it for an AI review), yt-dlp (`source.describe`,
`source.download_youtube`) and the dubbing program (`dubbing.dub`); the audio is really extracted, the `.srt` really
written next to the video, the MKV really made.
[`tests/test_page_project.py`](../tests/test_page_project.py) holds the everyday paths (a video added from the page
and run to its subtitles, the videos ticked, Pause, Stop and Resume, a video cancelled, failed and tried again,
removed, a language added, the page in English and on a phone), and
[`tests/test_page_advanced.py`](../tests/test_page_advanced.py) the longer ones (the names of the AI review decided on
the page, one go-ahead for several videos before a paid model, the dubbing up to the MKV, an address downloaded then
subtitled, one video taken through its steps from its menu, a project found again after the service restarted, a
setting changed and saved).

What writing them taught: the page forbids `eval` (its Content Security Policy), so wait with a locator, not with a
script given as text (`wait_for_function`, `evaluate`); a box of the page is ticked by the service (click it, then
wait for the service: `page_site.until`), and a test that expects an error of the page (a project the service no
longer knows: 404) names it in `page.tolerated`.

**What must always hold, whatever the order of the clicks.** [`tests/test_invariants.py`](../tests/test_invariants.py)
checks the invariants of the behaviour validated by the author (no paid model without a go-ahead, a video that waits
can always be unblocked, "Resume" only after a pause, the state shown tells the truth, a video goes on by itself
once what it waited for is settled and what follows is free, the file says what the service knows…) with
[Hypothesis](https://hypothesis.readthedocs.io/) in stateful mode: it draws the settings of a project and a sequence of
what a user does on the page (Run, a video run from its line, Pause, Stop, a go-ahead, the names decided, a box, a
cancel, a restart of the service), only what the page offers, on the real service driven step by step, and checks
every invariant after each action. A sequence that breaks one is shrunk to the shortest one that does, and kept in
`.hypothesis/` to be tried again first. 150 sequences on each run of the suite; more to search further:
`INVARIANTS_EXAMPLES=3000 pytest tests/test_invariants.py`. Written on 21/11/2026, it found on its first run, among
others, the "Resume" shown after a video run on its own and the second go-ahead asked after the names were decided.

**Tests that are tested.** Mutation testing ([mutmut](https://github.com/boxed/mutmut)) changes the code one detail at a
time (an `and` turned into `or`, a test reversed, a value replaced) and runs the tests: a change no test notices
shows a rule nobody checks. Run on `subtitles/project/rules.py` on 21/11/2026, under Linux (mutmut works badly on
Windows), with the tests of the scheduling and of the rules: 552 of 575 changes caught at first, 572 after the tests
it led to; the 3 left change nothing that can happen (an error message tested against "out of memory", a video
without a file that is not an address). Too slow for each push: run it by hand after a change of the rules.

## Where to look first

1. [`project/model.py`](../subtitles/project/model.py), [`project/stages.py`](../subtitles/project/stages.py) and
   [`project/rules.py`](../subtitles/project/rules.py): what a project is, how a step changes state, and what can be
   done with it at a given moment.
2. [`web/scheduler.py`](../subtitles/web/scheduler.py), `_feed` and `task_changed`: the heart of the scheduling;
   the commands a page or a script sends are in [`web/orchestrator.py`](../subtitles/web/orchestrator.py).
3. [`pipeline.py`](../subtitles/pipeline.py), `prepare`: the chain of one video, step by step.
4. [`web/routes/`](../subtitles/web/routes/): the API, route by route, a file per family of addresses.
