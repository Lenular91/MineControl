"""How a character goes away. « kill » would leave its body for a second, falling on its side in red smoke, in front
of the players: it is taken far under the map first, and only killed there once every player saw it leave."""


def gone(who, NS="minijeux"):
    """Takes away the entities of a selector; the ones that are not characters simply go."""
    return f"execute as {who} at @s run function {NS}:efface"


def files(NS):
    """name -> lines, for the data pack."""
    return {
        "efface": [
            "execute if entity @s[tag=mj_mo] on passengers run kill @s",  # the bones of a creature (sculpture.py)
            "execute unless entity @s[type=mannequin] run return run kill @s",
            'data modify entity @s Tags set value ["mj_parti"]',  # nothing finds it by its name any more
            "data remove entity @s CustomName",  # the console tells the death of who has one
            "tp @s ~ ~-400 ~",
            f"schedule function {NS}:efface_loin 2t append",
        ],
        "efface_loin": ["kill @e[type=mannequin,tag=mj_parti]"],
    }
