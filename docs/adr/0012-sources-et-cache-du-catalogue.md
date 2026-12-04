# 0012 – Sources et cache du catalogue

- **Statut** : acceptée — 2026-12-04
- **Précise** : [ADR 0009](0009-catalogue-des-versions.md)

## Contexte

L'ADR 0009 décide ce que le catalogue montre. Il reste à fixer d'où viennent
les données, comment elles sont vérifiées et ce qui se passe hors ligne.

## Décision

- **Sources officielles uniquement**, en HTTPS, vers une liste fermée d'hôtes
  (`piston-meta.mojang.com`, `launchermeta.mojang.com`, `fill.papermc.io`). Une
  redirection vers un autre hôte est refusée. Les réponses sont limitées à
  16 Mo.
  - Mojang : `version_manifest_v2.json`, puis la fiche de chaque version (lien
    du serveur, sha1, version de Java).
  - Paper : service Fill v3 (`/v3/projects/paper`). L'ancienne API v2 est
    arrêtée.
- **Identification** : `User-Agent: MineControl/<version>
  (https://github.com/Lenular91/MineControl)`, car Paper exige un moyen de
  contact. Choix validé par le propriétaire du dépôt.
- **Cache dans `cache/`** (un fichier JSON par document, écrit de façon
  atomique) :
  - liste Mojang et données Paper : 1 heure ;
  - fiches de version Mojang : sans limite, car elles ne changent jamais. Leur
    sha1, publié dans la liste, est vérifié au téléchargement ;
  - hors ligne, la dernière copie est servie et signalée (`stale`). Sans copie,
    l'API répond 503 `source_unreachable`.
- **Règles de classement** (sur les dates de sortie du manifeste, pas sur les
  noms de version) :
  - avec serveur : à partir de la 1.2.5 ; les alphas et bêtas n'en ont pas ;
  - snapshot : tout ce que Mojang classe ainsi (pré-versions, release
    candidates, versions du 1er avril) ;
  - historique : sortie avant la 1.8 ;
  - Log4Shell : sortie après la 1.6.4 et avant la 1.18.1, bornes volontairement
    larges ;
  - Java : celui de la fiche Mojang, 8 si elle ne le précise pas.
- **Paper** : seuls les builds `STABLE` sont proposés ; les builds alpha et
  bêta sont comptés, jamais installés. Si Paper est injoignable, sa
  disponibilité est « inconnue » et la liste Mojang reste affichée.

## Conséquences

- Le catalogue fonctionne hors ligne après un premier chargement.
- Les tests n'utilisent jamais le réseau : les sources sont simulées
  (`httpx2.MockTransport` côté backend, `page.route` côté Playwright).
- SHA-1 est la seule empreinte publiée par Mojang : elle détecte une
  corruption, HTTPS garantit la provenance. Les fichiers Paper ont un sha256.
- Les seuils (1.2.5, 1.6.4, 1.8, 1.18.1) sont des identifiants de versions
  existantes. Si l'un d'eux disparaissait du manifeste, le marquage
  correspondant serait désactivé plutôt que faux.
- Le téléchargement des fichiers serveur et la vérification de leur empreinte
  viendront avec l'installation (phase 7).
