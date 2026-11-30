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

    def test_a_deals_items_name_their_giver_where_an_item_has_six_values(self):
        """Live 2026-11-29, Rise of the Mongols: both halves of an exchange of open borders came "from" Jin."""
        self.run_lua(BASE_GAME + """
        TradeableItems = { TRADE_ITEM_OPEN_BORDERS = 6 }
        local rows = { { 6, 30, -1, 0, 0, 8 }, { 6, 30, -1, 0, 0, 0 } }   -- type, duration, final turn, data, data, giver
        local at = 0
        local deal = { ResetIterator = function() at = 0 end,
                       GetNextItem = function() at = at + 1; return (table.unpack or unpack)(rows[at] or {}) end,
                       GetOtherPlayer = function() return 8 end }
        local items = H.deal_items(deal, 0)
        assert(#items == 2, H.json(items))
        assert(items[1].type == 'OPEN_BORDERS' and items[1].from == 8 and items[1].from_us == false, H.json(items[1]))
        assert(items[2].from == 0 and items[2].from_us == true, 'our half is ours: ' .. H.json(items[2]))
        """)

    CAPTURED_CITY = """
        ButtonPopupTypes = { BUTTONPOPUP_CITY_CAPTURED = 7 }
        local city = { GetID = function() return 5 end, GetName = function() return 'Dali' end, GetX = function() return 1 end,
                       GetY = function() return 2 end, GetPopulation = function() return 6 end,
                       GetPreviousOwner = function() return 4 end }
        Players = { [0] = { GetCityByID = function() return city end, GetUnhappiness = function() return 10 end,
                            GetUnhappinessForecast = function() return 14 end, GetExcessHappiness = function() return 3 end,
                            CanRaze = function() return true end },
                    [3] = { GetName = function() return 'Dali of old' end } }
        local function choices(r)
          local names = {}
          for _, o in ipairs(r.options) do names[#names + 1] = o.choice end
          return table.concat(names, ' ')
        end
    """

    def test_the_captured_city_popup_is_read_by_the_numbers_of_the_base_game(self):
        """The base game's popup: the gold, then the player a liberation gives the city back to. No culture."""
        self.run_lua(BASE_GAME + self.CAPTURED_CITY + """
        H.popups[7] = { type = 7, player = 0, data1 = 5, data2 = 120, data3 = 3 }
        local r = H.city_capture_options(0)
        assert(r.ok and r.gold == 120 and r.culture == nil and r.great_works == nil, H.json(r))
        assert(choices(r) == 'liberate annex puppet raze', choices(r))
        assert(r.options[1].to == 'Dali of old' and r.options[1].effect == nil, H.json(r.options[1]))
        assert(r.options[2].warmonger == nil, 'no warmonger preview before Brave New World')
        """)

    def test_the_captured_city_popup_is_read_by_the_numbers_of_gods_and_kings(self):
        """Gods & Kings: the gold, the culture, then the player to liberate. Read by Brave New World's numbers the
        player's id stood under Great Works and a liberation was never offered."""
        self.run_lua(GODS_AND_KINGS + self.CAPTURED_CITY + """
        H.popups[7] = { type = 7, player = 0, data1 = 5, data2 = 120, data3 = 40, data4 = 3, option1 = false }
        local r = H.city_capture_options(0)
        assert(r.ok and r.gold == 120 and r.culture == 40 and r.great_works == nil, H.json(r))
        assert(choices(r) == 'liberate annex puppet raze', choices(r))
        H.popups[7].data4 = -1
        assert(choices(H.city_capture_options(0)) == 'annex puppet raze', 'no player to liberate: no such button')
        """)

    def test_a_purchase_with_faith_is_refused_before_any_call_where_there_is_no_faith(self):
        self.run_lua(BASE_GAME + """
        Players = { [0] = setmetatable({}, { __index = function() error('no call may reach the game') end }) }
        for _, entry in ipairs({ 'purchase_cost', 'purchase_check', 'city_purchase' }) do
          local r = H[entry](1, 'ORDER_TRAIN', 'UNIT_MISSIONARY', 'FAITH', 0)
          assert(r.ok == false and r.no_system == 'religion', entry .. ': ' .. H.json(r))
        end
        """)


