"""What players draw and guess: the words of Pictionary, by difficulty, and the first ideas of the drawn telephone.

A word is « Name » or « Name|other|other »: capitals, accents, spaces, hyphens, articles and plurals never matter.
"""

from outils.dessin.bruit import hsh
from toile import plain

EASY = """
Chat|chaton|minou;Chien|toutou|chiot;Poisson;Oiseau;Lapin;Souris;Cochon;Vache;Mouton|agneau;Canard
Éléphant;Girafe;Serpent;Tortue;Escargot;Papillon;Araignée;Abeille|guêpe;Baleine;Crabe;Grenouille;Ours
Maison;Château;Arbre;Fleur;Rose;Sapin;Cactus;Champignon;Soleil;Lune;Étoile;Nuage;Pluie;Neige;Arc-en-ciel
Montagne;Île;Mer|océan;Voiture|auto;Camion;Bus|autobus|autocar;Train;Avion;Bateau|navire;Vélo|bicyclette;Fusée
Pomme;Banane;Fraise;Cerise;Citron;Carotte;Pastèque;Pizza;Hamburger|burger;Glace|cornet de glace;Gâteau;Œuf;Pain|baguette
Ballon|balle;Livre;Crayon;Clé|clef;Porte;Fenêtre;Chaise;Table;Lit;Lampe;Horloge|pendule;Téléphone|portable;Télévision|télé|tv
Chapeau;Chaussure|basket;Lunettes;Parapluie;Couronne;Épée;Cœur;Main;Œil;Nez;Bouche;Dent;Pied
Bonhomme de neige;Fantôme;Robot;Sorcière;Bougie;Cadeau;Drapeau;Échelle;Ciseaux;Marteau
"""
MEDIUM = """
Dragon;Dinosaure;Licorne;Sirène;Pirate;Ninja;Samouraï|samurai;Vampire;Zombie;Momie;Chevalier;Clown;Astronaute|cosmonaute
Pagode;Torii;Temple;Phare;Moulin|moulin à vent;Igloo;Tente;Pyramide;Cirque;Prison;Église;École;Hôpital;Pont;Puits
Volcan;Désert;Plage;Cascade;Forêt;Grotte;Tempête;Tornade;Éclair|foudre;Feu d'artifice;Cerisier|sakura;Bambou
Sushi;Ramen|nouilles;Donut|beignet;Croissant;Crêpe;Sandwich;Fromage;Popcorn;Frites;Spaghetti|pâtes;Théière;Baguettes
Guitare;Piano;Tambour|batterie;Trompette;Violon;Flûte;Micro|microphone;Appareil photo;Ordinateur|pc;Manette
Hélicoptère;Sous-marin;Tracteur;Moto;Montgolfière;Ambulance;Skateboard|skate;Trottinette;Soucoupe volante|ovni
Panda;Pingouin|manchot;Kangourou;Requin;Pieuvre|poulpe;Méduse;Hérisson;Écureuil;Renard;Hibou|chouette;Flamant rose;Crocodile|alligator;Singe
Boussole;Loupe;Sablier;Aimant;Ancre;Parachute;Balançoire;Toboggan;Trampoline;Cerf-volant;Yoyo;Dé;Puzzle
Brosse à dents;Savon;Baignoire;Douche;Toilettes|wc;Aspirateur;Machine à laver|lave-linge;Réveil;Ventilateur;Miroir
Trésor;Carte au trésor;Potion;Baguette magique;Tapis volant;Arc|arc et flèche;Bouclier;Catapulte;Canon;TNT|dynamite
Football|foot;Basketball|basket;Tennis;Ski;Surf;Boxe;Bowling;Golf;Pêche|pêcheur
Creeper;Enderman;Pioche;Coffre;Portail;Diamant;Lave;Villageois
"""
HARD = """
Père Noël;Fée;Trou noir;Voie lactée|galaxie;Éclipse;Aurore boréale;Marée;Avalanche;Tremblement de terre|séisme;Île déserte
Maison hantée;Château de sable;Parc d'attractions;Montagnes russes;Grande roue;Feu de camp;Pique-nique;Fête d'anniversaire|anniversaire
Embouteillage|bouchon;Feu rouge|feu tricolore;Passage piéton;Station-service;Aéroport;Gare;Marché;Bibliothèque
Coup de soleil;Mal de tête;Insomnie;Cauchemar;Rêve;Peur;Colère;Amour;Secret;Silence;Froid;Vitesse;Temps
Jongleur;Magicien;Dentiste;Pompier;Cuisinier|cuisinière|chef;Jardinier;Boulanger;Détective;Voleur;Photographe;Peintre
Cache-cache;Saute-mouton;Corde à sauter;Bras de fer;Bataille de boules de neige;Course;Podium;Labyrinthe
Loup-garou;Minotaure;Kraken;Phénix;Yéti;Extraterrestre|alien;Épouvantail;Geisha;Sumo;Kimono;Origami;Dojo
Télescope;Microscope;Satellite;Robinet;Extincteur;Ascenseur;Escalier;Interrupteur;Prise électrique|prise;Pile;Ampoule
Chauve-souris;Mille-pattes;Paon;Caméléon;Koala;Hippocampe;Ornithorynque;Toile d'araignée;Ruche;Fourmilière;Cocon
Avoir une idée|idée;Tomber amoureux;Faire la vaisselle|vaisselle;Prendre une photo;Marcher sur la lune;Pêcher un trésor
Bouteille à la mer;Boule de cristal;Machine à remonter le temps;Œuf de dragon;Château fort;Armure
Speedrun;Bug;Wifi;Selfie;Emoji;Mot de passe;Écran cassé;Batterie vide
"""
IDEAS = """
Un chat samouraï qui mange des sushis
Un dragon qui a peur du noir
Un pingouin en vacances à la plage
Une vache sur la lune
Un robot qui arrose ses fleurs
Un fantôme qui fait du vélo
Un ours qui prend le train
Un pirate qui a perdu son bateau
Une grand-mère qui fait du skate
Un lapin qui vole une carotte géante
Un creeper invité à un anniversaire
Un bonhomme de neige dans un sauna
Un poisson qui promène son humain
Un ninja coincé dans une porte
Une girafe dans un ascenseur
Un volcan qui crache des bonbons
Un extraterrestre qui commande une pizza
Un loup-garou chez le coiffeur
Une sorcière qui rate son atterrissage
Un éléphant sur un trampoline
Un cuisinier poursuivi par son repas
Un renard qui lit sous un cerisier
Un dinosaure qui se brosse les dents
Une pieuvre qui joue du piano
Un panda champion de karaté
Un escargot qui gagne une course
Un chevalier qui a peur des souris
Un requin dans une baignoire
Une licorne chez le dentiste
Un voleur qui oublie son sac
Un hibou qui n'arrive pas à dormir
Un sumo sur une balançoire
"""
IDEAS = IDEAS.strip().splitlines()
SMALL = {"a", "au", "aux", "d", "de", "des", "du", "en", "et", "la", "le", "les", "sur", "un", "une"}
SHOWN = (0, 0.25, 0.5)  # share of the letters that each hint shows


