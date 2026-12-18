# Les modèles IA : lesquels, sur quelle machine

*[English](models.md)*

dl-sub-dub ne contient aucun modèle IA. Il confie quatre métiers à des modèles que d'autres programmes font tourner : **écouter** (du son au texte), **traduire**, **parler** (du texte à la voix) et, dans l'onglet Autour de la table, **savoir qui parle**. Les modèles à prendre dépendent de la machine, et trouver un ensemble qui tient a demandé des jours d'essais sur la nôtre. Cette page donne le résultat, dit jusqu'où se fier à chaque chiffre, et comment mesurer sur votre machine.

Le chemin court, sur n'importe quelle machine :

```
.venv/bin/python -m subtitles.setup            # Windows : .venv/Scripts/python -m subtitles.setup
```

La commande lit la machine (processeur, mémoire vive, puces graphiques, place sur le disque), dit ce qui manque encore à chaque onglet, quels modèles sont conseillés ici et quels serveurs de modèles répondent déjà. **Réglages › Installation** montre la même chose sur la page, avec un bouton pour utiliser un serveur trouvé et un autre pour installer chaque petit modèle. Ajoutez `--json` pour un programme ou un agent, `--commercial` pour écarter les modèles dont la licence interdit l'usage commercial, `--offline` pour écarter ce qui a besoin d'internet.

## Qui lance quoi

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/fr/who-starts-what-dark.svg">
  <img src="images/fr/who-starts-what-light.svg" alt="dl-sub-dub lance lui-même la transcription et les voix ; un gros modèle de traduction est lancé par son propre serveur, avec ou sans superviseur">
</picture>

Trois sortes de choses, et seule la première est dans ce dépôt :

- **Le code de dl-sub-dub** : le service, et trois petits programmes qu'il lance lui-même dans un environnement Python à part (la voix, le doublage, qui parle), parce que leurs bibliothèques (PyTorch) pèsent plusieurs Go et n'ont rien à faire dans le service.
- **D'autres programmes**, à qui dl-sub-dub parle en HTTP : un serveur de transcription, et un serveur de modèle pour la traduction (llama.cpp, PolyStrata, Ollama, LM Studio, ou une API par internet). Une entrée des réglages qui a une `command` est lancée au besoin et arrêtée ensuite ; sans elle, c'est le serveur déjà en marche qui sert.
- **Les modèles** : des fichiers sur le disque, de 30 Mo à 36 Go, chacun sous sa licence.

Un **superviseur** est facultatif : un programme à vous qui lance et arrête les gros modèles, un seul à la fois, pour plusieurs outils qui se partagent la même carte graphique (réglage `supervision`). dl-sub-dub marche de la même façon sans lui.

## Les modèles, et ce que chacun demande