class CityStateScreenTests(unittest.TestCase):
    """The city-state screen's buttons by rule set: the base game has the pledge alone, sent by its own call; Gods &
    Kings has tribute too, without Brave New World's account of why a demand would be met."""
    run_lua = support.LuaRuntimeTests.run_lua

    WORLD = """
    friends, protecting, pledged, demanded = true, false, {}, {}
    H.city_state_quests = function() return {} end
    local minor = { IsMinorCiv = function() return true end, IsAlive = function() return true end, GetTeam = function() return 9 end,
                    GetName = function() return 'Geneva' end, GetMinorCivFriendshipWithMajor = function() return 35 end,
                    IsFriends = function() return friends end,
                    -- Gods & Kings and later
                    IsProtectedByMajor = function() return protecting end, CanMajorStartProtection = function() return true end,
                    CanMajorBullyGold = function() return true end, GetMinorCivBullyGoldAmount = function() return 120 end,
                    CanMajorBullyUnit = function() return false end }
    Players = { [0] = { GetTeam = function() return 0 end, IsProtectingMinor = function() return protecting end }, [25] = minor }
    Teams = { [0] = { IsHasMet = function() return true end, IsAtWar = function() return false end,
                      CanDeclareWar = function() return true end } }
    Network = { SendPledgeMinorProtection = function(id, on) pledged[#pledged + 1] = 'network ' .. id .. ' ' .. tostring(on) end }
    Game.DoMinorPledgeProtection = function(pid, id, on) pledged[#pledged + 1] = 'game ' .. pid .. ' ' .. id .. ' ' .. tostring(on) end
    """

    def setUp(self):
        support.LuaRuntimeTests.setUp(self)

    def test_the_base_game_has_the_pledge_alone_for_a_friend_and_sends_it_its_own_way(self):
        self.run_lua(BASE_GAME + self.WORLD + """
        local st = H.city_state_actions(25, 0)
        assert(st.ok and st.pledge.can == true and st.protecting == false, H.json(st))
        assert(st.bully_gold == nil and st.bully_unit == nil and st.revoke_pledge == nil, 'no tribute, no way back: ' .. H.json(st))
        assert(H.city_state_action(25, 'pledge', 0).ok and pledged[1] == 'network 25 true', H.json(pledged))
        assert(H.city_state_action(25, 'bully_gold', 0).ok == false, 'tribute is refused where the screen has no such button')
        friends = false
        assert(H.city_state_actions(25, 0).pledge.can == false, 'the button is for a friend')
        protecting = true
        assert(H.city_state_actions(25, 0).pledge == nil, 'and gone once the pledge is made')
        """)

    def test_gods_and_kings_has_tribute_without_the_account_of_why_and_pledges_its_own_way(self):
        self.run_lua(GODS_AND_KINGS + self.WORLD + """
        local st = H.city_state_actions(25, 0)
        assert(st.pledge.can == true and st.bully_gold.can == true and st.bully_gold.gold == 120, H.json(st))
        assert(st.bully_gold.details == nil and st.bully_unit.details == nil, 'the account came with Brave New World')
        assert(H.city_state_action(25, 'pledge', 0).ok and pledged[1] == 'game 0 25 true', H.json(pledged))
        """)


