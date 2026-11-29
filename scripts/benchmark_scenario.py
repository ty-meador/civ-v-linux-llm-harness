#!/usr/bin/env python3
"""Make the starting saves of a scenario: one for each side a player can take, at King (docs/BENCHMARK.md, "The
twelve scenarios").

    scripts/benchmark_scenario.py                                      the twelve scenarios, a line each
    scripts/benchmark_scenario.py --host scrambleforafrica             host every side of it that is not kept yet
    scripts/benchmark_scenario.py --host scrambleforafrica --side 2    host the side its setup screen lists third

A scenario is a mod with a setup screen of its own, and it is started as a player starts it: the scenario chosen on
the Scenarios menu, the side and the difficulty picked on its screen, its Start button. The button's code has no
name to call it by, so its body is read from the game's own file, in the folder the running game runs in, and run
on the screen. Nothing of the screen's choice of map is touched: a scenario is hosted on the map its screen opens
with. The benchmark's terms are not put into the game either; a scenario is played as shipped.

A side's save is named `scenario-<scenario>-<side>-king` (`scenario-<scenario>-king` where the scenario has one side
and no pick), kept with its manifest under `saves/benchmark/` as `benchmark_save.py` keeps any starting save, and
entered in the list of benchmarks (`benchmarks.json`) with the scenario's turns, how it is won and its texts. A
side that is kept already is left alone: its save may have runs recorded against it.

Three of the twelve run on Brave New World, six on the base game and three on Gods & Kings; all are hosted (the
other two rule sets since 2026-11-29: see PLAYABLE_RULES below).

The game has to be at the main menu. Each side is a game started, saved, left and loaded once more to be read.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import benchmark_run as run
import benchmark_save as save
import benchmark_set

HANDICAP = "HANDICAP_KING"
SEEDS = 1
GAME_PROCESS = "Civ5XP"
START_BUTTON = "Controls.StartButton:RegisterCallback(Mouse.eLClick, function()"
START_BUTTON_END = "end);"

# The civilizations of Conquest of the New World Deluxe whose briefing is the Americans' and not the Europeans'.
DELUXE_AMERICANS = ("CIVILIZATION_INCA", "CIVILIZATION_AZTEC", "CIVILIZATION_IROQUOIS", "CIVILIZATION_MAYA",
                    "CIVILIZATION_SHOSHONE")

# The rules a scenario runs on: its mod names the expansion it needs and blocks every other. The harness was
# written in Brave New World games, and until 2026-11-29 only a scenario on Brave New World was hosted: in Rise of
# the Mongols, on the base game, the briefing failed and a read of the units took the game down. The runtime now
# asks the game for its rule set (harness/lua/runtime/rules.lua), and the scenarios of all three are hosted.
BASE_GAME = "the base game"
GODS_AND_KINGS = "Gods & Kings"
BRAVE_NEW_WORLD = "Brave New World"
PLAYABLE_RULES = (BASE_GAME, GODS_AND_KINGS, BRAVE_NEW_WORLD)

# The twelve scenarios (docs/BENCHMARK.md has how each is won, read from the game's files). `turns` is the
# scenario's own turn limit, 700 where it has none; `victories` the types the game names a goal's win by; `texts`
# the file of the scenario's own words where it is not `scenario-<key>.md`, with the sides that are told others.
SCENARIOS = (
    {"key": "mongols", "title": "Rise of the Mongols", "rules": BASE_GAME,
     "mod": "d565342c-f7b5-495e-9c1d-c05c2d55c8a3",
     "turns": 100, "won_by": "goal", "victories": ["VICTORY_DOMINATION"]},
    {"key": "newworld", "title": "Conquest of the New World", "rules": BASE_GAME,
     "mod": "02453135-2694-47f8-9690-29cca6cce199",
     "turns": 100, "won_by": "goal", "victories": ["VICTORY_DOMINATION"]},
    {"key": "paradisefound", "title": "Paradise Found", "rules": BASE_GAME,
     "mod": "a028d675-1f4d-45b5-bd6e-869b77079405",
     "turns": 700, "won_by": "goal", "victories": ["VICTORY_CULTURAL", "VICTORY_DOMINATION"]},
    {"key": "1066", "title": "1066: Year of Viking Destiny", "rules": BASE_GAME,
     "mod": "daf6f887-3614-4169-a0e5-3ac9bd4ef82b",
     "turns": 70, "won_by": "goal", "victories": ["VICTORY_DOMINATION"]},
    {"key": "korea", "title": "Samurai Invasion of Korea", "rules": BASE_GAME,
     "mod": "24081928-4703-4845-8b9c-c1468a8cacf2",
     "turns": 100, "won_by": "points"},
    {"key": "wonders", "title": "Wonders of the Ancient World", "rules": BASE_GAME,
     "mod": "2968ab37-29a3-4de7-8b84-ece688231e40",
     "turns": 700, "won_by": "points"},
    {"key": "newworlddeluxe", "title": "Conquest of the New World Deluxe", "rules": BRAVE_NEW_WORLD,
     "mod": "34fb6c19-10dd-4b65-b143-fd00b2c0826f",
     "turns": 150, "won_by": "points",
     "texts": "scenario-newworlddeluxe-europeans.md",
     "texts_by_civilization": dict.fromkeys(DELUXE_AMERICANS, "scenario-newworlddeluxe-americans.md")},
    {"key": "fallofrome", "title": "Fall of Rome", "rules": GODS_AND_KINGS,
     "mod": "76d702e9-8b28-429b-a97d-f84388f548c5",
     "turns": 70, "won_by": "points"},
    {"key": "renaissance", "title": "Into the Renaissance", "rules": GODS_AND_KINGS,
     "mod": "8f9d820d-e336-4208-891d-50fdd968cc40",
     "turns": 200, "won_by": "points"},
    {"key": "smokyskies", "title": "Empires of the Smoky Skies", "rules": GODS_AND_KINGS,
     "mod": "b103d2e0-3aab-40d7-a2f3-375d2eabfcaf",
     "turns": 700, "won_by": "goal", "victories": ["VICTORY_TIME"]},
    {"key": "civilwar", "title": "American Civil War", "rules": BRAVE_NEW_WORLD,
     "mod": "55fd836a-72e5-4aba-bbcf-3395b05a0e70",
     "turns": 50, "won_by": "goal", "victories": ["VICTORY_DOMINATION"]},
    {"key": "scrambleforafrica", "title": "Scramble for Africa", "rules": BRAVE_NEW_WORLD,
     "mod": "f2eb1642-3334-4d2c-8db1-08e6aede3532",
     "turns": 100, "won_by": "points"},
)


def scenario_of(key: str) -> dict:
    for scenario in SCENARIOS:
        if scenario["key"] == key:
            return scenario
    raise run.Refused(f"no scenario {key!r}; there are: {', '.join(s['key'] for s in SCENARIOS)}")


def check_playable(scenario: dict) -> None:
    if scenario["rules"] not in PLAYABLE_RULES:
        raise run.Refused(f"{scenario['title']} runs on {scenario['rules']}, which the harness cannot read "
                          f"(it reads {', '.join(PLAYABLE_RULES)}). Nothing was hosted")


def start_button_of(screen_lua: str) -> str:
    """The body of the Start button's callback in a scenario's setup screen, as the game's file has it. All twelve
    register it the same way, a function with no name that ends on a line of its own."""
    lines = screen_lua.replace("\r", "").split("\n")
    opens = [n for n, line in enumerate(lines) if line.strip() == START_BUTTON]
    if len(opens) != 1:
        raise run.Refused(f"the setup screen registers its Start button {len(opens)} times in the way this reads; 1 is read")
    closes = [n for n, line in enumerate(lines) if n > opens[0] and line.rstrip() == START_BUTTON_END]
    if not closes:
        raise run.Refused("the Start button's callback has no end this reads")
    return "\n".join(lines[opens[0] + 1:closes[0]])


def game_assets_dir() -> Path:
    """The folder the running game runs in: the game names its files from there (`Assets\\DLC\\...`)."""
    # pgrep ends with 1 when it finds nothing, which is an answer and not a failure
    found = subprocess.run(["pgrep", "-x", GAME_PROCESS], capture_output=True, text=True, check=False).stdout.split()
    if not found:
        raise run.Refused(f"no {GAME_PROCESS} process: the game's files are found through the game that runs")
    return Path(f"/proc/{found[0]}/cwd").resolve()


def screen_lua_file(assets: Path, screen_file: str) -> Path:
    """A setup screen's Lua on disk, from the screen's file as the game names it. The Linux build keeps every
    file's path in lower case."""
    return assets / Path(screen_file.replace("\\", "/").lower()).with_suffix(".lua")


