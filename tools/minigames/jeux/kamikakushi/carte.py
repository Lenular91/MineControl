"""The whole map of Kamikakushi: the village is over the forest, higher than the fog."""

from jeux.kamikakushi.bourg import bourg
from jeux.kamikakushi.foret import foret


def carte(g):
    return foret(g) | bourg(g)
