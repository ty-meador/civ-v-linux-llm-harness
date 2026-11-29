#!/usr/bin/env python3
"""Every read of the nine tools, run once in the loaded game: which answer, which refuse, which fail.

usage: read_sweep.py [--log FILE] [--only WORD]      (a game is loaded; nothing in it is changed)

The harness was written in Brave New World games. A game on an older rule set (a scenario of the base game or of
Gods & Kings) lacks whole systems, and a read that reaches for one fails there or, worse, takes the game down. This
runs the reads a player has (`turn` status and briefing, every `state` view, `question`, the rule book's sections)
through the tools themselves, on the game's own units, cities and civilizations, and sorts the replies:

  ok        an answer
  refused   `ok: false` with a reason a player can act on (a system this game does not have, nothing to list)
  FAILED    the reply carries a Lua error, or the tool raised: a defect
  MENTIONS  the reply has a key that names a system this game's rule set does not have (faith in a base-game
            game): a human is shown no such thing there, so a read may not say it, not even as a zero

The sweep stops at the first row answered by a tuner that has lost the game (exit status 2).

Each row is written to the log before it is sent, so when the game process dies the log's last line names the
read that killed it (a native call given what the rule set does not have: logs/boards has the 2026-11-29 case).
Exit status 1 when a row failed or mentions what the game does not have.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness import reference as rule_book  # noqa: E402
from harness.surface import vocabulary as V  # noqa: E402

# A Lua error as the tuner reports it ("Runtime Error: empire.lua:57: attempt to call method 'GetFaith'").
LUA_ERROR = re.compile(r"Runtime Error|\.lua:\d+:|attempt to (call|index|compare|perform|concatenate)")
# The words of a tuner that no longer reaches the game: the process is gone, and the row before is what killed it.
GAME_GONE = re.compile(r"not reachable|game connection lost|Connection refused")
# The words a reply's keys name a system by, for the systems of harness/lua/runtime/rules.lua. Keys only: a hint
# may well name a view the game refuses.
SYSTEM_WORDS = {
    "religion": ("faith", "religio", "pantheon", "belief", "prophet"),
    "espionage": ("spy", "spies", "intrigue", "espionage"),
    "embassies": ("embassy",),
    "city_state_dealings": ("pledge", "bully", "tribute"),
    "great_admirals": ("admiral",),
    "maya_calendar": ("maya", "baktun"),
    "trade_routes": ("trade_route", "caravan", "cargo"),
    "great_works": ("great_work",),
    "tourism": ("tourism",),
    "archaeology": ("artifact", "archaeolog", "dig_site"),
    "ideology": ("ideolog", "tenet", "public_opinion"),
    "world_congress": ("league", "congress", "delegate", "resolution"),
}
# Keys that carry such a word and name no such system: a plot on a road between two of a player's cities is "a
# trade route" in the game's own words in every rule set (Plot:IsTradeRoute), long before caravans.
NOT_A_SYSTEM = frozenset({"trade_route"})
MAJORS_READ = 2      # civilizations whose three views are read
UNITS_PER_TYPE = 1   # one unit of each type is enough: the reads differ by type, not by unit


def first_of_each_type(units: list[dict]) -> list[dict]:
    seen: dict[str, int] = {}
    out = []
    for unit in units:
        kind = str(unit.get("type"))
        if seen.get(kind, 0) < UNITS_PER_TYPE:
            seen[kind] = seen.get(kind, 0) + 1
            out.append(unit)
    return out


def rows_for(units: list[dict], cities: list[dict], civs: list[dict]) -> list[tuple[str, dict]]:
    """The reads to run, as (tool, arguments): every view of vocabulary.VIEWS on the objects this game has."""
    rows: list[tuple[str, dict]] = [("turn", {"action": "status"}), ("turn", {"action": "briefing"}), ("question", {})]
    majors = [c for c in civs if not c.get("minor")][:MAJORS_READ]
    minors = [c for c in civs if c.get("minor")][:1]
    centre = cities[0] if cities else (units[0] if units else None)
    for what, views in V.VIEWS.items():
        for view in views:
            base = {"what": what, "view": "" if view == V.DEFAULT else view}
            if what == "unit":
                for unit in first_of_each_type(units):
                    rows.append(("state", {**base, "id": unit["id"]}))
            elif what == "city":
                rows += [("state", {**base, "id": city["id"]}) for city in cities[:1]]
            elif what == "civ":
                rows += [("state", {**base, "id": civ["id"]}) for civ in majors]
            elif what == "city_state":
                rows += [("state", {**base, "id": civ["id"]}) for civ in minors]
            elif what == "map" and view in ("window", "grid"):
                if centre:
                    rows.append(("state", {**base, "x": centre["x"], "y": centre["y"], "radius": 3}))
            elif what == "map" and view == "frontier":
                rows += [("state", {**base, "id": unit["id"]}) for unit in units[:1]]
            elif what == "options" and view in ("trade_routes", "spy_cities"):
                rows.append(("state", {**base, "id": units[0]["id"] if units else 0}))
            elif what == "compare":
                rows += [("state", {**base, "kind": "production", "args": {"city_id": city["id"]}}) for city in cities[:1]]
            else:
                rows.append(("state", base))
    rows += [("reference", {"section": section}) for section in rule_book.SECTIONS]
    return rows


def mentions(value, words: tuple[str, ...], path: str = "") -> list[str]:
    """The paths of the keys in a reply that carry one of the words. The briefing's own `rule_set` is not looked
    into: it is where the systems a game is without are named on purpose."""
    found = []
    if isinstance(value, dict):
        for key, inner in value.items():
            here = f"{path}.{key}"
            if key == "rule_set":
                continue
            if key not in NOT_A_SYSTEM and any(word in str(key).lower() for word in words):
                found.append(here)
            found += mentions(inner, words, here)
    elif isinstance(value, list):
        for inner in value:
            found += [m for m in mentions(inner, words, path + "[]") if m not in found]
    return found


def verdict(reply: str, absent_words: tuple[str, ...] = ()) -> tuple[str, str]:
    """(ok | refused | FAILED | MENTIONS, the words that say why) of one tool reply."""
    if LUA_ERROR.search(reply):
        return "FAILED", LUA_ERROR.search(reply).string[max(0, LUA_ERROR.search(reply).start() - 40):][:300]
    try:
        value = json.loads(reply)
    except ValueError:
        return "ok", ""      # the rule book answers in text
    if isinstance(value, dict) and value.get("ok") is False:
        return "refused", str(value.get("err") or value)[:200]
    named = mentions(value, absent_words)
    if named:
        return "MENTIONS", ", ".join(named[:12])
    return "ok", ""


def run_row(tools: dict, tool: str, args: dict, absent_words: tuple[str, ...] = ()) -> tuple[str, str]:
    try:
        return verdict(tools[tool](**args), absent_words)
    except Exception as e:   # a tool that raises is the defect looked for; the sweep goes on to the next row
        return "FAILED", f"{type(e).__name__}: {e}"[:300]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--log", type=Path, default=ROOT / "logs" / "read_sweep.log")
    ap.add_argument("--only", help="run only the rows whose text contains this word")
    a = ap.parse_args(argv)

    # After the arguments: the server module reads its environment at import, and it is the one that binds the tools.
    from harness import mcp_server
    from harness.mcp_tools import reference as reference_tool, surface
    tools = {"turn": surface.turn, "state": surface.state, "question": surface.question,
             "reference": reference_tool.reference}

    def listed(what: str) -> list[dict]:
        value = json.loads(surface.state(what=what))
        return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []

    rows = rows_for(listed("units"), listed("cities"), listed("civs"))
    rule_set = mcp_server.game().q(mcp_server.game().h("rule_set_facts"))
    absent_words = tuple(word for system in rule_set.get("without") or [] for word in SYSTEM_WORDS.get(system, ()))
    print(f"{rule_set['rules']}; without: {', '.join(rule_set.get('without') or []) or 'nothing'}")
    if a.only:
        rows = [row for row in rows if a.only in json.dumps(row)]
    counts = {"ok": 0, "refused": 0, "FAILED": 0, "MENTIONS": 0}
    a.log.parent.mkdir(parents=True, exist_ok=True)
    with a.log.open("a") as log:
        log.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')} {len(rows)} rows\n")
        for tool, args in rows:
            text = f"{tool} {json.dumps(args)}"
            log.write(text + "\n")
            log.flush()
            kind, why = run_row(tools, tool, args, absent_words)
            if GAME_GONE.search(why):
                log.write(f"  THE GAME IS GONE {why}\n")
                print(f"the game is gone at: {text}\n         {why}\n(the log's row before a first loss is the read that took it down)")
                return 2
            counts[kind] += 1
            log.write(f"  {kind} {why}\n")
            if kind != "ok":
                print(f"{kind:8} {text}\n         {why}", flush=True)
    print(", ".join(f"{n} {kind}" for kind, n in counts.items()))
    return 1 if counts["FAILED"] or counts["MENTIONS"] else 0


if __name__ == "__main__":
    sys.exit(main())
