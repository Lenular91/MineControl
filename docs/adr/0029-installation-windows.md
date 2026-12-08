# 0029 – Installation sur Windows et icône près de l'horloge

- **Statut** : acceptée, implémentée (phase 22) — 2026-12-08
- **Conception** : [installation Windows](../superpowers/specs/2026-12-08-installation-windows-design.md)
- **Précisée par** : [ADR 0030](0030-fenetre-application.md) (fenêtre
  d'application au lieu du navigateur)

## Contexte

MineControl ne se lançait que depuis le dépôt, avec `start.cmd`, uv et
Node.js. Pour l'utiliser sur un autre PC (un nouveau PC, ou celui d'un
proche), il faut un installateur classique, sans outil de développement, et
un fonctionnement en arrière-plan plutôt qu'une fenêtre de console. L'accès à
distance (par un réseau privé) viendra dans une phase suivante.

## Approches considérées

L'installateur Inno Setup et l'icône sont communs ; seule change la façon
d'embarquer Python.

- **A. Python officiel « embeddable » et `pythonw`** (choisie). Le Python
  3.12 embarquable de python.org, vérifié par son empreinte, reçoit les
  dépendances exactes de `uv.lock` avec leurs empreintes. Transparent,
  rarement bloqué par les antivirus, identique à ce qui a été testé.
- **B. PyInstaller.** Un seul `.exe`, mais ses exécutables non signés sont
  souvent pris pour des virus : rédhibitoire pour un programme donné à des
  proches.
- **C. Python installé par l'installateur.** Plus léger, mais il faut
  Internet pendant l'installation, et ce qui est installé n'a pas été testé
  tel quel.

## Décision

### Lanceur de bureau (`minecontrol.tray`)

`pythonw -m minecontrol.tray` lance le backend sans console :

- **une instance par session Windows**, par le mutex
  `Local\MineControl.Tray` (`desktop/instance.py`). Un second lancement
  ouvre seulement l'interface de celle qui tourne ;
- le backend tourne dans un fil d'exécution (`desktop/server.py`), toujours
  sur `127.0.0.1` avec un seul worker. Le lanceur attend `/api/v1/health`
  avant d'ouvrir le navigateur ;
- un port déjà pris (par exemple par `start.cmd`) est signalé par une boîte
  de message en français, sans icône fantôme ;
- les journaux vont dans `logs\minecontrol.log` du dossier de données
  (5 Mio × 3), puisqu'il n'y a pas de console ;
- l'icône près de l'horloge (`desktop/tray_icon.py`) propose « Ouvrir
  MineControl », « Démarrer avec Windows » et « Quitter ». « Quitter »
  exécute la séquence d'arrêt normale de l'application : les serveurs
  Minecraft sont arrêtés proprement, jamais tués.

`pystray` (et `Pillow`, pour l'image) est la seule nouvelle dépendance
d'exécution : écrire une icône de zone de notification en ctypes pur serait
long et fragile, et `pystray` est petit, sans dépendance native.

### Démarrer avec Windows

Désactivé par défaut. La case du menu écrit ou efface la valeur
`MineControl` sous `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, avec
la commande `"<install>\python\pythonw.exe" -m minecontrol.tray --no-browser`.
Rien d'autre n'est enregistré : la case reflète la présence de la valeur.

### Fabrication (`scripts\build-installer.cmd`)

`installer/build_installer.py` assemble `installer/build/MineControl/` :

- l'interface construite (`frontend/`) ;
- Python 3.12.10 embarquable, empreinte SHA-256 fixée dans le script
  (vérifiée contre le bundle sigstore de python.org) et contrôlée avant
  usage ;
- les dépendances d'exécution de `uv.lock` (`uv export --no-dev`,
  installées avec `--require-hashes`), puis le paquet MineControl ;
- l'icône `.ico`.

Inno Setup en fait `dist/MineControl-Setup-<version>.exe` ; la version vient
de `backend/pyproject.toml` seulement. Les commandes sont lancées en liste,
jamais par un shell. La fabrication est locale (pas en CI).

### Installateur (`installer/MineControl.iss`)

- en français, dans `Program Files\MineControl` par défaut ;
- raccourci dans le menu Démarrer, et sur le bureau si on le demande ;
- `AppMutex` sur le même mutex : une mise à jour ou une désinstallation
  demande d'abord de quitter MineControl, qui arrête ses serveurs lui-même ;
- une mise à jour remplace entièrement `python\` et `frontend\` ;
- la désinstallation retire le programme et la valeur « Démarrer avec
  Windows ».

### Données de l'utilisateur

Elles restent dans `%LOCALAPPDATA%\MineControl` et ne sont jamais touchées à
l'installation ni à la mise à jour. À la désinstallation, une question
(réponse par défaut **Non**, et toujours Non en désinstallation silencieuse)
propose de les effacer, avec un avertissement. Inno Setup n'a pas de page
dans l'assistant de désinstallation : la question remplace la case prévue.

### Pas de signature

L'installateur n'est pas signé (un certificat est payant) : Windows
SmartScreen affiche « Windows a protégé votre ordinateur » au premier
lancement. Le README explique « Informations complémentaires », puis
« Exécuter quand même ».

## Vérification

Essai réel sur ce PC, dans des dossiers temporaires :

- dossier d'application de 64 Mio, sans outil de développement ;
- installation silencieuse (`/CURRENTUSER`), lancement : `/api/v1/health`
  répond et l'interface est servie depuis le dossier installé ;
- désinstallation silencieuse : programme et raccourci retirés, dossier de
  données conservé.

## Conséquences

- Le développement ne change pas : `start.cmd` et `dev.cmd` restent.
- Une nouvelle version s'installe par-dessus l'ancienne.
- Plus tard : accès à distance par un réseau privé (de type Tailscale), avec
  un mot de passe ; le backend reste lié à `127.0.0.1` d'ici là.
