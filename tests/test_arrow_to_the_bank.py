"""The arrow to the bank (15 Dec 2026, the UI experiment). A step "Take 1 Murloc Fin from the bank" had nowhere to point: the addon
knew trainers, vendors, auctioneers, stations and mailboxes, no bank, and the card showed the banker's picture and no way. The
player: "the arrow to the closest bank, even if it's far, assuming same continent, is helpful. Right click removal should remove
both the description box and the arrow."

What is held here: the seed the addon comes with has the world's banks (the world database's bankers, those standing together one
bank), some for each faction on each continent. A bank step points the arrow at the nearest bank that serves the character's
faction on its continent, however far, the words as before with the way in gold under them; with none known on the continent the
words stay under the banker's picture. The bank's window opened notes the spot as a bank, with the character's faction, in
FWCS_DB.__places, which nothing sends: the helper reads no __places, and the document it sends holds no bank. A right-click
anywhere on the card puts the card away, arrow and words together, and takes back a TomTom waypoint handed over.

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from fwchelper import pipe as pipemod, scan  # noqa: E402
from test_arrow_follows_closed_window_changes import SOUP_KNOWN, bags, game, open_window  # noqa: E402
from test_bags_first import FIN, LEG, SPICES, cooking_doc, strip  # noqa: E402
from test_ingame import lupa  # noqa: E402

BANKER = "Interface\\Minimap\\Tracking\\Banker"
# what the stand-in frames do not keep, kept: whether a frame takes the mouse, its hit rect, a texture's picture
RECORD = """
  local made = CreateFrame
  CreateFrame = function(kind, name, ...)
    local f = made(kind, name, ...)
    f.EnableMouse = function(s, on) s.mouse = on end
    f.SetHitRectInsets = function(s, l, r, t, b) s.insets = { l, r, t, b } end
    return f
  end
"""
# where the character stands: a map and a spot on it (the seed's sizes and world rectangles measure)
MAPS = """
  map, px, py = 1453, 0.50, 0.50
  local names = { [1453] = "Stormwind City", [1434] = "Stranglethorn Vale", [1458] = "Undercity", [1454] = "Orgrimmar", [1429] = "Elwynn Forest" }
  C_Map = {
    GetBestMapForUnit = function() return map end,
    GetPlayerMapPosition = function() return { x = px, y = py } end,
    GetMapInfo = function(m) return { name = names[m] or ("map " .. m) } end,
  }
  function GetPlayerFacing() return 0 end
"""


def bank_step(faction="Horde", where=(1453, 0.50, 0.50)):
    """The soup's step with its one missing fin in the bank (counted at the bank, before any map was known, so nothing noted), the
    character of `faction` standing at `where`, the profession window open: the Make button's verdict sets the arrow."""
    lua = game(cooking_doc(), SOUP_KNOWN, saved=RECORD)
    lua.execute(f"bank[{FIN}] = 1; Fire('BANKFRAME_OPENED')")
    bags(lua, {FIN: 1, LEG: 1, SPICES: 1})
    lua.execute("Fire('BANKFRAME_CLOSED')")
    lua.execute(MAPS + f'map, px, py = {where[0]}, {where[1]}, {where[2]}; UnitFactionGroup = function() return "{faction}" end')
    open_window(lua)
    return lua


def pointed(lua):
    """(the verdict's words, the place the arrow points at as kept for the character or None, the arrow's words as the bare arrow says them)."""
    a = lua.eval("ns.inv.Char().arrow")
    place = (a.place.kind, a.place.map, a.place.x, a.place.y) if a and a.place else None
    return strip(lua.eval("ForeverWowCraftMake.verdict.text")), place, lua.eval("ForeverWowCraftArrow.words")


def test_the_seed_has_banks_for_both_factions_on_each_continent():
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = game(cooking_doc(), SOUP_KNOWN)
    rows = lua.eval("""(function()
      local out = {}
      for _, r in ipairs(FWCS_SEED.places) do
        if r[4] == "bank" then table.insert(out, { r[1], FWCS_SEED.world[r[1]] and FWCS_SEED.world[r[1]][1] or -1, r.faction or "", FWCS_SEED.sides[r[1]] or "" }) end
      end
      return out
    end)()""")
    banks = [tuple(r.values()) for r in rows.values()]
    assert len(banks) >= 8, banks
    for continent in (0, 1):
        for side in ("Alliance", "Horde"):
            usable = [b for b in banks if b[1] == continent and b[2] in ("", side) and b[3] in ("", side)]
            assert usable, (continent, side, banks)
    # Stormwind's three bankers are one bank, the Alliance's; Booty Bay's serves both
    assert [b[2] for b in banks if b[0] == 1453] == ["Alliance"] and [b[2] for b in banks if b[0] == 1434] == [""]


