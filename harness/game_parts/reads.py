"""Empire-wide reads: overview, units, cities, map windows, tactical view, comparisons, the reference and notifications."""
from __future__ import annotations

from .. import affordances as A

import time

from ..client import TunerdError
from .support import plain_text

# A scenario's own screens (GitLab #218). Each is a popup of the scenario's mod whose rows have no name another
# screen could look them up by, so it is read where it lives, in its own Lua state: put up as the scenario's
# button puts it up where it only fills in while shown, its labels printed as they stand, taken down as its Close
# button takes it down. The words are the game's own; a row the screen hides is not read.
_ONE_LINE = 'local function one_line(text) return (tostring(text or ""):gsub("[%c]+", " ")) end\n'
SCENARIO_SCREENS = {
    # Wonders of the Ancient World: every Wonder with what still locks it for this seat, who builds or has built
    # it, and the rival furthest along, which the screen shows only while this seat's consultation of the Oracle lasts.
    "WonderStatus": {
        "title": "Wonder Status", "shown_first": False,
        "columns": ("wonder", "heading", "status", "furthest_rival", "built", "builder"),
        # The screen's five headings say what unlocks the Wonders under them ("CULTURAL (Culture)"); it lays the
        # nine out under them in this order (its BuildLayout).
        "rows": _ONE_LINE + """
RefreshLayout()
local headings = { "CULTURAL", "CULTURAL", "ECONOMIC", "ECONOMIC", "SCIENTIFIC", "SCIENTIFIC", "MILITARY", "MILITARY", "MYSTICAL" }
for i, wonder in ipairs(Wonders) do
  local row = wonder.UIControls.WonderEntryInstance
  local function shown(label, ...)
    for _, group in ipairs({...}) do if row[group]:IsHidden() then return "" end end
    return one_line(row[label]:GetText())
  end
  print(table.concat({ "row", one_line(row.WonderText:GetText()),
    Locale.Lookup("TXT_KEY_WONDER_SCENARIO_" .. headings[i] .. "_WONDER_HEADING"), shown("NotBuilt_Text1", "NotBuilt_InfoGroup"),
    shown("NotBuilt_Text2", "NotBuilt_InfoGroup", "NotBuilt_Info2"), shown("Built_Text1", "Built_InfoGroup"),
    shown("Built_Text2", "Built_InfoGroup", "Built_Info2") }, "\\t"))
end
if not Controls.WonderHelpText:IsHidden() then print("help\\t" .. one_line(Controls.WonderHelpText:GetText())) end"""},
    # Empires of the Smoky Skies: the five Titles, each with every civilization's figure and who holds it.
    "VictoryStatus": {
        "title": "Victory Status", "shown_first": True, "columns": ("title", "standing", "how_it_is_held"),
        "rows": _ONE_LINE + """
print("help\\t" .. one_line(Controls.HelpLabel:GetText()))
for _, token in ipairs(ktTokenDisplayOrder) do
  print(table.concat({ "row", one_line(gtTokenUI[token].TitleLabel:GetText()), one_line(gtTokenUI[token].TokenLabel:GetText()),
    one_line(GetTokenTooltip(token, Game.GetActivePlayer())) }, "\\t"))
end"""},
}
# The labels the twelve scenarios keep their line in (each scenario's TurnsRemaining.xml; Rise of the Mongols'
# CivsAlive.xml; Empires of the Smoky Skies' quick status). A label a scenario only hangs a button on has no text.
_STATUS_LINE = """
for _, id in ipairs({"TurnsRemainingLabel", "CivsAliveLabel", "QuickStatusLabel"}) do
  local label = Controls[id]
  if label and not ContextPtr:IsHidden() and not label:IsHidden() then print((label:GetText():gsub("[%c]+", " "))) end
end"""
# A question a scenario asks on a screen of its own (GitLab #218): where it lives, the Lua that prints its words
# while it is up, and what each answer runs there, the handlers of the screen's own buttons. One so far: in Wonders
# of the Ancient World a Great Person within two tiles of the Oracle is asked whether to consult it; while the
# consultation lasts (five turns) Wonder Status shows the rival furthest along on each Wonder. The scenario asks
# with a dialog of its own and waits for nothing: orders and the turn go on around it.
SCENARIO_QUESTIONS = {
    "WonderStatus": {
        "asked": 'if UIManager:IsModal(Controls.ConsultPopup) then print((Controls.PromptText:GetText():gsub("[%c]+", " "))) end',
        # Yes puts the Wonder Status screen up for the player to read; it is taken down again, since this
        # player reads it through state(what="screen", view="scenario") and a screen left up is in a human's way.
        "answers": {"yes": "OnConsultOracle(); OnClose()", "no": "OnRefuseOracle()"},
    },
}
# The Victory Progress screen, read where it lives (GitLab #218). Four scenarios replace the game's with their own
# (Into the Renaissance, Fall of Rome, Empires of the Smoky Skies, Conquest of the New World Deluxe) and every
# scenario renames what it keeps its points in ("Future Tech" is "Special Scenario" in one and "Treasures" in
# another), so what the screen says in words is not composed from the game's calls: the screen fills itself in
# (its own SetupScreen and PopulateDiploScreen, as when a player opens it and its Diplomatic details) and the labels
# of its front page are printed as they stand. A label or a box the screen hides is not read: a game without the
# Time victory hides the score, Fall of Rome has two score lines, Into the Renaissance hides what its vote takes.
# Each victory's box is named differently by the older screens and the newer ones, and Brave New World's screen has
# no Diplomatic details page: the World Congress's screen took its place.
VICTORY_SCREEN_STATE = "VictoryProgress"
_VICTORY_SCREEN = _ONE_LINE + """
local function shown(...)
  for _, id in ipairs({...}) do if Controls[id] and Controls[id]:IsHidden() then return false end end
  return true
end
local function say(kind, id, caption)
  local label = Controls[id]
  if not label or label:IsHidden() then return end
  local text = one_line(label:GetText())
  if text ~= "" then print(kind .. "\t" .. (caption and Locale.ConvertTextKey("TXT_KEY_VP_" .. caption) or "") .. "\t" .. text) end
end
SetupScreen()
if shown("TimeStack") then
  for _, line in ipairs({ {"Cities", "CITIES"}, {"Population", "POPULATION"}, {"Land", "LAND"}, {"Wonders", "WONDERS"},
      {"Tech", "TECH"}, {"FutureTech", "FUTURE_TECH"}, {"Policies", "POLICIES"}, {"GreatWorks", "GREAT_WORKS"},
      {"Religion", "RELIGION"}, {"Scenario1", "SCENARIO1"}, {"Scenario2", "SCENARIO2"}, {"Scenario3", "SCENARIO3"},
      {"Scenario4", "SCENARIO4"}, {"Score", "SCORE"} }) do
    say("score", line[1], line[2])
  end
end
if shown("DominationVictoryProgress") then say("domination", "DominationLabel") end
if shown("TechBox", "ScienceVictoryProgress") then say("science", "SpaceInfo") end
if shown("DiploBox", "DiploVictoryProgress") then
  say("diplomatic", "UNInfo")
  say("votes_have", "VotesHave")
  say("votes_of", "VotesTotal")
  say("votes_needed", "VotesNeeded")
  say("diplomatic", "TurnsUntilSession")
  if PopulateDiploScreen then
    PopulateDiploScreen()
    say("diplomatic", "TotalDiploVotes")
    say("diplomatic", "NeededVotes")
  end
end
if shown("CultureBox", "CultureVictoryProgress") then say("culture", "CultureLabel") end"""
_VICTORY_SCREEN_VOTES = {"votes_have": "have", "votes_of": "of", "votes_needed": "needed"}
_VICTORY_SCREEN_BOXES = ("domination", "science", "diplomatic", "culture")
_SCREEN_PUT_UP = "UIManager:QueuePopup(ContextPtr, PopupPriority.eUtmost)"
_SCREEN_TAKEN_DOWN = "OnClose()"
_SCREEN_FILLS_IN = 0.6   # seconds: a screen that fills in from its update loop does so on its first frame shown


