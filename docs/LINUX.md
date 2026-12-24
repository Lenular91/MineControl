# MineControl sur un mini PC sous Linux

Ce guide installe MineControl sur un mini PC avec Proxmox, du disque vide au
serveur Minecraft ouvert à vos amis. Le mini PC reste allumé, et tout se pilote
depuis le navigateur de votre PC ou de votre téléphone.

```
mini PC  >  Proxmox  >  machine virtuelle Debian  >  MineControl  >  serveurs Minecraft
```

Il vous faut une clé USB de 2 Go ou plus (elle sera effacée), un écran et un
clavier pour la première heure, et le mini PC relié à la box **par câble**.

Déjà un Debian ou un Ubuntu 64 bits ? Commencez à l'étape 4.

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
   Connectez-vous avec `root` et votre mot de passe.

Le message « No valid subscription » est normal : Proxmox est gratuit sans
abonnement. Pour recevoir les mises à jour, allez dans le nœud, « Updates »,
« Repositories » : désactivez les dépôts `enterprise`, ajoutez
`No-Subscription`, puis lancez « Refresh » et « Upgrade ».

## 2. Créer la machine virtuelle

1. Sur [debian.org](https://www.debian.org/download), copiez le lien de l'ISO
   « netinst » amd64. Dans Proxmox : `local`, « ISO Images », « Download from
   URL ».
2. Cliquez sur « Create VM » :

| Onglet | Réglage |
|---|---|
| General | nom `minecontrol`, « Start at boot » coché (dans les options avancées) |
| OS | l'ISO de Debian |
| System | « Qemu Agent » coché |
| Disks | 100 Go ou plus, « Discard » coché si c'est un SSD |
| CPU | 4 cœurs, type `host` |
| Memory | 12288 Mo pour un mini PC de 16 Go, « Ballooning » décoché |
| Network | `vmbr0`, modèle VirtIO |

Laissez environ 4 Go à Proxmox. Dans les 12 Go de la machine, comptez 8 Go au
plus pour l'ensemble de vos serveurs Minecraft lancés en même temps.

## 3. Installer Debian

Démarrez la machine et ouvrez « Console ».

- **Mot de passe root : laissez-le vide**, deux fois. Votre utilisateur aura
  alors `sudo`, dont la suite a besoin.
- Créez votre utilisateur et son mot de passe.
- Partitionnement : « Assisté, utiliser un disque entier ». C'est le disque de la
  machine virtuelle, pas celui du mini PC.
- Logiciels : **décochez** l'environnement de bureau et GNOME, **cochez**
  « serveur SSH » et « utilitaires usuels du système ».

Une fois redémarrée, connectez-vous dans la console et tapez :

```sh
sudo apt update && sudo apt install -y qemu-guest-agent
hostname -I
```

La seconde ligne affiche l'adresse de la machine, par exemple `192.168.1.51`.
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

Puis, dans la machine :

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
3. Installez le Java demandé depuis la page « Java », acceptez le CLUF de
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

- **Mettre à jour** : copiez le nouveau paquet et relancez l'étape 4. Le script
  prévient avant d'arrêter vos serveurs, et ne touche ni aux mondes ni aux réglages.
- **Sauvegarder** : les sauvegardes de MineControl sont sur le même disque que les
  mondes. Téléchargez-en une copie de temps en temps. Dans Proxmox, « Backup » copie
  la machine entière, de préférence vers un autre disque.
- **Retirer** : `sudo ./MineControl-linux-<version>/install.sh --remove`. Vos
  serveurs restent dans `/var/lib/minecontrol`.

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
- **« moi is not in the sudoers file »** : un mot de passe root a été donné à
  l'étape 3. Tapez `su -`, puis `apt install sudo && adduser moi sudo`, et
  reconnectez-vous.
- **Minecraft ne trouve pas le serveur** : vérifiez que le PC est sur le même réseau
  que le mini PC, pas sur un réseau « invité ».
