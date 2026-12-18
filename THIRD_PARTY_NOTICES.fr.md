# Avis sur les composants tiers

[English](THIRD_PARTY_NOTICES.md) · **Français**

dl-sub-dub est sous licence MIT ([LICENSE](LICENSE)) et son service n'utilise que la bibliothèque standard de Python. Il
embarque un seul fichier tiers, et il appelle des moteurs que vous installez vous-même : chacun a sa licence, et c'est
vous qui l'acceptez. Ce fichier les réunit pour les moteurs que la documentation recommande (lu en novembre 2026 :
vérifiez à la source avant de vous y fier).

## Embarqué avec l'outil

| Fichier | Quoi | Licence |
|---|---|---|
| `subtitles/web/static/vendor/preact-htm.js` | [htm](https://github.com/developit/htm) 3.1.1 avec [Preact](https://github.com/preactjs/preact) 10, en un seul module (détail dans le [README de ce dossier](subtitles/web/static/vendor/README.md)) | htm : Apache-2.0 ; Preact : MIT |

## Appelé, non embarqué

### Téléchargement et médias

| Moteur | Sert à | Licence |
|---|---|---|
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Télécharger les vidéos, les playlists, les pistes et les sous-titres d'un site | The Unlicense |
| [FFmpeg](https://ffmpeg.org) (`ffmpeg`, `ffprobe`) | Extraire l'audio, lire un fichier, fabriquer le MKV | LGPL 2.1 ou plus, ou GPL, selon la version que vous installez |

### Transcription (serveur recommandé)

| Moteur | Sert à | Licence |
|---|---|---|
| [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like/blob/main/README.fr.md) | Le serveur de transcription | MIT (ses propres [avis](https://github.com/DamienBecherini/transcription-handy-like/blob/main/THIRD_PARTY_NOTICES.md) listent ce qu'il utilise) |
| Parakeet Ultra (`handy-computer/parakeet-ultra-gguf`) | Son modèle de reconnaissance de la parole | CC BY 4.0 |
| Silero VAD v6.2 (`handy-computer/silero-vad-v6.2-gguf`) | Sa détection de la voix | MIT |
| Cohere Transcribe 2.0 | Le modèle de reconnaissance conseillé autour d'une table, quand le serveur l'a | Apache-2.0 |

### Traduction

| Moteur | Sert à | Licence |
|---|---|---|
| Un modèle local (llama.cpp, Ollama, LM Studio…) | Traduire sur votre machine | Celle du modèle que vous choisissez : lisez sa fiche. Les serveurs eux-mêmes : llama.cpp et Ollama sont sous MIT. |
| L'API Claude, avec le paquet facultatif `anthropic` (MIT) | Traduire, relire les noms propres | Les conditions d'utilisation d'Anthropic ; payant |
| Claude Code, sur votre abonnement Claude | Traduire, relire | Les conditions d'Anthropic pour cet usage d'un abonnement (elles ont changé en 2026 : vérifiez-les) |
| Une autre API compatible OpenAI | Traduire | Les conditions du fournisseur |
| Les modèles locaux conseillés dans [docs/models.fr.md](docs/models.fr.md) : Qwen4-35B-A3B, Qwen3.6-35B-A3B, TranslateGemma 4B | Traduire sur votre machine | Qwen : Apache-2.0 ; TranslateGemma : les conditions d'utilisation de Gemma. Vous les téléchargez vous-même. |
| [PolyStrata](https://github.com/simplexai-labs/PolyStrata) | Faire tourner la version 2 bits de Qwen4 | MIT |

### La fenêtre de l'application (facultative)

Installée par `pip install ".[app]"`, pour `python -m subtitles.app`.

| Paquet | Sert à | Licence |
|---|---|---|
| [pywebview](https://github.com/r0x0r/pywebview), avec bottle et proxy_tools | La fenêtre autour de la page | BSD-3-Clause ; bottle et proxy_tools : MIT |
| pythonnet, clr_loader, cffi, pycparser (Windows, avec pywebview) | Joindre le moteur de navigateur de Windows | MIT ; pycparser : BSD-3-Clause |
| pywin32 (Windows) | Le raccourci du menu Démarrer | PSF |
| Le moteur de navigateur du système : WebView2 (Windows), WebKit (macOS), GTK ou Qt (Linux) | Afficher la page | Fait partie du système, ou s'installe avec lui |

### Doublage (facultatif)

| Moteur | Sert à | Licence |
|---|---|---|
| [OmniVoice](https://github.com/k2-fsa/OmniVoice), le code (`omnivoice` sur PyPI) | Cloner la voix | Apache-2.0 |
| OmniVoice, le modèle pré-entraîné (`k2-fsa/OmniVoice`) | Cloner la voix | **CC BY-NC : usage non commercial seulement** (« à cause de contraintes de ses données d'entraînement », dit sa fiche) |
| Son tokenizer audio (Higgs Audio 2, dans le même modèle) | Coder et décoder le son | Boson Higgs Audio 2 Community License (fondée sur la licence communautaire Meta Llama 3 ; une licence étendue est demandée au-delà de 100 000 utilisateurs actifs par an) |
| [Demucs](https://github.com/adefossez/demucs) | Séparer la voix du fond sonore | MIT |
| WavLM pour la vérification du locuteur (`microsoft/wavlm-base-plus-sv`) | Distinguer les personnes qui parlent | Non indiquée sur sa fiche Hugging Face : voir le [dépôt de WavLM](https://github.com/microsoft/unilm/tree/master/wavlm) |
| PyTorch, torchaudio, Transformers, SoundFile | Faire tourner les modèles | Apache-2.0 et licences de type BSD (PyTorch en réunit plusieurs : voir son paquet) |
| num2words | Dire les nombres à voix haute | LGPL |

### La voix traduite de la Conversation (facultative)

OmniVoice, ci-dessus, quand le doublage est installé ; sur le processeur, Pocket TTS :

| Moteur | Sert à | Licence |
|---|---|---|
| [Pocket TTS](https://github.com/kyutai-labs/pocket-tts), le code (`pocket-tts` sur PyPI) | Dire une traduction avec une voix clonée, sur le processeur | MIT |
| Son modèle avec clonage de voix (`kyutai/pocket-tts`) | Cloner la voix | CC BY 4.0, donné une fois ses conditions acceptées sur Hugging Face ; sa fiche interdit « voice impersonation or cloning without explicit and lawful consent » (imiter ou cloner une voix sans consentement explicite et licite) |
| La voix neutre (`alba-mackenna`, dans `kyutai/tts-voices`) | La voix d'une personne qui n'est pas clonée | CC BY 4.0 (d'autres voix de ce dépôt ont d'autres licences, certaines réservées à un usage non commercial) |
| PyTorch, SoundFile, num2words | Faire tourner le modèle, écrire le son, dire les nombres à voix haute | Comme pour le doublage |

### Visio et écoute (facultatif)

Installés par `pip install ".[live]"` et `".[overlay]"`, ou par vous-même ([docs/video-calls.fr.md](docs/video-calls.fr.md)).

| Outil | Sert à | Licence |
|---|---|---|
| [SoundCard](https://github.com/bastibe/SoundCard) | Écouter le son de l'ordinateur | BSD-3-Clause |
| [pywebrtc-audio](https://github.com/strands-labs/pywebrtc-audio) | L'annulation d'écho de WebRTC | Apache-2.0 |
| [soxr](https://github.com/dofuuz/python-soxr) | Rééchantillonner la voix jouée | LGPL 2.1 |
| [pycaw](https://github.com/AndreMiras/pycaw) (Windows) | Baisser la visio pendant qu'une traduction parle | MIT |
| PySide6-Essentials (Qt) | La fenêtre « Sous-titres par-dessus » | LGPL-3.0-only, GPL-2.0-only ou GPL-3.0-only |
| [VB-CABLE](https://vb-audio.com/Cable/) (Windows) | Le micro virtuel donné à l'application de réunion | Donationware : gratuit, un don est bienvenu (voir son site) |
| [OBS Studio](https://github.com/obsproject/obs-studio) | La caméra virtuelle | GPL v2 ou ultérieure |

### Autour de la table (facultatif)

Installé avec `pip install ".[table]"`, depuis Réglages › Installation ou par vous-même ([docs/table.fr.md](docs/table.fr.md)) ; ce dépôt n'en embarque rien.

| Outil | Sert à | Licence |
|---|---|---|
| [onnxruntime](https://github.com/microsoft/onnxruntime) | Faire tourner le modèle des empreintes des voix | MIT |
| [WeSpeaker](https://github.com/wenet-e2e/wespeaker), `voxceleb_resnet34_LM` | L'empreinte de chaque voix | La boîte à outils : Apache-2.0 ; le modèle : CC BY 4.0 |
| [Nemotron-3-Diarization](https://huggingface.co/nvidia/Nemotron-3-Diarization) | Qui parle, et quand | Voir sa page (OpenMDW 1.1) |
| PyTorch, Transformers, [librosa](https://github.com/librosa/librosa) | Faire tourner ce modèle, dans son propre environnement | De type BSD, Apache-2.0, ISC |

### La Conversation sur un téléphone (facultatif)

Ce avec quoi le guide ([docs/phone.fr.md](docs/phone.fr.md)) a été essayé ; rien de cela n'est utile sur un ordinateur.

| Outil | Sert à | Licence |
|---|---|---|
| [Caddy](https://github.com/caddyserver/caddy) | Le mandataire : le HTTPS | Apache-2.0 |
| [Authelia](https://github.com/authelia/authelia) | La connexion du mandataire | Apache-2.0 |
| [lego](https://github.com/go-acme/lego) | Le certificat, par le défi DNS | MIT |
| [WireGuard](https://www.wireguard.com/) | Le VPN | Le module du noyau et ses outils : GPLv2 ; l'application Android : Apache-2.0 |
| [Tailscale](https://github.com/tailscale/tailscale) (la voie courte) | Le VPN, le nom et son certificat | Le client : BSD-3-Clause ; le service : les conditions de Tailscale, avec un compte |

L'image construite par `docker/Dockerfile` contient Python, le FFmpeg de Debian et, avec la voix, ce que liste la
section de la voix traduite : ce dépôt n'en embarque rien.

## Ce que cela veut dire en pratique

- Sous-titres seuls (téléchargement, transcription, traduction) : rien ci-dessus ne limite ce que vous faites de vos
  sous-titres, à part les conditions d'une API de traduction si vous en utilisez une.
- Doublage : le modèle de voix est réservé à un **usage non commercial**. Et quelle que soit la licence, ne clonez une voix
  qu'avec le droit d'utiliser cette voix et le contenu.
- La voix traduite d'une conversation, sur le processeur : le modèle de Pocket TTS permet un usage commercial, avec
  attribution, mais pas une voix clonée sans le consentement explicite et licite de la personne. Demandez-le à la
  personne en face, ou gardez pour elle la voix neutre (`other_voice` de la table `[conversation]`).
- Les vidéos : ne téléchargez et ne traitez que celles que vous avez le droit d'utiliser.
