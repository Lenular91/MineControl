import json
import os
from datetime import UTC, datetime
from pathlib import Path

from minecontrol.services.player_stats import (
    MAX_FILE_BYTES,
    Summary,
    normalize,
    read_stats,
    stats_mtime,
    summarize,
)

ALEX = "0f4c8a2e-1b2c-4d5e-8f90-123456789abc"
BOB = "9a8b7c6d-5e4f-4a3b-9c2d-1e0f9a8b7c6d"


def _write(server: Path, uuid: str, document: object, level: str = "world") -> Path:
    folder = server / level / "stats"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid}.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def _modern(**custom: int) -> dict[str, object]:
    return {
        "stats": {
            "minecraft:mined": {"minecraft:stone": 12, "minecraft:diamond_ore": 2},
            "minecraft:custom": {"minecraft:play_time": 72000, **custom},
        },
        "DataVersion": 3953,
    }


def test_reads_modern_stats_with_names(tmp_path: Path) -> None:
    path = _write(tmp_path, ALEX, _modern())
    os.utime(path, (1_765_000_000, 1_765_000_000))
    (tmp_path / "usercache.json").write_text(
        json.dumps([{"name": "Alex", "uuid": ALEX, "expiresOn": "2027-01-01 00:00:00 +0100"}]),
        encoding="utf-8",
    )

    read = read_stats(tmp_path)

    [player] = read.players
    assert (player.uuid, player.name, read.skipped) == (ALEX, "Alex", 0)
    assert player.last_seen == datetime.fromtimestamp(1_765_000_000, UTC)
    assert player.stats["minecraft:mined"]["minecraft:stone"] == 12


def test_old_flat_format_is_normalized() -> None:
    stats = normalize(
        {
            "stat.mineBlock.minecraft.stone": 5,
            "stat.craftItem.minecraft.stick": 4,
            "stat.killEntity.Zombie": 3,
            "stat.entityKilledBy.Creeper": 1,
            "stat.playOneMinute": 2400,
            "stat.walkOneCm": 1000,
            "achievement.openInventory": 1,
        }
    )

    assert stats == {
        "minecraft:mined": {"minecraft:stone": 5},
        "minecraft:crafted": {"minecraft:stick": 4},
        "minecraft:killed": {"minecraft:zombie": 3},
        "minecraft:killed_by": {"minecraft:creeper": 1},
        "minecraft:custom": {
            "minecraft:play_one_minute": 2400,
            "minecraft:walk_one_cm": 1000,
        },
    }


def test_unknown_player_gets_short_uuid(tmp_path: Path) -> None:
    _write(tmp_path, BOB, _modern())

    assert read_stats(tmp_path).players[0].name == BOB[:8]


def test_level_name_is_followed(tmp_path: Path) -> None:
    (tmp_path / "server.properties").write_text("level-name=monde\n", encoding="utf-8")
    _write(tmp_path, ALEX, _modern(), level="monde")
    _write(tmp_path, BOB, _modern())  # the default folder is not the world

    assert [player.uuid for player in read_stats(tmp_path).players] == [ALEX]


def test_no_world_yet(tmp_path: Path) -> None:
    read = read_stats(tmp_path)
    assert (read.players, read.skipped) == ([], 0)
    assert stats_mtime(tmp_path) == {}


def test_broken_and_huge_files_are_skipped(tmp_path: Path) -> None:
    _write(tmp_path, ALEX, _modern())
    broken = _write(tmp_path, BOB, {})
    broken.write_text("{not json", encoding="utf-8")
    huge = _write(tmp_path, "11111111-2222-4333-8444-555555555555", {})
    huge.write_bytes(b" " * (MAX_FILE_BYTES + 1))

    read = read_stats(tmp_path)

    assert [player.uuid for player in read.players] == [ALEX]
    assert read.skipped == 2


def test_only_uuid_files_are_read(tmp_path: Path) -> None:
    _write(tmp_path, ALEX, _modern())
    folder = tmp_path / "world" / "stats"
    (folder / "notes.json").write_text("{}", encoding="utf-8")
    (folder / "x").mkdir()

    read = read_stats(tmp_path)

    assert [player.uuid for player in read.players] == [ALEX]
    assert read.skipped == 0
    assert set(stats_mtime(tmp_path)) == {ALEX}


def test_summary() -> None:
    stats = normalize(
        {
            "stats": {
                "minecraft:mined": {
                    "minecraft:stone": 10,
                    "minecraft:diamond_ore": 2,
                    "minecraft:deepslate_diamond_ore": 3,
                },
                "minecraft:killed": {"minecraft:zombie": 4, "minecraft:skeleton": 1},
                "minecraft:custom": {
                    "minecraft:play_time": 72000,
                    "minecraft:deaths": 7,
                    "minecraft:walk_one_cm": 500,
                    "minecraft:swim_one_cm": 250,
                    "minecraft:jump": 99,
                },
            }
        }
    )

    assert summarize(stats) == Summary(
        play_ticks=72000, deaths=7, mobs_killed=5, blocks_mined=15, distance_cm=750, diamonds=5
    )


def test_summary_before_1_17_uses_play_one_minute() -> None:
    stats = normalize({"stats": {"minecraft:custom": {"minecraft:play_one_minute": 1200}}})

    assert summarize(stats).play_ticks == 1200
    assert summarize({}) == Summary(0, 0, 0, 0, 0, 0)
