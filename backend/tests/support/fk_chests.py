"""A Fallen Kingdom server whose chests are filled."""

from minecontrol.services.fk_chests import LockedChest
from support.fallen_kingdom import Game

SAVE = """
FkPI:
  LockedChestsManager:
    LockedChests:
      0-134-45:
        Loc: {World: FK_a, x: 0, y: 134, z: 45}
        State: LOCKED
        Time: 30
        Day: 2
        Name: CoffreJour2
      9-70-9:
        Loc: {World: autre, x: 9, y: 70, z: 9}
        State: LOCKED
        Time: 5
        Day: 1
        Name: Ailleurs
Game: {State: BEFORE_STARTING}
"""
FIRST = LockedChest("0-134-45", 0, 134, 45, 2, 30, "CoffreJour2", "LOCKED")


def _chest_server(game: Game) -> str:
    sid = game.server()
    directory = game.servers_dir / sid
    (directory / "server.properties").write_text("level-name=FK_a\n", encoding="utf-8")
    save = directory / "plugins" / "FallenKingdom" / "save.yml"
    save.parent.mkdir(parents=True)
    save.write_text(SAVE, encoding="utf-8")
    game.service.set_teams(sid, "Maitre", [])
    game.run(sid)
    return sid
