# Installation de MineControl sur un autre PC Windows — conception

Date : 2026-12-08 · Phase 22 · Branche `phase-22/installer`

## Intention

Pouvoir installer MineControl sur un autre PC Windows sans aucun outil de
développeur. Deux cas d'usage :

- l'utilisateur change de PC ;
- l'utilisateur donne MineControl à quelqu'un qu'il connaît, qui s'en sert
  sur son propre PC pour ses propres serveurs.

Cette phase prépare aussi la suivante : piloter MineControl depuis un
téléphone, hors de la maison, par un réseau privé de type Tailscale. Pour
ça, MineControl doit tourner en permanence et discrètement sur le PC.

Aujourd'hui, MineControl se lance avec `start.cmd` depuis le code source :
il faut uv, Node.js, et l'interface est reconstruite à chaque démarrage.

## Objectifs

- Un fichier `MineControl-Setup-<version>.exe` qu'on double-clique sur un PC
  Windows 11 neuf. Ensuite, MineControl fonctionne.
- MineControl tourne en arrière-plan, sans fenêtre de console, avec une
  icône près de l'horloge.
- Une option « Démarrer avec Windows », désactivée par défaut.
- Une mise à jour en relançant un installateur plus récent, sans jamais
  toucher aux données de l'utilisateur.
- Une désinstallation propre depuis les paramètres de Windows.

## Non-objectifs (cette phase)

- L'accès à distance : c'est la phase suivante (réseau privé, mot de passe,
  interface mobile).
- La mise à jour automatique, et la vérification qu'une nouvelle version
  existe.
- La signature de l'installateur par un certificat payant.
- macOS et Linux ; plusieurs utilisateurs Windows sur un même PC.

## Anti-objectifs (échec même si « ça marche »)

- Demander Python, uv, Node.js ou Git sur le PC cible.
- Perdre ou modifier des serveurs, des mondes ou des sauvegardes à
  l'installation, à la mise à jour ou à la désinstallation (sauf choix
  explicite d'effacer les données).
- Tuer un serveur Minecraft qui tourne au lieu de l'arrêter proprement
  (quitter MineControl ou mettre à jour).
- Écouter ailleurs que sur 127.0.0.1.
- Changer la façon de développer : `start.cmd` et `dev.cmd` restent comme
  aujourd'hui.

## Contraintes

- Règles du projet (CLAUDE.md) :
  - backend sur 127.0.0.1 ;
  - sources officielles et vérifiées ;
  - EULA jamais acceptée automatiquement ;
  - pas de dépendance inutile ;
  - arrêt propre avant tout arrêt forcé.
- Fabrication sur le PC du développeur seulement : aucune minute de GitHub
  Actions (quota partagé).
- Les données restent dans `%LOCALAPPDATA%\MineControl`, séparées du
  programme (déjà le cas).

## Approches considérées

Dans les trois cas, l'installateur Inno Setup et l'icône près de l'horloge
sont les mêmes ; seule change la façon d'embarquer Python.

- **A. Python officiel « embeddable » et lanceur `pythonw`.**
  - Le Python 3.12 embarquable de python.org, vérifié par son empreinte,
    reçoit les dépendances exactes de `uv.lock` (avec leurs empreintes).
  - Il est lancé sans console par `pythonw.exe`.
  - Transparent, rarement bloqué par les antivirus, et identique à ce qui a
    été testé.
- **B. PyInstaller.** Il fabrique un `MineControl.exe` unique, mais ses
  exécutables non signés sont souvent pris à tort pour des virus. C'est
  rédhibitoire pour un programme donné à des proches.
- **C. Python installé par l'installateur.** L'installateur est léger, mais
  il faut Internet pendant l'installation, il y a plus de raisons d'échouer
  chez la personne, et ce qui est installé n'a pas été testé tel quel.

**Choix de l'utilisateur : A**, avec un installateur classique (et non un
`.zip` portable) et le fonctionnement en arrière-plan avec l'icône (et non
une fenêtre de console).

## Conception

### 1. Ce qui est installé

```
<dossier d'installation>\MineControl\
  python\          Python 3.12 embarquable (python.org), avec ses pythonw.exe
  python\Lib\site-packages\  dépendances exactes de uv.lock + le paquet minecontrol
  frontend\        interface déjà construite (frontend/dist)
  MineControl.ico
```

