# 0068 - Bilan d'une partie de Fallen Kingdom

- **Complète** : [ADR 0042](0042-fallen-kingdom.md) et [ADR 0047](0047-fallen-kingdom.md)

## Contexte

À la fin d'une partie, il ne restait rien. Le plugin efface les kills et les morts dès l'arrêt, ne
désigne pas de gagnant et n'annonce les salles capturées qu'aux joueurs connectés. L'utilisateur
voulait un bilan : kills, morts et équipe gagnante.

Ce que fait le plugin (version 2.24.10, lu dans son code et vérifié sur deux vrais serveurs, 1.8.8 et
26.1.2) :

- les compteurs, le jour et les salles capturées ne se lisent que dans `save.yml`, écrit toutes les
  cinq minutes et à l'arrêt du serveur ;
- **arrêter une partie arrête aussi ces écritures** jusqu'au redémarrage du serveur. La partie
  suivante n'est alors sauvegardée qu'à l'arrêt du serveur, et un plantage ramène l'ancienne. Aucune
  commande ne force une sauvegarde ;
- au démarrage du serveur, il reprend de lui-même la partie que contient ce fichier ;
- chaque mort est écrite aussitôt dans la console, avec le message anglais du jeu ;
- un lancement n'écrit rien dans la console, mais le refus d'un second lancement s'y lit ;
- « X issued server command » est écrit même quand le joueur n'a pas le droit d'utiliser la commande.

## Décision

- **Les scores sont ceux de la dernière sauvegarde, plus les morts entendues depuis**, comptées comme
  le plugin : un kill pour un tueur qui a une équipe, une mort pour la victime, sauf si son tueur n'a
  pas d'équipe.
- **Sans sauvegarde, la partie est comptée depuis son lancement**, avec les équipes enregistrées dans
  l'application. Le jour et les salles capturées restent inconnus, et le bilan le dit. Rien n'est
  deviné.
- **Le bilan est pris juste avant l'arrêt**, que l'ordre vienne de l'application, d'un joueur ou de
  l'onglet Console. Une partie sans mort ni sauvegarde n'en a pas. Si le serveur s'arrête pendant une
  partie, l'onglet propose de garder ses scores. « Rejouer sur la même carte » les garde de lui-même,
  car la restauration les effacerait.
- **Un lancement est envoyé deux fois.** Le plugin refuse le second (« La partie est déjà
  commencée. »), ce qui confirme le premier aussitôt. Il fallait auparavant attendre la première
  sauvegarde, jusqu'à cinq minutes.
- **Un ordre tapé en jeu est vérifié par une question sans effet**, `fk team chestsRoom offset 99`. Le
  plugin répond soit que la partie est commencée, soit que la valeur est trop grande (il accepte de 1
  à 10). Une réponse contraire à ce que l'application savait prouve que l'ordre a été exécuté. Un
  joueur sans le droit ne change donc rien.
- **Le maître du jeu désigne le gagnant.** L'application propose une équipe seulement si toutes les
  autres salles ont été capturées, d'après la sauvegarde. Le résultat peut être annoncé dans le chat.
- **Après une partie arrêtée, l'application conseille de redémarrer le serveur** avant la suivante,
  sans l'imposer.
- **« Rejouer sur la même carte » ne ramène pas une ancienne partie.** Si une partie a été arrêtée puis
  une autre lancée sans redémarrer, la sauvegarde « Avant la partie » contient encore la première, que
  le plugin reprendrait au démarrage. L'application l'arrête dès que le serveur est prêt, avec la
  commande du plugin : son fichier n'est jamais modifié à la main. D'ici là, elle ne la montre pas.
- Les bilans sont dans la base de MineControl (table `fk_reports`). Les trente derniers sont affichés.

## Écarté

- **Un plugin compagnon** : il faudrait le maintenir de la 1.8 aux versions récentes.
- **Les compteurs de Minecraft** (statistiques, objectifs du tableau des scores) : ils comptent aussi
  les morts d'avant la partie et ne connaissent ni les équipes ni les salles.
- **Les événements configurables du plugin** : ils lancent des fonctions, absentes en 1.8, et
  demandent de changer sa configuration.
- **Redémarrer le serveur automatiquement** après une partie : des joueurs peuvent encore y être.

## Conséquences

- Une capture n'apparaît qu'à la sauvegarde suivante du plugin. Si la partie s'arrête avant, il manque
  la dernière capture : le maître du jeu désigne le gagnant de toute façon.
- Une équipe modifiée en jeu pendant une partie non sauvegardée est comptée telle que l'application la
  connaît.
- L'export d'un serveur ne contient pas ses bilans.
- Tout dépend des messages du plugin, en français et en anglais. S'ils changent, les scores s'arrêtent
  à la dernière sauvegarde et l'état de la partie est de nouveau confirmé par elle.
