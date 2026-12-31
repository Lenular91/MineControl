# MineControl sur un mini PC sous Linux

Ce guide installe MineControl sur un mini PC avec Proxmox, du disque vide au
serveur Minecraft ouvert à vos amis. Le mini PC reste allumé, et tout se pilote
depuis le navigateur de votre PC ou de votre téléphone.

```
mini PC  >  Proxmox  >  conteneur Debian  >  MineControl  >  serveurs Minecraft
```

Il vous faut une clé USB de 2 Go ou plus (elle sera effacée), un écran et un
clavier pour la première heure, et le mini PC relié à la box **par câble**.

Déjà un Debian ou un Ubuntu 64 bits ? Commencez à l'étape 4.

Les noms des boutons sont ceux de Proxmox 9 en français. La langue se choisit sur la
page de connexion.

## 1. Installer Proxmox

**L'installation efface tout le disque du mini PC.** Copiez d'abord ce que vous
voulez garder.

1. Sur votre PC, téléchargez l'ISO de
   [Proxmox VE](https://www.proxmox.com/en/downloads/proxmox-virtual-environment/iso)
   et copiez-la sur la clé avec [balenaEtcher](https://etcher.balena.io/) ou
   [Rufus](https://rufus.ie/) (choisissez le mode « DD » s'il le propose).
2. Dans le BIOS du mini PC (touche `Suppr`, `F2` ou `F10` au démarrage) :
   - activez la virtualisation (`Intel VT-x`, ou `Virtualization Technology`) ;
   - si l'option existe, réglez le retour du courant (`After Power Loss`) sur
     `Power On` : le mini PC se rallumera seul après une coupure.
3. Démarrez sur la clé et choisissez l'installation graphique :
   - disque : celui du mini PC, avec le format proposé (`ext4`) ;
   - pays, fuseau horaire et clavier : France ;
   - un mot de passe solide, à noter ;
   - réseau : la carte reliée au câble. Notez l'adresse proposée, par exemple
     `192.168.1.50`. Le nom peut être `minipc.home.arpa`.
4. Retirez la clé au redémarrage. Le reste se fait depuis votre PC : ouvrez
   `https://192.168.1.50:8006` (votre adresse, avec `https`). Le navigateur
   signale un certificat inconnu, c'est normal sur votre réseau : continuez.
   Connectez-vous avec `root`, votre mot de passe et le royaume « Linux PAM ».

Le message « No valid subscription » est normal : Proxmox est gratuit sans
abonnement. Pour recevoir les mises à jour, allez dans le nœud, « Updates »,
« Repositories » : désactivez les dépôts `enterprise`, ajoutez
`No-Subscription`, puis lancez « Refresh » et « Upgrade ».

## 2. Créer le conteneur

Un conteneur partage le noyau de Proxmox : il démarre en quelques secondes et ne
prend que la mémoire dont il se sert. Pour une isolation complète, une
[machine virtuelle](#avec-une-machine-virtuelle) marche aussi.

1. Dans le stockage `local`, « Modèles de conteneurs », « Modèles » : téléchargez
   `debian-13-standard`.
2. Cliquez sur « Créer un conteneur » :

| Onglet | Réglage |
|---|---|
| Général | nom d'hôte `minecontrol`, un mot de passe, « Conteneur non privilégié » et « Imbriqué » cochés |
| Modèle | `debian-13-standard` |
| Disques | `local-lvm`, 100 Go ou plus |
| Processeur | tous les cœurs du mini PC |
| Mémoire | 12288 Mo pour un mini PC de 16 Go, 512 Mo d'espace d'échange |
| Réseau | `vmbr0`, IPv4 en « DHCP » |
| DNS | rien à changer |

3. Une fois créé, ouvrez ses « Options » :
   - « Démarrer à l'amorçage » : oui ;
   - « Ordre de démarrage et d'arrêt » : `300` dans « Délai d'attente de l'arrêt »,
     le **troisième** champ. Vos serveurs ont ainsi cinq minutes pour enregistrer
     leurs mondes quand le mini PC s'éteint.

Laissez environ 4 Go à Proxmox. Dans les 12 Go du conteneur, comptez 8 Go au plus
pour l'ensemble de vos serveurs Minecraft lancés en même temps.

## 3. Préparer Debian

Démarrez le conteneur et ouvrez « Console ». Si elle reste noire, appuyez sur
Entrée. Connectez-vous avec `root` et le mot de passe du conteneur, puis tapez :

```sh
apt update && apt full-upgrade -y
apt install -y sudo openssh-server
ln -sf /usr/share/zoneinfo/Europe/Paris /etc/localtime
adduser moi
adduser moi sudo
hostname -I
```

Remplacez `moi` par le nom de votre choix, en minuscules. `adduser moi` demande un
mot de passe : il ne s'affiche pas pendant que vous le tapez. C'est avec ce nom que
vous vous connecterez, `root` n'y a pas droit à distance.

La dernière ligne affiche l'adresse du conteneur, par exemple `192.168.1.51`.
Dans l'interface de votre box, réservez cette adresse (« bail DHCP statique »),
et aussi celle de Proxmox : elles ne changeront plus.

## 4. Installer MineControl

Le paquet s'appelle `MineControl-linux-<version>.tar.gz`. Il se fabrique sur le PC
Windows avec `scripts\build-linux.cmd` et arrive dans le dossier `dist`.

Dans un terminal de votre PC, ouvert dans ce dossier (remplacez `moi` et l'adresse) :

```bat
scp MineControl-linux-1.1.0.tar.gz moi@192.168.1.51:
ssh moi@192.168.1.51
```

Puis, dans le terminal ainsi connecté :

```sh
tar xzf MineControl-linux-1.1.0.tar.gz
sudo ./MineControl-linux-1.1.0/install.sh
```

MineControl démarre, et redémarrera seul avec la machine. Il n'ouvre aucun port
sur votre réseau.

## 5. Ouvrir MineControl la première fois

MineControl ne répond qu'à sa propre machine. Un tunnel SSH vous y amène, chiffré.
Dans un terminal de votre PC, à laisser ouvert :

```bat
ssh -L 8795:127.0.0.1:8795 moi@192.168.1.51
```

Ouvrez ensuite <http://127.0.0.1:8795>. Par ce tunnel, vous êtes « sur place » :
c'est là que se règlent le mot de passe et l'accès à distance.

## 6. L'utiliser tous les jours, sans tunnel

[Tailscale](https://tailscale.com/download/linux) relie vos appareils par un
réseau privé. Dans la machine, installez-le selon sa page officielle, puis :

```sh
sudo tailscale up
sudo tailscale set --operator=minecontrol
```

Dans un conteneur, Tailscale peut demander un réglage de plus dans Proxmox : suivez
[sa page sur les conteneurs](https://tailscale.com/kb/1130/lxc-unprivileged). Ce cas
n'a pas encore été essayé avec MineControl.

La première commande affiche un lien : connectez-vous avec le même compte que sur
votre PC et votre téléphone. La seconde permet à MineControl d'activer l'accès à
distance.

Dans MineControl, par le tunnel, suivez la page « Accès à distance ». Elle donne
l'adresse `https://…ts.net` à ouvrir ensuite partout. Vous n'aurez plus besoin du
tunnel, sauf pour changer ces réglages.

## 7. Déplacer un serveur depuis votre PC

1. Sur l'ancien PC : page du serveur, « Exporter », « Exporter le serveur ».
2. Sur le mini PC : « Serveurs », « Importer un serveur », et choisissez le
   fichier `.minecontrol.zip`.
3. Installez le Java demandé depuis la page « Java »
   ([Adoptium injoignable ?](#adoptium-injoignable)), acceptez le CLUF de
   Minecraft, puis démarrez.
4. Quand tout va bien, **gardez l'ancien arrêté** : sinon, ce sont deux mondes qui
   avancent chacun de leur côté.

Pour qu'il se lance seul avec le mini PC : « Réglages » du serveur, « Fiabilité »,
démarrage avec MineControl.

Dans la maison, on rejoint le serveur avec l'adresse de la machine et son port,
par exemple `192.168.1.51:25565`. Pour vos amis, la carte « Jouer avec des amis »
ouvre le port de la box par UPnP, comme sous Windows. L'adresse à leur donner reste
celle de votre connexion. Si une règle de la box visait déjà votre ancien PC pour le
même port, retirez-la.

## Mettre à jour, sauvegarder, retirer

- **Avant de mettre à jour** : arrêtez vos serveurs, faites une sauvegarde de chacun dans
  MineControl, puis une sauvegarde du conteneur dans Proxmox. Gardez aussi l'ancien paquet.
- **Mettre à jour** : supprimez le dossier de l'ancien paquet
  (`rm -r ~/MineControl-linux-1.1.0`), copiez le nouveau et relancez l'étape 4. Le
  script prévient avant d'arrêter vos serveurs, et ne touche ni aux mondes ni aux
  réglages. Si la nouvelle version ne répond pas, il remet l'ancienne et sa base.
- **Sauvegarder** : les sauvegardes de MineControl sont sur le même disque que les
  mondes. Téléchargez-en une copie de temps en temps. Dans Proxmox,
  « Sauvegarde » copie le conteneur entier, de préférence vers un autre disque.
- **Retirer** : `sudo ./MineControl-linux-<version>/install.sh --remove`. Vos
  serveurs restent dans `/var/lib/minecontrol`.

### Revenir à la version d'avant

L'installateur le fait seul quand la nouvelle version ne démarre pas. Si elle démarre et
qu'un défaut apparaît plus tard, essayez dans cet ordre.

1. **Les mini-jeux seulement.** Arrêtez le serveur de mini-jeux, puis onglet
   « Diagnostic », « Revenir à la version précédente ». Les points, les profils
   et les records restent.
2. **MineControl entier.** Gardez pour cela le paquet de la version d'avant. Un ancien
   MineControl ne sait pas ouvrir une base plus récente : il faut aussi remettre celle
   d'avant la mise à jour. **Les parties jouées depuis disparaissent des classements, et les
   réglages changés depuis sont perdus** ; les mondes ne bougent pas. Faites d'abord
   l'étape 1, puis, dans la machine :

   ```sh
   sudo systemctl stop minecontrol
   systemctl is-active minecontrol
   sudo ls -t /var/lib/minecontrol/database/pre-migration
   ```

   La deuxième commande doit répondre `inactive` : sinon, n'allez pas plus loin. La
   troisième liste les copies, la plus récente en haut. Son nom porte la date de la mise à
   jour. Mettez-le à la place de `COPIE.db` :

   ```sh
   sudo sh -c 'cd /var/lib/minecontrol/database && mkdir apres && mv minecontrol.db* apres/ && cp -p pre-migration/COPIE.db minecontrol.db'
   ```

   Relancez ensuite l'étape 4 avec l'ancien paquet. La base la plus récente reste dans le
   dossier `apres`.
3. **La machine entière.** Dans Proxmox, restaurez la sauvegarde du conteneur faite avant
   la mise à jour. Tout ce qui a changé depuis est perdu, mondes compris.

### Comparer les performances de deux versions

Faites les mêmes relevés avant et après la mise à jour, aux mêmes moments : serveur
démarré depuis 10 minutes sans personne, puis pendant une partie avec autant de joueurs
et sur la même carte. Attendez que les cartes soient dessinées : le premier démarrage
après une mise à jour ne compte pas.

Dans la console du serveur, sur sa page MineControl :

| Commande | À noter |
|---|---|
| `mspt` | le premier nombre du dernier groupe : la durée moyenne d'un tick sur une minute, en ms |
| `tick query` | `P99` : 99 ticks sur 100 sont plus courts. Au-dessus de 50 ms, le jeu ralentit |
| `paper chunkinfo` | `Total`, à la fin : les chunks chargés dans tous les mondes |

Dans la machine, pour la mémoire et le processeur de Java (moyenne sur 30 secondes) :

```sh
top -b -d 30 -n 2 -u minecontrol | grep -E "PID|java|python"
free -m
```

Lisez la seconde série de lignes, sur 30 secondes. `RES` est la mémoire vraiment prise. `%CPU` : 100 correspond à un cœur entier. Relevez trois
fois de suite et gardez la valeur du milieu : une mesure seule peut tomber sur un pic.

## En cas de souci

| Question | Commande, dans la machine |
|---|---|
| MineControl tourne-t-il ? | `systemctl status minecontrol` |
| Que dit-il ? | `sudo journalctl -u minecontrol -n 100` |
| Le relancer (arrête les serveurs) | `sudo systemctl restart minecontrol` |
| Reste-t-il de la place ? | `df -h /var/lib` |

- **« Tailscale n'obéit pas encore à MineControl »** : la commande
  `sudo tailscale set --operator=minecontrol` n'a pas été lancée.
- **Le tunnel dit `Address already in use`** : un autre terminal le tient déjà.
- **« moi is not in the sudoers file »** : `adduser moi sudo` a été oublié, ou un mot
  de passe root a été donné à l'installation de la machine virtuelle. Tapez `su -`, puis `apt install sudo && adduser moi sudo`, et
  reconnectez-vous.
- **Minecraft ne trouve pas le serveur** : vérifiez que le PC est sur le même réseau
  que le mini PC, pas sur un réseau « invité ».
- **La console de Proxmox reste noire** : appuyez sur Entrée. Sinon, ouvrez le
  « Shell » du nœud et tapez `pct enter 100` (le numéro du conteneur).

### Adoptium injoignable

MineControl télécharge Java chez Adoptium. Si ce site est en panne, le Java de Linux
le remplace. Dans la machine :

```sh
sudo apt install openjdk-25-jre-headless
```

Rechargez ensuite la page « Java » et cliquez sur « Utiliser » en face de ce Java.
Debian 13 fournit Java 21 et 25 : choisissez celui que demande la page du serveur.

`sudo apt update && sudo apt upgrade` le met à jour avec le reste du système.
Redémarrez ensuite vos serveurs Minecraft. Quand Adoptium revient, installez son Java
depuis la même page : le dernier choisi est celui qui sert.

## Avec une machine virtuelle

Elle remplace les étapes 2 et 3. Elle est complètement isolée de Proxmox, mais
réserve sa mémoire en entier.

1. Sur [debian.org](https://www.debian.org/download), copiez le lien de l'ISO
   « netinst » amd64. Dans Proxmox : `local`, « Images ISO », « Télécharger depuis
   l'URL ».
2. Cliquez sur « Créer une VM », avec « Avancé » coché en bas de la fenêtre :

| Onglet | Réglage |
|---|---|
| Général | nom `minecontrol`, « Démarrer à l'amorçage » coché, `300` pour le délai d'arrêt |
| Système d'exploitation | l'ISO de Debian |
| Système | « Agent QEMU » coché |
| Disques | 100 Go ou plus, « Abandonner » et « Émulation SSD » cochés pour un SSD |
| Processeur | tous les cœurs, type `host` |
| Mémoire | 12288 Mo pour un mini PC de 16 Go, sans « ballooning » |
| Réseau | `vmbr0`, modèle VirtIO |

3. Démarrez-la et ouvrez « Console » aussitôt : après 30 secondes sans réponse, le
   menu de Debian lance l'installation vocale.
   - **Mot de passe root : laissez-le vide**, deux fois. Votre utilisateur aura
     alors `sudo`, dont la suite a besoin.
   - Créez votre utilisateur et son mot de passe.
   - Partitionnement : « Assisté, utiliser un disque entier ». C'est le disque de la
     machine virtuelle, pas celui du mini PC.
   - Logiciels : **décochez** l'environnement de bureau et GNOME, **cochez**
     « serveur SSH » et « utilitaires usuels du système ».
   - Programme de démarrage GRUB : choisissez `/dev/sda`, pas « Choix manuel ».
4. Une fois redémarrée, connectez-vous et tapez :

```sh
sudo apt update && sudo apt install -y qemu-guest-agent
hostname -I
```

Réservez l'adresse affichée dans votre box, puis reprenez à l'étape 4.
