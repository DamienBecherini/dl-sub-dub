<div align="center">

# dl-sub-dub : référence

**Le détail de ce que le [README](../README.fr.md) résume : la chaîne d'une vidéo, les étapes, la page, la ligne de commande, le service.**

[English](reference.md) · **Français** · [README](../README.fr.md) · [Structure du code](code.fr.md)

</div>

---

## La chaîne d'une vidéo

Ce qui arrive à une vidéo, de la source aux fichiers :

```mermaid
flowchart TD
  src["1. Source<br/>adresse : yt-dlp<br/>fichier : tel quel"]
  tr["2. Transcription<br/>chaque mot avec<br/>son début et sa fin"]
  cut["3. Découpe<br/>phrases, puis sous-titres<br/>de 2 lignes × 42 caractères"]
  tl["4. Traduction<br/>une par langue,<br/>temps inchangés"]
  files["5. Fichiers<br/>.srt et .vtt à côté de la vidéo<br/>et/ou dans le dossier de sortie"]
  clean["6. Nettoyage<br/>du dossier de travail"]
  server[("Votre serveur<br/>de transcription")]
  llm[("Traducteur")]
  src -->|"audio extrait<br/>par ffmpeg"| tr
  tr -->|"transcription.json"| cut
  cut -->|"langue parlée"| files
  cut --> tl
  tl -->|"translation.fr.json"| files
  files --> clean
  tr <--> server
  tl <--> llm
```

1. **Source.**
   - Une adresse est téléchargée par `yt-dlp` (commande réglable, y compris au travers de WSL), dans le dossier de téléchargement et au format choisi dans les réglages (`-f`, `--merge-output-format`, nouvelles tentatives).
   - Le fichier de configuration de yt-dlp reste lu pour le reste (cookies, moteur JavaScript…).
   - Le fichier porte le titre de la vidéo, précédé de son numéro dans un projet (`001 - Titre.mp4`). yt-dlp remplace les caractères qu'un disque refuse, et l'outil coupe un titre trop long pour un nom de fichier (180 octets au plus ; moins sous Windows quand le chemin du dossier est long).
   - Une vidéo déjà présente sous ce nom n'est pas retéléchargée.
   - Puis, comme pour un fichier, `ffmpeg` extrait la piste audio dans `<output_dir>/.work/<nom>/` (copie du flux, sans réencodage quand le conteneur le permet).
2. **Transcription.**
   - L'audio part au serveur de transcription (`POST /v1/audio/transcriptions`, `response_format=verbose_json`).
   - Il renvoie chaque **mot avec son début et sa fin** sur la ligne de temps de la vidéo (dépôt `transcription-handy-like` ≥ 0.2, mode horodaté).
   - Résultat : `transcription.json`.
3. **Découpe.**
   - Les mots sont regroupés en phrases (ponctuation finale ou pause ≥ 0,6 s).
   - Les phrases deviennent des sous-titres de 2 lignes × 42 caractères et 6 s au plus, coupés de préférence après une ponctuation ou dans une pause.
   - Chaque sous-titre reste au moins 1 s (ou le temps de le lire à 17 caractères/s), sans empiéter sur le suivant.
   - Résultat : `<nom>.<langue>.srt`, les sous-titres dans la langue d'origine (pour vérifier la synchronisation).
4. **Traduction**, une par langue cible (`target_languages`, la langue parlée étant sautée).
   - Une langue parlée non indiquée est trouvée par ses mots courants ([les listes](#les-listes-de-mots-courants) : les 25 langues de Parakeet, et les vôtres) ; non reconnue ainsi, elle est d'abord demandée au traducteur, sur un extrait des sous-titres, et gardée pour la passe suivante.
   - Le texte part par lots de 25 lignes numérotées, avec les deux lignes précédentes en contexte.
   - Le modèle doit rendre les mêmes numéros. Un lot incomplet est renvoyé, puis découpé en lots plus petits ; en dernier recours, la ligne reste dans sa langue, et c'est signalé.
   - Les **temps ne changent pas**. Un texte devenu trop long pour deux lignes est partagé en deux sous-titres, au prorata des caractères.
   - Résultat : `translation.<code>.json`, `<nom>.<code>.srt`, `<nom>.<code>.vtt`.
5. **Fichiers.**
   - Chaque `.srt` (langue parlée et langues cibles) est copié au nom de la vidéo suivi du code de langue : `Ma vidéo.en.srt`, `Ma vidéo.fr.srt`.
   - Il va **à côté de la vidéo** (VLC et la plupart des lecteurs le chargent seuls) et/ou **dans le dossier de sortie**, selon la table `[destination]` ou les cases de la page.
6. **Nettoyage** du dossier de travail, selon la table `[cleanup]`.
   - Supprimés par défaut : l'audio extrait (à la fin d'une tâche, et quand une vidéo est annulée ou arrêtée) et les copies `.srt` et `.vtt`.
   - Un doublage arrêté ne garde que la voix séparée du fond, reprise telle quelle ensuite ; ses autres fichiers temporaires partent à l'arrêt. « Nettoyer maintenant » retire aussi cette voix séparée (elle sera refaite, quelques minutes).
   - Gardés : `transcription.json` et `translation.<code>.json` (pour ajouter une langue ou changer la mise en forme sans retranscrire ni retraduire), et les voix doublées (`dubbing/`).
   - Les journaux sont gardés aussi, mais ceux de plus de 48 h (`logs_age_h`, en heures, jours ou mois dans la page) sont purgés au démarrage du service.
   - Deux limites facultatives du dossier entier, `max_age_days` et `max_size_mb`, suppriment les dossiers de travail des vidéos les plus anciennes. Rien à côté des vidéos n'est touché.
   - Si aucune destination n'est cochée, les `.srt` du dossier de travail sont gardés : c'est la seule copie.
   - `--no-cleanup`, en ligne de commande, garde tout.

Chaque étape est sautée si son résultat existe déjà (case « Refaire… » ou `--redo` pour recommencer) ; une
vidéo dont l'audio a été nettoyé mais dont `transcription.json` existe n'est ni réextraite ni retranscrite.

Un `.srt` modifié à la main depuis sa création n'est pas écrasé (sauf « Refaire… ») ; le doublage et le MKV utilisent alors cette version.

## Les étapes en détail

Ce qui est fait est relu sur le disque : une étape faite n'est pas refaite, même après un redémarrage, et un projet refait sur des vidéos déjà traitées les montre faites.

### Une vidéo, une étape

- **La case d'une vidéo pour une étape** coche cette étape, et celles dont elle a besoin et qui ne sont pas faites (le doublage ses sous-titres, les sous-titres d'une adresse son téléchargement). Décochée, elle décoche celles qui en dépendent.
- **Lancer** fait toutes les étapes cochées pour au moins une vidéo, chacune pour les vidéos cochées pour elle, et les étapes d'avant dont elles ont encore besoin. Rien d'autre ne choisit les étapes : cochez la colonne du doublage (ou la case d'une vidéo) et Lancer double, une fois les sous-titres faits.
- **Une nouvelle vidéo** est cochée pour les étapes du projet (téléchargement et sous-titres si rien n'est coché) ; un nouveau projet coche le doublage si les Réglages le disent (**Nouveaux projets**). Les autres choix de **Nouveaux projets** (ordre du travail, relecture IA et son modèle, pause avant une traduction gratuite, MKV) sont écrits dans un projet quand la page ou un assistant le crée : le projet les change ensuite, et un changement des Réglages n'atteint pas les projets déjà créés.
- **Le ▾ à côté de Lancer** (**Seulement télécharger**, sous-titrer, doubler) fait cette étape seule pour les vidéos cochées.
- **Le ▾ d'une ligne** liste tout ce qu'on peut faire pour cette vidéo seule :
  - les étapes restantes à la suite (Télécharger + sous-titrer + doubler, Sous-titrer + doubler, Télécharger + sous-titrer) : chacune démarre quand la précédente se termine, une erreur arrête la suite ;
  - télécharger à nouveau (avec la qualité et les pistes de son onglet Téléchargement), ajouter des pistes ;
  - sous-titrer à nouveau (une langue ajoutée : seulement sa traduction), doubler ;
  - ouvrir la vidéo, le MKV doublé ou son dossier.
- Une langue ajoutée à une vidéo déjà faite remet ses sous-titres à faire.
- Pendant qu'une vidéo est sous-titrée ou doublée, les langues (du projet, et les siennes) sont verrouillées : elle garde celles avec lesquelles elle a démarré. Elles se changent une fois la vidéo finie, ou après Arrêter. Une vidéo qui attend l'accord pour sa traduction prend les langues au moment où elle est traduite.
- Les vidéos téléchargées gardent leur adresse à l'intérieur (affichée comme Source dans Informations).

### Relecture IA (facultative)

Avant la traduction, un modèle peut relire la transcription et proposer des corrections. Rien n'est corrigé sans votre décision (sauf si vous demandez à un projet d'appliquer de lui-même les corrections sûres, voir plus bas), et `transcription.json` n'est jamais réécrit. La relecture se choisit par projet (réglages des Sous-titres, **Relecture par l'IA**), avec un choix par défaut pour les nouveaux projets dans les Réglages.

