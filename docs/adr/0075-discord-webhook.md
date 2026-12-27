# 0075 - L'état du serveur et les résultats sur Discord, par un webhook

- **Complète** : [ADR 0054](0054-panneau-soiree.md) (la soirée et ses scores)

## Contexte

Les joueurs se retrouvent sur Discord. Ils demandaient si le serveur était allumé, et les résultats d'une soirée se
recopiaient à la main. Un bot demanderait un programme allumé en permanence, un compte à gérer et des droits sur le
serveur Discord.

## Décision

- **Un webhook, pas un bot.** Discord donne un lien, MineControl écrit dans un seul salon avec ce lien. Aucun programme
  de plus, aucun port ouvert.
- **Rien ne revient de Discord.** Démarrer, arrêter ou commander un serveur depuis Discord a été écarté : un compte
  Discord volé donnerait la main sur le serveur.
- **Le lien est un secret.** Qui l'a peut écrire dans le salon. Il est découpé à la saisie : seule l'adresse de Discord est
  appelée, sans suivre de redirection. Il est gardé dans la base de données locale, jamais renvoyé à l'interface, et masqué
  dans le journal, où le client HTTP note chaque adresse.
- **Désactivé par défaut**, serveur par serveur. La carte « Discord » se trouve à côté de « Jouer avec des amis ».
- **L'état est un seul message, modifié sur place** : ouvert ou fermé et depuis quand, nombre de joueurs, jeux en cours.
  Ni pseudo ni adresse. Il est envoyé sans notification. Discord freine ceux qui modifient souvent un vieux message : les
  changements proches sont regroupés, avec 20 secondes au moins entre deux modifications.
- **Les résultats partent quand la soirée est finie**, sur un serveur de mini-jeux : personne en jeu depuis cinq minutes,
  « Nouvelle soirée », ou fermeture de MineControl. Attendre l'arrêt du serveur ne convenait pas, car il peut tourner jour
  et nuit. Un bouton les publie tout de suite.
- **Un message par soirée.** Si la soirée reprend, son message est modifié. Sur Discord, une pause de plus de six heures commence aussi une
  autre soirée, même sans « Nouvelle soirée ».
- **Personne n'est mentionné** : les mentions sont coupées, et les pseudos ne sont pas lus comme du Markdown.

## Conséquences

- Ce qui est publié est noté dans la base : fermer MineControl ne perd pas une soirée et ne la publie pas deux fois.
- Si MineControl ou l'ordinateur s'arrête brutalement, le message d'état reste sur « Ouvert » jusqu'au prochain
  démarrage de MineControl. L'heure de mise à jour est affichée en bas du message.
- Si le webhook est supprimé sur Discord, MineControl ne l'utilise plus et demande un autre lien. Si Discord ne répond pas,
  il réessaie plus tard.
- Copier le dossier de données copie aussi le lien. En cas de doute, supprimer le webhook sur Discord suffit à le
  rendre inutile. L'export d'un serveur ne le contient pas.
- Un forum Discord refuse ces messages : il faut un salon textuel ou d'annonces.
