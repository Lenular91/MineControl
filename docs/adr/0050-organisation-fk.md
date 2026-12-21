# 0050. Parcours FK après création et coffres à crocheter

## Contexte

Le format d’une partie peut changer après l’installation du serveur. Le monde,
la répartition, les bases et les règles doivent pouvoir évoluer séparément.
La console de FallenKingdom ne fournit pas un inventaire éditable des coffres
à crocheter. Sa sauvegarde `plugins/FallenKingdom/save.yml` liste en revanche
ces coffres et toutes les règles.

## Décisions

- L’assistant installe un serveur Paper sans équipe. Le panneau FK commence
  par le choix du format. Les parties existantes restent utilisables sans
  format imposé. Le lancement d’un format explicite demande que la dernière
  composition ait été envoyée. Une seconde préparation préserve les équipes
  inchangées et retire les affectations devenues obsolètes.
- Le serveur arrêté télécharge uniquement des sources prédéfinies du
  catalogue. Les redirections sont refusées. L’import limite les tailles et
  réutilise la sélection de fichiers du monde. Les cartes restent chez leurs
  auteurs. L’utilisateur peut toujours importer son ZIP.
- Une référence locale de terrain utilise un identifiant opaque dans le
  répertoire des sauvegardes. La remise à zéro ouvre un dossier distinct.
  La migration 0024 associe aux nouvelles sauvegardes locales les réglages
  FK en base. Les fichiers internes du plugin restent sous son contrôle.
- Le module Paper MineControlFK, proposé d’abord, est retiré avec son script
  de compilation. MineControl lit la liste des coffres dans `save.yml`
  (lecture seule, `yaml.safe_load`, taille et coordonnées bornées) et ne
  modifie aucun fichier du plugin.
- Le contenu passe par les commandes vanilla de la console :
  `data get block X Y Z Items` pour lire et `item replace block X Y Z
  container.N with minecraft:id n` pour écrire (Minecraft 1.17 et plus).
  Une seule requête de coffre à la fois par serveur, avec une attente de
  trois secondes. Seules les lignes de la console du serveur au format exact
  de la réponse sont acceptées, jamais le chat d’un joueur.
- L’enregistrement relit le coffre et refuse toute différence avec la
  lecture précédente (jeton propre au coffre). Seules les cases modifiées
  sont écrites. Les objets avec composants ou étiquettes sont protégés.
  Les identifiants suivent `[a-z0-9_]{1,64}` et les quantités vont de 1 à 99.
- La téléportation vers un coffre vise le maître du jeu connecté.
- Le catalogue d’objets et les icônes viennent du client Minecraft local
  (Modrinth puis launcher officiel) de la version du serveur. Les noms
  français passent par l’index des ressources du client. Aucun fichier de
  Mojang n’est inclus dans le dépôt, l’installateur ou les tests.
- Les règles affichées sont celles que le plugin a enregistrées. La limite
  verticale devient modifiable (`fk rules verticalLimit`). Le préfixe du
  chat, les blocs autorisés, les potions interdites et la salle des coffres
  restent en lecture seule.

## Vérifications manuelles avant publication

1. Utiliser le profil d’aperçu et un serveur de test. Vérifier les ZIP
   disponibles et la solution d’import manuel quand un hébergeur intervient.
2. Sur Paper, vérifier le format réel de `data get block`, l’ouverture d’un
   coffre vide, une zone déchargée et un coffre modifié entre la lecture et
   l’enregistrement.
3. Contrôler dans le chat la pose manuelle des bases et le verrouillage réel
   du coffre, puis restaurer le serveur à l’arrêt et comparer les réglages.
4. Garder les coffres admin physiques hors du parcours tant qu’une exclusion
   des salles des coffres n’a pas été démontrée.
