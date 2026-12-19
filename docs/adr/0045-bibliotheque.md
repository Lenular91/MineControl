# 0045 - Bibliothèque de serveurs

Décision du 19 décembre 2026 pour la phase 37.

## Contexte

La grille fixe réservait trois colonnes même pour un seul serveur.
En présence de plusieurs mondes, le nom et le logiciel suffisaient
rarement à les distinguer. L’accueil donnait leur état sans raccourci de
démarrage.

## Décision

La bibliothèque adapte la grille à la largeur disponible ou affiche une
liste compacte. Les favoris précèdent les autres résultats. Les recherches
et filtres portent sur la liste complète fournie par l’API et disparaissent
quand on quitte la page. Le tri, la vue et la mémorisation des visites
suivent les préférences décrites dans l’[ADR 0044](0044-personnalisation.md).

Chaque navigateur associe à l’identifiant du serveur une entrée
`minecontrol.library.v1.<id>` dans `localStorage`. Elle contient le favori,
la catégorie, la couverture et la date de dernière consultation. Ouvrir
une fiche valide met à jour la date. Les rafraîchissements périodiques et
les changements d’onglet du serveur ne constituent pas une visite.
L’interface ne déduit aucune durée de jeu de cette date.

Les illustrations fournies utilisent le nom d’un thème connu. Le navigateur
décode les images personnelles de 8 Mo maximum, les recadre au centre puis
conserve une copie JPEG de 1 200 × 400 pixels limitée à 240 000 caractères
après encodage. Le navigateur ne charge aucune URL externe indiquée dans ces
choix. Une erreur de quota laisse les données précédentes en place et le
brouillon ouvert. L’événement `storage` synchronise les autres onglets.

Le tableau de bord met en avant la dernière fiche consultée encore présente,
sinon un favori ou le seul serveur disponible. Le raccourci de démarrage
appelle l’action existante sur clic explicite pour un serveur arrêté,
installé, avec licence acceptée, sans relance après incident ni demande
d’ouverture Internet. Le backend reste responsable des contrôles. Les
commandes sensibles de la bibliothèque utilisent les confirmations
existantes.

## Conséquences

Aucune migration, nouvelle route ou modification du monde. Les réglages
sont propres au profil du navigateur et à l’origine. Une suppression réussie
dans la bibliothèque retire le choix correspondant sur ce client. Un autre
appareil peut conserver des choix inutilisés. Ils restent invisibles en
l’absence du serveur et peuvent être effacés dans **Confidentialité**.
Cette action demande confirmation et reste distincte de la remise à zéro
des préférences d’affichage.
