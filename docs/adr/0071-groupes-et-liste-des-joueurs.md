# 0071 - Groupes de joueurs et liste des joueurs des mini-jeux

- **Complète** : [ADR 0053](0053-mini-jeux.md) (un cinquième plugin), [ADR 0054](0054-panneau-soiree.md)
  (la mise à jour peut ajouter un plugin) et [ADR 0063](0063-salles-et-tailles.md) (le choix de la salle)

## Contexte

Trois retours sur le serveur de mini-jeux :

- la liste des joueurs (touche Tab) s'affichait par-dessus les bandeaux du haut de l'écran, et les deux
  devenaient illisibles ;
- son titre disparaissait dans chaque jeu. Akropolis efface l'en-tête quand un joueur quitte le monde du
  hub, et ce réglage vaut pour toutes ses fonctions à la fois ;
- seul l'administrateur pouvait emmener des amis ensemble dans un jeu, depuis l'onglet Soirée.

## Décision

### La liste des joueurs

- **Un plugin de plus, TAB**, publié sur Modrinth et installé à une version fixée, comme les quatre autres. Seuls
  l'en-tête et le pied de page sont activés. La liste d'Akropolis est coupée.
- **Une bannière opaque en tête de liste.** Minecraft dessine toujours la liste en haut de l'écran, et
  rien ne permet de la descendre. La bannière, deux lettres d'une police du pack de textures, est donc assez
  haute et assez large pour cacher les bandeaux tant que la touche est appuyée.

### Les groupes

- **`/party`** (ou `/groupe`, `/p`), et l'objet « Jouer en groupe » du hub, ouvrent un panneau dans le chat :
  on y invite, exclut ou nomme un chef d'un clic. Tout est aussi possible au clavier.
- **Le groupe suit son chef** : quand il entre dans un jeu, les membres présents au hub y vont aussi, dans la même
  salle et sur la même carte. Un membre qui joue ailleurs n'est pas arraché à sa partie, il reçoit un lien.
- **Aux jeux en équipes**, le serveur cherche d'abord une salle qui a de la place pour tout le groupe. S'il tient
  dans une équipe, ses membres sont ensemble ; chacun peut encore changer. Un groupe trop grand
  est réparti dans plusieurs salles.
- **Une déconnexion ne défait pas le groupe** : la place est gardée cinq minutes, et un autre chef est
  tiré au sort si le chef est absent depuis 30 secondes.
- **Tout est dans le datapack**, sans droit d'opérateur. zMenu ne sert qu'à déclarer la commande.
  Le texte tapé est rangé dans une donnée du jeu, puis comparé aux pseudos des joueurs connectés : il
  n'entre dans aucune commande exécutée ensuite.

### Mise à jour d'un serveur existant

« Mettre à jour » installe maintenant les plugins que le serveur n'a jamais eus, avec la même vérification
d'empreinte qu'à la création. Si la suite échoue, ils sont retirés. Un plugin installé autrefois puis supprimé
à la main reste une erreur, comme avant.

## Conséquences

- La première mise à jour vers cette version a besoin d'Internet.
- Les joueurs téléchargent un nouveau pack de textures, toujours sous 120 Ko.
- TAB ne change pas la mémoire occupée après un démarrage : 811 Mo avec, 809 Mo sans.
- Une soirée envoyée depuis MineControl passe avant les groupes, qui restent formés ensuite.
- Les groupes ne survivent pas à un joueur absent plus de cinq minutes, et ne sont pas visibles dans MineControl.
