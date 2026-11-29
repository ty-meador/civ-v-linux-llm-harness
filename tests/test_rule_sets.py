"""The rule set of the loaded game: what a base-game or Gods & Kings game lacks is left out or refused, in one place.

A scenario's mod names the rule set it runs on and blocks the others, so six of the game's twelve scenarios are
base-game games and three are Gods & Kings games. Live 2026-11-28/29, Rise of the Mongols (the base game): the
briefing failed on `Player:GetFaith`, and the read of a Worker's actions took the game process down, because
`Plot:GetYieldWithBuild` was asked for a fifth and sixth yield in a game that has four. `rules.lua` asks the game
which rule set it is played by; these tests give it the answers of the three.
"""
import unittest

import test_mcp_safety as support

GODS_AND_KINGS_ID = "0E3751A1-F840-4e1b-9706-519BF484E59D"

# What the game answered in each rule set (logs/boards probe, 2026-11-29): the expansions that are active, the
# yields in its own table, and a city's hit points (a define in the base game, the city's own call after it).
BASE_GAME = """
ContentManager = { IsActive = function() return false end }
local rows = { { ID = 0, Type = 'YIELD_FOOD' }, { ID = 1, Type = 'YIELD_PRODUCTION' }, { ID = 2, Type = 'YIELD_GOLD' },
               { ID = 3, Type = 'YIELD_SCIENCE' } }
GameInfo = { Yields = setmetatable({}, { __call = function()
  local i = 0
  return function() i = i + 1; return rows[i] end
end }) }
GameDefines = { MAX_CITY_HIT_POINTS = 25 }
"""
GODS_AND_KINGS = "ContentManager = { IsActive = function(id) return id == '%s' end }" % GODS_AND_KINGS_ID


class RuleSetTests(unittest.TestCase):
    run_lua = support.LuaRuntimeTests.run_lua

    def setUp(self):
        support.LuaRuntimeTests.setUp(self)

    def test_the_rule_set_is_named_with_the_systems_the_game_does_not_have(self):
        self.run_lua("""
        local facts = H.rule_set_facts()
        assert(facts.rules == 'Brave New World' and facts.without == nil, H.json(facts))
        """)
        self.run_lua(GODS_AND_KINGS + """
        local facts = H.rule_set_facts()
        assert(facts.rules == 'Gods & Kings', H.json(facts))
        local without = table.concat(facts.without, ' ')
        assert(without:find('trade_routes') and without:find('world_congress') and without:find('tourism'), without)
        assert(not without:find('religion') and not without:find('espionage'), without)
        """)
        self.run_lua(BASE_GAME + """
        local facts = H.rule_set_facts()
        assert(facts.rules == 'the base game', H.json(facts))
        local without = table.concat(facts.without, ' ')
        assert(without:find('religion') and without:find('espionage') and without:find('trade_routes'), without)
        """)

    def test_a_systems_own_entry_refuses_in_a_game_without_the_system_and_says_why(self):
        self.run_lua(BASE_GAME + """
        local r = H.religion_overview(0)
        assert(r.ok == false and r.no_system == 'religion', H.json(r))
        assert(r.err:find('this game has no religion', 1, true) and r.err:find('the base game', 1, true)
               and r.err:find('came with Gods & Kings', 1, true), r.err)
        assert(H.league_status(0).no_system == 'world_congress')
        assert(H.trade_routes(0).no_system == 'trade_routes')
        """)

    def test_the_same_entry_runs_where_the_game_has_the_system(self):
        self.run_lua(GODS_AND_KINGS + """
        local ran = false
        Players = { [0] = setmetatable({}, { __index = function() ran = true; error('the entry itself ran') end }) }
        local ok, r = pcall(H.religion_overview, 0)
        assert(ran and not ok, 'Gods & Kings has religion: the entry is called, not refused')
        assert(H.league_status(0).no_system == 'world_congress', 'and it has no World Congress')
        """)

    def test_an_unknown_system_is_an_error_and_not_a_quiet_no(self):
        self.run_lua("""
        local ok, err = pcall(H._ns.has, 'tourists')
        assert(not ok and tostring(err):find('knows no system named tourists', 1, true), tostring(err))
        """)

    def test_a_plot_is_asked_only_for_the_yields_the_game_has(self):
        """The crash of 2026-11-29: a yield past the game's own four reads beyond its array."""
        self.run_lua(BASE_GAME + """
        local asked = {}
        local plot = { CalculateYield = function(_, id)
          asked[#asked + 1] = id
          if id > 3 then error('past the array of the base game') end
          return id == 0 and 2 or 0
        end }
        local y = H._ns.plot_yields(plot)
        assert(y.food == 2 and y.culture == nil and y.faith == nil, H.json(y))
        assert(table.concat(asked, ',') == '0,1,2,3', table.concat(asked, ','))
        """)

    def test_a_brave_new_world_plot_is_asked_for_all_six(self):
        self.run_lua("""
        local plot = { CalculateYield = function(_, id) return id + 1 end }
        local y = H._ns.plot_yields(plot)
        assert(y.food == 1 and y.culture == 5 and y.faith == 6, H.json(y))
        """)

    def test_a_citys_hit_points_are_a_define_in_the_base_game_and_the_citys_own_after_it(self):
        self.run_lua(BASE_GAME + """
        assert(H._ns.city_max_hit_points({}) == 25, 'the base game: every city has the define, and no call for it')
        """)
        self.run_lua(GODS_AND_KINGS + """
        assert(H._ns.city_max_hit_points({ GetMaxHitPoints = function() return 240 end }) == 240)
        """)

    def test_an_original_major_capital_is_told_without_the_call_brave_new_world_has(self):
        self.run_lua(BASE_GAME + """
        Players = { [0] = { IsMinorCiv = function() return false end }, [22] = { IsMinorCiv = function() return true end } }
        local function city(original, first_owner)
          return { IsOriginalCapital = function() return original end, GetOriginalOwner = function() return first_owner end }
        end
        local is = H._ns.is_original_major_capital
        assert(is(city(true, 0)) == true, 'a major\\'s first capital')
        assert(is(city(true, 22)) == false, 'a city-state\\'s capital is no major capital')
        assert(is(city(false, 0)) == false, 'a later city of a major')
        """)

    def test_a_purchase_with_faith_is_refused_before_any_call_where_there_is_no_faith(self):
        self.run_lua(BASE_GAME + """
        Players = { [0] = setmetatable({}, { __index = function() error('no call may reach the game') end }) }
        for _, entry in ipairs({ 'purchase_cost', 'purchase_check', 'city_purchase' }) do
          local r = H[entry](1, 'ORDER_TRAIN', 'UNIT_MISSIONARY', 'FAITH', 0)
          assert(r.ok == false and r.no_system == 'religion', entry .. ': ' .. H.json(r))
        end
        """)


if __name__ == "__main__":
    unittest.main()