def slug(name: str) -> str:
    """A side's name as part of a save's name: lower case, the letters and digits of ASCII, hyphens between words."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return "-".join("".join(c if c.isalnum() else " " for c in plain.lower()).split())


def save_name(scenario: dict, side: dict) -> str:
    parts = ["scenario", scenario["key"]] + ([slug(side["name"])] if side["name"] else []) + [HANDICAP.split("_")[-1].lower()]
    return "-".join(parts)


def texts_of(scenario: dict, side: dict) -> str:
    """The file of the scenario's texts as this side is shown them."""
    by_civilization = scenario.get("texts_by_civilization", {})
    return by_civilization.get(side["civilization"]) or scenario.get("texts") or f"scenario-{scenario['key']}.md"


def entry_of(scenario: dict, side: dict) -> dict:
    """The side's benchmark, as the list of benchmarks holds one."""
    name = save_name(scenario, side)
    entry = {"id": name, "class": "scenario", "save": name, "turns": scenario["turns"], "won_by": scenario["won_by"]}
    if "victories" in scenario:
        entry["victories"] = list(scenario["victories"])
    return {**entry, "texts": texts_of(scenario, side)}


def sides_of(screen: dict) -> list[dict]:
    """The sides a setup screen offers. A screen with no pick has one side all the same: the one its Start button
    starts, with no place in a list and no name known before the game is up."""
    return list(screen["sides"]) or [{"index": None, "civilization": None, "name": None}]


