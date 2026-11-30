# Visio et écoute : les outils à installer

*[English](video-calls.md)*

L'onglet **Visio et écoute** (docs/reference.fr.md, « Visio et écoute ») écoute une réunion, une vidéo d'un onglet ou le son de l'ordinateur pendant que
ça parle, et en donne le texte et la traduction. Pour une visio, il lui faut en plus trois outils qu'une page web ne peut
pas fournir seule :

| Pour quoi | Outil | Utile quand |
|---|---|---|
| Entendre l'application de réunion (Zoom, Teams…) | Une bibliothèque Python qui écoute le son de l'ordinateur : **SoundCard** | La source est le son de l'ordinateur |
| Envoyer la voix traduite à la réunion comme un micro | Un câble audio virtuel : **VB-CABLE** (Windows) | Votre voix traduite est envoyée aux autres |
| Montrer vos paroles traduites sur votre webcam | **OBS Studio** et sa caméra virtuelle | Les autres lisent vos sous-titres |
| Empêcher votre micro de capter la voix traduite des autres | **Un casque** | Toujours, en visio |
| Entendre leur traduction dans votre casque, la visio baissée pendant ce temps | **soxr** (dans `pip install ".[live]"` ; rééchantillonne la voix jouée, pour la retirer de ce qui est écouté) et **pycaw** (Windows seulement, dans `.[live]` ; baisse le volume de chaque application). Sous Windows 10 version 2004 ou plus récent, la sortie par défaut est écoutée sans le son du service (comtypes, dans `.[live]`) : les effets du casque n'y font rien. Essayé sous Windows seulement : pas sous macOS ni Linux, où la visio n'est pas baissée | Vous cochez « Dire leur traduction dans votre casque » |
| Voir les sous-titres par-dessus la visio, en transparence | **Qt** (PySide6-Essentials, LGPL, environ 80 Mo) : `pip install ".[overlay]"` | Vous utilisez « Sous-titres par-dessus » (sinon une fenêtre du navigateur, opaque) |

Chaque outil est facultatif : n'installez que ce qui vous sert. Installer un pilote (le câble virtuel) modifie Windows
et demande les droits d'administrateur ; un agent d'IA qui installe dl-sub-dub le propose et vous laisse le lancer.

Ces étapes ont été suivies sous Windows 11 en novembre 2026 ; les versions sont celles de cette date.

## 1. SoundCard (le son de l'ordinateur)

```
.venv/Scripts/python -m pip install ".[live]"       # Linux, macOS : .venv/bin/python -m pip install ".[live]"
```