class UnitedNationsVoteTests(unittest.TestCase):
    """The Diplomatic victory before Brave New World is a vote for one civilization (united_nations.lua). Into the
    Renaissance, a Gods & Kings scenario, moves the United Nations to Philosophy and keeps that victory on: its
    blocker holds the turn's end until the vote is cast, and before 2026-11-29 its hint sent the player to the
    World Congress, which such a game does not have."""
    run_lua = support.LuaRuntimeTests.run_lua

    WORLD = """
    ButtonPopupTypes = { BUTTONPOPUP_DIPLO_VOTE = 30 }
    EndTurnBlockingTypes = { ENDTURN_BLOCKING_DIPLO_VOTE = 9, ENDTURN_BLOCKING_UNITS = 3 }
    GameDefines = { MAX_CIV_TEAMS = 5 }
    GameInfo = { Leaders = { [0] = { Description = 'Isabella' }, [1] = { Description = 'Henry' }, [2] = { Description = 'Suleiman' },
                             [3] = { Description = 'Ragnar' }, [4] = { Description = 'Geneva' } } }
    blocker, sent = 9, {}
    local function player(id, alive, minor)
      return { GetTeam = function() return id end, IsAlive = function() return alive end, IsMinorCiv = function() return minor end,
               GetCivilizationShortDescription = function() return 'civ ' .. id end, GetLeaderType = function() return id end,
               GetEndTurnBlockingType = function() return blocker end }
    end
    -- seat 0 has met 1 (alive), 3 (dead) and 4 (a city-state); 2 is alive and unmet
    Players = { [0] = player(0, true, false), [1] = player(1, true, false), [2] = player(2, true, false),
                [3] = player(3, false, false), [4] = player(4, true, true) }
    Teams = {}
    for id = 0, 4 do
      Teams[id] = { GetLeaderID = function() return id end, IsHasMet = function(_, other) return other ~= 2 end }
    end
    Game.GetVotesNeededForDiploVictory = function() return 7 end
    Network = { SendDiploVote = function(id) sent[#sent + 1] = id end }
    local function ids(r)
      local out = {}
      for _, row in ipairs(r.options) do out[#out + 1] = row.player_id end
      return table.concat(out, ',')
    end
    listed = ids
    """

    def setUp(self):
        support.LuaRuntimeTests.setUp(self)

    def test_the_candidates_are_the_vote_screens_own_and_gods_and_kings_lists_no_vote_for_oneself(self):
        self.run_lua(GODS_AND_KINGS + self.WORLD + """
        local r = H.diplo_vote_options(0)
        assert(r.ok and r.pending == true and r.votes_needed_to_win == 7, H.json(r))
        assert(listed(r) == '1', 'met, alive, no city-state, not oneself: ' .. listed(r))
        assert(r.options[1].leader == 'Henry' and r.options[1].civ == 'civ 1' and r.options[1].you == nil, H.json(r.options[1]))
        """)

    def test_the_base_game_lists_the_players_own_civilization_too(self):
        self.run_lua(BASE_GAME + self.WORLD + """
        local r = H.diplo_vote_options(0)
        assert(listed(r) == '0,1', listed(r))
        assert(r.options[1].you == true and r.options[2].you == nil, H.json(r.options))
        """)

    def test_a_vote_goes_out_as_the_screens_button_sends_it_and_only_for_a_listed_civilization(self):
        self.run_lua(GODS_AND_KINGS + self.WORLD + """
        local r = H.cast_diplo_vote(1, 0)
        assert(r.ok and r.voted_for.player_id == 1 and #sent == 1 and sent[1] == 1, H.json(r))
        for _, unlisted in ipairs({ 0, 2, 3, 4 }) do
          local no = H.cast_diplo_vote(unlisted, 0)
          assert(no.ok == false and no.options ~= nil, H.json(no))
        end
        assert(#sent == 1, 'nothing was sent for a civilization the screen does not list')
        """)

    def test_no_vote_is_cast_while_the_game_asks_for_none_and_the_popup_alone_is_the_game_asking(self):
        self.run_lua(GODS_AND_KINGS + self.WORLD + """
        blocker = 3
        assert(H.diplo_vote_options(0).pending == false)
        local r = H.cast_diplo_vote(1, 0)
        assert(r.ok == false and r.err:find('no United Nations vote', 1, true) and #sent == 0, H.json(r))
        H.popups[30] = { type = 30, player = 0 }   -- the popup is up while another blocker is the one reported
        assert(H.diplo_vote_options(0).pending == true)
        assert(H.cast_diplo_vote(1, 0).ok == true and #sent == 1)
        """)

    def test_a_brave_new_world_game_is_sent_to_the_world_congress(self):
        self.run_lua(self.WORLD + """
        for _, r in ipairs({ H.diplo_vote_options(0), H.cast_diplo_vote(1, 0) }) do
          assert(r.ok == false and r.err:find('World Congress', 1, true), H.json(r))
        end
        assert(#sent == 0)
        """)

    def test_the_blockers_hint_names_the_vote_in_an_older_game_and_the_congress_in_brave_new_world(self):
        self.run_lua("assert(H.blocking_hint('ENDTURN_BLOCKING_DIPLO_VOTE'):find(\"state(what='league')\", 1, true))")
        self.run_lua(GODS_AND_KINGS + """
        local hint = H.blocking_hint('ENDTURN_BLOCKING_DIPLO_VOTE')
        assert(hint:find('United Nations vote', 1, true) and hint:find('question()', 1, true) and not hint:find('league', 1, true), hint)
        """)


