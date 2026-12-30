"""Every word drawn in the README pictures. The same sentences are the alternative texts of the READMEs."""

# On a computer, then on a phone.
TAGLINE = {
    "en": (
        ["Create, run and watch over your Minecraft servers", "from one clean app on Windows."],
        ["Create, run and watch over", "your Minecraft servers from", "one clean app on Windows."],
    ),
    "fr": (
        ["Créez, lancez et surveillez vos serveurs Minecraft", "depuis une seule application, sur Windows."],
        ["Créez, lancez et surveillez", "vos serveurs Minecraft depuis", "une seule app, sur Windows."],
    ),
}
FAREWELL = {
    "en": ["The sun is up.", "Your worlds are saved."],
    "fr": ["Le jour se lève.", "Vos mondes sont sauvegardés."],
}
BUTTONS = {
    "download": {"en": "Download for Windows", "fr": "Télécharger pour Windows"},
    "language": {"en": "Lire en français", "fr": "Read in English"},
}

# File name, sign on the lantern, title ("|" is where it may break on a phone).
TITLES = [
    ("features", "技", {"en": "Features", "fr": "Fonctionnalités"}),
    ("install", "入", {"en": "Install", "fr": "Installer"}),
    ("first-server", "始", {"en": "Your first|server", "fr": "Votre premier|serveur"}),
    ("minigames", "遊", {"en": "Minigames|evening", "fr": "Soirée|mini-jeux"}),
    ("themes", "彩", {"en": "Make it|yours", "fr": "À votre|goût"}),
    ("security", "守", {"en": "Security", "fr": "Sécurité"}),
    ("source", "作", {"en": "Build from|source", "fr": "Depuis|les sources"}),
    ("documentation", "書", {"en": "Documentation", "fr": "Documentation"}),
]

STALLS = {
    "servers": {
        "en": (
            "Every server",
            ["Vanilla, Paper, Fabric, NeoForge", "and Forge, from official sources,", "with the right Java."],
        ),
        "fr": (
            "Tous les serveurs",
            ["Vanilla, Paper, Fabric, NeoForge", "et Forge, de source officielle,", "avec le bon Java."],
        ),
    },
    "live": {
        "en": (
            "Live",
            ["Console, players, memory", "and TPS as they happen, and", "the reason for a crash."],
        ),
        "fr": (
            "En direct",
            ["Console, joueurs, mémoire", "et TPS en temps réel, et", "la raison d'un plantage."],
        ),
    },
    "worlds": {
        "en": (
            "Worlds and backups",
            ["Import a map, back it up even", "while you play, and restore it", "with every file checked."],
        ),
        "fr": (
            "Mondes et sauvegardes",
            [
                "Importez une carte, sauvegardez",
                "même en pleine partie, restaurez",
                "avec chaque fichier vérifié.",
            ],
        ),
    },
    "mods": {
        "en": (
            "Mods and plugins",
            ["Modrinth and Hangar in the app,", "updates offered, and a pack", "ready for your players."],
        ),
        "fr": (
            "Mods et plugins",
            [
                "Modrinth et Hangar dans l'app,",
                "mises à jour proposées, et un",
                "pack prêt pour vos joueurs.",
            ],
        ),
    },
    "friends": {
        "en": (
            "With friends",
            [
                "Open your server to a whitelist,",
                "and look after it from your",
                "phone, on a private network.",
            ],
        ),
        "fr": (
            "Entre amis",
            [
                "Ouvrez votre serveur à une liste",
                "blanche et gérez-le depuis votre",
                "téléphone, en réseau privé.",
            ],
        ),
    },
    "evenings": {
        "en": (
            "Game evenings",
            ["Lead a Fallen Kingdom game, or", "open a lobby of minigames", "that keeps the scores."],
        ),
        "fr": (
            "Soirées de jeu",
            ["Menez un Fallen Kingdom, ou", "ouvrez un hub de mini-jeux", "qui tient les scores."],
        ),
    },
}

