# La Conversation sur un téléphone : l'installation

*[English](phone.md)*

<img src="images/fr/conversation-phone-light.png" alt="La Conversation sur un téléphone : l'onglet seul, deux tours, un bouton par personne" width="280">

dl-sub-dub fonctionne de deux façons :

| | Sur votre ordinateur | Sur un serveur de la maison, pour un téléphone |
|---|---|---|
| Ce qui est servi | Toute la page : les vidéos, la Conversation, la visio, les réglages | L'onglet Conversation seul |
| Qui l'ouvre | Cet ordinateur seulement (`127.0.0.1`) | Un téléphone ou une tablette, par un mandataire qui vous connecte (ou Tailscale, la voie courte) |
| Comment | Par défaut : rien à régler (README, « Installation ») | Les réglages `web` de l'étape 1, sur la machine qui fait tourner le service |

La façon se choisit sur la machine qui fait tourner le service, pas selon l'appareil qui ouvre la page : un téléphone
ne fait pas tourner le service, il ouvre la page d'une machine qui le fait. Pour avoir les deux, on l'installe deux
fois : sur l'ordinateur comme d'habitude, et sur une machine qui reste allumée comme ci-dessous. Les deux
installations n'ont rien en commun, sauf, si vous le voulez, le serveur de transcription.

Ce guide décrit la seconde façon, de rien jusqu'à l'icône sur l'écran d'accueil du téléphone :

```
téléphone ── VPN ── mandataire (HTTPS, connexion) ── dl-sub-dub, l'onglet Conversation seul
                                                       ├─ serveur de transcription
                                                       └─ traducteur (une API, ou un modèle local)
```

