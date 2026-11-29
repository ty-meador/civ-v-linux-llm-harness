---------------------------------------------------------------- scenario: a scenario's own status line
-- A scenario of the game is a mod, and all twelve keep a line of their own on the screen while the game runs: the
-- turns that are left and what the scenario's victory still asks ("Destroy 3 more civilizations. 61 turns
-- remaining.", "You need 12 more policies; Tonga, in the lead, needs 9."). The line is the scenario's whole account
-- of how the game stands, written by its own code for the player whose turn it is, and nothing else in the game
-- says it: a scenario feeds its points into the score and names its winner itself (docs/BENCHMARK.md).
--
-- It is read off the screen, the words as a human reads them, so the runtime computes nothing of a scenario's
-- rules and can show nothing a human is not shown.
local plain_text = H._ns.plain_text

-- The labels the twelve scenarios keep that line in (each scenario's TurnsRemaining.xml; Rise of the Mongols'
-- CivsAlive.xml; Empires of the Smoky Skies' quick status). A label a scenario only hangs a button on has no text.
local STATUS_LABELS = { "TurnsRemainingLabel", "CivsAliveLabel", "QuickStatusLabel" }

-- The screens the active mods add to the game, each by the name InGame.lua loads it under: its file's own name.
local function added_screens()
  local names = {}
  for entry in Modding.GetActivatedModEntryPoints("InGameUIAddin") do
    names[#names + 1] = entry.File:match("([^/\\]+)%.%a+$") or entry.File
  end
  return names
end

-- A control by its full path, nil when the screen has no such control.
local function control_at(path)
  local found, control = pcall(function() return ContextPtr:LookUpControl(path) end)
  return found and control or nil
end

function H.scenario_status(pid)
  if Game.GetActivePlayer() ~= pid then
    return { ok = false, err = "a scenario's status line is written for the player whose turn it is: read it on this seat's turn" }
  end
  local screens = added_screens()
  local lines = {}
  for _, screen in ipairs(screens) do
    local context = control_at("/InGame/" .. screen)
    if context and not context:IsHidden() then
      for _, label in ipairs(STATUS_LABELS) do
        local control = control_at("/InGame/" .. screen .. "/" .. label)
        local text = control and not control:IsHidden() and plain_text(control:GetText()) or ""
        if text ~= "" then lines[#lines + 1] = text end
      end
    end
  end
  if #lines == 0 then
    return { ok = false, err = (#screens == 0) and "this game is no scenario: no mod has added a screen of its own to it"
                                               or "the scenario shows no status line now (it hides the line when the game is over)" }
  end
  return { ok = true, status = lines }
end
