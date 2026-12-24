# 0065 - MineControl sur Linux

## Contexte

MineControl visait Windows 11 seul. L'utilisateur reçoit un mini PC (i7-7700T, 16 Go) qui restera
allumé pour héberger les serveurs, avec Proxmox et un câble réseau.

## Décision

- **Un conteneur LXC Debian 13 non privilégié**. Le premier choix était une machine virtuelle, pour son
  isolation complète et Tailscale sans réglage. Les deux ont été installés sur le vrai mini PC : le
  conteneur démarre plus vite et ne réserve pas sa mémoire. Le guide garde les deux chemins.
  Tout Linux x86_64 avec systemd et une glibc 2.28 convient aussi.
- **Même code partout.** Les différences tiennent dans `core/system.py` et quelques branches : archives
  Java `.tar.gz`, `unix_args.txt` de Forge et NeoForge, liens symboliques, données dans
  `~/.local/share/MineControl`. Le pare-feu et la fenêtre d'application restent propres à Windows.
- **Un paquet complet** (`installer/build_linux.py`), fabriqué sous Windows : Python de
  [python-build-standalone](https://github.com/astral-sh/python-build-standalone) vérifié par son
  empreinte, dépendances de `uv.lock` avec les leurs, interface, script et service. Rien n'est téléchargé
  sur le mini PC pendant l'installation. L'archive de Python est recopiée fichier par fichier, sans être
  extraite sous Windows, qui perdrait ses liens et ses droits.
- **Un service systemd** sous un utilisateur `minecontrol` sans droits. `KillMode=process` : MineControl
  arrête lui-même ses serveurs, et un serveur trop lent n'est jamais tué
  ([ADR 0002](0002-cycle-de-vie-des-serveurs.md)).
- **Toujours 127.0.0.1**, sur le port 8795, libre sur le PC de l'utilisateur. Premier accès par un tunnel
  SSH, ensuite par Tailscale Serve ([ADR 0031](0031-acces-a-distance.md)). Tailscale n'obéit qu'à root par
  défaut : l'utilisateur lance une fois `sudo tailscale set --operator=minecontrol`.

## Conséquences

- Qui ouvre une session SSH sur la machine est considéré comme étant sur place : le mot de passe de cet
  utilisateur protège donc aussi MineControl.
- La CI reste sous Windows, pour ménager les minutes. La suite du backend se lance à la main dans un
  conteneur Debian (voir [DEVELOPMENT.md](../DEVELOPMENT.md)).
