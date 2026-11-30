"""A scenario's own screens are read where they live, word for word (GitLab #218).

Two of the game's scenarios keep what a player has to know on a screen of their own: Wonder Status in Wonders of
the Ancient World (what still locks each Wonder) and Victory Status in Empires of the Smoky Skies (who holds the
five Titles). Their rows are instances with no name another screen could look them up by, so `Game.scenario_status`
reads each in the screen's own Lua state and hands back the labels as they stand.
"""
import unittest
import unittest.mock

import test_mcp_safety as support
from harness.game import Game
from harness.game_parts import reads

LINE_STATE = r"Assets\dlc\dlc_06\Scenarios\wonderscenario\turnsremaining"


class FakeTuner:
    """The states of a game and what a screen's own Lua prints; every command sent is kept in order."""

    def __init__(self, states: dict[int, str], printed: dict):
        self._states, self.printed, self.sent = states, printed, []

    def states(self) -> dict[int, str]:
        return self._states

    def exec(self, state, lua, timeout=None, check=True):
        self.sent.append((state, lua))
        reads_a_screen = (lua == reads._STATUS_LINE or lua in (screen["rows"] for screen in reads.SCENARIO_SCREENS.values())
                          or "loadstring" in lua)   # a long read is shipped in pieces and compiled where it runs
        return self.printed.get(state, []) if reads_a_screen else []


def game(states: dict[int, str], printed: dict | None = None, added: list[str] | None = None, active: int = 0) -> Game:
    """A seat-0 game whose runtime names `added` as the screens of the scenario's mod, `active` holding the turn."""
    g = Game.__new__(Game)
    g.c = FakeTuner(states, printed or {})
    g.seat = 0
    g.h = lambda name, pid=None: name
    g.q = lambda call: {"scenario_screens": [LINE_STATE] if added is None else added, "game_facts": {"active_player": active}}[call]
    return g


class ScenarioScreensTests(unittest.TestCase):
    def setUp(self):
        patcher = unittest.mock.patch.object(reads, "_SCREEN_FILLS_IN", 0)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_wonder_status_is_the_screens_rows_with_what_it_hides_left_out(self):
        g = game({4: "InGame", 9: "WonderStatus"}, {9: [
            "row\tPyramids (420/600)\tCULTURAL ([ICON_CULTURE] Culture)\tLocked\t\t\t",
            "row\tGreat Library (90/185 [ICON_PRODUCTION])\tSCIENTIFIC (Technologies)\tUnder construction in Thebes\tLocked by Greece (8/20)\t\t",
            "row\tThe Oracle\tMYSTICAL WONDERS\t\t\tBuilt by the Egyptian Empire in Memphis\t",
            "help\tSend a Great Person within 2 tiles of [COLOR_POSITIVE_TEXT]Memphis[ENDCOLOR] to consult the Oracle.",
        ]})
        out = g.scenario_status()
        self.assertTrue(out["ok"])
        self.assertNotIn("status", out, "this scenario keeps no line: its account is the screen")
        (screen,) = out["screens"]
        self.assertEqual(screen["screen"], "Wonder Status")
        self.assertEqual(screen["rows"][0], {"wonder": "Pyramids (420/600)", "heading": "CULTURAL ( Culture)", "status": "Locked"})
        self.assertEqual(screen["rows"][1]["furthest_rival"], "Locked by Greece (8/20)")
        self.assertEqual(screen["rows"][2], {"wonder": "The Oracle", "heading": "MYSTICAL WONDERS", "built": "Built by the Egyptian Empire in Memphis"})
        self.assertEqual(screen["help"], "Send a Great Person within 2 tiles of Memphis to consult the Oracle.")
        self.assertEqual([state for state, _lua in g.c.sent], [LINE_STATE, 9], "it refreshes itself: it is not put up to be read")

    def test_a_screen_that_fills_in_only_while_shown_is_put_up_read_and_taken_down(self):
        g = game({4: "InGame", 12: r"Assets\DLC\Expansion\Scenarios\SteampunkScenario\VictoryStatus"},
                 {LINE_STATE: ["Titles held: 1 of 3"],
                  12: ["help\tHold three Titles for five turns.", "row\tMost Honourable\tYou: 12, Vernia: 9\tThe most advanced army"]})
        out = g.scenario_status()
        self.assertEqual(out["status"], ["Titles held: 1 of 3"])
        self.assertEqual(out["screens"][0]["rows"], [{"title": "Most Honourable", "standing": "You: 12, Vernia: 9",
                                                      "how_it_is_held": "The most advanced army"}])
        self.assertEqual([lua for _state, lua in g.c.sent],
                         [reads._STATUS_LINE, reads._SCREEN_PUT_UP, reads.SCENARIO_SCREENS["VictoryStatus"]["rows"],
                          reads._SCREEN_TAKEN_DOWN])

    def test_a_scenarios_line_is_the_labels_words_with_the_markup_gone(self):
        g = game({4: "InGame"}, {LINE_STATE: ["Major Civs to Destroy: [COLOR_POSITIVE_TEXT]5[ENDCOLOR][NEWLINE]Turns Left: 100"]})
        out = g.scenario_status()
        self.assertEqual((out["ok"], out["status"], "screens" in out), (True, ["Major Civs to Destroy: 5\nTurns Left: 100"], False))

    def test_every_turn_status_of_a_scenario_carries_the_line(self):
        g = game({4: "InGame"}, {LINE_STATE: ["61 turns remaining."]})
        status = {"turn": 3, "scenario_screens": [LINE_STATE], **dict.fromkeys(Game.MODAL_FLAGS, False)}
        g.q = lambda call: dict(status)
        g._note_happiness = g._note_military = lambda ts: None
        ts = g.turn_state()
        self.assertEqual(ts["scenario"], ["61 turns remaining."])
        self.assertNotIn("scenario_screens", ts, "the states' names are the client's business, not the player's")

    def test_off_this_seats_turn_and_in_a_stock_game_nothing_is_read(self):
        other_seat = game({4: "InGame", 9: "WonderStatus"}, active=3)
        self.assertIn("whose turn it is", other_seat.scenario_status()["err"])
        self.assertEqual(other_seat.c.sent, [], "a screen is written for the player whose turn it is")
        stock = game({4: "InGame"}, added=[])
        self.assertIn("this game is no scenario", stock.scenario_status()["err"])
        self.assertEqual(stock.c.sent, [])

    def test_neither_a_line_nor_a_screen_is_a_refusal(self):
        out = game({4: "InGame"}).scenario_status()
        self.assertEqual(out["ok"], False)
        self.assertIn("shows no line and no screen", out["err"])

    def test_every_screens_lua_fits_one_tuner_command(self):
        for name, screen in reads.SCENARIO_SCREENS.items():
            self.assertLess(len(screen["rows"].encode("utf-8")), Game.command_budget(), name)


