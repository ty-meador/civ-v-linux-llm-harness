"""scripts/benchmark_scenario.py: the starting saves of a scenario, one for each side, made by one command.

No game: the game's answers are scripted, and the setup screen's Lua is a file written here. What is checked is
what is read out of that file, what the command sends, what it refuses, and what it keeps.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import benchmark_run
import benchmark_scenario
import benchmark_set

SCREEN_FILE = "Assets\\DLC\\Expansion2\\Scenarios\\ScrambleAfricaScenario\\ScrambleForAfricaLoadScreen.xml"
SCREEN_LUA = """\
g_CurrentPlayerIndex = nil;\r
Controls.BackButton:RegisterCallback(Mouse.eLClick, OnBack);\r
-- Handle Start Button\r
Controls.StartButton:RegisterCallback(Mouse.eLClick, function()\r
\tPreGame.Reset();\r
\tif(playerIndex ~= nil) then\r
\t\tUI.MoveScenarioPlayerToSlot( playerIndex, 0 );\r
\tend\r
\tEvents.SerialEventStartGame();\r
end);\r
function DifficultySelected(button, difficulty)\r
end\r
"""
BELGIUM = {"index": 0, "civilization": "CIVILIZATION_BRAZIL", "name": "Belgium"}
OTTOMANS = {"index": 1, "civilization": "CIVILIZATION_OTTOMAN", "name": "The Ottomans"}
NO_PICK = {"index": None, "civilization": None, "name": None}
AFRICA = benchmark_scenario.scenario_of("scrambleforafrica")
DELUXE = benchmark_scenario.scenario_of("newworlddeluxe")
SETTINGS = {"world_size": "WORLDSIZE_STANDARD", "map_script": "Assets\\DLC\\x\\randomafrica.civ5map",
            "seat_row": "HANDICAP_KING", "victories": ["VICTORY_TIME", "VICTORY_DOMINATION"], "start_era": "ERA_ANCIENT",
            "city_states": 10, "mods": ["Scramble for Africa"], "build": "1.0.3.279(130961)"}


class FakeGame:
    """A game that starts the scenario on the side asked for, unless told to start it on `starts_as`."""

    def __init__(self, sides, starts_as=None):
        self.sides, self.starts_as = sides, starts_as
        self.sent: list = []
        self.played = None

    def open_scenario(self, mod_id):
        self.sent.append(("open", mod_id))
        return {"state": 95, "name": "Scramble for Africa", "file": SCREEN_FILE, "sides": self.sides}

    def start_scenario(self, screen, start_button, side=None, handicap=None):
        self.sent.append(("start", side, handicap, start_button))
        self.played = self.starts_as or next((s["name"] for s in self.sides if s["index"] == side), "Mongolia")

    def close_scenario(self, screen):
        self.sent.append(("close", screen["state"]))

    def load_save(self, name):
        self.sent.append(("load", name))
        return {"ok": True}

    def q(self, code):
        if "players = {}" in code:
            seat = {"id": 0, "civ": self.played, "human": True, "alive": True, "team": 0, "turn_active": True, "score": 0}
            rival = {"id": 1, "civ": "England", "human": False, "alive": True, "team": 1, "turn_active": False, "score": 0}
            return {"turn": 0, "state": 0, "winner": -1, "victory": "", "auto": 0, "active": 0, "max_turns": 100,
                    "handicap": "HANDICAP_KING", "speed": "GAMESPEED_QUICK", "slots": [3, 1, 2], "players": [seat, rival]}
        return dict(SETTINGS)

    def leave_to_main_menu(self):
        self.sent.append(("leave",))
        return {"ok": True}

    def has_state(self, name):
        return False

    def front_end_screen(self):
        return "MainMenu"


class TheStartButton(unittest.TestCase):
    def test_its_body_is_read_out_of_the_screens_file_as_the_game_has_it(self):
        self.assertEqual(benchmark_scenario.start_button_of(SCREEN_LUA),
                         "\tPreGame.Reset();\n\tif(playerIndex ~= nil) then\n\t\tUI.MoveScenarioPlayerToSlot( playerIndex, 0 );\n"
                         "\tend\n\tEvents.SerialEventStartGame();")

    def test_a_screen_that_registers_it_another_way_or_twice_is_refused(self):
        for wrong in (SCREEN_LUA.replace("Controls.StartButton", "Controls.GoButton"), SCREEN_LUA + SCREEN_LUA,
                      SCREEN_LUA.replace("end);", "end)")):
            with self.assertRaises(benchmark_run.Refused):
                benchmark_scenario.start_button_of(wrong)

    def test_the_screens_lua_is_beside_its_xml_under_the_games_folder_in_lower_case(self):
        self.assertEqual(benchmark_scenario.screen_lua_file(Path("/game/steamassets"), SCREEN_FILE),
                         Path("/game/steamassets/assets/dlc/expansion2/scenarios/scrambleafricascenario/scrambleforafricaloadscreen.lua"))


class NamesAndEntries(unittest.TestCase):
    def test_a_save_is_named_by_its_scenario_its_side_and_the_difficulty(self):
        self.assertEqual(benchmark_scenario.save_name(AFRICA, OTTOMANS), "scenario-scrambleforafrica-the-ottomans-king")
        self.assertEqual(benchmark_scenario.save_name(AFRICA, {**BELGIUM, "name": "Kievan Rus'"}), "scenario-scrambleforafrica-kievan-rus-king")
        self.assertEqual(benchmark_scenario.save_name(AFRICA, {**BELGIUM, "name": "Almorávids"}), "scenario-scrambleforafrica-almoravids-king")

    def test_a_scenario_with_one_side_and_no_pick_has_no_side_in_its_saves_name(self):
        self.assertEqual(benchmark_scenario.sides_of({"sides": []}), [NO_PICK])
        self.assertEqual(benchmark_scenario.save_name(benchmark_scenario.scenario_of("mongols"), NO_PICK), "scenario-mongols-king")

    def test_a_sides_benchmark_carries_the_scenarios_turns_and_how_it_is_won(self):
        self.assertEqual(benchmark_scenario.entry_of(AFRICA, BELGIUM),
                         {"id": "scenario-scrambleforafrica-belgium-king", "class": "scenario",
                          "save": "scenario-scrambleforafrica-belgium-king", "turns": 100, "won_by": "points",
                          "texts": "scenario-scrambleforafrica.md"})
        goal = benchmark_scenario.entry_of(benchmark_scenario.scenario_of("civilwar"), {**BELGIUM, "name": "Union"})
        self.assertEqual((goal["id"], goal["turns"], goal["won_by"], goal["victories"], goal["texts"]),
                         ("scenario-civilwar-union-king", 50, "goal", ["VICTORY_DOMINATION"], "scenario-civilwar.md"))

    def test_the_new_world_deluxe_tells_the_americans_and_the_europeans_each_their_own_texts(self):
        inca = {"index": 5, "civilization": "CIVILIZATION_INCA", "name": "The Inca"}
        spain = {"index": 0, "civilization": "CIVILIZATION_SPAIN", "name": "Spain"}
        self.assertEqual(benchmark_scenario.entry_of(DELUXE, inca)["texts"], "scenario-newworlddeluxe-americans.md")
        self.assertEqual(benchmark_scenario.entry_of(DELUXE, spain)["texts"], "scenario-newworlddeluxe-europeans.md")

    def test_every_scenarios_entry_is_a_benchmark_of_the_list(self):
        for scenario in benchmark_scenario.SCENARIOS:
            with self.subTest(scenario["key"]):
                self.assertEqual(benchmark_set.faults_of(benchmark_scenario.entry_of(scenario, BELGIUM)), [])

    def test_a_scenario_that_is_not_one_of_the_twelve_is_refused_with_the_ones_there_are(self):
        with self.assertRaises(benchmark_run.Refused) as caught:
            benchmark_scenario.scenario_of("atlantis")
        self.assertIn("there are: mongols, newworld", str(caught.exception))
        self.assertEqual(len(benchmark_scenario.SCENARIOS), 12)


class Hosting(unittest.TestCase):
    """The game's save folder, the folder of kept saves with its list of benchmarks, and the game's own files, all
    temporary."""

    def setUp(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.game_saves, self.kept, self.assets = tmp / "Saves" / "single", tmp / "kept", tmp / "steamassets"
        for folder in (self.game_saves, self.kept):
            folder.mkdir(parents=True)
        self.enterContext(mock.patch.dict(os.environ, {"CIV5_SAVES_DIR": str(self.game_saves)}))
        self.benchmarks = self.kept / "benchmarks.json"
        self.benchmarks.write_text(json.dumps({"format": benchmark_set.FORMAT, "benchmarks": []}))
        lua = benchmark_scenario.screen_lua_file(self.assets, SCREEN_FILE)
        lua.parent.mkdir(parents=True)
        lua.write_bytes(SCREEN_LUA.encode("latin-1"))

    def save_game(self, g, name):
        (self.game_saves / f"{name}.Civ5Save").write_text(f"the save of {g.played}")
        g.sent.append(("save", name))
        return name

    def host(self, g, only=None):
        return benchmark_scenario.host(g, AFRICA, only, self.kept, self.benchmarks, self.assets, save_game=self.save_game)

    def test_every_side_is_started_at_king_by_the_start_buttons_own_code_saved_and_read_back(self):
        g = FakeGame([BELGIUM, OTTOMANS])
        self.assertEqual(self.host(g), ["scenario-scrambleforafrica-belgium-king", "scenario-scrambleforafrica-the-ottomans-king"])
        starts = [sent for sent in g.sent if sent[0] == "start"]
        self.assertEqual([(side, handicap) for _, side, handicap, _ in starts], [(0, "HANDICAP_KING"), (1, "HANDICAP_KING")])
        self.assertEqual(starts[0][3], benchmark_scenario.start_button_of(SCREEN_LUA))
        self.assertEqual([sent[0] for sent in g.sent[:6]], ["open", "start", "save", "leave", "load", "leave"],
                         "a side is saved, the game left, and the save loaded once more to be read")
        self.assertEqual(g.sent[-1], ("close", 95), "with nothing left to host the setup screen is left for the main menu")

    def test_a_sides_save_is_kept_with_its_manifest_and_entered_in_the_list_of_benchmarks(self):
        self.host(FakeGame([BELGIUM, OTTOMANS]))
        manifest = json.loads((self.kept / "scenario-scrambleforafrica-the-ottomans-king.json").read_text())
        self.assertEqual((manifest["civilization"], manifest["kind"], manifest["turns"], manifest["seeds"]),
                         ("The Ottomans", "opening", 100, 1))
        self.assertEqual(manifest["origin"], {"how": "hosted", "scenario": "Scramble for Africa", "mod": AFRICA["mod"],
                                              "side": 1, "handicap": "HANDICAP_KING", "at": manifest["origin"]["at"]})
        self.assertEqual((self.kept / manifest["save"]).read_text(), "the save of The Ottomans")
        listed = benchmark_set.read(self.benchmarks)
        self.assertEqual(list(listed), ["scenario-scrambleforafrica-belgium-king", "scenario-scrambleforafrica-the-ottomans-king"])
        self.assertEqual(listed["scenario-scrambleforafrica-belgium-king"], benchmark_scenario.entry_of(AFRICA, BELGIUM))

    def test_a_scenario_with_no_observer_slot_is_kept_all_the_same(self):
        """The New World Deluxe closes its unused slots (the fake game's slots are 3, 1 and 2). Only the engine
        playing a seat needs an observer slot, and no scenario benchmark has a run of the built-in AI."""
        self.assertEqual(len(self.host(FakeGame([BELGIUM]))), 1)

    def test_a_side_that_is_kept_is_left_alone(self):
        """Its save may have runs recorded against it: a recording names the save by its hash."""
        kept_manifest = self.kept / "scenario-scrambleforafrica-belgium-king.json"
        kept_manifest.write_text("kept before")
        g = FakeGame([BELGIUM, OTTOMANS])
        self.assertEqual(self.host(g), ["scenario-scrambleforafrica-the-ottomans-king"])
        self.assertEqual(kept_manifest.read_text(), "kept before")
        self.assertEqual([sent[1] for sent in g.sent if sent[0] == "start"], [1])
        self.assertEqual(self.host(g), [], "and with every side kept nothing is started")

    def test_one_side_can_be_asked_for_by_its_place_on_the_screen(self):
        g = FakeGame([BELGIUM, OTTOMANS])
        self.assertEqual(self.host(g, only=1), ["scenario-scrambleforafrica-the-ottomans-king"])
        with self.assertRaises(benchmark_run.Refused) as caught:
            self.host(g, only=2)
        self.assertIn("has the sides 0 to 1", str(caught.exception))

    def test_a_game_that_started_on_another_side_is_not_saved_and_is_left(self):
        g = FakeGame([BELGIUM, OTTOMANS], starts_as="England")
        with self.assertRaises(benchmark_run.Refused) as caught:
            benchmark_scenario.host(g, AFRICA, None, self.kept, self.benchmarks, self.assets,
                                    save_game=lambda *_: self.fail("saved"))
        self.assertIn("started on 'England', not on the side asked for, 'Belgium'", str(caught.exception))
        self.assertEqual(g.sent[-1], ("leave",))
        self.assertEqual(benchmark_set.read(self.benchmarks), {})

    def test_a_scenario_with_no_pick_is_started_as_its_screen_has_it(self):
        g = FakeGame([])
        mongols = benchmark_scenario.scenario_of("mongols")
        made = benchmark_scenario.host(g, mongols, None, self.kept, self.benchmarks, self.assets, save_game=self.save_game)
        self.assertEqual(made, ["scenario-mongols-king"])
        self.assertEqual([sent[1] for sent in g.sent if sent[0] == "start"], [None])


class TheCommand(unittest.TestCase):
    def run_main(self, *argv) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = benchmark_scenario.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_with_nothing_asked_the_twelve_scenarios_are_listed_with_the_rules_each_runs_on(self):
        code, out, _err = self.run_main()
        self.assertEqual((code, len(out.splitlines())), (0, 12))
        self.assertIn("mongols: Rise of the Mongols, on the base game, 100 turns, won by goal", out)
        self.assertIn("scrambleforafrica: Scramble for Africa, on Brave New World, 100 turns, won by points", out)

    def test_a_scenario_on_rules_the_harness_cannot_read_is_not_hosted(self):
        """Until 2026-11-29 that was every scenario without Brave New World (live 2026-11-28, Rise of the Mongols: the
        briefing failed, and the read of the units after it took the game down). A save nobody can be given is no
        benchmark, so a rule set the runtime does not know is still refused before the game is asked anything."""
        unreadable = {**benchmark_scenario.scenario_of("mongols"), "rules": "rules of a fourth kind"}
        with mock.patch("harness.game.Game", side_effect=AssertionError("the game was asked")), \
                mock.patch.object(benchmark_scenario, "scenario_of", return_value=unreadable):
            code, _out, err = self.run_main("--host", "mongols")
        self.assertEqual(code, 2)
        self.assertIn("runs on rules of a fourth kind, which the harness cannot read", err)

    def test_every_scenario_runs_on_rules_the_harness_reads(self):
        self.assertEqual([s["key"] for s in benchmark_scenario.SCENARIOS if s["rules"] not in benchmark_scenario.PLAYABLE_RULES], [])
        by_rules = {rules: sum(1 for s in benchmark_scenario.SCENARIOS if s["rules"] == rules) for rules in benchmark_scenario.PLAYABLE_RULES}
        self.assertEqual(by_rules, {"the base game": 6, "Gods & Kings": 3, "Brave New World": 3})


class TheKeptScenarioBenchmarks(unittest.TestCase):
    """The scenario benchmarks of saves/benchmark/benchmarks.json against the table they were entered from."""

    def test_a_kept_scenario_benchmark_has_its_scenarios_turns_and_way_of_winning(self):
        kept = [b for b in benchmark_set.read().values() if b["class"] == "scenario"]
        self.assertTrue(kept)
        for benchmark in kept:
            with self.subTest(benchmark["id"]):
                scenario = benchmark_scenario.scenario_of(benchmark["id"].split("-")[1])
                self.assertEqual((benchmark["turns"], benchmark["won_by"], benchmark.get("victories")),
                                 (scenario["turns"], scenario["won_by"], scenario.get("victories")))
                self.assertIn(scenario["rules"], benchmark_scenario.PLAYABLE_RULES)


if __name__ == "__main__":
    unittest.main()