def next_side(scenario: dict, screen: dict, only: int | None, kept: Path) -> dict | None:
    """The side to host next: of the screen's sides (the one at `only` when given) the first whose save is not
    kept. None when every one is kept."""
    sides = sides_of(screen)
    if only is not None:
        if not 0 <= only < len(sides):
            raise run.Refused(f"{scenario['title']} has the sides 0 to {len(sides) - 1}; there is no side {only}")
        sides = [sides[only]]
    return next((side for side in sides if not (kept / f"{save_name(scenario, side)}.json").exists()), None)


def start_and_save(g, scenario: dict, screen: dict, side: dict, assets: Path, save_game=run.save_as) -> dict:
    """From the scenario's open setup screen: the game started on `side` at King and saved under the side's name.
    Refuses, saving nothing, a game whose seat is not the side asked for. Says where the save came from."""
    start_button = start_button_of(screen_lua_file(assets, screen["file"]).read_text(encoding="latin-1"))
    g.start_scenario(screen, start_button, side=side["index"], handicap=HANDICAP)
    try:
        read = g.q(run.READ)
        seat = run.find_seat(read, None)
        played = next(p["civ"] for p in read["players"] if p["id"] == seat)
        if side["name"] and played != side["name"]:
            raise run.Refused(f"the game started on {played!r}, not on the side asked for, {side['name']!r}; nothing was saved")
        save_game(g, save_name(scenario, side))
        return {"how": "hosted", "scenario": screen["name"], "mod": scenario["mod"], "side": side["index"],
                "handicap": HANDICAP}
    finally:
        run.leave(g)


def host(g, scenario: dict, only: int | None, kept: Path, benchmarks: Path, assets: Path,
         say=lambda _line: None, save_game=run.save_as) -> list[str]:
    """Host every side of the scenario that is not kept (the side at `only` when given): each one's save and
    manifest under `kept`, its benchmark in `benchmarks`. Says the names of the saves made."""
    made = []
    while True:
        screen = g.open_scenario(scenario["mod"])
        side = next_side(scenario, screen, only, kept)
        if side is None:
            g.close_scenario(screen)
            return made
        name = save_name(scenario, side)
        origin = start_and_save(g, scenario, screen, side, assets, save_game)
        run.wait_main_menu(g)
        # A scenario has no run of the built-in AI to stand beside (the user, 2026-11-26), and the New World Deluxe
        # closes its unused slots, so its saves have no observer slot for the engine to play a seat from.
        seen = save.describe(g, name, for_the_built_in_ai=False)
        run.wait_main_menu(g)
        manifest = save.keep(name, seen, origin, "opening", scenario["turns"], SEEDS, kept=kept)
        benchmark_set.add(entry_of(scenario, side), benchmarks)
        say(f"{name}: {manifest['civilization']} against {len(manifest['opponents'])}, turn {manifest['turn']} of "
            f"{manifest['settings']['max_turns']}, {manifest['settings']['speed']}, {manifest['settings']['handicap']}")
        made.append(name)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", metavar="SCENARIO", help="host the sides of this scenario that are not kept yet")
    ap.add_argument("--side", type=int, help="with --host: only the side at this place in the setup screen's list, from 0")
    ap.add_argument("--dir", type=Path, default=save.KEPT, help="where saves and manifests are kept (default saves/benchmark)")
    a = ap.parse_args(argv)
    if not a.host:
        if a.side is not None:
            ap.error("--side goes with --host")
        print("\n".join(f"{s['key']}: {s['title']}, on {s['rules']}, {s['turns']} turns, won by {s['won_by']}"
                        for s in SCENARIOS))
        return 0
    try:
        scenario = scenario_of(a.host)
        check_playable(scenario)
        from harness.game import Game
        g = Game()
        if g.has_state("InGame"):
            raise run.Refused("a game is loaded: leave it for the main menu first (session main_menu); nothing was done")
        made = host(g, scenario, a.side, a.dir, a.dir / benchmark_set.LIST.name, game_assets_dir(),
                    say=lambda line: print(line, flush=True))
    except (run.Refused, benchmark_set.Refused) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    print(f"{len(made)} made" if made else "every side asked for is kept already; nothing was made")
    return 0


if __name__ == "__main__":
    sys.exit(main())
