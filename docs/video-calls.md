# Video calls and listening: the tools to install

*[Français](video-calls.fr.md)*

The tab **Video calls and listening** (docs/reference.md, "Video calls and listening") listens to a meeting, a video in a tab or the sound of the
computer while it speaks, and gives its text and translation. For a video call it also needs three tools that a web page
cannot provide by itself:

| What for | Tool | Needed when |
|---|---|---|
| Hear the meeting app (Zoom, Teams…) | A Python library that listens to the sound of the computer: **SoundCard** | The source is the sound of the computer |
| Send the translated voice to the meeting as a microphone | A virtual audio cable: **VB-CABLE** (Windows) | Your translated voice is sent to the others |
| Show your translated words on your webcam | **OBS Studio** and its virtual camera | The others read your subtitles |
| Keep the translated voice of the others out of your microphone | **A headset** | Always, in a video call |
| Hear their translation in your headset, the video call lowered meanwhile | **soxr** (in `pip install ".[live]"`; resamples the voice played, to take it out of what is listened to) and **pycaw** (Windows only, in `.[live]`; lowers the volume of each application). On Windows 10 version 2004 or later, the default output is listened to without the service's own sound (comtypes, in `.[live]`): the effects of the headset do not matter. Tried on Windows only: not on macOS nor Linux, where the video call is not lowered | You tick « Say their translation in your headset » |
| See the subtitles over the video call, seen through | **Qt** (PySide6-Essentials, LGPL, about 80 MB): `pip install ".[overlay]"` | You use « Subtitles on top » (otherwise an opaque window of the browser) |

Each tool is optional: install only what you use. Installing a driver (the virtual cable) changes Windows and needs
administrator rights; an AI agent installing dl-sub-dub proposes it and lets you run it.

The steps below were followed on Windows 11 in November 2026; the versions are those of that date.

## 1. SoundCard (the sound of the computer)

```
.venv/Scripts/python -m pip install ".[live]"       # Linux, macOS: .venv/bin/python -m pip install ".[live]"
```

It installs [SoundCard](https://github.com/bastibe/SoundCard) (BSD licence; 0.4.6) with numpy, about 15 MB, and
[pywebrtc-audio](https://github.com/strands-labs/pywebrtc-audio) (Apache 2.0 licence; 0.2.0; 0.5 MB): the echo
cancellation of WebRTC, the one of the browsers, which takes out of your microphone the others' sound it hears again
(docs/reference.md, "The echo"), and [soxr](https://github.com/dofuuz/python-soxr) (LGPL 2.1 licence; 1.1.0; 0.4 MB):
the resampler of SoX, for their translated voice taken out of the listening of your headset. On Windows SoundCard listens to any output (speakers, headset) without anything else to install; on Linux it does the same through
PulseAudio or PipeWire (not tried). On macOS it cannot listen to an output: a virtual cable (BlackHole) is needed for
that (not tried).

Check: the outputs it can listen to are listed as `[loopback]`:

```
.venv/Scripts/python -c "import soundcard as sc; [print('[loopback]' if m.isloopback else '[micro]', m.name) for m in sc.all_microphones(include_loopback=True)]"
```

## 2. VB-CABLE (a virtual microphone, Windows)

A meeting app reads a microphone; a program cannot create one without a driver. VB-CABLE adds a pair of devices: what
is played into **CABLE Input** (an output) comes out of **CABLE Output** (an input), which the meeting app takes as its
microphone.

1. Download `VBCABLE_Driver_Pack46.zip` (1.3 MB, November 2026, Windows 7 to 11, x64 and ARM64) from the official page
   [vb-audio.com/Cable](https://vb-audio.com/Cable/). It is donationware: free to use, a donation is welcome.
2. Extract all the files, then right click `VBCABLE_Setup_x64.exe` (`VBCABLE_Setup_ARM64.exe` on an ARM PC) › **Run as
   administrator** › **Install Driver**.
3. **Restart Windows** (also after an uninstallation).
4. **Put your own devices back.** The installation makes the cable the default devices of Windows: you then hear
   nothing, and the default microphone is the cable. In **Settings › System › Sound**, choose your speakers or headset
   under **Output** and your microphone under **Input**. Keep the cable only as the microphone of the meeting app.

Check, in PowerShell: three devices whose name contains `CABLE`, all with the status `OK` after the restart.
(A second « VB-Audio Virtual Cable » in error, code 10, in the Device Manager was seen after an installation: a
harmless duplicate, the cable works; it goes away by right click › **Uninstall device**.)

```
Get-PnpDevice -Class AudioEndpoint | Where-Object FriendlyName -match 'CABLE' | Select-Object Status, FriendlyName
```

**Using it**: on the screen of the Video calls and listening tab, tick **Say your translation to the others** ("Played
into": **CABLE Input**, chosen by default). On Windows the service makes **CABLE Output** the microphone of the
computer until the end of the listening, then gives yours back: a meeting app left on its default microphone (Teams
"Default device", Zoom "Same as system", Meet "Default", WhatsApp) takes it without being set up: start the listening before joining the call (an app already in a call kept its
microphone until it left and joined again, tried on 29/11/2026).
Untick it in Settings › Video calls and listening › Your voice to set it yourself: in the meeting app, choose
**CABLE Output** as the microphone (on macOS and Linux too). The others then hear only your translated sentences, with your voice cloned (a voice engine of Settings › Engines › Voice, as for
the Conversation), about 2 seconds after each sentence. To hear yourself before a meeting: the microphone test of the
app (Zoom, Teams) on CABLE Output, or the Windows Sound Recorder on that microphone. Do not turn on "Listen to this
device" from CABLE Output to your headset: the tab listens to the headset and would take your translated voice for the
others'.

Others: macOS, [BlackHole](https://github.com/ExistentialAudio/BlackHole); Linux, PipeWire creates a virtual device
without a driver (neither tried). The open source *Virtual-Audio-Driver* (Windows) was set aside: in November 2026 its
microphone plays a test tone and does not carry what is played into its speaker.

## 3. OBS Studio (your subtitles on your webcam)

A web page can draw text over the webcam but cannot create a camera for a meeting app. OBS Studio (free, GPL) has a
virtual camera on Windows, macOS and Linux.

1. Install OBS Studio 33 or later: [obsproject.com](https://obsproject.com/) (installer of 184 MB for Windows), or
   `winget install --id OBSProject.OBSStudio -e` on Windows. The virtual camera comes with it.
2. Start it once: open OBS (to its first-run wizard, answer that you will only use the virtual camera), then
   **Start Virtual Camera** at the bottom right; with no source yet, OBS warns of a black screen: answer **Yes**. No
   administrator rights were asked. Check that the programs see it (a 1920 × 1080 image, black without a source):

   ```
   ffmpeg -hide_banner -list_devices true -f dshow -i dummy        # lists "OBS Virtual Camera" (video)
   ffmpeg -hide_banner -y -f dshow -i video="OBS Virtual Camera" -frames:v 1 obs-camera.png
   ```
3. The rest of the setup (a webcam source, the subtitle page of dl-sub-dub as a browser source, **Start Virtual
   Camera**, then **OBS Virtual Camera** chosen as the camera of the meeting app) is written here once the subtitle page
   exists.

OBS does not create a virtual microphone on Windows: the translated voice goes through the virtual cable (step 2).

## 4. A headset

Without one, your microphone picks up the voice of the others from your speakers, and the tool would transcribe it as
yours. Listening to a tab of the browser alone needs no headset.
