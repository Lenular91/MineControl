# 0030 – Fenêtre d'application intégrée

- **Statut** : acceptée, implémentée (phase 23) — 2026-12-08
- **Précise** : [ADR 0029](0029-installation-windows.md) (installation et
  icône près de l'horloge)
- **Conception** : [fenêtre d'application](../superpowers/specs/2026-12-08-fenetre-application-design.md)

## Contexte

Depuis la phase 22, MineControl installé ouvre son interface dans le
navigateur. L'utilisateur veut une vraie application, « comme Discord » :
sa propre fenêtre et son icône, et une fermeture qui laisse MineControl
tourner en arrière-plan.

## Approches considérées

- **pywebview** (choisie) : une fenêtre Windows qui affiche l'interface avec
  WebView2, le moteur d'Edge présent dans Windows 11. Le lanceur reste en
  Python.
- **WebView2 piloté directement** (ctypes et COM) : beaucoup de code
  fragile pour le même résultat.
- **Mode application d'Edge** (`msedge --app`) : la fenêtre appartiendrait à
  Edge, pas à MineControl.
- **Electron ou Tauri** : un deuxième programme et une deuxième chaîne de
  fabrication, pour le même rendu.

## Décision

### Fenêtre (`desktop/app_window.py`)

- `pythonw -m minecontrol.tray` démarre le backend comme en phase 22, puis
  ouvre une fenêtre « MineControl » sur `http://127.0.0.1:<port>/`.
- pywebview demande le fil principal : l'icône près de l'horloge tourne
  dans son propre fil (`run_detached`).
- Réglages de la fenêtre :
  - téléchargements autorisés : la boîte « Enregistrer sous » s'ouvre pour
    les sauvegardes, les fichiers et le pack des joueurs ;
  - liens externes ouverts dans le navigateur par défaut ;
  - outils de développement désactivés ;
  - stockage local conservé dans `<données>\webview` (l'interface y garde,
    par exemple, les diagnostics masqués) ;
  - taille minimale 960 × 600.
- La croix **cache** la fenêtre ; rien ne s'arrête. « Quitter » arrête le
  backend (serveurs arrêtés proprement), l'icône, puis la fenêtre.
- La barre des tâches montre l'icône de MineControl, pas celle de Python
  (identifiant d'application `MineControl.App`).

### Menu de l'icône

« Ouvrir MineControl » (réaffiche la fenêtre), « Ouvrir dans le
navigateur », « Démarrer avec Windows », « Quitter ». Démarré avec Windows,
MineControl crée sa fenêtre cachée : seule l'icône apparaît.

### Second lancement (`desktop/show_signal.py`)

Un second lancement signale l'instance en marche par l'événement Windows
nommé `Local\MineControl.Show`. Elle réaffiche sa fenêtre et la restaure si
elle était réduite. Si personne n'écoute (instance de la phase 22), le
navigateur s'ouvre. Il n'y a ni réseau ni route d'API en plus.

### Taille et position (`desktop/window_state.py`)

Elles sont enregistrées dans `<données>\window.json` à chaque fermeture,
avec l'état agrandi. Un fichier illisible donne la taille par défaut
(1280 × 800). Une position hors de tous les écrans, par exemple un écran
débranché, est oubliée.

### Repli

Si la fenêtre ne peut pas être créée (WebView2 absent, erreur de
pythonnet), MineControl l'écrit au journal et ouvre le navigateur comme en
phase 22.

### Depuis les sources

`scripts\app.cmd` construit l'interface et ouvre la fenêtre, avec les
mêmes données que `start.cmd`. `start.cmd`, `dev.cmd` et les tests
Playwright restent sur le navigateur.

## Dépendances

`pywebview` 6.2, avec `pythonnet`, `clr-loader`, `proxy-tools`, `bottle` et
`cffi`, toutes figées et vérifiées par empreinte dans `uv.lock`. Le dossier
d'application passe de 64 à environ 80 Mio.

## Vérification

Essai réel, sur un dossier de données temporaire :

- depuis les sources : fenêtre créée cachée avec `--no-browser`, réaffichée
  par un second lancement, cachée par la croix (le backend répond toujours),
  `window.json` écrit ;
- version installée par l'installateur : la fenêtre s'ouvre avec le Python
  embarquable, un second lancement ne démarre pas de second backend, la
  désinstallation garde les données.

## Conséquences

- Le futur accès à distance passera toujours par le navigateur du téléphone :
  la fenêtre ne concerne que le PC.
- Une instance de la phase 22 encore ouverte pendant la mise à jour est
  fermée par l'installateur (`AppMutex`), comme avant.