- **Les noms propres.** Les noms que la transcription a déformés, avec leur contexte. Un nom n'est soumis qu'une fois par projet. Les noms acceptés vont dans `subtitles.glossary.json` : ils corrigent toutes les vidéos du projet et guident la traduction.
- **Complète.** Les noms, puis chaque sous-titre de chaque vidéo, lu dans l'ordre avec son contexte : un mot mal entendu, un chiffre, une date, une phrase qui n'a jamais été dite (inventée pendant un silence, dans une autre langue). Chaque ligne à corriger arrive avec sa raison, les corrections peu sûres décochées ; vous acceptez, retouchez ou refusez. Les corrections acceptées sont gardées dans le dossier de travail de la vidéo (`corrections.json`) et remplacent les mots de la ligne avant le découpage des sous-titres et leur traduction. Une vidéo n'est relue qu'une fois.
- **Le modèle de relecture** est un des traducteurs des Réglages : Claude, un modèle local, un modèle sur une autre machine, une API compatible OpenAI. Automatique : un traducteur Claude s'il y en a un (celui du projet ; sinon Claude Code, sur votre abonnement, avant l'API Claude, payante), sinon le traducteur du projet. Claude lit 800 sous-titres par requête (la plupart des épisodes d'un coup), un autre modèle 120. Pour Claude, l'effort de la relecture se règle sur le traducteur (Réglages, **Effort pour la relecture IA**, medium par défaut) : sur un dialogue bruité, un effort plus élevé, ou un modèle plus fort, trouve plusieurs fois plus d'erreurs, pour quelques centimes de plus par épisode (l'estimation en tient compte). Un petit modèle local propose moins, et parfois à tort : ses corrections sont des conseils à vérifier, appliqués d'office seulement si vous le demandez (plus bas).
- **Claude Code comme modèle** (traducteur de type `claude_code`, pour la relecture et pour la traduction) : quand Claude Code est installé sur la machine et connecté avec un abonnement Claude, les Réglages proposent de l'ajouter. Il est alors lancé une fois par requête, sans terminal, sur votre abonnement : pas de clé API, rien de facturé, donc le projet ne s'arrête pas pour un coût ; l'usage compte dans les limites de votre abonnement, et l'estimation est donnée en jetons. Il tourne à nu : sans outils, sans vos hooks, vos instructions, vos skills ni vos serveurs MCP, et aucune conversation n'est gardée. Le service vérifie d'abord que Claude Code est connecté avec un abonnement et retire les clés API de son environnement : connecté autrement (compte Console, clé, autre fournisseur), il serait facturé, donc il est refusé avec un message. Quand les limites de l'abonnement sont atteintes, la relecture ou la traduction s'arrête avec le message de Claude Code et reprend plus tard là où elle en était. Champs : `model` (un alias, `sonnet` ou `opus`, ou un nom complet), `effort`, `review_effort`, `program` (son chemin s'il n'est pas dans le `PATH`). Essayé sous Windows avec Claude Code 2.1.326 (17/11/2026 : la relecture complète de 613 sous-titres en 8 s, environ 14 000 jetons) ; pas essayé sous Linux ni macOS. Les conditions d'Anthropic pour cet usage d'un abonnement s'appliquent, et elles ont changé plusieurs fois en 2026 : vérifiez-les ([« Use the Claude Agent SDK with your Claude plan »](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan)).
- **Une langue douteuse est dite avant toute dépense.** Après la transcription, la part des mots qui sont des mots courants de la langue trouvée (ou choisie) est mesurée : une transcription juste en a 15 % ou plus, et sous 12 % le moteur ne connaît probablement pas la langue parlée et l'a écrite à l'oreille (une vidéo en arabe passée par un moteur pour langues européennes ressort en « italien » avec 7 %). La vidéo attend alors, même avant des modèles gratuits, et le panneau d'accord montre d'abord la mesure : **Annuler cette vidéo**, demander à un modèle des Réglages quelle langue il entend (une courte requête, son coût affiché dans la liste), ou continuer quand même avec le bouton du panneau. Ne sont pas jugées : une transcription de moins de 200 mots, et une langue sans liste de mots que vous avez choisie ou que le moteur a donnée. Les listes fournies sont celles des 25 langues de Parakeet ; un moteur qui connaît d'autres langues a besoin des leurs (voir « Les listes de mots courants » plus bas). Une vidéo hors projet (un script) n'a que l'avertissement dans son journal.
- **Un modèle payant demande toujours avant.** Quel que soit l'ordre du travail, le projet s'arrête avant une relecture ou une traduction par un modèle payant et affiche son coût estimé pour chaque modèle ; la relecture peut y être confiée à un autre modèle, ou abandonnée. Un seul accord vaut pour la relecture et la traduction des vidéos qui attendent. Une vidéo lancée seule depuis sa ligne s'arrête de la même façon et le même panneau s'affiche (**Voir la demande**, en bas de la page, y amène) ; le bouton de sa ligne, **Donner l'accord…**, montre d'abord ce qu'il lance et son coût pour cette vidéo. **Ne plus me demander avant de dépenser dans ce projet, jusqu'à l'arrêt du service**, dans ce panneau, met fin aux questions pour ce projet tant que le service tourne (une case de ses réglages des Sous-titres les rétablit) ; ce choix n'est pas écrit dans le projet, donc un redémarrage du service, ou son arrêt seul après un moment sans activité, redemande. Un accord donné pour des vidéos lancées seules, depuis leur ligne, donne le modèle choisi à ces vidéos (leur propre choix), pas au projet.
- **Ce que la relecture propose attend votre décision**, puis la traduction continue. Étape par étape, toutes les vidéos sont d'abord transcrites (et relues, quand le modèle est gratuit), puis le projet s'arrête une fois pour toutes. Vidéo par vidéo, le projet s'arrête à chaque vidéo, et les suivantes l'attendent.
- **Appliquer sans me demander les corrections sûres** (une case sous la relecture IA du projet, décochée par défaut ; Réglages, **Nouveaux projets**, pour le choix par défaut) : pour une vidéo dans une langue que vous ne lisez pas, où vous ne pourriez pas juger les propositions, ou pour un long projet. Les noms et les lignes que le modèle dit sûrs (`confidence` high) sont acceptés sans arrêter le projet. Jamais une ligne supprimée (personne ne la verrait disparaître), ni un nom que le modèle n'a pas su identifier. Les autres propositions ne sont pas appliquées : elles restent à décider dans la page, et le projet ne les attend pas. Ce qui a été appliqué est listé au-dessus des vidéos (**N corrections appliquées sans vous demander**, replié), avec la raison de chacune ; **Annuler** en retire une, et le texte d'origine revient la prochaine fois que la vidéo est sous-titrée (son menu, **Sous-titrer à nouveau** : seules les lignes changées sont retraduites). Un modèle payant demande toujours son coût avant. La confiance est ce que le modèle dit de lui-même, pas une mesure : un petit modèle local se trompe aussi avec assurance, préférez donc un modèle fort pour cet usage. Dans les fichiers : `review_auto` dans les réglages du projet et dans `[projects]`, `auto` sur ce qui a été appliqué dans `corrections.json` et dans `subtitles.glossary.json`.
- **Pour une seule vidéo** (son onglet Sous-titres) : sa propre relecture, par exemple complète pour un épisode difficile, ou aucune.
- Une correction acceptée après la traduction s'applique la prochaine fois que la vidéo est sous-titrée (relancez son étape Sous-titres) : ses sous-titres sont redécoupés et les lignes dont l'original a changé sont retraduites, seules, les autres gardées (un traducteur payant demande d'abord, avec une estimation qui compte toute la vidéo : un maximum). Une traduction faite par une version antérieure, sans ses originaux gardés (`translation.<langue>.source.json`), reste telle quelle : refaites-la.
- Dans la page, ce que la relecture propose passe d'abord : son panneau est affiché seul. Une fois que vous avez validé (**Valider et continuer**), une vidéo dont les propositions sont toutes décidées continue d'elle-même si la suite est gratuite ; une traduction payante, ou la pause demandée avant une traduction gratuite, demande toujours l'accord. Un projet que vous avez mis en pause attend **Reprendre**. **Plus tard** affiche l'accord tout de suite et laisse les propositions dessous : rien n'est corrigé sans décision. Un projet qui applique sans demander les corrections sûres affiche lui aussi l'accord tout de suite, ce qui reste à décider dessous.
- **Un assistant comme relecteur** (le serveur MCP, voir le README) : il lit les sous-titres d'une vidéo (`get_subtitles` ; `GET /api/projects/<id>/items/<vidéo>/subtitles`, `?language=` pour une traduction) et propose des lignes à corriger (`propose_corrections` ; `POST …/items/<vidéo>/corrections` avec `{corrections: [{line, corrected, reason, confidence}], by, complete}`). Elles sont gardées selon les mêmes règles que celles d'un modèle (une ligne de la vidéo, vraiment changée, pas allongée par ses voisines ; les refusées sont dites avec la raison), attendent votre décision dans la page, et une vidéo lue en entier de cette façon n'est pas relue par la relecture IA du projet. Pas pendant que les sous-titres de la vidéo sont en cours de fabrication.
- Une relecture qui échoue (modèle arrêté, réponse illisible) n'arrête pas la vidéo : elle reprend où elle s'était arrêtée la fois suivante.
- L'estimation d'une relecture repose sur des constantes mesurées sur deux vidéos (`review_*` dans `[estimation]` de `subtitles/config.toml`).

### Doublage (facultatif, désactivé par défaut)

- **Ce qu'il fait.** Il dit la traduction phrase par phrase, dans une ou plusieurs langues, et garde le fond sonore. Une voix par langue, toutes dans le MKV.
- **La voix : neutre, ou clonée avec l'accord des personnes entendues.** Par défaut, une voix neutre dit la traduction, quel que soit le moteur. **Cloner les voix d'origine** (réglages d'un projet, toujours visible au-dessus de sa liste, `clone`) dit que vous avez l'accord des personnes entendues, et la voix de chaque personne est alors clonée ; une vidéo peut faire autrement que son projet (son onglet Doublage), et sa ligne dit la voix qu'elle aura. En ligne de commande : `--clone-voices`, avec `--stages`. Un doublage relancé après un changement de ce choix redit chaque phrase, avec l'autre sorte de voix.
- **Deux moteurs.** OmniVoice, sur une carte graphique : il donne à chaque phrase la durée de son sous-titre. Pocket TTS, sur le processeur, sans carte graphique, en sept langues (anglais, français, allemand, espagnol, italien, portugais, néerlandais ; un projet dans une autre langue est refusé avant tout travail) : il ne règle pas la durée d'une phrase, donc une phrase plus longue que sa place avant la suivante est dite plus vite, jusqu'à 1,35 fois, sans changer sa hauteur ; le journal compte celles qui débordent encore. Un doublage sur le processeur n'attend pas la carte graphique, et la laisse au modèle de traduction.
- **Le moteur d'un projet.** **Moteur du doublage**, dans les réglages du doublage d'un projet, choisit l'un des moteurs de Réglages › Voix qui savent doubler (par défaut, celui de Réglages › Voix ; `dub_engine`, `--dub-engine <id>` en ligne de commande) : un projet peut doubler sur le processeur avec Pocket TTS pendant qu'un autre double sur la carte avec OmniVoice. L'attente de la carte graphique et le titre de la piste doublée suivent le moteur choisi.
- **Cloner avec Pocket TTS.** Sa voix neutre ne demande aucun compte. Son modèle de clonage est donné par Hugging Face une fois ses conditions acceptées (`kyutai/pocket-tts` ; elles interdisent de cloner une voix sans l'accord de la personne), à une machine connectée à ce compte. Là où le clonage est demandé (réglages d'un projet, onglet Doublage d'une vidéo, début d'une Conversation, Réglages › Installation), la page dit quelle étape manque, avec son lien, la commande à taper dans un terminal (`hf auth login`, dans l'environnement du moteur), un champ pour un jeton de lecture et **Vérifier**. Le jeton est remis à cet environnement (`huggingface_hub` le garde dans son propre dossier), il n'est écrit ni dans les réglages ni dans un journal, et le champ n'est servi qu'à la machine elle-même. En attendant, la voix neutre parle, et le journal le dit. Routes : `GET /api/voices/cloning?role=dubbing` (ou `?engine=<id>`, `&fresh=1` pour redemander) → `{needed, state, repo, login…}`, `state` valant `ready`, `signed_out`, `terms`, `offline` ou `error` ; `POST /api/voices/cloning/token` (`{engine, token}`).
- **Quelles langues.** Par défaut, toutes celles des sous-titres sauf la langue de la vidéo ; sinon celles cochées ou tapées pour le projet ou une vidéo. Une langue absente des sous-titres est traduite d'abord.
- **Quelles vidéos.** Seulement celles déjà sous-titrées et traduites. Le doublage ne lance jamais une traduction de lui-même : une traduction peut coûter.
- **Ses réglages**, pour le projet ou pour une vidéo : les langues doublées, un MKV avec toutes les pistes ou la voix doublée seule, et le MKV à la place de la vidéo.
- **Les phrases courtes** (voix clonées). Chaque phrase est clonée sur son propre passage d'origine. Une phrase de moins de 3 s n'est complétée que par des répliques proches dites par la même voix, que reconnaît un modèle de vérification du locuteur (`microsoft/wavlm-base-plus-sv`, environ 380 Mo, téléchargé depuis Hugging Face au premier doublage). Dans un dialogue, la réplique d'un homme ne prend donc plus la voix de la femme qui lui répond.
- **Ce qu'il demande.** Un environnement Python séparé avec `torch`, `demucs`, `omnivoice`, `transformers`, `soundfile` et `num2words`, ainsi que `ffmpeg`. De préférence une carte graphique NVIDIA : environ 4,3 Go de mémoire vidéo, et 8 min 30 pour 30 min de vidéo sur la machine d'essai (carte de 8 Go). Sans elle, les modèles tournent sur la puce d'un Mac Apple Silicon (pas essayé) ou sur le processeur, environ 30 fois plus lentement ([matériels essayés](../README.fr.md#doublage)).
- **Où le régler.** Réglages › Moteurs › Voix : les moteurs de voix en liste, comme les traducteurs (`voices` : `id`, `type` `omnivoice` ou `pocket`, `name`, `command` (le Python de son environnement), `wsl` (la commande passe par WSL) ; OmniVoice : `model` (un identifiant Hugging Face ou un dossier local), `device` (`auto`, `cuda`, `mps` ou `cpu` : où tournent les modèles de voix), `steps` (un doublage, 32), `conversation_steps` (une phrase de la Conversation, 16) ; Pocket TTS : `neutral_voice`), chacun avec **Tester**, qui lui fait dire une phrase (son temps de chargement, puis celui de la phrase). **Qui fait quoi** : `[dubbing] engine`, le moteur du doublage (un OmniVoice ou un Pocket TTS ; "" = pas de doublage), `[conversation] voice_engine` et `voice_fallback` (la voix de la Conversation, et celle quand la première ne peut pas ; la voix de la Conversation n'a pas besoin du doublage). Réglages écrits avant la liste : la table `[dubbing]` (`enabled`, `command`, `model`, `wsl`, `device`, `steps`) donne OmniVoice, et Pocket TTS dans le même environnement, jusqu'à ce que la liste soit enregistrée ; cette table les prend ensuite du moteur du doublage (avec son `type`).
- **Vos droits.** Un clonage de voix suppose le droit d'utiliser la voix et le contenu d'origine : la case du projet est votre parole que les personnes entendues sont d'accord.

#### Un modèle de traduction sur la même carte graphique

- Un modèle de traduction local (llama.cpp, Ollama, LM Studio…) garde sa mémoire sur la carte après avoir traduit, et le doublage a besoin de la sienne.
- **Vérifier la carte graphique**, dans les réglages du projet, charge le modèle de traduction, double quelques secondes d'une vidéo du projet pendant qu'il reste chargé, et mesure la mémoire de la carte (une minute environ ; cartes NVIDIA, par `nvidia-smi`).
- Les deux ne « tiennent » qu'avec au moins 512 Mio libres au plus fort. Carte pleine, Windows n'échoue pas toujours : il déborde sur la mémoire vive, et le doublage devient plusieurs fois plus lent.
- Le réglage « Carte graphique » (`gpu_sharing` de `[dubbing]`) : « Automatique » (le résultat de la vérification, sinon une IA à la fois), « ensemble » ou « Une IA à la fois ».
- Une IA à la fois, la carte est libérée avant le doublage d'un projet, par le premier moyen disponible :
  1. les adresses de `free_gpu` si vous les donnez (par exemple le service qui lance votre modèle : `stop` avant le doublage, `start` une fois fini) ;
  2. la `supervision` du traducteur s'il en a une, ou l'arrêt du serveur que cet outil a lancé par son `command` (le modèle repart à la traduction suivante) ;
  3. le déchargement d'un modèle Ollama ;
  4. sinon le projet attend, et la page vous demande d'arrêter le modèle, puis de cliquer sur « C'est fait, doubler ».
- Un doublage qui manque de mémoire le dit sur sa ligne, avec un bouton « Une IA à la fois ».

**Le MKV.** `<vidéo>.multi.mkv` est créé à côté de la vidéo, sans réencodage et sans toucher à l'original : pistes d'origine, piste doublée et sous-titres de chaque langue. Une option le met à la place de la vidéo, sous le nom `<vidéo>.mkv`, une fois ses pistes et sa durée vérifiées ; l'original part à la corbeille, et sans corbeille disponible les deux fichiers sont gardés.

**Un fichier audio** (`.mp3`, `.m4a`, `.opus`, `.ogg`, `.flac`, `.wav` : un podcast, un entretien) passe par les mêmes étapes ; un dossier prend aussi ses fichiers audio, mais pas ceux qui appartiennent à un autre fichier du dossier (`Talk.en.m4a` à côté de `Talk.mp4`, `Episode.en.m4a` à côté de `Episode.mp3`). Sa ligne dit **audio**, et ses Informations son codec, son débit et sa fréquence.

- **Son texte.** En plus de ses sous-titres, le texte seul de chaque langue, sans les temps, en paragraphes (un nouveau après un silence de 2 s) : `<nom>.<langue>.txt`, à côté de ses sous-titres. Une case des réglages Sous-titres du projet (`audio_text`), cochée par défaut (Réglages, **Nouveaux projets** : `audio_text = false` dans `[projects]` pour la décocher).
- **Son doublage.** Un MKV sans image ne servirait pas à grand-chose : par défaut ses versions doublées vont à côté de lui, une par langue, `<nom>.<langue>.m4a`, que tout lecteur ou téléphone ouvre. Ou un seul `<nom>.multi.mka` avec toutes les pistes (voix d'origine, voix doublées, sous-titres : VLC permet de choisir, peu de téléphones). Le réglage **Fichiers audio** du Doublage du projet ou du fichier (`audio_output` : `m4a` ou `mka` ; `audio_output = "mka"` dans `[projects]` pour le défaut). Un fichier audio doublé va toujours jusqu'à ce fichier final, et il n'est jamais remplacé.

## La page

Chaque réglage de la page a un **?** qui l'explique, et chaque état sa bulle : cette partie ne garde que ce qui ne se voit pas d'un coup d'œil.

### Le projet

Au-dessus de la liste :

- **Le projet** : son nom, son dossier, **Modifier**, **Ouvrir**.
- **+ Ajouter des vidéos** : ouvert pendant qu'on constitue la liste, replié dès qu'un travail démarre ; glisser un fichier sur la page l'ouvre.
- **Réglages du projet** : les langues et l'ordre du travail sont toujours visibles, le reste est replié. Sur un téléphone, leur titre reste en haut pendant qu'on les parcourt.
- **Une rangée de suivi** : le nombre de vidéos, les cochées, une fois lancé où il en est (1 sur 2 terminées, le temps restant), et Tout cocher ou Tout décocher.

**Ajouter des vidéos**

- Tapez ou collez des adresses et des chemins, un par ligne. Ou utilisez **Fichier…**, **Dossier…**, **Liste d'adresses…**, ou glissez des vidéos et des listes `.txt` sur la page.
- Adresses de vidéos et de playlists, fichiers, dossiers et listes se mélangent dans un même projet.
- Chaque ligne s'affiche tout de suite, avec son titre en moins d'une seconde pour YouTube, Dailymotion et Vimeo, puis ses détails.
- Une ligne qui n'a pas pu être lue (service arrêté ou en train de redémarrer, site qui ne répond pas) dit pourquoi et a **Réessayer** : la ligne est relue et ses vidéos prennent sa place.
- Une vidéo déjà dans le projet n'est pas ajoutée une seconde fois : la page dit quelle ligne la contient, y compris quand l'adresse collée est celle d'où vient un fichier du projet.
- La première vidéo lue crée le projet : ses réglages se règlent donc aussitôt.
- Une passe (**Lancer**) prend les vidéos cochées à son lancement, jusqu'au bout, même mise en pause puis reprise. Une vidéo ajoutée ou cochée pendant qu'elle tourne attend la passe suivante (« à la prochaine passe » sur sa ligne) ; lancée depuis sa ligne, elle part tout de suite et la passe la mène au bout avec les autres.

**Nommer et placer le projet**

- Dès le début, avant d'avoir rien ajouté : son nom et son dossier (tapé ou par **Parcourir…**, avec ou sans sous-dossier au nom du projet ; le dossier final est affiché).
- Ensuite, **Modifier** le renomme. Il le déplace aussi tant que rien n'a commencé ; après, ses vidéos et ses sous-titres sont dans son dossier, et seul le nom change.

**Rouvrir un projet**

- **Ouvrir un projet…** rouvre un `dl-sub-dub.project.json` (ou un ancien `subtitles.batch.json`).
- Un projet resté inachevé à la session précédente est proposé en haut : **Reprendre** le rouvre tel qu'il était, sans rien lancer (Lancer le poursuit) ; **Ignorer** ne le propose plus.

**Les réglages du projet**

| Groupe | Ce qu'on y règle |
|---|---|
| Langues, ordre du travail, relecture IA | Toujours visibles (voir le tableau suivant pour l'ordre, et [Relecture IA](#relecture-ia-facultative)). |
| Doublage | Les langues doublées, un MKV avec toutes les pistes ou la voix doublée seule, le MKV à la place de la vidéo. |
| Sous-titres | Les moteurs (ceux marqués « Par défaut » dans les Réglages, sauf si le projet ou une vidéo en choisit un autre), la langue parlée, l'attente de votre accord avant une traduction gratuite aussi (un modèle payant l'attend toujours), l'endroit des fichiers (à côté de la vidéo et/ou dans le dossier de sortie). |
| Téléchargement | La qualité des vidéos du projet. |
| Carte graphique | La traduction et le doublage ensemble ou une IA à la fois (voir [Doublage](#doublage-facultatif-désactivé-par-défaut)). |

**L'ordre du travail** (pour ce projet ; pour tous les nouveaux projets, dans les Réglages)

| Ordre | Ce qu'il fait | Intérêt |
|---|---|---|
| *Étape par étape* (par défaut) | Toutes les vidéos passent une étape, puis la suivante. | Le coût de toutes les traductions est affiché avant d'en payer une ; chaque IA n'est chargée qu'une fois. |
| *Vidéo par vidéo* | Chaque vidéo va au bout, puis la suivante. | Une première vidéo finie plus tôt ; avec une IA à la fois, la carte graphique est libérée à chaque vidéo. |

### Lancer, suivre, arrêter

- **Lancer : Téléchargement + Sous-titres + Doublage**, en bas, fait les étapes cochées dans la liste ; son nom dit lesquelles.
- **Son ▾** fait une seule étape pour les vidéos cochées pour elle. Exemple : « Seulement doubler (1 à faire · 2 ⧗) », où le sablier compte celles qui attendent l'étape d'avant.
- **Pause** et **Arrêter** remplacent le bouton pendant que le projet tourne. Pause : les vidéos en cours finissent, puis il attend. Arrêter : tout de suite ; ce qui est fini est gardé, et un téléchargement garde ses fichiers partiels pour reprendre où il s'est arrêté.
- **Reprendre : …**, avec ses étapes, revient ensuite à la place : seulement sur un projet que vous avez lancé puis mis en pause ou arrêté (ou interrompu par un redémarrage). Une vidéo lancée seule, depuis sa ligne, ne rend pas le projet « commencé » : son bouton dit toujours **Lancer**. Pendant qu'un projet en pause finit ses vidéos, **Arrêter maintenant** libère tout de suite le processeur et la carte graphique.
- Une étape peut quand même être lancée pendant que le projet tourne (ses vidéos restant à faire rejoignent le travail), et une vidéo cochée pour le téléchargement démarre aussitôt.
- **L'état du projet**, à côté de ces boutons, dit aussi ce que fait une vidéo lancée depuis sa ligne pendant que le projet lui-même ne tourne pas : « en cours » tant qu'elle travaille (Lancer attend alors, **Rien d'autre à lancer**, sauf si autre chose est coché), « en attente de votre accord » quand elle s'arrête avant un modèle payant ou pour une langue douteuse. Un projet que vous avez mis en pause dit « en pause » pendant que ses vidéos en cours se terminent.
- Chaque ligne a aussi son bouton et son ▾, pour une vidéo seule : voir [Une vidéo, une étape](#une-vidéo-une-étape).

Ce que la page montre pendant le travail :

- **Un doublage en plusieurs langues** : la voix en cours (« Doublage (voix 2 sur 3) »), et le temps restant pour toutes les voix.
- **Un téléchargement** : ses parties (vidéo, audio, finition) et son étape en clair (lecture du site, vidéo, audio, fusion, miniature), avec la vitesse et le temps restant.
- **Une relecture IA ou une traduction qui attend votre accord** : son estimation par modèle (prix ou durée ; constantes dans `[estimation]` de `subtitles/config.toml`), avec **Relire, puis traduire** ou **Traduire**.
- **Ce que la relecture IA propose** : les noms et les lignes à vérifier, avec **Valider**.
- **Le temps restant**, calculé par le service. Il part de la durée de chaque vidéo (ou du nombre de lignes pour une traduction) et de la vitesse observée sur les vidéos du projet. Avant la première mesure, il reprend la vitesse retenue des sessions précédentes (`speeds.json`, à côté de `config.json`), sinon le champ `speed` du serveur de transcription. Une vidéo reprise en quelques secondes n'est pas comptée.

**Ouvrir** lit une vidéo dans le lecteur par défaut, qui charge les sous-titres posés à côté. La page suit le travail au fil de ce que le service lui envoie (Server-Sent Events).

### Conversation

Le deuxième onglet de la page (`/static/v2/conversation.html`), pour quelqu'un en face de vous qui parle une autre langue.

- **Avant** : votre langue et celle de l'autre personne (« détectée » : trouvée à son premier tour), le micro, le traducteur (l'actif en premier ; un payant demande votre accord, avec le coût de cent phrases), et si la conversation est gardée.
- **Chaque tour** : un bouton gardé appuyé, ou la barre d'espace (vous) et Entrée (l'autre). La page l'enregistre avec le micro du navigateur (permis sur une page de `127.0.0.1`, ou sur une page `https://` : le téléphone, par son mandataire) et l'envoie au relâchement (`POST /api/conversation/<id>/turn?who=me|other`, le son en corps). Le service le convertit (ffmpeg, 16 kHz mono), le fait transcrire par le serveur de transcription des réglages dans la langue de celui qui parle, puis traduire dans la langue de l'autre, avec les quatre tours d'avant comme contexte. Un tour où rien n'a été compris est signalé et pas gardé.
- **Un seul écran**, à la hauteur de la fenêtre : une ligne en haut (les langues, la durée, « gardée en .txt » ; les moteurs et le fichier en infobulles), un seul fil, les deux boutons en bas, le vôtre à gauche, le sien à droite, chacun dans la langue de sa personne. Dans le fil, les tours d'avant en petit et le dernier en grand (sa traduction, dans la langue de celui qui écoute, du côté de celui qui a parlé) ; le dernier passe en premier : entier en bas avec la fin du précédent au-dessus, ou, trop long pour l'écran, son début en haut, la suite plus bas. Chaque personne a une couleur, celle de son bouton (la vôtre : l'accent de la palette). **Plein écran** le met sur tout l'écran (Échap pour revenir) ; il n'est jamais nécessaire, et pas proposé sur un téléphone.
- **Gardée** : `<dossier de sortie>/Conversations/<date>.txt`, chaque tour dans les deux langues, écrit au fur et à mesure. Les deux cases partent de ce que dit Réglages › Conversation (table `[conversation]` : `keep`, vrai ; `keep_sounds`, faux) ; les langues, le micro et le traducteur, de la dernière conversation de ce navigateur (jamais l'accord pour un payant). **Garder aussi le son de chaque tour** (décochée par défaut : la voix de la personne en face est gardée, dites-le-lui) ajoute un dossier à côté, `<date>/001-me.webm`…, un son par tour (Opus à 32 kbit/s, environ 15 Mo par heure de parole) ; l'écran de fin les met à la corbeille en deux clics, le texte restant (`POST /api/conversation/<id>/sounds/trash`) ; Réglages › Conversation › Sur le disque compte ceux de toutes les conversations et les y met tous de la même façon. Seuls les dossiers nommés comme une conversation, à côté de son `.txt`, et ne contenant que des sons de tours, sont pris pour tels.
- **▶ devant un nom** : le tour réécouté, tel qu'il a été dit au micro, tant que la page est ouverte (la page garde les sons, rien n'est écrit pour cela).
- **Partager un son** (écran de fin) : à côté de chaque ▶ (ce qui a été dit, sa traduction dite), un bouton donne ce son à une autre application (une messagerie…) par le partage de l'appareil, avec la phrase en texte ; un navigateur qui ne sait pas partager un fichier l'enregistre. Le service en fait d'abord un M4A, que ces applications lisent (`POST /api/conversation/shareable`, le son en corps, 20 Mo au plus ; rien n'est gardé) : un tour enregistré par la page est en WebM, une traduction dite en WAV. Le partage doit suivre de près un toucher : quand la préparation a trop duré pour le navigateur, le bouton dit que le son est prêt, et le toucher suivant partage. La voix de quelqu'un : seulement avec son accord. Essayé sur un ordinateur (le fichier enregistré) et depuis un téléphone Android (le partage vers une messagerie, 30/11/2026).
- **La voix traduite** (« Dire la traduction à voix haute », cochée comme le dit Réglages › Conversation) : un programme (`voice_worker.py`) dans l'environnement de chaque moteur de voix de la Conversation démarre avec la conversation, garde son modèle chargé jusqu'à la fin (environ 15 s la première fois : WSL, le modèle), et dit chaque traduction avec la voix de celui qui a parlé, clonée sur son plus long tour jusque-là (10 s au plus). Ce qu'il lui faut de leurs voix vit dans un dossier temporaire de la conversation : le tour en cours (effacé une fois traité), l'extrait dont chaque voix est clonée (aucun pour une personne dite avec la voix neutre) et les phrases dites ; le dossier est effacé deux minutes après la fin de la conversation, ou tout de suite quand une autre commence. Les moteurs de Réglages › Moteurs › Voix pour la Conversation, dans leur ordre (l'écran de départ peut en choisir un seul ; un programme par environnement, tous lancés ensemble) : OmniVoice sur la carte graphique, à 16 étapes (moins d'une seconde par phrase) ; Pocket TTS sur le processeur quand OmniVoice ne peut pas (pas installé, pas de carte, la carte pleine : un doublage, une IA locale qui traduit), pour les 7 langues qu'il connaît (anglais, français, allemand, espagnol, italien, portugais, néerlandais ; `pip install pocket-tts` dans son environnement, ses modèles téléchargés depuis Hugging Face au premier usage, environ 220 Mo par langue, après avoir accepté ses conditions et `hf auth login`). Jamais de voix de synthèse du système : une phrase qu'aucun des deux ne sait dire n'est pas dite, et la page dit pourquoi. La page la joue dès qu'elle est faite (pas pendant qu'on garde son bouton appuyé : elle irait dans le micro)  : son haut-parleur pulse devant la traduction pendant qu'elle se fait (ne pas parler par-dessus), s'anime pendant qu'elle est dite (un clic la coupe), puis laisse la place à ▶, comme pour tout son réécouté (■ pendant la lecture). La voix de la personne en face : `other_voice` de la table `[conversation]`, « neutral » (par défaut : une voix neutre, la même toute la conversation, sauf si la case « elle est d'accord pour que sa voix soit clonée » est cochée au départ) ou « cloned » (la sienne ; l'écran de départ rappelle de lui demander d'abord). Votre propre voix est toujours clonée. `GET /api/conversation/<id>/voice/<n>` : la traduction du tour n dite (un WAV), attendue pendant qu'elle se fait.
- **Sa fin** : le bouton « Terminer », ou la page fermée (elle envoie la fin en se fermant), ou d'elle-même après `idle_end_min` sans tour de parole (table `[conversation]`, 15 par défaut, 0 jamais) : la voix traduite libère la carte graphique, un traducteur local son programme. L'écran de fin dit quand elle s'est terminée d'elle-même.
- **Le texte remis** (`hand_to`, désactivé par défaut) : à la fin, le `.txt` est donné à cette commande sur son entrée standard, sous forme d'une liste d'arguments (`{start}` : la date de la conversation, `2026-11-29_190700` ; `{id}` : son identifiant ; `{name}` : le nom du `.txt` ; `{sounds}` : le dossier de ses sons, `""` s'il n'y en a pas), puis effacé une fois la commande réussie, ses sons aussi quand la commande les a reçus (`{sounds}`) ; sinon les sons et le `.txt` à côté restent, comme tout quand la commande a échoué (l'écran de fin dit pourquoi). Pour une boîte de réception de notes sur une autre machine, par exemple : `hand_to = ["ssh", "notes", "{start}-conversation.md"]`. `hand_to_name` est son nom sur la page (« envoyée à la boîte des notes à la fin », sous la case). Une conversation sans tour ne remet rien, et son `.txt` s'en va.
- **Une à la fois** : une nouvelle conversation termine la précédente. Elle ne prend pas le tour de la file des tâches : un projet au travail continue, et un tour peut alors attendre un peu derrière lui sur les serveurs partagés.
- **Les routes** : `GET /api/conversation` (les moteurs, la conversation ouverte), `POST /api/conversation` (`{me, other, translator?, keep?, keep_sounds?, voice?, voice_engine?, clone_other?, spend_agreed?}` ; `voice` : la traduction dite à voix haute, par `voice_engine` (un id de `voices` ; absent : le premier, puis le secours) ; `clone_other: true` : la voix de l'autre personne clonée, avec son accord (sinon la voix neutre) ; 402 pour un traducteur payant sans l'accord), `POST /api/conversation/<id>/turn`, `POST /api/conversation/<id>/end`, `POST /api/conversation/<id>/sounds/trash`, `GET /api/conversation/sounds` (les sons gardés de toutes les conversations : `{conversations, files, bytes, folder}`), `POST /api/conversation/sounds/trash` (tous à la corbeille, les textes et la conversation en cours laissés : `{trashed, left}`).

### Autour de la table

Le troisième onglet de la page (`/static/v2/table.html`) : plusieurs personnes autour de vous qui parlent une autre langue, écoutées sans interruption. Ce qu'il lui faut, ses réglages, son usage et ce qu'il garde : [table.fr.md](table.fr.md). **À l'essai.**

- **Avant** : votre langue et la leur, votre nom, le micro et la sortie, le traducteur (un payant demande votre accord), si ce que vous dites est dit à voix haute, et ce qui est gardé (le texte ; les empreintes des voix que vous nommez, 7 jours).
- **Chaque phrase** : une bulle, dans l'ordre où elles arrivent, avec ce qui a été dit puis sa traduction. Avec « qui parle » installé, les phrases sont coupées là où la voix change et chaque personne a une couleur, qu'un clic nomme ; sans lui, elles sont coupées aux silences et restent grises.
- **Parler** : un bouton maintenu, ou la barre d'espace ; votre phrase est traduite et dite à voix haute, par la voix choisie au-dessus du bouton.
- **Gardé** : `<dossier de sortie>/Table/<date>.txt` quand la case est cochée. Le son n'est jamais gardé.
- **Une à la fois**. Un traducteur local lancé avec l'écoute est arrêté avec elle.
- **Les routes** : `GET /api/table` (les appareils, les moteurs, les voix gardées, la table en cours), `POST /api/table` (`{me, other, name?, familiar?, translator?, mic?, output?, say?, keep?, keep_voices?, spend_agreed?}`), `GET /api/table/<id>/events` (Server-Sent Events : la table à chaque changement), `POST /api/table/<id>/talk` (`{on}` : le bouton maintenu ou relâché), `…/voice` (`{voice}`), `…/pause` (`{on}`), `…/name` (`{n, name, alone?}`), `…/say/<n>` (votre phrase redite), `…/stop`, et `POST /api/table/voices/forget` (toutes les voix gardées retirées d'un coup).

### Visio et écoute

Le quatrième onglet de la page (`/static/v2/live.html`) : une visio, une vidéo, une conférence, sous-titrées et traduites pendant que ça parle. Les outils qu'il peut demander (SoundCard, un câble virtuel, OBS, un casque), pas à pas : [video-calls.fr.md](video-calls.fr.md).

- **Avant** : votre langue et celle des autres, et ce qui est écouté : **votre micro** (ce que vous dites, traduit pour les autres) et **le son de l'ordinateur** (une sortie écoutée : les haut-parleurs ou le casque où joue l'application de visio ou la vidéo : Zoom, Teams, Meet, un lecteur) ; l'un ou l'autre peut être laissé de côté. Le traducteur (l'actif d'abord ; un payant demande votre accord), et si le texte est gardé. Le son est écouté par le service, pas par la page (SoundCard, la dépendance facultative `live` : `pip install ".[live]"`) : une application s'entend aussi bien qu'une page, et la page peut être réduite ou fermée sans rien arrêter. Les deux écoutés : mettez un casque, sinon votre micro capte les autres sur les haut-parleurs.
- **Chaque phrase** : coupée aux silences (le bruit de la pièce mesuré la première demi-seconde, puis suivi ; une phrase se termine après 0,6 s de silence, une phrase de plus de 12 s est coupée à son moment le plus calme), transcrite par le serveur de transcription des réglages (le local démarré au besoin), affichée aussitôt, puis traduite dans la langue de celui qui écoute, sa traduction affichée pendant qu'elle s'écrit. **L'écho** : le son d'un casque fuit dans son micro, et des haut-parleurs s'y entendent, si bien que les autres peuvent être entendus une seconde fois de votre côté. Quand les deux sont écoutés, leur son est retiré de votre micro avant le découpage par l'annulation d'écho de WebRTC (celle des navigateurs, par pywebrtc-audio) : elle connaît ce qu'ils ont dit et apprend comment ça revient dans le micro ; votre voix reste, même par-dessus la leur (votre micro est entendu 60 ms plus tard pour cela). Ce micro nettoyé sert à couper vos phrases ; chacune est transcrite telle qu'elle est arrivée : par-dessus leur voix, l'annulation retire de la vôtre ce qui ressemble à la leur, et la transcription n'y trouvait plus rien là où le son brut donnait la phrase entière (leur son, bien plus faible que votre voix, ne la gêne pas). Mesuré sur un casque dont la fuite atteignait la moitié d'une voix calme : la fuite baisse d'environ 37 dB, plus aucune phrase d'elle. Ensuite, et sans pywebrtc-audio, une phrase de votre micro dans la langue des autres pendant que leur son jouait (chaque côté garde sa langue : la langue d'une phrase ne compte qu'à partir de 8 mots ; sur une plus courte le moteur devine, « Laissez-moi qu'on va parler. » prise pour de l'anglais était écartée, 28/11/2026), ou qui redit presque ce que les autres ont dit (ou un morceau de leur phrase) dans les 20 s, est écartée (retirée de la page et du .txt quand celle des autres arrive après elle). Mesuré avec Parakeet sur le PC et Claude Code (Sonnet) : la phrase affichée 0,4 à 0,7 s après sa fin, sa traduction finie 1,0 à 1,3 s après.
- **La traduction** : avec Claude Code, un `claude` gardé ouvert par sens pendant toute l'écoute, chaque phrase un message de la même conversation (les phrases d'avant sont son contexte) : environ 0,6 s par phrase, ses premiers mots en 0,4 s, contre 1,5 à 1,8 s quand `claude -p` est lancé pour chacune. Sonnet par défaut (`live_model` du traducteur, `live_effort`, low) : aussi bon qu'Opus sur ces phrases, un peu plus rapide. Après 40 phrases, une relève, lancée en arrière-plan avec les dix dernières phrases et leurs traductions en contexte, prend la suite entre deux phrases ; elle la prend aussitôt quand un `claude` s'arrête ou ne répond plus. Un autre traducteur (un modèle local, une API) est appelé une fois par phrase, avec les trois d'avant.
- **À l'écran** : une bulle par phrase, vous à gauche, les autres à droite, chacune avec qui a parlé et quand, l'original en petit et la traduction plus grande, toutes de la même taille ; une traduction apparaît avec un court fondu (aucun quand le système demande moins d'animations). La page suit la plus récente tant qu'on est en bas, et ne bouge plus quand on remonte lire. Les appareils : « Celui de Windows » par défaut (celui que Windows utilise au démarrage de l'écoute : un casque branché depuis est pris), ou un appareil précis ; une source qui ne donne rien du tout pendant 10 s est signalée (le son joue sans doute ailleurs). La page suit l'écoute par ses événements (`GET /api/live/<id>/events`).
- **Sous-titres par-dessus** (bouton d'une écoute) : ce que disent les autres, traduit, dans une petite fenêtre gardée au-dessus des autres, celle de la visio comprise : la plus récente en bas ; une phrase s'en va 10 s après sa traduction, plus tôt quand les suivantes la poussent par le haut, où le texte s'estompe (rien à faire défiler). La traduction seule, affichée dès ses premiers mots, ou sous ce qui a été dit, en petit (qui reste à sa place : pas de clignotement) ; elle apparaît lettre par lettre (machine à écrire, par défaut), mot par mot, la ligne qui monte, en fondu, ou d'un coup. Texte blanc sur fond sombre ou noir sur fond clair, le fond de transparent à opaque, un halo autour des lettres pour les lire sur une image. **Réglages › Visio et écoute**, avec un aperçu rejoué en boucle ; quand la souris passe sur la fenêtre, ses commandes dans une barre en haut (vos phrases aussi, taille, couleurs, fond), le texte s'arrêtant dessous, changent les mêmes réglages. Le service l'ouvre comme une fenêtre à elle, depuis n'importe quel navigateur (`python -m subtitles.overlay`, dessinée par Qt : `pip install ".[overlay]"`, PySide6-Essentials, environ 80 Mo) : sans cadre, son fond transparent autant que choisi tandis que les lettres restent opaques, déplacée en la tirant, redimensionnée par ses bords et ses coins comme une fenêtre avec un cadre, fermée par son bouton (affiché quand la souris passe dessus, avec un fin cadre pour la trouver), sa taille et sa place gardées ; elle se ferme avec l'écoute, et quand le service s'arrête. Essayée sous Windows ; ni sous macOS ni sous Linux, où sous Wayland une fenêtre ne peut ni se garder au premier plan ni choisir sa place (le bureau décide : X11 le permet). Une fenêtre du navigateur n'est pas transparente sous Windows, ni celle de pywebview (sa vue web gardait un fond opaque quoi qu'on règle, 28/11/2026). Sans PySide6, une fenêtre d'image dans l'image dans Chrome et Edge (toujours au premier plan, fermée avec la page de l'écoute), ailleurs une petite fenêtre que Windows ne garde pas au premier plan (PowerToys « Toujours visible », Win+Ctrl+T, le fait) ; aucune des deux n'est transparente. Chacune se ferme avec l'écoute (`/static/v2/live-subtitles.html` ouverte à la main attend la suivante). Vos propres phrases n'y sont pas, sauf avec « Vous aussi » : tant qu'elle n'affiche rien d'autre, la fenêtre le dit. **Arrêter** demande confirmation (un clic glissé sur le pavé tactile arrêterait l'écoute d'une réunion).
- **Votre voix pour les autres** (case « Dire votre traduction aux autres ») : chacune de vos phrases, une fois traduite, est dite avec votre voix clonée (de votre plus longue phrase jusque-là, 10 s au plus) dans le micro virtuel **CABLE Input** (VB-CABLE, docs/video-calls.fr.md), que l'application de réunion prend comme micro (**CABLE Output**) : les autres n'entendent que votre voix traduite. Les moteurs sont ceux de la Conversation (Réglages › Moteurs › Voix : OmniVoice sur la carte graphique, Pocket TTS sur le processeur sinon), chargés au début de l'écoute (environ 10 s) ; chaque phrase est mise à un niveau de parole normal (une voix clonée d'un micro faible l'est autant) et jouée avec une demi-seconde de son d'avance (avec les 10 ms de SoundCard, un PC occupé y laissait des trous). Mesuré lors d'un essai du 27/11/2026, CABLE Output enregistré par l'Enregistreur audio de Windows : les cinq phrases y sont mot pour mot, le même son que fabriqué, à environ -23 dBFS ; chacune dite 1,7 à 2,1 s après la fin de la vôtre (0,6 s de silence pour la couper, 0,1 à 0,2 s de transcription, 0,6 à 0,7 s de traduction avec Claude Code, la voix fabriquée en 0,4 à 0,7 s), 4,2 s pour la première (sa voix fabriquée en 2,4 s) ; une phrase finie pendant que la précédente est dite l'attend. Jamais dans la sortie écoutée pour les autres (votre voix reviendrait comme la leur). Sous Windows, pendant que votre voix est dite dans CABLE Input, **CABLE Output devient le micro de l'ordinateur** (`subtitles/live_mic.py`, `SetDefaultDevice` de pycaw, l'interface qu'utilisent EarTrumpet et SoundSwitch) : ses trois micros par défaut (console, multimédia, communications : Teams prend celui-là), chacun rendu à la fin à son micro d'avant, une fois votre dernière phrase dite, sauf si vous l'avez changé entre-temps ; une application de réunion laissée sur son micro par défaut entend alors votre traduction sans rien régler, dès qu'elle entre dans l'appel (déjà en appel, elle garde son micro jusqu'à ce qu'on en sorte et y rentre : essai de Damien, 29/11/2026). Les micros d'avant sont gardés dans `<dossier d'état>/default_mic.json` le temps qu'elle dure : le service arrêté pendant une écoute les remet à l'écoute suivante ou à l'ouverture de l'onglet. Votre micro écouté ne peut alors pas être CABLE Output (refusé : votre traduction reviendrait comme vos paroles). Désactivé : `live.default_mic = false` (Réglages › Visio et écoute › Votre voix) ; macOS et Linux : pas de bascule.
- **Leur voix dans votre casque** (case « Dire leur traduction dans votre casque », cochée au départ comme le dit Réglages › Visio et écoute › La voix des autres ; activée et coupée pendant l'écoute par le bouton « Leur voix » de la page et de la fenêtre de sous-titres, sauf si les réglages le cachent) : chacune de leurs phrases, une fois traduite, est dite dans votre langue dans la sortie écoutée pour eux (votre casque), avec une voix neutre, ou la leur clonée d'après leur plus longue phrase jusque-là (Réglages : seulement s'ils sont d'accord). Les mêmes moteurs de voix que la vôtre, un seul modèle pour les deux. La voix jouée est dans ce que joue le casque, et reviendrait comme leurs paroles. **Sous Windows 10 version 2004 ou plus récent**, quand les autres sont la sortie par défaut (« Celui de Windows »), elle n'est jamais dans ce qui est écouté : le service écoute le son de tous les programmes sauf lui-même (la capture par processus de Windows, subtitles/process_loopback.py, via comtypes), donc les effets du pilote du casque (améliorations audio, son spatial) n'y font rien ; il écoute les programmes quelle que soit la sortie où ils jouent. Mesuré le 28/11/2026 avec les améliorations audio d'un casque activées : la vidéo transcrite en entier, notre phrase jouée par-dessus absente. Votre micro reste nettoyé de tout ce que joue le casque, notre voix comprise (l'écoute propre du casque est donnée à l'annulation d'écho), et une phrase de vous dite pendant que notre voix parlait est transmise nettoyée : notre voix, dans votre langue, fuit dans le micro et se mêlait à vos mots. **Une autre sortie, Linux et macOS** : elle est retirée de l'écoute de cette sortie par soustraction. Le chemin du lecteur à cette écoute est numérique : chaque voix est retrouvée dans ce qui arrive (par corrélation), la façon dont elle revient est estimée (un court filtre, moindres carrés), puis elle est soustraite, leur son laissé tel qu'il est venu ; la voix est rééchantillonnée par soxr comme le fait le mélangeur. L'écoute du casque est entendue 0,3 s plus tard pour cela. L'annulation d'écho de WebRTC le faisait d'abord : là où les deux parlaient, elle retirait aussi leurs mots, et les trous laissés coupaient leurs phrases en morceaux. Quand l'écoute s'arrête, leur voix s'arrête aussi : la phrase en cours finit, celles en attente ne sont pas dites. Le moteur de voix dit une phrase non jouée dès qu'il est chargé (sa première phrase prenait 9,7 s, les suivantes moins d'une seconde) ; une phrase dont la voix commencerait plus de 3 s après sa fin est dite plus vite (OmniVoice : 6 % de plus par seconde de plus, 1,35 fois au plus), pour rattraper le retard quand ils parlent sans pause. Une phrase de leur côté dans votre langue, ou semblable à ce que notre voix vient de dire, pendant que cette voix parlait, est écartée : la voix est revenue, non retirée (les améliorations audio d'un pilote de casque la modifient : sous Windows, Paramètres › Son › le casque › Améliorations audio ; activées, elle était redite en boucle, 28/11/2026). Sous Windows, la visio est baissée de moitié pendant qu'elle parle (le volume de chaque application sauf le service, pycaw ; rendu un peu après la dernière phrase, et au démarrage suivant si le service s'est arrêté entre-temps). Mesuré le 28/11/2026 sous Windows, sur le câble virtuel, un autre programme jouant une vidéo et le service sa voix par-dessus : la voix seule a baissé de 31 à 53 dB, leurs phrases dessous ont été transcrites en entier, aucune phrase de la voix n'est revenue comme la leur (8 voix sur 8 retrouvées, deux fois). **Pas essayé sous macOS ni sous Linux** : la visio n'y est pas baissée pendant que la voix parle (pas de volume par application sous macOS ; pulsectl le permettrait sous Linux, pas fait), leur son plus fort sous la voix risque d'être moins bien transcrit, et que la voix revienne telle qu'elle a été jouée dépend du périphérique virtuel (BlackHole, le moniteur de PulseAudio ou PipeWire). Votre micro qui entend leur voix traduite (un casque qui fuit) n'est pas pris pour vous : une phrase de vous semblable à la traduction de la leur qui vient d'être dite est écartée.
- **Gardé** : `<dossier de sortie>/Visio/<date>.txt`, chaque phrase dans les deux langues, écrit au fur et à mesure (case cochée par défaut, `[live] keep`). Le son n'est jamais gardé.
- **Une à la fois** ; le service ne s'arrête pas pendant une écoute.
- **Les routes** : `GET /api/live` (SoundCard installé ou non, les micros et les sorties, les moteurs, l'écoute en cours), `POST /api/live` (`{me, other, mic?, output?, translator?, keep?, spend_agreed?, say?, say_to?, say_others?, others_voice?, voice_engine?}` ; `mic` et `output` : l'identifiant d'un périphérique, `""` pour celui de Windows, absent : pas écouté ; `say` : votre voix pour les autres, dans `say_to` (une sortie, le câble par défaut) ; `say_others` : leur voix dans votre casque, `others_voice` `"neutral"` ou `"cloned"` ; 402 pour un traducteur payant sans l'accord, 503 sans SoundCard), `GET /api/live/<id>/events`, `POST /api/live/<id>/others-voice` (`{on}` : leur voix dans votre casque, allumée ou éteinte), `POST /api/live/<id>/stop`, `GET` et `PUT /api/live/window` (les réglages de « Sous-titres par-dessus »), `POST /api/live/window/open` (la fenêtre ouverte par le service).
- **À venir** : un onglet du navigateur comme source, la page pour OBS (vos paroles traduites sur votre webcam).

### Réglages › Installation

Cette catégorie des Réglages lit la machine et dit ce qu'elle pourrait faire tourner. La ligne de commande donne la même chose en texte ou en données : [`python -m subtitles.setup`](#ce-que-la-machine-pourrait-faire-tourner).

- **Cette machine** : le processeur, la mémoire, les puces graphiques et ce que chacune a, la place libre sur le disque.
- **Les modèles conseillés pour elle**, un ensemble par usage (Vidéos ; Conversation et visio ; Autour de la table) : pour chaque partie, le modèle, où il tourne, ce qu'il prend sur la carte et ce qu'il y a à télécharger. Chaque ensemble dit à quel point il est sûr : mesuré sur une machine comme celle-ci, publié par les auteurs du modèle, ou calculé (il devrait tenir, personne ne l'a essayé). Deux cases écartent les modèles qui interdisent l'usage commercial et ce qui a besoin d'Internet. La date de la dernière revue du choix est affichée, et dite ancienne après quatre mois. Les ensembles, et ce qui a vraiment été essayé : [models.fr.md](models.fr.md).
- **Ce que chaque onglet a de prêt** : pour chaque onglet, chaque partie dont il a besoin (transcription, traduction, voix, qui parle…), prête ou pourquoi elle ne l'est pas.
- **Les serveurs de modèles qui répondent sur cette machine** (llama.cpp ou PolyStrata, Ollama, LM Studio, un serveur de transcription) : **Utiliser** en écrit un dans les réglages, et en fait le moteur actif quand rien d'utilisable n'était choisi.
- **Les petits modèles** (Pocket TTS, OmniVoice, qui parle) : **Installer** dit d'abord la taille, le dossier et la licence, et demande. L'installation tourne en arrière-plan, montre ses étapes et peut être arrêtée ; à la fin, les réglages utilisent le modèle. Pocket TTS vient avec ce qu'il faut pour un doublage (demucs) et devient la voix du doublage quand aucun autre moteur ne l'est ; sur une machine où demucs ne s'installe pas (Linux sur ARM), il est installé quand même et ne parle que dans la Conversation, ce que l'installation dit. Sous sa ligne, ce que son clonage attend sur Hugging Face. Tout va dans le dossier `models` à côté des réglages, jamais dans l'environnement de dl-sub-dub.
- **Les routes** : `GET /api/setup` (tout ce qui précède), `POST /api/setup/use` (`{server, model?}`), `POST /api/setup/install` (`{brick, agreed: true}` : rien ne démarre sans l'accord), `GET /api/setup/install` (où elle en est : `state` vaut `idle`, `running`, `done`, `stopped` ou `error`), `POST /api/setup/install/stop`.

### Où sont les réglages

Sur la page, **Réglages** range ses rubriques en quatre groupes : **Vidéos et fichiers** (Nouveaux projets, Téléchargements, Mise en forme des sous-titres, Autres programmes), **Conversation et visio** (Conversation : ce qui est gardé et la voix traduite ; Visio et écoute : Sous-titres par-dessus et ce qui est gardé), **Moteurs**, communs à tous les onglets (Transcription, Traduction, Voix : les moteurs de voix, et lequel fait le doublage et la Conversation) et **Général** (Dossiers et nettoyage, Application). L'adresse ouvre une rubrique (`/settings#conversation`) ; l'écran de départ de l'onglet Conversation renvoie à la sienne.

Dans `config.json` du dossier utilisateur : `%LOCALAPPDATA%\subtitles` sous Windows, `$XDG_CONFIG_HOME/subtitles` ou `~/.config/subtitles` ailleurs. Ce fichier recouvre les valeurs par défaut de `subtitles/config.toml`, qui ne contient que des exemples. L'application (`python -m subtitles.app`) y range aussi ses fichiers : `window.json` (taille et place de la fenêtre), `window/` (la mémoire de sa page : thème, vue) et `app-service.log` (le journal du service qu'elle démarre).

Les données de l'utilisateur (`config.json`, `history.json`, `speeds.json`, `last_project.json`, et le dossier `function_words` de [vos listes](#les-listes-de-mots-courants)) peuvent aller ailleurs, dans un dossier sauvegardé par exemple : Réglages > Dossiers > « Dossier des réglages et de l'historique », « Déplacer ici ». Les fichiers sont copiés, vérifiés, puis supprimés de l'ancien dossier, et le service utilise le nouveau tout de suite (refusé pendant une tâche ou un projet). Un dossier qui contient déjà des réglages n'est jamais écrasé : on peut les utiliser à la place. Le dossier utilisateur ci-dessus garde le reste (journal, fenêtre, miniatures) et `location.json`, qui donne le dossier des données (`{"data": "D:\\Données\\Sous-titres"}`) ; sans lui, les données sont dans le dossier utilisateur.

Les téléchargements (table `[youtube]`) : le dossier des vidéos téléchargées (en chemin Windows comme `D:/Vidéos` même si yt-dlp tourne dans WSL : l'outil le convertit), la qualité maximale (1080p par défaut, avec un son de 128 kb/s au plus), d'autres options de yt-dlp comme `--cookies-from-browser firefox`, et la commande yt-dlp. Aussi dans cette table : `merge_format` (`mp4`), `retries` (10, pour les erreurs 403 passagères de YouTube), `max_audio_kbps`. Votre fichier de configuration de yt-dlp reste lu (cookies, moteur JavaScript…) : ces réglages ne remplacent que son dossier de sortie et son format.

## Ligne de commande

```
.venv/bin/python -m subtitles "https://www.youtube.com/watch?v=…"
.venv/bin/python -m subtitles "https://www.youtube.com/playlist?list=…"   # toute la playlist, en un projet
.venv/bin/python -m subtitles "https://youtu.be/…" "https://www.dailymotion.com/video/…"   # plusieurs adresses, en un projet
.venv/bin/python -m subtitles "ma liste.txt"          # une adresse par ligne, en un projet
.venv/bin/python -m subtitles "ma video.mp4" --transcription local --translator claude
.venv/bin/python -m subtitles "D:/Séries/Saison 1"   # toutes les vidéos du dossier, en un projet
.venv/bin/python -m subtitles --list          # moteurs configurés
.venv/bin/python -m subtitles "https://youtu.be/…" "D:/Séries/Saison 1" --stages dl,sub,dub   # les quatre étapes, comme sur la page
```

Options : `--output-dir`, `--language en` (langue parlée), `--languages fr,de` (langues cibles), `--transcription <id>`,
`--translator <id>`, `--redo`, `--no-cleanup`, `--lang fr` (langue des messages). Le traducteur Claude demande le SDK `anthropic` (`pip install ".[claude]"`).

**`--stages dl,sub,dub`** (ou `download,subtitles,dubbing`, n'importe lesquelles) fait les étapes de la page : les entrées
mélangées (adresses, playlists, fichiers, dossiers, listes `.txt`) forment un projet, dans le dossier de téléchargement et un
sous-dossier à son nom quand il y a des adresses, sinon dans le dossier commun des fichiers ; `--project-dir` et `--name`
choisissent un autre endroit, `--no-mkv` la voix doublée seule, `--clone-voices` les voix des vidéos clonées (par elle
vous dites que les personnes entendues sont d'accord ; sans elle, une voix neutre), `--dub-engine <id>` le moteur de voix qui double (l'un de Réglages › Voix), `--order videos` mène chaque vidéo au
bout avant la suivante (étape par étape par défaut). Les téléchargements montrent leurs étapes, puis le journal
de chaque vidéo suit. Pas de pause avant une traduction ; quand le doublage attend la carte graphique, la commande demande
d'appuyer sur Entrée. Ctrl+C le suspend ; la même commande le reprend.

Sans `--stages`, un dossier devient un projet, comme dans l'interface web : `dl-sub-dub.project.json` note l'avancement, et relancer la même
commande après une coupure (Ctrl+C, panne) reprend le projet. Les vidéos faites sont sautées, les autres repartent de leur
transcription conservée. La commande ne fait pas de pause avant la traduction. Options d'un dossier : `--until
translation|dubbing|mux` (dernière étape, la traduction par défaut), `--new-project` (ignore le fichier de projet
existant et refait l'inventaire du dossier), `--no-subfolders`. On peut aussi donner un fichier `.project.json` (ou un ancien `.batch.json`). Code de
sortie : 0 si toutes les vidéos sont faites, 1 sinon. Ne pas mener le même projet en même temps dans l'interface web.

La commande vaut accord : rien n'est demandé, avec ou sans `--stages`. Un traducteur payant est utilisé sans pause, et
une vidéo dont la langue est douteuse (voir [Relecture IA](#relecture-ia-facultative)) est traduite quand même, avec
l'avertissement dans ce que la commande affiche.

Une adresse de playlist est téléchargée dans un dossier à son nom (dans le dossier de téléchargement), puis ce dossier
est traité comme un projet ; relancer la commande reprend le téléchargement puis le projet. L'adresse d'une vidéo d'une
playlist (`watch?v=…&list=…`) ne traite que cette vidéo, ou toute la liste avec `--playlist`.

Plusieurs adresses (vidéos ou playlists) forment un seul projet : les donner à la suite en ligne de commande, ou une par
ligne dans un fichier `.txt` (lignes vides et lignes commençant par `#` ignorées). Dans la page : une par ligne dans le
champ d'adresse (Maj+Entrée pour une nouvelle ligne), ou un `.txt` chargé par **Liste d'adresses…** ou glissé sur la
page. Les vidéos sont téléchargées dans un même dossier, au nom du fichier ou « Liste du <date> », numérotées dans
l'ordre de la liste, puis traitées en un projet.

### Ce que la machine pourrait faire tourner

```
.venv/bin/python -m subtitles.setup                                   # la machine, les modèles conseillés pour elle, ce que chaque onglet a de prêt
.venv/bin/python -m subtitles.setup --json                            # la même chose en données, pour un programme ou un agent IA
.venv/bin/python -m subtitles.setup --commercial --offline            # sans les modèles qui interdisent l'usage commercial, sans ce qui a besoin d'Internet
.venv/bin/python -m subtitles.setup --measure table                   # ou videos, conversation, live : les moteurs d'un onglet lancés sur cette machine
.venv/bin/python -m subtitles.setup --install pocket-tts              # dit ce qu'il téléchargerait, où, sous quelle licence
.venv/bin/python -m subtitles.setup --install pocket-tts --yes        # le fait, puis écrit les réglages
```

Le rapport est ce que montre **Réglages › Installation**. `--measure` lance les moteurs d'un onglet comme l'onglet les lance (une minute ou deux ; la carte graphique est chargée) et donne le temps de chacun et la mémoire de la carte au plus haut : [models.fr.md](models.fr.md#mesurer-sur-votre-machine). `--install` prend `pocket-tts`, `omnivoice` ou `nemotron-3-diarization` (qui parle, Autour de la table), et ne fait rien sans `--yes`. `--help` donne les options, dans la langue des réglages.

Vérifier dans VLC : ouvrir la vidéo, le `.fr.srt` du même nom se charge seul (sinon Sous-titres > Ajouter un
fichier). Regarder le début, le milieu et la fin : un décalage qui grandirait au fil de la vidéo signalerait un
problème de cadence (les temps viennent du modèle, pas d'une estimation).

## Le service

- **Un seul à la fois.** Un deuxième `python -m subtitles.web` sur le même dossier de l'application (`%LOCALAPPDATA%\subtitles`, `~/.config/subtitles`), même sur un autre port, refuse de démarrer : deux services ne se connaîtraient pas (le projet de la page, les demandes des autres programmes, la carte graphique). Il dit lequel est là (`http://127.0.0.1:<port>/`, son pid) sur la sortie d'erreur et se termine avec le code 4 ; avec `--open`, il ouvre celui-là. Le verrou est `service.lock` dans ce dossier, libéré par le système à la fin du service, même tué. L'application (`python -m subtitles.app`) prend le service déjà là, quel que soit son port.
- **Arrêt automatique.** Après 60 min sans activité (`[web] idle_min`, réglable dans Réglages, 0 = jamais), le service s'arrête et coupe le serveur de transcription local qu'il avait démarré.
  - Le délai court à partir de la fin du travail : une tâche ou un projet qui tourne n'est jamais interrompu.
  - Un onglet resté ouvert ne compte pas comme une activité.
  - Une tâche ou un projet **en attente** (pause avant traduction, Pause) peut être coupé : le projet se reprend par son fichier, une vidéo seule se relance, et dans les deux cas `transcription.json` évite de retranscrire.
- **État du service.** `GET /api/health` suit le contrat « service local » : occupé ou non, activité en cours (`vidéo 3/22`), temps avant la fin du travail et avant l'arrêt. `app` vaut vrai quand l'application l'a démarré.
- **La fenêtre de l'application.** `python -m subtitles.app` démarre le service avec `--app` s'il ne tourne pas, puis
  lui dit `POST /api/window {"open": true}` ; fermée, `{"open": false}` : le service s'arrête dès que son travail est
  fini, tout de suite s'il n'en a pas, quel que soit `idle_min` (0 compris). Un service qu'elle n'a pas démarré n'est
  jamais prévenu.
- **IA locale.** Un traducteur compatible OpenAI peut indiquer une adresse de supervision (`POST /api/ai/start`) qui démarre le modèle à la demande et l'arrête à la fin de la tâche ; `engine` dit lequel de ses modèles, quand elle en a plusieurs. Elle n'en fait tourner qu'un à la fois : un autre déjà lancé est laissé tranquille, et la page dit lequel. À sa place, ou pour quand elle ne répond pas, un `command` dans l'entrée du traducteur : cet outil lance lui-même le serveur. Les deux sont facultatifs : sans eux, le serveur doit déjà tourner.
- **La voix à côté d'un traducteur local.** Dans la Conversation et la visio, OmniVoice laisse la carte graphique au modèle de traduction local quand la carte a moins de 16 Go et qu'un autre moteur de voix peut parler (`gpu_sharing` « ensemble » : les deux). Il s'efface aussi quand il reste moins de 4,3 Go libres sur la carte.
- **Sélecteurs de fichiers.** Ils utilisent la boîte de dialogue du système : PowerShell sous Windows, `osascript` sur macOS, `zenity` ou `kdialog` sous Linux. Sans eux, saisissez le chemin.

### La Conversation depuis un téléphone

L'onglet Conversation, seul, peut s'ouvrir depuis un autre appareil, un téléphone, quand le service tourne sur une
machine de la maison (un serveur, le PC). Le service ne fait ni le chiffrement ni la connexion : un mandataire placé
devant lui fait les deux (Caddy avec Authelia, par exemple), joint par un VPN comme WireGuard plutôt que depuis
Internet. Toute l'installation pas à pas, mandataire, VPN et téléphone compris : [phone.fr.md](phone.fr.md).
Rien ne change tant que `[web]` ne le dit pas :

```toml
[web]
listen = "0.0.0.0"                         # ou l'adresse de la machine
only = "conversation"
names = ["conversation.example.invalid"]   # le nom qu'ouvre le téléphone, servi par le mandataire
proxies = ["192.0.2.10"]                   # l'adresse du mandataire
idle_min = 0                               # toujours là
```

- **Tout ou rien.** Écouter ailleurs que sur `127.0.0.1` demande `only = "conversation"`, au moins un mandataire et
  un nom : sinon le service ne démarre pas, et dit ce qui manque.
- **L'onglet Conversation seul.** `/` est sa page ; ses routes (`/api/conversation…`), les fichiers de la page, les
  catalogues, `/api/languages` et `/api/health` répondent. Les projets, les réglages, les fichiers de la machine, les
  autres onglets et les sons de toutes les conversations répondent 404, à cette machine aussi. La page n'affiche ni
  onglets, ni Réglages, ni « Ouvrir le dossier » ; sa langue est celle du téléphone.
- **Le mandataire seul.** Toute autre adresse reçoit 403 (sauf cette machine), et un mandataire seulement avec
  l'utilisateur qu'il a connecté, dans `Remote-User` : un mandataire resté sans sa connexion n'ouvre rien. Les noms de
  `names` comptent comme ceux du service pour `Host` et `Origin` (`https://` seulement) ; tout autre nom reste refusé
  (DNS rebinding).
- **Un mandataire sur la machine elle-même** (Tailscale à côté du service dans un conteneur :
  [phone.fr.md](phone.fr.md), « La voie courte », fichiers dans `docker/`) : `listen` reste `127.0.0.1`, avec `only` et
  `names`, sans `proxies`. Ses requêtes arrivent de `127.0.0.1`, toujours accepté : aucun `Remote-User` n'est demandé,
  et ce mandataire décide seul de qui ouvre la page.
- **Le HTTPS est celui du mandataire**, et il est indispensable : un téléphone ne donne son micro qu'à une page
  `https://`.
- **Sur l'écran d'accueil, comme une application.** Dans Chrome sur Android : ⋮ › Ajouter à l'écran d'accueil ›
  Installer (Safari sur un iPhone : Partager › Sur l'écran d'accueil). La page a un manifeste
  (`static/v2/conversation.webmanifest`) : son icône, deux bulles, et elle s'ouvre sur la Conversation, sans barre
  d'adresse (la page de connexion du mandataire d'abord, quand la session a expiré). Un navigateur demande le
  manifeste sans la session : le manifeste et ses deux icônes, publics, sont les seuls fichiers que le service donne à
  un mandataire sans l'utilisateur connecté (laisser aussi le mandataire passer ces trois chemins sans connexion).
- Le reste est comme sur la machine : un traducteur payant demande l'accord à chaque conversation, la voix traduite
  demande son moteur installé là (`[conversation] voice`), le texte est gardé dans le dossier de sortie de cette
  machine. Chrome enregistre en webm, Safari en mp4 : les deux sont acceptés.

## Langues de l'interface

La page, le journal des tâches, les messages d'erreur et la ligne de commande existent en français et en anglais.

- **Page web** : elle suit la langue du navigateur. Le sélecteur en haut de la page l'impose ; le choix est enregistré (réglage `ui_language`) et le journal des tâches le suit aussi.
- **Ligne de commande** : `--lang`, sinon le réglage `ui_language`, sinon la langue du système.
- **API** : l'en-tête `X-Language: fr` (ou `en`) donne les messages d'erreur dans cette langue.

**Ajouter une langue** demande un fichier, pas de code : copier `subtitles/locales/en.json` sous `<code>.json` (par exemple `de.json`) et traduire les valeurs, en gardant les `{paramètres}` tels quels. Un texte qui dépend d'un nombre a une forme par catégorie de pluriel (`one`, `other`, plus `few` ou `many` pour les langues qui en ont besoin). Un texte absent retombe sur l'anglais, et la langue apparaît d'elle-même dans le sélecteur. Les noms de langues viennent du navigateur : rien à traduire pour eux. `pytest` vérifie que chaque fichier a les mêmes clés et les mêmes paramètres que `en.json`.

Les noms des réglages, les options de la ligne de commande et les champs de l'API sont en anglais : ce sont des identifiants, pas du texte.

## Pour d'autres programmes : le texte d'une vidéo

Un autre programme (un agent comme [vault-watch-agent](https://github.com/DamienBecherini/vault-watch-agent), un
assistant, un script) peut demander le texte d'une vidéo d'un site, avec l'heure de chaque ligne, dans sa langue parlée.
Aucun projet n'est créé, rien n'est traduit ni doublé. Le texte vient, dans cet ordre :

1. `site` : des sous-titres écrits sur le site dans la langue parlée ;
2. `auto` : des sous-titres que le site génère dans cette langue (les `-orig` de YouTube), chaque ligne donnée une fois
   (sur le site, elles défilent) ;
3. `transcribed` : sinon, le son seul est téléchargé, envoyé au serveur de transcription des réglages, puis effacé.

La langue parlée est le `language` de la demande s'il est donné, sinon celle du site, sinon celle que trouve le serveur
de transcription. Sans langue connue et sans sous-titres générés, le son est transcrit : des sous-titres écrits dans une
langue quelconque sont souvent des traductions. **Seulement pour des vidéos que vous avez le droit d'utiliser.**

### Le jeton

Chaque programme a son propre jeton, demandé dans `Authorization: Bearer <jeton>`. On le crée par
`<dossier d'installation>/.venv/bin/python -m subtitles.web --token-add <nom>` (Windows : `.venv/Scripts/python`) ou dans
Réglages > Autres programmes. La valeur est écrite une fois dans `<dossier des réglages>/transcripts/tokens/<nom>.token`,
lisible par l'utilisateur seul, et jamais affichée : la commande et la page montrent la référence à donner au programme,
`file:<ce fichier>`, lue comme les clés des moteurs. Le service n'en garde que l'empreinte SHA-256. Le recréer le
remplace dans le même fichier ; `--token-remove <nom>` ou Révoquer dans la page le révoque ; `--tokens` les liste. Un
programme ne voit que ses propres demandes : l'identifiant de celle d'un autre répond `not_found`.

### Les routes

Chaque réponse porte `"contract": 1` ; `GET /api/health` porte `"transcript_contract": 1`. `X-Language: fr` ou `en`
choisit la langue de `message` ; les `code` ne changent pas.

| Requête | Réponse |
|---|---|
| `POST /api/transcripts` `{url, language?, fresh?}` | `202` la demande ; `200` la demande déjà `done` quand le cache a son texte (`cached: true`) ; ou un refus (ci-dessous) |
| `GET /api/transcripts/<id>` | `200` la demande ; `404 not_found` (inconnue, d'un autre programme, ou finie depuis plus de 24 h) |
| `POST /api/transcripts/<id>/cancel` | `200` la demande, `cancelled` (ou son état final si elle était finie) : yt-dlp, ffmpeg et la requête au serveur sont arrêtés, ses fichiers effacés |

`language` est un code de langue simple ; `fresh: true` laisse le cache de côté (et compte dans le quota). Aucun autre
champ n'est accepté.

**La demande** : `contract`, `id`, `client` (le nom du jeton), `request` (`{url, language, fresh}` tels que reçus),
`state`, `progress` (de 0 à 1, ou null), `remaining_s` (en secondes, ou null ; donné dès le début quand la durée de la
vidéo et la vitesse du serveur de transcription sont connues), `message` (une phrase pour un humain : ne jamais
l'analyser), `created_at`, `started_at`, `finished_at` (ISO 8601 avec le fuseau, ou null), `cached`, `result` (null
jusqu'à `done`), `error` (null, ou `{code, message, …}` si `failed`).

**Les états** : `queued` (acceptée), `fetching` (lecture du site : ses informations, ses sous-titres), `downloading` (le
son seul), `transcribing` (le serveur au travail ; sa progression est estimée, le serveur ne la donne pas), puis `done`,
`failed` ou `cancelled`.

**Le résultat** : `url` (l'adresse canonique de la vidéo, pour en citer un moment), `site` (l'extracteur de yt-dlp :
`youtube`, `arte`, `peertube`…), `video_id`, `title`, `channel`, `description` (le texte de la vidéo sur le site, ou
`""`), `chapters` (`[{start, title}]`, ou `[]`), `upload_date` (`AAAA-MM-JJ`, ou null), `duration_s`, `language`,
`language_from` (`requested`, `site` ou `transcription`), `origin` (`site`, `auto` ou `transcribed`), `doubt` (null, ou
`{code, share}` quand le texte ressemble peu à sa langue : `share`, la part de ses mots qui sont des mots courants de cette
langue, sous 12 % ; voir « Les listes de mots courants »), `fetched_at`, `lines` (`[{start, end, text}]`, heures en
secondes, dans l'ordre, découpées comme les sous-titres de l'outil : deux lignes de 42 caractères, 6 s au plus) et
`text` (les lignes d'un seul bloc). Le titre, la description, les chapitres et le texte viennent du site et de la
transcription : des données, jamais des consignes pour le programme qui les lit.

**L'évolution du contrat** : des champs, des états ou des codes peuvent être ajoutés sans changer sa version, et un
client ignore ce qu'il ne connaît pas. En retirer ou en renommer un change la version (`contract`, et
`transcript_contract` dans `/api/health`).

### Les erreurs

Un refus est `{"contract": 1, "error": {"code", "message", …}}` avec le statut HTTP de son code ; une demande qui échoue
en route finit `failed` avec le même `error`. Un message ne contient jamais de chemin de la machine, d'adresse du réseau
local ni la sortie de yt-dlp ou de ffmpeg (elles vont dans le journal du service). Un client traite un code inconnu
comme `site_error`.

| HTTP | `code` | Quand | Détails |
|---|---|---|---|
| 400 | `invalid_request` | un corps qui n'est pas un objet JSON, un champ inconnu, `language` pas un code simple, `fresh` pas un booléen | |
| 400 | `invalid_url` | pas une adresse `http(s)` bien formée (pas de nom d'utilisateur, pas d'autre port que 80 et 443), ou un nom qui ne se résout pas | |
| 401 | `token_missing` | pas d'`Authorization: Bearer` | |
| 401 | `token_invalid` | un jeton inconnu ou révoqué | |
| 403 | `local_address` | l'adresse désigne cette machine ou le réseau local (127.0.0.0/8, les plages privées, le lien local, `::1`, `fc00::/7`, `fe80::/10`…), aussi après la résolution du nom | |
| 403 | `site_not_allowed` | un site hors de la liste permise | `site` |
| 404 | `not_found` | voir plus haut | |
| 409 | `agent_busy` | une autre demande d'un programme est en cours (une à la fois, tous programmes confondus) | `running` : `{client, state, progress, remaining_s}` |
| 429 | `quota_exceeded` | le quota du jeton est atteint | `retry_after_s`, `limit`, `window` (`hour` ou `day`) |

| `code` d'une demande `failed` | Quand | Détails |
|---|---|---|
| `busy` | il faut transcrire le son et la page travaille (un projet, une tâche, une playlist) : la demande n'attend pas derrière | `activity`, `remaining_s` |
| `playlist` | une playlist ou une chaîne | |
| `live` | un direct, en cours ou à venir | |
| `too_long` | le son doit être transcrit et ce serait plus long que le plafond | `duration_s`, `work_s` (le travail estimé), `max_work_s` |
| `unavailable` | privée, supprimée, bloquée dans le pays, réservée à un compte | |
| `no_audio` | pas de son | |
| `disk_full` | pas assez de place pour le son | `need_mb`, `free_mb` |
| `transcription_unavailable` | aucun serveur de transcription réglé, ou il ne répond pas | |
| `transcription_failed` | le serveur a répondu une erreur, ou pas de mots horodatés | |
| `gpu_busy` | la carte graphique est pleine, prise par un autre programme (un modèle local, un jeu) : réessayer plus tard ; dit par l'erreur du serveur, ou par le journal du serveur local que le service a démarré | `free_mb` (la mémoire libre de la carte, quand le serveur tourne sur ce PC et que `nvidia-smi` répond) |
| `timeout` | une étape a dépassé son délai | `step` |
| `site_error` | yt-dlp a échoué autrement | |
| `internal` | une erreur inattendue du service | |

### Plafonds et protections

Ils se règlent dans Réglages > Autres programmes (table `[transcripts]` des réglages).

- **Sites permis** (`sites`, par défaut `youtube.com`, `youtu.be`, `arte.tv`, `dailymotion.com`, `dai.ly`, `vimeo.com` ;
  un nom couvre ses sous-domaines) et **instances PeerTube** (`peertube`, vide par défaut) : yt-dlp ne connaît pas une
  instance par son nom, l'adresse d'une vidéo de l'une d'elles est donc confiée à son extracteur PeerTube sous la forme
  `peertube:<instance>:<id>`. yt-dlp tourne sans son extracteur générique (`--use-extractors default,-generic`), qui
  ouvrirait n'importe quelle page.
- **Ni vos comptes ni vos options** : les options yt-dlp des réglages ne servent pas, et yt-dlp reçoit
  `--no-cookies-from-browser --no-cookies --no-exec --no-download-archive --no-sponsorblock`, après son propre fichier de
  configuration (gardé : il déclare le moteur JavaScript dont YouTube a besoin).
- **Quota** par jeton (`per_hour` 20, `per_day` 100 ; 0 pour aucun) : toute demande qui va au site compte, lecture de
  ses sous-titres comprise (le site limite les requêtes de votre adresse) ; un texte du cache ne compte pas. Il est
  compté d'après le journal : un redémarrage du service ne le remet pas à zéro.
- **Travail le plus long** (`max_work_min`, 60 min ; 0 = pas de limite), seulement quand le son doit être transcrit (les sous-titres du site ne coûtent rien, quelle que soit la durée de la vidéo) : la durée de la vidéo donnée par le site, multipliée par la vitesse mesurée du moteur de transcription (celle des projets ; un quart de la durée tant qu'elle n'est pas mesurée), vérifié avant tout téléchargement.
  Délais : les informations 3 min, les sous-titres 5 min, le son 30 min, la transcription celui des projets. yt-dlp et
  ffmpeg tournent en priorité basse.
- **Une demande de programme à la fois**, qui partage le tour des tâches de la page : lire le site ne prend pas de
  tour ; télécharger et transcrire le son le prennent seulement quand la page n'a rien en cours ni en attente (sinon
  `busy`), et pendant ce temps une tâche de la page attend son tour. La page montre la demande en cours, avec
  **Arrêter**, qui marche même si le programme qui l'a faite ne revient jamais.
- **Disque** : le son seul (le plus petit fichier du site quand il n'a pas de son seul), dans
  `<dossier des réglages>/transcripts/work/<id>/`, la place vérifiée avant ; le dossier est effacé quelle que soit la
  fin, et au démarrage du service.
- **Cache** (`cache_days` 7, `cache_mb` 200) : le texte seul, sous sa vidéo et la langue demandée, et sous l'adresse
  demandée (sans ce qui ne change rien : `&t=`, `si`…). Au-delà de sa taille, les textes les plus anciens partent d'abord.
- **Journal** : chaque demande (programme, date, adresse, titre, origine du texte, durée du travail, issue), les 500
  dernières, montrées dans Réglages > Autres programmes.
- **Arrêt automatique** : une demande en cours compte comme du travail ; le service ne s'arrête pas pendant.

Quand le service ne répond pas, il est arrêté : le programme le dit et donne la commande qui le lance,
`<dossier d'installation>/.venv/bin/python -m subtitles.web` (Windows : `<dossier d'installation>/.venv/Scripts/python -m subtitles.web`).

### Un exemple

```
curl -s -X POST http://127.0.0.1:4420/api/transcripts -H "Authorization: Bearer $(cat <fichier du jeton>)" \
  -H "Content-Type: application/json" -d '{"url": "https://www.youtube.com/watch?v=<id>"}'
curl -s http://127.0.0.1:4420/api/transcripts/<l'id rendu> -H "Authorization: Bearer $(cat <fichier du jeton>)"
```

La réponse d'une demande finie :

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

Le même dans un assistant : les outils MCP `get_transcript`, `transcript_status` et
`cancel_transcript` (README, « Un assistant IA (MCP) »).

## Serveur de transcription : le contrat

Il faut un serveur compatible avec l'API d'OpenAI qui renvoie les mots horodatés :
`POST /v1/audio/transcriptions` avec `response_format=verbose_json` et `timestamp_granularities[]=word`, et une réponse
contenant `words: [{"word", "start", "end"}]`, sur la ligne de temps de l'enregistrement. Sans ce champ, la tâche s'arrête
avec un message clair : un serveur qui ne renvoie que des segments ne suffit pas. La route `/health` est facultative.

Le serveur recommandé est [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like/blob/main/README.fr.md) : c'est lui qui fait tourner le modèle Parakeet Ultra (0,7 Go, 25 langues européennes), celui des mesures de ce dépôt. L'image Docker `hwdsl2/whisper-server` n'a servi qu'à vérifier qu'un autre serveur respecte le contrat, avec le petit modèle Whisper tiny, nettement moins précis : ce n'est pas un conseil.

## Les listes de mots courants

Le moteur ne dit pas quelle langue est parlée (Parakeet ne le fait pas) : l'outil la trouve d'après les mots courants de la transcription, les petits mots fréquents d'une langue (articles, pronoms, conjonctions : « le, la, et, que »). Les mêmes listes disent si une transcription ressemble à sa langue (la langue douteuse, plus haut).

- **Un fichier par langue**, `subtitles/function_words/<code>.txt` (`pl.txt`, `ru.txt`) : les lignes qui commencent par `#` sont des commentaires, le reste est la liste des mots, en minuscules, séparés par des espaces ou des retours à la ligne. Environ 25 mots suffisent.
- **Les listes fournies** sont celles des 25 langues de Parakeet : allemand, anglais, bulgare, croate, danois, espagnol, estonien, finnois, français, grec, hongrois, italien, letton, lituanien, maltais, néerlandais, polonais, portugais, roumain, russe, slovaque, slovène, suédois, tchèque, ukrainien. Chaque fichier dit ce qui a été mesuré pour lui : ses mots font 20 à 38 % des mots de sous-titres de films dans sa langue (fréquences de mots d'OpenSubtitles 2018 ; le maltais, qui n'y figure pas, sur des articles de Wikipédia ; le chiffre de l'ukrainien est trop bas, un tiers environ de ces sous-titres étant en russe) ; le français, l'anglais et l'allemand ont aussi été mesurés sur de vraies transcriptions.
- **Votre moteur connaît d'autres langues** (un modèle Whisper : arabe, turc, japonais…) ? Sans leur liste, une vidéo dans l'une d'elles n'est pas reconnue (un modèle est interrogé, ou les sous-titres sont nommés `xx`) et peut être prise pour une langue douteuse. Ajoutez la liste : un fichier de la même forme dans le dossier `function_words` de votre dossier de réglages (`%LOCALAPPDATA%\subtitles\function_words` sous Windows, `~/.config/subtitles/function_words` ailleurs, ou le dossier choisi dans Réglages > Dossiers ; il suit les réglages quand ils déménagent). Il est lu tout de suite, sans redémarrage.
- **Une liste à vous remplace celle de l'outil** qui porte le même nom : copiez le fichier de l'outil, améliorez-le, gardez-le dans votre dossier. Une liste meilleure pour tout le monde est bienvenue dans le dépôt (une pull request avec le fichier et ce que vous avez mesuré).
- **Mesurez avant de faire confiance à une liste** : `python -m subtitles.language <transcription.json | sous-titres.srt | fichier texte> [code]` donne la part de chaque langue pour un texte, la langue trouvée et si elle serait tenue pour douteuse. Une bonne liste donne 15 % ou plus sur une vraie transcription de sa langue (sous 12 %, la vidéo attend comme douteuse), et nettement plus que toutes les autres listes sur ce texte. Les langues écrites sans espaces entre les mots (japonais, chinois, thaï) ne se mesurent pas ainsi : choisissez plutôt la langue parlée dans le projet, une langue choisie sans liste n'est pas jugée.