def test_a_bank_step_points_at_the_nearest_bank_of_the_characters_faction_on_its_continent():
    if lupa is None:
        return
    # the Horde in Orgrimmar: its own bank, on this map, a way in yards
    lua = bank_step("Horde", (1454, 0.45, 0.65))
    text, place, words = pointed(lua)
    assert text == "Take 1 Murloc Fin from the bank" and place and place[:2] == ("bank", 1454), (text, place)
    assert words.startswith("Cooking\nTake 1 Murloc Fin from the bank\n") and words.endswith(" yd\n(1 Murloc Fin: bank)"), words
    assert lua.eval("ForeverWowCraftArrow.symbol") == "arrow" and lua.eval("ForeverWowCraftArrow.shown") is True
    assert any(strip(t).startswith("The arrow points at the nearest bank, ") for t in lua.eval("ForeverWowCraftMake.verdict.tip").values())
    # the Horde in Stormwind: not the Alliance's bank; the nearest of its own on the continent (Booty Bay's, open to both, before
    # Undercity's), however far, the map named and about how far
    lua = bank_step("Horde", (1453, 0.60, 0.80))
    text, place, words = pointed(lua)
    assert place and place[:2] == ("bank", 1434), place
    assert "\nin Stranglethorn Vale, about " in words and lua.eval("ForeverWowCraftArrow.symbol") == "arrow", words
    assert any(strip(t).startswith("The nearest bank is in Stranglethorn Vale, about ") for t in lua.eval("ForeverWowCraftMake.verdict.tip").values())
    # (the stand-in house is the Horde's, so the Alliance's side is asked of NearestPlace itself) an Alliance character in
    # Stormwind has Stormwind's bank, on its map
    lua.execute('map, px, py = 1453, 0.60, 0.80; UnitFactionGroup = function() return "Alliance" end')
    found = lua.eval('ns.NearestPlace("bank")')
    assert (found[0].map, found[2]) == (1453, True)


def test_with_no_bank_known_on_the_continent_the_words_stay_under_the_bankers_picture():
    if lupa is None:
        return
    lua = bank_step("Horde", (1453, 0.60, 0.80))
    # the seed's banks of Kalimdor alone: none on this continent
    lua.execute("""
      local kalimdor = {}
      for _, r in ipairs(FWCS_SEED.places) do if r[4] == "bank" and FWCS_SEED.world[r[1]] and FWCS_SEED.world[r[1]][1] == 1 then table.insert(kalimdor, r) end end
      FWCS_SEED.places = kalimdor
      ForeverWowCraftArrow.tex.SetTexture = function(s, t) s.texture = t end
      ForeverWowCraftArrow.symbol = nil
      Fire("TRADE_SKILL_LIST_UPDATE")
    """)
    text, place, words = pointed(lua)
    assert text == "Take 1 Murloc Fin from the bank" and place is None, (text, place)
    assert words == "Cooking\nTake 1 Murloc Fin from the bank\n(1 Murloc Fin: bank)", words
    assert lua.eval("ForeverWowCraftArrow.symbol") == "none" and lua.eval("ForeverWowCraftArrow.tex.texture") == BANKER
    # in Kalimdor, Orgrimmar's bank
    lua.execute("map, px, py = 1454, 0.45, 0.65; Fire('TRADE_SKILL_LIST_UPDATE')")
    assert pointed(lua)[1][:2] == ("bank", 1454)



