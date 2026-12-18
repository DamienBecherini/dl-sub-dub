# Sécurité

**Français** · [English](SECURITY.md)

dl-sub-dub tourne sur votre machine, pour vous seul. Sa page est servie par un petit service local ; il lit des vidéos,
appelle les moteurs que vous avez choisis, et écrit sous-titres et pistes doublées à côté de vos vidéos. Cette page
liste ce qui vous protège, vous, vos clés et votre machine, où cela se trouve dans le code, et ce qui n'est pas couvert.

## En un coup d'œil

| Risque | Ce qui l'empêche | Où |
|---|---|---|
| Un autre ordinateur atteint le service | Il n'écoute que sur `127.0.0.1`, sauf si `[web]` ouvre l'onglet Conversation seul à un mandataire qui connecte l'utilisateur (voir Le réseau) | [`web/server.py`](subtitles/web/server.py), `serve` ; [`web/remote.py`](subtitles/web/remote.py) |
| Un site que vous visitez pilote l'API (CSRF) | Les `POST`/`PUT` portant l'`Origin` d'un autre site sont refusés, comme toute requête que le navigateur dit faite par un autre site (`Sec-Fetch-Site`) | `Handler._foreign` |
| Un site envoie un formulaire qui se lit comme du JSON | Un corps n'est lu comme du JSON que si la requête le dit (`Content-Type: application/json`), ce qu'une page d'un autre site ne peut pas envoyer sans demander d'abord au service ; tout le reste est refusé (415). Un second verrou après `Origin` | [`web/router.py`](subtitles/web/router.py), `Request.json` |
| Un site atteint le service sous son propre nom (DNS rebinding) | Tout `Host` autre que `127.0.0.1` ou `localhost` sur le port est refusé (les noms de `[web] names` sont acceptés aussi quand la Conversation est ouverte depuis un téléphone) | `Handler._foreign` |
| Un site affiche la page dans un cadre caché et guide vos clics (clickjacking) | `X-Frame-Options: DENY` et `frame-ancestors 'none'` sur chaque réponse | `Handler._security_headers` |
| Un site lit les réponses de l'API | Aucun en-tête CORS n'est envoyé : le navigateur les cache aux autres sites | `Handler._send` |
| Une clé d'API écrite en clair dans un fichier | Refusée : une clé est une référence, `env:NOM`, `file:/chemin` ou `sops:/fichier.env#NOM`, lue seulement à l'usage | [`config.py`](subtitles/config.py), `save`, `resolve_key` |
| Un fichier nommé `.mp4` qui est un programme | Les médias sont seulement lus (ffprobe, ffmpeg) ; **Ouvrir** ne lit que les extensions de vidéo et de son, par le lecteur du système | [`web/desktop.py`](subtitles/web/desktop.py), `open_path`, `PLAYABLE` |
| Une commande construite à partir d'un nom ou d'un titre | Chaque programme est lancé avec une liste d'arguments, jamais par un shell | partout où `subprocess` sert |
| Le site d'une vidéo donne un code de langue piégé (`../../x`) à l'une de ses pistes | Le code nomme un fichier et va dans des options de yt-dlp : seul un code simple (lettres, chiffres, tirets) est accepté, les autres pistes ne sont pas proposées | [`tracks.py`](subtitles/tracks.py), `is_language` |
| Une langue demandée qui est un chemin (`?language=../../x`) | Elle nomme le fichier de la traduction gardée : seul un code simple est accepté, la même règle | [`web/routes/projects.py`](subtitles/web/routes/projects.py), `item_subtitles` |
| Une liste de fichiers envoyée à la place d'un son (la Conversation) | ffmpeg reçoit ce qu'un son peut être (WebM, Ogg, MP4, WAV, MP3, FLAC) et l'ordre de lire ce fichier seul : une liste de lecture ou une liste de fichiers est refusée, pas suivie jusqu'à ce qu'elle nomme | [`web/conversation.py`](subtitles/web/conversation.py), `SOUND_ALONE` |
| Un programme nommé comme l'un des nôtres (`ffmpeg.exe`) dans le dossier d'où l'outil est lancé | Windows regarde d'abord dans le dossier courant : ici un programme n'est cherché que dans le `PATH`, et Windows reçoit la même consigne pour ce qui est lancé par son nom | [`programs.py`](subtitles/programs.py) |
| Un chemin qui sort du dossier de la page | Les fichiers statiques ne sont servis que depuis `web/static/` | [`web/routes/pages.py`](subtitles/web/routes/pages.py), `static_file` |
| Un script glissé malgré tout dans la page | Une politique de sécurité du contenu (CSP) stricte : seuls les fichiers de script du service s'exécutent (pas de code en ligne, pas d'eval, rien d'ailleurs), et la page ne parle qu'au service | `CSP` dans `web/server.py` |
| Un fichier glissé sur la page remplit le disque | La page dit où il sera copié et la place restante, et demande d'abord ; le service refuse une copie pour laquelle le disque n'a pas la place | [`web/routes/videos.py`](subtitles/web/routes/videos.py), `upload_room`, `upload_file` |
| Un fichier glissé sur la page en écrase un autre | Seul son nom est gardé (sans dossier), et il va dans le dossier de sortie ; un autre fichier du même nom reste, la copie prend « nom (2).ext » | [`web/routes/videos.py`](subtitles/web/routes/videos.py), `upload_file`, `free_name` |
| Un titre, une ligne de journal ou un sous-titre qui contient du HTML | La page écrit du texte, jamais du HTML : Preact l'échappe ; le seul HTML vient des catalogues de l'outil | [`web/static/v2/`](subtitles/web/static/v2/) |
| Une requête trop grosse | Les corps JSON de plus de 5 Mo sont refusés | [`web/router.py`](subtitles/web/router.py), `Request.json` |
| Un disque plein, un fichier coupé en deux | Place libre vérifiée avant un téléchargement et avant un MKV, avec un message clair | [`space.py`](subtitles/space.py) |
| Un yt-dlp ancien, ou remplacé à votre insu | Son âge est lu dans sa propre version (rien n'est demandé sur le réseau) ; la mise à jour ne se fait que sur votre clic, par `yt-dlp -U`, qui télécharge sa version officielle depuis ses publications GitHub et la vérifie ; jamais pendant un téléchargement ; installé avec pip ou un paquet, seule la commande est affichée | [`ytdlp.py`](subtitles/ytdlp.py) |
| Un autre programme demande le texte de vidéos (`/api/transcripts`) | Un jeton nommé par programme, sa valeur seulement dans un fichier lisible par vous ; sites permis seulement, pas d'extracteur générique, pas d'adresse de votre machine ni de votre réseau ; un quota par programme ; une demande à la fois, arrêtée depuis la page | [`transcripts/`](subtitles/transcripts/), [`web/transcript_jobs.py`](subtitles/web/transcript_jobs.py) |
| Un service oublié en marche | Il s'arrête seul après une heure sans activité (réglage) et, démarré par l'application, une fois sa fenêtre fermée et son travail fini (`POST /api/window`, sous les mêmes protections que tout `POST`) | [`web/idle.py`](subtitles/web/idle.py) |

## Le réseau

- **Local seulement, par défaut.** Le service écoute sur `127.0.0.1:4420`. Rien sur votre réseau ne peut l'ouvrir.
- **La Conversation depuis un téléphone** (désactivée par défaut ; docs/reference.fr.md, « La Conversation depuis un
  téléphone »). Avec `[web] listen` réglé ailleurs, le service refuse de démarrer sans `only = "conversation"`,
  `proxies` et `names`. Alors seul l'onglet Conversation est servi (les projets, les réglages, les fichiers de la
  machine répondent 404, à cette machine aussi), seuls les mandataires listés peuvent se connecter, et seulement avec
  l'utilisateur qu'ils ont connecté (`Remote-User` ; sauf le manifeste de la page et ses deux icônes, publics) ; les noms listés sont acceptés dans `Host` et dans une `Origin`
  en `https://`, aucun autre. Le chiffrement et la connexion sont ceux du mandataire : placez-le derrière un VPN
  plutôt que sur Internet. Un mandataire placé sur la machine du service elle-même (Tailscale à côté de lui dans
  un conteneur : docs/phone.fr.md, « La voie courte ») arrive de `127.0.0.1`, que le service accepte toujours : aucun
  utilisateur connecté n'est alors demandé, et ce mandataire décide seul de qui ouvre la page (tout appareil de votre
  réseau Tailscale ; n'activez jamais Funnel). Le service croit `Remote-User` venant de l'adresse de `proxies` et ne peut rien vérifier
  de plus : rien d'autre ne doit pouvoir atteindre son port depuis cette adresse. Dans un conteneur, le port n'est publié par défaut que
  sur sa machine, parce que Docker peut montrer tous les appelants sous une seule adresse ([docker/README.md](docker/README.md)). Pour tout le reste, s'en servir depuis une autre machine demanderait de l'exposer
  vous-même, ce que l'outil ne fait pas et ne recommande pas.
