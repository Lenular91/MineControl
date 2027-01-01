"""What a drawing receives from the sheet of its game: only the words of READ, never the rules nor the texts.

So a map kept in the cache (cache.py) stays good when only those change. A drawing that asks for another word of the
sheet stops the build and says which one: if it really needs it, add it here, and every map is drawn again once.
"""

from importlib import import_module

READ = (
    *("id", "of", "level", "x", "half", "map", "glass", "rock"),
    *("layers", "block", "bottom", "glow", "trim", "deck", "lamp", "peak"),  # of a walled arena
)


def found(where):
    """What « module:function » names, or the module alone. Loaded now: a sheet only holds its name."""
    module, _, name = where.partition(":")
    return getattr(import_module(module), name) if name else import_module(module)


class Plan(dict):
    """The words of a sheet that its drawing may read, and what it adds for the rules."""

    def __init__(self, game):
        super().__init__({key: game[key] for key in READ if key in game})
        self.hidden = game.keys() - self.keys()

    def seen(self, key):
        assert key not in self.hidden or super().__contains__(key), (
            f"the drawing of {self['id']} reads « {key} », that it does not receive: see moteur/plan.py"
        )
        return key

    def __getitem__(self, key):
        return super().__getitem__(self.seen(key))

    def __contains__(self, key):
        return super().__contains__(self.seen(key))

    def get(self, key, default=None):
        return super().get(self.seen(key), default)