def test_a_right_click_anywhere_on_the_card_puts_away_the_arrow_and_its_words_and_the_tomtom_waypoint():
    if lupa is None:
        return
    lua = bank_step("Horde", (1454, 0.45, 0.65))
    a = "ForeverWowCraftArrow"
    # the card: the whole of it takes clicks (no inset), and the well the arrow turns in takes none of its own, so a click there
    # is the card's; the words are a string of the card
    assert list(lua.eval(f"{a}.insets").values()) == [0, 0, 0, 0] and lua.eval(f"{a}.mouse") is True
    assert lua.eval(f"rawget({a}.well, 'mouse')") is None and lua.eval(f"{a}.text.owner == {a}") is True
    lua.execute(f'{a}.scripts.OnMouseUp({a}, "RightButton")')
    assert lua.eval(f"{a}.shown") is False
    # a new step does not bring it back; the bank's window opened does (the player is at the business), pointing again
    lua.execute("Fire('BAG_UPDATE_DELAYED'); RunTimers()")
    assert lua.eval(f"{a}.shown") is False
    lua.execute("Fire('BANKFRAME_OPENED'); Fire('BANKFRAME_CLOSED')")
    assert lua.eval(f"{a}.shown") is True and lua.eval(f"{a}.symbol") == "arrow"
    # TomTom there: the card left on screen when the step's place went to TomTom, the right-click takes the waypoint back too
    lua.execute("""
      waypoints, removed = 0, {}
      TomTom = { AddWaypoint = function() waypoints = waypoints + 1; return waypoints end, RemoveWaypoint = function(_, uid) table.insert(removed, uid) end }
      ns.SetArrow(ns.NearestPlace("bank"), "Take 1 Murloc Fin from the bank", true, "1 Murloc Fin: bank", "Cooking")
    """)
    assert lua.eval("waypoints") == 1 and lua.eval(f"{a}.shown") is True
    lua.execute(f'{a}.scripts.OnMouseUp({a}, "RightButton")')
    assert lua.eval(f"{a}.shown") is False and list(lua.eval("removed").values()) == [1]
    # the bare arrow (the box unticked) is put away by a right-click as before, its words under it within its hit rect
    lua.execute(f"TomTom = nil; FWCS_DB.__ui.arrowCard = false; ns.ArrowLook(); ns.ArrowBack(); {a}:Show()")
    assert list(lua.eval(f"{a}.insets").values()) == [-40, -40, 0, -110]
    lua.execute(f'{a}.scripts.OnMouseUp({a}, "RightButton")')
    assert lua.eval(f"{a}.shown") is False


# the saved file as the game writes it, from FWCS_DB, for the helper's readers
DUMP = """
  local function Dump(v, indent)
    if type(v) == "string" then return string.format("%q", v) end
    if type(v) ~= "table" then return tostring(v) end
    local out = { "{" }
    for k, x in pairs(v) do
      if type(x) ~= "function" then
        local key = type(k) == "string" and string.format("[%q]", k) or ("[" .. tostring(k) .. "]")
        table.insert(out, indent .. "  " .. key .. " = " .. Dump(x, indent .. "  ") .. ",")
      end
    end
    table.insert(out, indent .. "}")
    return table.concat(out, "\\n")
  end
  return "FWCS_DB = " .. Dump(FWCS_DB, "")
"""


def test_the_banks_a_character_opens_stay_on_the_pc():
    if lupa is None:
        return
    lua = bank_step("Horde", (1434, 0.27, 0.77))
    lua.execute("Fire('BANKFRAME_OPENED'); Fire('BANKFRAME_CLOSED')")              # Booty Bay's bank, opened
    noted = [p for p in lua.eval("FWCS_DB.__places").values() if p.kind == "bank"]
    assert [(p.map, p.x, p.y, p.what, p.faction) for p in noted] == [(1434, 0.27, 0.77, "Bank", "Horde")]
    # an Alliance character of the account opens it too: a bank for both
    lua.execute('UnitFactionGroup = function() return "Alliance" end; Fire("BANKFRAME_OPENED")')
    assert [p.faction for p in lua.eval("FWCS_DB.__places").values() if p.kind == "bank"] == [False]
    # with a merchant met too (something the helper does send), the saved file's every table the helper reads, and the document it
    # sends: no bank, and not the bank's spot
    lua.execute(MAPS + 'map, px, py = 1453, 0.31, 0.62; wares = { 2320 }; function GetMerchantNumItems() return #wares end; '
                'function GetMerchantItemLink(i) return "|cffffffff|Hitem:" .. wares[i] .. "::::::::1:::::::|h[x]|h|r" end; '
                'function GetMerchantItemInfo() return "Coarse Thread", "tex", 10, 1, -1, true, true end; '
                'UnitGUID = function() return "Creature-0-1-2-3-1234-0000ABCD" end; Fire("MERCHANT_SHOW")')
    with tempfile.TemporaryDirectory() as tmp:
        saved = Path(tmp) / "ForeverWowCraftScanner.lua"
        saved.write_text(lua.execute(DUMP), encoding="utf-8")
        db = scan.saved_db(saved)
    assert any(p.get("kind") == "bank" for p in db["__places"]), db["__places"]             # it is in the file, on the PC
    seen, met, asked, colours = scan.vendors(db=db), scan.trainers(db=db), scan.recipes(db=db), scan.colours(db=db)
    assert list(seen) == [1234]
    sent = json.dumps(pipemod.vendors_document(seen, met, asked, colours))
    assert "bank" not in sent.lower() and "0.77" not in sent and "1434" not in sent, sent
    assert not any(k.startswith("__") for k in scan._datasets(db))                       # the scans read no table of the addon's own


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