- **Les requêtes venues de pages web.** Une page ouverte dans votre navigateur peut envoyer des requêtes à
  `127.0.0.1`. Quatre verrous l'en empêchent :
  - **Origin.** Un navigateur envoie toujours `Origin` avec un `POST` ou un `PUT`. Celle d'un autre site est refusée
    avant toute route. Les scripts et la ligne de commande n'en envoient pas et ne sont pas concernés.
  - **Sec-Fetch-Site.** Le navigateur dit lui-même qui a fait une requête. Celle d'un autre site, ou d'un autre port
    de cet ordinateur, est refusée, lecture comprise ; seule l'ouverture de la page depuis un lien reste possible.
  - **Host.** Un site peut faire pointer son propre nom vers `127.0.0.1` (DNS rebinding) pour paraître de même
    origine. Ses requêtes portent pourtant son nom dans `Host`, qui est refusé.
  - **Cadres.** La page refuse de s'afficher dans un autre site : aucun clic là-bas ne peut tomber sur un bouton ici.
- **Politique de sécurité du contenu.** Chaque réponse porte `default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data: https:; manifest-src 'self'`… La page n'a ni script en ligne ni gestionnaire en ligne (le thème et la taille sont posés par `static/boot.js`) : même un texte qui passerait l'échappement ne pourrait ni s'exécuter ni rien envoyer ailleurs. Les images peuvent venir de sites `https:` : les vignettes des adresses de vidéos.
- **Pas de lecture par d'autres sites.** Sans en-têtes CORS, le navigateur cache chaque réponse de l'API aux autres
  origines.

