---------------------------------------------------------------- rules: the rule set of the loaded game
-- A game is played by one of three rule sets: the base game, Gods & Kings, Brave New World. A stock game takes the
-- newest one installed. A scenario's mod names the one it needs and blocks the others, so six of the game's twelve
-- scenarios are base-game games and three are Gods & Kings games (docs/BENCHMARK.md, "The twelve scenarios").
--
-- What a later rule set brought does not exist in an earlier game: the game shows no screen for it and its Lua has
-- no call for it (measured 2026-11-28: of the calls this runtime makes, the base game lacks 126 methods and 23
-- functions of Game). This fragment is the one place that says which system came with which rule set:
--   * a read made of many parts asks `has("religion")` and leaves the part out. A human sees no faith in such a
--     game, and a zero would say there is faith and none of it (human-visible information only);
--   * an entry that is a system's own screen or order is listed in ENTRIES_OF and, in a game without the system,
--     answers a refusal that says so (H.guard_system_entries, run by install.lua once every entry is defined);
--   * the yields of the game come from its own table (`yields()`). The base game has four, and a native call
--     handed a fifth reads past the game's array: Plot:GetYieldWithBuild(build, 4 or 5) took the process down in
--     Rise of the Mongols, and Plot:CalculateYield(5) answered a number that is no yield (live 2026-11-29).
local BASE_GAME, GODS_AND_KINGS, BRAVE_NEW_WORLD = 1, 2, 3
local RULE_SET_NAMES = { [BASE_GAME] = "the base game", [GODS_AND_KINGS] = "Gods & Kings",
                         [BRAVE_NEW_WORLD] = "Brave New World" }
-- The content ids the game's own screens ask ContentManager for; answered false for both in a base-game scenario.
local EXPANSION_IDS = { [GODS_AND_KINGS] = "0E3751A1-F840-4e1b-9706-519BF484E59D",
                        [BRAVE_NEW_WORLD] = "6DA07636-4123-4018-B643-6575B4EC336B" }

-- Asked of the game at every call and kept nowhere: the answer cannot go stale, and it is two cheap calls.
local function rule_set()
  local function is_on(expansion) return ContentManager.IsActive(EXPANSION_IDS[expansion], ContentType.GAMEPLAY) end
  if is_on(BRAVE_NEW_WORLD) then return BRAVE_NEW_WORLD end
  if is_on(GODS_AND_KINGS) then return GODS_AND_KINGS end
  return BASE_GAME
end

-- system -> { the rule set it came with, the words a refusal names it by }.
local SYSTEMS = {
  religion = { GODS_AND_KINGS, "religion (faith, pantheons, religions)" },
  espionage = { GODS_AND_KINGS, "espionage (spies, intrigue)" },
  embassies = { GODS_AND_KINGS, "embassies" },
  -- pledges of protection, tribute, an improvement as a gift, the quests held as a contest, a city-state's own unit
  city_state_dealings = { GODS_AND_KINGS, "pledges to and tribute from city-states" },
  great_admirals = { GODS_AND_KINGS, "Great Admirals" },
  maya_calendar = { GODS_AND_KINGS, "Maya calendar" },
  trade_routes = { BRAVE_NEW_WORLD, "trade routes (caravans, cargo ships)" },
  great_works = { BRAVE_NEW_WORLD, "Great Works" },
  tourism = { BRAVE_NEW_WORLD, "tourism" },
  archaeology = { BRAVE_NEW_WORLD, "archaeology" },
  ideology = { BRAVE_NEW_WORLD, "ideologies" },
  world_congress = { BRAVE_NEW_WORLD, "World Congress" },
  ruins_choice = { BRAVE_NEW_WORLD, "choice of what ancient ruins give" },
}

local function system_of(name)
  local system = SYSTEMS[name]
  if system == nil then error("rules.lua knows no system named " .. tostring(name), 3) end
  return system
end

local function has(name)
  return rule_set() >= system_of(name)[1]
end

local function no_system(name)
  local came_with, words = system_of(name)[1], system_of(name)[2]
  return { ok = false, no_system = name,
           err = "this game has no " .. words .. ": it is played by the rules of " .. RULE_SET_NAMES[rule_set()]
                 .. ", and that came with " .. RULE_SET_NAMES[came_with] }
end

-- The yields of this game in the game's own order, each { id = <the game's index>, key = "food" }.
local function yields()
  local out = {}
  for row in GameInfo.Yields() do
    out[#out + 1] = { id = row.ID, key = row.Type:gsub("^YIELD_", ""):lower() }
  end
  return out
end

-- A city's hit points. In the base game every city has the same number, a define, and a city has no call for it.
local function city_max_hit_points(city)
  if rule_set() == BASE_GAME then return GameDefines.MAX_CITY_HIT_POINTS end
  return city:GetMaxHitPoints()
end

-- Whether a city is the capital a major civilization started with. Before Brave New World a city has no call
-- that says so; there it is an original capital whose first owner is a major.
local function is_original_major_capital(city)
  if rule_set() == BRAVE_NEW_WORLD then return city:IsOriginalMajorCapital() end
  local first_owner = Players[city:GetOriginalOwner()]
  return city:IsOriginalCapital() and first_owner ~= nil and not first_owner:IsMinorCiv()
end

-- One item of a deal as Deal:GetNextItem gives it, in Brave New World's order whatever the rule set. Before
-- Brave New World an item has six values (the game's own tradelogic.lua: type, duration, final turn, two data
-- values, the giver); Brave New World put a third data value and a flag before the giver, for a vote in the World
-- Congress. Read as eight in a base-game game the giver was nil, and every item was the other side's (live
-- 2026-11-29, Rise of the Mongols: both halves of an exchange of open borders came "from" Jin).
local function next_deal_item(deal)
  if rule_set() == BRAVE_NEW_WORLD then return deal:GetNextItem() end
  local item_type, duration, final_turn, data1, data2, giver = deal:GetNextItem()
  return item_type, duration, final_turn, data1, data2, nil, nil, giver
