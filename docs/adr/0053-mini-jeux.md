# 0053 - Serveur de mini-jeux

## Contexte

L'utilisateur veut une soirée de mini-jeux entre amis : un hub commun, puis
le choix d'un jeu depuis un portail. MineControl ne savait créer que des
serveurs de survie, dont le Fallen Kingdom.

## Décision

La création propose deux onglets, « Survie » et « Mini-jeux ». Le second crée
un seul serveur Paper, sans proxy, avec quatre plugins publiés sur Modrinth :

| Plugin | Rôle |
|---|---|
| BattleArena | arènes, attente, départ et fin de partie |
| ArenaSpleef | règles de TNT Run et de Spleef |
| Akropolis | hub : objets, protection, retour en cas de chute |
| zMenu | menu de la boussole |

Le Fallen Kingdom reste un serveur séparé, dans l'onglet « Survie ».

## Ce que contient MineControl

`assets/minigames.zip` est produit par `tools/minigames/build.py`. Il contient
nos réglages et un datapack qui dessine le hub et les arènes, jamais un plugin :
ils sont téléchargés depuis Modrinth et leur empreinte est vérifiée.

- La version de Minecraft (26.1.2) et celle de chaque plugin sont fixées :
  l'ensemble a été essayé avec elles. MineControl modifie les réglages livrés
  dans chaque plugin au lieu de les recopier.
- L'installation est faite en entier ou pas du tout, et peut être relancée. Si
  le datapack est déjà là, elle ne touche plus aux réglages.
- La carte est dessinée au premier démarrage, en une dizaine de secondes.
- Le mode aventure et la difficulté paisible sont imposés. La pré-génération
  n'est pas proposée : le monde est vide autour du hub.
- La liste des jeux vient de l'API (`GET /api/v1/minigames`). Un nouveau jeu
  s'ajoute dans le générateur, sans changer l'interface.

## Pack de textures

L'affichage en pastilles utilise une police et des icônes dessinées pour
MineControl. L'[ADR 0037](0037-partage-des-mods.md) écarte l'envoi de fichiers
depuis le PC : le pack est donc dans `resource-packs/` de ce dépôt public et
les joueurs le téléchargent depuis GitHub. Son nom contient son empreinte. Un
pack déjà publié ne doit pas être supprimé : des serveurs existants l'utilisent.

## Monde

Le hub, les arènes et leurs règles sont dans le datapack du monde. Choisir un
monde qui ne le contient pas est refusé. Une copie du monde reste utilisable.

## Limites

- Une seule version de Minecraft, à faire évoluer avec les plugins.
- Une fois le serveur créé, une nouvelle version de la carte ou des réglages
  ne lui est pas appliquée.
- Les scores ne sont pas enregistrés et ne sont donc affichés nulle part.