| Pièce | Pour quoi | Essayé avec |
|---|---|---|
| Une machine qui reste allumée | Elle fait tourner le service | Un conteneur Debian 13 sur un petit serveur de maison (Core i5 de 4e génération, 4 cœurs, sans carte graphique) |
| Un serveur de transcription | Le texte de chaque tour | [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like) sur le même serveur, dans un autre conteneur |
| Un traducteur | La traduction de chaque tour | L'API Claude (Sonnet) : payante, acceptée à chaque conversation sur la page |
| Un mandataire (reverse proxy) | Le HTTPS (un téléphone ne donne son micro qu'à une page `https://`) et la connexion (le service n'en a pas) | Caddy avec Authelia (une clé d'accès) |
| Un nom et son certificat | Ce qu'ouvre le téléphone | Un nom d'un domaine à vous, qui donne l'adresse privée du mandataire ; un certificat Let's Encrypt obtenu par le défi DNS (lego) |
| Un VPN | La maison jointe de l'extérieur, sans mettre le mandataire sur Internet | WireGuard : un port UDP redirigé par la box |
| La voix traduite (facultative) | La traduction dite à voix haute, avec la voix de la personne qui a parlé | Pocket TTS sur le processeur de la même machine |

Les étapes ci-dessous ont été suivies en novembre 2026 avec un téléphone Android (Chrome ; Firefox pour la page dans
un onglet), en données mobiles et sur le réseau de la maison. Pas essayé : un iPhone, une tablette, un serveur loué (VPS) à la place de la machine de la maison, un autre
mandataire à vous que Caddy, un autre VPN que WireGuard et Tailscale, votre propre mandataire et le service sur la même machine. Les adresses sont
des exemples : `192.0.2.20` la machine du service, `192.0.2.10` le mandataire, `192.0.2.30` le serveur de
transcription, `conversation.example.invalid` le nom.

Ce qu'il faut sur la machine du service, mesuré : 110 Mo de mémoire au repos et 1,4 Go au plus fort avec la voix ;
3,5 Go de disque en tout, système compris, dont 1,7 Go pour la voix (1,3 Go d'environnement Python avec elle, environ
220 Mo de modèle par langue).

## La voie courte : un conteneur et Tailscale

[Tailscale](https://tailscale.com/) fournit d'un coup le VPN, le nom et son certificat : pas de nom de domaine, pas
de port redirigé par la box, ni mandataire ni connexion à mettre en place (étapes 3 à 5), et Docker installe le
service (étape 1). Ce que cela coûte :

- **Un compte chez un tiers.** Tailscale connaît vos appareils et leurs noms ; ce qu'ils échangent est chiffré entre
  eux. Le nom de la machine et celui de votre réseau Tailscale sont écrits dans les journaux publics des
  certificats : n'y mettez rien de personnel.
- **Pas de connexion sur la page.** Tout appareil de votre réseau Tailscale ouvre la Conversation, et personne
  d'autre. N'activez jamais Funnel, qui l'ouvrirait à Internet.

1. **Tailscale** : créer le compte, installer l'application sur le téléphone et s'y connecter. Dans la console
   d'administration, page **DNS** : MagicDNS activé, puis **HTTPS Certificates › Enable HTTPS**. La même page donne
   le nom de votre réseau (`<réseau>.ts.net`).
2. **La machine qui reste allumée**, avec Docker et son module compose :
   ```
   git clone https://github.com/DamienBecherini/dl-sub-dub.git ~/dl-sub-dub
   cd ~/dl-sub-dub/docker
   mkdir -p data/config/subtitles
   cp config.tailscale.json data/config/subtitles/config.json
   cp .env.example .env && chmod 600 .env
   ```
   Dans `config.json` : `names` (`conversation.<réseau>.ts.net`) et l'adresse du serveur de transcription (étape 2).
   Dans `.env` : la clé du traducteur, votre compte (`id -u`, `id -g`), votre fuseau horaire, `VOICE=1` pour la voix
   (étape 7, avec `"command": ["python"]` ; ses modèles : `docker compose run --rm dl-sub-dub hf auth login`). Puis :
   ```
   docker compose up -d --build
   docker compose logs tailscale        # une adresse https://login.tailscale.com/… : l'ouvrir une fois, connecté, pour ajouter la machine
   ```
3. **Le téléphone** : Tailscale allumé, ouvrir `https://conversation.<réseau>.ts.net` dans Chrome, puis l'étape 6.

Tout ce qui dure du service est dans `docker/data` : les réglages, les conversations gardées, les modèles de la voix
(la place de la machine dans votre réseau Tailscale est dans un volume Docker). Pour
mettre à jour : `git pull`, puis `docker compose up -d --build`. Les fichiers et ce qu'ils savent faire d'autre (un
mandataire à vous à la place de Tailscale, le serveur de transcription lancé à côté) :
[docker/README.md](../docker/README.md).

Essayé en novembre 2026 avec Docker 29 dans un conteneur Debian 13 (LXC non privilégié, rien d'ajouté sur son hôte)
sur le même serveur de maison, et le même téléphone, en données mobiles et sur le réseau de la maison : rien à
régler dans l'application de Tailscale, la page installée sur l'écran d'accueil, la voix aussi rapide qu'installée à
la main (la première phrase dans chaque langue après 8 à 10 s, le temps de charger son modèle, puis environ une
seconde). L'image : 0,9 Go, 2,5 Go avec la voix.

Le reste de ce guide décrit l'autre voie, avec votre propre nom, votre mandataire et votre VPN, et rien chez un
tiers.

## 1. Le service

Sur la machine qui reste allumée (Python 3.12 ou plus récent ; ici Debian 13, Python 3.13) :

```
sudo apt install git python3 python3-venv ffmpeg
git clone https://github.com/DamienBecherini/dl-sub-dub.git ~/dl-sub-dub
cd ~/dl-sub-dub
python3 -m venv .venv
.venv/bin/pip install ".[claude]"          # "." seul sans l'API Claude
```

**Les réglages.** Dans cette façon de fonctionner, la page n'a pas de Réglages : ils s'écrivent à la main, dans
`~/.config/subtitles/config.json`. Un fichier entier, à adapter :

```json
{
  "output_dir": "/home/vous/conversations",
  "transcriptions": [
    {"id": "maison", "name": "Parakeet", "url": "http://192.0.2.30:8000", "key": ""}
  ],
  "active_transcription": "maison",
  "translators": [
    {"id": "claude", "type": "claude", "name": "Claude Sonnet", "model": "claude-sonnet-5-5", "effort": "low",
     "key": "file:/home/vous/secrets/anthropic"}
  ],
  "active_translator": "claude",
  "conversation": {"keep": false, "voice": false},
  "web": {
    "listen": "0.0.0.0",
    "only": "conversation",
    "names": ["conversation.example.invalid"],
    "proxies": ["192.0.2.10"],
    "idle_min": 0,
    "feedback_button": false,
    "notify_button": false
  }
}
```

- `web` est ce qui en fait la seconde façon : `listen` (l'adresse écoutée, `0.0.0.0` pour toutes celles de la
  machine), `only` (l'onglet Conversation seul), `names` (le nom qu'ouvre le téléphone), `proxies` (l'adresse du
  mandataire, la seule autre machine admise à se connecter), `idle_min` à 0 (le service ne s'arrête jamais de lui-même).
  Sans `only`, un mandataire et un nom, le service refuse d'écouter ailleurs que sur `127.0.0.1` et dit ce qui
  manque. Ce que fait chacun :
  [référence, « La Conversation depuis un téléphone »](reference.fr.md#la-conversation-depuis-un-téléphone).
- `key` n'est jamais la clé elle-même mais l'endroit où elle est : ici un fichier qui la contient seule, lisible par
  votre compte seulement (`chmod 600`), ou `env:NOM`. Une clé en clair est refusée.
- Le traducteur peut être à la place un modèle local sur une autre machine de la maison (type `openai`, son adresse,
  son modèle : README, « Traduction ») : gratuit, et rien ne sort de la maison.
- `"keep": false` : la case « Garder la conversation écrite » est décochée au départ, donc rien ne reste sur le
  serveur à moins de la cocher. Voir l'étape 8 pour envoyer ailleurs une conversation gardée.

**Vérifier les moteurs** avant de fermer la porte : lancer le service une fois sans la table `web`, et lui demander
d'essayer chaque moteur, depuis la machine elle-même (les deux commandes d'[AGENTS.md](../AGENTS.md), étape 6 :
`POST /api/test`). Avec la table `web`, ces routes répondent 404, comme tout ce qui n'est pas la Conversation.

**Le lancer avec la machine**, comme un service de votre compte. Dans `~/.config/systemd/user/dl-sub-dub.service` :

```
[Unit]
Description=dl-sub-dub, the Conversation tab alone
After=network-online.target

[Service]
ExecStart=%h/dl-sub-dub/.venv/bin/python -m subtitles.web
Environment=PYTHONUNBUFFERED=1
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
```

```
sudo loginctl enable-linger "$USER"        # les services de votre compte démarrent avec la machine, sans session
systemctl --user daemon-reload
systemctl --user enable --now dl-sub-dub
curl -s http://127.0.0.1:4420/api/health   # {"state": "ready", …}
journalctl --user -u dl-sub-dub -n 20      # un réglage refusé est dit ici
```

Depuis toute autre machine que le mandataire, `curl -si http://192.0.2.20:4420/api/health` doit répondre 403.

## 2. Le serveur de transcription

N'importe quelle machine de la maison que le service joint : la même, ou une autre. Le
[démarrage rapide de transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like#quick-start-on-your-computer)
tient en trois commandes avec Docker et ne demande pas de carte graphique (environ 7 fois plus vite que le temps réel
sur le Core i5 de 4e génération). Mettre son adresse dans `transcriptions` (étape 1). Il n'a pas de connexion : le
garder sur le réseau de la maison, jamais sur Internet.

## 3. Le nom et son certificat

Le téléphone doit ouvrir une page `https://` avec un certificat qu'il reconnaît, sinon le navigateur ne donne pas le
micro.

1. **Un nom d'un domaine à vous**, par exemple `conversation.<votre domaine>`, avec un enregistrement `A` qui donne
   l'adresse privée du mandataire (`192.0.2.10`). Le nom est public, l'adresse derrière lui n'est joignable qu'à la
   maison et par le VPN.
2. **Un certificat pour ce nom par le défi DNS** (DNS-01) : Let's Encrypt ne peut pas joindre une adresse privée, il
   vérifie donc un enregistrement de la zone DNS à la place. Essayé avec [lego](https://go-acme.github.io/lego/),
   renouvelé par une tâche planifiée, le certificat donné à Caddy en deux fichiers ; Caddy peut aussi le faire
   lui-même avec le module de votre fournisseur de DNS (pas essayé). Un certificat générique
   (`*.home.<votre domaine>`) sert tous les services de la maison d'un coup.

Un certificat de votre propre autorité (`tls internal` de Caddy) devrait être installé sur chaque téléphone : pas
essayé.

## 4. Le mandataire : le HTTPS et la connexion

Le service ne fait confiance qu'à une chose : une connexion venue de l'adresse de `proxies` qui porte l'en-tête
`Remote-User`, l'utilisateur que le mandataire a connecté. Le mandataire doit donc (1) connecter avant toute chose,
(2) retirer tout `Remote-User` envoyé par un client, (3) laisser passer sans connexion trois fichiers publics : le
manifeste de la page et ses deux icônes, que le navigateur demande sans la session pour installer la page comme une
application.

Essayé avec Caddy 2 et [Authelia](https://www.authelia.com/) 4.39 (une clé d'accès sur le téléphone, enregistrée une
fois dans son portail). La partie du `Caddyfile`, Authelia tournant à côté sous le nom `authelia:9091` :

```
# The identity headers a client sends are always removed: otherwise anyone could claim to be signed in.
(strip_client_identity) {
	request_header -Remote-User
	request_header -Remote-Groups
	request_header -Remote-Email
	request_header -Remote-Name
}

# Authelia checks the session, then gives the user in Remote-User. « route » keeps the written order: without it
# Caddy runs request_header after forward_auth, and removes the Remote-User that Authelia has just set.
(protected) {
	route {
		import strip_client_identity
		forward_auth authelia:9091 {
			uri /api/authz/forward-auth
			copy_headers Remote-User Remote-Groups Remote-Email Remote-Name
		}
	}
}

conversation.example.invalid {
	tls /certs/example.crt /certs/example.key
	@installable path /static/v2/conversation.webmanifest /static/v2/conversation-192.png /static/v2/conversation-512.png
	handle @installable {
		import strip_client_identity
		reverse_proxy 192.0.2.20:4420
	}
	handle {
		import protected
		reverse_proxy 192.0.2.20:4420
	}
}
```

Deux pièges y sont écrits : les en-têtes d'identité envoyés par un client sont toujours retirés (sinon n'importe qui
se dirait connecté), et `route` garde l'ordre écrit (sans lui, Caddy retire aussi le `Remote-User` qu'Authelia vient
de poser).

Vérifier, depuis un ordinateur de la maison : `https://conversation.example.invalid` affiche la page de connexion
d'Authelia ; `curl -si -H "Remote-User: moi" https://conversation.example.invalid/` y est renvoyé aussi (un
utilisateur forgé n'ouvre rien) ; `https://conversation.example.invalid/static/v2/conversation.webmanifest` répond
sans connexion.

## 5. Le VPN

Pour que le téléphone joigne le mandataire de l'extérieur, sans ouvrir le mandataire à Internet. Essayé avec
[WireGuard](https://www.wireguard.com/) sur une machine de la maison : la box lui redirige un port UDP (51820), son
pare-feu ne laisse aux téléphones du tunnel que ce dont ils ont besoin : ici le mandataire, sur le port 443.

La configuration du téléphone (application WireGuard, un tunnel scanné en QR code), avec les quatre réglages que les
données mobiles ont demandés ici :

```
[Interface]
PrivateKey = <la clé du téléphone, faite pour lui>
Address = <l'adresse du téléphone dans le tunnel>/32
DNS = 1.1.1.1, 8.8.8.8
MTU = 1280

[Peer]
PublicKey = <la clé de la machine du VPN>
Endpoint = <l'adresse publique de la maison>:51820
AllowedIPs = 192.0.2.10/32
PersistentKeepalive = 25
```

- **`MTU = 1280`.** Avec le MTU automatique (1420), en données mobiles, une page HTTPS chargeait sans fin et la
  connexion échouait : les petits paquets passaient, pas le certificat.
- **`DNS`.** Le DNS de l'opérateur ne donnait pas toujours l'adresse privée du nom : un onglet déjà ouvert marchait,
  toute nouvelle connexion expirait sans rien envoyer dans le tunnel. Un DNS privé imposé dans les réglages d'Android
  passe avant : le laisser sur automatique.
- **`PersistentKeepalive = 25`**, et dans Android, la batterie de WireGuard **sans restriction** et le VPN
  **toujours activé** : sinon le tunnel s'endort avec le téléphone.
- **Laisser le tunnel allumé**, à la maison aussi. À chaque bascule, le réseau du téléphone change et les pages déjà
  ouvertes restent sur l'ancien (`ERR_NETWORK_CHANGED`).

## 6. Sur le téléphone

1. Le tunnel allumé, ouvrir `https://conversation.example.invalid` dans Chrome : la connexion du mandataire, puis
   l'écran de départ de la Conversation.
2. **⋮ › Ajouter à l'écran d'accueil › Installer.** La page devient une application : son icône (deux bulles), pas de
   barre d'adresse. Quand la session du mandataire a expiré, elle s'ouvre d'abord sur la connexion.
3. Au premier tour, autoriser le micro.

Une conversation se termine par « Terminer », quand l'application est fermée, ou d'elle-même après 15 minutes sans
tour (`idle_end_min` de la table `conversation`).

## 7. La voix traduite (facultative)

La traduction dite à voix haute par le téléphone, avec la voix de la personne qui a parlé, clonée à partir de ses
propres tours. Sans carte graphique : [Pocket TTS](https://github.com/kyutai-labs/pocket-tts) sur le processeur, pour
l'anglais, le français, l'allemand, l'espagnol, l'italien, le portugais et le néerlandais.

**Avec l'installeur.** Cette façon de tourner n'a pas de page Réglages : c'est donc la commande :

```
.venv/bin/python -m subtitles.setup --install pocket-tts          # dit ce qu'il téléchargerait, où, sous quelle licence
.venv/bin/python -m subtitles.setup --install pocket-tts --yes    # le fait
```

Il fait un environnement Python à part dans `~/.config/subtitles/models` (torch sans CUDA sur une machine sans carte
NVIDIA : environ 0,3 Go en tout), avec les versions qui ont servi aux mesures, et écrit le moteur de voix dans
`config.json` (`voices`, et `voice_engine` de `conversation`). Essayé sous Windows et sous Linux dans WSL 2, avec une
carte NVIDIA et tel qu'une machine sans carte l'installe : la voix dit une phrase sur le processeur.

**À la main**, dans l'environnement du service (la façon essayée sur ce serveur), avec les mêmes versions (`-c` : le
fichier qui donne à chaque paquet qu'ils entraînent la version avec laquelle l'installeur a été essayé) :

```
.venv/bin/pip install -c subtitles/models-constraints.txt torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu    # torch sans CUDA : des Go en moins
.venv/bin/pip install -c subtitles/models-constraints.txt pocket-tts==4.0.1 soundfile==0.14.0 num2words==0.5.14
```

**Cloner une voix demande un compte ; la voix neutre, non.** Le modèle qui clone une voix est soumis à conditions sur
Hugging Face : les accepter avec votre compte sur la page de
[kyutai/pocket-tts](https://huggingface.co/kyutai/pocket-tts), puis donner un jeton en lecture de ce compte à
`hf auth login` (`.venv/bin/hf`, ou `~/.config/subtitles/models/env/bin/hf` avec l'installeur). Sans lui, seule la
voix neutre parle. Les modèles sont téléchargés à la première conversation dans chaque langue.

Puis, dans `config.json` (l'installeur a déjà écrit `voices` ; à la main, écrivez-le aussi) :

```json
  "voices": [
    {"id": "pocket", "type": "pocket", "name": "Pocket TTS", "command": ["/home/vous/dl-sub-dub/.venv/bin/python"]}
  ],
  "conversation": {"keep": false, "voice": true, "voice_engine": "pocket", "voice_fallback": "",
                   "other_voice": "neutral"},
```

`"other_voice": "neutral"` : la personne en face est dite avec une voix neutre, sauf si elle accepte que la sienne
soit clonée (une case de l'écran de départ) ; la vôtre est toujours clonée. Relancer le service
(`systemctl --user restart dl-sub-dub`).

Mesuré sur le Core i5 de 4e génération : le modèle d'une langue chargé en 5 s (une fois par conversation, pendant
qu'on parle), une voix préparée en 3 s, puis une phrase dite environ deux fois plus vite que sa durée (0,7 à 1,9 s
pour 1,4 à 4 s de voix). Une voix plus rapide, et plus ressemblante : OmniVoice sur une carte graphique (README,
« Doublage »).

## 8. Ce qui est gardé

Rien par défaut avec `"keep": false` : les sons dont la voix traduite se sert (l'extrait dont une voix est clonée, les phrases dites) sont dans un dossier temporaire, effacé deux minutes après la fin de la conversation. Une conversation dont la case est cochée est écrite dans
`<output_dir>/Conversations/<date>.txt`, sur le serveur. Pour l'avoir là où vous lisez vos notes, `hand_to` la donne
à une commande à vous quand elle se termine, puis l'efface du serveur une fois la commande réussie
([référence, « Conversation »](reference.fr.md#conversation) : `hand_to`, `hand_to_name`). Essayé : un script qui
l'envoie par `ssh` dans un dossier partagé avec l'ordinateur, sous une clé qui ne peut faire que cela.

## 9. Mettre à jour

```
cd ~/dl-sub-dub && git pull
.venv/bin/pip install ".[claude]"
systemctl --user restart dl-sub-dub
```

## Quand ça ne marche pas

| Ce qu'on voit | Pourquoi, et quoi faire |
|---|---|
| Le service ne démarre pas | `journalctl --user -u dl-sub-dub -n 20` dit quel réglage est refusé (`listen` sans `only`, mandataire ou nom ; un `only` inconnu ; un mandataire qui n'est pas une adresse IP). |
| Un tour échoue : « clé en clair refusée » | `key` contient la clé elle-même : y mettre l'endroit où elle est (`file:…`, `env:…`, étape 1). |
| 403 par le mandataire | L'adresse que voit le service n'est pas dans `proxies`, le mandataire n'a pas envoyé de `Remote-User` (le `route` de l'étape 4), ou le nom qu'ouvre le téléphone n'est pas dans `names` (voie courte : `names` de `config.json` contient encore l'exemple). |
| En données mobiles, la page charge sans fin | Le MTU du tunnel (étape 5). |
| Un nouvel onglet expire, un ancien marche | Le DNS du tunnel (étape 5). |
| Le tunnel est allumé, rien ne passe | L'éteindre et le rallumer ; sur la machine du VPN, `wg show` donne la dernière poignée de main de chaque téléphone. |
| « Installer » manque, ou seul un raccourci est créé, qui ouvre le navigateur | Le navigateur n'a pas reçu le manifeste : laisser passer les trois chemins publics par le mandataire sans connexion (étape 4). |
| Pas de micro | La page n'est pas en `https://`, ou le micro a été refusé une fois : l'autoriser de nouveau dans les réglages du site, dans le navigateur. |
| La traduction n'est pas dite | La page dit pourquoi : le moteur n'est pas installé, les conditions du modèle ne sont pas acceptées, la langue n'est pas l'une des sept. |

## Ce qui le protège

Le service n'a ni connexion ni chiffrement à lui : les deux sont ceux du mandataire. Il n'accepte que le mandataire,
seulement avec l'utilisateur qu'il a connecté, seulement sous les noms de `names`, et ne sert que la Conversation.
Garder le mandataire derrière le VPN plutôt que sur Internet. Dans la voie courte, Tailscale est le mandataire et le
VPN : il arrive de `127.0.0.1`, aucun utilisateur n'est demandé, et tout appareil de votre réseau Tailscale ouvre la
page. Pour le détail : [SECURITY.fr.md](../SECURITY.fr.md),
« La Conversation depuis un téléphone ».