# By category, in the order of the compass of the lobby.
GAMES = {
    "bedwars": {
        "en": ("BedWars", ["Protect your bed and break", "those of the other islands."]),
        "fr": ("BedWars", ["Protégez votre lit et détruisez", "ceux des autres îles."]),
    },
    "rush": {
        "en": ("Rush", ["Bridge the gap at full speed", "and blow up the bed opposite."]),
        "fr": ("Rush", ["Bâtissez un pont à toute vitesse", "et faites sauter le lit d'en face."]),
    },
    "the-towers": {
        "en": ("The Towers", ["Cross the void and jump into", "the other pool, ten times."]),
        "fr": ("The Towers", ["Traversez le vide et sautez dans", "le bassin d'en face, dix fois."]),
    },
    "shiro": {
        "en": ("Shiro", ["Climb the other castle and dive", "into its pool ten times."]),
        "fr": ("Shiro", ["Grimpez au château adverse et", "plongez dix fois dans son bassin."]),
    },
    "hikabrain": {
        "en": ("Hikabrain", ["Cross a narrow bridge and touch", "the bed opposite, five times."]),
        "fr": ("Hikabrain", ["Traversez un pont étroit et touchez", "le lit d'en face, cinq fois."]),
    },
    "gun-game": {
        "en": ("Gun Game", ["Ten weapons, one after the other,", "down to a plain fan."]),
        "fr": ("Gun Game", ["Dix armes, l'une après l'autre,", "jusqu'à un simple éventail."]),
    },
    "peinture": {
        "en": ("Paint battle", ["Cover the giant sheet with your", "colour in three minutes."]),
        "fr": ("Bataille de peinture", ["Couvrez la feuille géante", "de votre couleur en trois minutes."]),
    },
    "banniere": {
        "en": ("Capture the flag", ["Steal the banner of the other fort", "and bring it back, three times."]),
        "fr": ("Vol de bannière", ["Volez la bannière de l'autre fort", "et rapportez-la, trois fois."]),
    },
    "tnt-run": {
        "en": ("TNT Run", ["The floor disappears under your feet,", "the last one standing wins."]),
        "fr": ("TNT Run", ["Le sol disparaît sous vos pas,", "le dernier debout gagne."]),
    },
    "spleef": {
        "en": ("Spleef", ["Break the snow under the others", "without falling yourself."]),
        "fr": ("Spleef", ["Cassez la neige sous les autres", "sans tomber vous-même."]),
    },
    "de-a-coudre": {
        "en": ("Dé à coudre", ["Jump into the pool in turn:", "each jump leaves less water."]),
        "fr": ("Dé à coudre", ["Sautez dans le bassin à tour de rôle :", "chaque saut laisse moins d'eau."]),
    },
    "block-party": {
        "en": ("Block Party", ["Dance, then run to the right colour:", "the rest of the floor disappears."]),
        "fr": ("Block Party", ["Dansez, puis courez sur la bonne couleur :", "le reste du sol disparaît."]),
    },
    "jump": {
        "en": ("Jump", ["A parkour race up to the pagoda,", "alone or with others."]),
        "fr": ("Jump", ["Une course de sauts jusqu'à la pagode,", "seul ou à plusieurs."]),
    },
    "bateaux": {
        "en": ("Boat race", ["Three laps on ice,", "on six tracks, up to the stars."]),
        "fr": ("Course de bateaux", ["Trois tours sur la glace,", "sur six pistes, jusqu'aux étoiles."]),
    },
    "dropper": {
        "en": ("Dropper", ["Fall down six wells, dodge everything", "and land in the water."]),
        "fr": ("Dropper", ["Tombez dans six puits, évitez tout", "et finissez dans l'eau."]),
    },
    "elytres": {
        "en": ("Elytra race", ["Fly from ring to ring,", "over two worlds."]),
        "fr": ("Course en élytres", ["Volez d'anneau en anneau,", "au-dessus de deux mondes."]),
    },
    "hide-and-seek": {
        "en": ("Hide and Seek", ["Turn into an object of the village", "and stay still."]),
        "fr": ("Hide and Seek", ["Changez-vous en objet du village", "et ne bougez plus."]),
    },
    "murder": {
        "en": ("Murder", ["One murderer hides in a Japanese inn,", "unmask them before it is too late."]),
        "fr": ("Murder", ["Un tueur se cache dans une auberge,", "démasquez-le avant qu'il soit trop tard."]),
    },
    "loup-garou": {
        "en": ("Loup-garou", ["Werewolves among the villagers:", "debate by the fire, then vote."]),
        "fr": ("Loup-garou", ["Des loups parmi les villageois :", "débattez autour du feu, puis votez."]),
    },
    "hanako": {
        "en": ("Hanako", ["All together in a haunted school:", "find the talismans, then run."]),
        "fr": ("Hanako", ["Tous ensemble dans une école hantée :", "trouvez les talismans, puis fuyez."]),
    },
    "kamikakushi": {
        "en": ("Kamikakushi", ["The last train stops in the woods.", "Somebody is counting out there."]),
        "fr": ("Kamikakushi", ["Le dernier train s'arrête en forêt.", "Quelqu'un compte entre les arbres."]),
    },
    "imposteur": {
        "en": ("The impostor", ["Everybody has tasks in the palace,", "but one of you is pretending."]),
        "fr": ("L'imposteur", ["Chacun a ses tâches dans le palais,", "mais l'un de vous fait semblant."]),
    },
    "build-battle": {
        "en": ("Build Battle", ["Everybody builds the same theme,", "then gives a mark to the others."]),
        "fr": ("Build Battle", ["Tout le monde construit le même thème,", "puis note les autres."]),
    },
    "pictionary": {
        "en": ("Pictionary", ["Draw a word on the great canvas,", "the others guess it."]),
        "fr": ("Pictionary", ["Dessinez un mot sur la grande toile,", "les autres le devinent."]),
    },
    "telephone": {
        "en": ("Drawn telephone", ["A sentence, a drawing, a sentence:", "nothing ends as planned."]),
        "fr": ("Téléphone dessiné", ["Une phrase, un dessin, une phrase :", "rien ne finit comme prévu."]),
    },
}

# File name, technology.
STACK = [
    ("react", "React"),
    ("typescript", "TypeScript"),
    ("vite", "Vite"),
    ("tailwind", "Tailwind CSS"),
    ("shadcn", "shadcn/ui"),
    ("recharts", "Recharts"),
    ("python", "Python"),
    ("fastapi", "FastAPI"),
    ("pydantic", "Pydantic"),
    ("sqlalchemy", "SQLAlchemy"),
    ("sqlite", "SQLite"),
    ("psutil", "psutil"),
]
