---------------------------------------------------------------- the United Nations vote before Brave New World
-- Before Brave New World the Diplomatic victory is a vote for one civilization: once the United Nations stands
-- the game calls a vote every so many turns, each civilization and city-state has votes, and a civilization that
-- gathers enough wins. The game asks with a popup (BUTTONPOPUP_DIPLO_VOTE, diplovotepopup.lua) that lists the
-- civilizations one may vote for, and it holds the turn's end until the vote is cast
-- (ENDTURN_BLOCKING_DIPLO_VOTE). Brave New World replaced it with the World Congress (league.lua).
--
-- One of the game's scenarios meets it: Into the Renaissance moves the United Nations to Philosophy and keeps the
-- Diplomatic victory on. The candidates are the popup's own, by its own rule, and the vote goes out as the
-- popup's button sends it, Network.SendDiploVote.
local L, has, may_vote_for_oneself = H._ns.L, H._ns.has, H._ns.may_vote_for_oneself

local function refusal_where_the_world_congress_votes()
  return { ok = false, err = "this game votes in the World Congress: state(what='league') lists the proposals, "
                             .. "order(to='league', action='vote') casts the votes" }
end

-- Whether the game is asking this seat for its vote now: its popup is up, or its blocker holds the turn's end.
local function vote_is_asked(pid)
  local popup = H.popups[ButtonPopupTypes.BUTTONPOPUP_DIPLO_VOTE]
  if popup and popup.player == pid then return true end
  return Players[pid]:GetEndTurnBlockingType() == EndTurnBlockingTypes.ENDTURN_BLOCKING_DIPLO_VOTE
end

-- The civilizations the vote screen lists for this seat: the leader of every team it has met that is alive and
-- no city-state, its own only where the rule set lets a player vote for itself.
local function candidates(pid)
  local own_team = Players[pid]:GetTeam()
  local rows = {}
  for team_id = 0, GameDefines.MAX_CIV_TEAMS - 1 do
    local team = Teams[team_id]
    local leader_id = team and team:GetLeaderID()
    local leader = leader_id and Players[leader_id]
    if leader and leader:IsAlive() and not leader:IsMinorCiv() and Teams[own_team]:IsHasMet(team_id)
       and (team_id ~= own_team or may_vote_for_oneself()) then
      rows[#rows + 1] = { player_id = leader_id, civ = leader:GetCivilizationShortDescription(),
                          leader = L(GameInfo.Leaders[leader:GetLeaderType()].Description),
                          you = (team_id == own_team) or nil }
    end
  end
  return rows
end

function H.diplo_vote_options(pid)
  if has("world_congress") then return refusal_where_the_world_congress_votes() end
  return { ok = true, pending = vote_is_asked(pid), options = candidates(pid),
           votes_needed_to_win = Game.GetVotesNeededForDiploVictory() }
end

function H.cast_diplo_vote(player_id, pid)
  if has("world_congress") then return refusal_where_the_world_congress_votes() end
  if not vote_is_asked(pid) then return { ok = false, err = "no United Nations vote is being held now" } end
  local options = candidates(pid)
  for _, row in ipairs(options) do
    if row.player_id == player_id then
      Network.SendDiploVote(player_id)
      return { ok = true, voted_for = row }
    end
  end
  return { ok = false, err = "the vote screen lists no civilization with that player id", options = options }
end
