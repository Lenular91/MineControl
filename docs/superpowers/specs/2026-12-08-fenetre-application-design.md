# Fenêtre d'application intégrée (phase 23) — conception

- **Date** : 2026-12-08
- **Suite de** : [installation Windows](2026-12-08-installation-windows-design.md),
  [ADR 0029](../../adr/0029-installation-windows.md)

## Intention

MineControl installé doit s'utiliser comme une vraie application, « comme
Discord » : sa propre fenêtre et son icône, sans navigateur visible. Fermer la
fenêtre la cache ; MineControl continue en arrière-plan avec l'icône près de
l'horloge.

## Objectifs

- La version installée s'ouvre dans une fenêtre MineControl.
- L'interface y fonctionne entièrement :
  - les téléchargements (sauvegardes, fichiers du serveur, pack des joueurs)
    ouvrent la boîte « Enregistrer sous » de Windows ;
  - les liens externes (Modrinth, EULA…, `target="_blank"`) s'ouvrent dans le
    navigateur par défaut ;
  - l'envoi de fichiers, le presse-papiers et la console en direct marchent.
- Taille et position de la fenêtre retenues d'une fois sur l'autre.
- Un second lancement réaffiche la fenêtre existante.
- Le menu de l'icône contient :
  - « Ouvrir MineControl », qui affiche la fenêtre ;
  - « Ouvrir dans le navigateur » ;
  - « Démarrer avec Windows » ;
  - « Quitter ».
- `scripts\app.cmd` lance la fenêtre depuis le projet, sans réinstaller.

## Non-objectifs

- Aucun changement de l'interface ni du backend.
- `start.cmd`, `dev.cmd`, les tests Playwright et le futur accès depuis le
  téléphone restent sur le navigateur.

## Anti-objectifs

- Une fenêtre où un téléchargement ou un lien ne fait rien.
- Fermer la fenêtre qui arrête les serveurs.
- Une deuxième copie du backend au second lancement.

## Approches

- **pywebview** (choisie) : il utilise WebView2, le moteur d'Edge présent
  dans Windows 11. Python reste le seul langage du lanceur. Il ajoute une
  dépendance d'exécution (`pywebview`, qui tire `pythonnet`, `proxy_tools`
  et `bottle`).
- **WebView2 piloté directement** (ctypes et COM) : beaucoup de code fragile.
- **Electron ou Tauri** : un deuxième programme et une deuxième chaîne de
  fabrication, pour le même rendu.

## Conception

- **Lancement** : `minecontrol.tray` démarre le backend comme aujourd'hui,
  puis crée la fenêtre pywebview sur `http://127.0.0.1:<port>/`. pywebview
  demande le fil principal : l'icône pystray passe en mode détaché
  (`run_detached`, pris en charge sous Windows).
- **Réglages pywebview** :
  - téléchargements autorisés ;
  - liens externes ouverts dans le navigateur ;
  - outils de développement désactivés.
- **Fermeture de la fenêtre** : l'événement de fermeture est annulé et la
  fenêtre est cachée.
- **« Quitter »** :
  - arrête le backend avec la séquence d'arrêt existante (serveurs arrêtés
    proprement) ;
  - puis l'icône ;
  - puis détruit la fenêtre, ce qui fait revenir `webview.start`.
- **Second lancement** : il signale l'instance en marche par un événement
  Windows nommé, `Local\MineControl.Show`. L'instance en marche l'attend
  dans un fil et réaffiche la fenêtre. Pas de réseau ni de nouvelle route
  d'API.
- **Taille et position** : enregistrées dans le dossier de données de
  MineControl (fichier `window.json`), relues au démarrage. Une position
  hors écran est ignorée.
- **Démarrer avec Windows** (`--no-browser`) : la fenêtre est créée cachée.
  L'icône est là, et « Ouvrir MineControl » l'affiche.
- **Repli** : si WebView2 est absent ou si la fenêtre ne peut pas être
  créée, MineControl ouvre le navigateur comme en phase 22 et l'écrit au
  journal.
- **Installateur** : `pywebview` et ses dépendances viennent de `uv.lock`,
  vérifiées par empreinte comme les autres. Un nouvel ADR 0030 est écrit.

## Laissé au constructeur

- Taille par défaut de la fenêtre (proposition : 1280 × 800) et taille
  minimale.
- Délai et détails du fil d'écoute de l'événement Windows.
- Gestion des erreurs de pythonnet dans le Python embarquable : à vérifier
  par un essai réel de la version installée.