## Vos clés

- **Jamais en clair.** Les réglages refusent une clé en clair : un traducteur ou un serveur de transcription prend une
  *référence* (`env:ANTHROPIC_API_KEY`, `file:C:/clés/claude.txt`, `sops:D:/secrets/ia.env#CLE`). La clé est lue au
  moment d'un appel, et `sops` est lancé avec une liste d'arguments.
- **La page et l'API montrent** la référence, jamais la clé.
- **La procédure pour agent** ([AGENTS.md](AGENTS.md)) interdit à un agent IA d'écrire une clé dans un fichier ou dans
  la conversation, et fait demander avant tout ce qui exige un mot de passe, un compte ou un service payant.

## Fichiers et programmes

- **Les médias sont des données.** Vidéos et sons sont lus par ffprobe, ffmpeg et yt-dlp, jamais exécutés. Un
  programme renommé `.mp4` fait échouer l'étape avec un message « fichier illisible ».
- **Ouvrir** ne lit qu'un fichier dont l'extension est une vidéo ou un son (`.mp4 .mkv .webm .mov .avi .m4a .mp3
  .opus .ogg .wav .flac`), dans le lecteur par défaut : sous Windows, `os.startfile` choisit le programme d'après
  l'extension, un `.mp4` part donc dans le lecteur vidéo. Montrer un dossier passe par l'explorateur, le chemin en
  argument.