ORACLE = "Should Great Scientist consult the Oracle?[NEWLINE][NEWLINE]Will last for 5 turns."
ORACLE_WORDS = "Should Great Scientist consult the Oracle?\n\nWill last for 5 turns."


class OracleTuner(FakeTuner):
    """Wonders of the Ancient World with the Oracle's dialog up until one of its two buttons' handlers runs."""

    def __init__(self, asked: bool = True):
        super().__init__({4: "InGame", 9: "WonderStatus"}, {})
        self.asked, self.states_read = asked, 0

    def states(self) -> dict[int, str]:
        self.states_read += 1
        return super().states()

    def exec(self, state, lua, timeout=None, check=True):
        self.sent.append((state, lua))
        question = reads.SCENARIO_QUESTIONS["WonderStatus"]
        if lua == question["asked"]:
            return [ORACLE] if self.asked else []
        if lua in question["answers"].values():
            self.asked = False
        return []


def oracle_game(asked: bool = True) -> Game:
    g = game({}, added=[LINE_STATE])
    g.c = OracleTuner(asked)
    g._settle = lambda read, done, timeout=3.0, **_: (read(), True)
    return g


class ScenarioQuestionTests(unittest.TestCase):
    """The Oracle of Wonders of the Ancient World asks on a dialog of the scenario's own (GitLab #218): no popup the
    engine knows, no end-turn blocker. question() reads it and answer() presses the dialog's own button."""

    def test_the_question_is_read_in_its_own_words_with_its_two_answers(self):
        out = oracle_game().scenario_question()
        self.assertEqual((out["pending"], out["question"], out["choices"]), (True, ORACLE_WORDS, ["yes", "no"]))
        self.assertEqual(out["answers"], [{"tool": "answer", "args": {"choice": "yes"}}, {"tool": "answer", "args": {"choice": "no"}}])

    def test_an_answer_runs_the_handler_of_the_dialogs_own_button(self):
        for choice, handler in (("yes", "OnConsultOracle(); OnClose()"), ("no", "OnRefuseOracle()")):
            g = oracle_game()
            out = g.answer_scenario_question(choice)
            self.assertEqual((out["ok"], out["answered"]), (True, choice))
            self.assertIn(("WonderStatus", handler), g.c.sent)

    def test_another_word_is_refused_with_the_two_it_takes_and_nothing_is_pressed(self):
        g = oracle_game()
        out = g.answer_scenario_question("maybe")
        self.assertEqual((out["ok"], out["choices"]), (False, ["yes", "no"]))
        self.assertFalse(any(lua.startswith("On") for _state, lua in g.c.sent))

    def test_with_no_dialog_up_nothing_is_pending_and_an_answer_is_refused(self):
        g = oracle_game(asked=False)
        self.assertEqual(g.scenario_question(), {"ok": True, "pending": False})
        self.assertEqual(g.answer_scenario_question("yes")["ok"], False)

    def test_a_scenario_without_such_a_screen_is_never_asked_and_its_states_are_listed_once(self):
        g = game({4: "InGame"}, added=[LINE_STATE])
        states_read = []
        g.c.states = lambda: states_read.append(1) or {4: "InGame"}
        for _ in range(3):
            self.assertIsNone(g.scenario_question_asked([LINE_STATE]))
        self.assertEqual(len(states_read), 1, "every turn status asks: the states of a game are listed once a scenario")
        self.assertEqual(g.c.sent, [])

    def test_the_turn_status_names_it_and_question_and_answer_route_on_it(self):
        from harness import gate as G
        from harness.surface import dispatch as D
        g = oracle_game()
        status = {"turn": 40, "scenario_screens": [LINE_STATE], **dict.fromkeys(Game.MODAL_FLAGS, False)}
        g.q = lambda call: dict(status)
        g._note_happiness = g._note_military = lambda ts: None
        ts = g.turn_state()
        self.assertEqual(ts["scenario_question"]["question"], ORACLE_WORDS)
        self.assertEqual(G.screenless_question(ts), G.SCENARIO_QUESTION)
        self.assertEqual(D.question_read(None, G.SCENARIO_QUESTION), D.Call("scenario_question_options", {}))
        routed = D.resolve("answer", {"choice": "yes"}, {}, None, G.SCENARIO_QUESTION)
        self.assertEqual((routed.tool, routed.args), ("answer_scenario_question", {"choice": "yes"}))
        self.assertEqual(G.screenless_question({**ts, "blocking_name": "ENDTURN_BLOCKING_STEAL_TECH"}), "ENDTURN_BLOCKING_STEAL_TECH",
                         "a question that holds up the turn's end is asked first")



