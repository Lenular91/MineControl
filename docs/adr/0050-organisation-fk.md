# 0050. Parcours FK après création et module Paper facultatif

## Contexte

Le format d’une partie peut changer après l’installation du serveur. Le monde,
la répartition, les bases et les règles doivent pouvoir évoluer séparément.
La console de FallenKingdom ne fournit pas un inventaire éditable des coffres
visés par le maître du jeu.

## Décisions

- L’assistant installe un serveur Paper sans équipe. Le panneau FK commence
  par le choix du format. Les parties existantes restent utilisables sans
  format imposé. Le lancement d’un format explicite demande que la dernière
  composition ait été envoyée. Une seconde préparation préserve les équipes
  inchangées et retire les affectations devenues obsolètes.
- Le serveur arrêté télécharge uniquement des sources prédéfinies du
  catalogue. Les redirections sont refusées. L’import limite les tailles et
  réutilise la sélection de fichiers du monde. Les cartes restent chez leurs
  auteurs. L’utilisateur peut toujours importer son ZIP.
- Une référence locale de terrain utilise un identifiant opaque dans le
  répertoire des sauvegardes. La remise à zéro ouvre un dossier distinct.
  La migration 0024 associe aux nouvelles sauvegardes locales les réglages
  FK en base. Les fichiers internes du plugin restent sous son contrôle.
- MineControlFK est une extension indépendante installée explicitement sur
  Paper 1.18+. Elle ne dépend d’aucune classe FallenKingdom. Le script
  `scripts/build_fk.py` utilise le JDK local et des déclarations minimales
  des interfaces publiques Bukkit ou le chemin `MINECONTROL_BUKKIT_API`.
  Le JAR contient uniquement les classes de MineControl et son manifeste.
- L’extension observe la commande de coffre d’un opérateur et mémorise le
  bloc dans son propre répertoire. Elle publie également sa liste de
  matériaux. Les actions passent par la console locale, sans port réseau.
  Les réponses sont associées au serveur, à son exécution et à une requête.
  Les positions et inventaires sont présents dans les journaux. Le relevé
  de position est limité aux écrans concernés. Une erreur retire les repères.
- L’enregistrement d’un inventaire nécessite la même cible, une zone chargée,
  un coffre simple fermé et un contenu inchangé depuis la lecture. Le module
  garde au maximum 32 lectures récentes et 256 cibles observées. Les objets
  avec métadonnées sont préservés. Seuls les identifiants simples et des
  quantités valides sont acceptés. L’observation d’une commande ne garantit
  ni son acceptation par FK ni le maintien du verrou.

## Vérifications manuelles avant publication

1. Utiliser le profil d’aperçu et un serveur de test. Vérifier les ZIP
   disponibles et la solution d’import manuel quand un hébergeur intervient.
2. Sur Paper, vérifier au moins deux opérateurs, une reconnexion, une autre
   dimension et un coffre modifié entre la lecture et l’enregistrement.
3. Contrôler dans le chat la pose manuelle des bases et le verrouillage réel
   du coffre, puis restaurer le serveur à l’arrêt et comparer les réglages.
4. Garder les coffres admin physiques hors du parcours tant qu’une exclusion
   des salles des coffres n’a pas été démontrée.