VOTES_WORLD = """
GameDefines = { MAX_MAJOR_CIVS = 3 }
GameInfo.Victories = { VICTORY_DIPLOMATIC = { ID = 3 }, VICTORY_TIME = { ID = 5 }, VICTORY_DOMINATION = { ID = 4 },
                       VICTORY_SPACE_RACE = { ID = 2 }, VICTORY_CULTURAL = { ID = 1 } }
PreGame = { IsVictory = function(id) return id == 3 end }
SAVED = {}                                 -- what a scenario keeps in its saved data
Modding = { OpenSaveData = function() return { GetValue = function(key) return SAVED[key] end } end }
local function civ(i, name)
  return { IsAlive = function() return true end, IsEverAlive = function() return true end,
           IsMinorCiv = function() return false end, GetTeam = function() return i end,
           GetCivilizationShortDescription = function() return name end }
end
Players = { [0] = civ(0, 'Austria'), [1] = civ(1, 'France'), [2] = civ(2, 'Spain') }
Teams = {}
for i = 0, 2 do
  Teams[i] = { IsHasMet = function(_, other) return other ~= 2 end,
               GetTotalProjectedVotes = function() return 2 + i end, GetTotalSecuredVotes = function() return 10 + i end }
end
function progress() return H.victory_progress(0) end
"""


class UnitedNationsVotesOfEveryCivilizationTests(unittest.TestCase):
    """Before the World Congress the Victory Progress screen counts votes for each civilization (GitLab #218)."""
    run_lua = support.LuaRuntimeTests.run_lua

    def setUp(self):
        support.LuaRuntimeTests.setUp(self)

    def test_gods_and_kings_counts_the_votes_projected_for_the_next_vote(self):
        self.run_lua(GODS_AND_KINGS + VOTES_WORLD + """
        local p = progress()
        assert(p.civs[1].votes == 2 and p.civs[2].votes == 3, H.json(p.civs))
        assert(p.civs[3].civ == 'an unmet civilization' and p.civs[3].votes == 4, 'the list has an unmet one too: ' .. H.json(p.civs[3]))
        assert(p.civs[1].delegates == nil and p.needs.delegates == nil, 'no World Congress: ' .. H.json(p))
        """)

    def test_what_the_vote_takes_is_left_to_the_screens_own_words(self):
        self.run_lua(GODS_AND_KINGS + VOTES_WORLD + """
        Game.GetVotesNeededForDiploVictory = function() return 13 end
        local needs = progress().needs
        assert(needs.votes == nil, 'a scenario hides the number: ' .. H.json(needs))
        assert(needs.diplomatic:find('screen.diplomatic', 1, true), H.json(needs))
        """)

    def test_the_team_a_scenario_gives_one_more_vote_has_it_in_its_count(self):
        self.run_lua(GODS_AND_KINGS + VOTES_WORLD + """
        SAVED.VaticanExtraVoteTeam = 1
        local p = progress()
        assert(p.civs[1].votes == 2 and p.civs[2].votes == 4, 'France is allied with Vatican City: ' .. H.json(p.civs))
        """)

    def test_the_base_game_counts_the_votes_a_team_has_secured(self):
        self.run_lua(BASE_GAME + VOTES_WORLD + """
        local p = progress()
        assert(p.civs[1].votes == 10 and p.civs[2].votes == 11, H.json(p.civs))
        """)