class VictoryScreenTests(unittest.TestCase):
    """The Victory Progress screen is read where it lives too: four scenarios replace it (GitLab #218)."""

    RENAISSANCE = ["score\tCities\t5", "score\tTechnologies\t84", "score\tSpecial Scenario\t250", "score\tSCORE\t339",
                   "domination\t\t13 Players are still in control of their [ICON_CAPITAL] Capitals.",
                   "diplomatic\t\tWinning election does not end scenario.", "votes_have\t\t3", "votes_of\t\t39",
                   "diplomatic\t\tTotal Available Diplomatic Votes: 39", "diplomatic\t\tVatican City receives 1 extra vote"]

    def victory_game(self, printed: list[str], active: int = 0) -> Game:
        g = game({4: "InGame", 172: "VictoryProgress"}, {reads.VICTORY_SCREEN_STATE: printed}, active=active)
        table = {"civs": [{"civ": "Austria", "you": True, "score": 339, "votes": 3}], "needs": {"turns_remaining": 120}}
        answers = {"victory_progress": table, "game_facts": {"active_player": active}}
        g.q = lambda call: answers[call]
        return g

    def test_the_score_is_read_line_by_line_under_the_games_own_captions(self):
        screen = self.victory_game(self.RENAISSANCE).victory_progress()["screen"]
        self.assertEqual(screen["score"], [{"line": "Cities", "points": 5}, {"line": "Technologies", "points": 84},
                                           {"line": "Special Scenario", "points": 250}, {"line": "SCORE", "points": 339}])

    def test_each_victorys_box_is_its_own_words_and_a_hidden_number_is_not_there(self):
        screen = self.victory_game(self.RENAISSANCE).victory_progress()["screen"]
        self.assertEqual(screen["domination"], ["13 Players are still in control of their Capitals."])
        self.assertEqual(screen["diplomatic"], ["Winning election does not end scenario.",
                                                "Total Available Diplomatic Votes: 39", "Vatican City receives 1 extra vote"])
        self.assertEqual(screen["votes"], {"have": 3, "of": 39}, "this scenario hides what its vote takes")
        self.assertNotIn("science", screen)

    def test_the_table_stands_beside_the_screen(self):
        out = self.victory_game(self.RENAISSANCE).victory_progress()
        self.assertEqual(out["civs"][0]["votes"], 3)
        self.assertEqual(out["needs"], {"turns_remaining": 120})

    def test_the_screen_is_run_in_its_own_state_by_its_own_functions(self):
        g = self.victory_game(self.RENAISSANCE)
        g.victory_progress()
        self.assertEqual({state for state, _lua in g.c.sent}, {reads.VICTORY_SCREEN_STATE})
        self.assertIn("SetupScreen()", reads._VICTORY_SCREEN)
        self.assertIn("PopulateDiploScreen()", reads._VICTORY_SCREEN)

    def test_off_this_seats_turn_the_screen_is_another_players_and_only_the_table_is_told(self):
        g = self.victory_game(self.RENAISSANCE, active=3)
        out = g.victory_progress()
        self.assertNotIn("screen", out)
        self.assertEqual(g.c.sent, [])

    def test_what_the_screens_own_code_prints_while_it_fills_in_is_not_a_line_of_it(self):
        screen = self.victory_game(["Populating domination", *self.RENAISSANCE]).victory_progress()["screen"]
        self.assertEqual(sorted(screen), ["diplomatic", "domination", "score", "votes"])

    def test_a_game_whose_screen_shows_nothing_has_no_screen_block(self):
        self.assertNotIn("screen", self.victory_game([]).victory_progress())