Il installe [SoundCard](https://github.com/bastibe/SoundCard) (licence BSD ; 0.4.6) avec numpy, environ 15 Mo, et
[pywebrtc-audio](https://github.com/strands-labs/pywebrtc-audio) (licence Apache 2.0 ; 0.2.0 ; 0,5 Mo) : l'annulation
d'écho de WebRTC, celle des navigateurs, qui retire de votre micro le son des autres qu'il réentend (docs/reference.fr.md,
« L'écho »), et [soxr](https://github.com/dofuuz/python-soxr) (licence LGPL 2.1 ; 1.1.0 ; 0,4 Mo) : le
rééchantillonneur de SoX, pour retirer leur voix traduite de l'écoute de votre casque. Sous Windows, SoundCard écoute n'importe quelle sortie (haut-parleurs, casque) sans rien installer d'autre ; sous Linux, de même par
PulseAudio ou PipeWire (non essayé). Sous macOS, il ne sait pas écouter une sortie : il faut pour cela un câble virtuel
(BlackHole ; non essayé).

Vérifier : les sorties qu'il peut écouter apparaissent en `[loopback]` :

```
.venv/Scripts/python -c "import soundcard as sc; [print('[loopback]' if m.isloopback else '[micro]', m.name) for m in sc.all_microphones(include_loopback=True)]"
```

## 2. VB-CABLE (un micro virtuel, Windows)

Une application de réunion lit un micro ; un programme ne peut pas en créer un sans pilote. VB-CABLE ajoute une paire
de périphériques : ce qui est joué dans **CABLE Input** (une sortie) ressort de **CABLE Output** (une entrée), que
l'application de réunion prend comme micro.

1. Télécharger `VBCABLE_Driver_Pack46.zip` (1,3 Mo, novembre 2026, Windows 7 à 11, x64 et ARM64) sur la page officielle
   [vb-audio.com/Cable](https://vb-audio.com/Cable/). C'est un « donationware » : gratuit, un don est bienvenu.
2. Extraire tous les fichiers, puis clic droit sur `VBCABLE_Setup_x64.exe` (`VBCABLE_Setup_ARM64.exe` sur un PC ARM) ›
   **Exécuter en tant qu'administrateur** › **Install Driver**.
3. **Redémarrer Windows** (après une désinstallation aussi).
4. **Remettre vos propres périphériques.** L'installation fait du câble les périphériques par défaut de Windows : vous
   n'entendez alors plus rien, et le micro par défaut est le câble. Dans **Paramètres › Système › Son**, choisir vos
   haut-parleurs ou votre casque sous **Sortie** et votre micro sous **Entrée**. Le câble ne sert que de micro à
   l'application de réunion.

Vérifier, dans PowerShell : trois périphériques dont le nom contient `CABLE`, tous à l'état `OK` après le redémarrage.
(Un second « VB-Audio Virtual Cable » en erreur, code 10, dans le Gestionnaire de périphériques, a été vu après une
installation : un doublon sans effet, le câble marche ; il se retire par clic droit › **Désinstaller l'appareil**.)

```
Get-PnpDevice -Class AudioEndpoint | Where-Object FriendlyName -match 'CABLE' | Select-Object Status, FriendlyName
```

**L'utiliser** : sur l'écran de l'onglet Visio et écoute, cocher **Dire votre traduction aux autres** (« Jouée dans » :
**CABLE Input**, choisi d'office). Sous Windows, le service fait de **CABLE Output** le micro de l'ordinateur jusqu'à la
fin de l'écoute, puis remet le vôtre : une application de réunion laissée sur son micro par défaut (Teams
« Périphérique par défaut », Zoom « Identique au système », Meet « Par défaut », WhatsApp) le prend sans rien régler :
commencez l'écoute avant d'entrer dans la visio (une application déjà en appel a gardé son micro jusqu'à ce qu'on en
sorte et y rentre, essayé le 29/11/2026). Décochez-le dans Réglages › Visio et écoute › Votre voix pour le régler vous-même : dans
l'application de réunion, choisir **CABLE Output** comme micro (sous macOS et Linux aussi). Les autres n'entendent alors que vos phrases traduites, avec votre voix clonée (un moteur de voix de Réglages › Moteurs › Voix,
comme pour la Conversation), environ 2 secondes après chaque phrase. Pour vous entendre vous-même avant une réunion :
le test du micro de l'application (Zoom, Teams) sur CABLE Output, ou l'Enregistreur audio de Windows sur ce micro.
N'activez pas « Écouter ce périphérique » de CABLE Output vers votre casque : l'onglet écoute le casque et prendrait
votre voix traduite pour celle des autres.

Ailleurs : macOS, [BlackHole](https://github.com/ExistentialAudio/BlackHole) ; Linux, PipeWire crée un périphérique
virtuel sans pilote (ni l'un ni l'autre essayé). Le pilote libre *Virtual-Audio-Driver* (Windows) a été écarté : en
novembre 2026, son micro joue une tonalité d'essai et ne reprend pas ce qui est joué dans son haut-parleur.

## 3. OBS Studio (vos sous-titres sur votre webcam)

Une page web sait écrire du texte sur la webcam, pas créer une caméra pour une application de réunion. OBS Studio
(libre, GPL) a une caméra virtuelle sous Windows, macOS et Linux.

1. Installer OBS Studio 33 ou plus récent : [obsproject.com](https://obsproject.com/) (installeur de 184 Mo pour
   Windows), ou `winget install --id OBSProject.OBSStudio -e` sous Windows. La caméra virtuelle est fournie avec.
2. La démarrer une fois : ouvrir OBS (à son assistant du premier lancement, répondre que vous n'utiliserez que la
   caméra virtuelle), puis **Démarrer la caméra virtuelle** en bas à droite ; sans source encore, OBS prévient d'un
   écran noir : répondre **Oui**. Aucun droit d'administrateur n'a été demandé. Vérifier que les programmes la voient
   (une image de 1920 × 1080, noire sans source) :

   ```
   ffmpeg -hide_banner -list_devices true -f dshow -i dummy        # liste "OBS Virtual Camera" (video)
   ffmpeg -hide_banner -y -f dshow -i video="OBS Virtual Camera" -frames:v 1 obs-camera.png
   ```
3. La suite du réglage (une source webcam, la page de sous-titres de dl-sub-dub en source navigateur, **Démarrer la
   caméra virtuelle**, puis **OBS Virtual Camera** choisie comme caméra de l'application de réunion) sera écrite ici
   quand la page de sous-titres existera.

OBS ne crée pas de micro virtuel sous Windows : la voix traduite passe par le câble virtuel (étape 2).

## 4. Un casque

Sans casque, votre micro capte la voix des autres sur vos haut-parleurs, et l'outil la transcrirait comme la vôtre.
L'écoute d'un onglet du navigateur seule n'a pas besoin de casque.