- **Pas de shell.** yt-dlp, ffmpeg, ffprobe, PowerShell (boîtes de dialogue), osascript, zenity, kdialog, sops, WSL
  et le moteur de doublage sont lancés avec des listes d'arguments. Le PowerShell des boîtes de dialogue lit le
  dossier de départ, son titre et son filtre dans son environnement, et l'AppleScript de macOS les reçoit en
  arguments : jamais collés dans du code (PowerShell termine aussi une chaîne entre guillemets à une apostrophe
  typographique, comme dans un dossier « d’été »).
- **Les adresses.** Seules les adresses `http://` et `https://` vont à yt-dlp, après ses options et après `--` : une
  entrée ne peut pas devenir une option. L'adresse écrite dans un fichier vidéo (celle d'où il a été téléchargé) n'est contactée que
  si vous demandez les pistes de son site.
- **Ce que dit le site d'une vidéo est une donnée.** Son titre nomme le fichier : yt-dlp y remplace les caractères
  qu'un disque refuse, et l'outil le coupe à la longueur qu'un nom de fichier accepte. Le code de langue d'une piste
  est vérifié avant de nommer un fichier.
- **Vos fichiers restent les vôtres.** Le nettoyage ne touche que le dossier de travail `.work/` (audio extrait,
  copies, journaux et, si vous le demandez, les dossiers entiers des vieilles vidéos). Sous-titres, vidéos et MKV à
  côté de vos vidéos ne sont jamais supprimés. Un sous-titre retouché à la main n'est pas écrasé, sauf si vous
  demandez de refaire.

## Autres programmes

