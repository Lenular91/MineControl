# 0066 - Java des paquets Linux

- **Précise** : [ADR 0013](0013-environnements-java-geres.md), pour Linux seulement

## Contexte

Adoptium a mis son API hors ligne en décembre 2026, le jour de l'installation du mini PC. Sans elle,
MineControl ne pouvait installer aucun Java, donc lancer aucun serveur. Debian fournit pourtant
OpenJDK 21 et 25, signés et mis à jour par le système.

## Décision

- **Un choix de l'utilisateur, jamais un repli automatique.** Il installe le paquet avec `apt`, puis
  clique sur « Utiliser » dans la page Java. Le service n'a pas les droits pour lancer `apt`, et ne les
  aura pas : la page affiche la commande.
- **Utilisé sur place**, dans `/usr/lib/jvm`, sans copie. Une copie ne recevrait plus les corrections de
  sécurité. La version est relue à chaque fois.
- **Une fiche sans chemin.** `runtimes/system-java-<version>/minecontrol-runtime.json` ne contient que la
  version et la date. L'API ne reçoit que la version. Rien ne peut donc mener les serveurs vers un autre
  programme.
- **Seul root a pu l'écrire** : `/usr/lib/jvm`, le dossier de ce Java, `bin` et `java` doivent appartenir
  à root et n'être modifiables par personne d'autre. Les liens qui sortent de `/usr/lib/jvm` sont ignorés.
- **LTS seulement**, comme pour Adoptium. Un Temurin de la même version reste installable ensuite : le
  dernier choisi sert.
- « Ne plus utiliser » retire la fiche, jamais le paquet.

## Conséquences

- Si le paquet est désinstallé, ce Java disparaît de la liste et les serveurs demandent à nouveau Java.
- Après une mise à jour du paquet, il faut redémarrer les serveurs pour en profiter.
- Rien ne change sous Windows : les Java détectés y restent affichés pour information.
