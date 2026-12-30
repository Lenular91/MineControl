# 0094 - Rejouer tout de suite, et le combat d'avant la 1.9

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0062](0062-jeux-pvp.md), [ADR 0069](0069-choix-de-la-carte.md), [ADR 0079](0079-profil-et-succes.md)

## Contexte

- Refaire la même carte demandait 39 secondes : huit à regarder les résultats, une dizaine à attendre la réouverture de l'arène, puis vingt de
  compte à rebours. Le message parlait d'une carte à remettre en place, alors que rien ne se reconstruit dans un Dropper.
- Le titre affiché sous les pseudos gêne la vue pendant un combat. Minecraft y dessine une petite barre sombre même quand la ligne est vide.
- Des joueurs habitués à la 1.8 trouvaient qu'il manquait quelque chose au combat.

## Décision

**Rejouer**

- **Un clic à la fin de la partie, ou `/rejouer`.** La commande marche aussi pour qui regarde, et depuis le hub.
- **Si tout le monde le veut, personne n'attend.** La salle se vide deux secondes après la fin au lieu de huit. Sinon, chacun rentre dès que les autres sont partis.
- **La porte ne dit plus de réessayer** : elle garde votre place et vous fait entrer. Un souhait s'oublie après quinze secondes, si vous allez ailleurs,
  ou quand la soirée passe au jeu suivant.
- **L'arène reste fermée une seconde**, le minimum que le plugin accepte.
- **Les courses partent après dix secondes.** Les autres jeux en gardent vingt, pour laisser venir les autres et choisir une équipe. Le fondateur qui rejoue une
  course avec tout le monde la lance aussitôt : c'est une commande d'opérateur, que personne d'autre ne reçoit.

**Titres**

- **Aucun titre sous les pseudos dès que deux joueurs se battent.** Minecraft n'a qu'un seul réglage pour tout le serveur : ils disparaissent aussi au hub
  pendant ce temps, puis reviennent.

**Combat**

- **Parer à l'épée** avec le clic droit. Comme en 1.8, la parade est immédiate, vaut de tous les côtés et arrête la moitié du coup, pas le recul. Une
  épée qui réduit elle-même les dégâts perd ce recul : Minecraft ne l'envoie plus au joueur qui pare. C'est donc une protection portée par chacun, active
  seulement épée levée, qui divise les dégâts.
- **Pas de main gauche.** Elle n'existait pas en 1.8. Avec l'épée levée au clic droit, les blocs qu'elle tenait ne se posaient plus. Ce qui y arrive
  retourne aussitôt dans l'inventaire, sans rien perdre. Seul le Gun Game la garde, pour les fusées de son arbalète.
- **Un coup critique en sautant, même en courant.** Aujourd'hui, le jeu le refuse à qui court.
- **Les dégâts exacts de la 1.8** pour les épées et les haches. Le plugin d'arènes donnait un point de trop à la main nue.
- **Viser un adversaire trop loin ne bloque plus les clics.** Après un clic dans le vide, Minecraft ignore les clics de la demi-seconde suivante. L'épée voit
  maintenant plus loin, mais frappe toujours à trois blocs.
- **Aucune limite de Paper sur la pose rapide.** Au-delà de neuf clics en 0,3 seconde, il en ignorait et des blocs manquaient dans un pont.
- **Les coups n'ont plus les bruits ajoutés par la 1.9** : on entend seulement le cri de la victime.

## Conséquences

- Avec une épée en main, le clic droit pare : il faut prendre ses blocs en main pour en poser, comme en 1.8.
- Un clic dans le vide, sans personne dans la visée, bloque encore les clics pendant une demi-seconde. C'était déjà le cas en 1.8, et cela dépend du
  jeu de chaque joueur.
- La 1.8 laissait passer un demi-point de plus à chaque coup paré. Cet écart n'est pas repris.
