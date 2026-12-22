# MINECONTROL

## Cahier des charges technique et fonctionnel

**Version 1.0 – Décembre 2026**

---

## 1. Présentation

MineControl est une application web locale permettant de créer, lancer, administrer et surveiller plusieurs serveurs Minecraft depuis une interface centralisée.

L'application est destinée initialement à Windows 11 et fonctionne sur la machine de l'utilisateur.

L'objectif est de proposer une alternative simple et moderne aux interfaces classiques de gestion de serveurs, avec une expérience utilisateur soignée et des fonctionnalités avancées.

## 2. Objectifs

- Centraliser la gestion de plusieurs serveurs Minecraft.
- Faciliter leur création et leur configuration.
- Permettre le démarrage et l'arrêt à la demande.
- Administrer les serveurs sans utiliser constamment le terminal.
- Surveiller les performances en temps réel.
- Permettre aux amis de rejoindre les serveurs via Internet.
- Prévoir une architecture évolutive vers l'hébergement distant.

## 3. Identité graphique et expérience utilisateur

Direction artistique : hybride entre interface professionnelle et esthétique gaming.

Principes :

- Interface sombre par défaut.
- Thème Hanami par défaut : nuit indigo et prune, rose des cerisiers.
- Autres thèmes et couleurs d'accent au choix.
- Accents lumineux discrets.
- Navigation latérale.
- Cartes statistiques modernes.
- Graphiques interactifs.
- Animations discrètes.
- Interface responsive.
- Typographie lisible et hiérarchie visuelle cohérente.

L'interface doit évoquer un véritable panneau d'administration professionnel, pas un site gaming surchargé.

## 4. Fonctionnalités

### P0 – MVP

**Gestion des serveurs**

- Création et suppression.
- Modification des paramètres.
- Démarrage, arrêt et redémarrage.
- Gestion de plusieurs instances.
- États détaillés des processus.
- Gestion des dossiers de serveurs.

**Création**

- Sélection de la version Minecraft.
- Sélection du type : Vanilla et Paper.
- Configuration RAM.
- Configuration du nombre de joueurs.
- Configuration du mode de jeu et de la difficulté.
- Configuration du port.
- Téléchargement et installation automatiques.
- Gestion de l'EULA.

**Versions**

- Catalogue dynamique des versions Minecraft.
- Releases et anciennes versions disponibles.
- Possibilité d'indiquer les snapshots séparément.
- Compatibilité Java adaptée à chaque version.
- Disponibilité des builds selon le type de serveur.

**Dashboard**

- Nombre de serveurs.
- Serveurs actifs.
- Joueurs connectés.
- RAM utilisée.
- CPU utilisé.
- Événements récents.
- État des instances.

**Console**

- Logs en temps réel.
- Commandes Minecraft.
- Historique des commandes.
- Communication WebSocket.
- Gestion des erreurs.

**Monitoring**

- CPU du processus.
- RAM du processus.
- RAM maximale.
- Nombre de joueurs.
- Uptime.
- TPS lorsque la mesure est disponible.

### P1 – Administration avancée

- Gestion des joueurs.
- Whitelist.
- Bannissements.
- Opérateurs.
- Gestion des plugins.
- Gestion des fichiers.
- Modification des configurations.
- Sauvegardes manuelles.
- Sauvegardes automatiques.
- Restauration des mondes.

### P2 – Extensions

- Fabric, Forge, NeoForge et Purpur.
- Gestion avancée des mods.
- Assistant IA d'analyse des logs.
- Diagnostic des problèmes.
- Recommandations d'optimisation.
- Gestion de plusieurs machines.
- Support VPS.
- Gestion multi-utilisateurs.

## 5. Technologies

### Frontend

- React
- TypeScript
- Vite
- Tailwind CSS
- shadcn/ui
- Recharts
- Zustand si nécessaire pour l'état global.

### Backend

- Python
- FastAPI
- Pydantic
- SQLAlchemy
- SQLite
- WebSockets
- psutil
- asyncio

### Infrastructure

- Windows 11
- Java Runtime
- Git
- GitHub Actions
- Pytest
- Playwright

Docker n'est pas obligatoire pour le MVP. Les serveurs seront lancés comme processus Java natifs.

## 6. Architecture

Le frontend communique avec FastAPI via REST et WebSockets.

FastAPI assure :

- La gestion des instances.
- Le téléchargement des logiciels serveur.
- Le contrôle des processus Java.
- La communication avec les consoles.
- La collecte des statistiques.
- La gestion des données persistantes.

SQLite conserve les informations de configuration et d'administration.

Les mondes, plugins, logs et sauvegardes sont stockés séparément dans le répertoire de données de MineControl.

## 7. Organisation des données

Répertoire proposé :

MineControlData/

- database/
- servers/
- backups/
- logs/
- cache/

Chaque serveur dispose de son propre répertoire isolé.

Les données utilisateur ne doivent jamais être stockées dans le repository Git.

## 8. Sécurité

- API liée exclusivement à 127.0.0.1 par défaut.
- Validation des entrées backend.
- Protection contre les traversées de chemins.
- Exécution des processus sans shell arbitraire.
- Validation des commandes autorisées.
- Contrôle des ports.
- Vérification des téléchargements.
- Confirmation avant suppression ou restauration.
- Protection des secrets.
- Aucune exposition de l'interface d'administration sur Internet dans le MVP.

Les amis accèdent uniquement au serveur Minecraft, pas au panneau d'administration.

## 9. Accès Internet

Les serveurs peuvent être accessibles depuis le réseau local ou Internet.

L'application doit expliquer :

- L'adresse locale.
- Le port du serveur.
- La configuration du pare-feu Windows.
- La redirection du port sur le routeur.
- Les limites éventuelles du CGNAT.

La configuration réseau doit rester facultative pour les serveurs privés locaux.

## 10. Critères d'acceptation du MVP

Le MVP est validé lorsque l'utilisateur peut :

1. Lancer MineControl depuis Windows.
2. Accéder au dashboard depuis son navigateur.
3. Créer un serveur Vanilla.
4. Créer un serveur Paper compatible.
5. Choisir une version disponible.
6. Démarrer et arrêter un serveur.
7. Consulter les logs en direct.
8. Envoyer des commandes.
9. Consulter les statistiques.
10. Retrouver ses serveurs après redémarrage de MineControl.
11. Arrêter proprement les serveurs.
12. Jouer depuis un autre ordinateur sur le réseau local.

## 11. Principes de développement

- Architecture modulaire.
- Typage strict côté frontend.
- Validation des données côté backend.
- Tests automatisés.
- Documentation maintenue.
- Commits Git réguliers.
- Pas de code dupliqué inutilement.
- Pas de fonctionnalités fictives.
- Pas de données statistiques simulées présentées comme réelles.
- Aucune fonctionnalité déclarée terminée sans test.

## 12. Évolutivité

Le projet doit être conçu pour permettre ultérieurement :

- Une interface desktop Windows.
- Une gestion distante par agents.
- Une architecture multi-machines.
- Plusieurs utilisateurs.
- Une gestion plus poussée des permissions.
- L'intégration d'assistants IA.

**Priorité absolue : livrer un gestionnaire local fonctionnel avant de développer les extensions.**