CULTURE_WORLD = """
GameDefines = { MAX_MAJOR_CIVS = 3 }
GameInfo.Victories = { VICTORY_CULTURAL = { ID = 1 }, VICTORY_SPACE_RACE = { ID = 2 }, VICTORY_DIPLOMATIC = { ID = 3 },
                       VICTORY_DOMINATION = { ID = 4 }, VICTORY_TIME = { ID = 5 } }
GameInfo.Projects = { PROJECT_UTOPIA_PROJECT = { ID = 7, CultureBranchesRequired = 5 } }
PreGame = { IsVictory = function(id) return id == 1 end }
BRANCHES, UTOPIA = { [0] = 2, [1] = 4, [2] = 1 }, {}
local function civ(i, name)
  return { IsAlive = function() return true end, IsEverAlive = function() return true end,
           IsMinorCiv = function() return false end, GetTeam = function() return i end,
           GetCivilizationShortDescription = function() return name end,
           GetNumPolicyBranchesFinished = function() return BRANCHES[i] end }
end
Players = { [0] = civ(0, 'Tonga'), [1] = civ(1, 'Samoa'), [2] = civ(2, 'Tahiti') }
Teams = {}
for i = 0, 2 do
  Teams[i] = { IsHasMet = function(_, other) return other ~= 2 end,
               GetProjectCount = function(_, project) return project == 7 and UTOPIA[i] and 1 or 0 end }
end
function progress() return H.victory_progress(0) end
"""


class CultureVictoryBeforeTourismTests(unittest.TestCase):
    """Before Brave New World the screen's Culture page counts finished policy branches (Paradise Found is won so)."""
    run_lua = support.LuaRuntimeTests.run_lua

    def setUp(self):
        support.LuaRuntimeTests.setUp(self)

    def test_every_civilization_has_its_finished_branches_of_the_number_the_page_has_slots_for(self):
        self.run_lua(BASE_GAME + CULTURE_WORLD + """
        local p = progress()
        assert(p.civs[1].policy_branches_finished == 2 and p.civs[2].policy_branches_finished == 4, H.json(p.civs))
        assert(p.civs[3].civ == 'an unmet civilization' and p.civs[3].policy_branches_finished == 1, H.json(p.civs[3]))
        assert(p.needs.policy_branches == 5 and p.needs.culture:find('screen.culture', 1, true), H.json(p.needs))
        assert(p.civs[1].influential_on == nil and p.civs[1].utopia_project_built == nil, H.json(p.civs[1]))
        """)

    def test_the_utopia_project_is_told_where_it_is_built(self):
        self.run_lua(GODS_AND_KINGS + CULTURE_WORLD + """
        UTOPIA[1] = true
        local p = progress()
        assert(p.civs[2].utopia_project_built == true and p.civs[1].utopia_project_built == nil, H.json(p.civs))
        """)


class ScenarioScreensLuaTests(unittest.TestCase):
    """The runtime says which Lua states a scenario's own screens live in (scenario.lua); the client reads them."""
    run_lua = support.LuaRuntimeTests.run_lua

    def setUp(self):
        support.LuaRuntimeTests.setUp(self)
        self.run_lua(r"""
        added = {}
        Modding = {
          GetActivatedModEntryPoints = function(kind)
            assert(kind == 'InGameUIAddin')
            local i = 0
            return function() i = i + 1; return added[i] end
          end,
          GetEvaluatedFilePath = function(mod, version, file)
            return { EvaluatedPath = 'Assets\\dlc\\dlc_01\\Scenarios\\mongol scenario\\' .. file:lower() }
          end,
        }
        """)

    def test_a_screen_is_named_as_the_tuner_names_its_state_the_file_without_its_extension(self):
        self.run_lua(r"""
        added = { { ModID = 'd565', Version = 1, File = 'CivsAlive.xml' } }
        local states = H.scenario_screens()
        assert(#states == 1 and states[1] == 'Assets\\dlc\\dlc_01\\Scenarios\\mongol scenario\\civsalive', H.json(states))
        """)

    def test_a_screen_kept_in_a_folder_named_with_a_forward_slash_is_named_by_what_follows_it(self):
        """Live 2026-11-29, the New World Deluxe: the mod names its file `UI/TurnsRemaining.xml`, the game resolves
        it to `...deluxe\\ui/turnsremaining.xml`, and the state is `turnsremaining`. The whole path found no state,
        and the scenario had no line."""
        self.run_lua(r"""
        added = { { ModID = '34fb', Version = 1, File = 'UI/TurnsRemaining.xml' } }
        local states = H.scenario_screens()
        assert(#states == 1 and states[1] == 'turnsremaining', H.json(states))
        """)

    def test_a_stock_game_has_none(self):
        self.run_lua("assert(#H.scenario_screens() == 0)")


if __name__ == "__main__":
    unittest.main()