end

-- Whether a lump sum of gold changes hands only between friends: a rule of Brave New World, where the trade
-- screen hides the Gold row without a Declaration of Friendship. In an older game gold that cannot be traded
-- has another reason, and the note of this rule would be wrong there.
local function lump_gold_needs_friendship()
  return rule_set() == BRAVE_NEW_WORLD
end

-- Whether a player may vote for itself in the United Nations. The base game's vote screen lists the player's own
-- civilization; from Gods & Kings on it does not (each game's own diplovotepopup.lua).
local function may_vote_for_oneself()
  return rule_set() == BASE_GAME
end

-- Whether a player may not annex a city. Only Venice may not, and Venice came with Brave New World: before it a
-- player has no call that says so.
-- The votes the Victory Progress screen counts for a team in a United Nations vote. The base game's screen shows
-- the votes a team has secured, Gods & Kings' the votes projected for the next vote (each screen's
-- PopulateDiploScreen). Brave New World has delegates in a World Congress instead.
local function united_nations_votes(team)
  if rule_set() == BASE_GAME then return team:GetTotalSecuredVotes() end
  return team:GetTotalProjectedVotes()
end

local function may_not_annex(player)
  return rule_set() == BRAVE_NEW_WORLD and player:MayNotAnnex()
end

-- What the captured-city popup carries, by name. Its numbered fields moved with the rule sets (each game's own
-- puppetcitypopup.lua): the base game has the gold and the player a liberation would give the city back to; Gods
-- & Kings put the culture before that player and added the city-state bought out; Brave New World put the Great
-- Works before the player again and added whether the city was taken by conquest. Read by Brave New World's
-- numbers in an older game, a liberation was never offered and the player's id stood under another name.
local function city_capture_fields(popup)
  local rules = rule_set()
  if rules == BRAVE_NEW_WORLD then
    return { gold = popup.data2, culture = popup.data3, great_works = popup.data4, liberated_player = popup.data5,
             city_state_bought_out = popup.option1, by_conquest = popup.option2 }
  end
  if rules == GODS_AND_KINGS then
    return { gold = popup.data2, culture = popup.data3, liberated_player = popup.data4,
             city_state_bought_out = popup.option1 }
  end
  return { gold = popup.data2, liberated_player = popup.data3 }
end

-- The entries that are a system's own screen or order. One that only carries a part of the system inside a wider
-- read is not here: it asks `has` and leaves the part out. The names are keys and not strings because no string
-- of the runtime may name one of the old tools (tests/test_runtime_words.py), and many entries carry such a name.
local ENTRIES_OF = {
  religion = { religion_overview = true, set_faith_purchase = true, faith_great_person_options = true,
               choose_faith_great_person = true, available_beliefs = true, add_reformation_belief = true,
               religion_mission_why = true, found_pantheon = true, found_religion = true,
               enhance_religion = true },
  espionage = { spies = true, available_spy_cities = true, move_spy = true, stage_coup = true,
                steal_tech_check = true, espionage_intrigue = true, steal_tech = true },
  trade_routes = { establish_trade_route = true, trade_routes = true, available_trade_routes = true,
                   compare_trade_routes = true },
  world_congress = { league_status = true, league_propose_enact = true, league_propose_repeal = true,
                     league_cast_votes = true },
  great_works = { culture_works = true, set_swappable_great_work = true, swap_great_works = true },
  tourism = { culture_overview = true, concert_tour_preview = true },
  ideology = { choose_ideology = true, ideology_state = true, change_ideology = true },
  archaeology = { archaeology_options = true, choose_archaeology = true },
  maya_calendar = { maya_options = true, choose_maya_bonus = true },
  ruins_choice = { goody_hut_options = true, choose_goody_hut = true },
  city_state_dealings = { gift_tile_improvement_options = true, gift_tile_improvement = true },
}

function H.guard_system_entries()
  for system, names in pairs(ENTRIES_OF) do
    for name in pairs(names) do
      local entry = H[name]
      if type(entry) ~= "function" then error("rules.lua lists H." .. name .. ", which no fragment defines") end
      H[name] = function(...)
        if not has(system) then return no_system(system) end
        return entry(...)
      end
    end
  end
end

-- What a client is told of the rule set (H.game_facts): its name, and the systems this game does not have.
function H.rule_set_facts()
  local absent = {}
  for name in pairs(SYSTEMS) do
    if not has(name) then absent[#absent + 1] = name end
  end
  table.sort(absent)
  return { rules = RULE_SET_NAMES[rule_set()], without = (#absent > 0) and absent or nil }
end

H._ns.city_capture_fields = city_capture_fields
H._ns.city_max_hit_points = city_max_hit_points
H._ns.has = has
H._ns.is_original_major_capital = is_original_major_capital
H._ns.lump_gold_needs_friendship = lump_gold_needs_friendship
H._ns.may_not_annex = may_not_annex
H._ns.may_vote_for_oneself = may_vote_for_oneself
H._ns.next_deal_item = next_deal_item
H._ns.no_system = no_system
H._ns.united_nations_votes = united_nations_votes
H._ns.yields = yields