if __name__ == "__main__":
    unittest.main()



SCREEN = """
PRINTED = {}
print = function(line) PRINTED[#PRINTED + 1] = line end
Locale = { ConvertTextKey = function(key) return CAPTIONS[key] or key end }
CAPTIONS = { TXT_KEY_VP_TECH = 'Seoul and Beijing', TXT_KEY_VP_FUTURE_TECH = 'Combat Kills', TXT_KEY_VP_SCORE = 'SCORE' }
HIDDEN, TEXT = {}, {}
local function label(id) return { IsHidden = function() return HIDDEN[id] or false end, GetText = function() return TEXT[id] end } end
Controls = {}
for _, id in ipairs({ 'TimeStack', 'Tech', 'FutureTech', 'Score', 'DominationLabel', 'DiploBox', 'UNInfo', 'VotesHave',
                      'VotesTotal', 'VotesNeeded', 'TotalDiploVotes', 'NeededVotes', 'TechBox', 'SpaceInfo' }) do
  Controls[id] = label(id)
end
function SetupScreen()
  TEXT.Tech, TEXT.FutureTech, TEXT.Score = 40, 12, 52
  TEXT.DominationLabel = '4 Players are still in control of their Capitals.'
  TEXT.UNInfo, TEXT.VotesHave, TEXT.VotesTotal, TEXT.VotesNeeded = 'United Nations built by: Nobody', 2, 9, 5
end
"""


class VictoryScreenLuaTests(unittest.TestCase):
    """What the read runs on the screen, against a screen of labels (the old screens' names, as Fall of Rome has them)."""
    run_lua = support.LuaRuntimeTests.run_lua

    def setUp(self):
        support.LuaRuntimeTests.setUp(self)
        self.run_lua(SCREEN)

    def read(self, before: str, check: str) -> None:
        self.run_lua(before + "\n" + reads._VICTORY_SCREEN + "\nlocal all = table.concat(PRINTED, ' | ')\n" + check)

    def test_the_lines_are_the_labels_the_screen_has_under_the_games_captions(self):
        self.read("", """
        assert(PRINTED[1] == 'score\\tSeoul and Beijing\\t40' and PRINTED[2] == 'score\\tCombat Kills\\t12', all)
        assert(PRINTED[3] == 'score\\tSCORE\\t52', 'this screen has no Cities line and none is made up: ' .. all)
        assert(all:find('domination\\t\\t4 Players', 1, true), all)
        """)

    def test_a_hidden_box_and_a_hidden_number_are_not_read(self):
        self.read("HIDDEN.TimeStack = true; HIDDEN.VotesNeeded = true; HIDDEN.TechBox = true; TEXT.SpaceInfo = 'stale'", """
        assert(not all:find('score', 1, true), 'a game without the Time victory hides the score: ' .. all)
        assert(not all:find('votes_needed', 1, true) and all:find('votes_have\\t\\t2', 1, true), all)
        assert(not all:find('science', 1, true), all)
        """)

    def test_the_diplomatic_details_are_filled_in_where_the_screen_has_them(self):
        self.read("function PopulateDiploScreen() TEXT.TotalDiploVotes = 'Total Available Diplomatic Votes: 9' end", """
        assert(all:find('diplomatic\\t\\tTotal Available Diplomatic Votes: 9', 1, true), all)
        """)

    def test_a_screen_without_a_diplomatic_details_page_is_read_without_it(self):
        self.read("", "assert(all:find('votes_needed\\t\\t5', 1, true) and not all:find('Total Available', 1, true), all)")
