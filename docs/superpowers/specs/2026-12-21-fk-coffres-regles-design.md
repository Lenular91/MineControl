# Fallen Kingdom : coffres à crocheter sur la carte et règles complètes

## Intention

Le maître du jeu prépare ses coffres à crocheter avant ou pendant une partie,
sans chercher de coordonnées ni taper de commandes. Il pose un coffre en jeu,
le déclare depuis MineControl, le retrouve sur la carte, s'y téléporte et
remplit son contenu depuis l'application avec une interface proche de
Minecraft. Il veut aussi voir toutes les règles du plugin avec leur valeur
réelle : le mot « Plugin » ne lui dit rien.

Le coffre de ravitaillement de la phase 40 ne lui sert pas : il disparaît.

## Objectifs

1. **Déclarer un coffre** : formulaire actuel (nom, jour d'ouverture, durée de
   crochetage, « Envoyer le lien »). Le maître du jeu vise le coffre en jeu et
   clique le lien `/fk chests add`.
2. **Voir les coffres** : la carte de l'onglet Événements affiche un marqueur
   par coffre à crocheter du monde actif, et une liste à côté (nom, jour,
   durée, X Y Z, état verrouillé ou ouvert). Clic sur un marqueur ou une ligne :
   zoom et ouverture du coffre.
3. **Se téléporter** : bouton par coffre, envoie le maître du jeu au-dessus du
   coffre (`tp <maître> x+0.5 y+1 z+0.5`). Exige le maître du jeu connecté.
4. **Ouvrir un coffre** : fenêtre avec la grille de 27 cases du coffre, les
   icônes et quantités des objets, comme dans Minecraft.
5. **Remplir un coffre** : sous la grille, un sélecteur façon mode créatif
   (recherche, catégories, icônes). Clic ou glisser vers une case, quantité,
   vider une case, puis « Enregistrer ». Refus si le coffre a changé en jeu
   depuis l'ouverture.
6. **Règles complètes** : toutes les règles du plugin, chacune avec sa valeur
   actuelle lue dans la sauvegarde du plugin. Une règle non modifiée par
   MineControl porte « valeur du plugin » à côté de la vraie valeur.

## Non-objectifs

- Coffres doubles comme une seule grille : on édite les 27 cases du bloc
  déclaré au plugin.
- Édition d'objets enchantés ou personnalisés : affichés « protégés »,
  jamais modifiés.
- Contenu des coffres sur un serveur arrêté (les fichiers de région ne sont
  jamais écrits).
- Édition des potions interdites (le plugin passe par une interface en jeu) :
  affichage seul.

## Anti-objectifs

- Redistribuer des images ou textes de Mojang : les icônes et noms sont lus
  sur le PC de l'utilisateur, à la demande, jamais copiés dans le dépôt ni
  dans l'installateur.
- Modifier un monde hors du jeu, ou écraser un coffre que quelqu'un vient de
  remplir en jeu.
- Installer un plugin maison sur le serveur.

## Approches

- **A. Module Paper MineControlFK (phase 42 de Codex)** : un plugin maison
  observe les commandes et lit ou écrit les inventaires. Inconvénients :
  installation serveur arrêté, compilé contre des déclarations recopiées,
  jamais essayé sur un vrai Paper, Paper 1.18+ seulement.
- **B. Sauvegarde du plugin et commandes Minecraft standard (retenue)** : la
  liste des coffres vient de `plugins/FallenKingdom/save.yml`
  (`LockedChestsManager.LockedChests`, déjà relu par MineControl). Le contenu
  se lit avec `data get block` et s'écrit avec `item replace block`, envoyés à
  la console. Rien à installer. Lecture du contenu en 1.17+ seulement, zone
  chargée requise.
- **C. Lecture des fichiers de région** : contenu lisible serveur arrêté, mais
  pas d'écriture sûre et un contenu en retard pendant la partie. Écartée.

L'utilisateur a validé B et le retrait du module.

## Conception

### Liste des coffres (backend)

- Lecture de `LockedChests` dans la sauvegarde du plugin : clé, monde, x, y, z,
  état (`LOCKED`, `UNLOCKED`…), durée, jour, nom. Seuls les coffres du monde
  actif sont renvoyés. Valeurs validées (entiers bornés, nom 1 à 32 caractères
  imprimables), entrées invalides ignorées.
- Le plugin écrit sa sauvegarde après chaque changement ou périodiquement :
  la liste peut avoir quelques secondes de retard. Bouton « Actualiser ».
- Route : `GET /servers/{id}/fk/chests`.

### Contenu d'un coffre (backend)

