# 0091 - Pictionary

- **Complète** : [ADR 0053](0053-mini-jeux.md)

## Contexte

- Dessiner bloc par bloc est trop lent pour une manche d'une minute et demie.
- Une réponse tapée dans le chat se verrait de tous, et le serveur ne doit jamais exécuter ce qu'un joueur écrit.

## Décision

- **Une toile de 96 blocs sur 56, peinte à distance.** On garde le clic droit enfoncé et le trait suit le regard. Le point visé est calculé à
  chaque instant, puis relié au précédent : un geste rapide ne laisse pas de trous.
- **De vrais outils** : trois pinceaux, un seau, une gomme, un retour en arrière de six gestes et une page blanche. Les couleurs se prennent en
  regardant les pots autour de la toile.
- **Trois mots au choix**, facile, moyen ou difficile, tirés d'une liste de 344. Un mot difficile rapporte plus au dessinateur.
- **On répond avec `/d`.** La réponse passe lettre par lettre dans notre propre table : accents, majuscules et espaces ne comptent pas, et rien de
  ce qui est tapé n'est exécuté. Une réponse proche affiche « Tu chauffes ! », sans la montrer comme telle aux autres.
- **Deux indices**, à 60 et à 30 secondes de la fin. Chacun retire deux points à ceux qui trouvent ensuite : être rapide compte, même à deux.
- **Chacun dessine le même nombre de fois**, deux ou trois tours selon le nombre de joueurs. Qui arrive en cours de partie rejoint l'ordre de passage.
- **Une scène de théâtre de papier** (kamishibai), avec des gradins d'où toute la toile et les indices se voient. La construction s'arrête si une
  place voit mal ou si un joueur apparaît dans un bloc.

## Conséquences

- Il faut être deux. À trois ou plus, la partie est bien plus drôle : l'écran du jeu le dit.
- La première toile, de 40 blocs sur 24, ne permettait que de très petits dessins. Celle-ci a 5 376 cases au lieu de 960, des pinceaux de 1, 3
  et 7 cases, et des gradins plus éloignés pour la voir en entier.
- Le moteur de dessin (`toile.py`) sert aussi au Téléphone dessiné ([ADR 0092](0092-telephone-dessine.md)).
