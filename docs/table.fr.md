# Autour de la table : l'installer et s'en servir

*[English](table.md)*

L'onglet **Autour de la table** (`/static/v2/table.html`) écoute plusieurs personnes qui parlent une autre langue que la vôtre, sans interruption : chaque
phrase devient une bulle, dans l'ordre où elles arrivent, avec ce qui a été dit puis sa traduction, dans la couleur de la personne qui parle.
Un bouton, ou la barre d'espace, sert à parler à votre tour : votre phrase est traduite et dite à voix haute.

**En essai** : mesuré sur des conversations fabriquées (8 voix allemandes qui se coupent la parole) et sur la vidéo d'une soirée en famille, pas encore
dans une vraie pièce.

## Ce qu'il faut

| Pour quoi | Quoi | Sans lui |
|---|---|---|
| Entendre | Un micro, et `pip install ".[table]"` (SoundCard, onnxruntime) | L'onglet ne démarre pas |
| Transcrire, traduire | Une transcription et un traducteur des Réglages | L'onglet ne démarre pas |
| Savoir qui parle, et couper quand la voix change | [Nemotron-3-Diarization](https://huggingface.co/nvidia/Nemotron-3-Diarization) dans un environnement Python avec torch et transformers (environ 0,5 Go de carte graphique) | Les phrases sont coupées aux silences |
| Reconnaître la même personne | Un modèle [WeSpeaker](https://github.com/wenet-e2e/wespeaker) en ONNX (`voxceleb_resnet34_LM.onnx`, sur le processeur) | Les bulles restent grises |
| Dire vos phrases | Un moteur de voix ; Pocket TTS, sur le processeur, laisse la carte au traducteur | Votre traduction s'affiche seulement |

**Installer « qui parle ».** Dans **Réglages › Installation**, le bouton **Installer** à côté : il dit la taille (0,5 Go, plus PyTorch la première fois), le
dossier et les licences, et demande. Ou la ligne de commande :

```
.venv/bin/python -m subtitles.setup --install nemotron-3-diarization          # dit ce qu'il ferait
.venv/bin/python -m subtitles.setup --install nemotron-3-diarization --yes    # le fait
```

Les deux modèles sont téléchargés dans un environnement Python à part, et la table `speakers` ci-dessous est écrite pour vous. La voix s'installe de la
même façon (`pocket-tts`). Essayé sous Windows 11, sans WSL.

Les réglages, dans le `config.json` de l'utilisateur (chaque champ est expliqué dans `subtitles/config.toml`, `[table]`). Installé depuis la page,
`speakers` y est déjà, avec ses chemins ; cet exemple est écrit à la main, avec l'environnement de « qui parle » dans WSL :

```json
"table": {
  "transcription": "local",
  "translator": "local",
  "voice_engine": "pocket",
  "speakers": {
    "command": ["wsl", "--", "/home/moi/table/.venv/bin/python"],
    "wsl": true,
    "model": "/home/moi/modeles/Nemotron-3-Diarization",
    "voiceprint": "~/modeles/voxceleb_resnet34_LM.onnx"
  }
}
```

Un traducteur local dont l'entrée a un `command` (ou une `supervision`, un service qui le lance) est démarré avec l'écoute et arrêté avec elle : il rend
la carte graphique. `extra`, dans cette entrée,
ajoute des champs à chaque demande (par exemple `{"reasoning_effort": "none"}` pour un modèle qui réfléchit avant de répondre).

**Sans internet** : tout marche hors ligne si la transcription, le traducteur et la voix sont sur cette machine, une fois leurs modèles téléchargés. La
page dit « Tout reste sur cet ordinateur » quand la transcription et le traducteur y sont, sinon ce qui en sort.

## S'en servir

- **Les noms** : personne ne se présente. Une couleur arrive avec chaque voix ; un clic sur « Voix 2 » lui donne un nom, pour toutes ses bulles et
  les suivantes. Deux couleurs pour une même personne : leur donner le même nom les réunit. Une bulle mal attribuée : **Seulement cette bulle**.
  « ? » : une phrase trop courte pour savoir.
- **Parler** : tenir le bouton ou la barre d'espace, parler, relâcher. L'écoute est sourde pendant ce temps et pendant que la voix parle.
- **La voix qui dit la traduction** se choisit avant de commencer et pendant l'écoute, au-dessus du bouton : neutre, ou la vôtre si elle est réglée
  (`my_voice` dans `[table]` : celle du départ) : `"neutral"`, une voix neutre ; `"cloned"`, la vôtre, d'après votre plus longue phrase ; `"recorded"`, la
  vôtre, d'après un fichier préparé (`my_voice_file`, un WAV d'environ 15 s). Le mieux est un enregistrement dans la langue de la table : cloné sur une
  autre langue, l'accent suit. Si vous ne la parlez pas, OmniVoice peut dire ce texte une fois avec votre voix ; regardez sa licence avant un usage
  professionnel. Seulement votre voix, ou celle de quelqu'un qui est d'accord.
- **Pause** pour un moment ; **Arrêter** ferme les moteurs (une vingtaine de secondes pour repartir).
- **Le placement compte plus que les réglages** : l'ordinateur près du milieu de la table, loin de la musique et de la cuisine. Deux conversations en même
  temps se mélangent : rien ici ne sait les démêler. Sur la soirée en famille, écho et bruit ajoutés : environ un mot faux sur quatre à 1 m du micro et un sur
  trois à 2 m avec Parakeet, un sur cinq et près d'un sur quatre avec Cohere Transcribe ([les mesures](models.fr.md#ce-que-nous-avons-mesuré)). Chaque phrase est transcrite avec les dix secondes qui la précèdent : seul, un mot court sort dans n'importe quelle langue.

## Ce qui est gardé

- **Le son, jamais** : les deux dernières minutes en mémoire, effacées à l'arrêt.
- **Le texte, si vous cochez la case** : un `.txt` dans le dossier `Table` du dossier de sortie.
- **Les voix, si vous cochez la case** : pour reconnaître les personnes nommées les jours suivants. Une empreinte de 256 nombres par personne, pas son
  son ; supprimée 7 jours après avoir été gardée pour la première fois, même si la personne a reparlé depuis. **Supprimer toutes les voix** les efface
  tout de suite. Une voix trop ancienne est effacée au premier démarrage du service après ces 7 jours : si le service n'est plus jamais lancé, le
  fichier reste. Mettez `voices_dir` dans un dossier que vos sauvegardes ignorent, sinon elles le gardent plus longtemps.

Une empreinte de voix permet de reconnaître quelqu'un : c'est une donnée personnelle sensible. **Demandez l'accord des personnes**, pour l'écoute
comme pour leur voix. En Allemagne, écouter ou enregistrer avec un appareil une conversation privée sans l'accord de ceux qui parlent peut être puni
(§ 201 du code pénal).
