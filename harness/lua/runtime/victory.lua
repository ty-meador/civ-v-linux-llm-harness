-- The Culture Overview screen (cultureoverview.lua): its victory tab (every met major civ's influential-on count
-- out of the number needed, and tourism) and its influence tab, where any met civ can be selected to see its
-- influence level on every other living major; civs we have not met show as "unknown", as they do there.
-- Live t444: "Venice only needs ... 2 more civilizations to win a Culture Victory" with no way to see which.
local city_max_hit_points, has = H._ns.city_max_hit_points, H._ns.has
local is_original_major_capital = H._ns.is_original_major_capital
local united_nations_votes, votes_a_scenario_adds = H._ns.united_nations_votes, H._ns.votes_a_scenario_adds
function H.culture_overview(pid)
  local me = Players[pid]
  local myTeam = Teams[me:GetTeam()]
  local levels = { [0] = "exotic", "familiar", "popular", "influential", "dominant" }
  local trends = {}
  pcall(function()
    trends[InfluenceLevelTrend.INFLUENCE_TREND_FALLING] = "falling"
    trends[InfluenceLevelTrend.INFLUENCE_TREND_STATIC] = "static"
    trends[InfluenceLevelTrend.INFLUENCE_TREND_RISING] = "rising"
  end)
  local function civname(p) return Locale.Lookup(p:GetCivilizationShortDescriptionKey()) end
  local out = { civs = {} }
  for i = 0, GameDefines.MAX_CIV_PLAYERS - 1 do
    local s = Players[i]
    if s and s:IsAlive() and not s:IsMinorCiv() and myTeam:IsHasMet(s:GetTeam()) then
      local row = { player = i, civ = civname(s), influential_on = s:GetNumCivsInfluentialOn(),
                    needed = s:GetNumCivsToBeInfluentialOn(), tourism = s:GetTourism(), on = {} }
      if i == pid then row.you = true end
      for j = 0, GameDefines.MAX_CIV_PLAYERS - 1 do
        local t = Players[j]
        if j ~= i and t and t:IsAlive() and not t:IsMinorCiv() then
          local lvl = s:GetInfluenceLevel(j)
          if lvl ~= InfluenceLevelTypes.NO_INFLUENCE_LEVEL then
            local culture = t:GetJONSCultureEverGenerated()
            local e = { level = levels[lvl] or lvl,
                        percent = culture > 0 and math.floor(100 * s:GetInfluenceOn(j) / culture) or 0,
                        tourism_per_turn = math.floor(s:GetInfluencePerTurn(j)),
                        trend = trends[s:GetInfluenceTrend(j)] }
            if myTeam:IsHasMet(t:GetTeam()) then e.player = j; e.civ = civname(t) else e.civ = "unknown" end
            local turns = s:GetTurnsToInfluential(j)
            -- GitLab #88 (Assyria t256): Siam's row on me carried no estimate the turn after "Siam only needs 1 more
            -- civilization": the engine's 999 means never at current rates, and that is the answer, not silence.
            if lvl >= 3 then
              e.turns_to_influential = 0
            elseif e.trend == "rising" and turns and turns < 999 then
              e.turns_to_influential = turns
            elseif e.trend == "rising" then
              e.turns_to_influential = "never at current rates (their tourism per turn is below the culture this civ adds per turn)"
            else
              e.turns_to_influential = "never (not rising)"
            end
            row.on[#row.on + 1] = e
          end
        end
      end
      out.civs[#out.civs + 1] = row
    end
  end
  return out
end

-- The culture-victory danger rows for the briefing's warnings (#88): every met civ one civilization short of the
-- number it must be influential on, with its row on this seat (level, trend, the turns estimate).
-- Whether this game can be won by `vtype`: the game's own word first (Game.IsVictoryValid, which also holds a
-- victory switched off after the game was hosted, as the benchmark's terms do with Time), the setup screen's
-- (PreGame.IsVictory) without it. A read that fails leaves the victory counted as allowed.
function H.victory_allowed(vtype)
  local ok, on = pcall(function()
    local v = GameInfo.Victories[vtype]
    if not v then return nil end
    if Game.IsVictoryValid then return Game.IsVictoryValid(v.ID) end
    return PreGame.IsVictory(v.ID)
  end)
  return not (ok and on == false)
end

function H.culture_threats(pid)
  local out = {}
  -- v346: no Culture victory, no threat of one (live 2026-11-23, a duel with only Domination on: the briefing
  -- warned of the Huns' culture_victory_threat for sixty turns).
  -- Before Brave New World a Culture victory is won by social policies, and no rival's progress is a threat read here.
  if not (H.victory_allowed("VICTORY_CULTURAL") and has("tourism")) then return out end
  local ok, cv = pcall(H.culture_overview, pid)
  if not ok or type(cv) ~= "table" then return out end
  for _, row in ipairs(cv.civs or {}) do
    if not row.you and type(row.needed) == "number" and type(row.influential_on) == "number"
       and row.needed - row.influential_on <= 1 then
      local t = { player = row.player, civ = row.civ, influential_on = row.influential_on, needed = row.needed, tourism = row.tourism }
      for _, e in ipairs(row.on or {}) do
        if e.player == pid then t.on_me = { level = e.level, percent = e.percent, trend = e.trend, turns_to_influential = e.turns_to_influential } end
      end
      out[#out + 1] = t
    end
  end
  return out
end

-- v344: the rivals close to a victory, for every status of this seat's own turn. A run of quiet turns passes no
-- turn while one is listed (the user's decision of 2026-11-23: Sonnet's Germany was told America needed one more
-- civilization and a skip_quiet_turns=9 run went through the turn America won on, t325). Only what the Victory
-- Progress screen shows a human about a civilization it has met, and only a victory this game's options allow:
--   culture     one civilization short of the number it must be influential on, and either influential on one
--               already or popular with the one it lacks (two civilizations left alive are always "one short")
--   science     Apollo finished and at least half of the spaceship's parts in the ship
--   diplomatic  the United Nations in being and four fifths of the delegates a World Leader needs
--   domination  three or more civilizations in the game and only two still hold their own capital
function H.victory_watch(pid)
  local out = {}
  local me = Players[pid]
  if not me then return out end
  local myTeamId = me:GetTeam()
  local myTeam = Teams[myTeamId]
  local allowed = H.victory_allowed   -- v345: the game's own word, the setup screen's without it
  local function rival(i)
    local q = Players[i]
    return i ~= pid and q and q:IsAlive() and not q:IsMinorCiv() and q:GetTeam() ~= myTeamId
  end
  local function met(i) return myTeam:IsHasMet(Players[i]:GetTeam()) end
  if allowed("VICTORY_CULTURAL") and has("tourism") then
    local ok, cv = pcall(H.culture_overview, pid)
    for _, row in ipairs(ok and type(cv) == "table" and cv.civs or {}) do
      if rival(row.player) and type(row.needed) == "number" and type(row.influential_on) == "number" and row.needed > 0 then
        local popular = false
        for _, e in ipairs(row.on or {}) do if e.level == "popular" then popular = true end end
        if row.needed - row.influential_on <= 1 and (row.influential_on >= 1 or popular) then
          out[#out + 1] = { victory = "culture", player = row.player, civ = row.civ,
                            influential_on = row.influential_on, needed = row.needed,
                            note = row.civ .. " is influential on " .. row.influential_on .. " of the " .. row.needed ..
                                   " civilizations a Culture victory needs" }
        end
      end
    end
  end
  if allowed("VICTORY_SPACE_RACE") then
    pcall(function()
      local apollo = GameInfoTypes.PROJECT_APOLLO_PROGRAM
      if not apollo then return end
      local parts, total = {}, 0
      for v in GameInfo.Project_VictoryThresholds() do
        local proj = GameInfoTypes[v.ProjectType]
        if proj and proj ~= apollo and (v.Threshold or 0) > 0 then
          parts[#parts + 1] = { proj = proj, needed = v.Threshold }
          total = total + v.Threshold
        end
      end
      if total <= 0 then return end
      for i = 0, GameDefines.MAX_MAJOR_CIVS - 1 do
        if rival(i) and met(i) then
          local qt = Teams[Players[i]:GetTeam()]
          if qt:GetProjectCount(apollo) >= 1 then
            local have = 0
            for _, part in ipairs(parts) do have = have + math.min(qt:GetProjectCount(part.proj), part.needed) end
            if have * 2 >= total then
              local civ = Players[i]:GetCivilizationShortDescription()
              out[#out + 1] = { victory = "science", player = i, civ = civ, parts_in_ship = have, parts_needed = total,
                                note = civ .. " has " .. have .. " of the " .. total .. " spaceship parts in its ship" }
            end
          end
        end
      end
    end)
  end
  if allowed("VICTORY_DIPLOMATIC") then
    pcall(function()
      if not has("world_congress") then return end   -- the older rule sets' United Nations has no delegates to count
      if not Game.IsUnitedNationsActive() then return end
      if Game.GetNumActiveLeagues() == 0 then return end
      local league = Game.GetActiveLeague()
      local needed = Game.GetVotesNeededForDiploVictory()
      if not league or type(needed) ~= "number" or needed <= 0 then return end
      for i = 0, GameDefines.MAX_MAJOR_CIVS - 1 do
        if rival(i) and met(i) and league:IsMember(i) then
          local votes = league:CalculateStartingVotesForMember(i)
          if type(votes) == "number" and votes * 5 >= needed * 4 then
            local civ = Players[i]:GetCivilizationShortDescription()
            local row = { victory = "diplomatic", player = i, civ = civ, delegates = votes, needed = needed,
                          note = civ .. " has " .. votes .. " of the " .. needed .. " delegates a World Leader needs" }
            local t = league:GetTurnsUntilVictorySession()
            if t and t < 999 then
              row.turns_until_world_leader_vote = t
              row.note = row.note .. (t <= 0 and "; the vote is this turn" or ("; the vote is in " .. t .. " turns"))
            end
            out[#out + 1] = row
          end
        end
      end
    end)
  end
  if allowed("VICTORY_DOMINATION") then
    pcall(function()
      local ever, holders = 0, {}
      for i = 0, GameDefines.MAX_MAJOR_CIVS - 1 do
        local q = Players[i]
        if q and q:IsEverAlive() and not q:IsMinorCiv() then
          ever = ever + 1
          if q:IsAlive() and not q:IsHasLostCapital() then holders[#holders + 1] = i end
        end
      end
      if ever < 3 or #holders ~= 2 then return end
      for k, i in ipairs(holders) do
        if rival(i) then
          local other = holders[3 - k]
          local known = met(i)
          local civ = known and Players[i]:GetCivilizationShortDescription() or "unknown"
          local last = other == pid and "yours" or
                       (met(other) and Players[other]:GetCivilizationShortDescription() .. "'s" or "an unmet civilization's")
          out[#out + 1] = { victory = "domination", player = known and i or nil, civ = civ, capitals_left = 1,
                            last_capital_mine = (other == pid) or nil,
                            note = civ .. " and one other civilization are the last two holding their own capital: " ..
                                   civ .. " wins by Domination when it takes " .. last }
        end
      end
    end)
  end
  return out
end

-- The Victory Progress screen's space race (victoryprogress.lua SetProjectValue: Team:GetProjectCount against
-- Project_VictoryThresholds, shown for every known civ that finished Apollo), plus what the tech tree / city
-- screens show a human about the parts: prerequisite tech, whether we have it, finished part units waiting to
-- be moved into the capital. Live t406: which part needs which tech took a raw GameInfo query to find out.
function H.spaceship_status(pid)
  local p = Players[pid]
  local team = Teams[p:GetTeam()]
  local apollo = GameInfoTypes.PROJECT_APOLLO_PROGRAM
  local out = { apollo_done = apollo and team:GetProjectCount(apollo) >= 1 or false, parts = {}, rivals = {} }
  local waiting = {}
  for u in p:Units() do
    local t = GameInfo.Units[u:GetUnitType()]
    if t and t.Type:find("^UNIT_SS_") then waiting[t.Type] = (waiting[t.Type] or 0) + 1 end
  end
  for v in GameInfo.Project_VictoryThresholds() do
    local proj = GameInfoTypes[v.ProjectType]
    local unitType = v.ProjectType:gsub("^PROJECT_", "UNIT_")
    local urow = GameInfo.Units[unitType]
    local tech = urow and urow.PrereqTech or nil
    out.parts[#out.parts + 1] = {
      part = unitType, needed = v.Threshold, in_ship = team:GetProjectCount(proj),
      built_not_delivered = waiting[unitType] or 0,
      tech = tech, have_tech = tech and team:IsHasTech(GameInfoTypes[tech]) or false }
  end
  for i = 0, GameDefines.MAX_MAJOR_CIVS - 1 do
    local q = Players[i]
    if i ~= pid and q and q:IsEverAlive() and not q:IsMinorCiv() and team:IsHasMet(q:GetTeam()) then
      local qt = Teams[q:GetTeam()]
      if apollo and qt:GetProjectCount(apollo) >= 1 then
        local r = { player = i, civ = q:GetCivilizationShortDescription(), parts_in_ship = 0 }
        for v in GameInfo.Project_VictoryThresholds() do r.parts_in_ship = r.parts_in_ship + qt:GetProjectCount(GameInfoTypes[v.ProjectType]) end
        out.rivals[#out.rivals + 1] = r
      end
    end
  end
  out.note = "finished part units must be moved into the capital and added to the ship (the unit's action there)"
  return out
end

-- The Victory Progress screen's capitals (H.domination_progress: met players, a plot only when revealed) with the
-- distance from my own capital to each one I know the plot of.
function H.domination_capitals(pid)
  local dp = H.domination_progress(pid)
  local mine = Players[pid]:GetCapitalCity()
  for _, row in ipairs(dp.capitals or {}) do
    if mine and row.x and row.original_player ~= pid then
      row.distance_from_my_capital = Map.PlotDistance(mine:GetX(), mine:GetY(), row.x, row.y)
    end
  end
  return dp.capitals or {}
end

-- status.only_victory (v346): in a game that Domination alone wins, on every status of the seat's own turn, the
-- original capitals that are not in my hands: whose, who holds it, where when I know the plot. Live 2026-11-23, the
-- duel: the briefing had named the one victory and the Huns' capital for forty turns, at the end of a long reply,
-- and Rome, with the larger army from turn 137, wrote of no plan for it.
function H.only_victory(pid)
  local only
  for row in GameInfo.Victories() do
    local on
    if Game.IsVictoryValid then on = Game.IsVictoryValid(row.ID) else on = PreGame.IsVictory(row.ID) end
    if on then
      if only then return nil end
      only = row.Type
    end
  end
  if only ~= "VICTORY_DOMINATION" then return nil end
  local out = { victory = "DOMINATION", wins = "the last player holding their own original capital", capitals = {} }
  for _, row in ipairs(H.domination_capitals(pid)) do
    if not row.controlled_by_us then
      local c = { city = row.city, civ = row.civ, held_by = row.owner_civ, x = row.x, y = row.y,
                  player_id = type(row.owner) == "number" and row.owner or nil,
                  distance_from_my_capital = row.distance_from_my_capital }
      -- What its banner shows while I see the plot (a unit in sight of it, or a spy in the city): hit points and
      -- strength now, and its owner's combat units in sight within 2 plots.
      pcall(function()
        local team = Players[pid]:GetTeam()
        local plot = row.x and Map.GetPlot(row.x, row.y)
        local city = plot and plot:IsVisible(team, false) and plot:GetPlotCity()
        if city then
          c.in_sight = true
          c.hp, c.max_hp = city_max_hit_points(city) - city:GetDamage(), city_max_hit_points(city)
          c.strength = math.floor(city:GetStrengthValue() / 100 + 0.5)
          local n = 0
          for u in Players[city:GetOwner()]:Units() do
            local q = u:GetPlot()
            if u:IsCombatUnit() and not u:IsDelayedDeath() and q and q:IsVisible(team, false) and not u:IsInvisible(team, false)
               and Map.PlotDistance(row.x, row.y, u:GetX(), u:GetY()) <= 2 then n = n + 1 end
          end
          c.units_in_sight_within_2 = n
        end
      end)
      out.capitals[#out.capitals + 1] = c
    elseif row.original_player ~= pid then
      out.capitals[#out.capitals + 1] = { city = row.city, civ = row.civ, held_by = "you" }
    end
  end
  pcall(function() if Players[pid]:IsHasLostCapital() then out.my_capital_lost = true end end)
  return out
end

-- v349: where every civilization stands toward every victory this game can be won by, for the briefing that opens
-- an instance (the user's decision of 2026-11-26: a seat that is handed a new context every ten turns is told how
-- close its opponents are, as a player who opens the Victory Progress screen is). Only what the game's own screens
-- show, and a civilization this seat has not met is a row without a name, as it is there:
--   domination  the Victory Progress screen's capitals: who still holds their own, how many original capitals each
--               holds (an unmet player's too: "an unmet player controls their capital")
--   science     its space race list: Apollo and the parts in the ship, every civilization, an unmet one unnamed
--   culture     the Culture Overview's victory tab: influential on how many of how many; met civilizations only.
--               Before Brave New World the screen's own Culture page: the social policy branches each has finished
--   diplomatic  the World Congress's member column (delegates, an unmet member unnamed) and the Victory Progress
--               screen's delegates needed and turns until the World Leader vote; before Brave New World the votes
--               the screen counts for each civilization in a United Nations vote
--   time        the screen's score list (an unmet civilization's score too) and the turns that are left
-- What the screen says in words of its own is read off the screen, in Python (reads.py, victory_screen): four
-- scenarios replace it, and one of them hides what its vote takes.
-- A victory the game's options do not allow has no column. `H.victory_watch` stays the alarm; this is the table.
local UNMET_CIVILIZATION = "an unmet civilization"

function H.victory_progress(pid)
  local me = Players[pid]
  if not me then return nil end
  local myTeam = Teams[me:GetTeam()]
  local allowed = H.victory_allowed
  local rows, by_player = {}, {}
  local function add(i, known)
    local q = Players[i]
    local row = { civ = known and q:GetCivilizationShortDescription() or UNMET_CIVILIZATION }
    if known then row.player = i end
    if i == pid then row.you = true end
    if not q:IsAlive() then row.destroyed = true end
    rows[#rows + 1], by_player[i] = row, row
  end
  local function major(i)
    local q = Players[i]
    return q and q:IsEverAlive() and not q:IsMinorCiv()
  end
  local function known(i) return i == pid or myTeam:IsHasMet(Players[i]:GetTeam()) end
  -- This seat first, the civilizations it has met in the game's order, the unmet ones last.
  add(pid, true)
  for i = 0, GameDefines.MAX_MAJOR_CIVS - 1 do if i ~= pid and major(i) and known(i) then add(i, true) end end
  for i = 0, GameDefines.MAX_MAJOR_CIVS - 1 do if major(i) and not known(i) then add(i, false) end end
  local out = { civs = rows, needs = {} }

  if allowed("VICTORY_DOMINATION") then
    pcall(function()
      for i, row in pairs(by_player) do
        local q = Players[i]
        if q:IsAlive() then
          local held = 0
          for city in q:Cities() do if is_original_major_capital(city) then held = held + 1 end end
          row.own_capital = q:IsHasLostCapital() and "lost" or "held"
          row.original_capitals_held = held
        end
      end
      out.needs.domination = "to be the last player holding their own original capital"
    end)
  end

  if allowed("VICTORY_SPACE_RACE") then
    pcall(function()
      local apollo = GameInfoTypes.PROJECT_APOLLO_PROGRAM
      if not apollo then return end
      local parts, total = {}, 0
      for v in GameInfo.Project_VictoryThresholds() do
        local proj = GameInfoTypes[v.ProjectType]
        if proj and proj ~= apollo and (v.Threshold or 0) > 0 then
          parts[#parts + 1] = { proj = proj, needed = v.Threshold }
          total = total + v.Threshold
        end
      end
      if total <= 0 then return end
      for i, row in pairs(by_player) do
        local q = Players[i]
        if q:IsAlive() then
          local team = Teams[q:GetTeam()]
          row.apollo = team:GetProjectCount(apollo) >= 1
          local have = 0
          for _, part in ipairs(parts) do have = have + math.min(team:GetProjectCount(part.proj), part.needed) end
          row.spaceship_parts = have
        end
      end
      out.needs.science = "the Apollo Program and all " .. total .. " spaceship parts in the ship"
      out.needs.spaceship_parts = total
    end)
  end

  -- Before Brave New World the Culture victory goes by social policy branches. The screen's Culture page gives every
  -- civilization, an unmet one too, as many slots as the Utopia Project takes branches, lights one for each branch
  -- finished, and lights the Project where it is built. What the victory takes is left to the screen's own words:
  -- Paradise Found is won by its policies alone.
  if allowed("VICTORY_CULTURAL") and not has("tourism") then
    local utopia = GameInfo.Projects.PROJECT_UTOPIA_PROJECT
    for i, row in pairs(by_player) do
      local q = Players[i]
      if q:IsAlive() then
        row.policy_branches_finished = q:GetNumPolicyBranchesFinished()
        if Teams[q:GetTeam()]:GetProjectCount(utopia.ID) > 0 then row.utopia_project_built = true end
      end
    end
    out.needs.policy_branches = utopia.CultureBranchesRequired
    out.needs.culture = "social policy branches finished (policy_branches_finished, of policy_branches), as the "
      .. "Victory Progress screen words it (screen.culture)"
  end

  if allowed("VICTORY_CULTURAL") and has("tourism") then
    pcall(function()
      local cv = H.culture_overview(pid)
      for _, c in ipairs(cv.civs or {}) do
        local row = by_player[c.player]
        if row and row.player then row.influential_on, row.influential_needed = c.influential_on, c.needed end
      end
      out.needs.culture = "to be influential on every other civilization still alive (influential_needed)"
    end)
  end

  if allowed("VICTORY_TIME") then
    for i, row in pairs(by_player) do
      if Players[i]:IsAlive() then row.score = Players[i]:GetScore() end
    end
    out.needs.time = "the highest score when the last turn ends (turns_remaining)"
    out.needs.turns_remaining = math.max(0, Game.GetMaxTurns() - Game.GetElapsedGameTurns())
  end

  if allowed("VICTORY_DIPLOMATIC") and not has("world_congress") then
    for i, row in pairs(by_player) do
      local team = Players[i]:GetTeam()
      if Players[i]:IsAlive() then row.votes = united_nations_votes(Teams[team]) + votes_a_scenario_adds(team) end
    end
    out.needs.diplomatic = "the vote the Victory Progress screen describes in its own words (screen.diplomatic); "
      .. "`votes` is what the screen counts for each civilization now"
  end

  if allowed("VICTORY_DIPLOMATIC") and has("world_congress") then
    pcall(function()
      local needed = Game.GetVotesNeededForDiploVictory()
      out.needs.delegates = needed
      local league = Game.GetNumActiveLeagues() > 0 and Game.GetActiveLeague() or nil
      local united_nations = league ~= nil and Game.IsUnitedNationsActive()
      if league then
        for i, row in pairs(by_player) do
          if Players[i]:IsAlive() and league:IsMember(i) then row.delegates = league:CalculateStartingVotesForMember(i) end
        end
      end
      if united_nations then
        local turns = league:GetTurnsUntilVictorySession()
        if turns and turns < 999 then out.needs.turns_until_world_leader_vote = turns end
        out.needs.diplomatic = needed .. " delegates in a World Leader vote"
      elseif league then
        out.needs.diplomatic = needed .. " delegates in a World Leader vote; there is none before the United Nations"
      else
        out.needs.diplomatic = needed .. " delegates in a World Leader vote; there is no World Congress yet"
      end
    end)
  end
  -- Fall of Rome and Empires of the Smoky Skies allow no victory type: the scenario names its winner itself.
  if next(out.needs) == nil then out.needs = nil end
  return out
end
