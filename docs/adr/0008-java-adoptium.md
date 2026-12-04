# 0008 – Java Temurin (Adoptium)

- **Statut** : acceptée, implémentée (phase 6) — 2026-12-04
- **Précisée par** : [ADR 0013](0013-environnements-java-geres.md) (Java gérés
  uniquement, choix de la LTS, installation sûre)

## Décision

MineControl détecte les environnements Java installés et installe
automatiquement, depuis l'API Adoptium avec vérification des empreintes, la
version requise par chaque version de Minecraft. Ces environnements sont
installés dans `runtimes/`.

| Minecraft | Java minimum |
|---|---|
| 26.x | 25 |
| 1.20.5 – 1.21.x | 21 |
| 1.18 – 1.20.4 | 17 |
| 1.17 | 16 |
| ≤ 1.16.5 | 8 |

Pour Paper, c'est la version minimale indiquée par son API (Fill v3) qui fait
foi.

## Conséquences

L'utilisateur n'a rien à installer lui-même. Chaque `java.exe` géré a besoin de
sa propre règle de pare-feu.
