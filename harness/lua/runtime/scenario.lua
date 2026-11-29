---------------------------------------------------------------- scenario: the screens a scenario adds to the game
-- A scenario of the game is a mod, and all twelve keep a line of their own on the screen while the game runs: the
-- turns that are left and what the scenario's victory still asks ("Major Civs to Destroy: 5 / Turns Left: 100").
-- The line is the scenario's whole account of how the game stands, written by its own code for the player whose
-- turn it is, and nothing else in the game says it: a scenario feeds its points into the score and names its
-- winner itself (docs/BENCHMARK.md).
--
-- It is read off the screen, the words as a human reads them, so nothing of a scenario's rules is computed here.
-- The screen is one the mod adds: InGame.lua loads it with no id, so no other Lua state can look its labels up
-- (live 2026-11-29: every path under /InGame answered nil), and it is read where it lives, in its own Lua state
-- (harness/game_parts/reads.py). The runtime only says which states those are.

-- The Lua states of the screens the active mods add to the game, as the tuner names them. InGame.lua loads each
-- from its file as the game resolved it, without the extension, and the state is named by what follows the last
-- forward slash of that path: the whole of `Assets\dlc\dlc_01\Scenarios\mongol scenario\civsalive`, and
-- `turnsremaining` for the New World Deluxe, whose mod names the file `UI/TurnsRemaining.xml` (live 2026-11-29).
-- Empty in a game with no such mod.
function H.scenario_screens()
  local states = {}
  for entry in Modding.GetActivatedModEntryPoints("InGameUIAddin") do
    local file = Modding.GetEvaluatedFilePath(entry.ModID, entry.Version, entry.File).EvaluatedPath
    local loaded_as = file:gsub("%.%a+$", "")
    states[#states + 1] = loaded_as:match("([^/]*)$")
  end
  return states
end
