"""A scenario's own screens are read where they live, word for word (GitLab #218).

Two of the game's scenarios keep what a player has to know on a screen of their own: Wonder Status in Wonders of
the Ancient World (what still locks each Wonder) and Victory Status in Empires of the Smoky Skies (who holds the
five Titles). Their rows are instances with no name another screen could look them up by, so `Game.scenario_status`
reads each in the screen's own Lua state and hands back the labels as they stand.
"""
import unittest
import unittest.mock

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
        reads_a_screen = lua == reads._STATUS_LINE or lua in (screen["rows"] for screen in reads.SCENARIO_SCREENS.values())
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


if __name__ == "__main__":
    unittest.main()