Un agent ou un script peut demander le texte d'une vidéo (`/api/transcripts`, contrat dans la
[référence](docs/reference.fr.md#pour-dautres-programmes--le-texte-dune-vidéo)). Cela fait travailler votre machine sans
passer par la page, donc :

- **Un jeton par programme**, dans `Authorization: Bearer`, créé par `--token-add <nom>` ou dans Réglages > Autres
  programmes. Sa valeur est écrite une fois dans un fichier lisible par vous seul (`0600` ; sous Windows, dans votre
  dossier d'utilisateur), jamais affichée ni écrite dans un journal ; le programme la lit par une référence (`file:…`),
  comme les clés des moteurs. Le service n'en garde que l'empreinte SHA-256. Un programme ne voit que ses propres
  demandes. Le jeton nomme le programme (le journal, le quota) et empêche un programme qui ne le connaît pas de demander
  par erreur ; ce n'est pas encore une barrière (voir plus bas).
- **Les adresses** : `http(s)` seulement, sans nom d'utilisateur, sur les ports habituels ; un site de la liste permise ;
  le nom est résolu, et une seule adresse de votre machine ou de votre réseau local suffit à la refuser. yt-dlp tourne
  sans son extracteur générique, qui ouvrirait n'importe quelle page : seuls les extracteurs de sites connus lisent
  l'adresse. Le serveur de transcription de vos réglages n'est pas concerné (il peut être sur une autre machine de la
  maison).
- **Pas vos comptes** : aucune des options yt-dlp de vos réglages, et `--no-cookies-from-browser --no-cookies --no-exec
  --no-download-archive --no-sponsorblock` après le fichier de configuration de yt-dlp.
- **Des plafonds** : un quota par programme, par heure et par jour (toute demande qui va au site, ses sous-titres
  compris), le travail le plus long (la transcription estimée avant tout téléchargement), un délai par étape, une priorité basse pour
  yt-dlp et ffmpeg.
- **Un seul travail lourd à la fois** : lire un site est léger ; télécharger et transcrire le son prennent le même tour
  que les tâches de la page, seulement quand la page n'a rien en cours ni en attente. La page montre la demande avec
  **Arrêter**, qui tue les processus et ferme la connexion au serveur même si le programme ne revient jamais ; le dossier
  de travail (le son seul) est effacé quelle que soit la fin, et au démarrage du service.
- **Ce qu'il répond** : le texte, le titre et la description du site, jamais un chemin de votre machine ni la sortie de
  yt-dlp. Ce sont des données : un programme qui les lit ne doit pas les prendre pour des consignes (vault-watch-agent
  les met entre balises).

## Ce qui quitte votre machine

- **Vers le serveur de transcription réglé** : l'audio de chaque vidéo, de chaque tour d'une conversation, de chaque
  phrase d'une écoute. Faites-le tourner chez vous (le serveur
  recommandé tourne sur votre ordinateur ou votre serveur domestique) ; sur le réseau local il circule comme vous
  l'avez réglé (`http://` sur un réseau local).
- **Vers le traducteur réglé** : le texte des sous-titres. Un modèle local garde tout chez vous ; une API (Claude ou
  une autre) reçoit le texte, en HTTPS, selon ses propres conditions. La relecture IA, quand vous l'activez, envoie ce
  texte au modèle choisi pour elle, et la question « quelle langue est parlée ? » d'une vidéo douteuse envoie environ
  1 500 caractères de sa transcription au modèle que vous y choisissez. Avec un modèle payant, un projet s'arrête avant
  de dépenser et affiche son estimation, quel que soit l'ordre du travail, sauf si vous avez demandé à ne plus être
  interrogé pour ce projet ; la ligne de commande ne demande pas (la commande vaut accord).
- **Vers les sites des vidéos** : ce que yt-dlp demande, comme quand vous les regardez ; des cookies seulement si vous
  avez ajouté vous-même `--cookies-from-browser`.
- **Vers Hugging Face** : le téléchargement des modèles de voix au premier usage (doublage, voix traduite), chacun à
  une révision fixée : le modèle de reconnaissance de voix du doublage et la voix neutre de Pocket TTS dans le code,
  les modèles de Pocket TTS dans son paquet. Un moteur écrit à la main avec le nom d'un modèle (`k2-fsa/OmniVoice`)
  prend sa dernière version. Le jeton de votre compte ne sert qu'à imiter une voix avec Pocket TTS (sa voix toute
  faite n'en demande pas). Vous le donnez par `hf auth login` dans l'environnement du moteur, ou dans le champ que la
  page montre là où un clonage est demandé : le jeton va alors à cet environnement par l'entrée standard d'un programme
  (jamais sur une ligne de commande), le paquet `huggingface_hub` le garde dans son propre dossier, et dl-sub-dub ne
  l'écrit ni dans ses réglages ni dans un journal. Ce champ et ses routes ne sont pas servis à un autre appareil.
- **Quand vous installez un modèle depuis Réglages › Installation** (ou `python -m subtitles.setup --install`), et
  seulement alors : ses paquets depuis PyPI et l'index de PyTorch, aux versions que nomme `subtitles/models.toml` ; son
  modèle depuis Hugging Face, à une révision fixée ; le fichier des empreintes des voix depuis son dépôt, gardé
  seulement si son SHA-256 est celui attendu. La page dit d'abord la taille et la licence. Les paquets que ceux-là
  entraînent viennent aux versions de `subtitles/models-constraints.txt`, celles avec lesquelles l'installeur a été
  essayé. Aucun n'est comparé à une empreinte connue (`--require-hashes` de pip) : un paquet remplacé sur son index
  sous la même version serait installé.
- **Vers Tailscale**, seulement dans la voie courte du téléphone
  (docs/phone.fr.md) : un compte chez eux, et la page portée par son réseau, chiffrée entre vos appareils.
- **Rien d'autre** : ni télémétrie, ni compte pour l'outil lui-même, ni vérification de mise à jour.

## Vos droits sur les vidéos

Ne traitez que des vidéos que vous avez le droit d'utiliser, et ne clonez une voix (doublage) qu'avec ce droit aussi.
L'outil ne le vérifie pas à votre place : un doublage dit la traduction avec une voix neutre, et ne clone les voix
d'une vidéo que pour un projet (ou une vidéo) où vous avez coché que les personnes entendues sont d'accord. Une voix
est une donnée personnelle ; cette case est votre parole.

Dans une conversation, votre voix est clonée pour dire votre traduction ; celle de la personne en face seulement
comme le disent les réglages (`other_voice` : neutre sauf si elle est d'accord, par défaut ; ou clonée : demandez-lui d'abord, le modèle de
Pocket TTS exige son consentement explicite). Ce
qu'il faut des voix à la voix traduite (l'extrait dont une voix est clonée, les phrases dites) vit dans un dossier
temporaire, effacé deux minutes après la fin de la conversation ; aucun extrait n'est gardé d'une personne dite avec
la voix neutre. Les sons des tours ne sont gardés que si vous le demandez (non par défaut).