- **Dossier d'installation** : `Program Files\MineControl`. Il faut les droits
  administrateur pour installer ou mettre à jour, jamais pour utiliser
  MineControl.
- **Interface** : le chemin de l'interface est donné au backend par le
  lanceur, via `MINECONTROL_FRONTEND_DIR` (le réglage existe déjà). Aucun
  chemin du dépôt n'est utilisé une fois installé.
- **Version** : la version de `backend/pyproject.toml` (`0.1.0` aujourd'hui)
  est la seule source. Elle apparaît dans le nom de l'installateur, dans
  « Applications installées » et dans l'interface, qui l'affiche déjà.

### 2. Fabrication (sur le PC du développeur)

Un seul script, `scripts/build-installer.cmd`, qui appelle un script Python
lancé par `uv run`. Étapes :

1. Vérifie les outils : uv, Node.js, et Inno Setup 6 (`ISCC.exe`).
   Inno Setup s'installe par `winget install JRSoftware.InnoSetup`.
2. Construit l'interface (`npm ci` puis `npm run build:app`).
3. Télécharge le Python embarquable de python.org, pour la version exacte
   fixée dans le script. Son empreinte SHA-256 est elle aussi fixée dans le
   script, et vérifiée avant de l'utiliser. Le téléchargement est mis en
   cache hors du dépôt.
4. Installe dans ce Python les dépendances d'exécution exactes de
   `uv.lock` :
   - liste exportée par `uv export --frozen --no-dev` ;
   - installation avec vérification des empreintes, pour Windows x64 et
     CPython 3.12 ;
   - puis le paquet `minecontrol` lui-même, construit par `uv build`.
5. Ajuste le fichier `python312._pth` pour que `site-packages` soit lu.
6. Fabrique `MineControl.ico` à partir du logo (`frontend/public/favicon.svg`,
   ou une image fixée dans le dépôt si la conversion du SVG demandait une
   dépendance de plus).
7. Lance Inno Setup sur `installer/MineControl.iss`. Le résultat va dans
   `dist/MineControl-Setup-<version>.exe`, dossier ignoré par Git.

Les fichiers produits (Python, dépendances, installateur) ne sont jamais
commités.

### 3. Lanceur et icône près de l'horloge

Nouveau module `minecontrol.tray`, lancé par
`pythonw.exe -m minecontrol.tray`.

- **Une seule instance.** Un mutex Windows nommé, par session, garantit
  qu'une seule instance tourne. Si MineControl tourne déjà, le lanceur ouvre
  seulement l'interface dans le navigateur et s'arrête. Inno Setup se sert
  du même mutex (`AppMutex`) pour détecter MineControl ouvert.
- **Démarrage.**
  1. Le serveur uvicorn démarre dans un fil d'exécution du même processus,
     avec la même configuration que `minecontrol` : 127.0.0.1, un seul
     worker, même usine d'application.
  2. Puis l'icône apparaît, avec l'infobulle « MineControl ».
  3. Une fois `/api/v1/health` prêt, l'interface s'ouvre dans le navigateur.
     Ce n'est pas le cas au démarrage avec Windows (option `--no-browser`).
- **Menu de l'icône** :
  - « Ouvrir MineControl » : action par défaut, aussi au double-clic ;
  - « Démarrer avec Windows » : case à cocher ;
  - « Quitter ».
- **« Quitter »** arrête uvicorn comme un Ctrl+C aujourd'hui. L'arrêt de
  l'application arrête déjà proprement les serveurs Minecraft (arrêt normal
  avant tout arrêt forcé). L'icône indique « Arrêt en cours… » pendant ce
  temps.