- Serveur en marche, Minecraft 1.17 ou plus, sinon refus explicite.
- **Lecture** : `data get block X Y Z Items`. Réponse attendue sur la console :
  `X, Y, Z has the following block data: [...]`. Erreurs connues : bloc sans
  inventaire, position non chargée. Une seule requête de coffre à la fois par
  serveur (verrou), délai 3 s.
- **Analyse** : sous-ensemble SNBT (liste de composés `Slot`, `id`, `count`
  ou `Count` avant 1.20.5). Tout objet avec `components` ou `tag` devient
  « protégé ». Toute réponse inattendue : refus, jamais d'écriture partielle.
- **Écriture** : `PUT` avec le jeton d'ouverture et 27 cases. Relecture
  préalable : si le contenu diffère de l'ouverture, refus « coffre modifié en
  jeu ». Puis une commande `item replace block X Y Z container.N with
  minecraft:<id> <n>` (ou `minecraft:air`) par case changée, cases protégées
  jamais touchées. Relecture finale renvoyée à l'interface.
- Identifiants d'objets : `^[a-z0-9_]{1,64}$` et présents dans le catalogue
  de la version. Quantité 1 à la taille de pile connue (64 par défaut, 16 ou 1
  pour les familles connues) ; un refus du serveur est remonté tel quel.
- Routes : `POST /servers/{id}/fk/chests/{key}/open`, `PUT
  /servers/{id}/fk/chests/{key}`, `POST /servers/{id}/fk/chests/{key}/tp`.

### Catalogue et icônes (backend)

- Recherche du client Minecraft de la version du serveur, dans cet ordre :
  `%APPDATA%\ModrinthApp\meta\versions\<version>*\*.jar`, puis
  `%APPDATA%\.minecraft\versions\<version>\<version>.jar`. Lecture seule du
  ZIP, chemins construits par MineControl, jamais fournis par l'interface.
- Objets : `assets/minecraft/models/item/*.json` (et `items/*.json` pour les
  versions récentes). Icône : `layer0` des modèles d'objet, sinon la texture
  principale du modèle de bloc parent (`all`, `side`, `front`, `top`, puis la
  première).
- Noms français : `fr_fr.json` retrouvé par l'index d'assets du lanceur ;
  sinon `en_us.json` du client ; sinon l'identifiant.
- Catégories (choix de conception) : Construction, Outils, Combat, Nourriture,
  Ressources, Redstone, Divers, par règles simples sur les identifiants, plus
  la recherche.
- Routes : `GET /fk/items?version=` (liste, noms, catégories, pile) et
  `GET /fk/items/{version}/{id}.png` (cache mémoire borné). Sans client :
  catalogue par identifiants, cases colorées avec le nom.

### Interface

- **Événements** : la carte avec les marqueurs de coffres, la liste à côté,
  le formulaire de déclaration au-dessus. Les annonces en jeu restent.
- **Fenêtre du coffre** : titre (nom, jour, durée, X Y Z), grille 3 × 9 avec
  icônes et quantités, puis le sélecteur créatif. Boutons « Se téléporter »,
  « Relire », « Enregistrer ». Messages : zone non chargée (« approchez-vous
  ou téléportez-vous »), serveur arrêté, version trop ancienne.
- **Règles** : toutes les règles par groupe, valeur actuelle visible, mention
  « valeur du plugin » si MineControl ne la change pas. Ajouts : limite
  verticale, préfixe du chat global, pause automatique, creepers chargés
  (trois valeurs), blocs autorisés (liste), potions interdites (lecture),
  réglages des salles des coffres (lecture). Durée du jour en minutes.
  Sauvegarde illisible : « valeur inconnue, démarrez le serveur une fois ».

### Retraits

- Coffre de ravitaillement : service, routes `/fk/prize`, interface, tests,
  documentation. Les annonces et les étapes du calendrier restent.
- Module MineControlFK : `paper/`, `scripts/build_fk.py`, `fk_steward.py`,
  lignes des lanceurs et de l'installateur, routes, `FkSteward.tsx`, lecture
  `MCFK` du suivi console. L'éditeur et le catalogue de Codex sont réutilisés.

## Laissé au constructeur

Découpage des composants, forme exacte des réponses d'API, règles précises
des catégories et des tailles de pile, présentation de la liste à côté de la
carte.

## Risques et vérifications

- Format exact des réponses `data get` sur Paper 1.21.1 : à vérifier sur le
  serveur de test avant d'écrire l'analyseur définitif.
- Retard d'écriture de `save.yml` : constaté immédiat sur le serveur de test,
  à surveiller.
- Coffre ouvert par un joueur pendant l'écriture : la relecture préalable
  détecte un changement déjà fait ; un changement simultané reste possible et
  sera visible à la relecture finale.
