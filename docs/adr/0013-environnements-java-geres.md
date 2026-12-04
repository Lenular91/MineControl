# 0013 – Environnements Java gérés par MineControl

- **Statut** : acceptée — 2026-12-04
- **Précise** : [ADR 0008](0008-java-adoptium.md)

## Contexte

L'ADR 0008 décide d'installer Java Temurin depuis Adoptium. Il reste à fixer
quels Java les serveurs utilisent, comment choisir la version, et comment
installer et supprimer un environnement sans risque.

En pratique, Adoptium ne publie des JRE Windows que pour les versions LTS
(8, 11, 17, 21, 25). Il n'en existe aucun pour Java 16, demandé par
Minecraft 1.17.

## Décision

- **Seuls les Java installés par MineControl** sont utilisés par les
  serveurs, dans `runtimes/<id>/`. Les Java déjà présents sur la machine sont
  détectés et affichés pour information. Ils ne sont jamais utilisés ni
  modifiés. Choix validé par le propriétaire du dépôt.
- **Choix de la version** : on prend le Java requis, c'est-à-dire le plus
  élevé entre celui de la fiche Mojang et le minimum de Paper. MineControl
  utilise ensuite **la plus petite LTS supérieure ou égale** à ce Java requis :
  - 16 devient 17 ;
  - 8 reste 8, car les anciennes versions ne fonctionnent pas toujours avec
    un Java plus récent.

  Si Adoptium est injoignable, la liste connue (8, 11, 17, 21, 25) sert de
  repli.
- **Détection sans exécution** : la version est lue dans le fichier `release`
  de chaque Java. Les emplacements parcourus sont :
  - `JAVA_HOME` et `PATH` ;
  - le registre Windows (machine et utilisateur) ;
  - `Program Files` et `%LOCALAPPDATA%\Programs`.
- **Installation** : le JRE `.zip` le plus récent de la LTS demandée, pour
  l'architecture de la machine. Elle se déroule ainsi :
  1. téléchargement depuis GitHub uniquement (`github.com` et ses hôtes de
     fichiers), en HTTPS. Les redirections sont vérifiées une à une. La taille
     est bornée par celle qu'annonce Adoptium, et l'espace disque est vérifié
     avant de commencer ;
  2. vérification du **SHA-256** publié par Adoptium ;
  3. extraction dans un dossier temporaire, avec deux protections :
     - contre la traversée de chemin (zip-slip) ;
     - contre les archives démesurées : 20 000 fichiers et 1 Go au plus ;
  4. contrôle du résultat : `bin\java.exe` doit exister et le fichier
     `release` doit annoncer la bonne version ;
  5. renommage final, qui est atomique. En cas de verrou d'antivirus, il est
     retenté pendant 5 s.

  Un Java n'apparaît donc qu'une fois complet. Les restes d'une installation
  interrompue sont supprimés au démarrage suivant.
- **Tâches en arrière-plan** : deux installations au plus en parallèle. Leur
  progression (téléchargement, vérification, extraction) est gardée en
  mémoire et interrogée par l'interface. Une installation peut être annulée.
  Après un redémarrage, les installations en cours sont perdues.
- **Suppression** : il faut une confirmation, c'est-à-dire répéter
  l'identifiant (`?confirm=<id>`). Le dossier est d'abord mis à l'écart, puis
  supprimé. Un Java en cours d'utilisation est refusé (409 `runtime_in_use`).
  Les installations (`java.installed`) et les suppressions (`java.removed`)
  sont inscrites au journal des événements.
- **Installation à la demande** : en phase 6, c'est l'utilisateur qui lance
  l'installation depuis la page Java. La fiche d'une version indique quel
  Java elle utilisera et s'il est déjà installé.

## Conséquences

- Un serveur tourne toujours sur un Java connu, vérifié et à jour, quel que
  soit l'état de la machine.
- Ce qui est téléchargé n'est jamais exécuté pendant l'installation. Rien de
  ce qui est détecté n'est jamais exécuté.
- Plusieurs Minecraft partagent le même Java (un par LTS). Le premier
  lancement d'un serveur demandera au plus une installation.
- Reste pour la phase 7 :
  - proposer l'installation du Java manquant à la création d'un serveur ;
  - la règle de pare-feu propre à chaque `java.exe` géré.