- **Démarrer avec Windows** : une valeur dans
  `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, qui lance
  `pythonw.exe -m minecontrol.tray --no-browser`. La case reflète la
  présence de cette valeur, sans autre réglage stocké. Elle est désactivée
  par défaut.
- **Erreurs sans console** :
  - les journaux vont dans `logs\` du dossier de données (déjà prévu par
    `DataLayout.logs_dir`) ;
  - une erreur au démarrage (port 8000 déjà pris par un autre programme,
    dossier de données inaccessible) s'affiche dans une boîte de message
    Windows qui dit quoi faire, puis le lanceur s'arrête.
- **Bibliothèque** : `pystray` (et `Pillow`, dont il dépend), nouvelle
  dépendance d'exécution, justifiée dans l'ADR. Le mutex, la boîte de
  message et le registre passent par `ctypes` et `winreg`, de la bibliothèque
  standard.

### 4. Installateur (Inno Setup)

- **Installation** :
  - assistant en français ;
  - choix du dossier, `Program Files\MineControl` par défaut ;
  - raccourci dans le menu Démarrer, et raccourci sur le bureau si on le
    choisit ;
  - case « Lancer MineControl » à la fin.
- **Mise à jour** :
  - même identifiant d'application : le nouvel installateur remplace
    l'ancien programme et garde le dossier choisi ;
  - si MineControl tourne (mutex), l'installateur demande de le quitter
    depuis l'icône, ce qui arrête proprement les serveurs. Il ne le ferme
    jamais de force ;
  - les données ne sont jamais touchées.
- **Désinstallation** :
  - retire le programme, les raccourcis et la valeur « Démarrer avec
    Windows » ;
  - propose une case, décochée par défaut, pour effacer aussi
    `%LOCALAPPDATA%\MineControl` (serveurs, mondes, sauvegardes), avec un
    avertissement clair ;
  - si MineControl tourne, demande de le quitter d'abord.
- **Avertissement de Windows** : sans signature, SmartScreen affiche
  « Windows a protégé votre ordinateur ». La documentation explique
  « Informations complémentaires » puis « Exécuter quand même ».

### 5. Documentation

- **README** : une section « Installer MineControl » (télécharger, lancer
  l'installateur, avertissement SmartScreen, icône près de l'horloge) et une
  section « Fabriquer l'installateur » pour le développeur.
- **ADR 0029** : choix de l'installateur, du Python embarquable, de
  `pystray`, du mutex, et de « Démarrer avec Windows » par le registre de
  l'utilisateur.
- **ROADMAP** et **ARCHITECTURE** mises à jour.

## Vérifications

- **Tests unitaires** (Pytest) du lanceur, sans vraie icône :
  - instance unique ;
  - lecture et écriture de « Démarrer avec Windows », sur une clé de test ;
  - commande de démarrage enregistrée ;
  - « Quitter » qui demande l'arrêt d'uvicorn ;
  - message d'erreur quand le port est pris.
- **Tests du script de fabrication** :
  - empreinte refusée → arrêt ;
  - `python312._pth` ajusté ;
  - liste des dépendances sans les outils de développement.
- **Essai réel sur ce PC** :
  1. fabrication de l'installateur ;
  2. installation silencieuse dans un dossier temporaire, avec un dossier
     de données temporaire (`MINECONTROL_DATA_DIR`) et un autre port, pour
     ne pas toucher l'installation de développement ;
  3. démarrage, `/api/v1/health`, interface servie, « Quitter » ;
  4. désinstallation.

  Pas d'installation dans `Program Files` de l'utilisateur sans son accord.
- **Vérifications habituelles** : ruff, mypy, pytest, tsc, eslint, build et
  Playwright, en local.

## Laissé au constructeur

- La version exacte du Python embarquable (3.12.x, la dernière avec un
  binaire Windows publié) et son empreinte, relevées sur python.org.
- La commande exacte d'installation des dépendances dans le Python
  embarquable (`uv pip install --target` avec `--python-platform` et
  `--python-version`, ou équivalent), pourvu que les empreintes de
  `uv.lock` soient vérifiées.
- Le découpage du script de fabrication en fonctions testables.
- La façon d'arrêter uvicorn depuis le fil de l'icône, pourvu que la
  séquence d'arrêt de l'application (arrêt propre des serveurs) s'exécute
  entièrement.

## Risques

- **Défaut d'un Python embarquable** : `_pth`, absence de `tkinter` ou de
  `pip` peuvent surprendre. On le couvre par l'essai réel d'installation.
- **Arrêt depuis l'icône** : si l'arrêt d'uvicorn depuis un autre fil
  interrompt la séquence d'arrêt, des serveurs seraient tués. On le couvre
  par un test, et par un essai réel avec un serveur Minecraft arrêté
  proprement (EULA acceptée par l'utilisateur lui-même, ou serveur arrêté
  sur l'EULA).
- **Antivirus** : un `pythonw.exe` qui lance `java.exe` peut alerter
  certains antivirus ; c'est moins probable qu'avec PyInstaller. À noter dans
  la documentation si ça arrive.
- **Mises à jour de Program Files** : demandent les droits administrateur à
  chaque nouvelle version. C'est accepté.
