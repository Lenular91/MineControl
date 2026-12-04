# 0009 – Catalogue des versions

- **Statut** : acceptée, implémentée en phase 5 ([ADR 0012](0012-sources-et-cache-du-catalogue.md)) — 2026-12-04

## Décision

Le catalogue liste toutes les versions du manifeste officiel de Mojang qui ont
un serveur (à partir de 1.2.5), en distinguant :
- releases et snapshots ;
- versions historiques (anciennes, sans support) ;
- versions vulnérables : Log4Shell touche 1.7 à 1.18.0, ce qui demande un
  avertissement et les mesures de protection documentées ;
- versions indisponibles pour une implémentation donnée (Paper ne couvre pas
  tout).

Les téléchargements sont vérifiés par empreinte (sha1 pour Mojang, sha256 pour
Paper). L'EULA n'est jamais acceptée automatiquement.

## Conséquences

L'utilisateur voit tout, sans qu'on lui présente une version risquée ou
indisponible comme les autres.