def mask(name, share):
    """« B _ _ _   d _ ...»: the letters that a hint shows; spaces, hyphens and apostrophes always are."""
    letters = [k for k, c in enumerate(name) if c.isalnum()]
    order = sorted(letters, key=lambda k: hsh(k * 7 + len(name), ord(name[k]), 17))
    known = set(order[: int(len(letters) * share)])
    return " ".join(c if not c.isalnum() or k in known else "_" for k, c in enumerate(name))


def entry(line):
    name, *others = line.split("|")
    key = plain(name)
    words = [plain(w) for w in name.replace("-", " ").replace("'", " ").split()]
    near = {w for w in words if len(w) > 3 and w not in SMALL and w != key}
    return dict(
        n=name,
        a=[key, *(plain(o) for o in others)],
        d=key[:4] if len(key) > 5 else "",  # who types a word that begins like it is close
        p={w: True for w in sorted(near)},
        m=[mask(name, share) for share in SHOWN],
        l=sum(c.isalnum() for c in name),
    )


def words(text):
    return [entry(w.strip()) for line in text.strip().splitlines() for w in line.split(";") if w.strip()]


LEVELS = [words(EASY), words(MEDIUM), words(HARD)]
names = [plain(w["n"]) for level in LEVELS for w in level]
assert len(names) == len(set(names)), sorted(n for n in names if names.count(n) > 1)
assert all(len(w["n"]) < 32 for level in LEVELS for w in level)