class ReadsMixin:
    """Empire-wide reads: overview, units, cities, map windows, tactical view, comparisons, the reference and notifications.

    A part of harness.game.Game (see harness/game_parts/__init__.py); `self` is the whole Game."""

    def summary(self, pid: int | None = None) -> dict:
        r = self.q(self.h('player_summary', pid=pid))
        # A slot with no trade unit in it earns nothing and nothing else says so (live t354: Railroad raised
        # the cap 6 -> 7). used counts caravans/cargo ships alive, idle or not (the engine's
        # GetNumTradeRoutesUsed(true)); the training gate also counts trade units queued in any city
        # (trade_units_queued, runtime v252; live t139 Venice "4 of 8" refused), so free = cap - used - queued.
        # An idle unit holds one of the used slots: it is routed, never a reason to skip building.
        if isinstance(r, dict) and isinstance(r.get("trade_routes_available"), int) and isinstance(r.get("trade_routes_used"), int):
            queued = r["trade_units_queued"] if isinstance(r.get("trade_units_queued"), int) else 0
            free = r["trade_routes_available"] - r["trade_routes_used"] - queued
            idle = len(r.get("idle_trade_units") or [])
            notes = []
            if idle:
                notes.append(f"{idle} idle caravan(s) / cargo ship(s) hold a slot each while earning nothing: give them "
                             "routes (state(what='options', view='trade_routes', id) then order(to='unit', action='trade_route'))")
            # Past the slot count the engine trains a trade unit only while some city could start a new route of its
            # kind (runtime v253 trade_units_trainable / trade_units_refused; live t152: Venice 4 of 8 free, nothing
            # queued, "no available land/sea trade routes" for both). A summary from an older runtime has no gate.
            gate = r.get("trade_units_trainable") if isinstance(r.get("trade_units_trainable"), dict) else None
            refused = r.get("trade_units_refused") if isinstance(r.get("trade_units_refused"), dict) else {}
            kinds = (("caravan", "Caravan"), ("cargo_ship", "Cargo Ship"))
            if free > 0:
                r["free_trade_route_slots"] = free
                blocked = [] if gate is None else [(key, name) for key, name in kinds if gate.get(key) is not True]
                if len(blocked) < len(kinds):
                    can = " / ".join(name for key, name in kinds if (key, name) not in blocked)
                    note = f"{free} slot(s) have no trade unit yet: build or buy a {can} for each"
                    if queued:
                        note += f" ({queued} already in production)"
                    for key, name in blocked:
                        note += f" (not a {name}: {refused.get(key) or 'the engine refuses it in every city'})"
                    notes.append(note)
                else:
                    why = "; ".join(f"{name}: {refused[key]}" for key, name in kinds if refused.get(key)) \
                        or "no city can train a Caravan or Cargo Ship now"
                    r["trade_units_blocked"] = why
                    notes.append(f"{free} slot(s) have no trade unit, and the engine lets no city train one now ({why}): "
                                 "past the slot count a trade unit is trainable only while one of my cities could start a "
                                 "new route of its kind; a route ending, a city coming in range (Harbor / Caravansary extend "
                                 "it) or a new city met changes that -- nothing to build or buy for these slots")
            elif queued:
                notes.append(f"{queued} trade unit(s) in production fill the last slot(s): the engine trains no more "
                             "until a slot opens")
            if notes:
                r["trade_note"] = "; ".join(notes)
        # An unassigned spy is the espionage version of the idle caravan above: it costs nothing and
        # earns nothing, and after the notification that announced it the game never mentions it again.
        if isinstance(r, dict) and r.get("idle_spies"):
            r["spy_note"] = ("unassigned spies do nothing: state(what='options', view='spy_cities', id=<agent>) then "
                             "order(to='spy', action='move') to steal tech / rig a city-state election / defend a city")
        return r

    def units(self, pid: int | None = None) -> list[dict]:
        """Every unit I own; each row carries `actions`, the read that lists its orders (#47)."""
        return A.with_object_rows(self.q(self.h('units', pid=pid)), A.unit_rows)

    def cities(self, pid: int | None = None) -> list[dict]:
        rows = self.q(self.h('cities', pid=pid))
        for c in rows if isinstance(rows, list) else []:
            if isinstance(c, dict):
                self._normalize_production_turns(c)
        return A.with_object_rows(rows, A.city_rows)

    def city_screen(self, city_id: int, pid: int | None = None) -> dict:
        """City-view contents for one of my cities: buildings, specialists + GP meters, worked tiles,
        production queue, citizen focus, avoid-growth, buyable plots (and the red price of a tile
        this city cannot afford), and the corner meters (food, production, culture-to-border,
        gold/science/faith/tourism). cities() is the banner list."""
        r = self.q(self.h('city_screen', int(city_id), pid=pid))
        if isinstance(r, dict):
            self._normalize_production_turns(r)
        return r

    @staticmethod
    def _normalize_production_turns(row: dict) -> dict:
        """INT_MAX turns means empty queue or a process. Only a process is 'never completes'
        (live t179: Goshute's empty queue was labelled as Wealth/Research)."""
        turns = row.get("production_turns")
        if isinstance(turns, int) and turns >= 2**31 - 1:
            row["production_turns"] = None
            prod = (row.get("production") or "").strip()
            if not row.get("production_note") and prod and not row.get("needs_production"):
                row["production_note"] = "ongoing process: converts production every turn, never completes"
        return row

    def great_person_progress(self, pid: int | None = None) -> dict:
        return self.q(self.h('great_person_progress', pid=pid))

    def demographics(self, pid: int | None = None) -> dict:
        return self.q(self.h('demographics', pid=pid))

    def culture_works(self, pid: int | None = None) -> dict:
        return self.q(self.h('culture_works', pid=pid))

    def set_swappable_great_work(self, work_class: str, work_id: int = -1, pid: int | None = None) -> dict:
        """The swap tab's pull-down for one class (writing / art / artifact): put one of our works up for
        swapping, or -1 to clear the spot (Network.SendSetSwappableGreatWork)."""
        return self.q(self.h('set_swappable_great_work', work_class, int(work_id), pid=pid))

    def swap_great_works(self, their_work_id: int, pid: int | None = None) -> dict:
        """The Swap button: exchange our put-up work of the same class for `their_work_id`, an offer
        listed in culture_works().swap.theirs (Network.SendSwapGreatWorks)."""
        return self.q(self.h('swap_great_works', int(their_work_id), pid=pid))

    def domination_progress(self, pid: int | None = None) -> dict:
        return self.q(self.h('domination_progress', pid=pid))

    def wonder_overview(self, pid: int | None = None) -> dict:
        return self.q(self.h('wonder_overview', pid=pid))

    def plots_around(self, x: int, y: int, r: int = 3) -> list[dict]:
        if not 0 <= r <= 12:
            raise ValueError("radius must be between 0 and 12")
        return self.q(self.h("plots_around", x, y, r))

    def plot_threats(self, x: int, y: int, pid: int | None = None) -> dict:
        """Who can strike a plot, before the move (runtime v348, H.plot_threats): the enemy cities and ranged enemy
        units in sight whose range covers it, and the ranged units that could cover it after a move."""
        return self.q(self.h("plot_threats", int(x), int(y), pid=pid))

    RING_MAX = 6

    def plot_ring(self, x: int, y: int, radius: int = 2, pid: int | None = None) -> dict:
        """The plots at exactly `radius` plots from (x, y) (runtime v348, H.plot_ring)."""
        if not 1 <= int(radius) <= self.RING_MAX:
            raise ValueError(f"radius must be between 1 and {self.RING_MAX}")
        return self.q(self.h("plot_ring", int(x), int(y), int(radius), pid=pid))

    def explore_frontier(self, unit_id: int, pid: int | None = None, limit: int = 12) -> dict:
        """Where the known map ends for one unit: revealed, passable plots of its domain (water for a
        ship, land otherwise, both when embarked) that touch unrevealed plots, nearest first. The fog
        edge a human sees on the minimap; nothing beyond it is read."""
        if not 1 <= int(limit) <= 100:
            raise ValueError("limit must be between 1 and 100")
        return self.q(self.h('explore_frontier', int(unit_id), int(limit), pid=pid))

    TACTICAL_DETAILS = ("summary", "full")

    def tactical_view(self, unit_id: int, radius: int | None = None, detail: str = "summary", pid: int | None = None) -> dict:
        """One bounded read around one unit (#31): its six neighbours by coordinate with what move_unit would do
        there (the same checks move_unit makes), an open step's cost and the zone of control that ends it (GitLab #180),
        `reach` -- every plot this turn's move can end on, that cost walked outward (runtime v337; no turns-to-reach
        beyond this turn, which the engine cannot give safely), river crossings, visible occupants and known cities within `radius`, fog counts, the unit's attack targets with
        the existing combat previews, and a lettered grid (its legend once per process, GitLab #152). detail="full" adds every revealed plot
        in radius as map_window reads it and keeps the previews' modifier rows.
        radius=None (runtime v261) lets the unit's own sight set it: as far as the engine's canSeePlot reaches for
        this unit (or its ranged attack), at least 2, at most 5 -- a Crossbowman on a hill gets 3."""
        if radius is not None and not 1 <= int(radius) <= 5:
            raise ValueError("radius must be between 1 and 5")
        if detail not in self.TACTICAL_DETAILS:
            raise ValueError(f"detail must be one of {self.TACTICAL_DETAILS}")
        r = None if radius is None else int(radius)
        out = self.q(self.h('tactical_view', int(unit_id), r, detail, pid=pid))
        if isinstance(out, dict) and isinstance(out.get("neighbors"), list):
            # GitLab #135 gave every open neighbour the order that steps there. Six copies that differ in x and y
            # were half of each row (2026-11-23, a Codex seat: 1.2 KB of 2.8 KB a read, 73 reads in thirty turns),
            # so the view carries the order once, to fill in (`move_call`: any open neighbour or `reach` plot), and
            # only an attack keeps a call of its own.
            from .. import affordances as A
            from .. import legend
            opens = False
            for n in out["neighbors"]:
                if not (isinstance(n, dict) and n.get("x") is not None):
                    continue
                if n.get("move") == "attack":
                    n["call"] = A.act("move_unit", unit_id=int(unit_id), x=n["x"], y=n["y"])
                elif n.get("move") == "open":
                    opens = True
            if opens or (isinstance(out.get("reach"), dict) and out["reach"].get("plots")):
                out["move_call"] = A.pick("move_unit", ["x", "y"], unit_id=int(unit_id))
            # A target row too: its `how` is prose, the order beside it is the call to copy (Maya t240, 2026-11-13:
            # the one list of the view without a `call`). A ranged row shoots, a melee or city row walks in.
            for t in out.get("targets") or []:
                if isinstance(t, dict) and t.get("x") is not None and t.get("y") is not None:
                    if "MISSION_RANGE_ATTACK" in str(t.get("how", "")):
                        t["call"] = A.act("unit_mission", unit_id=int(unit_id), mission="MISSION_RANGE_ATTACK",
                                          x=t["x"], y=t["y"])
                    else:
                        t["call"] = A.act("move_unit", unit_id=int(unit_id), x=t["x"], y=t["y"])
            # GitLab #152: the legend once per process (harness/legend.py).
            if not hasattr(self, "_legends_said"):
                self._legends_said: set[str] = set()
            legend.attach(out, self._legends_said)
        return out

    def compare(self, kind: str, city_id: int | None = None, unit_id: int | None = None,
                candidates: list[str] | None = None, plots: list[list[int]] | None = None, sort: str | None = None,
                limit: int | None = None, detail: str = "summary", pid: int | None = None) -> dict:
        """A few caller-chosen candidates side by side from one read (#34; harness/compare.py): production items in
        one city, techs, worker builds on plots, or a caravan's trade destinations. Engine answers, table effects,
        estimates and their assumptions are separate fields; every field names its source."""
        from .. import compare as C
        err = C.validate(kind, city_id=city_id, unit_id=unit_id, candidates=candidates, plots=plots, sort=sort,
                         limit=limit, detail=detail)
        if err:
            return {"ok": False, "err": err}
        seat = self._pid(pid)
        raw = self.q(self.h(*C.call_spec(kind, city_id=city_id, unit_id=unit_id, candidates=candidates, plots=plots,
                                          detail=detail), pid=seat), timeout=120)
        args = {"pid": seat, "city_id": city_id, "unit_id": unit_id, "candidates": list(candidates or [])}
        return C.shape(kind, raw, args, detail=detail, limit=limit, sort=sort)

    def known_world(self, pid: int | None = None) -> dict:
        """Everything this seat currently knows: own empire/units/cities, met civs
        (including city-states), notifications, and every revealed plot.

        Each plot has vis=true (in sight now) or vis=false (discovered, currently
        fogged). Fogged plots omit units, owners, improvements, cities, and features.
        Unrevealed tiles are omitted entirely.
        """
        return self.q(self.h('known_world', pid=pid))

    def map_index(self, pid: int | None = None) -> dict:
        """Compact map scan: revealed luxuries/strategics, camps, ruins, met foreign
        cities, visible natural wonders, and in-sight world wonders. Prefer this over
        known_world when you do not need every plot."""
        return self.q(self.h('map_index', pid=pid))

    REVEALED_MAP_LAYERS = ("vis", "terrain", "elevation", "river", "owner", "feature", "improvement", "resource", "route")

    def revealed_map(self, layers: list[str] | None = None, x0: int | None = None, y0: int | None = None,
                     x1: int | None = None, y1: int | None = None, pid: int | None = None) -> dict:
        """The revealed map as character grids, one byte per plot per layer (a Huge map after Satellites
        is ~10 KB a layer). `vis` separates plots in sight ('#') from revealed-but-fogged ('~'), whose
        contents are what was last seen and may be stale. Fog rules match describe_plot: a fogged
        feature is the remembered one or '?', improvement/route/owner are the engine's Revealed* values,
        live occupants and pillage marks appear on visible plots only. Legends are built per reply."""
        if layers is not None:
            bad = [l for l in layers if l not in self.REVEALED_MAP_LAYERS]
            if bad:
                return {"ok": False, "err": f"unknown layer(s) {bad}", "layers": list(self.REVEALED_MAP_LAYERS)}
        box = [None if v is None else int(v) for v in (x0, y0, x1, y1)]
        return self.q(self.h('revealed_map', list(layers) if layers else None, *box, pid=pid), timeout=120)

    # ------------------------------------------------------------ reference (the rule book)
    def reference(self) -> dict:
        """The static rule book: every help sentence the stock UI shows for units, buildings, techs,
        policies, promotions, beliefs, resources, terrain, improvements, specialists and unit actions,
        read from this game's database (H.reference) once per process and cached -- the words never
        change mid-game. Since v216 no other read repeats them (harness/reference.py)."""
        cached = getattr(self, "_reference", None)
        if cached is None:
            cached = self.q(self.h('reference'), timeout=240)
            if not isinstance(cached, dict):
                return {"ok": False, "err": f"unexpected reference reply {cached!r}"}
            if not cached.get("ok"):
                return cached
            self._reference = cached
        return cached

    def reference_markdown(self, section: str | None = None) -> str | dict:
        """The rule book as Markdown, whole or one section; a dict is a refusal (unknown section, or the
        game could not be read). The whole book is also written beside the notebooks for the human."""
        from ..reference import SECTIONS, render_markdown
        if section is not None and section not in SECTIONS:
            return {"ok": False, "err": f"unknown reference section {section!r}", "sections": list(SECTIONS)}
        data = self.reference()
        if not data.get("ok"):
            return data
        text = render_markdown(plain_text(data), section)
        if section is None:
            self._save_reference(text)
        return text

    def _save_reference(self, text: str) -> None:
        """A copy for humans at $XDG_DATA_HOME/civ5-harness/reference/<game>.md (same root as the
        notebooks). Best effort: a failed copy never fails the read."""
        if getattr(self, "_reference_saved", False):
            return
        try:
            from ..notes import notes_dir, safe_key
            path = notes_dir().parent / "reference" / (safe_key(self.game_key()) + ".md")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            self._reference_saved = True
            self.reference_path = str(path)
        except Exception:  # the disk copy is a convenience
            pass

    def notifications(self, pid: int | None = None) -> list[dict]:
        return self.q(self.h('notifications', pid=pid))

    def notification_log(self, limit: int = 40, include_dismissed: bool = True,
                         pid: int | None = None, since: int | None = None) -> dict:
        """The Notification Log popup: everything the gamecore still holds, newest first, dismissed
        entries included. `notifications()` is only the ones the panel is still showing, so anything
        read once and dismissed had nowhere to be read again."""
        r = self.q(self.h("notification_log", int(limit), bool(include_dismissed), pid=pid))
        r = plain_text(r)
        if since is not None and isinstance(r, dict):
            for k, v in list(r.items()):
                if isinstance(v, list) and v and all(isinstance(x, dict) for x in v) and any("turn" in x for x in v):
                    kept = [x for x in v if not isinstance(x.get("turn"), int) or x["turn"] > since]
                    r[k], r["since"], r["dropped_before_since"] = kept, since, len(v) - len(kept)
        return r

    def scenario_lines(self, screens: list[str]) -> list[str]:
        """A scenario's own status line, as it stands on the screen: the words of the labels the twelve scenarios
        keep it in, read in the Lua state of each screen the scenario's mod adds (`screens`, from the runtime's
        scenario_screens). A hidden screen or label is not read: a scenario hides its line once the game is over."""
        lines = []
        for state in screens:
            for line in self.c.exec(state, _STATUS_LINE, check=False):
                text = plain_text(line)
                if text:
                    lines.append(text)
        return lines

    def scenario_status(self, pid: int | None = None) -> dict:
        """What a scenario keeps on the screen of its own: its status line and the screens of SCENARIO_SCREENS it
        has, read word for word. Refused in a game that is no scenario and off this seat's turn: the line and the
        screens are written for the player whose turn it is."""
        added = self.q(self.h('scenario_screens'))
        if not added:
            return {"ok": False, "err": "this game is no scenario: no mod has added a screen of its own to it"}
        facts = self.q(self.h('game_facts'))
        if facts.get("active_player") != self._pid(pid):
            return {"ok": False, "err": "a scenario's line and screens are written for the player whose turn it is: "
                                        "read them on this seat's turn"}
        out: dict = {"ok": True}
        lines = self.scenario_lines(added)
        if lines:
            out["status"] = lines
        screens = [screen for screen in (self._scenario_screen(name, state) for name, state in self._scenario_screen_states())
                   if screen]
        if screens:
            out["screens"] = screens
        if len(out) == 1:
            return {"ok": False, "err": "the scenario shows no line and no screen of its own now (it hides its line "
                                        "once the game is over)"}
        out["note"] = "the scenario's own line and screens, word for word, as they stand for this seat this turn"
        return out

    def scenario_question(self, pid: int | None = None) -> dict:
        """The question a scenario asks on a screen of its own right now (SCENARIO_QUESTIONS), in its own words,
        with the answers it takes. `pending` false when none is asked."""
        asked = self.scenario_question_asked()
        if asked is None:
            return {"ok": True, "pending": False}
        screen, words = asked
        answers = list(SCENARIO_QUESTIONS[screen]["answers"])
        return {"ok": True, "pending": True, "question": words, "choices": answers,
                "answers": [A.act("answer_scenario_question", choice=choice) for choice in answers]}

    def answer_scenario_question(self, choice: str, pid: int | None = None) -> dict:
        """Answer the scenario's question with one of its choices, by the handler of the screen's own button."""
        asked = self.scenario_question_asked()
        if asked is None:
            return {"ok": False, "err": "the scenario asks nothing right now"}
        screen, words = asked
        answers = SCENARIO_QUESTIONS[screen]["answers"]
        if choice not in answers:
            return {"ok": False, "err": f"the scenario's question takes {' or '.join(answers)}, not {choice!r}",
                    "question": words, "choices": list(answers)}
        self.c.exec(screen, answers[choice], check=False)
        still = self._settle(self.scenario_question_asked, lambda now: now is None, timeout=2.0)[0]
        if still is not None:
            return {"ok": False, "err": "the scenario's question is still up after the answer", "question": words}
        return {"ok": True, "answered": choice, "question": words}

    def scenario_question_asked(self, added: list[str] | None = None) -> tuple[str, str] | None:
        """(screen, the question's words) when one of SCENARIO_QUESTIONS is up in this game. `added` is the
        runtime's scenario_screens when the caller has it already."""
        if added is None:
            added = self.q(self.h('scenario_screens'))
        for screen in self._question_screens(added or []):
            asked = SCENARIO_QUESTIONS[screen]["asked"]
            words = [plain_text(line) for line in self.c.exec(screen, asked, check=False) if line.strip()]
            if words:
                return screen, " ".join(words)
        return None

    def _question_screens(self, added: list[str]) -> list[str]:
        """The screens of SCENARIO_QUESTIONS this game has. Looked up once a scenario, which its added screens
        name: the list of a game's Lua states is a trip of its own, and every turn status asks."""
        seen = self.__dict__.setdefault("_question_screens_seen", {})
        key = tuple(added)
        if key not in seen:
            names = {state.lower().replace("\\", "/").rsplit("/", 1)[-1] for state in self.c.states().values()} if added else set()
            seen[key] = [screen for screen in SCENARIO_QUESTIONS if screen.lower() in names]
        return seen[key]

    def _scenario_screen_states(self) -> list[tuple[str, int]]:
        """(screen, Lua state) for each of SCENARIO_SCREENS this game has. A state is named by its file, with the
        folders of its mod before it in some builds."""
        by_name = {state.lower().replace("\\", "/").rsplit("/", 1)[-1]: sid for sid, state in self.c.states().items()}
        return [(name, by_name[name.lower()]) for name in SCENARIO_SCREENS if name.lower() in by_name]

    def _scenario_screen(self, name: str, state: int) -> dict | None:
        screen = SCENARIO_SCREENS[name]
        if screen["shown_first"]:
            self.c.exec(state, _SCREEN_PUT_UP, check=False)
            time.sleep(_SCREEN_FILLS_IN)
        try:
            lines = self.c.exec(state, screen["rows"], check=False)
        finally:
            if screen["shown_first"]:
                self.c.exec(state, _SCREEN_TAKEN_DOWN, check=False)
        out: dict = {"screen": screen["title"], "rows": []}
        for line in lines:
            kind, _, rest = line.partition("\t")
            if kind == "help":
                out["help"] = plain_text(rest)
            elif kind == "row":
                fields = [plain_text(field) for field in rest.split("\t")]
                out["rows"].append({column: field for column, field in zip(screen["columns"], fields) if field})
        return out if out["rows"] or out.get("help") else None

    def victory_progress(self, pid: int | None = None) -> dict:
        """The Victory Progress screen: where every civilization stands toward each victory this game can be won by
        (the runtime's table) and, on this seat's turn, `screen`: what the screen says in its own words."""
        out = self.q(self.h('victory_progress', pid=pid))
        if isinstance(out, dict):
            screen = self.victory_screen(pid)
            if screen:
                out["screen"] = screen
        return out

    def victory_screen(self, pid: int | None = None) -> dict | None:
        """The front page of the Victory Progress screen as it stands, word for word (_VICTORY_SCREEN): this seat's
        score line by line under the game's own captions, and what each victory's box says. None off this seat's
        turn: the screen is written for the player whose turn it is."""
        facts = self.q(self.h('game_facts'))
        if facts.get("active_player") != self._pid(pid):
            return None
        out: dict = {}
        for line in self.run_lua(VICTORY_SCREEN_STATE, _VICTORY_SCREEN, "victory_screen"):
            kind, _, rest = line.partition("\t")
            caption, _, text = (plain_text(field) for field in rest.partition("\t"))
            if kind == "score":
                out.setdefault("score", []).append({"line": caption, "points": int(text)})
            elif kind in _VICTORY_SCREEN_VOTES:
                out.setdefault("votes", {})[_VICTORY_SCREEN_VOTES[kind]] = int(text)
            elif kind in _VICTORY_SCREEN_BOXES:
                out.setdefault(kind, []).append(text)
            # anything else is a line the screen's own code prints while it fills itself in
        return out or None

    def spaceship_status(self, pid: int | None = None) -> dict:
        """Space race: Apollo done, each part's needed / in-ship / built-not-delivered count and prerequisite tech,
        and met rivals that finished Apollo with their part count (the Victory Progress screen)."""
        out = self.q(self.h('spaceship_status', pid=pid))
        parts = out.get("parts") if isinstance(out, dict) else None
        if parts and all((p.get("in_ship") or 0) >= (p.get("needed") or 1) for p in parts):
            # Live t502: with the last part added the game is over at once, and the engine's delayed removal of
            # that part unit never runs -- the roster still counted it as built_not_delivered beside a full ship.
            out["complete"] = True
            try:
                gs = self.q(self.h("game_facts"))
                out["game_over"] = bool(isinstance(gs, dict) and gs.get("over"))
            except TunerdError:
                pass
            if out.get("game_over") and any(p.get("built_not_delivered") for p in parts):
                out["note"] = ("the ship is complete and the game is over; a part still counted as built_not_delivered "
                               "is the last one added, which the engine only removes on a turn slice that never comes "
                               "after the win")
        return out

    def culture_overview(self, pid: int | None = None) -> dict:
        """Culture Overview screen: per met major civ, influential_on/needed for a culture victory, tourism, and
        its influence level/percent/tourism-per-turn/trend on each other major (unmet ones as "unknown")."""
        return self.q(self.h('culture_overview', pid=pid))

    def available_production(self, city_id: int, pid: int | None = None) -> dict:
        """Units/buildings/projects/processes this city can put at the head of its queue right now."""
        return A.production_rows(self.q(self.h('available_production', city_id, pid=pid)), city_id)

    # ------------------------------------------------------------ more actions (added after a live crash
    # from an unguarded raw lua() probe for city_ranged_attack -- these follow the game's own validated
    # call paths, see docs/NOTES.md for the Lua source each one is derived from)
    def plot_units(self, x: int, y: int, pid: int | None = None) -> dict:
        """Units (and city) on one plot as my team sees it right now -- {visible, units:[{id,owner,type,hp}], city?}."""
        return self.q(self.h("plot_units", x, y, pid=pid))