Autour de la table, les personnes que vous nommez peuvent être reconnues les jours suivants, si vous cochez la case :
ce qui est gardé est une empreinte de 256 nombres par personne, jamais leur son ni leurs phrases, effacée 7 jours
après avoir été gardée la première fois ([docs/table.fr.md](docs/table.fr.md)). Une voix est une chose personnelle :
prévenez les personnes à table, et ne cochez que si elles sont d'accord.

## Ce dont il ne protège pas

- **Un programme qui tourne déjà sur votre machine** sous votre compte peut appeler l'API comme la page (sans
  `Origin`) : le service fait confiance à votre session, comme tout outil local. Le jeton des autres programmes n'y
  change rien : un tel programme peut lire son fichier, et les autres routes restent ouvertes.
- **Une redirection faite par un site permis.** L'adresse demandée par un autre programme est vérifiée, pas l'endroit
  où un extracteur de ce site peut être envoyé ensuite.
- **Un serveur de transcription qui ne surveille pas la connexion.** Arrêter une demande d'un autre programme (ou une
  tâche) pendant la transcription ferme la connexion ; transcription-handy-like s'arrête alors, un autre serveur peut
  finir son travail d'abord, et sous Windows la demande ne se termine qu'avec sa réponse.
- **Une faille de ffmpeg, de yt-dlp ou de votre lecteur vidéo** qu'un fichier piégé exploiterait. Gardez-les à jour
  (`yt-dlp -U`, votre gestionnaire de paquets, les mises à jour de VLC).
- **Les réglages eux-mêmes.** Une commande que vous écrivez dans les réglages (la commande à qui le texte d'une conversation est remis, un serveur de transcription démarré à
  la demande, le Python du doublage, des options de yt-dlp) est lancée telle quelle : elle est la vôtre.
- **Le réseau local.** L'audio envoyé à un serveur de transcription en `http://` peut être lu sur ce réseau.
- **Un fichier de projet écrit par quelqu'un d'autre.** `dl-sub-dub.project.json` contient des chemins et des
  réglages, utilisés comme les vôtres : un chemin vers un partage réseau est contacté, par exemple. N'ouvrez que vos
  propres projets.
- **Un assistant IA branché par MCP** agit avec vos droits, comme la page. Les titres des vidéos qu'il lit viennent
  des sites : ce sont des données, pas des consignes, et c'est à l'assistant de les traiter ainsi.

## Signaler un problème

**Donner mon avis**, dans la page, prépare le signalement et n'envoie rien lui-même : un ticket du dépôt pour un avis,
un bug ou une idée, et pour une faille de sécurité le signalement privé du dépôt (onglet Security, « Report a
vulnerability »), jamais un ticket public, ou un e-mail à l'auteur. Ce qu'il joint est montré avant : la version, et
seulement si vous cochez la case le système, Python et les sortes de moteurs (local ou distant, leur type), jamais un
chemin, une adresse ni un nom (`GET /api/about`). Sans la page : ouvrez un ticket, utilisez le signalement privé de
l'onglet Security, ou écrivez à l'auteur via [damien.becherini.fr](https://damien.becherini.fr).
