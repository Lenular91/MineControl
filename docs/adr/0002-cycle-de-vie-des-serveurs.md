# 0002 – Les serveurs s'arrêtent avec MineControl

- **Statut** : acceptée, implémentée (phase 7) — 2026-12-04
- **Précisée par** : [ADR 0014](0014-creation-et-cycle-de-vie-des-serveurs.md)
  (arrêt forcé confirmé, orphelins, fermeture de MineControl)

## Contexte

Les serveurs Minecraft sont des processus Java lancés par le backend. Deux
options : (A) ils vivent et meurent avec MineControl ; (B) ils continuent sans
lui, ce qui impose de se reconnecter à leur console.

## Décision

Option A.

- **Arrêt normal de MineControl :** le backend envoie `stop` à chaque serveur
  actif et attend qu'il se termine avant de quitter. Le crochet prévu est la
  phase d'arrêt du `lifespan`.
- **Démarrage après un plantage :** MineControl détecte les processus orphelins
  grâce au couple PID + heure de création enregistré, et les signale.

## Conséquences

- Pas d'arrêt brutal tant qu'un arrêt propre est possible : on ne risque pas de
  corrompre un monde.
- Fermer MineControl arrête les serveurs. L'interface devra le dire clairement.
- Un orphelin n'est jamais tué automatiquement : l'utilisateur décide.
