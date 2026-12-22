# 0044 - Préférences locales de l’interface

Décision du 18 décembre 2026 pour la phase 36. Remplacée en partie par
l’[ADR 0057](0057-theme-hanami.md) : Hanami devient le thème par défaut et les
choix passent sous `minecontrol.appearance.v2`.

## Portée

Le menu **Paramètres** mène à `/settings`. La personnalisation concerne
l’affichage du client. L’utilisateur peut ainsi garder une console aérée
sur son téléphone et un tableau de bord compact sur son ordinateur.
L’API, les autorisations, les réglages Minecraft et la base restent inchangés.

## Stockage

Le navigateur conserve les choix sous `minecontrol.appearance.v1` dans
`localStorage`. La fenêtre WebView2 utilise déjà un stockage persistant par
profil. Le port distinct de l’aperçu sépare les préférences dans le navigateur.
La lecture précède le premier rendu React. Le schéma limite chaque propriété
à des valeurs connues et utilise la première comme valeur par défaut. Un
champ invalide laisse les autres intacts. Le signal `storage` synchronise les
onglets de la même origine. Un refus de stockage laisse la session utilisable.

## Affichage

Les quatre illustrations originales en pixel art sont livrées avec l’interface
dans `public/themes`. Les couleurs des indicateurs de santé et les séries
des graphiques gardent leur sens quel que soit l’accent. La commande
`npm run check:contrast` vérifie chaque combinaison de thème et d’accent,
y compris le contraste des courbes avec le fond de la carte. Le graphique
du tableau de bord, sa légende et son infobulle distinguent aussi les séries
par le tracé, continu pour le processeur et en pointillés pour la mémoire.
La préférence système de réduction des animations reste prioritaire.

Les alertes de récupération et le profil d’essai restent visibles même si
les blocs de mesures sont masqués. Le masquage de l’adresse et du chemin
vise deux cartes précises. Les données restent disponibles dans l’API,
et l’action de copie conserve sa fonction. La réinitialisation est confirmée
car elle réaffiche ces informations.