| Métier | Modèle | Téléchargement | Licence | Où il tourne, ce qu'il prend |
|---|---|---|---|---|
| Écouter | **Parakeet Ultra, Q8** | 0,7 Go | CC BY 4.0 | Le processeur. Pas de carte graphique. |
| Écouter | **Cohere Transcribe 2.0, Q4** | 1,4 Go | Apache 2.0 | La puce graphique d'un processeur Intel récent (Arc), ou le processeur à partir de 12 cœurs. Moins de mots faux dans une pièce où l'on se coupe la parole. |
| Traduire | **Qwen4-35B-A3B, 2 bits** (UD-IQ2_XS) avec [PolyStrata](https://github.com/simplexai-labs/PolyStrata) | 24,5 Go | Apache 2.0 | Carte NVIDIA : 5,8 Go de mémoire vidéo et environ 8 Go de mémoire vive. Le plus rapide que nous ayons mesuré : il suit une conversation. |
| Traduire | **Qwen3.6-35B-A3B, 4 bits** (UD-Q4_K_XL) avec llama.cpp | 22 Go | Apache 2.0 | Carte NVIDIA : environ 6 Go de mémoire vidéo, et presque toute une mémoire vive de 32 Go. Plus lent ; convient aux vidéos, qui attendent. |
| Traduire | **Qwen4-35B-A3B, 4 bits** (UD-Q4_K_XL) avec PolyStrata | 36,2 Go | Apache 2.0 | Une carte de 16 Go et 32 Go de mémoire vive. Jamais lancé par nous. |
| Traduire | **TranslateGemma 4B, Q8** avec llama.cpp | 4,1 Go | Gemma | 4,6 Go de mémoire vidéo. Rapide, mais trois fois plus d'erreurs : quand rien de plus gros ne tient et qu'il faut rester en local. |
| Traduire | **Claude**, ou une autre API | aucun | (un service) | Rien sur la machine. Payant ou par abonnement ; le texte part chez le fournisseur. |
| Parler | **OmniVoice** | 3,3 Go | **CC BY-NC : usage non commercial** | Carte NVIDIA, 4,3 Go de mémoire vidéo. Imite une voix, beaucoup de langues. Sur le processeur : pour un essai seulement (30 fois plus lent). |
| Parler | **Pocket TTS** | 0,3 Go par langue | CC BY 4.0 (son code : MIT) | Le processeur. Sept langues. Une voix toute prête sans aucun compte ; imiter une voix demande d'accepter ses conditions sur Hugging Face (la page dit quelle étape manque). Parle dans la Conversation et double les vidéos, sans carte graphique. |
| Qui parle | **Nemotron 3 Diarization** et **WeSpeaker ResNet34** | 0,5 Go | OpenMDW 1.1, CC BY 4.0 | Carte NVIDIA, moins de 0,5 Go de mémoire vidéo ; l'empreinte de chaque voix est calculée par le service lui-même. |

La licence est celle du modèle, qui n'est pas toujours celle de son code : lisez-la avant un usage professionnel. La liste est une donnée, dans [`subtitles/models.toml`](../subtitles/models.toml) : un modèle s'y ajoute, sans toucher au code.

## Quel ensemble, pour quelle machine

Ce que conseille `python -m subtitles.setup`. Les vidéos travaillent une étape à la fois, donc leurs modèles ne se partagent jamais la carte ; une conversation les veut tous en même temps, et c'est ce qui décide.

| Machine | Vidéos et fichiers | Conversation | Autour de la table | Jusqu'où s'y fier |
|---|---|---|---|---|
| **Carte NVIDIA de 8 Go, 32 Go de mémoire vive, puce Intel récente** | Parakeet · Qwen3.6 4 bits · OmniVoice | Parakeet · Qwen4 2 bits · Pocket TTS | Cohere sur la puce Intel · Qwen4 2 bits · Nemotron · Pocket TTS | **Mesuré** : notre machine d'essai. |
| Carte NVIDIA de 8 Go, 16 Go de mémoire vive | Parakeet · Qwen4 2 bits · OmniVoice | Parakeet · Qwen4 2 bits · Pocket TTS | Parakeet · Qwen4 2 bits · Nemotron · Pocket TTS | Publié : 16 Go de mémoire vive est le plancher que donne PolyStrata pour ce modèle. Pas essayé. |
| Carte NVIDIA de 12 Go, 32 Go de mémoire vive | Comme avec 8 Go | Parakeet · Qwen4 2 bits · **OmniVoice** (10,1 Go) | Cohere sur le processeur · Qwen4 2 bits · Nemotron · **OmniVoice** (10,6 Go) | Calculé d'après les tailles mesurées une à une. Jamais lancé ensemble. |
| Carte NVIDIA de 16 Go ou plus, 32 Go de mémoire vive | Parakeet · **Qwen4 4 bits** · OmniVoice | Parakeet · Qwen4 4 bits · OmniVoice (13,3 Go) | Cohere · Qwen4 4 bits · Nemotron · OmniVoice (13,8 Go) | Calculé. Pas essayé. |
| Carte NVIDIA de 6 Go | Parakeet · une API (TranslateGemma s'il faut rester en local) · OmniVoice | Pareil | Pareil, avec Nemotron | Calculé. |
| Carte AMD de 16 Go, 32 Go de mémoire vive | Parakeet · Qwen4 4 bits · Pocket TTS | Parakeet · Qwen4 4 bits · Pocket TTS | Cohere sur le processeur · Qwen4 4 bits · Nemotron sur le processeur · Pocket TTS | Publié par PolyStrata pour la traduction (RX 9070 XT, environ 14 Go pris) ; le reste calculé. Pas essayé. |
| Apple Silicon, 32 Go | Parakeet · Qwen4 2 bits · Pocket TTS | Parakeet · Qwen4 2 bits · Pocket TTS | Pareil, avec Nemotron sur le processeur | Publié et calculé. **dl-sub-dub lui-même n'a jamais été essayé sous macOS.** |
| Pas de carte graphique, une plus petite, ou peu de mémoire vive | Parakeet · une API · Pocket TTS | Parakeet · une API · Pocket TTS | Parakeet · une API · Pocket TTS ; qui parle seulement avec 12 cœurs, ou sur une petite carte | Calculé ; chaque pièce mesurée sur le processeur. |

Deux choses que le tableau ne peut pas dire dans une case :

- **Sur le processeur, Cohere et Nemotron sont conseillés à partir de 12 cœurs.** Avec moins, c'est Parakeet qui écoute, et rien ne dit qui parle, sauf si une carte graphique porte Nemotron.
- **Sur une carte de 12 Go, la voix imitée à côté du modèle de traduction, c'est vous qui la décidez.** Sous 16 Go, l'outil ne les met pas ensemble de lui-même : dans la Conversation et les visios, OmniVoice laisse la carte à un modèle de traduction local tant que le réglage « Carte graphique » n'est pas sur « Modèle de traduction et doublage ensemble », et Autour de la table prend une voix sur le processeur sauf si `voice_engine` de `[table]` en nomme une autre. Mesurez d'abord (plus bas), puis réglez-les.

Trois mots, toujours donnés avec un conseil :

- **Mesuré** : l'ensemble a tourné tel que conseillé sur une machine comme la vôtre.
- **Publié** : le chiffre vient des auteurs du moteur ou du modèle, sur une autre machine.
- **Calculé** : d'après les tailles des fichiers et ce qui a été mesuré ailleurs. Cela devrait tenir ; personne ne l'a lancé.

C'est un conseil, jamais une barrière : chaque moteur se règle à la main dans les Réglages.

### La place sur une carte de 8 Go

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/fr/card-room-dark.svg">
  <img src="images/fr/card-room-light.svg" alt="Sur une carte de 8 Go, un gros modèle de traduction et « qui parle » tiennent ensemble ; le même modèle et la voix imitée, non">
</picture>

Sous Windows, une carte pleine ne s'arrête pas : elle déborde dans la mémoire vive sans rien dire, et tout devient dix fois plus lent. C'est pourquoi le conseil garde 0,7 Go pour l'écran et le système et 0,4 Go de marge, et pourquoi une voix imitée à côté d'un gros modèle de traduction attend une carte de 12 Go (et, sous 16 Go, votre accord : voir plus haut).

## Ce que nous avons mesuré

Sur la machine d'essai : un portable avec un Core Ultra 9 285H, 32 Go de mémoire vive, une RTX 5070 Laptop de 8 Go et la puce Arc 140T du processeur, Windows 11, en décembre 2026.

**Écouter** : de l'allemand, des gens autour d'une table, le même enregistrement joué près du micro, à 1 m et à 2 m. Mots faux :

| Modèle | Près | 1 m | 2 m | Vitesse |
|---|---|---|---|---|
| Cohere Transcribe 2.0, Q4 | 21 % | 20 % | 23 % | environ 0,5 s pour 12 s de son, sur la puce Intel |
| Parakeet Ultra, Q8 | 25 % | 28 % | 31 % | 0,63 s, sur le processeur |
| Qwen3-ASR 1.7B | 29 % | 33 % | 40 % | |
| Whisper large-v3 turbo | 30 % | 34 % | 44 % | |

Ce sont des enregistrements difficiles (plusieurs voix, parfois en même temps) ; une seule voix claire donne bien moins de mots faux.

**Traduire** : 42 phrases d'une soirée de famille, de l'allemand vers le français, une phrase à la fois :

| Modèle et moteur | Une phrase | Phrases avec une erreur | Prend |
|---|---|---|---|
| Qwen4-35B-A3B 2 bits, PolyStrata | 0,35 à 0,6 s | environ 2 | 5,8 Go de mémoire vidéo, environ 8 Go de mémoire vive |
| Qwen3.6-35B-A3B 4 bits, llama.cpp | 1,5 s (0,49 s une fois réglé) | environ 2 | environ 6 Go de mémoire vidéo, presque toute la mémoire vive |
| TranslateGemma 4B Q8, llama.cpp | 0,3 s | environ 7 | 4,6 Go de mémoire vidéo |
| Claude Opus, par abonnement (Claude Code) | 1,4 à 1,5 s | | rien sur la machine |
| Claude Sonnet, API | 0,5 à 0,9 s | | rien sur la machine |

**Parler** : OmniVoice, environ 0,5 s par phrase sur la carte (4,3 Go de mémoire vidéo) ; Pocket TTS, environ 0,5 à 0,7 s par phrase sur le processeur une fois lancé. **Doubler une vidéo sans carte graphique** : Pocket TTS, environ 30 s pour une vidéo de 38 s avec sa voix neutre (surtout le temps de séparer la voix du fond sonore), environ 1 min 20 avec les voix clonées, dans WSL 2 ; OmniVoice sur le processeur met 18 min pour cette vidéo, et reste possible pour un essai.

**Qui parle** : Nemotron 3 Diarization, 464 Mo de mémoire vidéo ; une minute de son lue en moins de 4 s.

**Toute la chaîne d'Autour de la table** (Cohere, Qwen4 2 bits, Nemotron, Pocket TTS) : la traduction s'affiche environ 2 s après la fin de la phrase ; la carte reste entre 6,5 et 7,0 Go.

## Mesurer sur votre machine

Un conseil marqué « calculé » se tranche en deux minutes :

```
.venv/bin/python -m subtitles.setup --measure table      # ou videos, conversation, live
```

Rien de vous n'est nécessaire, ni micro ni vidéo : la voix dit une phrase, la transcription écoute cette phrase, le traducteur en traduit cinq écrites d'avance, avec le modèle de traduction chargé pendant ce temps comme dans un vrai usage. La commande donne le temps de chaque moteur et la mémoire de la carte au plus haut, qui dit si l'ensemble tient. Sur la machine d'essai :

```
Mesure des moteurs de l'onglet Autour de la table, ensemble
  transcription : Cohere Transcribe 2.0, sur la puce Intel de ce PC · prêt en 8,1 s · 0,33 s par phrase · 8 mots sur 8 bien entendus
  traduction : Qwen 4, 2 bits, sur ce PC · prêt en 24,3 s · 0,31 s par phrase
      Guten Abend, schön, dass ihr da seid.  →  Bonsoir, je suis content que vous soyez là.
  voix : Pocket TTS · prêt en 8,1 s · première phrase en 2,87 s (les suivantes vont plus vite)
  carte graphique : 6,2 Go utilisés au plus haut, sur 8 Go : cet ensemble tient
  température au plus haut : 55 °C, encore 31 °C avant que la carte ralentisse
```

Les moteurs sont lancés comme l'onglet les lance : ensemble pour la Conversation, la visio et la table ; pour `videos`, une étape à la fois quand la carte ne peut pas tenir le modèle de traduction et le doublage ensemble (la traduction d'abord, son modèle arrêté, puis la voix qui double), et la première ligne le dit.

Ne la lancez pas pendant un projet ou une écoute : elle charge la carte. Un traducteur payant reçoit cinq phrases courtes, bien moins d'un centime.

**Les modèles vieillissent vite.** Le choix ci-dessus a été revu pour la dernière fois à la date écrite dans `models.toml` (`checked`) ; après quatre mois, la page et la commande le disent. Avant d'installer 25 Go, cherchez ce qui est sorti depuis : un modèle plus récent de la même taille fait souvent mieux. Puis mesurez-le de la même façon.

## Installer

### Les petits modèles : depuis la page

**Réglages › Installation**, ou la ligne de commande :

```
.venv/bin/python -m subtitles.setup --install pocket-tts          # dit ce qu'elle ferait
.venv/bin/python -m subtitles.setup --install pocket-tts --yes    # le fait
```

| Modèle | `--install` | Téléchargé |
|---|---|---|
| Pocket TTS (voix, processeur) | `pocket-tts` | 0,1 Go, puis environ 0,3 Go par langue à sa première phrase |
| OmniVoice (voix et doublage, carte graphique) | `omnivoice` | 3,7 Go |
| Qui parle | `nemotron-3-diarization` | 0,5 Go |

Le premier installé apporte aussi PyTorch dans le même environnement : 2,2 Go avec une carte NVIDIA, 0,2 Go sans. Tout va dans un seul dossier (`models` dans le dossier de l'application : `%LOCALAPPDATA%\subtitles` sous Windows, `~/.config/subtitles` ailleurs), jamais dans l'environnement de dl-sub-dub, avec les versions qui ont servi aux mesures, tout ce qu'elles entraînent aux versions avec lesquelles l'installeur a été essayé ([`subtitles/models-constraints.txt`](../subtitles/models-constraints.txt) : les trois modèles installés et démarrés, sous Windows et sous Linux dans WSL 2), et chaque modèle à une révision fixée : ceux que l'installeur télécharge, et ceux que Pocket TTS va chercher à sa première phrase, dont son paquet nomme les révisions. Les paquets ne sont pas comparés à une empreinte connue (pas de `--require-hashes`). Les réglages sont mis à jour à la fin. Pour les enlever, supprimez ce dossier.

Avant de télécharger, la page dit la taille, le dossier et la licence, et demande.

### Les gros : leur propre installeur

Un modèle de traduction pèse 20 à 36 Go et dépend de la carte, du pilote et du système : son moteur a un installeur qui les connaît mieux que ne le ferait cet outil.

- **[PolyStrata](https://github.com/simplexai-labs/PolyStrata)** (les modèles Qwen4) : téléchargez-le, puis `START-HERE.bat --family qwen4` sous Windows, `./setup.sh --family qwen4` sous Linux et macOS. Il demande quelle taille, télécharge le modèle et le sert sur `http://127.0.0.1:8080`.
- **llama.cpp** (`llama-server -m <modèle.gguf> --port 8080`), **Ollama**, **LM Studio** : tout serveur qui parle le format d'API d'OpenAI.
- **Transcription** : [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like), trois commandes avec Docker ; Parakeet sur le processeur par défaut, Cohere Transcribe 2.0 avec `TRANSCRIPTION_MODEL=cohere-transcribe-2` ([choisir le modèle et la puce](https://github.com/DamienBecherini/transcription-handy-like/blob/main/README.fr.md#choisir-le-modèle-et-la-puce)).

Dès qu'un serveur répond, **Réglages › Installation** le liste sous « Serveurs de modèles qui répondent sur cette machine » avec un bouton **Utiliser**, qui l'écrit dans les réglages. Pour que dl-sub-dub ne le lance qu'au besoin et l'arrête ensuite, donnez une `command` à son entrée (un exemple est dans [`subtitles/config.toml`](../subtitles/config.toml), sous `[[translators]]`).

### Windows sans WSL

Rien ici n'a besoin de WSL. Essayé sous Windows 11 en décembre 2026, avec l'environnement fabriqué par la page : Pocket TTS (0,5 s par phrase), OmniVoice sur la carte (0,55 s par phrase, 3,6 Go de mémoire vidéo), qui parle (une minute de son en 3,8 s) et le doublage complet d'une vidéo de 37 s en 29 s. Un environnement dans WSL marche toujours (`"wsl": true` sur le moteur).

### Pas essayé

- La page et l'installation sous Linux seul et sous macOS (les tests automatiques tournent sous Linux, sans aucun modèle).
- Une carte de 12, 16 ou 24 Go, une carte AMD, Apple Silicon : toutes les lignes marquées « calculé » ou « publié » ci-dessus.
- Le téléchargement d'OmniVoice par l'installeur (ses bibliothèques ont été installées ainsi ; le modèle était déjà sur le disque).

Vous avez essayé l'un de ces cas ? [Dites-moi comment cela s'est passé](https://github.com/DamienBecherini/dl-sub-dub/issues/new) : la machine, et la sortie de `python -m subtitles.setup --measure`.

## La température de la carte

Une carte graphique se protège elle-même : à sa limite elle ralentit, puis se coupe avant tout dégât, sur toutes les machines. dl-sub-dub ajoute l'étape d'avant : un modèle de traduction local **qu'il a lancé lui-même** est arrêté quand la carte reste 15 s à moins de 3 °C du point où elle ralentirait, et la page dit pourquoi au lieu de simplement devenir lente. Deux minutes plus tard, il peut repartir.

Rien à régler : la carte dit elle-même à quelle distance elle est de sa limite (`nvidia-smi`, `temperature.gpu.tlimit`), donc la règle est juste pour une carte de bureau comme pour un portable fin. Limites :

- Cartes NVIDIA seulement. Une puce AMD, Intel ou Apple, ou une carte NVIDIA plus ancienne qui ne dit pas sa marge, est laissée à sa propre protection.
- Seulement ce que dl-sub-dub a lancé. Un serveur que vous avez lancé vous-même, ou qu'un superviseur a lancé, n'est pas arrêté : il est à eux.
- Les voix et le doublage tournent de quelques secondes à quelques minutes à la fois et ne sont pas surveillés.

Si cela arrive, la cause est presque toujours l'air : un portable sur un lit, un ventilateur encrassé, une pièce chaude.
