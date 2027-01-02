"""What the sheet of a game (``jeux/<game>/fiche.py``) may say. A word that is not here stops the build: a typo would
otherwise be a setting that nobody reads.

Some conventions need no word: the rules are in ``jeux/<game>/regles.py``, the pictures of its windows in
``jeux/<game>/images/`` (rendu/cadre.py says which), and a game with several maps has their small pictures in
``jeux/<game>/vignettes.py``. What ``regles.py`` may offer is told in ``moteur/regles.py``.

« module:function » names what draws a map: the sheet stays light, and only the drawing itself loads its tools.
"""

NEEDED = {
    "id": "its name everywhere in the data pack, and its folder",
    "family": "its row in the compass and its side of the square: see FAMILIES (liste.py)",
    "arena": "its name for BattleArena: also a command",
    "name": "for the players",
    "color": "for the titles, a colour of the game",
    "hexa": "for the texts",
    "game": "« course » for a race, « decay » and « classic » for the rules of BattleArena, else rules of our own",
    "x": "the middle of its arena: never changes, the map would have to be drawn again on every server",
    "half": "blocks from there to its edge",
    "layers": "the heights of the floors of a walled arena",
    "icon": "its item in the windows",
    "pill": "its drawing (hud.py) and its colour in the bars",
    "glass": "what its maps may put in their drawing, and its stand in the lobby",
    "floor": "a block for its stand",
    "map": "the name of its map",
    "draw": "what draws it: « module:function »",
    "shovel": "whether players get the one of Spleef",
    "rock": "blocks of its ground: the first one also fills what nobody sees",
    "rules": "what its window says",
}
PLAYED = {
    "least": "players needed to start (2)",
    "players": "players needed for a real game: below, one visits or trains",
    "most": "how many can play, when it is less than in the others",
    "minutes": "a safety: BattleArena stops the game then",
    "modes": "players in a team, for the fights between teams",
    "rooms": "how many games at the same time",
    "crowd": "the most in a team when an evening shares everybody out",
    "asleep": "drawn and loaded only where somebody is",
    "awake_at": "around the start of such a map, loaded for its players: x1, z1, x2, z2 from its middle",
    "down": "a race downwards: into the water, not onto a summit",
    "maps": "its other maps: each one says only what differs from the first",
    "at": "the « x » of one of its other maps",
    "about": "a line on the map, for the window that chooses it",
    "best": "the score that keeps the best time of each player",
    "words": "what a race says at the start, at each stage and at the end",
}
SEEN = {
    "short": "its name on its card in the compass, when the whole one does not hold there: « Élytres »",
    "cards": "the names of its maps on their cards, when the whole ones do not hold there: whole name -> short one",
    "pitch": "what one does there in a few words, when the first of its rules does not hold on the small board of a duel",
    "first": "its rank among the games shown to who never played",
    "sky": "the biome over the map: a name of BIOMES (moteur/ciel.py)",
    "skies": "a module with more BIOMES, when the game has skies of its own",
    "stand": "the light and the glass of its stand in the lobby",
    "textures": "modules with a « files »: what they add to the pack of the players",
    "flies": "who watches flies: walls would hide everything from the balcony",
    "peaceful": "nobody hides and no colour tells a team: titles stay over the heads, nobody pushes",
}
COUNTED = {
    "alive": "a selector: who is still playing",
    "placed": "the tag of a player to whom the rules gave a place",
    "lasts": "a selector: whose time goes on, for the profile",
    "together": "the tag of who got out, when everybody wins or loses together",
    "record": "what the profile keeps: its words, then « secondes » or « nombre »",
    "counts": "letter -> score, for the second line of the screen",
    "resets": "the arena is made ready again as soon as it is empty",
    "options": "what BattleArena lets its players do",
}
WALLED = {
    "block": "of the floors",
    "glow": "under the last floor",
    "bottom": "over the glow",
    "trim": "lights in the walls",
    "deck": "the ground of the balcony",
    "lamp": "on the balcony",
    "peak": "how high the rock goes",
}
KEYS = NEEDED | PLAYED | SEEN | COUNTED | WALLED


def check(name, game):
    """Stops the build for a sheet that says too little, or something nobody knows."""
    assert game["id"] == name, f"the sheet of {name} gives another id: {game['id']}"
    missing = [key for key in NEEDED if key not in game]
    unknown = {key for one in (game, *game.get("maps", ())) for key in one if key not in KEYS}
    assert not missing, f"the sheet of {name} says nothing of: {', '.join(missing)}"
    assert not unknown, f"the sheet of {name} uses unknown words: {', '.join(sorted(unknown))}"
