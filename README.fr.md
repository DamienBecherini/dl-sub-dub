<div align="center">

# dl-sub-dub

**Comprendre, et se faire comprendre, dans une langue qu'on ne parle pas : une vidéo, quelqu'un en face de vous, des gens autour d'une table, une visio. Sur votre machine, avec les moteurs que vous choisissez.**

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![No dependencies](https://img.shields.io/badge/dependencies-standard%20library%20only-2EA043)](pyproject.toml)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-required-007808?logo=ffmpeg&logoColor=white)](https://ffmpeg.org)
[![Output SRT / VTT](https://img.shields.io/badge/output-SRT%20%2F%20VTT-0A7EA4)](#sen-servir)
[![Translation](https://img.shields.io/badge/translation-local%20LLM%20%7C%20Claude%20%7C%20OpenAI--compatible-D97757)](#brancher-les-moteurs)
[![Transcription server](https://img.shields.io/badge/transcription-transcription--handy--like-BC52EE)](https://github.com/DamienBecherini/transcription-handy-like)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![CI](https://github.com/DamienBecherini/dl-sub-dub/actions/workflows/ci.yml/badge.svg)](https://github.com/DamienBecherini/dl-sub-dub/actions/workflows/ci.yml)

**Français** · [English](README.md) · [Référence](docs/reference.fr.md) · [Structure du code](docs/code.fr.md) · [Sécurité](SECURITY.fr.md)

</div>

---

dl-sub-dub sert à quatre choses, une par onglet de sa page :

- **Regarder** un reportage, un cours ou une conférence dans une langue que vous ne parlez pas, ou les partager avec un ami qui ne la parle pas. L'onglet **[Vidéos et fichiers](#vidéos-et-fichiers)** télécharge la vidéo, la sous-titre, la traduit et, si vous le voulez, la double.
- **Parler** avec quelqu'un qui ne parle pas votre langue, en voyage par exemple, le téléphone à la main. L'onglet **[Conversation](#conversation)** transcrit et traduit chacun à son tour, et dit la traduction à voix haute si vous le voulez ; sur l'ordinateur ou [sur un téléphone](docs/phone.fr.md).
- **Suivre les gens autour de vous**, à une table de famille par exemple, qui parlent entre eux une autre langue. L'onglet **[Autour de la table](#autour-de-la-table)** écoute sans interruption, montre chaque phrase avec sa traduction, une couleur par personne, et dit les vôtres à voix haute. *En essai.*
- **Suivre une visio**, de travail par exemple, dans une autre langue. L'onglet **[Visio et écoute](#visio-et-écoute)** sous-titre et traduit pendant que ça parle. *En alpha.*

Le nom dit la chaîne d'une vidéo : télécharger (dl), sous-titrer (sub), doubler (dub) ; la première et la dernière étape sont facultatives.

![L'accueil de la page : ses quatre onglets, Vidéos et fichiers, Conversation, Autour de la table, Visio et écoute](docs/images/fr/home-dark.png)

L'outil tourne sur votre machine, avec les moteurs que vous choisissez :

- **Transcription** : par un serveur que vous faites tourner ; [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like/blob/main/README.fr.md) est recommandé.
- **Traduction** : par une IA locale, l'API Claude ou toute API compatible OpenAI. Sans traducteur, seuls les sous-titres dans la langue parlée sont faits.
- **Voix, en option** : la traduction dite à voix haute dans la Conversation, autour de la table et en visio, et le doublage des vidéos. OmniVoice sur une carte graphique, ou Pocket TTS sur le processeur (sept langues), sans carte graphique.

## Pourquoi

Au départ, il y a des conférences en anglais que je voulais regarder avec des amis qui ne parlent pas anglais. Des services en ligne le font, mais ils emportent toute la vidéo, facturent à la minute et montrent rarement le coût avant. dl-sub-dub fait le travail sur votre machine, et affiche le coût avant toute dépense. La Conversation, la visio et la table sont venues ensuite, avec les mêmes moteurs.

Pour un usage privé, avec des vidéos que vous avez le droit de regarder, sans les republier.

## Les quatre onglets

### Vidéos et fichiers

Vous ajoutez des adresses, des fichiers ou un dossier. Chaque vidéo a sa ligne, avec ses étapes (téléchargement, sous-titres, doublage), son état dans chacune, ses propres réglages et son journal ; un projet interrompu reprend où il s'était arrêté. Ses étapes : [Les quatre étapes](#les-quatre-étapes) ; s'en servir : [La page](#la-page).

- **Sources** : une vidéo ou une playlist en ligne (essayé avec YouTube, Dailymotion, PeerTube et Arte ; d'autres [sites pris en charge par yt-dlp](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md) peuvent fonctionner, sauf ceux qui exigent un compte), un fichier vidéo, un fichier audio (un podcast, un entretien) ou un dossier entier.
- **Résultat** : des fichiers `.srt` et `.vtt` posés à côté de la vidéo, que les lecteurs chargent seuls ; pour un fichier audio, son texte seul aussi (`.txt`).
- **Doublage, en option** : la traduction dite dans les langues traduites par une voix neutre, ou par les voix d'origine clonées quand vous dites avoir l'accord des personnes entendues, le tout réuni dans un MKV (un fichier audio : ses versions doublées à côté de lui, en `.m4a`). Deux moteurs : OmniVoice sur une carte graphique NVIDIA (essayé ; un Mac Apple Silicon ou une carte AMD devraient convenir, sans avoir été essayés), ou Pocket TTS sur le processeur seul, sans carte graphique (sept langues ; essayé) ([le détail](#doublage)). Le modèle de voix d'OmniVoice est sous licence **CC BY-NC : usage non commercial seulement** ; celui de Pocket TTS est sous CC BY 4.0.
- **Quatre façons de s'en servir** : [la page web locale](#la-page), [la ligne de commande](#la-ligne-de-commande), [un assistant IA (MCP)](#un-assistant-ia-mcp), ou [l'API](#lapi) pour vos propres scripts. D'autres programmes (un agent comme [vault-watch-agent](https://github.com/DamienBecherini/vault-watch-agent)) peuvent aussi [demander le texte d'une vidéo](#pour-dautres-programmes--le-texte-dune-vidéo).

![Un projet : chaque vidéo avec ses cases d'étapes, son état dans chacune, ses propres réglages et son journal](docs/images/fr/workshop-dark.png)

### Conversation

Chacun garde son bouton appuyé pendant qu'il parle. La phrase relâchée est transcrite puis traduite : la dernière en grand, dans la langue de celui qui écoute, les précédentes en petit au-dessus. La traduction peut être dite à voix haute, avec la voix de celui qui a parlé ; celle de la personne en face reste une voix neutre, sauf si elle est d'accord pour que la sienne soit clonée. S'en servir : [L'onglet Conversation](#longlet-conversation).

![Une conversation : quatre tours, la dernière traduction en grand, un bouton par personne](docs/images/fr/conversation-light.png)

**Sur un téléphone**, l'onglet Conversation est prévu pour être servi seul par une machine de la maison qui reste allumée, et s'installe sur l'écran d'accueil comme une application : [le guide](docs/phone.fr.md). Un serveur loué (VPS) devrait convenir aussi : pas essayé.

<img src="docs/images/fr/conversation-phone-light.png" alt="La Conversation sur un téléphone : l'onglet seul, deux tours, un bouton par personne" width="300">

### Autour de la table

**En essai** : sous Windows seulement, avec des enregistrements, pas encore autour d'une vraie table ; il demande sa propre installation.

Plusieurs personnes autour de vous parlent une autre langue. Le micro de l'ordinateur écoute sans interruption : chaque phrase est une bulle, dans l'ordre où elles viennent, avec sa traduction, une couleur par personne. Un clic sur une bulle donne son nom à une voix. Pour répondre, gardez le bouton appuyé : votre phrase est traduite et dite à voix haute. Le son n'est jamais gardé. L'installer et s'en servir : [le guide](docs/table.fr.md).

![Autour de la table : les phrases de trois personnes, chacune dans une couleur, avec leurs traductions, et le bouton pour parler](docs/images/fr/table-light.png)

### Visio et écoute

**En alpha** : essayé sous Windows seulement, et pas encore dans une vraie réunion à plusieurs ; attendez-vous à des défauts.

Le service écoute votre micro et le son de l'ordinateur (l'application de visio, un lecteur vidéo), coupe les phrases aux silences, puis les transcrit et les traduit au fur et à mesure : vous à gauche, les autres à droite. **Sous-titres par-dessus** montre la traduction de ce que disent les autres dans une petite fenêtre gardée au-dessus de la visio. En option, votre traduction est dite aux autres avec votre voix, et la leur dans votre casque. S'en servir : [L'onglet Visio et écoute](#longlet-visio-et-écoute).

![Une écoute : vos phrases à gauche, celles des autres à droite, chacune avec sa traduction](docs/images/fr/live-light.png)

![Sous-titres par-dessus : la fenêtre, sa barre de commandes affichée, sur une visio dessinée pour la capture](docs/images/fr/live-on-top.png)

## Les quatre étapes

Celles d'une vidéo, dans l'onglet Vidéos et fichiers :

```mermaid
flowchart TB
  subgraph s1["1. Sélection"]
    add["Adresses, playlists,<br/>fichiers, dossiers,<br/>listes .txt"]
  end
  subgraph s2["2. Téléchargement"]
    dl["yt-dlp<br/>(adresses seulement)"]
  end
  subgraph s3["3. Sous-titres"]
    direction LR
    tr["Transcription<br/>(votre serveur)"] --> rev["Relecture IA<br/>(facultative)"] --> val["Validation<br/>par vous"] --> tl["Traduction<br/>(coût affiché avant,<br/>si elle est payante)"]
  end
  subgraph s4["4. Doublage (facultatif)"]
    direction LR
    sep["Voix séparée<br/>du fond sonore<br/>(demucs)"] --> spk["Qui parle ?<br/>reconnaissance<br/>du locuteur (WavLM)"] --> dub["Voix neutre ou clonée,<br/>phrase par phrase<br/>(OmniVoice ou Pocket TTS)"] --> mkv["Mixage, puis MKV<br/>avec toutes<br/>les pistes"]
  end
  s1 -->|"adresse"| s2
  s1 -->|"fichier"| s3
  s2 --> s3
  s3 --> s4
```

1. **Sélection.** Collez des adresses, donnez un dossier, glissez une liste `.txt` : tout arrive dans une seule liste, que vous cochez.
2. **Téléchargement.** Pour chaque adresse, vous voyez ce que propose le site (qualités, pistes audio, sous-titres) et vous choisissez. Une piste s'ajoute plus tard sans retélécharger la vidéo.
3. **Sous-titres.** Les mots reviennent du serveur de transcription avec leurs propres temps : les sous-titres sont posés sur la voix, pas devinés. Ils sont traduits sans que les temps changent.
4. **Doublage.** La voix est séparée du fond sonore ; la traduction est dite phrase par phrase dans chaque langue, par une voix neutre ou par la voix de chaque personne clonée quand le projet dit que les personnes entendues sont d'accord, puis remixée. Un MKV réunit la vidéo, toutes les voix et tous les sous-titres.

Chaque vidéo peut aussi faire ses étapes toute seule, et avoir ses propres réglages (langues, qualité, moteurs).

## Captures d'écran

Les quatre onglets sont [plus haut](#les-quatre-onglets) ; voici les réglages, et un projet sur un téléphone.

| Réglages par catégories : ici, ce avec quoi un projet démarre | Les moteurs de voix, et qui fait quoi : le doublage, la Conversation |
|---|---|
| [![Page des réglages](docs/images/fr/settings-light.png)](docs/images/fr/settings-light.png) | [![Les moteurs de voix](docs/images/fr/settings-voice-light.png)](docs/images/fr/settings-voice-light.png) |
| **Claude Code trouvé sur l'ordinateur : proposé comme traducteur, sur votre abonnement** | **Un projet sur un téléphone** |
| [![Les Réglages proposent Claude Code](docs/images/fr/settings-claude-code-dark.png)](docs/images/fr/settings-claude-code-dark.png) | [<img src="docs/images/fr/workshop-phone-dark.png" alt="La page sur un téléphone : chaque vidéo en carte" width="300">](docs/images/fr/workshop-phone-dark.png) |

Les vidéos de démonstration sont fabriquées sur place (synthèse vocale de Windows sur des [photos Unsplash](docs/demo/backgrounds/CREDITS.md), `docs/demo/videos_demo.py`) : une
narration en français, transcrite par [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like/blob/main/README.fr.md)
et traduite en anglais et en espagnol par une IA locale (Qwen3.6 avec llama.cpp), sans frais. La ligne WEB de la capture est
une vidéo publique de YouTube : seules ses informations sont lues, rien n'est téléchargé. Les captures de la Conversation,
de la table et de la visio montrent la vraie page avec un dialogue écrit d'avance : ni la transcription, ni la traduction, ni la voix
n'y sont celles d'un moteur ; la visio derrière la fenêtre « Sous-titres par-dessus » est un dessin, la fenêtre est la vraie.

## Ce qu'il faut

| Brique | Nécessaire ? | Ce qui est recommandé |
|---|---|---|
| Python 3.12 ou plus, `ffmpeg` et `ffprobe` | Oui | Aucune autre dépendance Python : le service n'utilise que la bibliothèque standard. |
| `yt-dlp` | Pour les adresses seulement | Pour YouTube, un moteur JavaScript récent (Deno, ou Node 22 ou plus). |
| Un serveur de transcription | Oui | **Option 1 (recommandée)** : [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like/blob/main/README.fr.md). Trois commandes avec Docker, pas de carte graphique nécessaire, et il écoute à l'adresse attendue ici par défaut.<br>**Option 2** : tout autre serveur compatible OpenAI qui renvoie les mots avec leurs temps ([contrat](docs/reference.fr.md#serveur-de-transcription--le-contrat)). |
| Un traducteur | Non | Un modèle local (llama.cpp, PolyStrata, Ollama, LM Studio…) : gratuit et privé, plus lent. Ou une API (Claude, ou compatible OpenAI) : rapide, payante, et le texte des sous-titres part chez le fournisseur. |
| Le doublage | Non | Un environnement Python à part, fabriqué depuis Réglages › Installation. Avec Pocket TTS le processeur suffit, sans carte graphique (sept langues). Avec OmniVoice, de préférence une carte graphique NVIDIA (environ 4,3 Go de mémoire vidéo pour le modèle de voix ; essayé sur une carte de 8 Go) ; d'autres matériels sont possibles mais [pas tous essayés](#doublage), et son modèle de voix est sous licence non commerciale (CC BY-NC). |
| La voix traduite (Conversation, visio) | Non | Pocket TTS sur le processeur, sans carte graphique (sept langues), ou OmniVoice sur une carte graphique. Le doublage n'a pas besoin d'être installé. Le modèle de Pocket TTS interdit de cloner une voix sans consentement explicite. |
| L'onglet Visio et écoute (en alpha) | Non | SoundCard (`pip install ".[live]"`) pour écouter le son de l'ordinateur, et un casque. Selon l'usage : un câble audio virtuel (VB-CABLE, Windows) pour dire votre traduction aux autres, Qt (`pip install ".[overlay]"`) pour des sous-titres transparents par-dessus la visio. Essayé sous Windows : [les outils, pas à pas](docs/video-calls.fr.md). |
| L'onglet Autour de la table (en essai) | Non | SoundCard et onnxruntime (`pip install ".[table]"`), un micro, un traducteur assez rapide pour suivre, et deux modèles pour savoir qui parle. [Le guide](docs/table.fr.md). |
| La Conversation sur un téléphone | Non | Une machine de la maison qui reste allumée (un serveur loué devrait convenir aussi : pas essayé), et un accès chiffré jusqu'à elle : un conteneur à côté de Tailscale (le plus court), ou votre nom de domaine, un mandataire et un VPN. [Le guide](docs/phone.fr.md). |

Ce que ça donne, mesuré sur la machine d'essai :

| Quoi | Mesure |
|---|---|
| Transcription (transcription-handy-like, processeur seul) | Environ 16 fois le temps réel sur un portable récent (Core Ultra 9 285H), 7 fois sur un petit serveur domestique (Core i5 de 4e génération). |
| Traduction par un modèle local | Qwen3.6-35B-A3B Q4 avec llama.cpp, sur une RTX 5070 Laptop de 8 Go et 32 Go de RAM : environ 34 jetons/s ; 11 sous-titres en 20 s environ. |
| **Une heure de vidéo en français, sous-titrée puis traduite en anglais par l'API Claude** (Sonnet) | 7 min 27 en tout sur le portable : 3 min 44 de transcription, 3 min 32 de traduction pour 1 410 sous-titres. 63 177 jetons en entrée et 25 619 en sortie, soit **environ 0,38 $** aux tarifs enregistrés dans l'outil (l'estimation affichée avant annonçait 0,43 $). |
| Doublage | OmniVoice : environ 8 min 30 pour 30 min de vidéo (portable Core Ultra 9 285H, carte RTX 5070 de 8 Go) ; sur le processeur seul, environ 30 fois plus lent (18 min pour 38 s de vidéo). Pocket TTS sur le processeur seul (même portable) : environ 30 s pour cette vidéo de 38 s avec sa voix neutre, environ 1 min 20 avec les voix clonées (mesuré dans WSL 2). Mac et cartes AMD : pas mesurés. |
| Traduction et doublage sur la même carte de 8 Go | Ça ne tient pas ensemble : le modèle de traduction occupe 6,1 Go, et la carte est pleine (pic à 7,9 Go) dès que le doublage s'y ajoute. L'outil fait alors tourner une IA à la fois. |

## Les modèles IA

dl-sub-dub ne contient aucun modèle IA : il confie l'écoute, la traduction, la voix et « qui parle » à des modèles que d'autres programmes font tourner, sur cette machine ou ailleurs.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/fr/who-starts-what-dark.svg">
  <img src="docs/images/fr/who-starts-what-light.svg" alt="dl-sub-dub lance lui-même la transcription et les voix ; un gros modèle de traduction est lancé par son propre serveur, avec ou sans superviseur">
</picture>

Les modèles à prendre dépendent de la machine. Une commande la lit et répond, et **Réglages › Installation** montre la même chose sur la page, avec un bouton pour utiliser un serveur de modèle trouvé et un autre pour installer chaque petit modèle (les voix, qui parle) :

```
.venv/bin/python -m subtitles.setup                    # la machine, ce qui manque à chaque onglet, les modèles conseillés ici
.venv/bin/python -m subtitles.setup --measure table    # les moteurs d'un onglet lancés comme l'onglet les lance : les temps, et si la carte graphique les tient
```

[Les modèles IA](docs/models.fr.md) donne l'ensemble conseillé pour chaque sorte de machine (et dit lesquels ont vraiment été essayés), nos mesures, les licences et comment installer chacun.

## Langues prises en charge

Elles dépendent des moteurs que vous branchez, pas de l'outil :

| Étape | Avec les moteurs recommandés | À savoir |
|---|---|---|
| Transcription | Parakeet Ultra, le modèle de transcription-handy-like : 25 langues européennes. | Un autre serveur (Whisper…) en apporte d'autres. |
| Traduction | Celles que connaît votre modèle : très large avec Claude ou un grand modèle local. | La qualité varie selon la paire de langues et le modèle. |
| Doublage | OmniVoice annonce plus de 600 langues sur sa fiche. | Seuls le français et l'anglais ont été essayés. |
| Voix de la Conversation et de la visio | Pocket TTS : sept langues (anglais, français, allemand, espagnol, italien, portugais, néerlandais). OmniVoice : comme le doublage. | Sans voix pour une langue, la traduction reste affichée. |

La page propose sept langues en cases à cocher (français, anglais, allemand, espagnol, italien, portugais, néerlandais) ; toute autre se tape par son code (`pl`, `ru`…).

Une vidéo dans une langue que le moteur de transcription ne connaît pas sort écrite à l'oreille (de l'arabe passé par Parakeet ressemble à de l'italien approximatif). L'outil le mesure et vous prévient avant toute relecture ou traduction ([une langue douteuse](docs/reference.fr.md#relecture-ia-facultative)). Il s'appuie sur de courtes listes de mots fréquents, un fichier par langue, pour les 25 langues de Parakeet ; avec un moteur qui en connaît d'autres, [ajoutez leurs listes](docs/reference.fr.md#les-listes-de-mots-courants).

## Installation

### Avec un agent IA de code

Ouvrez Claude Code, Codex, Cursor ou un autre agent sur la machine qui fera les sous-titres, et collez :

```
Installe et configure dl-sub-dub depuis https://github.com/DamienBecherini/dl-sub-dub sur cette machine.
Suis son fichier AGENTS.md. Réponds-moi en français, et demande-moi avant tout ce qui exige un mot de passe
ou des droits d'administrateur.
```

Il suit [AGENTS.md](AGENTS.md) :

1. il vérifie Python, `ffmpeg` et `yt-dlp` ;
2. il cherche un serveur de transcription déjà lancé, ou propose d'installer transcription-handy-like avec Docker ;
3. il lit la machine (`python -m subtitles.setup` : processeur, mémoire, puces graphiques) et ce qui y tourne déjà ;
4. il vous demande les langues voulues et recommande la façon de traduire, selon votre matériel ;
5. il écrit les réglages avec vous (les clés seulement sous forme de références), puis teste chaque moteur ;
6. il propose les petits modèles qui conviennent à la machine (la voix, le doublage, qui parle), en vous disant d'abord ce que chacun télécharge et sous quelle licence.

Un agent lance des commandes sur votre machine : lisez ce qu'il propose avant d'accepter.

### À la main

**1. Lancez un serveur de transcription.** Le [démarrage rapide de transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like/blob/main/README.fr.md#démarrage-rapide-sur-votre-ordinateur) tient en trois commandes avec Docker.

**2. Installez l'outil.**

```
git clone https://github.com/DamienBecherini/dl-sub-dub.git
cd dl-sub-dub
python -m venv .venv
.venv/bin/pip install .             # Windows : .venv/Scripts/python -m pip install .
.venv/bin/python -m subtitles.web --open
```

Sous Windows, dans toutes les commandes de cette page, `.venv/bin/python` s'écrit `.venv/Scripts/python`.

**3. Vérifiez la connexion.** Sur la page, ouvrez les **Réglages** (la roue dentée en haut à droite), **Transcription**, puis cliquez sur **Tester** à côté du serveur.

**4. Faites vos premiers sous-titres.** Collez l'adresse d'une vidéo ou le chemin d'un fichier, cliquez sur **Ajouter**, puis sur **Lancer** en bas. Le fichier `.srt` apparaît à côté de la vidéo.

**5. Voyez ce que votre machine pourrait faire tourner.** `.venv/bin/python -m subtitles.setup` lit la machine (processeur, mémoire, puces graphiques), puis dit quels modèles lui sont conseillés et ce que chaque onglet a de prêt (`--help` donne ses options). **Réglages › Installation** montre la même chose dans la page, et installe les petits modèles (la voix traduite, le doublage, qui parle) après vous avoir dit leur taille et leur licence.

### Désinstaller

1. Arrêtez le service. Si vous avez créé le raccourci de l'application, enlevez-le d'abord : `.venv/bin/python -m subtitles.app --shortcut remove`. Puis supprimez le dossier d'installation (il contient l'environnement `.venv`).
2. Supprimez le dossier des réglages : `%LOCALAPPDATA%\subtitles` sous Windows, `~/.config/subtitles` ailleurs (réglages, historique, vitesses mesurées, vos listes de mots courants, miniatures, taille et mémoire de la fenêtre de l'application ; `models`, ce que **Réglages › Installation** a installé : un environnement Python et les modèles, plusieurs Go ; `table-voices.json`, les empreintes des voix gardées par l'onglet Autour de la table, sauf si `voices_dir` les met ailleurs), et le dossier des données choisi dans les Réglages si vous l'avez déplacé (voir `location.json` dans ce premier dossier).
3. Supprimez le dossier de travail `.work` du dossier de sortie (par défaut `~/Videos/subtitles`). À côté, `Conversations` et `Table` contiennent les conversations et les tables que vous avez choisi de garder : elles sont à vous, rien ne les supprime.
4. Dans les dossiers de vos projets, `dl-sub-dub.project.json` et `subtitles.glossary.json` peuvent partir. Les vidéos, les `.srt`, les `.vtt` et les MKV sont à vous : rien ne les supprime.
5. Si vous aviez installé le doublage ou une voix : installés depuis la page, leur environnement Python et leurs modèles sont dans le dossier `models` de l'étape 2 ; fait à la main, l'environnement est là où vous l'avez fait. Dans les deux cas, ce que les moteurs téléchargent à leur premier usage reste dans `~/.cache/huggingface/hub` (WavLM ; Pocket TTS, environ 220 Mo par langue ; OmniVoice, environ 3 Go, quand son moteur a été écrit à la main avec le nom du modèle) et `~/.cache/torch/hub` (demucs).
6. Le serveur de transcription se retire à part (`docker compose down` dans son dossier, voir son README), et un serveur MCP déclaré se retire dans votre assistant (`claude mcp remove dl-sub-dub`).
7. La Conversation sur un téléphone, si vous l'avez installée ([docs/phone.fr.md](docs/phone.fr.md)) : sur cette machine, son service et son dossier ; dans un conteneur, `docker compose down` dans `docker/`, puis son dossier `data/` et ses volumes Docker.

### Mettre à jour

```
git pull
.venv/bin/pip install .             # pip copie le code dans l'environnement : à refaire après chaque git pull
```

## Brancher les moteurs

Tout se règle dans les **Réglages** de la page ; chaque moteur a un bouton **Tester**, et un **?** explique chaque champ.

### Transcription

Dans **Réglages › Transcription**, donnez l'adresse du serveur (par défaut `http://127.0.0.1:8000`, celle de transcription-handy-like) et, s'il en demande une, sa clé. Vous pouvez en déclarer plusieurs, par exemple un sur un serveur de la maison et un sur ce PC, et choisir celui par défaut.

### Traduction

Dans **Réglages › Traduction**, ajoutez un traducteur :

| Traducteur | Type | Adresse | À savoir |
|---|---|---|---|
| Modèle local avec llama.cpp | `openai` | `http://127.0.0.1:8080` | L'adresse de base, sans `/v1`. |
| Modèle local avec Ollama | `openai` | `http://127.0.0.1:11434` | Le modèle est déchargé avant un doublage. |
| API Claude | `claude` | (aucune) | Lancez d'abord `.venv/bin/pip install ".[claude]"`. Payant : le projet s'arrête après la transcription pour afficher le coût. |
| Claude Code, sur votre abonnement Claude | `claude_code` | (aucune) | Claude Code installé sur cette machine et connecté avec un abonnement Claude : pas de clé API, rien de facturé, l'usage compte dans les limites de l'abonnement. Les Réglages le proposent quand il est trouvé. Voir [la référence](docs/reference.fr.md#relecture-ia-facultative). |
| Autre API compatible OpenAI (OpenAI, Mistral, Groq…) | `openai` | Celle du fournisseur | Payant, même pause avant la traduction. |

[Les modèles IA](docs/models.fr.md) dit quel modèle local prendre selon la carte graphique et la mémoire, avec nos mesures.

### Clés d'API

Elles ne sont jamais saisies ni affichées : le champ « Clé » est une référence, et une valeur en clair est refusée à l'enregistrement.

| Référence | Sens |
|---|---|
| `env:<NOM>` | Une variable d'environnement. |
| `file:<chemin>` | Un fichier qui contient la clé, hors du dépôt. |
| `sops:<fichier>#<NOM>` | Déchiffrée au moment de l'usage, si sops est installé. |

### Doublage

Le doublage tourne dans un environnement Python à part. **Réglages › Installation** le fabrique (le bouton **Installer** à côté d'OmniVoice ou de Pocket TTS ; il dit d'abord la taille et la licence, puis écrit les réglages ; un modèle que vos réglages ont déjà, installé autrement, à la main ou dans WSL, est dit **déjà réglé** à la place). Essayé sous Windows sans WSL et sous Linux dans WSL 2, avec une carte NVIDIA et tel qu'une machine sans carte l'installe (PyTorch sans CUDA) ; écrit aussi pour macOS, pas essayé là. À la main, depuis le dossier de dl-sub-dub, c'est (`-c` donne à chaque paquet la version avec laquelle l'installeur a été essayé : pris à leur plus récente, certains ne fonctionnent plus ensemble) :

```
python3 -m venv ~/dl-sub-dub-dubbing/.venv
~/dl-sub-dub-dubbing/.venv/bin/pip install -c subtitles/models-constraints.txt omnivoice demucs soundfile num2words
~/dl-sub-dub-dubbing/.venv/bin/pip install -c subtitles/models-constraints.txt pocket-tts          # facultatif : Pocket TTS, sur le processeur (7 langues) : la voix de l'onglet Conversation, et un doublage sans carte graphique
```

L'outil choisit seul où calculer : une carte graphique NVIDIA s'il y en a une, sinon la puce d'un Mac Apple Silicon, sinon le processeur (réglage **Appareil de calcul**, dans Réglages › Voix). Tout n'a pas pu être essayé :

| Matériel | Ce qu'il faut faire | État |
|---|---|---|
| Carte NVIDIA, sous Windows | **Réglages › Installation**. À la main : d'abord PyTorch avec CUDA depuis l'index de PyTorch (`pip install torch` seul donne sous Windows une version sans carte graphique), puis les deux commandes ci-dessus ; ou tout dans WSL 2. | **Essayé** des deux façons : 29 s pour une vidéo de 37 s sans WSL ; dans WSL 2, 36 s pour une vidéo de 38 s et 8 min 30 pour 30 min. |
| Carte NVIDIA, sous Linux | Les deux commandes ci-dessus. | Essayé au travers de WSL 2, qui est un vrai Linux ; pas sur un Linux installé seul. |
| Processeur seul (aucune carte) | Prendre Pocket TTS : **Installer** à côté de lui dans Réglages › Installation, qui en fait la voix du doublage. | **Essayé** avec Pocket TTS : environ 30 s pour la même vidéo de 38 s, avec sa voix neutre (Core Ultra 9 285H). OmniVoice y marche aussi, mais environ 30 fois plus lentement (18 min pour cette vidéo) : pour un essai, pas pour une série. |
| Mac Apple Silicon | Rien de plus : PyTorch utilise la puce Apple (MPS). | **Pas essayé.** Le moteur de voix le prévoit ; le service lui-même n'a pas été essayé sur macOS non plus. |
| Carte AMD, sous Linux | Installer la version de PyTorch pour ROCm à la place de celle par défaut, puis choisir « Carte graphique (CUDA) ». | **Pas essayé.** |
| Carte AMD ou Intel, sous Windows | Pas de voie simple à notre connaissance : il reste le processeur. | Pas essayé. |

**Vous avez essayé l'un de ces matériels, ou un autre ?** Dites-moi ce que ça donne en [ouvrant un ticket](https://github.com/DamienBecherini/dl-sub-dub/issues/new?template=dubbing-hardware.md) (un compte GitHub gratuit suffit) : la machine, le système, le temps pour une vidéo courte, le message d'erreur s'il y en a un. Je mettrai ce tableau à jour.

Installé depuis la page, les réglages sont déjà écrits. À la main : dans **Réglages › Moteurs › Voix**, donnez au moteur OmniVoice sa commande (le Python de cet environnement) et son modèle (`k2-fsa/OmniVoice`, téléchargé au premier doublage, environ 3 Go), et choisissez-le sous **Qui fait quoi › Doublage des vidéos**. Si l'environnement est dans WSL, la commande est `wsl -d <distribution> -- <chemin>/.venv/bin/python`, et vous cochez WSL.

- **Licences.** Le code d'[OmniVoice](https://github.com/k2-fsa/OmniVoice) est sous Apache 2.0, mais son modèle pré-entraîné est sous **CC BY-NC : usage non commercial**. Son tokenizer audio est sous la licence communautaire Boson Higgs Audio 2. Pocket TTS : son code est sous MIT ; son modèle de clonage de voix sous CC BY 4.0, donné une fois ses conditions acceptées sur Hugging Face, qui interdisent de cloner une voix sans consentement explicite et licite.
- **Une voix neutre, sauf accord des personnes entendues.** Par défaut, une voix neutre dit la traduction, quel que soit le moteur. **Cloner les voix d'origine**, dans les réglages d'un projet (toujours visible au-dessus de sa liste, les autres réglages repliés), dit que vous avez l'accord des personnes entendues : une voix est une donnée personnelle, et cet accord est sous votre responsabilité. Une vidéo peut faire autrement que son projet, dans son onglet Doublage, et la ligne de chaque vidéo dit la voix qu'aura son doublage. En ligne de commande : `--clone-voices`.
- **Pocket TTS, sans carte graphique.** Choisissez-le pour « Doublage des vidéos » dans Réglages › Voix (l'installeur le fait quand aucun autre moteur ne double). Il parle sept langues et ne règle pas la durée d'une phrase : une phrase trop longue pour son sous-titre est dite jusqu'à 1,35 fois plus vite, et le journal compte celles qui débordent encore sur la suivante. Sa voix neutre ne demande aucun compte. Pour cloner une voix, la machine doit être connectée à un compte Hugging Face qui a accepté les conditions de `kyutai/pocket-tts` : là où le clonage est demandé, la page dit laquelle des deux étapes manque, avec son lien, un champ pour le jeton (remis à l'environnement du moteur ; dl-sub-dub ne le garde nulle part) et un bouton pour vérifier à nouveau. En attendant, la voix neutre parle.
- **Vos droits.** Un clonage de voix suppose le droit d'utiliser la voix et le contenu d'origine.
- **Un modèle de traduction sur la même carte.** **Vérifier la carte graphique**, dans les réglages d'un projet, mesure si les deux tiennent ensemble ; sinon l'outil libère la carte avant le doublage ([détail](docs/reference.fr.md#un-modèle-de-traduction-sur-la-même-carte-graphique)).

## S'en servir

### La page

```
.venv/bin/python -m subtitles.web --open   # http://127.0.0.1:4420/
```

**En application**, dans sa propre fenêtre avec son icône, sans terminal : installez avec `".[app]"` au lieu de `.`
(cela ajoute [pywebview](https://pywebview.flowrl.com/)), puis créez le raccourci une fois :

```
.venv/bin/pip install ".[app]"                   # Windows : .venv/Scripts/python -m pip install ".[app]"
.venv/bin/python -m subtitles.app --shortcut     # ajoutez « desktop » pour le Bureau aussi, « remove » pour les enlever
```

- **Windows** : « dl-sub-dub » dans le menu Démarrer (clic droit, **Épingler à la barre des tâches** pour l'épingler).
  **Linux** : dans le menu des applications ; la fenêtre a besoin de GTK ou de Qt (voir
  l'[installation de pywebview](https://pywebview.flowrl.com/guide/installation.html), pas essayé), sans eux la page
  s'ouvre dans le navigateur. **macOS** : pas de
  raccourci, `python -m subtitles.app` ouvre la fenêtre (pas essayé).
- Un clic démarre le service s'il ne tourne pas, et ouvre la fenêtre ; un second clic la ramène au premier plan.
- Fermer la fenêtre arrête le service dès que son travail est fini : un projet qui tourne va jusqu'au bout sans la
  fenêtre. Un service démarré autrement (à la main, au démarrage de la machine) est utilisé et laissé en marche.
- La fenêtre a sa propre mémoire (thème, vue) : choisissez le thème une fois dedans. Sa taille et sa place sont gardées.

La page s'ouvre sur ses quatre onglets. **Vidéos et fichiers**, le premier : ajoutez des vidéos, cochez les langues, cliquez sur **Lancer**. Le reste se découvre sur place : chaque réglage a un **?** qui l'explique, et chaque icône d'état dit ce qu'elle signifie au survol ou d'un toucher. Chaque vidéo a aussi son bouton et son menu **▾**, pour lancer une ou plusieurs de ses étapes sans toucher aux autres.

**Donner mon avis**, dans l'en-tête et en bas de la page : une note sur cinq, un avis, un bug ou une idée, tout est facultatif. L'outil n'envoie rien : vous ouvrez un ticket GitHub déjà rempli (public, avec un compte), envoyez un e-mail (sans compte) ou copiez le texte, et vous voyez avant ce qui sera envoyé. Rien de votre travail n'est joint (ni vidéo, ni projet, ni chemin) ; les informations techniques (système, Python, les sortes de moteurs) seulement si vous cochez la case. Une faille de sécurité se signale en privé, jamais dans un ticket public. Le bouton de l'en-tête peut être masqué (Réglages, Application) ; il reste en bas.

### L'onglet Conversation

Quelqu'un en face de vous qui parle une autre langue.

- **Chacun son tour** : chacun parle en gardant son bouton appuyé (ou la barre d'espace pour vous, Entrée pour l'autre) ; relâchée, la phrase est transcrite et traduite.
- **À l'écran** : la dernière phrase en grand, dans la langue de celui qui écoute, les précédentes en petit au-dessus dans le même fil ; un bouton par personne en bas (le vôtre à gauche, le sien à droite, chaque personne dans une couleur) ; **Plein écran** sur un ordinateur si vous le voulez.
- **Les moteurs** : le micro est celui du navigateur ; le serveur de transcription et le traducteur sont ceux des réglages (un payant seulement avec votre accord, son coût affiché avant).
- **Ce qui est gardé** : la conversation en `.txt` si vous le voulez, et ses sons aussi si vous le demandez ; ▶ devant un nom fait réécouter un tour. À la fin, un bouton à côté de chaque son le partage vers une autre application (une messagerie…), ou l'enregistre.
- **La voix** : la traduction peut être dite à voix haute, avec la voix de celui qui a parlé, clonée sur ce qu'il vient de dire. Les moteurs sont ceux de Réglages › Moteurs › Voix : OmniVoice, le moteur du doublage, sur une carte graphique ; Pocket TTS sur le processeur, en sept langues, seul ou quand la carte ne peut pas (le doublage n'a pas besoin d'être installé). La voix de la personne en face n'est clonée que si elle est d'accord (une case de l'écran de départ) ; sinon la sienne est une voix neutre.

**Sur un téléphone.** dl-sub-dub fonctionne de deux façons : sur votre ordinateur, toute la page, ouverte par cet ordinateur seulement (par défaut) ; ou sur une machine de la maison qui reste allumée, l'onglet Conversation seul, ouvert depuis un téléphone ou une tablette et installé sur son écran d'accueil comme une application. La seconde façon est un réglage de la machine qui fait tourner le service (`[web] only = "conversation"`), derrière un mandataire qui ajoute le HTTPS et la connexion, joint par un VPN ; ou, plus court, dans un conteneur à côté de Tailscale, qui fournit d'un coup le VPN, le nom et son certificat (un compte chez un tiers, et pas de connexion sur la page). Toute l'installation, pas à pas, telle qu'elle a été essayée sur un petit serveur de maison et un téléphone Android : [docs/phone.fr.md](docs/phone.fr.md).

### L'onglet Autour de la table

Plusieurs personnes autour de vous parlent une autre langue : le micro de l'ordinateur écoute sans interruption, chaque phrase est une bulle, puis sa traduction, une couleur par personne. **En essai** : sous Windows seulement, avec des enregistrements, pas encore autour d'une vraie table. Il demande sa propre installation : [docs/table.fr.md](docs/table.fr.md).

### L'onglet Visio et écoute

Une réunion, une vidéo, une conférence, sous-titrées et traduites pendant que ça parle. **En alpha** : essayé sous Windows seulement, et pas encore dans une vraie réunion à plusieurs.

- **Avant de lancer** : votre langue et celle des autres, et ce qui est écouté : votre micro (ce que vous dites, traduit pour les autres) et le son de l'ordinateur (la sortie où joue l'application de visio ou la vidéo) ; l'un ou l'autre peut être laissé de côté. C'est le service qui écoute, pas la page (SoundCard, `pip install ".[live]"`) : la page peut être réduite ou fermée sans rien arrêter. Les deux écoutés : mettez un casque, sinon votre micro capte les autres sur les haut-parleurs.
- **Chaque phrase** : coupée aux silences, transcrite, affichée aussitôt, puis traduite dans la langue de celui qui écoute. Mesuré avec Parakeet sur le PC et Claude Code : la phrase affichée 0,4 à 0,7 s après sa fin, sa traduction finie 1,0 à 1,3 s après cette fin.
- **Sous-titres par-dessus** : ce que disent les autres, traduit, dans une petite fenêtre gardée au-dessus des autres, celle de la visio comprise ; son fond est transparent avec Qt (`pip install ".[overlay]"`).
- **Les voix, en option** : votre traduction dite aux autres avec votre voix clonée, par un micro virtuel (VB-CABLE) ; la leur dite dans votre casque, avec une voix neutre, ou avec leur voix seulement s'ils sont d'accord.
- **Ce qui est gardé** : le texte, dans les deux langues, en `.txt` si vous le voulez ; le son, jamais.

**À venir** : vos paroles traduites incrustées sur votre webcam, par la caméra virtuelle d'OBS, pour que les autres les lisent ; l'enregistrement d'une visio, avec un voyant « enregistrement en cours » incrusté de la même façon ; un onglet du navigateur comme source.

Les outils à installer, pas à pas : [docs/video-calls.fr.md](docs/video-calls.fr.md) ; tout le détail : [la référence](docs/reference.fr.md#visio-et-écoute).

### La ligne de commande

```
.venv/bin/python -m subtitles "https://www.youtube.com/watch?v=…"
.venv/bin/python -m subtitles "ma video.mp4" --languages fr,de
.venv/bin/python -m subtitles "D:/Séries/Saison 1"                      # tout un dossier, repris après une coupure
.venv/bin/python -m subtitles "https://youtu.be/…" "D:/Séries/Saison 1" --stages dl,sub,dub   # les étapes de la page
```

Toutes les options sont dans la [référence](docs/reference.fr.md#ligne-de-commande).

### Un assistant IA (MCP)

Un assistant sans terminal (Claude Desktop, Claude Code, un assistant vocal…) peut piloter dl-sub-dub par
[MCP](https://modelcontextprotocol.io) : « sous-titre et double l'épisode 9 », « où en est mon projet ? ». Le serveur MCP
est une fine couche par-dessus l'API ci-dessous, en bibliothèque standard seulement ; le service web doit tourner, et la
page et l'assistant voient les mêmes projets.

```
.venv/bin/python -m subtitles.mcp_server        # stdio ; Windows : .venv/Scripts/python -m subtitles.mcp_server
claude mcp add dl-sub-dub -- <dossier d'installation>/.venv/bin/python -m subtitles.mcp_server     # Claude Code
```

Pour Claude Desktop, la même commande dans `claude_desktop_config.json` (`"command"` : le Python de `.venv`, `"args"` :
`["-m", "subtitles.mcp_server"]`). Un autre port : la variable `DL_SUB_DUB_URL` (`http://127.0.0.1:4420` par défaut).

Outils : `service_status`, `list_projects`, `project_status` (chaque vidéo, l'état de chaque étape, l'estimation d'une
traduction payante qui attend), `new_project` (adresses, fichiers, dossiers, listes `.txt` ; pas lancé sauf demande),
`add_videos`, `open_project`, `run_project`, `run_video` (les étapes d'une vidéo l'une après l'autre), `cancel_video`,
`approve_translation`, `pause_project`, et `get_transcript`, `transcript_status`, `cancel_transcript` pour le texte d'une
vidéo d'un site sans projet ([plus bas](#pour-dautres-programmes--le-texte-dune-vidéo) ; ils demandent un jeton, donné au
serveur MCP par la variable `DL_SUB_DUB_TOKEN`, une référence comme `file:<le fichier du jeton>`). Une traduction payante s'arrête toujours pour montrer son coût, et une vidéo
dont la langue est douteuse attend aussi : l'assistant doit vous demander avant `approve_translation`. **Seulement pour des vidéos, et des voix, que vous avez le droit
d'utiliser.**

L'assistant peut aussi relire lui-même une vidéo (« relis l'épisode 3 et corrige ce qui a été mal entendu », « la
traduction anglaise tient-elle debout ? ») : `get_subtitles` lui donne les sous-titres d'une vidéo, numérotés, dans la
langue parlée ou une traduction avec l'original sous chaque ligne ; `propose_corrections` envoie les lignes à corriger,
qui arrivent dans la page comme celles de la relecture IA et y attendent votre décision (rien n'est appliqué sans
elle) ; `pending_corrections` dit ce qui attend encore. Une fois décidé, l'étape Sous-titres de la vidéo, relancée,
applique les corrections et retraduit les lignes changées. Il relit la transcription, dans sa langue : il lit une
traduction mais ne corrige pas ses lignes.

### Pour d'autres programmes : le texte d'une vidéo

Un agent, un assistant ou un script peut demander le texte d'une vidéo d'un site (YouTube, Arte, Dailymotion, Vimeo, les
instances PeerTube que vous ajoutez), avec l'heure de chaque ligne, dans sa langue parlée : les sous-titres écrits sur le
site, sinon ceux qu'il génère, sinon son son transcrit par votre serveur. Rien n'est traduit, aucun projet n'est créé.
Le premier client est [vault-watch-agent](https://github.com/DamienBecherini/vault-watch-agent), un agent qui tient à
jour un guide Obsidian : il lit une conférence pour y chercher ce qui concerne le guide.

Chaque programme a son propre jeton ; le service ne montre que le fichier qui le contient, dont le programme lit la
référence (`file:…`) :

```
.venv/bin/python -m subtitles.web --token-add vault-watch-agent      # Windows : .venv/Scripts/python
```

ou Réglages > Autres programmes, qui montre aussi la demande en cours (avec **Arrêter**), les dernières demandes, et ce
que les programmes peuvent demander : les sites permis, le travail le plus long (60 min de transcription estimée), un quota par programme (20
demandes par heure, 100 par jour), le cache des textes. Ils n'utilisent jamais vos comptes (pas de cookies) ni vos
options yt-dlp, une adresse de votre machine ou de votre réseau local est refusée, et une seule demande tourne à la
fois : si la page travaille, une demande qui a besoin du serveur de transcription finit `busy` au lieu d'attendre, et
pendant qu'elle transcrit, une tâche de la page attend son tour. Le contrat (routes, champs, états, codes d'erreur, un
exemple) est dans la [référence](docs/reference.fr.md#pour-dautres-programmes--le-texte-dune-vidéo) ; ce qu'il protège,
dans [Sécurité](SECURITY.fr.md#autres-programmes). **Seulement pour des vidéos que vous avez le droit d'utiliser.**

### L'API

L'interface web s'appuie sur une API JSON locale, sur `http://127.0.0.1:4420`, utilisable aussi par des scripts. Elle n'a
pas d'authentification : par défaut elle n'écoute que sur la machine elle-même (sauf la Conversation sur un téléphone, où un mandataire connecte l'utilisateur : [docs/phone.fr.md](docs/phone.fr.md)), et refuse les requêtes envoyées par d'autres sites ouverts dans le navigateur (en-têtes `Origin`, `Host` et `Sec-Fetch-Site` vérifiés, voir [Sécurité](SECURITY.fr.md) ; `curl` et les scripts sont acceptés). Un corps est du JSON et le dit (`Content-Type: application/json`, sinon 415). Les messages d'erreur suivent l'en-tête `X-Language` (`fr`, `en`). Chaque route est une fonction marquée `@route` dans `subtitles/web/routes/` (un fichier par famille d'adresses), avec les champs attendus dans sa docstring.

| Requête | Rôle |
| --- | --- |
| `POST /api/tasks` `{source, languages?, translator?, transcription?, output_dir?, pause?, spend_agreed?}` | une vidéo (fichier ou adresse) → tâche ; un traducteur payant attend `…/translate` sauf si `spend_agreed` vaut true |
| `GET /api/tasks/<id>?since=N` | état, étape en cours, lignes du journal à partir de N |
| `POST /api/tasks/<id>/translate` `{translator?, languages?}` | suite d'une tâche en pause avant la traduction |
| `POST /api/tasks/<id>/language` `{engine?}` | demande à un modèle quelle langue est parlée dans une vidéo en pause parce que sa transcription est douteuse → `{code, engine, name}` |
| `POST /api/folder` `{path}` puis `GET /api/folder/<id>?videos=1` | inventaire des vidéos d'un dossier |
| `POST /api/youtube` `{url}` | titre et durée d'une adresse de vidéo, ou la playlist qu'elle désigne, sans rien télécharger |
| `POST /api/playlist` `{url}` puis `GET /api/playlist/<id>` | télécharger toute une playlist dans un dossier, à ouvrir ensuite avec `/api/folder` |
| `POST /api/sources` `{entries}` | ce qu'ajoute Sélection : les vidéos d'adresses, playlists, fichiers, dossiers et listes, sans rien télécharger |
| `POST /api/projects` `{items: [{source, language?}], stages?, title?, settings?: {languages?, translator?, review?, spend_agreed?…}, location?: {base, named}, start?}` | un projet : ses vidéos (fichiers ou adresses), ses étapes, ses réglages ; `start` le lance aussitôt |
| `GET /api/projects`, `GET /api/projects/<id>`, `GET /api/projects/<id>/events` | les projets ouverts ; le résumé de l'un (`state`, `phase`, `step` de la vidéo en cours, comptes, temps restant, chaque vidéo avec ses étapes et ce qu'on peut en faire), ou le même envoyé à chaque changement (Server-Sent Events) |
| `POST /api/projects/load` `{file}` puis `POST /api/projects/<id>/resume` | reprendre d'après un `dl-sub-dub.project.json` (ou un ancien `subtitles.batch.json`) |
| `POST /api/projects/<id>/suspend`, `stop`, `cancel`, `translate` | piloter un projet (`suspend` : après la vidéo en cours ; `stop` : tout de suite, la vidéo revient dans la liste ; `translate` `{translator?, languages?, review?, review_engine?}` : l'accord pour la relecture IA et la traduction qui attendent) |
| `GET /api/projects/<id>/estimate`, `GET /api/projects/<id>/review`, `POST /api/projects/<id>/validate` `{decisions?, lines?, undo?}` | ce que coûteraient les vidéos qui attendent (relecture IA, traduction) et celles dont la langue est douteuse (`doubts`) ; ce que la relecture IA propose (noms, lignes de chaque vidéo) et ce qu'elle a appliqué sans demander quand le projet le demande (`applied`) ; vos décisions, et les corrections appliquées que vous annulez (`undo`) |
| `POST /api/projects/<id>/location` `{title?, base?, named?}` | renommer le projet ; le déplacer tant que rien n'a commencé |
| `POST /api/projects/<id>/start` `{stages?, only?}` (sans `stages` : les étapes cochées), `/select`, `/settings`, `/items/<item>/run` `{stage}` (ou `{stages}` : l'une après l'autre), `/items/<item>/cancel` | lancer des étapes, cocher, réglages, une vidéo une étape (ou plusieurs à la suite) |
| `GET /api/projects/<id>/items/<item>/log` | le journal du téléchargement d'une vidéo |
| `GET /api/health` | occupé ou non, activité, temps restant ([référence](docs/reference.fr.md#le-service)) |
| `POST /api/transcripts` `{url, language?, fresh?}`, `GET /api/transcripts/<id>`, `POST /api/transcripts/<id>/cancel` | le texte d'une vidéo pour un autre programme, avec son jeton ([contrat](docs/reference.fr.md#pour-dautres-programmes--le-texte-dune-vidéo)) |
| `GET /api/agents`, `POST /api/agents/<id>/stop`, `POST /api/agents/token` `{name}`, `POST /api/agents/revoke` `{name}` | pour la page : la demande d'un programme en cours, les jetons (jamais leur valeur), le journal ; arrêter une demande, créer ou révoquer un jeton |
| `GET /api/about` | la version, le dépôt, et ce que « Donner mon avis » peut joindre : système, Python, les sortes de moteurs (jamais une adresse) |

```
curl -s -X POST localhost:4420/api/projects -H "Content-Type: application/json"   -d '{"items": [{"source": "D:/Séries/S1/e01.mkv"}], "settings": {"languages": ["fr"], "spend_agreed": true}, "start": true}'
curl -s localhost:4420/api/projects/<id>
```

## Bon à savoir

- **Le coût avant la dépense.** Avec un traducteur payant, le projet s'arrête après la transcription et affiche les jetons et le prix par modèle ; une vidéo lancée seule depuis sa ligne s'arrête de la même façon, et son bouton montre d'abord son coût. Le doublage ne lance jamais une traduction de lui-même.
- **Une langue que le moteur ne connaît pas.** Quand une transcription ressemble peu à sa langue, la vidéo attend avec un avertissement avant toute relecture ou traduction, même gratuite : vous l'annulez, vous demandez à un modèle quelle langue il entend, ou vous continuez quand même.
- **Rien n'est refait.** Une étape dont le résultat existe sur le disque est sautée. Un projet reprend après une coupure, un téléchargement arrêté reprend où il en était, un doublage arrêté garde les phrases déjà faites, et changer une langue ou la mise en forme ne retranscrit pas.
- **Deux ordres de travail.** Étape par étape (toutes les vidéos passent une étape, puis la suivante : le coût de toutes les traductions avant d'en payer une) ou vidéo par vidéo (une première vidéo finie plus tôt).
- **Vos retouches sont gardées.** Un `.srt` modifié à la main n'est pas écrasé ; le doublage et le MKV utilisent votre version.
- **Les noms propres et les mots mal entendus.** La transcription déforme souvent les noms et les mots rares, et invente parfois une phrase pendant un silence. La relecture IA facultative (les noms seuls, ou chaque sous-titre ; par Claude, un modèle local ou une API compatible OpenAI) propose des corrections, et rien n'est corrigé sans votre validation. Pour une vidéo dans une langue que vous ne lisez pas, un projet peut appliquer de lui-même les corrections que le modèle dit sûres (une case sous sa relecture IA, décochée par défaut) : jamais une ligne supprimée, le reste attend votre décision, et ce qui a été appliqué est listé et s'annule. Un petit modèle local en laisse passer plus qu'un grand, et se trompe aussi avec assurance.
- **Les répliques courtes d'un dialogue.** Une phrase trop courte pour bien cloner une voix n'est complétée que par des répliques proches de la même personne, reconnue par un modèle de reconnaissance du locuteur (WavLM, 380 Mo, téléchargé au premier doublage) : un homme ne prend pas la voix de la femme qui lui répond.
- **L'original est respecté.** Le MKV est créé à côté de la vidéo, sans réencodage. Une option le met à sa place ; l'original part alors à la corbeille.
- **Un fichier téléchargé garde son adresse.** Ajouté plus tard à un autre projet, il propose encore les pistes audio et les sous-titres de son site (onglet Téléchargement de sa ligne), et coller son adresse dans ce projet ne le télécharge pas une seconde fois.
- **Les noms de fichiers.** Une vidéo téléchargée porte son titre. Les caractères qu'un disque refuse sont remplacés par yt-dlp, et un titre trop long pour un nom de fichier est raccourci.
- **Le service s'arrête seul** après 60 minutes sans activité (réglable) ou, démarré par l'application, une fois sa fenêtre fermée ; un travail en cours n'est jamais interrompu.
- **Ce qui sort de votre machine.** Rien, sauf ce que vous choisissez : les sites des vidéos (yt-dlp), l'audio vers votre serveur de transcription s'il est sur une autre machine, le texte des sous-titres vers une API de traduction si vous en utilisez une, et le téléchargement des modèles de voix (doublage, voix traduite). Pas de télémétrie ; le service n'écoute que sur `127.0.0.1`, sauf si vous l'installez pour un téléphone ([Sécurité](SECURITY.fr.md)).
- **Où sont vos données.** Les réglages dans `config.json` du dossier utilisateur (`%LOCALAPPDATA%\subtitles` sous Windows, `~/.config/subtitles` ailleurs, ou le dossier choisi dans Réglages > Dossiers) ; chaque projet dans un `dl-sub-dub.project.json` de son dossier ; les fichiers de travail dans `.work` du dossier de sortie.

## Dépannage

| Ce que vous voyez | Ce qu'il faut regarder |
|---|---|
| « Le service dl-sub-dub ne répond pas » | Il s'est arrêté (seul après 60 min, ou fermé) : relancez `python -m subtitles.web`, ou cliquez sur le raccourci de l'application. |
| **Tester** échoue pour la transcription | Le serveur est-il lancé, à la bonne adresse ? Un serveur qui ne renvoie que des segments, sans les mots horodatés, est refusé. |
| Un téléchargement YouTube échoue | Mettez yt-dlp à jour (la page le propose quand il est ancien) et vérifiez son moteur JavaScript (Deno, ou Node 22 ou plus). |
| « Téléchargements en attente : yt-dlp ne sait pas résoudre le défi de YouTube » | YouTube a changé son lecteur : le téléchargement serait bridé ou dans un format moins bon. **Mettre à jour et reprendre** ; si yt-dlp était déjà à jour, le correctif n'est pas encore sorti : réessayez plus tard, ou **Continuer quand même**. |
| Une vidéo demande un compte | Ajoutez `--cookies-from-browser firefox` (ou votre navigateur) dans **Réglages › Téléchargements**. |
| « Langue douteuse » sur une vidéo | Le moteur de transcription ne connaît probablement pas la langue parlée (Parakeet : 25 langues européennes) et l'a écrite à l'oreille : annulez la vidéo, ou prenez un moteur qui connaît cette langue. Si votre moteur la connaît, c'est sa [liste de mots courants](docs/reference.fr.md#les-listes-de-mots-courants) qui manque. |
| Un sous-titre apparaît alors que personne ne parle | Le modèle de transcription a « entendu » des mots dans un bruit, une foule ou une musique. Supprimez ce sous-titre dans le `.srt` de chaque langue : vos retouches sont gardées, et un nouveau doublage ne le dira plus. |
| Le doublage manque de mémoire, ou devient très lent | Choisissez « Une IA à la fois » (réglages du projet, Carte graphique), ou lancez **Vérifier la carte graphique**. |
| transcription-handy-like sans Docker sous Windows : `WinError 4551` | Le contrôle intelligent des applications bloque ses bibliothèques : utilisez Docker. |

## Limites

- Les sites qui demandent un compte ont besoin de vos cookies (une option de yt-dlp).
- Le doublage n'a été essayé qu'avec une carte graphique NVIDIA (OmniVoice) et sur processeur seul (Pocket TTS ; OmniVoice y est environ 30 fois plus lent). Sur un Mac Apple Silicon ou une carte AMD, il devrait fonctionner mais je n'ai pas pu le vérifier : [dites-moi](#doublage). Le modèle de voix d'OmniVoice n'autorise pas l'usage commercial.
- Les sous-titres valent ce que vaut la transcription.
- L'onglet Visio et écoute n'a été essayé que sous Windows, et la Conversation sur un téléphone qu'avec un téléphone Android (Chrome).
- **Où il a tourné.** L'outil entier sous Windows 11, et sous Linux dans WSL 2. Sur un Linux à part entière, seulement la Conversation pour un téléphone (Debian, installée à la main et dans un conteneur) : les autres onglets, le doublage et la fenêtre de l'application n'y ont pas été essayés. **Rien n'a jamais été essayé sous macOS** : le code le prévoit (la puce d'un Mac, ses boîtes de dialogue), et les tests ne tournent que sous Linux et sous Windows.
- La page et les messages existent en français et en anglais ; [ajouter une langue](docs/reference.fr.md#langues-de-linterface) tient en un fichier JSON.

## Pour aller plus loin

- [Référence](docs/reference.fr.md) : la chaîne d'une vidéo pas à pas, les étapes en détail, la ligne de commande, le service.
- [La Conversation sur un téléphone](docs/phone.fr.md) : le service sur un serveur de la maison, dans un conteneur à côté de Tailscale ([docker/](docker/README.md)) ou derrière votre propre mandataire et votre VPN, l'icône sur l'écran d'accueil.
- [Visio et écoute : les outils à installer](docs/video-calls.fr.md).
- [Les modèles IA](docs/models.fr.md) : lesquels sur quelle machine, nos mesures, comment mesurer sur la vôtre, l'installation, la température de la carte.
- [Structure du code](docs/code.fr.md) : l'architecture, ses schémas et ses choix.
- [Sécurité](SECURITY.fr.md) · [AGENTS.md](AGENTS.md) · [Journal des versions](CHANGELOG.md)

## Développement

**Ce que montre ce dépôt :** un paquet Python sans aucune dépendance hors de la bibliothèque standard (`dependencies = []` dans [pyproject.toml](pyproject.toml)), qui pilote FFmpeg et yt-dlp en sous-processus. La transcription arrive avec l'horodatage de chaque mot, depuis un serveur que vous faites tourner, [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like/blob/main/README.fr.md) ou tout serveur compatible OpenAI ; la traduction passe par une IA locale, l'API Claude, Claude Code ou toute API compatible OpenAI. Plus de 800 tests pytest, où les moteurs, yt-dlp et le doublage sont simulés et où rien ne passe par le réseau, tournent avec un lint ruff à chaque push et à chaque pull request (Python 3.11 et la dernière version stable) ; plus de 40 d'entre eux pilotent la page dans un vrai navigateur (Playwright), sur de vraies petites vidéos.

```
.venv/bin/pip install -e ".[dev,claude]"
.venv/bin/pytest -q
.venv/bin/ruff check .
.venv/bin/pip install -e ".[ui]"          # facultatif : les tests de la page dans un vrai navigateur (Playwright), sautés sans lui
```

## Licence

MIT, voir [LICENSE](LICENSE). Les moteurs que vous branchez ont leurs propres licences, réunies dans les [avis sur les composants tiers](THIRD_PARTY_NOTICES.fr.md) : en particulier, le modèle de voix d'OmniVoice est sous CC BY-NC (usage non commercial).
