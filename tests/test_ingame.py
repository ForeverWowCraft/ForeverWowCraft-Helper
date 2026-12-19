"""The addon's Lua, run: what is left of a route for a character that has things (Tailor.lua),
and the /fwc window drawn against a stand-in for the game (every file of the .toc, in order).

Needs a Lua: `pip install lupa` (it is not needed to use the helper). Without it, this says so
and passes: tests/lua_check.py still reads the files.
"""
import re
import sys
from pathlib import Path

HELPER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HELPER))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from fwchelper import plans  # noqa: E402
from test_plans import document  # noqa: E402

try:
    from lupa import lua51 as lupa          # the game's Lua is 5.1
except ImportError:
    try:
        import lupa
    except ImportError:
        lupa = None

ADDON = HELPER / "addon" / "ForeverWowCraftScanner"
BOLT, CLOTH, THREAD, SHIRT, VEST, DYE = 2996, 2589, 2320, 2576, 2568, 2324

# A stand-in for the game: frames that take any call, remember their scripts, events and text.
GAME = r'''
frames, strings, printed, timers = {}, {}, {}, {}
local function Widget()
  local w = { scripts = {}, events = {}, shown = true, text = "" }
  return setmetatable(w, { __index = function(self, key)
    if key == "SetScript" then return function(s, name, fn) s.scripts[name] = fn end end
    if key == "RegisterEvent" then return function(s, event)
      if event == "NO_SUCH_EVENT" or event == "PLAYERBANKSLOTS_CHANGED" then error("unknown event " .. event) end
      s.events[event] = true end end
    if key == "UnregisterEvent" then return function(s, event) s.events[event] = nil end end
    if key == "Show" then return function(s) local was = s.shown; s.shown = true; if not was and s.scripts.OnShow then s.scripts.OnShow(s) end end end
    if key == "Hide" then return function(s) s.shown = false end end
    if key == "Disable" then return function(s) s.enabled = false end end
    if key == "Enable" then return function(s) s.enabled = true end end
    if key == "IsShown" then return function(s) return s.shown end end
    if key == "SetText" or key == "SetFormattedText" then return function(s, t, ...) s.text = select("#", ...) > 0 and string.format(t, ...) or tostring(t) end end
    if key == "GetText" then return function(s) return s.text end end
    if key == "SetAttribute" then return function(s, k, v) local a = rawget(s, "attributes") or {}; a[k] = v; s.attributes = a end end
    if key == "GetAttribute" then return function(s, k) local a = rawget(s, "attributes"); return a and a[k] end end
    if key == "SetHeight" then return function(s, h) s.height = h end end
    if key == "GetHeight" then return function(s) return rawget(s, "height") or 400 end end
    if key == "CreateFontString" then return function(s) local f = Widget(); f.owner = s; table.insert(strings, f); return f end end
    if key == "CreateTexture" then return function() return Widget() end end
    if key == "GetFont" then return function() return "font", 12 end end
    if key == "GetPoint" then return function() return "CENTER", nil, "CENTER", 0, 0 end end
    if key:sub(1, 3) == "Get" then return function() return 0 end end
    return function() end
  end })
end
function CreateFrame(_, name, parent, template) local f = Widget(); f.template = template or ""; f.parent = parent; if name then _G[name] = f end; table.insert(frames, f); return f end
function Fire(event, ...)
  for _, f in ipairs(frames) do
    if f.events[event] and f.scripts.OnEvent then f.scripts.OnEvent(f, event, ...) end
  end
end
function RunTimers() local due = timers; timers = {}; for _, fn in ipairs(due) do fn() end end
-- what is on screen: a string shown, on a frame shown, whose parents are shown (one hidden hides what is in it)
function Visible(f) local seen = 0; while type(f) == "table" and seen < 50 do if rawget(f, "shown") == false then return false end; f = rawget(f, "parent"); seen = seen + 1 end; return true end
function AllText() local out = {}; for _, s in ipairs(strings) do if s.shown and Visible(s.owner) then table.insert(out, s.text) end end; return table.concat(out, "\n") end
-- the /fwc window's text with each of its tabs shown in turn (the route, the shopping, what is left to sell), then the tab it had
function AllTabs()
  local w = ForeverWowCraftWindow
  if not (w and w.SetTab and w.tabs) then return AllText() end
  local was, out = w.tab, {}
  for _, key in ipairs({ "route", "shopping", "sell" }) do w.SetTab(key); table.insert(out, AllText()) end
  w.SetTab(was or "route")
  return table.concat(out, "\n")
end
UIParent, GameTooltip, UIErrorsFrame, Minimap = Widget(), Widget(), Widget(), Widget()
function GameTooltip_Hide() end
hooks = {}                          -- hooks[name or table] = { fn, ... }, what hooksecurefunc was given
function hooksecurefunc(a, b, c)
  local key, fn = c and b or a, c or b
  local owner = c and a or _G
  hooks[key] = hooks[key] or {}
  table.insert(hooks[key], fn)
  local orig = owner[key]
  owner[key] = function(...) if orig then orig(...) end; for _, h in ipairs(hooks[key]) do h(...) end end
end
function PlaySound() end
function InterfaceOptions_AddCategory(panel) registered_panel = panel end
UISpecialFrames, SlashCmdList, SOUNDKIT = {}, {}, {}
Enum = { AuctionHouseSortOrder = { Price = 1 } }
C_Timer = { After = function(_, fn) table.insert(timers, fn) end, NewTicker = function() return { Cancel = function() end } end }
mail = {}                           -- mail[i] = { { itemID, count }, ... }, the inbox while a mailbox is open
owned = {}                          -- owned[i] = { itemID, quantity, status }, the character's auctions once asked for
asked = 0
C_AuctionHouse = {
  SendSearchQuery = function() end,
  QueryOwnedAuctions = function() asked = asked + 1 end,
  GetNumOwnedAuctions = function() return #owned end,
  GetOwnedAuctionInfo = function(i) local a = owned[i]; return { itemKey = { itemID = a[1] }, quantity = a[2], status = a[3] } end,
}
function GetInboxNumItems() return #mail end
function GetInboxItem(i, a) local s = mail[i] and mail[i][a]; if s then return "name", s[1], "texture", s[2] end end
function print(...) table.insert(printed, table.concat({ ... }, " ")) end
time = os.time
function GetTime() return os.clock() end
function GetRealmName() return "Stonespine" end
function UnitName() return "Thrallson" end
function UnitFactionGroup() return "Horde" end
function FormatLargeNumber(n) return tostring(n) end
bags = { [0] = {} }                 -- bags[bag][slot] = { itemID, count }
bank = {}                           -- bank[itemID] = count, what the game counts with the bank open
NUM_BAG_SLOTS = 4
C_Container = {
  GetContainerNumSlots = function(bag) return bags[bag] and 16 or 0 end,
  GetContainerItemInfo = function(bag, slot) local s = bags[bag] and bags[bag][slot]; if s then return { itemID = s[1], stackCount = s[2] } end end,
}
function GetItemCount(item, withBank)
  local n = 0
  for _, bag in pairs(bags) do for _, s in pairs(bag) do if s[1] == item then n = n + s[2] end end end
  return n + (withBank and (bank[item] or 0) or 0)
end
skill = 44
money = 1000000                     -- copper in the bags: 100 gold, so that nothing is short of gold unless a test says
function GetMoney() return money end
function GetNumSkillLines() return 2 end
function GetSkillLineInfo(i) if i == 1 then return "Professions", true end return "Tailoring", false, false, skill end
locale = "enUS"
function GetLocale() return locale end
known, spells, loads = {}, {}, {}   -- the client's names: known[itemID], spells[spellID]; loads: the items it was asked to load
C_Item = {
  GetItemInfo = function(id) return known[id] end,
  RequestLoadItemDataByID = function(id) table.insert(loads, id) end,
}
function GetSpellInfo(id) return spells[id] end
FWCS_QUEUE = { ["FWC Tailoring"] = { { 2996, "Bolt of Linen Cloth" }, { 2589, "Linen Cloth" }, { 2320, "Coarse Thread" } } }
ns = {}
function Load(name, source)
  local chunk = assert(loadstring(source, name))
  chunk("ForeverWowCraftScanner", ns)
end
'''


def _game(doc=None, saved=None, routes=None, prices=None):
    """A Lua with the stand-in game and the addon loaded as the .toc says, the character logged in.
    `saved`: Lua run before the files, as the saved file the game reads in; `prices`: the price lists Plans.lua holds."""
    lua = lupa.LuaRuntime()
    lua.execute(GAME)
    if saved:
        lua.execute(saved)
    toc = (ADDON / "ForeverWowCraftScanner.toc").read_text(encoding="utf-8")
    files = [line.strip() for line in toc.splitlines() if line.strip().endswith(".lua")]
    assert files == ["Queue.lua", "Plans.lua", "Fresh.lua", "ForeverWowCraftScanner.lua", "Tailor.lua", "Inventory.lua", "Widgets.lua", "Style.lua", "Window.lua",
                     "Minimap.lua", "Background.lua", "Remind.lua", "Panel.lua", "Seed.lua", "Places.lua", "Shop.lua", "Verdict.lua", "Craft.lua", "Prices.lua"]
    for name in files:
        if name == "Queue.lua":
            continue                                    # the stand-in has a short one
        source = plans.plans_text([doc or document()], "test", routes=routes, prices=prices) if name == "Plans.lua" else (ADDON / name).read_text(encoding="utf-8")
        lua.globals().Load(name, source)
    lua.execute('Fire("PLAYER_LOGIN"); Fire("PLAYER_ENTERING_WORLD", true); RunTimers()')
    return lua


def _tailor(lua, skill, have):
    """ns.Tailor of the document's route, as Python values."""
    lua.globals().have = lua.table_from(have)
    out = lua.eval(f'ns.Tailor(FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"], {skill}, have)')
    return {k: (dict(v) if lupa.lua_type(v) == "table" else v) for k, v in out.items()}


def test_a_route_with_nothing_in_hand_is_the_route():
    lua = _game()
    out = _tailor(lua, 1, {})
    # 40 bolts from 80 cloth; 10 shirts use 10 of them; 12 vests use 36: 30 from stock, 6 made of 12 more cloth
    assert out["buy"] == {CLOTH: 92, THREAD: 22, DYE: 10} and out["make"] == {BOLT: 6} and out["used"] == {}
    assert out["sell"] == {SHIRT: 10, VEST: 12} and out["crafts"] == 62
    assert out["spent"] == 92 * 30 + 22 * 10 + 10 * 25 and out["sold"] == 10 * 40.5 + 12 * 120


def test_what_the_character_has_is_taken_off():
    lua = _game()
    out = _tailor(lua, 1, {BOLT: 20, THREAD: 100, CLOTH: 10})
    # the first step makes bolts whatever is in hand (it is how the skill is gained); the 20 owned
    # bolts go into shirts and vests, so no more are made, and the 10 cloth go into the first step
    assert out["buy"] == {CLOTH: 70, DYE: 10} and out["make"] == {}
    assert out["used"] == {BOLT: 20, THREAD: 22, CLOTH: 10}
    assert out["sell"] == {SHIRT: 10, VEST: 12, BOLT: 14}        # the bolts the route made and did not need


def test_from_the_characters_skill_on():
    lua = _game()
    step = 'FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps'
    assert [lua.eval(f"ns.CraftsLeft({step}[3], {s})") for s in (1, 51, 55, 59, 60)] == [12, 12, 7, 2, 0]
    # at 44 the bolts of the first step were never made: the shirts' are made the way that step made them
    out = _tailor(lua, 44, {})
    assert [(s["step"]["recipe"], s["crafts"], s["from"], s["to"]) for s in out["steps"].values()] == \
        [("White Linen Shirt", 7, 44, 51), ("Brown Linen Vest", 12, 51, 60)]
    assert out["make"] == {BOLT: 7 + 36} and out["buy"] == {CLOTH: 86, THREAD: 19, DYE: 7}
    assert _tailor(lua, 60, {})["crafts"] == 0


def test_a_part_of_the_route():
    lua = _game()
    step = 'FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps'
    # the vests' step (51-60, 12 crafts): all of it within 44-60, none of it up to 51, 7 of it up to 56
    assert [lua.eval(f"ns.CraftsLeft({step}[3], 44, {u})") for u in (60, 51, 56)] == [12, 0, 7]
    assert lua.eval(f"ns.CraftsLeft({step}[3], 55, 56)") == 2                      # one point of 1.333 crafts: rounded up
    # 44 to 51: the shirts only; the bolts for them made, nothing of the vests
    lua.globals().have = lua.table_from({})
    out = lua.eval('ns.Tailor(FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"], 44, have, 51)')
    assert out["to"] == 51 and out["crafts"] == 7 and dict(out["make"]) == {BOLT: 7} and dict(out["buy"]) == {CLOTH: 14, THREAD: 7, DYE: 7}
    assert [(s["from"], s["to"]) for s in out["steps"].values()] == [(44, 51)]
    # and from the start to 41: the first step alone, its bolts left to sell
    out = lua.eval('ns.Tailor(FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"], 1, have, 41)')
    assert dict(out["sell"]) == {BOLT: 40} and dict(out["buy"]) == {CLOTH: 80}


def test_a_recipe_to_buy_is_on_the_list_unless_owned():
    doc = document()
    doc["items"]["6000"] = "Pattern: Brown Linen Vest"
    doc["plans"]["tailoring-trainer"]["steps"][2]["learn"] = [6000, 500]
    lua = _game(doc)
    out = _tailor(lua, 1, {})
    assert [dict(r) for r in out["learn"].values()] == [{"item": 6000, "cost": 500, "owned": False}]
    assert out["spent"] == 92 * 30 + 22 * 10 + 10 * 25 + 500
    assert _tailor(lua, 1, {6000: 1})["spent"] == 92 * 30 + 22 * 10 + 10 * 25
    assert _tailor(lua, 55, {})["learn"] == {}                   # past the step's start: it is known already


def test_the_window_shows_the_route_less_bags_and_bank():
    lua = _game()
    lua.execute("bags[0][1] = { 2996, 5 }; bags[0][2] = { 2320, 20 }; bags[0][3] = { 99999, 3 }")     # the last is nothing a profession uses
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("")')
    text = lua.eval("AllTabs()")
    assert "Tailoring 44 to 60, from your skill. 19 crafts." in text, text
    for part in ("Shopping list", "Linen Cloth", "From what you have", "The route", "White Linen Shirt", "Make on the way", "Left to sell",
                 "Stonespine (Horde)", "Bags: counted", "Bank: open it once", "Mail: open a mailbox once", "Auctions: open the AH once",
                 "Hover an item to see which of your characters has it."):
        assert part in text, part
    # the tabs: the route first, then the shopping and what is left to sell, each with how much it holds
    assert [lua.eval(f"ForeverWowCraftWindow.tabs[{i}].text") for i in (1, 2, 3)] == \
        ["The route \u00b7 19 crafts", "Shopping \u00b7 2 items", "To sell \u00b7 2 items"]
    assert "Left to sell" not in lua.eval("AllText()") and "White Linen Shirt" in lua.eval("AllText()")      # one tab at a time
    # the four tiles: to buy (and what the bags save), sold back, the two together, the gold in the bags
    tile = lambda key, part: re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval(f"ForeverWowCraftWindow.tiles.{key}.{part}.text"))  # noqa: E731
    assert [tile(k, "label") for k in ("buy", "sold", "net", "bags")] == ["TO BUY", "SELLS BACK", "NET COST", "IN YOUR BAGS"]
    assert tile("buy", "value") == "24s 55c" and tile("bags", "note") == "enough"
    # the next step, as the Make button would say it with the profession window closed, and its button to the arrow
    assert lua.eval("ForeverWowCraftNextStep.text.text") == lua.eval('ns.craft.Standing("tailoring").text') and lua.eval("ForeverWowCraftShowWay.enabled") is not False
    assert "You do not have" not in text
    # the Auctionator import: what is left to buy on the auction house, with quantities, no vendor items
    # (at 44 with 5 bolts and 20 thread: 7 shirts need 2 more bolts, 12 vests 36: 38 bolts from 76 cloth)
    assert lua.eval("(ns.AuctionatorImport())") == 'FWC Tailoring 44-60^"Linen Cloth";;;;;;;;;;;;;76'
    # or everything from nothing: 43 bolts from 86 cloth (the thread is a vendor item: left out)
    assert lua.eval("(ns.AuctionatorImport(true))") == 'FWC Tailoring 44-60 all^"Linen Cloth";;;;;;;;;;;;;86'
    # what the list comes to
    sum_ = dict(lua.eval("select(2, ns.AuctionatorImport())"))
    assert sum_ == {"items": 1, "units": 76, "recipes": 0, "cost": 76 * 30, "unpriced": 0, "english": 0}
    lua.execute("ns.ShowAuctionator()")                                      # what the button does: the box opens
    plain = re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    assert "1 distinct item, 76 units, about 22s 80c at the route's prices" in plain
    # the Feedback button: the project's Discord in a box, the link selected for Ctrl+C
    lua.execute("ns.ShowFeedback()")
    assert lua.eval("ns.DISCORD").startswith("https://discord.gg/") and "Say so on the project's Discord" in lua.eval("AllText()")
    me = lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"]')
    assert (me["items"][BOLT][1], me["items"][BOLT][2]) == (5, 0)
    assert me["items"][99999] is None and me["skills"][197] == 44 and me["faction"] == "Horde"
    # the bank counts once it has been open; closed again, what was seen stays
    lua.execute('bank[2589] = 40; Fire("BANKFRAME_OPENED"); RunTimers(); Fire("BANKFRAME_CLOSED"); bank[2589] = nil; RunTimers()')
    assert me["items"][CLOTH][2] == 40 and me["bankSeen"] is not None
    text = lua.eval("AllText()")
    assert "Bank: open it once" not in text and "Bank: counted 0 min ago" in text
    # the mail counts while a mailbox is open; the auctions once the auction house has sent the list
    # (asked for when it opens); a sold auction is money, not an item. 36 cloth left to buy, then 20
    lua.execute('mail[1] = { { 2589, 10 } }; Fire("MAIL_SHOW"); Fire("MAIL_INBOX_UPDATE"); RunTimers(); Fire("MAIL_CLOSED"); mail[1] = nil; RunTimers()')
    assert me["items"][CLOTH][3] == 10 and me["mailSeen"] is not None
    assert lua.eval("(ns.AuctionatorImport())") == 'FWC Tailoring 44-60^"Linen Cloth";;;;;;;;;;;;;26'
    lua.execute('Fire("AUCTION_HOUSE_SHOW"); owned = { { 2589, 6, 0 }, { 2589, 99, 1 } }; Fire("OWNED_AUCTIONS_UPDATED"); RunTimers(); Fire("AUCTION_HOUSE_CLOSED"); RunTimers()')
    assert lua.eval("asked") == 1 and me["items"][CLOTH][4] == 6 and me["ahSeen"] is not None
    assert lua.eval("(ns.AuctionatorImport())") == 'FWC Tailoring 44-60^"Linen Cloth";;;;;;;;;;;;;20'
    plain = re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    assert "Mail: counted 0 min ago" in plain and "Auctions: counted 0 min ago" in plain
    # the bags are read again without losing the other places
    lua.execute('bags[0][4] = { 2589, 1 }; Fire("BAG_UPDATE_DELAYED"); RunTimers()')
    assert [me["items"][CLOTH][i] for i in (1, 2, 3, 4)] == [1, 40, 10, 6]
    assert lua.eval("(ns.AuctionatorImport())") == 'FWC Tailoring 44-60^"Linen Cloth";;;;;;;;;;;;;19'
    # a skill gained and a bag change draw it again
    lua.execute('skill = 51; bags[0][1] = nil; Fire("CHAT_MSG_SKILL"); RunTimers()')
    assert "Tailoring 51 to 60" in lua.eval("AllText()") and "White Linen Shirt" not in lua.eval("AllText()")
    # another character's things count unless switched off (the shipped default since 1.6.13); /fwc alts switches
    lua.execute('FWCS_DB.__chars["Stonespine|Bankalt"] = { name = "Bankalt", house = "Stonespine", faction = "Horde", items = { [2996] = { 0, 36 } } }; Fire("BAG_UPDATE_DELAYED"); RunTimers()')
    counted = lua.eval("AllText()")
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("alts")')
    alone = lua.eval("AllText()")
    assert "Make on the way" not in counted and "Make on the way" in alone and lua.eval("FWCS_DB.__ui.alts") is False
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("alts")')
    assert "Make on the way" not in lua.eval("AllText()") and lua.eval("FWCS_DB.__ui.alts") is True
    # said by hand, the skill to plan from; and a character without the profession gets the whole route
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("from 1")')
    assert "Tailoring 1 to 60, from the skill you gave" in lua.eval("AllText()")
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("from auto"); GetSkillLineInfo = function() return "Professions", true end; Fire("SKILL_LINES_CHANGED"); RunTimers()')
    # the profession shown is kept only while the character has it: nothing now, until picked
    # from the row of buttons (one per profession the routes cover, greyed when not the character's)
    assert "This character has no profession yet." in lua.eval("AllText()") and lua.eval("ForeverWowCraftAlso.text") == "-"
    assert lua.eval("ForeverWowCraftProfessionTailoring.text") == "|cff808080Tailoring|r"
    assert lua.eval("ForeverWowCraftProfessionEnchanting.text") == "|cff808080Enchanting|r"
    lua.execute("ForeverWowCraftProfessionTailoring.scripts.OnClick(ForeverWowCraftProfessionTailoring)")
    text = lua.eval("AllText()")
    assert "Tailoring 1 to 60, a profession you do not have: the whole route" in text
    # the pick not learned: one line, as the arrow says it (test_arrow_for_a_profession_not_learned)
    assert "Learn Tailoring from a trainer first:" in text and "The whole route is shown, from skill 1." in text
    assert lua.eval("(ns.AuctionatorImport())").startswith('FWC Tailoring 1-60^"Linen Cloth";;;;;;;;;;;;;')
    # the sliders: a part of the route, kept for the character; back at the ends it is the whole route
    lua.execute('GetSkillLineInfo = function(i) if i == 1 then return "Professions", true end return "Tailoring", false, false, 44 end; Fire("SKILL_LINES_CHANGED"); RunTimers()')
    assert (lua.eval("ForeverWowCraftRange.min"), lua.eval("ForeverWowCraftRange.max"), lua.eval("ForeverWowCraftRange.from"),
            lua.eval("ForeverWowCraftRange.upto")) == (1, 60, 44, 60)
    lua.execute('ForeverWowCraftRange:Moved("upto", 51)')
    plain = re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    assert "Tailoring 44 to 51 (of 60), from your skill. 7 crafts." in plain and "Brown Linen Vest" not in plain
    assert lua.eval("(ns.AuctionatorImport())") == ""                               # the alts' bolts cover the shirts
    assert lua.eval("(ns.AuctionatorImport(true))") == 'FWC Tailoring 44-51 all^"Linen Cloth";;;;;;;;;;;;;14'
    assert lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].upto.tailoring') == 51
    lua.execute('ForeverWowCraftRange:Moved("from", 55)')                             # not past the other end: held to 50
    assert "Tailoring 50 to 51 (of 60), from the skill you gave" in re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    lua.execute('ForeverWowCraftRange:Moved("from", 44); ForeverWowCraftRange:Moved("upto", 60)')
    assert "Tailoring 44 to 60, from your skill." in lua.eval("AllText()")
    assert lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].upto.tailoring') is None
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("to 56")')
    assert "Tailoring 44 to 56 (of 60)" in lua.eval("AllText()")
    # the numbers typed: Enter takes one; Reset is the character's skill to the route's end
    lua.execute('local e = ForeverWowCraftRange.fromText; e.text = "47"; e.scripts.OnEnterPressed(e)')
    assert "Tailoring 47 to 56 (of 60), from the skill you gave" in re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    lua.execute("ForeverWowCraftReset.scripts.OnClick(ForeverWowCraftReset)")
    assert "Tailoring 44 to 60, from your skill." in lua.eval("AllText()")
    # the gold: how far it reaches is said; ticked, the route is cut there (the slider's right end
    # is then the gold's, and moving the left end does not make it the player's)
    plain = lambda: re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))  # noqa: E731
    lua.execute('money = 0; Fire("PLAYER_MONEY"); RunTimers()')
    assert "Gold in your bags, 0c: as far as skill 44 of the 60." in plain()
    lua.execute('money = 110; Fire("PLAYER_MONEY"); RunTimers()')           # 25c a point from here, with the alt's bolts
    assert "Gold in your bags, 1s 10c: as far as skill 48 of the 60." in plain() and lua.eval("ForeverWowCraftGold.text") == "1s 10c"
    lua.execute("ForeverWowCraftCap.scripts.OnClick(ForeverWowCraftCap)")
    assert "Tailoring 44 to 48 (of 60), from your skill." in plain() and "as far as skill 48, where the list stops" in plain()
    assert lua.eval("(ns.AuctionatorImport(true))").startswith("FWC Tailoring 44-48 all^")
    assert lua.eval("ForeverWowCraftRange.upto") == 48 and lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].upto.tailoring') is None
    lua.execute('ForeverWowCraftRange:Moved("from", 46)')
    assert "Tailoring 46 to 50 (of 60)" in plain() and lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].upto.tailoring') is None
    # an amount typed counts instead of the bags, until the box is emptied; nonsense is the bags
    lua.execute('local e = ForeverWowCraftGold; e.text = "2g"; e.scripts.OnEnterPressed(e)')
    assert "Gold as typed, 2g 00s: enough for all of this." in plain() and "Tailoring 46 to 60, from the skill you gave" in plain()
    lua.execute('local e = ForeverWowCraftGold; e.text = "lots"; e.scripts.OnEnterPressed(e)')
    assert "Gold in your bags, 1s 10c: as far as skill 50, where the list stops" in plain()
    lua.execute("ForeverWowCraftCap.scripts.OnClick(ForeverWowCraftCap)")
    assert "Tailoring 46 to 60" in plain() and "as far as skill 50 of the 60." in plain()
    lua.execute('ForeverWowCraftRange:Moved("from", 44); money = 0')
    # a second profession counted: by hand, and by itself once the character has one
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("also enchanting")')
    plain = re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllTabs()"))
    assert "Tailoring with Enchanting 44 to 60, from your skill." in plain and "disenchant" in plain
    assert lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].also.tailoring') == "enchanting"
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("also none")')
    assert "with Enchanting" not in lua.eval("AllText()") and lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].also.tailoring') is False
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("also auto")')
    assert "with Enchanting" not in lua.eval("AllText()")                           # not an enchanter: nothing counted by itself
    lua.execute('GetNumSkillLines = function() return 3 end; GetSkillLineInfo = function(i) if i == 1 then return "Professions", true end '
                'if i == 2 then return "Tailoring", false, false, 44 end return "Enchanting", false, false, 20 end; Fire("SKILL_LINES_CHANGED"); RunTimers()')
    assert "Tailoring with Enchanting 44 to 60" in re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    # the buttons: the character's own in plain text, the lit one the one shown; under Also, the second one to count
    assert lua.eval("ForeverWowCraftProfessionTailoring.text") == "Tailoring" and lua.eval("ForeverWowCraftProfessionEnchanting.text") == "Enchanting"
    assert lua.eval("ForeverWowCraftAlso.text") == "Also: Enchanting"
    lua.execute("ForeverWowCraftAlso.scripts.OnClick(ForeverWowCraftAlso)")
    plain = re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    assert "( ) None" in plain and "(x) Enchanting (20)" in plain and "Tailoring (44)" not in plain
    # a secondary profession (cooking) is neither counted by itself nor offered, though it is a profession to show
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("also none"); GetNumSkillLines = function() return 3 end; '
                'GetSkillLineInfo = function(i) if i == 1 then return "Professions", true end '
                'if i == 2 then return "Tailoring", false, false, 44 end return "Cooking", false, false, 75 end; '
                'Fire("SKILL_LINES_CHANGED"); RunTimers(); SlashCmdList.FOREVERWOWCRAFT("also auto")')
    plain = re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    assert "( ) Enchanting (not yours)" in plain and lua.eval("ForeverWowCraftProfessionCooking.text") == "Cooking" and ") Cooking" not in plain
    assert "with Cooking" not in plain and "with Enchanting" not in plain
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("also cooking")')
    assert "secondary profession" in lua.eval("printed[#printed]") and lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].also.tailoring') is None
    lua.execute("ForeverWowCraftAlso.scripts.OnClick(ForeverWowCraftAlso)")   # closed again
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("to auto")')
    # /fwc again closes it; /fwcs plan opens it
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("")')
    assert lua.eval("ForeverWowCraftWindow:IsShown()") is False and "Shopping list" not in lua.eval("AllTabs()")


def test_bags_that_change_with_the_window_closed_are_counted_when_it_opens():
    # since 1.7.5 a bag change counts the bags slot by slot only for the window shown; it counts them itself as it
    # opens, and the shopping list and the Make button read the bags live (ns.inv.Count): none of them sees an old count
    lua = _game()
    lua.execute('SlashCmdList.FOREVERWOWCRAFT(""); ns.ToggleWindow()')            # opened and closed: 0 bolts counted
    assert lua.eval("ForeverWowCraftWindow:IsShown()") is False
    lua.execute('bags[0][1] = { 2996, 5 }; bags[0][2] = { 2320, 20 }; Fire("BAG_UPDATE_DELAYED"); RunTimers()')
    me = lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"]')
    assert me["items"][BOLT] is None                                                # not counted with the window closed
    assert lua.eval("ns.inv.Count(2996)") == 5                                      # what the list and the button read
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("")')
    assert me["items"][BOLT][1] == 5                                                # counted as it opened
    assert lua.eval("(ns.AuctionatorImport())") == 'FWC Tailoring 44-60^"Linen Cloth";;;;;;;;;;;;;76'   # the list less the 5 bolts


def test_a_client_in_another_language_sees_its_own_names():
    lua = _game()
    # the profession is found by the client's own name for it (the first rank's spell); a recipe is a spell,
    # an item the client has met (the shirt, the vest, the dye) is named by it
    lua.execute('locale = "deDE"; spells[3908] = "Schneiderei"; spells[2393] = "Weißes Leinenhemd"; '
                'known[2576] = "Weißes Leinenhemd"; known[2568] = "Braune Leinenweste"; known[2324] = "Bleichmittel"; '
                'GetSkillLineInfo = function(i) if i == 1 then return "Berufe", true end return "Schneiderei", false, false, skill end; '
                'Fire("SKILL_LINES_CHANGED"); RunTimers(); SlashCmdList.FOREVERWOWCRAFT("")')
    text = lua.eval("AllText()")
    assert "Tailoring 44 to 60, from your skill. 19 crafts." in text and "Weißes Leinenhemd" in text and "White Linen Shirt" not in text
    # the items the client has not handed over yet are asked for, and English meanwhile; the import string says so
    assert "Linen Cloth" in text and set(lua.eval("loads").values()) >= {2320, 2589, 2996}      # (the arrow's verdict may ask more)
    assert lua.eval("(ns.AuctionatorImport())") == 'FWC Tailoring 44-60^"Linen Cloth";;;;;;;;;;;;;86'
    assert dict(lua.eval("select(2, ns.AuctionatorImport())"))["english"] == 1
    lua.execute("ns.ShowAuctionator()")
    assert "1 name is still in English" in re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    # the names come: the window is drawn again, once, and the import string is the client's
    lua.execute('known[2589] = "Leinenstoff"; known[2996] = "Leinenstoffballen"; Fire("ITEM_DATA_LOAD_RESULT", 2589); Fire("ITEM_DATA_LOAD_RESULT", 2996); RunTimers()')
    text = lua.eval("AllText()")
    assert "Leinenstoff" in text and "Leinenstoffballen" in text and "Linen Cloth" not in text
    assert lua.eval("(ns.AuctionatorImport())") == 'FWC Tailoring 44-60^"Leinenstoff";;;;;;;;;;;;;86'
    assert dict(lua.eval("select(2, ns.AuctionatorImport())"))["english"] == 0
    loads = list(lua.eval("loads").values())
    assert len(loads) == len(set(loads))                                        # asked once each, not again
    # an item no one asked for does not draw the window; a closed window is not drawn either
    lua.execute('Fire("ITEM_DATA_LOAD_RESULT", 99999); ForeverWowCraftWindow:Hide(); Fire("ITEM_DATA_LOAD_RESULT", 2320); RunTimers()')


def test_a_character_without_a_profession_sees_no_route_until_one_is_picked():
    lua = _game()
    lua.execute('GetSkillLineInfo = function() return "Professions", true end; SlashCmdList.FOREVERWOWCRAFT("")')
    plain = re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    assert lua.eval("ForeverWowCraftAlso.text") == "-" and "This character has no profession yet." in plain
    assert "Shopping list" not in plain and "Skill" not in plain and not lua.eval("ForeverWowCraftRange.shown")
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("from 10")')
    assert "no profession shown yet" in lua.eval("printed[#printed]")
    # the buttons still offer every profession, greyed; one clicked, its whole route shows; Also opens nothing until then
    lua.execute("ForeverWowCraftAlso.scripts.OnClick(ForeverWowCraftAlso)")
    assert lua.eval("ForeverWowCraftPicker") is None
    assert lua.eval("ForeverWowCraftProfessionTailoring.text") == "|cff808080Tailoring|r"
    lua.execute("ForeverWowCraftProfessionTailoring.scripts.OnClick(ForeverWowCraftProfessionTailoring)")
    plain = re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllTabs()"))
    assert "Tailoring 1 to 60, a profession you do not have" in plain and "Shopping list" in plain and lua.eval("ForeverWowCraftRange.shown")
    assert lua.eval("ForeverWowCraftAlso.text") == "Also: none"


def test_the_guide_takes_the_place_of_the_route_with_three_steps_and_one_button():
    """1.9.0: with nothing to show, the window is a guide: three steps (Done, Now, Then) as they stand for this character,
    the one line chat says, the facts of before under it, and one button where there is one to press."""
    strip = lambda s: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", s or "")  # noqa: E731
    lua = _game()
    lua.execute('GetSkillLineInfo = function() return "Professions", true end; SlashCmdList.FOREVERWOWCRAFT("")')
    steps = [strip(lua.eval(f"ForeverWowCraftWindow.guide.steps[{i}].text")) for i in (1, 2, 3)]
    assert steps == ["Done \u00b7 The helper is on this PC", "Done \u00b7 Routes for Stonespine (Horde) are here", "Now \u00b7 Train a profession"], steps
    assert lua.eval("ForeverWowCraftWindow.guide.shown") is not False and lua.eval("ForeverWowCraftWindow.route.shown") is False
    assert "pick one under Other professions on the left" in strip(lua.eval("ForeverWowCraftWindow.guide.detail.text"))
    assert not lua.eval("ForeverWowCraftWindowReload.shown") and not lua.eval("ForeverWowCraftGetHelper.shown")
    # a profession picked: the route in its place, the guide gone
    lua.execute("ForeverWowCraftProfessionTailoring.scripts.OnClick(ForeverWowCraftProfessionTailoring)")
    assert lua.eval("ForeverWowCraftWindow.guide.shown") is False and lua.eval("ForeverWowCraftWindow.route.shown") is not False
    # no realm the game names: the realm's kind is the step, a button a kind, each as /fwc realm <kind>
    lua = _game()
    lua.execute('GetRealmName = function() return nil end; ns.RealmName = function() return nil end; SlashCmdList.FOREVERWOWCRAFT("")')
    assert strip(lua.eval("ForeverWowCraftWindow.guide.steps[2].text")) == "Now \u00b7 Say which kind of realm this is"
    assert strip(lua.eval("ForeverWowCraftWindow.guide.lead.text")) == "The game is not telling the addon which realm this is."
    assert all(lua.eval(f"ForeverWowCraftRealm{k}.shown") for k in ("PvE", "PvP", "RP", "RPPvP"))
    lua.execute("said = nil; ns.SayRealmKind = function(k) said = k; return 'kind ' .. k end; ForeverWowCraftRealmRPPvP.scripts.OnClick(ForeverWowCraftRealmRPPvP)")
    assert lua.eval("said") == "rppvp" and lua.eval("printed[#printed]").endswith("kind rppvp")


def test_the_next_step_card_and_its_button_to_the_arrow():
    """The card at the top of the route: what the Make button would say with the profession window closed, and Show me the way
    sets the arrow to it, switching the arrow on if it was off; Shopping list opens the step's list."""
    lua = _game()
    lua.execute("bags[0][1] = { 2996, 5 }; bags[0][2] = { 2320, 20 }")
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("")')
    v = lua.eval('ns.craft.Standing("tailoring")')
    assert lua.eval("ForeverWowCraftNextStep.text.text") == v.text and lua.eval("ForeverWowCraftNextStep.verdict") is not None
    lua.execute('ns.ArrowCommand("off")')
    assert lua.eval("ns.Settings().arrow") is False
    lua.execute("ForeverWowCraftShowWay.scripts.OnClick(ForeverWowCraftShowWay)")
    assert lua.eval("ns.Settings().arrow") is not False and lua.eval("ForeverWowCraftArrowBox.checked") is not False
    assert lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].arrow') is not None
    lua.execute("listed = nil; ns.ShowShopping = function(e) listed = e end; ForeverWowCraftShowList.scripts.OnClick(ForeverWowCraftShowList)")
    assert lua.eval("listed") is not None or lua.eval("ForeverWowCraftWindow.tab") == "shopping"


def test_the_minimap_button_opens_the_window_turns_the_arrow_and_has_its_box():
    lua = _game()
    assert lua.eval("ForeverWowCraftMinimapButton") is not None and lua.eval("ForeverWowCraftMinimapButton.shown") is not False
    b = "ForeverWowCraftMinimapButton"
    # a click opens the window and closes it; a right-click turns the arrow off and on
    lua.execute(f'{b}.scripts.OnClick({b}, "LeftButton")')
    assert lua.eval("ForeverWowCraftWindow:IsShown()")
    lua.execute(f'{b}.scripts.OnClick({b}, "LeftButton")')
    assert not lua.eval("ForeverWowCraftWindow:IsShown()")
    said = int(lua.eval("#printed"))                                                 # quietly (1.9.0): nothing in chat
    lua.execute(f'{b}.scripts.OnClick({b}, "RightButton")')
    assert lua.eval("ns.Settings().arrow") is False and int(lua.eval("#printed")) == said
    # with its tooltip up, the right-click draws it again: it says the switch as it now is
    lua.execute("tiplines = {}; GameTooltip.SetOwner = function() end; GameTooltip.Show = function() end; "
                f"GameTooltip.IsOwned = function(_, f) return f == {b} end; "
                f"GameTooltip.AddLine = function(_, t) table.insert(tiplines, t) end; {b}.scripts.OnClick({b}, \"RightButton\")")
    assert lua.eval("ns.Settings().arrow") is not False and int(lua.eval("#printed")) == said
    tip = " ".join(lua.eval(f"tiplines[{i}]") for i in range(1, int(lua.eval("#tiplines")) + 1))
    assert "Right-click: turn the arrow off." in tip
    lua.execute("GameTooltip.IsOwned = nil")
    # the tooltip says both
    lua.execute("tiplines = {}; GameTooltip.SetOwner = function() end; GameTooltip.Show = function() end; "
                f"GameTooltip.AddLine = function(_, t) table.insert(tiplines, t) end; {b}.scripts.OnEnter({b})")
    tip = " ".join(lua.eval(f"tiplines[{i}]") for i in range(1, int(lua.eval("#tiplines")) + 1))
    assert "Click: open the window" in tip and "Right-click: turn the arrow off." in tip and "Drag it" in tip
    # dragged: the angle round the minimap is kept, and put back by the options page's reset
    lua.execute("Minimap.GetCenter = function() return 100, 100 end; Minimap.GetEffectiveScale = function() return 1 end; "
                f"GetCursorPosition = function() return 100, 200 end; {b}.scripts.OnDragStart({b}); {b}.scripts.OnUpdate({b}); {b}.scripts.OnDragStop({b})")
    assert lua.eval("ns.Settings().minimapAngle") == 90
    lua.execute("ns.ResetMinimapButton()")
    assert lua.eval("ns.Settings().minimapAngle") is None
    # its box on the options page, the 16th: unticked hides it, ticked shows it; Defaults puts it back on
    lua.execute("ns.options:refresh()")
    assert lua.eval("ns.options.boxes[16].label.text") == "A button on the minimap" and lua.eval("ns.options.boxes[16].get()") is True
    lua.execute("local x = ns.options.boxes[16]; x.GetChecked = function() return false end; x.scripts.OnClick(x)")
    assert lua.eval("FWCS_DB.__ui.minimap") is False and lua.eval(f"{b}.shown") is False
    lua.execute("ns.options:OnDefault()")
    assert lua.eval("FWCS_DB.__ui.minimap") is None and lua.eval(f"{b}.shown") is not False
    # the addon compartment: the .toc names the three functions, and they are there
    toc = (ADDON / "ForeverWowCraftScanner.toc").read_text(encoding="utf-8")
    for name in ("ForeverWowCraft_OnAddonCompartmentClick", "ForeverWowCraft_OnAddonCompartmentEnter", "ForeverWowCraft_OnAddonCompartmentLeave"):
        assert name in toc and lua.eval(f"type({name})") == "function"
    lua.execute('ForeverWowCraft_OnAddonCompartmentClick("ForeverWowCraftScanner", "LeftButton")')
    assert lua.eval("ForeverWowCraftWindow:IsShown()")


def test_the_goal_buttons_choose_between_the_profit_and_the_skill_up_route():
    doc = document()
    doc["plans"]["tailoring-trainer-skill"] = dict(doc["plans"]["tailoring-trainer"], variant="trainer-skill", sold=0, net=-3000, spent=3000)
    doc["variants"] = [["trainer", "Profit", "plans", "profit"], ["trainer-skill", "Skill-up", "plans", "skill"]]
    doc["focus"] = [["profit", "Profit"], ["skill", "Skill-up"]]
    lua = _game(doc)
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("")')
    # under Goal, a button a mode: the one in use lit, its one line under them; no Fishing only off cooking
    assert lua.eval("ForeverWowCraftGoalProfit.shown") and lua.eval("ForeverWowCraftGoalSkill.shown") and not lua.eval("ForeverWowCraftGoalFishing.shown")
    assert lua.eval("ForeverWowCraftGoalProfit.text") == "Profit" and lua.eval("ForeverWowCraftGoalSkill.text") == "Skill-up"
    assert lua.eval("ForeverWowCraftGoalProfit.on") and not lua.eval("ForeverWowCraftGoalSkill.on")
    assert lua.eval("ForeverWowCraftWindow.goalNote.text") == "What you make is sold at the auction house."
    assert lua.eval("ns.Settings().variant") == "trainer"
    # no button chooses the recipes any more: every route may buy them (2 Nov 2026)
    assert lua.eval("ForeverWowCraftVariant") is None
    # the click moves the arrow, the Make button and the shopping list at once (Craft.lua's pass, not its next tick)
    lua.execute("repointed = 0; ns.ReloadShopping = function() repointed = repointed + 1 end")
    lua.execute("ForeverWowCraftGoalSkill.scripts.OnClick(ForeverWowCraftGoalSkill)")
    assert lua.eval("ForeverWowCraftGoalSkill.on") and not lua.eval("ForeverWowCraftGoalProfit.on") and lua.eval("ns.Settings().variant") == "trainer-skill"
    assert lua.eval("repointed") == 1 and "cheapest per skill point" in lua.eval("ForeverWowCraftWindow.goalNote.text")
    lua.execute("ForeverWowCraftGoalSkill.scripts.OnClick(ForeverWowCraftGoalSkill)")             # the one in use again: nothing changes
    assert lua.eval("ns.Settings().variant") == "trainer-skill"
    lua.execute("ForeverWowCraftGoalProfit.scripts.OnClick(ForeverWowCraftGoalProfit)")
    assert lua.eval("ns.Settings().variant") == "trainer" and lua.eval("repointed") == 3
    lua.execute("ForeverWowCraftProfessionTailoring.scripts.OnClick(ForeverWowCraftProfessionTailoring)")
    assert lua.eval("repointed") == 4
    # a document from before there was a focus has the profit routes alone, and no choice for it
    lua = _game()
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("")')
    assert not lua.eval("ForeverWowCraftGoalProfit.shown") and not lua.eval("ForeverWowCraftWindow.goalLabel.shown") and "Tailoring 44 to 60" in lua.eval("AllText()")


def test_the_profession_panel_says_what_making_one_comes_to():
    doc = document()
    # a bolt sells for 90c if it does (the route counts it at 70c, 50 % likely, 50c at the vendor): +30c beside it;
    # a shirt from a document before the plain sale was carried costs 45c; the vest has no price
    doc["recipes"] = {"2963": [60, 70, 90, 0.5, 50], "2393": [85, 40], "2385": False}
    lua = _game(doc)
    # Blizzard_TradeSkillUI's list, loaded when the panel first opens: a row per recipe, headers between
    lua.execute('''
      TradeSkillFrame = { RecipeList = CreateFrame("Frame") }
      local list = TradeSkillFrame.RecipeList
      list.buttons = { CreateFrame("Button"), CreateFrame("Button"), CreateFrame("Button"), CreateFrame("Button"), CreateFrame("Button") }
      function list:RefreshDisplay()
        self.buttons[1].tradeSkillInfo = { type = "header", name = "Cloth" }
        self.buttons[2].tradeSkillInfo = { type = "recipe", recipeID = 2963 }
        self.buttons[3].tradeSkillInfo = { type = "recipe", recipeID = 2393 }
        self.buttons[4].tradeSkillInfo = { type = "recipe", recipeID = 2385 }
        self.buttons[5].tradeSkillInfo = { type = "recipe", recipeID = 99999 }
      end
      Fire("ADDON_LOADED", "Blizzard_TradeSkillUI")
      list:RefreshDisplay()
    ''')
    text = lambda i: lua.eval(f"TradeSkillFrame.RecipeList.buttons[{i}].fwcText.text")  # noqa: E731
    assert [text(i) for i in (1, 2, 3, 4, 5)] == ["", "|cff40ff40+30c|r", "|cffff6060-45c|r", "|cff808080?|r", ""]
    # Blizzard_Professions, Forever's: a scroll box that makes a row for each element in view, the
    # recipe in a tree node's data; drawn again as a whole after a scroll or a filter
    lua.execute('''
      ScrollBoxListViewMixin = { Event = { OnInitializedFrame = "OnInitializedFrame" } }
      ScrollBoxListMixin = { Event = { OnUpdate = "OnUpdate" } }
      local box, view = CreateFrame("Frame"), { callbacks = {} }
      function view:RegisterCallback(event, fn, owner) self.callbacks[event] = fn end
      box.callbacks = {}
      function box:GetView() return view end
      function box:RegisterCallback(event, fn, owner) self.callbacks[event] = fn end
      local function Node(data) return { GetData = function() return data end } end
      box.frames = { { CreateFrame("Button"), Node({ categoryInfo = { name = "Explosives" } }) },
                     { CreateFrame("Button"), Node({ recipeInfo = { recipeID = 2963, name = "Bolt" } }) },
                     { CreateFrame("Button"), { recipeInfo = { recipeID = 2393 } } } }
      function box:ForEachFrame(fn) for _, f in ipairs(self.frames) do fn(f[1], f[2]) end end
      ProfessionsFrame = { CraftingPage = { RecipeList = { ScrollBox = box } } }
      Fire("ADDON_LOADED", "Blizzard_Professions")
      -- a row made for a recipe that scrolled into view
      local row = CreateFrame("Button")
      view.callbacks.OnInitializedFrame(nil, row, Node({ recipeInfo = { recipeID = 2385 } }))
      made = row
    ''')
    assert [lua.eval(f"ProfessionsFrame.CraftingPage.RecipeList.ScrollBox.frames[{i}][1].fwcText.text") for i in (1, 2, 3)] == ["", "|cff40ff40+30c|r", "|cffff6060-45c|r"]
    assert lua.eval("made.fwcText.text") == "|cff808080?|r"
    # the number has a mouse of its own: pointing at it brings the tooltip for the row, once, and leaving lets it go
    lua.execute("made.fwcHit.scripts.OnEnter(); made.fwcHit.scripts.OnEnter()")
    assert lua.eval("rawget(GameTooltip, 'fwcFor') == made")
    lua.execute("made.fwcHit.scripts.OnLeave()")
    assert lua.eval("rawget(GameTooltip, 'fwcFor') == nil")
    lua.execute('ProfessionsFrame.CraftingPage.RecipeList.ScrollBox.frames[2][2] = { recipeInfo = { recipeID = 2393 } }; '
                'ProfessionsFrame.CraftingPage.RecipeList.ScrollBox.callbacks.OnUpdate()')     # the row now shows another recipe
    assert lua.eval("ProfessionsFrame.CraftingPage.RecipeList.ScrollBox.frames[2][1].fwcText.text") == "|cffff6060-45c|r"
    # the older panel: fixed rows, an index into the list, the spell in the recipe link
    lua.execute('''
      TRADE_SKILLS_DISPLAYED = 3
      TradeSkillSkill1, TradeSkillSkill2, TradeSkillSkill3 = CreateFrame("Button"), CreateFrame("Button"), CreateFrame("Button")
      local rows = { { "Cloth", "header" }, { "Bolt of Linen Cloth", "trivial" }, { "White Linen Shirt", "easy" } }
      function GetTradeSkillInfo(i) return rows[i][1], rows[i][2] end
      function GetTradeSkillRecipeLink(i) return ({ nil, "|cffffd000|Henchant:2963|h[Bolt of Linen Cloth]|h|r", "|cffffd000|Henchant:2393|h[White Linen Shirt]|h|r" })[i] end
      function TradeSkillFrame_Update() end
      Fire("TRADE_SKILL_SHOW")
    ''')
    assert [lua.eval(f"TradeSkillSkill{i}.fwcText.text") for i in (1, 2, 3)] == ["", "|cff40ff40+30c|r", "|cffff6060-45c|r"]
    lua.execute("TradeSkillFrame_Update()")                                   # the game's own redraw paints again
    assert lua.eval("TradeSkillSkill2.fwcText.text") == "|cff40ff40+30c|r"
    # a document without the recipes (from before) shows nothing
    lua = _game()
    lua.execute('TradeSkillFrame = { RecipeList = CreateFrame("Frame") }; TradeSkillFrame.RecipeList.buttons = { CreateFrame("Button") }; '
                'function TradeSkillFrame.RecipeList:RefreshDisplay() self.buttons[1].tradeSkillInfo = { type = "recipe", recipeID = 2963 } end; '
                'Fire("ADDON_LOADED", "Blizzard_TradeSkillUI"); TradeSkillFrame.RecipeList:RefreshDisplay()')
    assert lua.eval("TradeSkillFrame.RecipeList.buttons[1].fwcText.text") == ""


def test_a_character_of_a_house_without_routes_is_told_what_to_do():
    lua = _game(document(house="elsewhere--alliance", realm="Elsewhere", faction="Alliance"))
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("plan")')
    text = re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    assert "Three steps to your first route" in text and "Now \u00b7 Reload to get this character's routes" in text
    assert "The helper sees a new character at its" in text and "first reload and fetches the routes" in text
    # the way on is a button: a secure one that runs /reload (the game lets no addon call ReloadUI)
    assert lua.eval("ForeverWowCraftWindowReload.shown") is True and lua.eval('ForeverWowCraftWindowReload.attributes.macrotext') == "/reload"
    # a realm no house lists is of its house by its name (the helper fetched the region's houses before it saw the character)
    lua.execute('''
      local h = FWCS_PLANS["elsewhere--alliance"]
      h.realm, h.realms, h.faction = "US RP PvP", {}, UnitFactionGroup("player")       -- the character's faction: a house of the other is never its own
      local was = GetRealmName
      GetRealmName = function() return "CAMWOW AU3 Realm 7 RP PvP" end
      ruled = ns.inv.House()
      GetRealmName = function() return "CAMWOW EU3 Realm 7 RP PvP" end
      other = ns.inv.House()
      GetRealmName = was
    ''')
    assert lua.eval("ruled ~= nil and ruled.realm") == "US RP PvP" and lua.eval("other") is None
    assert "helper is not installed" not in text and "helper last ran" not in text        # Plans.lua was just written
    # the helper has not run for days: one grey line, nothing else
    lua.execute("FWCS_PLANS_WRITTEN = time() - 3 * 86400; Fire('BAG_UPDATE_DELAYED'); RunTimers()")
    plain = re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    assert "The helper last ran 3 days ago: start it (the icon by the clock)" in plain
    # never written at all: the helper is not installed
    lua.execute("FWCS_PLANS_WRITTEN = nil; Fire('BAG_UPDATE_DELAYED'); RunTimers()")
    plain = re.sub(r"\|c[0-9a-f]{8}|\|r", "", lua.eval("AllText()"))
    assert "The helper is not installed on this PC: foreverwowcraft.com/helper" in plain and "stays on this PC" in plain


def test_the_scanner_in_the_background():
    """The button on the auction house frame, and the options page, against the stub."""
    lua = _game()
    assert lua.eval("ns.scanner.BarHidden()") and lua.eval("ns.scanner.AutoScanEnabled()") and not lua.eval("ns.scanner.ReadyAlertEnabled()")
    lua.execute("FWCS_DEV = true")                                  # what a helper before 1.5.6 wrote from a checkout: no longer shows the bar
    assert lua.eval("ns.scanner.BarHidden()") and lua.eval("ns.scanner.AutoScanEnabled()")
    lua.execute("FWCS_DEV = nil; FWCS_DB.__ui.hidden = false")      # the switch is the only way to the bar
    assert not lua.eval("ns.scanner.BarHidden()") and not lua.eval("ns.scanner.AutoScanEnabled()")
    lua.execute("FWCS_DB.__ui.hidden = nil")
    # the options page registered the old way (the stub has no Settings API)
    assert lua.eval("ns.options.name") == "ForeverWowCraft" and lua.eval("#ns.options.boxes") == 16
    assert lua.eval("registered_panel == ns.options")
    # every setting is on the page: the switches, by their getters and setters
    lua.execute("ns.options:refresh()")
    labels = [lua.eval(f"ns.options.boxes[{i}].label.text") for i in range(1, 17)]
    assert labels[3] == "The telemetry panel under the bar" and labels[5] == "The arrow to what the Make button needs"
    assert labels[6] == "The arrow stays when the profession window closes" and labels[7] == "A backing behind the arrow"
    assert labels[9] == "Count other characters' bags and banks" and labels[10] == "Routes for my level"
    assert labels[11] == "Use what I already have first" and labels[12] == "A reminder to reload" and labels[13] == "Cooking: Fishing only"
    assert labels[14] == "Show the last known auction price on item tooltips" and labels[15] == "A button on the minimap"
    # the shipped defaults, top to bottom, are the page of 7 Nov 2026: auto scan, save sound, (bar off), (telemetry off),
    # (ready sound off), arrow, arrow kept, the arrow's backing (1.9.0), shopping list, other characters, routes for my level (8 Nov),
    # what I have first (10 Nov), reminder, (fishing only off), the price on item tooltips (15 Nov), the minimap button (1.9.0)
    lua.execute("FWCS_DB.__ui = {}; ns.options:refresh()")
    assert [lua.eval(f"ns.options.boxes[{i}].get()") for i in range(1, 17)] == [True, True, False, False, False, True, True, True, True, True, True, True, True, False, True, True]
    # the Settings window's own hooks: OnRefresh reads the boxes again (OnShow never fired for a frame made at load,
    # and every box showed unticked after an update, 7 Nov 2026); OnDefault puts the shipped defaults back
    lua.execute("FWCS_DB.__ui = { auto = false, alts = false, log = true, remind = false, levelRoutes = false, haveFirst = false }; ns.options:OnRefresh()")
    assert [lua.eval(f"ns.options.boxes[{i}].get()") for i in (1, 4, 10, 11, 12, 13)] == [False, True, False, False, False, False]
    lua.execute("ns.options:OnDefault()")
    assert [lua.eval(f"ns.options.boxes[{i}].get()") for i in range(1, 17)] == [True, True, False, False, False, True, True, True, True, True, True, True, True, False, True, True]
    assert lua.eval("FWCS_DB.__ui.haveFirst") is None
    # "Use what I already have first": the box and /fwcs have are one switch
    lua.execute("local b = ns.options.boxes[12]; b.GetChecked = function() return false end; b.scripts.OnClick(b)")
    assert lua.eval("FWCS_DB.__ui.haveFirst") is False
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("have on")')
    assert lua.eval("FWCS_DB.__ui.haveFirst") is None and lua.eval("ns.options.boxes[12].get()") is True
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("have")')
    assert lua.eval("FWCS_DB.__ui.haveFirst") is False
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("have")')
    assert lua.eval("FWCS_DB.__ui.haveFirst") is None
    assert lua.eval("FWCS_DB.__ui.auto") is None and lua.eval("FWCS_DB.__ui.alts") is None
    lua.execute("local b = ns.options.boxes[10]; b.GetChecked = function() return true end; b.scripts.OnClick(b)")
    assert lua.eval("FWCS_DB.__ui.alts") is True
    lua.execute("local b = ns.options.boxes[6]; b.GetChecked = function() return false end; b.scripts.OnClick(b)")
    assert lua.eval("FWCS_DB.__ui.arrow") is False
    lua.execute("local b = ns.options.boxes[6]; b.GetChecked = function() return true end; b.scripts.OnClick(b); FWCS_DB.__ui.alts = nil")
    assert lua.eval("FWCS_DB.__ui.arrow") is None
    # which auction house the prices are kept as: four buttons, the one in force marked
    lua.execute("ns.options:refresh()")
    assert lua.eval("ForeverWowCraftOptionsHouseWhereyoustand.text") == "|cff40ff40[x]|r Where you stand"
    lua.execute("ForeverWowCraftOptionsHouseHorde.scripts.OnClick(ForeverWowCraftOptionsHouseHorde)")
    assert lua.eval("FWCS_DB.__ui.house") == "Horde" and lua.eval("ForeverWowCraftOptionsHouseHorde.text") == "|cff40ff40[x]|r Horde"
    assert lua.eval("ForeverWowCraftOptionsHouseWhereyoustand.text") == "Where you stand"
    lua.execute("ForeverWowCraftOptionsHouseWhereyoustand.scripts.OnClick(ForeverWowCraftOptionsHouseWhereyoustand)")
    assert lua.eval("FWCS_DB.__ui.house") is None
    # the dragged things back where they started
    lua.execute("FWCS_DB.__ui.pos = { 'TOP', 'TOP', 10, -10 }; FWCS_DB.__ui.winPos = { 'TOP', 'TOP', 1, 1 }; FWCS_DB.__ui.arrowPos = { 'TOP', 'TOP', 2, 2 }; "
                "ForeverWowCraftOptionsReset.scripts.OnClick(ForeverWowCraftOptionsReset)")
    assert lua.eval("FWCS_DB.__ui.pos") is None and lua.eval("FWCS_DB.__ui.winPos") is None and lua.eval("FWCS_DB.__ui.arrowPos") is None
    # the auction house opens: the button appears, dim while the snapshot is on its cooldown, lit once there is something to save
    lua.execute('AuctionHouseFrame = CreateFrame("Frame"); FWCS_DB.__ui.lastFull = time() - 60; Fire("AUCTION_HOUSE_SHOW")')
    assert lua.eval("ForeverWowCraftAHButton.text").startswith("|cff808080Prices in ")
    lua.execute("FWCS_DB.__ui.lastFull = nil; ns.scanner.Refresh()")
    assert lua.eval("ForeverWowCraftAHButton.text") == "Scan Prices"


# ---- the Make button (Craft.lua) -------------------------------------------------------------
def _next(lua, skill, have):
    """ns.NextCraft of the document's tailoring route, as Python values."""
    lua.globals().have = lua.table_from(have)
    out = lua.eval(f'ns.NextCraft(FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"], {skill}, have)')
    if out is None:
        return None
    rows = lambda t: [list(r.values()) for r in t.values()]  # noqa: E731
    return {"spell": out.spell, "crafts": out.crafts, "from": out["from"], "to": out.to,
            "buy": rows(out.buy), "make": [r[:4] for r in rows(out.make)]}


def test_the_next_thing_to_make_is_the_first_step_left_at_the_skill():
    lua = _game()
    # from 1 with nothing: the bolts, all 40 of them, and the cloth to buy
    assert _next(lua, 1, {}) == {"spell": 2963, "crafts": 40, "from": 1, "to": 41, "buy": [[CLOTH, 80]], "make": []}
    assert _next(lua, 1, {CLOTH: 80})["buy"] == []
    # at 45, into the shirts: 6 crafts, the bolts made on the way (the route says how), their cloth bought
    out = _next(lua, 45, {THREAD: 6, DYE: 6})
    assert out["spell"] == 2393 and out["crafts"] == 6 and out["from"] == 45 and out["to"] == 51
    assert out["make"] == [[BOLT, 6, 6, 2963]] and out["buy"] == [[CLOTH, 12]]
    # with the bolts in the bags nothing is made on the way
    out = _next(lua, 45, {THREAD: 6, DYE: 6, BOLT: 6})
    assert out["make"] == [] and out["buy"] == []
    # the vests: 3 bolts a craft, made from the cloth in the bags
    out = _next(lua, 51, {CLOTH: 72, THREAD: 12})
    assert out["spell"] == 2385 and out["crafts"] == 12 and out["make"] == [[BOLT, 36, 36, 2963]] and out["buy"] == []
    # done
    assert _next(lua, 60, {}) is None


def test_the_make_button_crafts_the_route_a_step_at_a_time():
    lua = _game()
    # Blizzard_Professions, with the client's crafting: what it is asked to craft is recorded
    lua.execute('''
      crafted, stopped, learned, reqs = {}, 0, { [2963] = true, [2393] = true, [2385] = true }, {}
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 197, professionName = "Tailoring", skillLevel = skill } end,
        GetRecipeInfo = function(id) return { recipeID = id, learned = learned[id] or false } end,
        GetRecipeRequirements = function(id) return reqs[id] or {} end,
        CraftRecipe = function(id, n) table.insert(crafted, { id, n }) end,
        StopRecipeRepeat = function() stopped = stopped + 1 end,
      }
      cancelled = 0
      function SpellStopCasting() cancelled = cancelled + 1 end
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button"), CreateButton = CreateFrame("Button") } }
      Fire("ADDON_LOADED", "Blizzard_Professions")
      Fire("TRADE_SKILL_SHOW")
    ''')
    text = lambda: lua.eval("ForeverWowCraftMake.verdict.text")  # noqa: E731
    mode = lambda: lua.eval("ForeverWowCraftMake.mode")  # noqa: E731
    click = lambda: lua.execute("ForeverWowCraftMake.scripts.OnClick(ForeverWowCraftMake)")  # noqa: E731
    crafted = lambda: [list(r.values()) for r in lua.eval("crafted").values()]  # noqa: E731
    # at the apprentice cap no craft gives a point: the next rank, from the trainer, comes first
    lua.execute('skill = 51; C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionID = 197, professionName = "Tailoring", skillLevel = skill, maxSkillLevel = 51 } end; Fire("TRADE_SKILL_LIST_UPDATE")')
    lines = list(lua.eval("ForeverWowCraftMake.verdict.tip").values())
    assert text() == "Train the next rank of Tailoring first" and "no craft gives a point" in lines[-2]
    assert "trainer" in lines[-1] and lua.eval("ForeverWowCraftMake.verdict.place[5]") == 52     # the seed's, or none seen
    # from 25 below the cap the rank is a note under the arrow, the craft path going on; from
    # one below the cap it comes first
    lua.execute('skill = 44; C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionID = 197, professionName = "Tailoring", skillLevel = skill, maxSkillLevel = 55 } end; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text().startswith("Buy") and lua.eval("ForeverWowCraftMake.verdict.aside.text") == "Train the next rank of Tailoring"
    assert lua.eval("ForeverWowCraftArrow.words").endswith("> Train the next rank of Tailoring|r")           # folded
    lua.execute('ForeverWowCraftArrow.scripts.OnMouseUp(ForeverWowCraftArrow, "LeftButton")')
    assert "v Train the next rank of Tailoring: " in lua.eval("ForeverWowCraftArrow.words") and "(from skill 30; the cap is 55)" in lua.eval("ForeverWowCraftArrow.words")
    lua.execute('ForeverWowCraftArrow.scripts.OnMouseUp(ForeverWowCraftArrow, "LeftButton")')
    lua.execute('skill = 54; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Train the next rank of Tailoring first" and "the next point reaches the cap" in list(lua.eval("ForeverWowCraftMake.verdict.tip").values())[-2]
    lua.execute('skill = 44')
    lua.execute('C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionID = 197, professionName = "Tailoring", skillLevel = skill, maxSkillLevel = 75 } end; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text().startswith("Buy")                                                            # 44 is more than 25 below 75
    lua.execute('C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionID = 197, professionName = "Tailoring", skillLevel = skill, maxSkillLevel = 150 } end; skill = 44; Fire("SKILL_LINES_CHANGED")')
    # at skill 44, the shirts: the bags hold nothing, so the first thing is to buy: the cloth at
    # the house, the thread and the dye from a vendor; the click opens the list
    assert text() == "Buy from a vendor (2) and the auction house (1)" and mode() == "Buy" and lua.eval("ForeverWowCraftMake.glow.shown") is True
    tip = [re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", line) for line in lua.eval("ForeverWowCraftMake.verdict.tip").values()]
    assert "  14 Linen Cloth (have 0), about 4s 20c, at the auction house" in tip and "  7 Coarse Thread (have 0), about 70c, from a vendor" in tip
    said = len(lua.eval("printed"))
    click()                                            # the click: the list, and nothing in chat (the card has the words, 1.9.0)
    assert crafted() == [] and lua.eval("ForeverWowCraftShop.shown") is True and len(lua.eval("printed")) == said
    assert lua.eval("ForeverWowCraftMake.word.text") == "BUY" and lua.eval("ForeverWowCraftMake.line.text") == "from a vendor (2) and the auction house (1)"
    assert lua.eval("ForeverWowCraftShop.title.text") == "White Linen Shirt, skill 44 to 51"
    assert [lua.eval(f"ForeverWowCraftShop.rows[{i}].name.text") for i in (1, 2, 3)] == ["Linen Cloth", "Coarse Thread", "Bleach"]
    assert lua.eval("ForeverWowCraftShop.rows[1].need.text") == "need 14, have 0" and lua.eval("ForeverWowCraftShop.rows[1].from.text") == " \u00b7 auction house"
    # a vendor's item away from a vendor: greyed, "At vendor" on a button that takes no click, about what it costs (1.9.0)
    assert lua.eval("ForeverWowCraftShop.rows[2].buy.text") == "At vendor" and lua.eval("ForeverWowCraftShop.rows[2].buy.enabled") is False
    assert lua.eval("ForeverWowCraftShop.rows[2].from.text") == " \u00b7 vendor" and re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", lua.eval("ForeverWowCraftShop.rows[2].status.text")) == "about 70c"
    assert lua.eval("ForeverWowCraftShop.sub.text").startswith("about ")                     # the total, in the title bar
    # the /fwc window's "only as far as the gold goes", 2s typed: the step is cut where the gold ends (two points, 1s 90c), and the
    # Make button, its tip and the shopping list ask for that much and no more
    lua.execute('ns.inv.Char().budget = { on = true, copper = 200 }; Fire("BAG_UPDATE_DELAYED"); RunTimers()')
    tip = [re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", line) for line in lua.eval("ForeverWowCraftMake.verdict.tip").values()]
    assert "Only as far as the gold goes (the box in the /fwc window): this step is cut at skill 46." in tip
    assert "  4 Linen Cloth (have 0), about 1s 20c, at the auction house" in tip and "  2 Coarse Thread (have 0), about 20c, from a vendor" in tip
    assert lua.eval("ForeverWowCraftMake.verdict.shopping.title") == "White Linen Shirt, skill 44 to 46 (as far as the gold goes)"
    assert lua.eval("ForeverWowCraftShop.rows[1].need.text") == "need 4, have 0" and lua.eval("ForeverWowCraftShop.title.text").endswith("(as far as the gold goes)")
    lua.execute('ns.inv.Char().budget = {}; Fire("BAG_UPDATE_DELAYED"); RunTimers()')
    assert lua.eval("ForeverWowCraftShop.rows[1].need.text") == "need 14, have 0"
    lua.execute("ForeverWowCraftShop:Hide()")
    # the purse short of what the step buys (6s 65c): the words say by how much and the two ways
    # out, the cloth farmed instead of bought, not the vendor's thread and dye; no arrow to a
    # seller, the click still lists; red. The gold back, the verdict is the buy again
    lua.execute('money = 400; Fire("PLAYER_MONEY")')
    strip = lambda s: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", s)  # noqa: E731
    assert strip(text()) == "Short 2s 65c: farm gold or farm 14 Linen Cloth" and mode() == "Short"
    tip = [strip(line) for line in lua.eval("ForeverWowCraftMake.verdict.tip").values()]
    assert "Gold in the bags: 4s 00c; this needs about 6s 65c." in tip and "Farm the gold, or farm 14 Linen Cloth instead of buying (the rest takes gold)." in tip
    assert tip[-1] == "Click: the shopping list." and lua.eval("ForeverWowCraftMake.verdict.place") is None
    assert lua.eval("ForeverWowCraftMake.verdict.short") == 265 and strip(lua.eval("ForeverWowCraftArrow.words")).endswith("Short 2s 65c: farm gold or farm 14 Linen Cloth")
    click()
    assert lua.eval("ForeverWowCraftShop.shown") is True and lua.eval("ForeverWowCraftMake.word.text") == "SHORT"
    assert strip(lua.eval("ForeverWowCraftMake.line.text")) == "2s 65c: farm gold or farm 14 Linen Cloth" and lua.eval("ForeverWowCraftMake.sub.text") == "Click: the shopping list."
    lua.execute('ForeverWowCraftShop:Hide(); money = 1000000; Fire("PLAYER_MONEY")')
    assert text() == "Buy from a vendor (2) and the auction house (1)" and mode() == "Buy"
    # with some bolts already, the bolts still short of the step's 7 come first (5 more), not
    # the shirt the bags could make one of: branches before the root
    lua.execute('bags[0] = { { 2589, 14 }, { 2996, 2 }, { 2320, 7 }, { 2324, 7 } }; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Make 5 Bolt of Linen Cloth"
    # with the cloth, thread and dye in the bags: the bolts first, on the way
    lua.execute('bags[0] = { { 2589, 14 }, { 2320, 7 }, { 2324, 7 } }; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Make 7 Bolt of Linen Cloth"
    click()
    assert crafted() == [[2963, 7]]
    # the bolts made: the shirts themselves, up to the step's end
    lua.execute('bags[0] = { { 2996, 7 }, { 2320, 7 }, { 2324, 7 } }; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Make 7 White Linen Shirt"
    click()
    assert crafted() == [[2963, 7], [2393, 7]]
    # a skill point short of the step's end: the crafting goes on; at the end it is stopped
    lua.execute('skill = 50; Fire("SKILL_LINES_CHANGED")')
    assert lua.eval("stopped") == 0
    lua.execute('skill = 51; Fire("SKILL_LINES_CHANGED")')
    assert lua.eval("stopped") == 1 and lua.eval("cancelled") == 0                    # the cast under way is the player's to cancel
    assert lua.eval("ForeverWowCraftMake.sub.text") == "Stopped at skill 51, the step's end. Click for what comes next."
    assert "press Escape" not in lua.eval("printed[#printed]")                         # said on the card and in its tooltip, not in chat (1.9.0)
    lua.execute("tipped = {}; GameTooltip.AddLine = function(_, t) table.insert(tipped, t) end; ForeverWowCraftMake.scripts.OnEnter()")
    assert "press Escape" in lua.eval("tipped[2]")
    # the next step, the vests, with the bags holding what they take: a recipe not known, then a place
    lua.execute('learned[2385] = false; bags[0] = { { 2996, 36 }, { 2320, 12 } }; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Learn Brown Linen Vest first"
    lua.execute('learned[2385] = true; reqs[2385] = { { name = "Anvil", met = false }, { name = "Thread", met = true } }; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Needs Anvil"
    click()
    assert len(crafted()) == 2
    # at the anvil, with reagents for only 5 of the 12: 5 are asked for
    lua.execute('reqs[2385] = {}; bags[0] = { { 2996, 15 }, { 2320, 12 } }; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Make 5 Brown Linen Vest"
    click()
    assert crafted()[-1] == [2385, 5]
    # done
    lua.execute('skill = 60; Fire("SKILL_LINES_CHANGED")')
    assert text() == "Route done at skill 60"
    # a panel showing a profession the site has no route for
    lua.execute('C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionID = 164, skillLevel = 1 } end; Fire("TRADE_SKILL_SHOW")')
    assert text() == "No route for this profession"
    # cooking at the Expert cap: no trainer teaches it, the Expert Cookbook does (a player at 150 first aid was told no trainer
    # was known, 8 Nov 2026): the words name the book, the arrow leads to a seller the seed knows; at the Artisan cap, the quest
    lua.execute('''
      local cook = FWCS_PLANS["stonespine--horde"].plans["cooking-trainer"]
      cook.target, cook.steps[1].to, cook.steps[1].crafts, cook.steps[1].per = 300, 300, 299, {}
      for i = 1, 299 do cook.steps[1].per[i] = 1 end                  -- one recipe to 300, for the caps on the way
      GetNumSkillLines = function() return 3 end                      -- the character cooks too
      GetSkillLineInfo = function(i) if i == 1 then return "Professions", true elseif i == 2 then return "Tailoring", false, false, skill end return "Cooking", false, false, 150, 0, 0, 150 end
      C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionID = 185, professionName = "Cooking", skillLevel = 150, maxSkillLevel = 150 } end
      Fire("TRADE_SKILL_SHOW")
    ''')
    tips = lambda: list(lua.eval("ForeverWowCraftMake.verdict.tip").values())  # noqa: E731
    assert text() == "Buy Expert Cookbook first" and lua.eval("ForeverWowCraftMake.mode") == "Buy"
    assert any("No trainer teaches Expert Cooking: it is the book Expert Cookbook, sold by Shandrina" in line for line in tips())
    assert lua.eval("ForeverWowCraftMake.verdict.place[1]") == "vendor" and lua.eval("ForeverWowCraftMake.verdict.place[3]") == 16072
    assert lua.eval("ForeverWowCraftMake.verdict.target.name") in ("Shandrina", "Wulan")
    lua.execute('C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionID = 185, professionName = "Cooking", skillLevel = 224, maxSkillLevel = 225 } end; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Learn Artisan Cooking by the quest Clamlette Surprise first" and lua.eval("ForeverWowCraftMake.mode") == "Learn"
    assert lua.eval("ForeverWowCraftMake.verdict.place[1]") == "quest" and lua.eval("ForeverWowCraftMake.verdict.target.name") == "Dirge Quikcleave"
    assert any("the quest Clamlette Surprise gives it, from Dirge Quikcleave in Gadgetzan" in line for line in tips())
    # below the quest's character level the words say so, and no "first": a player was sent to a quest they could not take yet
    lua.execute('UnitLevel = function() return 30 end; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "At level 35, learn Artisan Cooking by the quest Clamlette Surprise"
    assert any("You are level 30: the quest is offered from level 35." in line for line in tips())
    assert lua.eval("ForeverWowCraftMake.verdict.target.name") == "Dirge Quikcleave"
    lua.execute('UnitLevel = function() return 35 end; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Learn Artisan Cooking by the quest Clamlette Surprise first"
    lua.execute('UnitLevel = nil')


# ---- places and the arrow (Places.lua) --------------------------------------------------------
PLACES_GAME = '''
  map, px, py, facing = 1453, 0.50, 0.50, 0       -- Stormwind; facing north
  C_Map = {
    GetBestMapForUnit = function() return map end,
    GetPlayerMapPosition = function(m) return { x = px, y = py } end,
    GetMapWorldSize = function(m) return 1000, 1000 end,
    GetMapInfo = function(m) return { name = m == 1453 and "Stormwind City" or "Elwynn Forest" } end,
  }
  function GetPlayerFacing() return facing end
  services, skillreq = {}, {}
  function GetNumTrainerServices() return #services end
  function GetTrainerServiceInfo(i) return services[i], "available" end
  function GetTrainerServiceSkillReq(i) return skillreq[i] end
  wares = {}
  function GetMerchantNumItems() return #wares end
  function GetMerchantItemLink(i) return "|cffffffff|Hitem:" .. wares[i] .. "::::::::1:::::::|h[x]|h|r" end
  seedplaces, FWCS_SEED.places = FWCS_SEED.places, {}      -- the seed's Stormwind put aside: these tests meet things
'''


def test_the_seed_knows_the_vanilla_world():
    lua = _game()
    lua.execute(PLACES_GAME + "FWCS_SEED.places = seedplaces; px, py = 0.52, 0.83")
    # the character is Horde (the stub's): Stormwind's trainer is not for it; an Alliance one has it
    assert lua.eval('(ns.NearestPlace("trainer", "tailoring", nil, 200))') is None or lua.eval('(ns.NearestPlace("trainer", "tailoring", nil, 200))').name != "Georgio Bolero"
    lua.execute('UnitFactionGroup = function() return "Alliance" end')
    # by Stormwind's tailoring shop: its artisan trainer, a few yards off, with the seed's map size
    p, d, here = lua.eval('ns.NearestPlace("trainer", "tailoring", nil, 200)')
    assert p.name == "Georgio Bolero" and p.seed is True and d < 20 and here is True
    # the trainer of the rank asked for, not the nearest that teaches further: Forever's trainers teach their own band
    # (a tailor of 120 sent to the artisan's found nothing, 8 Nov 2026): 120 is Sellandus's, 60 Lawrence Schneider's, 160 Georgio's
    assert [lua.eval(f'(ns.NearestPlace("trainer", "tailoring", nil, {n}))').name for n in (60, 120, 160)] == ["Lawrence Schneider", "Sellandus", "Georgio Bolero"]
    # a trainer that teaches further than any in the city is sought elsewhere
    found = lua.eval('ns.NearestPlace("trainer", "tailoring", nil, 290)')
    assert found is None or found[0].name != "Georgio Bolero"
    # from Westfall, where no first-aid trainer is, the one that teaches Journeyman (to 76) is
    # Goldshire's, the nearest through the world, not the first fitting row of the seed (Brill's,
    # labelled Western Plaguelands by its rectangle: 6 Nov 2026); yards are said, not pointed
    lua.execute("map, px, py = 1436, 0.56, 0.47")
    p, d, here = lua.eval('ns.NearestPlace("trainer", "first-aid", nil, 76)')
    assert p.name == "Michelle Belle" and here is False and 1000 < d < 2500
    assert lua.eval("ns.Far(1436, 0.56, 0.47, 1453, 0.53, 0.45)") > lua.eval("ns.Far(1436, 0.56, 0.47, 1429, 0.43, 0.66)")   # Stormwind is further
    assert lua.eval("ns.Far(1436, 0.56, 0.47, 1454, 0.5, 0.5)") is None                   # Orgrimmar: another continent
    lua.execute("map, px, py = 1453, 0.52, 0.83")
    # an anvil, and the auction house
    assert lua.eval('(ns.NearestPlace("station", "Anvil"))').what == "Anvil"
    assert lua.eval('(ns.NearestPlace("auction"))').name.startswith("Auctioneer")
    lua.execute("ns.PlacesCommand()")
    assert "and 2256 that the addon came with" in lua.eval("printed[#printed - 1]")
    assert lua.eval("printed[#printed]").endswith("kept for the helper: 0 merchant window(s), 0 wares; 0 trainer window(s), 0 services; 0 recipe scroll(s) with the level each asks for.")


def test_the_arrow_points_across_maps_on_one_continent():
    """From Sentinel Hill to Goldshire's trainer: the arrow turns north-east, the words say the
    map and about how far; to Orgrimmar, the other continent, the words alone."""
    lua = _game()
    lua.execute(PLACES_GAME + "FWCS_SEED.places = seedplaces; map, px, py = 1436, 0.56, 0.47")
    lua.execute('ns.SetArrow({ map = 1429, x = 0.43, y = 0.66, kind = "trainer" }, "First Aid trainer: Michelle Belle", false, "Learn Journeyman First Aid", "First Aid")')
    lua.execute("ForeverWowCraftArrow.tex.SetRotation = function(t, r) t.rotation = r end; ForeverWowCraftArrow.scripts.OnUpdate(ForeverWowCraftArrow, 1)")
    arrow = lua.eval("ForeverWowCraftArrow")
    assert arrow.tex.shown is True and arrow.words.startswith("First Aid\nTrainer: Michelle Belle\nin Elwynn Forest, about ")
    yards = int(re.search(r"about (\d+) yd", arrow.words).group(1))
    assert 1000 < yards < 2500
    import math
    assert -math.pi / 2 < lua.eval("ForeverWowCraftArrow.tex.rotation") < 0          # facing north, Goldshire is to the north-east: a turn right
    lua.execute('ns.SetArrow({ map = 1454, x = 0.5, y = 0.5, kind = "trainer" }, "First Aid trainer: Arnok", false, nil, "First Aid"); ForeverWowCraftArrow.scripts.OnUpdate(ForeverWowCraftArrow, 1)')
    assert lua.eval("ForeverWowCraftArrow.tex.shown") is False and lua.eval("ForeverWowCraftArrow.words").endswith("in Elwynn Forest")     # the stub names every other map so


def test_the_bearing_turns_an_arrow_that_points_up():
    lua = _game()
    import math
    b = lambda *a: lua.eval("ns.Bearing(%s)" % ", ".join(str(x) for x in a))  # noqa: E731
    # a target due east, facing north: the arrow turns right a quarter (SetRotation turns left for positive)
    assert abs(b(0.5, 0.5, 0.6, 0.5, 0) + math.pi / 2) < 1e-9
    # facing east (a quarter turn left three times): the target is ahead
    assert abs(b(0.5, 0.5, 0.6, 0.5, 3 * math.pi / 2) + 2 * math.pi) < 1e-9
    # due north (y grows south), facing north: ahead
    assert abs(b(0.5, 0.5, 0.5, 0.4, 0)) < 1e-9


def test_places_are_noted_as_the_character_meets_them():
    lua = _game()
    lua.execute(PLACES_GAME)
    # a tailoring trainer: the services ask for Tailoring, and a route's recipe is among them
    lua.execute('services = { "Journeyman Tailor", "White Linen Shirt", "Brown Linen Vest" }; skillreq = { "Tailoring", "Tailoring", "Tailoring" }; Fire("TRAINER_SHOW")')
    places = lambda: [dict(p) for p in lua.eval("FWCS_DB.__places").values()]  # noqa: E731
    assert len(places()) == 1 and places()[0]["kind"] == "trainer" and places()[0]["what"] == "tailoring" and places()[0]["map"] == 1453
    assert list(places()[0]["teaches"].values()) == ["White Linen Shirt", "Brown Linen Vest"]
    # seen again a few yards on: the same place
    lua.execute('px = 0.51; Fire("TRAINER_SHOW")')
    assert len(places()) == 1
    # a vendor selling thread (a route's item) and a sword (not): the thread is kept
    lua.execute('px = 0.70; wares = { 2320, 25 }; Fire("MERCHANT_SHOW")')
    assert len(places()) == 2 and places()[1]["kind"] == "vendor" and list(places()[1]["sells"].values()) == [THREAD]
    # the vendor's whole stock, by the creature's id, for the helper to send (nothing of the character)
    lua.execute('''
      function GetMerchantItemInfo(i) if i == 1 then return "Coarse Thread", "tex", 10, 1, -1, true, true, false end return "Sword", "tex", 500, 1, 2, true, false, true end
      function GetMerchantItemCostInfo(i) return i == 2 and 1 or 0 end
      function GetMerchantItemCostItem(i, j) return "tex", 45, "|cffffffff|Hitem:250000::::::::1:::::::|h[Favor]|h|r", "Favor" end
      function UnitGUID(unit) return "Creature-0-4170-0-10-3579-000057A14C" end
      function GetBuildInfo() return "1.60.1", "70790", "Nov 3 2026", 16001 end
      Fire("MERCHANT_SHOW")
    ''')
    v = lua.eval("FWCS_DB.__vendors[3579]")
    assert v.name == "Thrallson" and v.map == 1453 and abs(v.x - 0.70) < 1e-9 and v.faction == "Horde" and v.build == "70790" and v.t > 0   # the stub's npc is named so
    thread, sword = v["items"][THREAD], v["items"][25]
    assert (thread.price, thread.stack, thread.n, thread.usable) == (10, 1, -1, True) and thread.cost is None
    assert (sword.price, sword.n, sword.usable) == (500, 2, False) and dict(sword.cost) == {250000: 45}
    # a trainer's window the same way (since 1.6.12): each service and the skill it asks for, Forever's own learn level
    lua.execute('px = 0.51; GetTrainerServiceSkillReq = function(i) return skillreq[i], ({ 50, 1, 15 })[i] end; Fire("TRAINER_SHOW"); '
                'GetTrainerServiceSkillReq = function(i) return skillreq[i] end')
    t = lua.eval("FWCS_DB.__trainers[3579]")
    assert t.name == "Thrallson" and t.skill == "Tailoring" and t.map == 1453 and t.faction == "Horde" and t.build == "70790" and t.t > 0
    assert dict(t.teaches) == {"Journeyman Tailor": 50, "White Linen Shirt": 1, "Brown Linen Vest": 15}
    lua.execute('services = { "Brown Linen Vest" }; GetTrainerServiceSkillReq = function(i) return skillreq[i], 20 end; Fire("TRAINER_SHOW"); '
                'GetTrainerServiceSkillReq = function(i) return skillreq[i] end; services = { "Journeyman Tailor", "White Linen Shirt", "Brown Linen Vest" }')
    assert dict(lua.eval("FWCS_DB.__trainers[3579].teaches")) == {"Journeyman Tailor": 50, "White Linen Shirt": 1, "Brown Linen Vest": 20}   # the union; the newest skill
    # a GUID laid out otherwise (another client), and none at all: the creature's id before the last part, else its name
    lua.execute('function UnitGUID(unit) return "Creature-0-1-2-4200-00AB12" end; px = 0.70; wares = { 2320 }; Fire("MERCHANT_SHOW")')
    assert lua.eval("FWCS_DB.__vendors[4200].name") == "Thrallson"
    lua.execute('UnitGUID = nil; Fire("MERCHANT_SHOW")')
    assert lua.eval('FWCS_DB.__vendors["Thrallson"].items[2320].price') == 10
    lua.execute('GetMerchantItemInfo, GetMerchantItemCostInfo, GetMerchantItemCostItem, UnitGUID, GetBuildInfo = nil, nil, nil, nil, nil')
    assert len(places()) == 2                                                              # the place list is as before
    # the auctioneer, in another part of town
    lua.execute('px, py = 0.60, 0.30; Fire("AUCTION_HOUSE_SHOW")')
    assert [p["kind"] for p in places()] == ["trainer", "vendor", "auction"]
    # nearest: the vendor selling thread, 200 yd east of the start
    lua.execute('px, py = 0.50, 0.50')
    p, d, here = lua.eval('ns.NearestPlace("vendor", nil, %d)' % THREAD)
    assert p.kind == "vendor" and abs(d - 200) < 1e-6 and here is True
    assert lua.eval('ns.NearestPlace("vendor", nil, 25)') is None
    # a place replaced at the same count, then any place noted: the nearest is looked for among them as they are now
    lua.execute('FWCS_DB.__places[2] = { map = 1453, x = 0.90, y = 0.50, kind = "vendor", what = "Other", sells = { 2320 }, t = 1 }; '
                'px, py = 0.60, 0.30; Fire("AUCTION_HOUSE_SHOW"); px, py = 0.50, 0.50')
    assert len(places()) == 3 and abs(lua.eval('(select(2, ns.NearestPlace("vendor", nil, %d)))' % THREAD) - 400) < 1e-6
    # on another map, the one seen is named, with the way through the world (Stormwind from Elwynn)
    lua.execute('map = 1429')
    p, d, here = lua.eval('ns.NearestPlace("trainer", "tailoring")')
    assert p.what == "tailoring" and d is not None and 0 < d < 3000 and here is False


# Forever's client (Interface 16001) has no GetMerchantItemInfo, only C_MerchantFrame.GetItemInfo,
# which gives a table: until 1.7.4 no ware and no price was read there (50 vendors noted, not one
# ware, 9 Nov 2026)
MERCHANT_FRAME_GAME = '''
  GetMerchantItemInfo = nil
  slots = {
    { name = "Coarse Thread", texture = 1, price = 10, stackCount = 1, numAvailable = -1, isPurchasable = true, isUsable = true, hasExtendedCost = false },
    { name = "Sword", texture = 2, price = 500, stackCount = 5, numAvailable = 2, isPurchasable = true, isUsable = false, hasExtendedCost = true },
    { name = "Bleach", texture = 3, price = 0, stackCount = 1, numAvailable = -1, isPurchasable = true, isUsable = true, hasExtendedCost = true },
  }
  C_MerchantFrame = { GetItemInfo = function(i) return slots[i] end }
  function GetMerchantItemCostInfo(i) return (i == 2 and 1) or (i == 3 and 2) or 0 end
  function GetMerchantItemCostItem(i, j)
    if i == 3 and j == 2 then return "tex", 20, "|cffffffff|Hcurrency:1792:0|h[Honor]|h|r", "Honor" end
    return "tex", i == 2 and 45 or 3, "|cffffffff|Hitem:250000::::::::1:::::::|h[Favor]|h|r", "Favor"
  end
  function UnitGUID(unit) return "Creature-0-4170-0-10-3579-000057A14C" end
'''


def test_a_merchant_on_forevers_client_is_read_from_c_merchantframe():
    lua = _game()
    lua.execute(PLACES_GAME)
    lua.execute(MERCHANT_FRAME_GAME)
    lua.execute('px = 0.70; wares = { 2320, 25, 2324 }; Fire("MERCHANT_SHOW")')
    v = lua.eval("FWCS_DB.__vendors[3579]")
    thread, sword, bleach = v["items"][THREAD], v["items"][25], v["items"][DYE]
    # a ware in unlimited stock, one in short stock paid in Favor beside gold, one paid in an item and a currency only
    assert (thread.price, thread.stack, thread.n, thread.usable) == (10, 1, -1, True) and thread.cost is None
    assert (sword.price, sword.stack, sword.n, sword.usable) == (500, 5, 2, False) and dict(sword.cost) == {250000: 45}
    assert (bleach.price, bleach.n) == (0, -1) and dict(bleach.cost) == {250000: 3, 1792: 20}
    assert [p["kind"] for p in lua.eval("FWCS_DB.__places").values()] == ["vendor"]
    # the same values in the same order as the old global gave them; an empty slot gives none
    assert list(lua.eval("{ ns.MerchantItemInfo(2) }").values()) == ["Sword", 2, 500, 5, 2, True, False, True]
    assert lua.eval('select("#", ns.MerchantItemInfo(9))') == 0


def test_the_shopping_list_sees_the_merchants_prices_on_forevers_client():
    lua = _game()
    lua.execute(PLACES_GAME)
    lua.execute(MERCHANT_FRAME_GAME)
    lua.execute('''
      slots[1].stackCount = 1
      wares = { 2320, 25 }
      function GetMerchantItemMaxStack(i) return 5 end
      function BuyMerchantItem() end
      MerchantFrame = CreateFrame("Frame")
      skill = 44
      bags[0] = { { 2589, 14 } }
      Fire("MERCHANT_SHOW")
    ''')
    shop = lambda path: lua.eval("ForeverWowCraftShop." + path)  # noqa: E731
    assert shop("rows[1].name.text") == "Coarse Thread" and shop("rows[1].buy.text") == "Buy 5"
    assert re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", shop("rows[1].status.text")) == "50c"               # 5 at 10c: not 0


def test_a_merchant_on_a_client_with_neither_way_records_no_wares():
    lua = _game()
    lua.execute(PLACES_GAME)
    lua.execute('GetMerchantItemInfo, C_MerchantFrame = nil, nil; function UnitGUID() return "Creature-0-4170-0-10-3579-000057A14C" end')
    lua.execute('px = 0.70; wares = { 2320 }; Fire("MERCHANT_SHOW")')
    assert lua.eval("FWCS_DB.__vendors") is None and lua.eval('select("#", ns.MerchantItemInfo(1))') == 0
    assert [p["kind"] for p in lua.eval("FWCS_DB.__places").values()] == ["vendor"]          # the place as before


# A recipe scroll on Forever's client: GetItemInfo's minimum level is 1 for every scroll seen (670
# such rows sent until 1.7.4, 9 Nov 2026). Its tooltip, as the client gave it for Recipe: Elixir of
# Intellect (250389), line by line. The made item's id and level here (99001, 35) are the test's
# own: the client found it by the name on line 3, which it has already loaded to draw the tooltip
RECIPE_GAME = r'''
  ITEM_MIN_LEVEL, ITEM_SPELL_TRIGGER_ONUSE = "Requires Level %d", "Use:"
  C_Item.GetItemInfoInstant = function(id) if type(id) == "number" and id >= 250000 then return id, "Recipe", "Alchemy", "", 134939, 9, 6 end
                                           if type(id) == "number" then return id, "Trade Goods", "Cloth", "", 1, 7, 5 end end
  minlevels, ids = {}, {}             -- ids[name] = item id, for the client's look-up by name (an item it has loaded)
  C_Item.GetItemInfo = function(id)
    if type(id) == "string" then id = ids[id]; if not id then return end end
    if known[id] then return known[id], "|cffffffff|Hitem:" .. id .. "::::::::60:::::|h[" .. known[id] .. "]|h|r", 1, 1, minlevels[id] or 1 end
  end
  tips = { [250389] = { "Recipe: Elixir of Intellect", "", "\nElixir of Intellect", "Use: Drink to increase your Intellect by 10. Lasts for 30 min.",
                        "Requires Level 45", "Use: Teaches you how to craft Elixir of Intellect.", "Khadgar's Whisker (3), Leaded Vial", "Requires Alchemy (135)" } }
  nested = {}                         -- nested[scroll] = { line, item }: a tooltip data line that names the made item (a nested block)
  C_TooltipInfo = { GetItemByID = function(id)
    local out = { id = id, lines = {} }
    for i, t in ipairs(tips[id] or {}) do
      local line = { leftText = t }
      if nested[id] and nested[id][1] == i then line.tooltipID, line.tooltipType = nested[id][2], 0 end
      table.insert(out.lines, line)
    end
    return out
  end }
  function Hover(id) return postcalls[1](GameTooltip, C_TooltipInfo.GetItemByID(id)) end      -- the player brings the item's tooltip up
'''
# The client's hook for item tooltips, as this client has it: given before the addon loads
HOOK = "Enum.TooltipDataType = { Item = 0 }; postcalls = {}; TooltipDataProcessor = { AddTooltipPostCall = function(kind, fn) assert(kind == 0); table.insert(postcalls, fn) end }"
SCROLL = "known[250389], known[99001], ids['Elixir of Intellect'], minlevels[99001] = 'Recipe: Elixir of Intellect', 'Elixir of Intellect', 99001, 35"


def _row(lua, item):
    row = lua.eval(f"(FWCS_DB.__recipes or {{}})[{item}]")
    return None if row is None else {k: (list(v.values()) if lupa.lua_type(v) == "table" else v) for k, v in row.items()}


def test_a_scroll_hovered_gives_its_three_levels():
    lua = _game(saved=HOOK)
    lua.execute(RECIPE_GAME)
    lua.execute(SCROLL)
    assert lua.eval("#postcalls") == 1                                    # the one hook, for item tooltips
    lua.execute("Hover(250389)")
    row = _row(lua, 250389)
    # the tooltip's "Requires Level 45" on its line 5; the scroll's own item data, 1; the made item's, 35
    assert row == {"l": 1, "tip": [5, 45], "made": 99001, "madel": 35, "t": row["t"]} and row["t"] > 0
    assert lua.eval("ns.NoteRecipeLevel(250389)") is None and _row(lua, 250389)["tip"] == [5, 45]    # the scan's look leaves it be
    # a scroll with no level line and item data of 1 has nothing to say: no row
    lua.execute('known[250010] = "Recipe: Minor Potion"; tips[250010] = { "Recipe: Minor Potion", "Use: Teaches you how to craft Minor Potion." }; Hover(250010)')
    assert _row(lua, 250010) is None
    # a level line in another language: the client's own format, not English
    lua.execute('ITEM_MIN_LEVEL = "Benötigt Stufe %d"')
    lua.execute('known[250011] = "Rezept"; tips[250011] = { "Rezept", "Benötigt Stufe 30" }')
    lua2 = _game(saved=HOOK)
    lua2.execute(RECIPE_GAME)
    lua2.execute('ITEM_MIN_LEVEL = "Benötigt Stufe %d"; known[250011] = "Rezept"; tips[250011] = { "Rezept", "Requires Level 12", "Benötigt Stufe 30" }; Hover(250011)')
    assert _row(lua2, 250011)["tip"] == [3, 30]
    # what the helper reads of the saved row, and the document the pipe takes
    from fwchelper import pipe, scan
    import tempfile
    f = Path(tempfile.mkdtemp()) / "ForeverWowCraftScanner.lua"
    f.write_text('FWCS_DB = { ["__recipes"] = { [250389] = { ["l"] = 1, ["t"] = %d, ["tip"] = { 5, 45 }, ["made"] = 99001, ["madel"] = 35 } } }' % row["t"], encoding="utf-8")
    asked = scan.recipes(f)
    assert asked == {250389: {"level": 1, "t": row["t"], "tip": [5, 45], "made": 99001, "made_level": 35}}
    assert pipe.check_vendors(pipe.vendors_document({}, {}, asked)) is None


def _counting(lua):
    """Every call into the stand-in's item and tooltip API counted (calls[name]), and every field
    of the tooltip data read (reads[field])."""
    lua.execute('''
      calls, reads = {}, {}
      local function counted(t, name) local fn = t[name]; t[name] = function(...) calls[name] = (calls[name] or 0) + 1; return fn(...) end end
      for _, name in ipairs({ "GetItemInfo", "GetItemInfoInstant", "RequestLoadItemDataByID" }) do counted(C_Item, name) end
      counted(_G, "time")
      TooltipUtil = { SurfaceArgs = function() calls.SurfaceArgs = (calls.SurfaceArgs or 0) + 1 end }
      function Watched(data) return setmetatable({}, { __index = function(_, k) reads[k] = (reads[k] or 0) + 1; return data[k] end }) end
      function HoverWatched(id) calls, reads = {}, {}; return postcalls[1](GameTooltip, Watched(C_TooltipInfo.GetItemByID(id))) end
    ''')


def test_a_tooltip_that_is_not_a_scroll_or_a_scroll_read_costs_one_look_up():
    lua = _game(saved=HOOK)
    lua.execute(RECIPE_GAME)
    lua.execute(SCROLL)
    _counting(lua)
    calls = lambda: dict(lua.eval("calls").items())  # noqa: E731
    reads = lambda: dict(lua.eval("reads").items())  # noqa: E731
    # an item that is not a recipe: its class asked once, then never again this session
    lua.execute('known[2589] = "Linen Cloth"; tips[2589] = { "Linen Cloth" }; HoverWatched(2589)')
    assert calls() == {"GetItemInfoInstant": 1} and reads() == {"id": 1}
    lua.execute("HoverWatched(2589)")
    assert calls() == {} and reads() == {"id": 1}                              # the id, and the one look-up in the addon's table
    # a scroll: read the first time (its lines, its data, the made item's), then nothing at all
    lua.execute("HoverWatched(250389)")
    assert calls()["GetItemInfoInstant"] == 1 and calls()["GetItemInfo"] == 2 and reads()["lines"] == 1
    assert "RequestLoadItemDataByID" not in calls()                            # nothing asked of the server beyond the hover
    t = _row(lua, 250389)["t"]
    lua.execute("HoverWatched(250389); HoverWatched(250389)")
    assert calls() == {} and reads() == {"id": 1} and _row(lua, 250389)["t"] == t
    # an item event for something not awaited: nothing
    lua.execute('calls = {}; Fire("GET_ITEM_INFO_RECEIVED", 2589, true)')
    assert calls() == {}


def test_nothing_the_client_gives_the_tooltip_hook_makes_it_raise():
    lua = _game(saved=HOOK)
    lua.execute(RECIPE_GAME)
    lua.execute(SCROLL)
    _counting(lua)
    # tooltip data whose lines are not a table, a line that is not a table, an item look-up that raises
    lua.execute('postcalls[1](GameTooltip, { id = 250401, lines = 5 }); postcalls[1](GameTooltip, { id = 250402, lines = { 9 } })')
    lua.execute('known[250403] = "Recipe: Odd"; tips[250403] = { "Recipe: Odd", "Requires Level 9" }; '
                'local was = C_Item.GetItemInfo; C_Item.GetItemInfo = function() error("no") end; Hover(250403); C_Item.GetItemInfo = was')
    lua.execute('postcalls[1](GameTooltip, 7); postcalls[1](GameTooltip, nil)')                          # not even a table: nothing
    assert lua.eval("ns.scrollFailures") == 3 and lua.eval("(FWCS_DB.__recipes or {})[250401]") is None
    # each is let be for the session: no second try, no second failure
    lua.execute("HoverWatched(250403); calls, reads = {}, {}; postcalls[1](GameTooltip, Watched({ id = 250401, lines = 5 }))")
    assert lua.eval("ns.scrollFailures") == 3 and dict(lua.eval("calls").items()) == {} and dict(lua.eval("reads").items()) == {"id": 1}
    # the next ordinary scroll still reads
    lua.execute("Hover(250389)")
    assert _row(lua, 250389)["tip"] == [5, 45]
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("debug")')                                       # where the count shows
    assert "3 recipe scroll tooltip(s) could not be read this session" in lua.eval("printed[#printed]")
    # a client without the hook, whose tooltip refuses GetItem: nothing either
    old = _game(saved="hooked = {}; GameTooltip.HookScript = function(self, name, fn) hooked[name] = fn end")
    old.execute('GameTooltip.GetItem = function() error("no") end; hooked.OnTooltipSetItem(GameTooltip)')
    # and nothing before the saved variables are in
    lua.execute("FWCS_DB = nil; postcalls[1](GameTooltip, { id = 250404, lines = {} })")


def test_the_made_items_data_may_come_late():
    lua = _game(saved=HOOK)
    lua.execute(RECIPE_GAME)
    # the tooltip data names the made item (a nested block), whose data the client has not yet
    lua.execute('known[250390] = "Recipe: Elixir of Agility"; tips[250390] = { "Recipe: Elixir of Agility", "", "\\nElixir of Agility", "Requires Level 27" }')
    lua.execute("nested[250390] = { 3, 99002 }; Hover(250390)")
    assert _row(lua, 250390) == {"l": 1, "tip": [4, 27], "made": 99002, "t": _row(lua, 250390)["t"]}
    lua.execute("FWCS_DB.__recipes[250390].t = 5")
    lua.execute('known[99002], minlevels[99002] = "Elixir of Agility", 27; Fire("GET_ITEM_INFO_RECEIVED", 99002, true)')
    row = _row(lua, 250390)
    assert row["madel"] == 27 and row["made"] == 99002 and row["t"] > 5                 # the number came: the row rewritten
    lua.execute('FWCS_DB.__recipes[250390].t = 5; Fire("GET_ITEM_INFO_RECEIVED", 99002, true)')
    assert _row(lua, 250390)["t"] == 5                                                     # once only


def test_a_scroll_row_is_rewritten_only_when_a_number_changed():
    saved = HOOK + "; FWCS_DB = { __recipes = { [250389] = { l = 1, t = 5, tip = { 5, 45 }, made = 99001, madel = 35 }, [250012] = { l = 1, t = 5 } } }"
    lua = _game(saved=saved)
    lua.execute(RECIPE_GAME)
    lua.execute(SCROLL)
    assert _row(lua, 250012) is None and _row(lua, 250389)["t"] == 5                      # kept at login for its tooltip level; a bare 1 let go
    lua.execute("Hover(250389)")
    assert _row(lua, 250389)["t"] == 5                                                     # the same numbers: not rewritten
    lua = _game(saved=saved)                                                               # another session, a hotfix in between
    lua.execute(RECIPE_GAME)
    lua.execute(SCROLL + "; minlevels[99001] = 36; Hover(250389)")
    row = _row(lua, 250389)
    assert row["madel"] == 36 and row["t"] > 5 and row["tip"] == [5, 45]


def test_a_client_without_the_tooltip_hook_reads_the_tooltip_drawn():
    saved = "hooked = {}; GameTooltip.HookScript = function(self, name, fn) hooked[name] = fn end"
    lua = _game(saved=saved)
    lua.execute(RECIPE_GAME)
    lua.execute(SCROLL)
    assert lua.eval("hooked.OnTooltipSetItem") is not None and lua.eval("postcalls") is None
    lua.execute('''
      GameTooltip.GetItem = function() return "Recipe: Elixir of Intellect", "|cffffffff|Hitem:250389::::::::60:::::|h[Recipe: Elixir of Intellect]|h|r" end
      GameTooltip.GetName = function() return "GameTooltip" end
      GameTooltip.NumLines = function() return #tips[250389] end
      for i, t in ipairs(tips[250389]) do _G["GameTooltipTextLeft" .. i] = { GetText = function() return t end } end
      hooked.OnTooltipSetItem(GameTooltip)
    ''')
    row = _row(lua, 250389)
    assert row == {"l": 1, "tip": [5, 45], "made": 99001, "madel": 35, "t": row["t"]}
    lua.execute('GameTooltip.GetItem = function() return "Linen Cloth", "|cffffffff|Hitem:2589::::::::60:::::|h[Linen Cloth]|h|r" end; hooked.OnTooltipSetItem(GameTooltip)')
    assert _row(lua, 2589) is None


def test_a_scroll_keeps_a_level_only_when_the_client_gives_a_real_one():
    lua = _game()
    lua.execute(RECIPE_GAME)
    lua.execute('known[250389], known[250001], known[250002] = "Recipe: Elixir of Intellect", "Recipe: Minor Potion", "Recipe: Odd Potion"; minlevels[250001] = 0')
    # level 1, as the client's item data gives it for this scroll, and 0: no row (the tooltip is not read)
    assert lua.eval("ns.NoteRecipeLevel(250389)") is None and lua.eval("(FWCS_DB.__recipes or {})[250389]") is None
    assert lua.eval("ns.NoteRecipeLevel(250001)") is None and lua.eval("(FWCS_DB.__recipes or {})[250001]") is None
    assert lua.eval("ns.NoteRecipeLevel(250003)") is None                                    # data not in yet: nothing, nothing breaks
    lua.execute("minlevels[250002] = 30")
    assert lua.eval("ns.NoteRecipeLevel(250002)") == 30 and lua.eval("FWCS_DB.__recipes[250002].l") == 30
    assert lua.eval("(FWCS_DB.__recipes or {})[250389]") is None


def test_the_made_up_level_1_rows_are_let_go_at_load():
    saved = "FWCS_DB = { __recipes = { [250010] = { l = 1, t = 5 }, [250011] = { l = 45, t = 5 }, [250012] = { t = 5 } } }"
    lua = _game(saved=saved)
    assert {k: dict(v) for k, v in lua.eval("FWCS_DB.__recipes").items()} == {250011: {"l": 45, "t": 5}}


def test_a_recipe_the_route_buys_takes_gold_and_only_gold():
    """The step's reagents in the bags, the recipe to buy (5s) and 1s in the purse: short, and
    nothing to farm but the gold. With the silver, the recipe is the next thing."""
    lua = _game()
    lua.execute('''
      learned, reqs = { [2963] = true, [2393] = true, [2385] = false }, {}
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 197, skillLevel = skill } end,
        GetRecipeInfo = function(id) return { recipeID = id, learned = learned[id] or false } end,
        GetRecipeRequirements = function(id) return reqs[id] or {} end,
        CraftRecipe = function() end, StopRecipeRepeat = function() end,
      }
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button") } }
      local doc = FWCS_PLANS["stonespine--horde"]
      doc.plans["tailoring-trainer"].steps[3].learn = { 6000, 500 }
      doc.plans["tailoring-trainer"].buy[6000] = { 500, "vendor" }
      doc.items[6000] = "Pattern: Brown Linen Vest"
      skill = 51
      bags[0] = { { 2996, 36 }, { 2320, 12 } }
      money = 100
      Fire("TRADE_SKILL_SHOW")
    ''')
    strip = lambda s: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", s)  # noqa: E731
    text = lambda: strip(lua.eval("ForeverWowCraftMake.verdict.text"))  # noqa: E731
    tip = lambda: [strip(line) for line in lua.eval("ForeverWowCraftMake.verdict.tip").values()]  # noqa: E731
    assert text() == "Short 4s 00c: farm gold" and lua.eval("ForeverWowCraftMake.mode") == "Short"
    assert "Gold in the bags: 1s 00c; this needs about 5s 00c." in tip() and "Farm the gold: what is short is bought, not farmed." in tip()
    assert lua.eval("ForeverWowCraftMake.verdict.place") is None and lua.eval("ForeverWowCraftMake.verdict.shopping[1].recipe") is True
    lua.execute('money = 600; Fire("PLAYER_MONEY")')
    assert text() == "Buy the recipe for Brown Linen Vest first" and lua.eval("ForeverWowCraftMake.verdict.place[1]") == "vendor"   # not "Learn": a pattern, not a trainer's
    assert any("a pattern sold or dropped, not a trainer's" in line for line in tip()) and lua.eval("ForeverWowCraftMake.mode") == "Buy"
    # the scroll asks for a character level the character lacks (the client's word, a hotfix the tables lack; a player
    # below 45 sent for Recipe: Elixir of Intellect, 8 Nov 2026): the button says so, sends nobody to buy it, and the
    # level seen is kept for the helper
    lua.execute('''
      UnitLevel = function() return 30 end
      GetItemInfoInstant = function(id) if id == 6000 then return 6000, "Recipe", "Tailoring", "", 134939, 9, 2 end end
      local was = C_Item.GetItemInfo
      C_Item.GetItemInfo = function(id) if id == 6000 then return "Pattern: Brown Linen Vest", "", 1, 1, 45 end return was(id) end
      Fire("BAG_UPDATE_DELAYED")
    ''')
    assert text() == "Needs level 45 for Brown Linen Vest" and lua.eval("ForeverWowCraftMake.mode") == "Needs" and lua.eval("ForeverWowCraftMake.verdict.shopping") is None
    assert any("Brown Linen Vest asks for level 45" in line for line in tip())
    assert lua.eval("FWCS_DB.__recipes[6000].l") == 45
    # at 45 the recipe is to buy again; without the client's word the route's own number (learn[3]) decides
    lua.execute('UnitLevel = function() return 45 end; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Buy the recipe for Brown Linen Vest first"
    lua.execute('GetItemInfoInstant = nil; FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps[3].learn = { 6000, 500, 50 }; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Needs level 50 for Brown Linen Vest"
    lua.execute('FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps[3].learn = { 6000, 500 }; UnitLevel = nil; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Buy the recipe for Brown Linen Vest first"


def test_the_make_button_points_the_arrow_at_what_it_needs():
    lua = _game()
    lua.execute(PLACES_GAME)
    lua.execute('''
      crafted, learned, reqs = {}, { [2963] = true, [2393] = true, [2385] = false }, {}
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 197, skillLevel = skill } end,
        GetRecipeInfo = function(id) return { recipeID = id, learned = learned[id] or false } end,
        GetRecipeRequirements = function(id) return reqs[id] or {} end,
        CraftRecipe = function(id, n) table.insert(crafted, { id, n }) end,
        StopRecipeRepeat = function() end,
      }
      selected = 2393
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button"),
                                            SchematicForm = { GetRecipeInfo = function() return { recipeID = selected } end } } }
      skill = 51
      bags[0] = { { 2996, 36 }, { 2320, 12 } }
      Fire("TRADE_SKILL_SHOW")
    ''')
    text = lambda: lua.eval("ForeverWowCraftMake.verdict.text")  # noqa: E731
    tip = lambda: list(lua.eval("ForeverWowCraftMake.verdict.tip").values())  # noqa: E731
    arrow = lambda: lua.eval("ForeverWowCraftArrow")  # noqa: E731
    # the vests are not known and no trainer has been seen: the tooltip says so, no arrow
    assert text() == "Learn Brown Linen Vest first"
    assert tip()[-1].startswith("No trainer seen yet")
    assert arrow().shown is True and arrow().words == "Tailoring" + chr(10) + "No trainer seen yet" + chr(10) + "(Learn Brown Linen Vest first)"
    # a trainer seen 300 yd south: the arrow points there, turned round (facing north)
    lua.execute('px, py = 0.50, 0.80; services = { "Brown Linen Vest" }; skillreq = { "Tailoring" }; Fire("TRAINER_SHOW"); px, py = 0.50, 0.50; Fire("BAG_UPDATE_DELAYED")')
    assert tip()[-1] == "The arrow points at the nearest: Tailoring trainer: Thrallson, 300 yd."
    lua.execute("ForeverWowCraftArrow.tex.SetRotation = function(t, r) t.rotation = r end; ForeverWowCraftArrow.scripts.OnUpdate(ForeverWowCraftArrow, 1)")
    assert arrow().shown is True and arrow().words == "Tailoring\nTrainer: Thrallson\n300 yd\n(Learn Brown Linen Vest first)"
    import math
    assert abs(lua.eval("ForeverWowCraftArrow.tex.rotation") - (-math.pi)) < 1e-9
    # the window closed with Keep arrow ticked: the trainer's arrow stays, though without the panel
    # nothing says the vest is unknown (the bags would make 12)
    lua.execute('Fire("TRADE_SKILL_CLOSE")')
    assert arrow().shown is True and arrow().words.startswith("Tailoring\nTrainer: Thrallson")
    # the vest learned at the trainer, the window still closed: the spellbook knows it, and the
    # arrow moves on to what is next (the bags make 12: the words, under a hammer)
    lua.execute('IsPlayerSpell = function(s) return s == 2385 end; Fire("NEW_RECIPE_LEARNED", 2385)')
    assert arrow().shown is True and arrow().words == "Tailoring\nMake 12 Brown Linen Vest"
    # the spellbook's no is a no: a recipe not known is not offered to make, the trainer is
    lua.execute('IsPlayerSpell = function(s) return false end; Fire("BAG_UPDATE_DELAYED")')
    assert arrow().words.startswith("Tailoring\nTrainer: Thrallson") and arrow().words.endswith("(Learn Brown Linen Vest first)")
    lua.execute('IsPlayerSpell = nil; Fire("TRADE_SKILL_SHOW")')
    # learned, but the vest needs an anvil: none seen, so the panel at an anvil notes one
    lua.execute('learned[2385] = true; reqs[2385] = { { name = "Anvil", met = false, type = 2 } }; Enum.RecipeRequirementType = { Totem = 0, Spell = 1, Area = 2 }; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Needs Anvil" and tip()[-1].startswith("No anvil seen yet")
    assert arrow().shown is True and arrow().words == "Tailoring\nNo anvil seen yet\n(Needs Anvil)"   # a question mark, and the words
    lua.execute('px, py = 0.52, 0.50; reqs[2385] = { { name = "Anvil", met = true, type = 2 } }; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Make 12 Brown Linen Vest"
    assert [p["kind"] for p in [dict(p) for p in lua.eval("FWCS_DB.__places").values()]] == ["trainer", "station"]
    # away from it again: the arrow points at the anvil just noted, 20 yd east
    lua.execute('px = 0.50; reqs[2385] = { { name = "Anvil", met = false, type = 2 } }; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Needs Anvil" and tip()[-1] == "The arrow points at the nearest: Anvil, 20 yd."
    # a reload: the arrow is back as it was for this character, before any window opens (the pass
    # without the panel cannot know of the anvil, and leaves it)
    assert lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].arrow.title') == "Anvil"
    lua.execute('ns.ClearArrow(); Fire("PLAYER_ENTERING_WORLD"); RunTimers()')
    assert arrow().shown is True and arrow().words == "Tailoring\nAnvil\n20 yd\n(Needs Anvil)"
    # a tool is not a place
    lua.execute('reqs[2385] = { { name = "Blacksmith Hammer", met = false, type = 0 } }; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Buy Blacksmith Hammer first" and "a vendor sells it" in tip()[-1]
    assert arrow().shown is True and arrow().words == "Tailoring\nBuy Blacksmith Hammer first"            # the words stay up
    # the item known by name: bought at the house, the auctioneer pointed at, on the list
    lua.execute('GetItemInfoInstant = function(name) if name == "Blacksmith Hammer" then return 5956 end end; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Buy Blacksmith Hammer first" and tip()[-1].startswith("No auctioneer seen yet")
    assert lua.eval("ForeverWowCraftMake.verdict.shopping.title") == "Blacksmith Hammer, to make Brown Linen Vest"
    assert lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].tool.item') == 5956
    lua.execute('GetItemInfoInstant = nil')
    # a recipe of the profession makes it but is not known: the trainer first
    lua.execute('names = { [9999] = "Blacksmith Hammer" }; C_TradeSkillUI.GetAllRecipeIDs = function() return { 2385, 9999 } end; '
                'C_TradeSkillUI.GetRecipeInfo = function(id) return { recipeID = id, name = names[id], learned = learned[id] or false } end; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Learn Blacksmith Hammer first" and tip()[-1].startswith("The arrow points at the nearest: Tailoring trainer")
    assert lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].tool') is None
    # a tool lacking comes before the walk: the hammer the profession makes is made first, at its
    # own anvil; made, the vest's anvil is next
    lua.execute('''
      reqs[2385] = { { name = "Anvil", met = false, type = 0 }, { name = "Blacksmith Hammer", met = false, type = 1 } }
      names = { [9999] = "Blacksmith Hammer" }
      C_TradeSkillUI.GetAllRecipeIDs = function() return { 2385, 9999 } end
      C_TradeSkillUI.GetRecipeInfo = function(id) return { recipeID = id, name = names[id], learned = learned[id] or false } end
      learned[9999] = true; reqs[9999] = { { name = "Anvil", met = false, type = 0 } }
      Fire("TRADE_SKILL_LIST_UPDATE")
    ''')
    assert text() == "Needs Anvil to make Blacksmith Hammer" and tip()[-1] == "The arrow points at the nearest: Anvil, 20 yd."
    lua.execute('reqs[9999] = {}; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Make 1 Blacksmith Hammer first"
    lua.execute("ForeverWowCraftMake.scripts.OnClick(ForeverWowCraftMake)")
    assert [list(r.values()) for r in lua.eval("crafted").values()][-1] == [9999, 1]
    # a place the client asks for that a recipe of the profession makes is a camp object (Forever,
    # 6 Nov 2026): made here, not looked for in the world; made and in the bags, placed
    lua.execute('''
      reqs[2385] = { { name = "Tanning Rack", met = false, type = 2 } }
      names = { [9998] = "Tanning Rack" }
      C_TradeSkillUI.GetAllRecipeIDs = function() return { 2385, 9998 } end
      learned[9998] = true; reqs[9998] = {}
      Fire("TRADE_SKILL_LIST_UPDATE")
    ''')
    assert text() == "Make 1 Tanning Rack first" and lua.eval("ForeverWowCraftMake.verdict.place") is None
    lua.execute('GetItemInfoInstant = function(name) if name == "Tanning Rack" then return 279941 end end; bags[0][5] = { 279941, 1 }; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Place Tanning Rack first" and lua.eval("ForeverWowCraftMake.mode") == "Place"
    assert tip()[-1] == "Brown Linen Vest needs Tanning Rack beside you: it is in your bags, place it at your camp."
    lua.execute('GetItemInfoInstant = nil; bags[0][5] = nil; learned[9998] = false; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Learn Tanning Rack first"                                        # not known: the trainer first, as a tool's recipe
    lua.execute('reqs[2385] = {}; learned[9998] = true; C_TradeSkillUI.GetAllRecipeIDs = function() return { 2385 } end; Fire("TRADE_SKILL_LIST_UPDATE")')
    lua.execute('reqs[2385] = { { name = "Anvil", met = false, type = 0 }, { name = "Blacksmith Hammer", met = true, type = 1 } }; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Needs Anvil"
    lua.execute('C_TradeSkillUI.GetAllRecipeIDs = nil; reqs[2385] = { { name = "Blacksmith Hammer", met = false, type = 1 } }; Fire("TRADE_SKILL_LIST_UPDATE")')
    # a station named by the client with another type is a place all the same
    lua.execute('reqs[2385] = { { name = "Forge", met = false, type = 0 } }; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Needs Forge" and tip()[-1].startswith("No forge seen yet")
    # something to buy from a vendor: the one seen selling it; from the auction house: the auctioneer
    lua.execute('bags[0] = {}; reqs[2385] = {}; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Buy from a vendor (1) and the auction house (1)" and tip()[-1].startswith("No vendor seen yet")   # the vendor first: the sure trip
    assert lua.eval("ForeverWowCraftMake.verdict.note") == "12 Coarse Thread: vendor, 72 Linen Cloth: AH"              # the note under the arrow lists the items and their sources
    lua.execute('px, py = 0.50, 0.40; Fire("AUCTION_HOUSE_SHOW"); px, py = 0.50, 0.50; Fire("BAG_UPDATE_DELAYED")')
    # a recipe to learn and reagents to buy: the nearer trip first, the other a note under the
    # arrow. The auctioneer 100 yd north, the trainer 300 yd south: buy first; by the trainer: learn first
    lua.execute('Fire("AUCTION_HOUSE_CLOSED"); learned[2385] = false; Fire("TRADE_SKILL_LIST_UPDATE")')     # the house closed: distances decide
    assert text().startswith("Buy") and lua.eval("ForeverWowCraftMake.verdict.aside.text") == "Then learn Brown Linen Vest at the trainer"
    lua.execute('px, py = 0.50, 0.78; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Learn Brown Linen Vest first" and lua.eval("ForeverWowCraftMake.verdict.aside.text") == "Then buy from a vendor (1) and the auction house (1)"
    lua.execute('px, py = 0.50, 0.50; learned[2385] = true; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert tip()[-1] == "The arrow points at the nearest: Auctioneer, 100 yd."
    # two sources: the arrow goes to the nearer. A vendor selling the thread seen 200 yd east: the auctioneer (100 yd) still;
    # from 50 yd of the vendor, the vendor
    lua.execute('px = 0.70; wares = { 2320 }; Fire("MERCHANT_SHOW"); px = 0.50; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert tip()[-1] == "The arrow points at the nearest: Auctioneer, 100 yd."
    lua.execute('px = 0.65; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert tip()[-1].startswith("The arrow points at the nearest: Vendor: Thrallson, 50 yd")
    # an item the route priced at the house that a vendor sells too (a third number in the plan's buy row): the vendor's,
    # one trip, and the tip says the house had it cheaper (a player sent to both for a dye the vendor had, 7 Nov 2026)
    lua.execute('ns.RouteFor("tailoring").buy[2589] = { 30, "ah", 45 }; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Buy from a vendor: 2 items" and "72 Linen Cloth: vendor" in lua.eval("ForeverWowCraftMake.verdict.note")
    assert any(re.sub(r"\|c[0-9a-f]{8}|\|r", "", line).endswith("from a vendor (the auction house had it for 30c each)") for line in tip())
    assert lua.eval('(function() for _, e in ipairs(ForeverWowCraftMake.verdict.shopping) do if e.item == 2589 then return e.source .. ":" .. e.price end end end)()') == "vendor:45"
    lua.execute('ns.RouteFor("tailoring").buy[2589] = { 30, "ah" }; px = 0.50; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert tip()[-1] == "The arrow points at the nearest: Auctioneer, 100 yd."
    # what waits in the mail comes first: the cloth seen in the inbox at a mailbox 50 yd south (noted as a place), the
    # arrow goes there; the inbox seen empty, the shops again; bought at the house, it is on its way by mail
    lua.execute('px, py = 0.50, 0.55; mail[1] = { { 2589, 72 } }; Fire("MAIL_SHOW"); Fire("MAIL_INBOX_UPDATE"); RunTimers(); Fire("MAIL_CLOSED"); '
                'mail[1] = nil; px, py = 0.50, 0.50; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Collect 72 Linen Cloth from the mailbox" and lua.eval("ForeverWowCraftMake.verdict.note") == "72 Linen Cloth: mailbox"
    assert tip()[-1] == "The arrow points at the nearest: Mailbox, 50 yd." and "1 more item to buy after the mailbox." in tip()
    lua.execute('Fire("MAIL_SHOW"); Fire("MAIL_INBOX_UPDATE"); RunTimers(); Fire("MAIL_CLOSED"); Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Buy from a vendor (1) and the auction house (1)"
    lua.execute('ns.inv.NoteMailed(2589, 72); Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Collect 72 Linen Cloth from the mailbox"
    lua.execute('Fire("MAIL_SHOW"); Fire("MAIL_INBOX_UPDATE"); RunTimers(); Fire("MAIL_CLOSED"); Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Buy from a vendor (1) and the auction house (1)" and lua.eval("ForeverWowCraftMake.verdict.note").startswith("12 Coarse Thread: vendor")
    # put away by a right-click: a loot that moves the step does not bring it back; the profession
    # window opened does, pointing at the step as it is now; so does ticking Keep arrow
    lua.execute('ForeverWowCraftArrow.scripts.OnMouseUp(ForeverWowCraftArrow, "RightButton")')
    assert arrow().shown is False
    lua.execute('bags[0] = { { 2320, 12 } }; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Buy 72 Linen Cloth at the auction house" and arrow().shown is False
    lua.execute('Fire("TRADE_SKILL_SHOW")')
    assert arrow().shown is True and arrow().words.endswith("(72 Linen Cloth: AH)")
    lua.execute('bags[0] = {}; Fire("BAG_UPDATE_DELAYED"); ForeverWowCraftArrow.scripts.OnMouseUp(ForeverWowCraftArrow, "RightButton")')
    assert arrow().shown is False
    lua.execute('ForeverWowCraftKeepArrow.scripts.OnClick(ForeverWowCraftKeepArrow)')
    assert arrow().shown is True and arrow().words.endswith("(12 Coarse Thread: vendor, 72 Linen Cloth: AH)")
    # the overview page, no profession open: the tab says so and the arrow stays
    lua.execute('local was = C_TradeSkillUI.GetBaseProfessionInfo; C_TradeSkillUI.GetBaseProfessionInfo = function() return nil end; '
                'Fire("BAG_UPDATE_DELAYED"); C_TradeSkillUI.GetBaseProfessionInfo = was')
    assert text() == "No profession open" and arrow().shown is True
    lua.execute('Fire("BAG_UPDATE_DELAYED")')
    # Keep arrow unticked: the window closed takes the arrow; opened again on its overview page,
    # the arrow is the profession's last shown, all the same (the dashboard is no profession)
    lua.execute('ForeverWowCraftKeepArrow.GetChecked = function() return false end; ForeverWowCraftKeepArrow.scripts.OnClick(ForeverWowCraftKeepArrow); Fire("TRADE_SKILL_CLOSE")')
    assert arrow().shown is False
    lua.execute('local was = C_TradeSkillUI.GetBaseProfessionInfo; C_TradeSkillUI.GetBaseProfessionInfo = function() return nil end; '
                'Fire("TRADE_SKILL_SHOW"); C_TradeSkillUI.GetBaseProfessionInfo = was')
    assert text() == "No profession open" and arrow().shown is True and arrow().words.startswith("Tailoring")
    lua.execute('ForeverWowCraftKeepArrow.GetChecked = function() return true end; ForeverWowCraftKeepArrow.scripts.OnClick(ForeverWowCraftKeepArrow); Fire("TRADE_SKILL_SHOW")')
    # the window closed with the box ticked: the arrow stays; and a reload (the world entered
    # again) brings it back by itself, from the profession last served, with no window opened
    lua.execute('Fire("TRADE_SKILL_CLOSE")')
    assert arrow().shown is True
    lua.execute('ns.ClearArrow(); Fire("PLAYER_ENTERING_WORLD"); RunTimers()')
    assert arrow().shown is True and arrow().words.startswith("Tailoring\nAuctioneer\n100 yd\n(12 Coarse Thread: vendor")
    # the skill list empty, as in the first moments of a login: nothing is read into it, the arrow stays
    lua.execute('GetNumSkillLines = function() return 0 end; Fire("SKILL_LINES_CHANGED"); RunTimers()')
    assert arrow().shown is True and lua.eval("ns.inv.Char().making") == "tailoring"
    lua.execute('GetNumSkillLines = function() return 2 end')
    # the profession unlearned (the skill line gone): the arrow set for it goes, and the button's
    # profession is forgotten; learned again, the pass without the window serves it anew
    lua.execute('GetSkillLineInfo = function() return "Professions", true end; Fire("SKILL_LINES_CHANGED")')
    assert arrow().shown is False and lua.eval("ns.inv.Char().making") is None
    lua.execute('GetSkillLineInfo = function(i) if i == 1 then return "Professions", true end return "Tailoring", false, false, skill end; Fire("SKILL_LINES_CHANGED")')
    assert arrow().shown is True and arrow().words.startswith("Tailoring\nAuctioneer\n100 yd\n(12 Coarse Thread: vendor")
    # at the auctioneer: no line for the way
    lua.execute('px, py = 0.50, 0.40; ForeverWowCraftArrow.scripts.OnUpdate(ForeverWowCraftArrow, 1)')
    assert arrow().words.startswith("Tailoring\nAuctioneer\n(12 Coarse Thread: vendor")
    lua.execute('px, py = 0.50, 0.50; ForeverWowCraftArrow.scripts.OnUpdate(ForeverWowCraftArrow, 1)')
    # unticked with the window closed: the arrow goes, and a reload leaves it be
    lua.execute('ForeverWowCraftKeepArrow.GetChecked = function() return false end; ForeverWowCraftKeepArrow.scripts.OnClick(ForeverWowCraftKeepArrow)')
    assert arrow().shown is False
    lua.execute('Fire("PLAYER_ENTERING_WORLD"); RunTimers()')
    assert arrow().shown is False
    lua.execute('ForeverWowCraftKeepArrow.GetChecked = function() return true end; ForeverWowCraftKeepArrow.scripts.OnClick(ForeverWowCraftKeepArrow)')
    assert arrow().shown is True
    lua.execute('Fire("TRADE_SKILL_SHOW")')
    # the overview tile fires "closed" with the window still shown: with Keep arrow unticked the
    # arrow stays, and goes only when the window itself hides
    lua.execute('ForeverWowCraftKeepArrow.GetChecked = function() return false end; ForeverWowCraftKeepArrow.scripts.OnClick(ForeverWowCraftKeepArrow); '
                'ProfessionsFrame.IsShown = function() return true end; Fire("TRADE_SKILL_CLOSE")')
    assert arrow().shown is True
    lua.execute('ProfessionsFrame.IsShown = function() return false end; Fire("TRADE_SKILL_CLOSE")')
    assert arrow().shown is False
    lua.execute('ProfessionsFrame.IsShown = nil; ForeverWowCraftKeepArrow.GetChecked = function() return true end; ForeverWowCraftKeepArrow.scripts.OnClick(ForeverWowCraftKeepArrow); Fire("TRADE_SKILL_SHOW")')
    # /fwcs arrow says where it points; off: nothing is pointed at
    lua.execute('ns.ArrowCommand("")')
    assert lua.eval("printed[#printed]").endswith("the arrow points at Auctioneer, 100 yd. /fwcs arrow off turns it off.")
    # dragged, it keeps where it was put, across reloads (the setting), and /fwcs arrow reset puts it back
    lua.execute('ForeverWowCraftArrow.SetPoint = function(a, ...) a.point = { ... } end; ForeverWowCraftArrow.GetPoint = function() return "TOPLEFT", UIParent, "TOPLEFT", 40, -300 end; '
                'ForeverWowCraftArrow.scripts.OnDragStart(ForeverWowCraftArrow); ForeverWowCraftArrow.scripts.OnDragStop(ForeverWowCraftArrow)')
    assert list(lua.eval("ns.Settings().arrowPos").values()) == ["TOPLEFT", "TOPLEFT", 40, -300]
    lua.execute('ns.ArrowCommand("reset")')
    assert lua.eval("ns.Settings().arrowPos") is None and list(lua.eval("ForeverWowCraftArrow.point").values())[2:] == ["TOP", 0, -120]
    assert lua.eval("printed[#printed]").endswith("the arrow is back at the top of the screen")
    lua.execute('ns.ArrowCommand("off"); Fire("BAG_UPDATE_DELAYED")')
    assert arrow().shown is False and lua.eval("printed[#printed]").endswith("the arrow is off (/fwcs arrow on brings it back)")
    lua.execute('ns.ArrowCommand("")')
    assert lua.eval("printed[#printed]").endswith("the arrow is off: /fwcs arrow on brings it back")


def test_a_trainer_that_says_how_far_it_teaches_comes_first_for_a_rank():
    lua = _game()
    lua.execute(PLACES_GAME)
    # two trainers noted: the near one says nothing of how far it teaches, the far one teaches to 200
    lua.execute('px, py = 0.50, 0.50; ns.NotePlace("trainer", "tailoring", { name = "Near, unsure" }); '
                'px, py = 0.50, 0.70; ns.NotePlace("trainer", "tailoring", { name = "Far, artisan", upto = 200 }); px, py = 0.50, 0.50')
    assert lua.eval('(ns.NearestPlace("trainer", "tailoring", nil, 76))').name == "Far, artisan"     # a rank past 75: the one that teaches it
    assert lua.eval('(ns.NearestPlace("trainer", "tailoring"))').name == "Near, unsure"              # a recipe: the nearest
    # a visited trainer keeps the highest skill its services ask for
    lua.execute('px, py = 0.50, 0.50; services = { "Brown Linen Vest" }; skillreq = { "Tailoring" }; '
                'GetTrainerServiceSkillReq = function(i) return skillreq[i], 125 end; Fire("TRAINER_SHOW")')
    near = lua.eval('(ns.NearestPlace("trainer", "tailoring", nil, 100))')                          # the visit merged into the near one, named now
    assert near.name == "Thrallson" and near.upto == 125
    # a rank training among the services says how far the trainer teaches, whatever its recipes
    # ask for (a specialist's recipes at 240 are not a rank); the seed knows the names
    lua.execute('services = { "Brown Linen Vest", "Expert Tailoring" }; skillreq = { "Tailoring", "Tailoring" }; '
                'GetTrainerServiceSkillReq = function(i) return skillreq[i], 240 end; Fire("TRAINER_SHOW")')
    # (asked past 200: the far one no longer fits, and the near one says 225; asked 100, the far one's lower reach comes first since 1.6.24)
    assert lua.eval('(ns.NearestPlace("trainer", "tailoring", nil, 201))').upto == 225 and lua.eval('(ns.NearestPlace("trainer", "tailoring", nil, 100))').upto == 200
    lua.execute('services = { "Expertenschneiderei" }; skillreq = { "Tailoring" }; Fire("TRAINER_SHOW")')
    assert lua.eval('(ns.NearestPlace("trainer", "tailoring", nil, 201))').upto == 225


def _two_trainers(lua, rows, here=(0.50, 0.50)):
    """The seed's places set to `rows` (tailoring trainers a few yards apart), the player at `here`."""
    lua.execute("UnitFactionGroup = function() return 'Alliance' end; "
                "FWCS_SEED.places = %s; px, py = %s, %s; ns.NotePlace('auction', '')" % (rows, here[0], here[1]))


# Stormwind's two leatherworkers: one teaches ranks to 75 and recipes to 50,
# the other ranks to 150 and recipes to 150, a few yards apart; a recipe learned at 70 is the second's
OWNER_ROWS = ('{ { 1453, 0.50, 0.50, "trainer", "tailoring", "Near", 75, 50 }, '
              '{ 1453, 0.50, 0.51, "trainer", "tailoring", "Far", 150, 150 } }')


def test_a_recipe_is_taught_by_a_trainer_that_teaches_so_far():
    lua = _game()
    lua.execute(PLACES_GAME)
    def name(*a):
        found = lua.eval("(ns.NearestPlace(%s))" % ", ".join(a))
        return found.name if found else None
    _two_trainers(lua, OWNER_ROWS)
    # a rank at 70 fits both (the lower band comes first), a recipe learned at 70 is the far one's
    assert name('"trainer", "tailoring", nil, 70') == "Near"                            # the rank: as before
    assert name('"trainer", "tailoring", nil, 70, 70') == "Far"                         # the recipe: not the one that teaches to 50
    assert name('"trainer", "tailoring", nil, 70, 51') == "Far" and name('"trainer", "tailoring", nil, 70, 50') == "Near"
    assert name('"trainer", "tailoring", nil, nil, 70') == "Far"                        # no rank asked (the third path's call)
    # within the near one's reach the nearer wins, whichever band it is: the far one is nearer from there
    lua.execute("px, py = 0.50, 0.55")
    assert name('"trainer", "tailoring", nil, 40, 40') == "Far" and name('"trainer", "tailoring", nil, 40') == "Near"
    lua.execute("px, py = 0.50, 0.50")
    assert name('"trainer", "tailoring", nil, 40, 40') == "Near"
    # no recipe level known: today's choice, the lower band
    assert name('"trainer", "tailoring", nil, 70, nil') == "Near"
    # a seed older than the reach (no eighth value): today's choice for every recipe
    _two_trainers(lua, '{ { 1453, 0.50, 0.50, "trainer", "tailoring", "Near", 75 }, { 1453, 0.50, 0.51, "trainer", "tailoring", "Far", 150 } }')
    assert name('"trainer", "tailoring", nil, 70, 70') == "Near" and lua.eval('FWCS_SEED.places[1][8]') is None
    # a newer seed read by the code before it (rank only, the eighth value ignored): the rank choice is unchanged
    assert name('"trainer", "tailoring", nil, 70') == "Near"
    # one trainer without a reach beside one that has: the one with a reach too low is the last resort
    _two_trainers(lua, '{ { 1453, 0.50, 0.50, "trainer", "tailoring", "Known low", 75, 50 }, { 1453, 0.50, 0.60, "trainer", "tailoring", "Unknown", 150 } }')
    assert name('"trainer", "tailoring", nil, 70, 70') == "Unknown"
    # all of them too low: still one to go to, the nearest
    _two_trainers(lua, '{ { 1453, 0.50, 0.60, "trainer", "tailoring", "Low far", 75, 50 }, { 1453, 0.50, 0.51, "trainer", "tailoring", "Low near", 75, 40 } }')
    assert name('"trainer", "tailoring", nil, 70, 70') == "Low near"


def test_a_trainer_seen_teaching_the_recipe_is_the_one_asked_for():
    lua = _game()
    # the shipped seed's trainer rows are safe for an older reader, which looks at the seventh value (a number, else a vendor's
    # items or a quest giver's faction) and at no eighth before 1.8.0: rank reach, reach and spell ids sit where it expects or past it
    assert lua.eval('''(function()
      local n, spelled = 0, 0
      for _, r in ipairs(FWCS_SEED.places) do
        if r[4] == "trainer" then
          if type(r[7]) ~= "number" and r[7] ~= nil then return -1 end
          if type(r[8]) ~= "number" and r[8] ~= nil then return -2 end
          if r[9] ~= nil then
            if type(r[9]) ~= "table" then return -3 end
            for _, id in ipairs(r[9]) do if type(id) ~= "number" then return -4 end end
            spelled = spelled + 1
          end
          n = n + 1
        end
      end
      return spelled > 0 and n or 0
    end)()''') > 100
    lua.execute(PLACES_GAME)

    def name(*a):
        found = lua.eval("(ns.NearestPlace(%s))" % ", ".join(a))
        return found.name if found else None
    rows = ('{ { 1453, 0.50, 0.50, "trainer", "tailoring", "Near", 150, 150, { 11, 12 } }, '
            '{ 1453, 0.50, 0.60, "trainer", "tailoring", "Far", 150, 150, { 12, 13 } }, '
            '{ 1453, 0.50, 0.52, "trainer", "tailoring", "Unlisted", 150, 150 } }')
    _two_trainers(lua, rows)
    assert name('"trainer", "tailoring", nil, 70, 70, 13') == "Far"          # only the far one is seen teaching 13
    assert name('"trainer", "tailoring", nil, 70, 70, 12') == "Near"         # both teach 12: the nearer
    assert name('"trainer", "tailoring", nil, 70, 70, 99') == "Near"         # nobody known to: the reach, then the nearer (Rule A)
    assert name('"trainer", "tailoring", nil, 70, 70') == "Near" and name('"trainer", "tailoring", nil, 70, 70, nil') == "Near"
    # a teacher is asked whatever its rank band (ranks to 75, the recipe at 140 beyond its rank reach)
    _two_trainers(lua, '{ { 1453, 0.50, 0.50, "trainer", "tailoring", "Rank 75", 75, 150, { 5 } }, { 1453, 0.50, 0.51, "trainer", "tailoring", "Other", 150, 150 } }')
    assert name('"trainer", "tailoring", nil, 120, 120, 5') == "Rank 75"
    assert name('"trainer", "tailoring", nil, 120, 120') == "Other"          # without the spell: the band that fits
    # the seed's row read by the code with no spells: the same rows without the ninth value
    _two_trainers(lua, '{ { 1453, 0.50, 0.50, "trainer", "tailoring", "Rank 75", 75, 150 }, { 1453, 0.50, 0.51, "trainer", "tailoring", "Other", 150, 150 } }')
    assert name('"trainer", "tailoring", nil, 120, 120, 5') == "Other"


def test_the_trainers_window_gives_the_players_own_note_a_reach():
    lua = _game()
    lua.execute(PLACES_GAME)
    lua.execute('GetTrainerServiceSkillReq = function(i) return skillreq[i], levels[i] end')
    # a rank training among the services is no recipe: its skill is not the reach
    lua.execute('levels = { 40, 125, 240 }; services = { "Brown Linen Vest", "White Linen Shirt", "Expert Tailoring" }; '
                'skillreq = { "Tailoring", "Tailoring", "Tailoring" }; px, py = 0.5, 0.5; Fire("TRAINER_SHOW")')
    p = lua.eval('(ns.NearestPlace("trainer", "tailoring"))')
    assert p.reach == 125 and p.upto == 225
    # a visit with the list filtered shows fewer recipes: the reach is the union, it does not fall
    lua.execute('levels = { 40, 240 }; services = { "Brown Linen Vest", "Expert Tailoring" }; skillreq = { "Tailoring", "Tailoring" }; Fire("TRAINER_SHOW")')
    assert lua.eval('(ns.NearestPlace("trainer", "tailoring"))').reach == 125
    # and a note with that reach is passed over for a recipe above it, as the seed's is
    lua.execute("UnitFactionGroup = function() return 'Alliance' end; "
                "FWCS_SEED.places = { { 1453, 0.50, 0.90, 'trainer', 'tailoring', 'Seeded', 150, 150 } }; ns.NotePlace('auction', '')")
    assert lua.eval('(ns.NearestPlace("trainer", "tailoring", nil, 100, 100))').name == "Thrallson"
    assert lua.eval('(ns.NearestPlace("trainer", "tailoring", nil, 100, 130))').name == "Seeded"


def test_the_learn_verdict_points_at_a_trainer_that_teaches_the_recipe():
    """The two-leatherworkers case through the verdict: the arrow for "Learn ... first" goes to the
    nearest trainer that may teach the recipe, not the lower band whose recipes stop short of it."""
    lua = _game()
    lua.execute(PLACES_GAME)
    lua.execute('''
      crafted, learned, reqs = {}, { [2963] = true, [2393] = true, [2385] = false }, {}
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 197, skillLevel = skill } end,
        GetRecipeInfo = function(id) return { recipeID = id, learned = learned[id] or false } end,
        GetRecipeRequirements = function(id) return reqs[id] or {} end,
        CraftRecipe = function(id, n) table.insert(crafted, { id, n }) end,
        StopRecipeRepeat = function() end,
      }
      selected = 2393
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button"),
                                            SchematicForm = { GetRecipeInfo = function() return { recipeID = selected } end } } }
      skill = 51
      bags[0] = { { 2996, 36 }, { 2320, 12 } }
      map = 1411                           -- Orgrimmar side: the character is the stand-in game's Horde
      Fire("TRADE_SKILL_SHOW")
    ''')
    step = lua.eval('ForeverWowCraftMake.verdict.text')
    assert step == "Learn Brown Linen Vest first"
    lua.execute('FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps[3].at = { 50, 55, 65, 75 }')      # the vests are learned at 50 (a step of the route says so)
    learn = lua.eval('FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps[3].at[1]')
    frm = lua.eval('FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps[3].from')

    def points_at(rows):
        lua.execute("FWCS_SEED.places = %s; px, py = 0.50, 0.50; ns.NotePlace('auction', ''); Fire('BAG_UPDATE_DELAYED')" % rows)
        return lua.eval("ForeverWowCraftMake.verdict.tip")[len(lua.eval("ForeverWowCraftMake.verdict.tip"))].split(": ")[-1].split(",")[0]
    # the near one's recipes stop below the one to learn, the far one's reach it, ranks to 75 and 150 both fit the step
    assert frm <= 75
    short, enough = learn - 1, learn
    near_first = '{ { 1411, 0.50, 0.51, "trainer", "tailoring", "Near", 75, %d }, { 1411, 0.50, 0.55, "trainer", "tailoring", "Far", 150, %d } }'
    assert points_at(near_first % (short, enough)) == "Far"
    assert points_at(near_first % (enough, enough)) == "Near"                       # within its reach: the nearer
    assert points_at('{ { 1411, 0.50, 0.51, "trainer", "tailoring", "Near", 75 }, { 1411, 0.50, 0.55, "trainer", "tailoring", "Far", 150 } }') == "Near"   # an older seed: as before
    # both reach the level, only the farther is seen teaching this very recipe (the seed's ninth value, spell ids): it is the one
    spell = lua.eval('FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps[3].spell')
    both = '{ { 1411, 0.50, 0.51, "trainer", "tailoring", "Near", 75, 150, { 111 } }, { 1411, 0.50, 0.55, "trainer", "tailoring", "Far", 150, 150, { %d, 222 } } }'
    assert points_at(both % spell) == "Far"
    assert points_at(both % 333) == "Near"                                          # none known to teach it: the reach, then the nearer
    # a trainer that teaches it with no rank reach or recipe reach to speak of still wins (nil reach, unsaid rank)
    assert points_at('{ { 1411, 0.50, 0.51, "trainer", "tailoring", "Near", 75, 150 }, { 1411, 0.50, 0.55, "trainer", "tailoring", "Far", nil, nil, { %d } } }' % spell) == "Far"
    # the step has no spell id: Rule A as before
    lua.execute('FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps[3].spell = nil')
    assert points_at(both % spell) == "Near"


SPECIAL = 249713


def test_a_special_teacher_is_never_a_trainer_place():
    """The seed's special teachers (by creature id: a quest or a level first, 10 Nov 2026) are not
    noted as trainers, and a note made before is passed over, matched by the seed's name or by the
    client's own for that id; what such a teacher teaches is still kept for the helper as before."""
    lua = _game()
    lua.execute(PLACES_GAME + "FWCS_SEED.special = nil")                                # a seed older than the list, first
    places = lambda: [dict(p) for p in lua.eval("FWCS_DB.__places").values()]  # noqa: E731
    # an ordinary trainer noted far off, and two notes made before the list came: one by the
    # seed's (English) name, one by a client's own name that the trainers kept give for the id
    lua.execute('px, py = 0.50, 0.90; ns.NotePlace("trainer", "tailoring", { name = "Ordinary" }); '
                'px, py = 0.50, 0.60; ns.NotePlace("trainer", "tailoring", { name = "Odd Child" }); '
                'px, py = 0.50, 0.70; ns.NotePlace("trainer", "tailoring", { name = "Enfant bizarre" }); px, py = 0.50, 0.50')
    assert lua.eval('(ns.NearestPlace("trainer", "tailoring"))').name == "Odd Child"        # a seed with no list: as before
    lua.execute('FWCS_SEED.special = { [%d] = "Odd Child" }; ns.NotePlace("auction", "")' % SPECIAL)   # (a note: the list of every place made again)
    assert lua.eval('(ns.NearestPlace("trainer", "tailoring"))').name == "Enfant bizarre"   # the English name passed over; the French not yet known
    lua.execute('FWCS_DB.__trainers = { [%d] = { name = "Enfant bizarre", teaches = {} } }; ns.NotePlace("auction", "")' % SPECIAL)
    assert lua.eval('(ns.NearestPlace("trainer", "tailoring"))').name == "Ordinary"
    assert len(places()) == 4                                                              # passed over, not deleted
    # met: no place noted, and its window is kept for the helper as any trainer's
    lua.execute('FWCS_DB.__trainers = nil; px, py = 0.40, 0.50; UnitName = function() return "Enfant bizarre" end; '
                'function UnitGUID(unit) return "Creature-0-4170-0-10-%d-000057A14C" end; '
                'services = { "White Linen Shirt" }; skillreq = { "Tailoring" }; GetTrainerServiceSkillReq = function(i) return skillreq[i], 1 end; '
                'Fire("TRAINER_SHOW")' % SPECIAL)
    assert len(places()) == 4 and lua.eval('(ns.NearestPlace("trainer", "tailoring"))').name == "Ordinary"
    t = lua.eval("FWCS_DB.__trainers[%d]" % SPECIAL)
    assert t.name == "Enfant bizarre" and t.skill == "Tailoring" and dict(t.teaches) == {"White Linen Shirt": 1}
    # a client with no GUID keys the teacher by its name: the seed's name says it is one
    lua.execute('UnitGUID = nil; UnitName = function() return "Odd Child" end; px = 0.30; Fire("TRAINER_SHOW")')
    assert len(places()) == 4 and lua.eval('FWCS_DB.__trainers["Odd Child"].skill') == "Tailoring"
    # an ordinary trainer is noted as ever
    lua.execute('UnitName = function() return "Thrallson" end; px = 0.20; Fire("TRAINER_SHOW")')
    assert len(places()) == 5 and places()[4]["name"] == "Thrallson"


# ---- what the list and the arrow serve: a profession the character has --------------------------------
def test_the_list_and_the_arrow_serve_only_a_profession_the_character_has():
    lua = _game()
    lua.execute(PLACES_GAME)
    lua.execute('C_Item.GetItemCount = GetItemCount; GetItemCount = nil; skill = 44; bags[0] = {}')
    # the character is a tailor: the list is tailoring's, and so is the profession served
    assert lua.eval("ns.OwnProfession()") == "tailoring" and lua.eval("ns.craft.Shopping().title").startswith("White Linen Shirt")
    # a cook too, nothing picked or shown: the primary profession is served, not the secondary that sorts first
    lua.execute('GetNumSkillLines = function() return 3 end; GetSkillLineInfo = function(i) if i == 1 then return "Professions", true end '
                'if i == 2 then return "Cooking", false, false, 10 end return "Tailoring", false, false, skill end; ns.inv.NoteSkills()')
    assert lua.eval("ns.inv.Char().skills[185]") == 10 and lua.eval("ns.OwnProfession()") == "tailoring"
    # the window's pick is a profession the character does not have: the window may show it, nothing is made or bought for it
    # (the arrow says to learn it, and the list is empty: test_arrow_for_a_profession_not_learned)
    lua.execute('ns.inv.Char().picked = "enchanting"')
    assert lua.eval("ns.ChosenProfession()") == "enchanting" and lua.eval("ns.OwnProfession()") == "tailoring"
    assert lua.eval("#ns.craft.Shopping()") == 0
    lua.execute('ns.inv.Char().picked = "tailoring"')
    assert lua.eval("ns.craft.Shopping().title").startswith("White Linen Shirt")
    # tailoring unlearned (no skill line): nothing is served, and the list is empty rather than a route from skill 1
    lua.execute('GetSkillLineInfo = function() return "Professions", true end; ns.inv.Char().picked = "tailoring"; ns.inv.NoteSkills()')
    assert lua.eval("ns.OwnProfession()") is None and lua.eval("#ns.craft.Shopping()") == 0
    # the button's last profession is checked the same way
    lua.execute('ns.inv.Char().making = "tailoring"')
    assert lua.eval("#ns.craft.Shopping()") == 0


# ---- the buying first, the scan after -----------------------------------------------------------------
def test_the_snapshot_by_itself_waits_while_the_shopping_list_has_buying_to_do():
    lua = _game()
    lua.execute(PLACES_GAME)
    # the house open with the list up (the cloth to buy here), the bar hidden (so the snapshot
    # is taken by itself), the cooldown over; the house's search calls as the shop test has them
    lua.execute('''
      C_Item.GetItemCount = GetItemCount; GetItemCount = nil
      C_AuctionHouse.MakeItemKey = function(item) return { itemID = item } end
      C_AuctionHouse.GetItemKeyInfo = function(key) return { isCommodity = true } end
      C_AuctionHouse.IsThrottledMessageSystemReady = function() return true end
      C_AuctionHouse.SendSearchQuery = function(key) end
      C_AuctionHouse.ReplicateItems = function() end
      AuctionHouseFrame = CreateFrame("Frame"); AuctionHouseFrame.shown = true
      FWCS_FRESH = {}; skill = 44; bags[0] = { { 2589, 4 } }
      Fire("AUCTION_HOUSE_SHOW")
    ''')
    assert lua.eval("ForeverWowCraftShop.shown") is True and lua.eval("ns.ShoppingBusy()") is True
    started = lambda: any("full AH snapshot requested" in p for p in lua.eval("printed").values())  # noqa: E731
    lua.execute("RunTimers()")                                                 # a second after the house opened: the list is busy
    assert not started()
    lua.execute("RunTimers()")                                                 # and two seconds later still
    assert not started() and len(lua.eval("timers")) == 1
    # the cloth had: nothing left to buy here, the snapshot starts at the next look
    lua.execute('bags[0] = { { 2589, 14 } }; Fire("BAG_UPDATE_DELAYED")')
    assert lua.eval("ns.ShoppingBusy()") is False
    lua.execute("RunTimers()")
    assert started()
    # the list closed counts the same; and a vendor's row, or one nobody lists, is no buying to do here
    lua.execute('bags[0] = { { 2589, 4 } }; Fire("AUCTION_HOUSE_CLOSED"); Fire("AUCTION_HOUSE_SHOW")')
    assert lua.eval("ns.ShoppingBusy()") is True
    lua.execute("ForeverWowCraftShop:Hide()")
    assert lua.eval("ns.ShoppingBusy()") is False
    lua.execute('Fire("AUCTION_HOUSE_CLOSED")')


# ---- the arrow's switch in the window ------------------------------------------------------------------
def test_the_window_has_a_box_that_turns_the_arrow_off_and_on():
    lua = _game()
    lua.execute('SlashCmdList.FOREVERWOWCRAFT("")')
    assert lua.eval("ForeverWowCraftArrowBox.shown") is True and lua.eval("ForeverWowCraftArrowBox.label.text") == "Arrow"
    assert lua.eval("ns.Settings().arrow") is None                                   # on, as the addon comes
    said = int(lua.eval("#printed"))                                                 # the box shows the switch: nothing in chat (1.9.0)
    lua.execute('ForeverWowCraftArrowBox.GetChecked = function() return false end; ForeverWowCraftArrowBox.scripts.OnClick(ForeverWowCraftArrowBox)')
    assert lua.eval("ns.Settings().arrow") is False and int(lua.eval("#printed")) == said
    lua.execute('ForeverWowCraftArrowBox.GetChecked = function() return true end; ForeverWowCraftArrowBox.scripts.OnClick(ForeverWowCraftArrowBox)')
    assert lua.eval("ns.Settings().arrow") is None and int(lua.eval("#printed")) == said
    # the command and the box are one switch: the box follows the command at the next draw
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("arrow off"); ForeverWowCraftArrowBox.SetChecked = function(s, on) s.checked = on end; '
                'SlashCmdList.FOREVERWOWCRAFT(""); SlashCmdList.FOREVERWOWCRAFT("")')         # closed and opened again: drawn again
    assert lua.eval("ForeverWowCraftArrowBox.checked") is False


# ---- a snapshot lost with the window is let go when the house opens again -----------------------------
def test_a_snapshot_awaited_when_the_house_closes_is_let_go_when_it_opens_again():
    lua = _game()
    lua.execute(PLACES_GAME)
    lua.execute('''
      C_Item.GetItemCount = GetItemCount; GetItemCount = nil
      C_AuctionHouse.MakeItemKey = function(item) return { itemID = item } end
      C_AuctionHouse.GetItemKeyInfo = function(key) return { isCommodity = true } end
      C_AuctionHouse.IsThrottledMessageSystemReady = function() return true end
      C_AuctionHouse.SendSearchQuery = function(key) end
      replicated, shift = 0, false
      C_AuctionHouse.ReplicateItems = function() replicated = replicated + 1 end
      function IsShiftKeyDown() return shift end
      AuctionHouseFrame = CreateFrame("Frame"); AuctionHouseFrame.shown = true
      FWCS_FRESH = {}; skill = 44; bags[0] = { { 2589, 14 } }
      Fire("AUCTION_HOUSE_SHOW"); RunTimers()
    ''')
    assert lua.eval("replicated") == 1 and lua.eval("ns.scanner.Running()") is True
    assert lua.eval("ForeverWowCraftAHButton.text") == "Scanning..."
    # closed before the server answered, opened again: the wait is let go at once, the cooldown
    # shown from the ask (not two minutes of "Scanning..." first), no second ask by itself
    lua.execute('Fire("AUCTION_HOUSE_CLOSED"); Fire("AUCTION_HOUSE_SHOW"); RunTimers()')
    assert "the snapshot awaited was lost with the window" in lua.eval("printed[#printed]") and "shift" not in lua.eval("printed[#printed]").lower()
    assert lua.eval("replicated") == 1 and lua.eval("ns.scanner.Running()") is False
    assert abs(lua.eval("FWCS_DB.__ui.lastFullRefused") - lua.eval("time()")) <= 1
    assert re.match(r"\|cff808080Prices in 1[45]:\d\d\|r$", lua.eval("ForeverWowCraftAHButton.text"))
    # the first ask's timers fire later: they belong to the ask let go, and change nothing
    lua.execute("RunTimers()")
    assert lua.eval("ns.scanner.Running()") is False and lua.eval("replicated") == 1
    # a shift-click past the cooldown is no more; the command, for a test, still tries sooner
    lua.execute("shift = true; ForeverWowCraftAHButton.scripts.OnClick(ForeverWowCraftAHButton)")
    assert lua.eval("replicated") == 1 and lua.eval("ns.scanner.Running()") is False
    lua.execute('shift = false; SlashCmdList.FOREVERWOWCRAFTSCANNER("full force")')
    assert lua.eval("replicated") == 2 and lua.eval("ns.scanner.Running()") is True
    lua.execute('Fire("AUCTION_HOUSE_CLOSED")')


# ---- the freshness gate: no scan box while the house's newest scan is fresh --------------------------
def test_the_scan_box_is_not_offered_while_the_house_was_scanned_lately_by_anyone():
    lua = _game()
    lua.execute(PLACES_GAME)
    box = lambda: lua.eval('rawget(ForeverWowCraftScannerStatus, "mode")')  # noqa: E731
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("bar")')                  # the stand-in keeps the bar hidden: shown here
    assert lua.eval("printed[#printed]").endswith("the scanner's bar is shown (FULL / SCAN / SAVE)")
    # nothing from the pipe: the box every time
    lua.execute('FWCS_FRESH = {}; Fire("AUCTION_HOUSE_SHOW")')
    assert box() == "scan"
    # the house's newest scan is fresh, told lately: no box this visit; /fwcs offer brings it
    lua.execute('FWCS_FRESH = { written = time() - 60, fresh = 600, houses = { Stonespine = { Horde = { newest = time() - 120 } } } }; '
                'Fire("AUCTION_HOUSE_CLOSED"); Fire("AUCTION_HOUSE_SHOW")')
    assert box() is None
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("offer")')
    assert box() == "scan" and lua.eval("printed[#printed]").endswith("the FULL / SCAN box is offered this visit")
    # decided once a visit: the scan going stale meanwhile changes nothing until the house is opened again
    lua.execute('Fire("AUCTION_HOUSE_CLOSED"); Fire("AUCTION_HOUSE_SHOW")')
    assert box() is None
    lua.execute('FWCS_FRESH.houses.Stonespine.Horde.newest = time() - 700; Fire("BAG_UPDATE_DELAYED")')
    assert box() is None
    lua.execute('Fire("AUCTION_HOUSE_CLOSED"); Fire("AUCTION_HOUSE_SHOW")')
    assert box() == "scan"
    # told long ago (the helper not running): the freshness is not trusted, the box shows
    lua.execute('FWCS_FRESH.written = time() - 7200; FWCS_FRESH.houses.Stonespine.Horde.newest = time() - 60; Fire("AUCTION_HOUSE_CLOSED"); Fire("AUCTION_HOUSE_SHOW")')
    assert box() == "scan"
    # away from the house, /fwcs offer says when it was scanned and whether the box would show
    lua.execute('FWCS_FRESH.written = time() - 60; Fire("AUCTION_HOUSE_CLOSED"); SlashCmdList.FOREVERWOWCRAFTSCANNER("offer")')
    assert "Stonespine (Horde) was last scanned by anyone 1 min ago: fresh for 9 min more, so no box until then" in lua.eval("printed[#printed]")
    # the house of a faction the pipe did not name falls to the realm's unnamed one; another realm: every time
    lua.execute('FWCS_FRESH.houses.Stonespine = { [""] = { newest = time() - 10 } }; Fire("AUCTION_HOUSE_SHOW")')
    assert box() is None
    lua.execute('Fire("AUCTION_HOUSE_CLOSED"); FWCS_FRESH.houses = { Elsewhere = { Horde = { newest = time() - 10 } } }; Fire("AUCTION_HOUSE_SHOW")')
    assert box() == "scan"
    lua.execute('Fire("AUCTION_HOUSE_CLOSED")')


def test_the_shopping_list_goes_on_during_a_full_snapshot_once_the_house_is_free():
    lua = _game()
    lua.execute(PLACES_GAME)
    # the house open with the list up and a snapshot started by hand; the house not free (the
    # client's throttled message system) until the test says so
    lua.execute('''
      C_Item.GetItemCount = GetItemCount; GetItemCount = nil
      searched, started, ready = {}, {}, false
      C_AuctionHouse.MakeItemKey = function(item) return { itemID = item } end
      C_AuctionHouse.GetItemKeyInfo = function(key) return { isCommodity = true } end
      C_AuctionHouse.IsThrottledMessageSystemReady = function() return ready end
      C_AuctionHouse.SendSearchQuery = function(key) table.insert(searched, key.itemID) end
      C_AuctionHouse.GetNumCommoditySearchResults = function(item) return item == 2589 and 3 or 0 end
      C_AuctionHouse.GetCommoditySearchResultInfo = function(item, i) return { quantity = 4 } end
      C_AuctionHouse.StartCommoditiesPurchase = function(item, n) table.insert(started, { item, n }) end
      C_AuctionHouse.ReplicateItems = function() end
      AuctionHouseFrame = CreateFrame("Frame"); AuctionHouseFrame.shown = true
      FWCS_FRESH = {}; skill = 44; bags[0] = { { 2589, 4 } }
      Fire("AUCTION_HOUSE_SHOW")
      SlashCmdList.FOREVERWOWCRAFTSCANNER("full force")
      table.remove(timers); table.remove(timers)      -- the snapshot's own patience and timeout, queued last: not run here
    ''')
    shop = lambda path: lua.eval("ForeverWowCraftShop." + path)  # noqa: E731
    said = lambda text: any(text in p for p in lua.eval("printed").values())  # noqa: E731
    click = lambda: lua.execute("ForeverWowCraftShop.rows[1].buy.scripts.OnClick(ForeverWowCraftShop.rows[1].buy)")  # noqa: E731
    assert lua.eval("ns.scanner.Snapshot()") is True and said("full AH snapshot requested")
    # the list's search of the cloth waits for the house, says so once, and keeps waiting
    lua.execute("RunTimers()")
    assert shop("rows[1].status.text") == "waiting for the house..." and shop("notice.text") == "The house is answering the price snapshot: the list goes on when it is free."
    assert not said("the house is answering")                                                # on the list, not in chat (1.9.0)
    assert list(lua.eval("searched").values()) == []
    lua.execute("RunTimers()")
    once = lambda text: sum(text in p for p in lua.eval("printed").values())  # noqa: E731
    assert shop("rows[1].status.text") == "waiting for the house..." and once("the house is answering the snapshot") == 0
    click()                                                                                  # a click meanwhile: told, nothing sent
    assert "the row says Buy when it is free" in shop("notice.text") and len(lua.eval("started")) == 0
    # the house free (the snapshot answered, or refused): the search goes, the wait is told
    lua.execute("ready = true; RunTimers()")
    assert list(lua.eval("searched").values()) == [2589] and shop("rows[1].status.text") == "searching..."
    assert shop("notice.text") == "The house is free again after 0 s: the list goes on."
    lua.execute('Fire("COMMODITY_SEARCH_RESULTS_UPDATED", 2589)')
    assert shop("rows[1].buy.text") == "Buy 10"
    # a buy while the house is busy again is held back; free, it goes, the snapshot still running
    lua.execute("ready = false")
    click()
    assert shop("notice.text") == "The house is busy answering the price snapshot: a moment, then click again." and len(lua.eval("started")) == 0
    lua.execute("ready = true")
    click()
    assert [list(r.values()) for r in lua.eval("started").values()] == [[2589, 10]] and lua.eval("ns.scanner.Running()") is True
    lua.execute('Fire("AUCTION_HOUSE_CLOSED")')


def test_a_snapshot_already_answered_is_read_on_after_the_house_closes():
    lua = _game()
    lua.execute(PLACES_GAME)
    # a snapshot by hand, answered with 600 auctions (read 500 a frame), every one 5 of the
    # cloth for 50c: the count is the 3rd of GetReplicateItemInfo's values, the buyout the 10th,
    # the item the 17th
    lua.execute('''
      FrameUtil = { RegisterFrameForEvents = function(f, evs) for _, e in ipairs(evs) do f:RegisterEvent(e) end end,
                    UnregisterFrameForEvents = function(f, evs) for _, e in ipairs(evs) do f:UnregisterEvent(e) end end }
      C_AuctionHouse.ReplicateItems = function() end
      listed = 600
      C_AuctionHouse.GetNumReplicateItems = function() return listed end
      C_AuctionHouse.GetReplicateItemInfo = function(i)
        return "Linen Cloth", nil, 5, nil, nil, nil, nil, nil, nil, 50, nil, nil, nil, nil, nil, nil, 2589, true
      end
      AuctionHouseFrame = CreateFrame("Frame"); AuctionHouseFrame.shown = true
      FWCS_FRESH = {}
      Fire("AUCTION_HOUSE_SHOW")
      SlashCmdList.FOREVERWOWCRAFTSCANNER("full force")
      table.remove(timers); table.remove(timers)      -- the snapshot's own patience and timeout: not run here
      Fire("REPLICATE_ITEM_LIST_UPDATE")
    ''')
    said = lambda text: any(text in p for p in lua.eval("printed").values())  # noqa: E731
    assert lua.eval("ns.scanner.Running()") is True and lua.eval("ns.scanner.Dirty()") is False
    # the house closes with 500 of the 600 read: the reading goes on, and ends with the record
    lua.execute('Fire("AUCTION_HOUSE_CLOSED")')
    assert lua.eval("ns.scanner.Running()") is True and not said("closed while the snapshot is read")       # nothing in chat for it (8 Nov 2026)
    lua.execute("RunTimers()")
    assert lua.eval("ns.scanner.Running()") is False and lua.eval("ns.scanner.Dirty()") is True
    # SAVE: a secure button over the bar with a macro of its own, /reload, shown with the save mode (Forever's
    # client lets no addon call ReloadUI, 6 Nov 2026); gone again when the bar is something else
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("bar"); ns.scanner.Refresh()')
    assert lua.eval("printed[#printed]").endswith("the scanner's bar is shown (FULL / SCAN / SAVE)")
    assert lua.eval('rawget(ForeverWowCraftScannerStatus, "mode")') == "save" and lua.eval("ForeverWowCraftScannerSave.shown") is True
    assert "SecureActionButtonTemplate" in lua.eval("ForeverWowCraftScannerSave.template")
    assert lua.eval("ForeverWowCraftScannerSave.attributes.macrotext") == "/reload" and lua.eval("ForeverWowCraftScannerSave.attributes.type") == "macro"
    assert said("the snapshot was read after the auction house closed: that works")
    assert said("snapshot finished") and not said("aborted")
    # the line says what was seen (600 auctions, one queued item priced), not the list's size
    assert said("snapshot finished") and said("600 auctions read, 1 of ") and said(" route items priced.") and not said("items recorded")
    # the list gone with the window (the client cleared it): the reading stops and says so, nothing recorded
    lua.execute('''
      Fire("AUCTION_HOUSE_SHOW")
      SlashCmdList.FOREVERWOWCRAFTSCANNER("full force")
      table.remove(timers); table.remove(timers)
      Fire("REPLICATE_ITEM_LIST_UPDATE")
      Fire("AUCTION_HOUSE_CLOSED")
      listed = 0
      RunTimers()
    ''')
    assert lua.eval("ns.scanner.Running()") is False
    assert said("the auction list went with the window: the snapshot is lost") and said("aborted (the auction list went with the window)")
    # closed before the answer came: the snapshot waits on, and reads the answer when it comes
    lua.execute('''
      Fire("AUCTION_HOUSE_SHOW")
      SlashCmdList.FOREVERWOWCRAFTSCANNER("full force")
      table.remove(timers); table.remove(timers)
      Fire("AUCTION_HOUSE_CLOSED")
    ''')
    assert lua.eval("ns.scanner.Running()") is True and not said("closed while the snapshot is awaited")
    lua.execute('listed = 600; Fire("REPLICATE_ITEM_LIST_UPDATE"); RunTimers()')
    assert lua.eval("ns.scanner.Running()") is False and lua.eval("printed[#printed]").find("snapshot finished") >= 0
    assert not said("aborted (auction house closed)")
    # SAVE in a fight: the secure button is left as it is (a protected frame is neither shown nor hidden in
    # combat), and set as the bar is when the fight ends
    lua.execute("ns.scanner.Refresh()")
    assert lua.eval('rawget(ForeverWowCraftScannerStatus, "mode")') == "save" and lua.eval("ForeverWowCraftScannerSave.shown") is True
    lua.execute('''
      InCombatLockdown = function() return true end
      Fire("AUCTION_HOUSE_SHOW")
      SlashCmdList.FOREVERWOWCRAFTSCANNER("full force")
      table.remove(timers); table.remove(timers)
    ''')
    assert lua.eval("ns.scanner.Running()") is True and lua.eval("ForeverWowCraftScannerSave.shown") is True
    lua.execute('InCombatLockdown = function() return false end; Fire("PLAYER_REGEN_ENABLED")')
    assert lua.eval("ForeverWowCraftScannerSave.shown") is False


# ---- buying at the auction house (Shop.lua) ---------------------------------------------------
def test_the_shopping_list_buys_from_a_vendor_a_stack_a_click():
    lua = _game()
    lua.execute(PLACES_GAME)
    # a merchant selling the thread (10c, singly, five a purchase) and a sword, not the dye;
    # the cloth is had, so the step needs the thread and the dye
    lua.execute('''
      C_Item.GetItemCount = GetItemCount; GetItemCount = nil
      bought = {}
      wares = { 2320, 25 }
      function GetMerchantItemInfo(i) if i == 1 then return "Coarse Thread", "tex", 10, 1, -1, true, true end return "Sword", "tex", 500, 1, -1, true, true end
      function GetMerchantItemMaxStack(i) return 5 end
      function BuyMerchantItem(i, n) table.insert(bought, { i, n }) end
      MerchantFrame = CreateFrame("Frame")
      skill = 44
      bags[0] = { { 2589, 14 } }
      Fire("MERCHANT_SHOW")
    ''')
    shop = lambda path: lua.eval("ForeverWowCraftShop." + path)  # noqa: E731
    plain = lambda path: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", shop(path))  # noqa: E731
    click = lambda i=1: lua.execute(f"ForeverWowCraftShop.rows[{i}].buy.scripts.OnClick(ForeverWowCraftShop.rows[{i}].buy)")  # noqa: E731
    # the list opened with the merchant, docked: the thread with a button for a stack, the dye not here
    assert shop("shown") is True and shop("docked") is True and shop("title.text") == "White Linen Shirt, skill 44 to 51"
    assert shop("rows[1].name.text") == "Coarse Thread" and shop("rows[1].need.text") == "need 7, have 0"
    assert shop("rows[1].buy.text") == "Buy 5" and shop("rows[1].buy.shown") is True and plain("rows[1].status.text") == "50c"
    assert shop("rows[2].name.text") == "Bleach" and shop("rows[2].status.text") == "not here" and shop("rows[2].buy.text") == "At vendor" and shop("rows[2].buy.enabled") is False
    assert "up to a stack a click" in shop("note.text")
    # a click: five bought in one call, the button dead until the bags say; then the two left
    click()
    assert [list(r.values()) for r in lua.eval("bought").values()] == [[1, 5]] and shop("rows[1].buy.enabled") is False
    click()
    assert len(lua.eval("bought")) == 1
    lua.execute('bags[0] = { { 2589, 14 }, { 2320, 5 } }; Fire("BAG_UPDATE_DELAYED")')
    assert shop("rows[2].name.text") == "Bleach"                                        # the merchant's own ware stays first, whatever is missing of the rest
    assert shop("rows[1].need.text") == "need 7, have 5" and shop("rows[1].buy.text") == "Buy 2" and shop("rows[1].buy.enabled") is True and plain("rows[1].status.text") == "20c"
    click(1)
    assert [list(r.values()) for r in lua.eval("bought").values()] == [[1, 5], [1, 2]]
    lua.execute('bags[0] = { { 2589, 14 }, { 2320, 7 } }; Fire("BAG_UPDATE_DELAYED")')
    assert shop("rows[1].name.text") == "Bleach" and shop("rows[1].status.text") == "not here"
    # the merchant closed: the list goes with it; a merchant selling nothing of the step opens none
    lua.execute('Fire("MERCHANT_CLOSED")')
    assert shop("shown") is False
    lua.execute('wares = { 25 }; Fire("MERCHANT_SHOW")')
    assert shop("shown") is False
    # one selling in bundles of five, ten items a call: the seven missing are two bundles, ten
    # items, asked of the game as ten (BuyMerchantItem counts items), for two bundles' price
    lua.execute('wares = { 2324 }; GetMerchantItemInfo = function(i) return "Bleach", "tex", 25, 5, -1, true, true end; GetMerchantItemMaxStack = function() return 10 end; '
                'Fire("MERCHANT_CLOSED"); Fire("MERCHANT_SHOW")')
    assert shop("shown") is True and shop("rows[1].name.text") == "Bleach" and shop("rows[1].buy.text") == "Buy 10" and plain("rows[1].status.text") == "2 x 5, 50c"
    click()
    assert list(lua.eval("bought[3]").values()) == [1, 10]
    lua.execute('Fire("MERCHANT_CLOSED")')


def test_a_ware_sold_in_bundles_is_bought_in_whole_bundles_counted_in_items():
    """BuyMerchantItem(index, quantity) counts items, as Blizzard's own stack-split box calls it: a
    ware sold five at a time is asked for in fives, enough to cover what is missing and no more
    bundles than that; no more than the game's limit a call (GetMerchantItemMaxStack, items) nor
    than the merchant's stock; a ware sold singly is as before."""
    lua = _game()
    lua.execute(PLACES_GAME)
    # the step at 44 needs 14 Linen Cloth, 7 Coarse Thread and the dye; the bags have 2 cloth.
    # The merchant sells the cloth five at a time for 1s a purchase, up to 20 items a call
    lua.execute('''
      C_Item.GetItemCount = GetItemCount; GetItemCount = nil
      bought, stock, limit = {}, -1, 20
      wares = { 2589 }
      function GetMerchantItemInfo(i) return "Linen Cloth", "tex", 100, 5, stock, true, true end
      function GetMerchantItemMaxStack(i) return limit end
      function BuyMerchantItem(i, n) table.insert(bought, { i, n }) end
      MerchantFrame = CreateFrame("Frame")
      skill = 44
      bags[0] = { { 2589, 2 } }
      Fire("MERCHANT_SHOW")
    ''')
    shop = lambda path: lua.eval("ForeverWowCraftShop." + path)  # noqa: E731
    plain = lambda path: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", shop(path))  # noqa: E731
    def cloth():                                         # the cloth's row: the one with more missing comes first
        for i in range(1, 13):
            if shop(f"rows[{i}].entry") is not None and shop(f"rows[{i}].name.text") == "Linen Cloth":
                return i
    click = lambda: lua.execute(f"ForeverWowCraftShop.rows[{cloth()}].buy.scripts.OnClick(ForeverWowCraftShop.rows[{cloth()}].buy)")  # noqa: E731
    calls = lambda: [list(r.values()) for r in lua.eval("bought").values()]  # noqa: E731
    again = lambda: lua.execute('RunTimers(); Fire("MERCHANT_CLOSED"); Fire("MERCHANT_SHOW")')  # noqa: E731   (a purchase's wait let go)
    # 12 missing: three bundles, 15 items, the row says so and the price is three purchases'
    assert shop(f"rows[{cloth()}].name.text") == "Linen Cloth" and shop(f"rows[{cloth()}].need.text") == "need 14, have 2"
    assert shop(f"rows[{cloth()}].buy.text") == "Buy 15" and plain(f"rows[{cloth()}].status.text") == "3 x 5, 3s 00c"
    click()
    assert calls() == [[1, 15]] and shop(f"rows[{cloth()}].buy.enabled") is False and plain(f"rows[{cloth()}].status.text") == "buying 15..."
    # the bags have them: done, nothing more bought
    lua.execute('bags[0] = { { 2589, 17 } }; Fire("BAG_UPDATE_DELAYED")')
    assert cloth() is None and calls() == [[1, 15]]
    # the game's limit a call, 12 items: two bundles (10) a click, the rest on the next once the bags have them
    lua.execute('bags[0] = { { 2589, 2 } }; limit = 12')
    again()
    assert shop(f"rows[{cloth()}].buy.text") == "Buy 10" and plain(f"rows[{cloth()}].status.text") == "2 x 5, 2s 00c"
    click()
    lua.execute('bags[0] = { { 2589, 12 } }; Fire("BAG_UPDATE_DELAYED")')
    assert shop(f"rows[{cloth()}].need.text") == "need 14, have 12" and shop(f"rows[{cloth()}].buy.text") == "Buy 5" and plain(f"rows[{cloth()}].status.text") == "1 x 5, 1s 00c"
    click()
    assert calls() == [[1, 15], [1, 10], [1, 5]]
    # a limit under one bundle (or none said): one bundle a call
    lua.execute('bags[0] = { { 2589, 2 } }; limit = 0')
    again()
    assert shop(f"rows[{cloth()}].buy.text") == "Buy 5"
    # a limited stock, counted in items: 10 left are two bundles; 3 left (short of a bundle) one,
    # which a merchant counting in items refuses (the row takes a click again); none left, sold out
    lua.execute('limit = 20; stock = 10')
    again()
    assert shop(f"rows[{cloth()}].buy.text") == "Buy 10"
    lua.execute('stock = 3')
    again()
    assert shop(f"rows[{cloth()}].buy.text") == "Buy 5"
    lua.execute('stock = 0')
    again()
    assert shop(f"rows[{cloth()}].status.text") == "sold out" and shop(f"rows[{cloth()}].buy.shown") is False
    # a ware sold singly: what is missing, one call, the price of each
    lua.execute('stock = -1; GetMerchantItemInfo = function(i) return "Linen Cloth", "tex", 20, 1, -1, true, true end')
    again()
    assert shop(f"rows[{cloth()}].buy.text") == "Buy 12" and plain(f"rows[{cloth()}].status.text") == "2s 40c"
    lua.execute('bought = {}')
    click()
    assert calls() == [[1, 12]]
    lua.execute('Fire("MERCHANT_CLOSED")')


ENCHANTER = '''
  -- an enchanter at 1: the profession window on Enchanting, whose route's one step (Enchant Bracer,
  -- 7418, a Strange Dust a craft) needs a Runed Copper Rod, which a recipe of the profession (7421)
  -- makes of a Copper Rod (a vendor's) and a Strange Dust
  eskill = 1
  function GetNumSkillLines() return 3 end
  function GetSkillLineInfo(i)
    if i == 1 then return "Professions", true end
    if i == 2 then return "Tailoring", false, false, skill end
    return "Enchanting", false, false, eskill
  end
  C_Item.GetItemCount = GetItemCount; GetItemCount = nil
  Enum.CraftingReagentType = { Basic = 1 }
  rodmet = false
  names = { [7418] = "Enchant Bracer - Minor Health", [7421] = "Runed Copper Rod" }
  learned = { [7418] = true, [7421] = true }
  reqs = { [7418] = function() return { { name = "Runed Copper Rod", met = rodmet, type = 0 } } end }
  crafted = {}
  C_TradeSkillUI = {
    GetBaseProfessionInfo = function() return { professionID = 333, professionName = "Enchanting", skillLevel = eskill } end,
    GetRecipeInfo = function(id) return { recipeID = id, name = names[id], learned = learned[id] or false } end,
    GetRecipeRequirements = function(id) return reqs[id] and reqs[id]() or {} end,
    GetAllRecipeIDs = function() return { 7418, 7421 } end,
    GetRecipeSchematic = function(id)
      if id == 7421 then return { outputItemID = 6218, reagentSlotSchematics = {
        { reagents = { { itemID = 6217 } }, quantityRequired = 1, reagentType = 1 },
        { reagents = { { itemID = 10940 } }, quantityRequired = 1, reagentType = 1 } } } end
    end,
    CraftRecipe = function(id, n) table.insert(crafted, { id, n }) end, StopRecipeRepeat = function() end,
  }
  ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button") } }
  -- a merchant met once sells the Copper Rod, 1s 24c
  known[6217] = "Copper Rod"                -- the client's name of the Copper Rod
  FWCS_DB.__vendors = { ["Creature-0-1-1-1-3346"] = { name = "Kithas", items = { [6217] = { price = 124, stack = 1, n = -1, usable = true } } } }
'''


def test_the_shopping_list_has_what_a_tool_the_route_needs_takes_unless_it_is_had():
    """The route's documents do not say a recipe needs a tool (an enchanter's rod); the client
    does, with the profession open, and what the tool's recipe takes. The shopping lists (the
    step's, at the house and vendors, and the /fwc window's) then have the Copper Rod (a vendor's)
    and the dust it takes, once, before the step, and not when the character has the rod, in the
    bags or in the bank (a player's list left the rod out, 10 Nov 2026)."""
    lua = _game()
    lua.execute(PLACES_GAME)
    lua.execute(ENCHANTER)
    # the panel opened: the route's recipes asked once, the rod's recipe looked up
    lua.execute('Fire("TRADE_SKILL_SHOW")')
    tools = lua.eval("FWCS_DB.__tools")
    assert list(tools.spells[7418].values()) == ["Runed Copper Rod"]
    rod = tools.made["runedcopperrod"]
    assert rod.item == 6218 and rod.spell == 7421 and [list(u.values()) for u in rod.uses.values()] == [[6217, 1], [10940, 1]]
    # the step's list: the 59 dust of the step and the one of the rod, and the Copper Rod from a vendor
    entries = lambda: {e.item: dict(e) for e in lua.eval("ns.craft.Shopping()").values() if lupa.lua_type(e) == "table"}  # noqa: E731
    got = entries()
    assert got[10940]["units"] == 60 and got[10940]["source"] == "ah"
    assert got[6217]["units"] == 1 and got[6217]["source"] == "vendor" and got[6217]["price"] == 124
    assert 6218 not in got                                                  # made, not bought
    # with the panel's button: the bags hold nothing, so the first thing is to buy, the rod's needs with the step's
    tip = [re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", line) for line in lua.eval("ForeverWowCraftMake.verdict.tip").values()]
    assert lua.eval("ForeverWowCraftMake.verdict.text") == "Buy from a vendor (1) and the auction house (1)"
    assert "  1 Copper Rod (have 0), about 1s 24c, from a vendor" in tip and "  60 Strange Dust (have 0), about 30s 00c, at the auction house" in tip
    # the /fwc window: the rod's needs on its list, the rod made on the way, and a word that says so
    lua.execute('FWCS_DB.__chars["Stonespine|Thrallson"].picked = "enchanting"; ns.ToggleWindow()')
    text = re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", lua.eval("AllText()"))
    assert "A tool: the route needs" in text and "from skill 1 and you do not have one: it is made on the way, and what it takes is on the list." in text
    # the dust and the rod's reagents in the bags, the rod not: the rod first, as something made on the way
    lua.execute('bags[0] = { { 10940, 60 }, { 6217, 1 } }; Fire("BAG_UPDATE_DELAYED")')
    assert lua.eval("ForeverWowCraftMake.verdict.text") == "Make 1 Runed Copper Rod" and lua.eval("ForeverWowCraftMake.verdict.spell") == 7421
    # the step's reagents in the bags, the rod's Copper Rod not: bought first (not "make one", which would fail)
    lua.execute('bags[0] = { { 10940, 60 } }; Fire("BAG_UPDATE_DELAYED")')
    assert lua.eval("ForeverWowCraftMake.verdict.text") == "Buy 1 Copper Rod from a vendor"
    # the rod in the bags: nothing of it on any list, and the step is made
    lua.execute('rodmet = true; bags[0] = { { 10940, 59 }, { 6218, 1 } }; Fire("BAG_UPDATE_DELAYED")')
    got = entries()
    assert 6217 not in got and 6218 not in got
    assert lua.eval("ForeverWowCraftMake.verdict.text") == "Make 59 Enchant Bracer - Minor Health"
    lua.execute('bags[0] = { { 6218, 1 } }; Fire("BAG_UPDATE_DELAYED")')
    got = entries()
    assert got[10940]["units"] == 59 and 6217 not in got
    # the rod in the bank: had, so not on the list; at the step, taken from the bank
    lua.execute('rodmet = false; bags[0] = {}; bank[6218] = 1; Fire("BANKFRAME_OPENED"); RunTimers(); Fire("BANKFRAME_CLOSED"); bank[6218] = nil; RunTimers()')
    assert list(lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].items[6218]').values())[1] == 1
    got = entries()
    assert 6217 not in got and got[10940]["units"] == 59
    lua.execute('bags[0] = { { 10940, 59 } }; Fire("BAG_UPDATE_DELAYED")')
    assert lua.eval("ForeverWowCraftMake.verdict.text") == "Take Runed Copper Rod from the bank first"


def test_a_tool_is_got_once_and_again_only_after_a_later_tools_recipe_takes_it():
    """The walk of the route gets each tool once, before the first step that needs it; one that
    a later tool's recipe takes as a reagent (a rod made from an earlier rod) is gone, and got
    again for a step after that needs it. A tool had in `have` is not got; one taken from it is
    counted as used."""
    lua = _game(saved='''
      FWCS_DB = { __tools = { v = 1,
        spells = { [2963] = { "Runed Copper Rod" }, [2393] = { "Runed Silver Rod" }, [2385] = { "Runed Copper Rod", "Runed Silver Rod" } },
        made = { runedcopperrod = { item = 6218, name = "Runed Copper Rod", spell = 7421, uses = { { 6217, 1 }, { 10940, 1 } } },
                 runedsilverrod = { item = 6339, name = "Runed Silver Rod", spell = 7795, uses = { { 6338, 1 }, { 6218, 1 } } } } } }
    ''')
    out = _tailor(lua, 1, {})
    assert out["make"][6218] == 2 and out["make"][6339] == 1            # the copper rod again for the vests, the first one in the silver
    assert out["buy"][6217] == 2 and out["buy"][10940] == 2 and out["buy"][6338] == 1
    assert [dict(t)["item"] for t in lua.eval('ns.Tailor(FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"], 1, {}).tools').values()] == [6218, 6339, 6218]
    assert 6218 not in out["sell"] and 6339 not in out["sell"]           # held, not left to sell
    # the copper rod had: the silver rod takes it, and the vests' is made
    out = _tailor(lua, 1, {6218: 1})
    assert out["make"][6218] == 1 and out["buy"][6217] == 1 and out["used"][6218] == 1
    # both had: nothing of either
    out = _tailor(lua, 1, {6218: 1, 6339: 1})
    assert 6218 not in out["make"] and 6339 not in out["make"] and 6217 not in out["buy"] and 6338 not in out["buy"]
    # from 51 on, only the vests: both rods, the copper one twice (once into the silver)
    out = _tailor(lua, 51, {})
    assert out["make"][6218] == 2 and out["make"][6339] == 1


def test_the_shopping_list_buys_at_the_auction_house_a_click_and_a_confirm_each():
    lua = _game()
    lua.execute(PLACES_GAME)
    # the house's buying calls, recorded; every reagent is a commodity. The bags are counted as
    # Forever's client has it: C_Item.GetItemCount, and no GetItemCount global
    lua.execute('''
      C_Item.GetItemCount = GetItemCount; GetItemCount = nil
      searched, started, confirmed = {}, {}, {}
      C_AuctionHouse.MakeItemKey = function(item) return { itemID = item } end
      C_AuctionHouse.GetItemKeyInfo = function(key) return { isCommodity = true } end
      C_AuctionHouse.IsThrottledMessageSystemReady = function() return true end
      C_AuctionHouse.SendSearchQuery = function(key) table.insert(searched, key.itemID) end
      C_AuctionHouse.GetNumCommoditySearchResults = function(item) return item == 2589 and 3 or 0 end
      qty = 4
      C_AuctionHouse.GetCommoditySearchResultInfo = function(item, i) return { quantity = qty } end
      C_AuctionHouse.StartCommoditiesPurchase = function(item, n) table.insert(started, { item, n }) end
      C_AuctionHouse.ConfirmCommoditiesPurchase = function(item, n) table.insert(confirmed, { item, n }) end
      AuctionHouseFrame = CreateFrame("Frame")
      -- the character is a tailor at 44 with 4 of the 14 cloth; the window shows tailoring
      skill = 44
      bags[0] = { { 2589, 4 } }
      Fire("AUCTION_HOUSE_SHOW")
    ''')
    shop = lambda path: lua.eval("ForeverWowCraftShop." + path)  # noqa: E731
    plain = lambda path: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", shop(path))  # noqa: E731
    click = lambda: lua.execute("ForeverWowCraftShop.rows[1].buy.scripts.OnClick(ForeverWowCraftShop.rows[1].buy)")  # noqa: E731
    # the list opened with the house, docked, the step's needs less the bags; the cloth searched ahead
    assert shop("shown") is True and shop("docked") is True
    assert shop("title.text") == "White Linen Shirt, skill 44 to 51"
    assert shop("rows[1].name.text") == "Linen Cloth" and shop("rows[1].need.text") == "need 14, have 4"
    assert shop("rows[2].from.text") == " \u00b7 vendor" and shop("rows[2].buy.text") == "At vendor" and shop("rows[2].buy.enabled") is False
    assert list(lua.eval("searched").values()) == [2589] and shop("rows[1].status.text") == "searching..."
    lua.execute('Fire("COMMODITY_SEARCH_RESULTS_UPDATED", 2589)')
    assert plain("rows[1].status.text") == "about 3s 00c" and shop("rows[1].buy.text") == "Buy 10" and shop("rows[1].buy.shown") is True
    # Buy 10, a click: the price asked for the 10 missing (a hardware event: never from an event handler)
    assert lua.eval("started[1]") is None
    click()
    assert [list(r.values()) for r in lua.eval("started").values()] == [[2589, 10]]
    assert shop("rows[1].buy.text") == "..." and len(lua.eval("started")) == 1
    click()                                                                                  # a click while the house prices: nothing more asked
    assert len(lua.eval("started")) == 1
    # the house silent (a call the client refused): given up after a while, the row takes a click again
    lua.execute('local f = table.remove(timers); f()')                                       # the give-up timer, queued last
    assert shop("rows[1].status.text") == "the house did not answer" and shop("rows[1].buy.enabled") is True and shop("rows[1].buy.text") == "Buy 10"
    click()
    lua.execute('Fire("COMMODITY_PRICE_UPDATED", 35, 350)')
    assert plain("rows[1].status.text") == "10 for 3s 50c (35c each)" and shop("rows[1].buy.text") == "Confirm" and shop("rows[1].buy.enabled") is True
    # Confirm, a click: bought, the button dead until the house says so; the bags then say done
    click()
    assert [list(r.values()) for r in lua.eval("confirmed").values()] == [[2589, 10]] and shop("rows[1].buy.enabled") is False
    click()                                                                                  # a second click buys nothing more
    assert len(lua.eval("confirmed")) == 1
    lua.execute('Fire("COMMODITY_PURCHASE_SUCCEEDED")')
    assert shop("rows[1].status.text") == "bought" and shop("rows[1].buy.enabled") is False and shop("rows[1].buy.text") == "Bought"
    # the bags not yet caught up: the row stays bought, its button dead, through a relabel
    lua.execute('Fire("BAG_UPDATE_DELAYED")')
    assert shop("rows[1].status.text") == "bought" and shop("rows[1].buy.enabled") is False
    # the bags changed: the list is the step's needs again, and the cloth, had, is off it
    lua.execute('bags[0] = { { 2589, 14 } }; Fire("BAG_UPDATE_DELAYED")')
    assert shop("rows[1].name.text") == "Coarse Thread" and shop("rows[1].need.text") == "need 7, have 0" and shop("rows[1].buy.text") == "At vendor" and shop("rows[1].buy.enabled") is False
    # the skill moved on with no skill event (as a vendor sale moves the bags): the bags' change alone
    # takes the list to the next step's needs, and back
    lua.execute('skill = 51; Fire("BAG_UPDATE_DELAYED")')
    assert shop("title.text") == "Brown Linen Vest, skill 51 to 60"
    lua.execute('skill = 44; Fire("BAG_UPDATE_DELAYED")')
    assert shop("title.text") == "White Linen Shirt, skill 44 to 51"
    # a window on a profession this character does not have (another player's enchanting, linked in chat): the Make
    # button says so, nothing follows it, the list stays tailoring's (a player was sent to train enchanting, 8 Nov 2026)
    lua.execute('''
      C_TradeSkillUI = { GetBaseProfessionInfo = function() return { professionID = 333, professionName = "Enchanting", skillLevel = 1 } end,
                         GetRecipeInfo = function() return { learned = true } end, GetRecipeRequirements = function() return {} end }
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button") } }
      Fire("ADDON_LOADED", "Blizzard_Professions"); Fire("TRADE_SKILL_SHOW")
    ''')
    assert lua.eval("ForeverWowCraftMake.verdict.text") == "Not one of your professions" and lua.eval("ns.inv.Char().making") != "enchanting"
    assert shop("title.text") == "White Linen Shirt, skill 44 to 51"
    # the character has enchanting too, and another player's enchanting is linked: still not followed
    lua.execute('GetNumSkillLines = function() return 3 end; GetSkillLineInfo = function(i) if i == 1 then return "Professions", true '
                'elseif i == 2 then return "Tailoring", false, false, skill end return "Enchanting", false, false, 1 end; '
                'C_TradeSkillUI.IsTradeSkillLinked = function() return true, "Someone" end; Fire("TRADE_SKILL_SHOW")')
    assert lua.eval("ForeverWowCraftMake.verdict.text") == "Not one of your professions" and shop("title.text") == "White Linen Shirt, skill 44 to 51"
    # the character's own enchanting opened in the professions book while the house is open: the list is
    # that one's, at once; and the first one's again when the book goes back to it
    lua.execute('C_TradeSkillUI.IsTradeSkillLinked = function() return false end; Fire("TRADE_SKILL_SHOW")')
    assert shop("title.text") == "Enchant Bracer - Minor Health, skill 1 to 60" and shop("rows[1].name.text") == "Strange Dust"
    lua.execute('C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionID = 197, professionName = "Tailoring", skillLevel = 44 } end; Fire("TRADE_SKILL_SHOW")')
    assert shop("title.text") == "White Linen Shirt, skill 44 to 51"
    lua.execute('Fire("TRADE_SKILL_CLOSE")')
    # short again: searched afresh (the purchase changed what is listed); fewer units listed than
    # missing: the buy is of all that is listed, and the house saying the price moved has the
    # item searched again by itself
    # (the house closed and opened again: a buy of the cloth is allowed once more)
    lua.execute('bags[0] = {}; qty = 2; Fire("AUCTION_HOUSE_CLOSED"); Fire("AUCTION_HOUSE_SHOW")')
    cloth = lambda: [x for x in lua.eval("searched").values() if x == 2589]  # noqa: E731
    assert shop("shown") is True and cloth() == [2589, 2589]
    lua.execute('Fire("COMMODITY_SEARCH_RESULTS_UPDATED", 2589)')
    assert shop("rows[1].buy.text") == "Buy 6" and shop("rows[1].status.text") == "only 6 listed"
    click()
    assert [list(r.values()) for r in lua.eval("started").values()][-1] == [2589, 6]
    lua.execute('Fire("COMMODITY_PRICE_UNAVAILABLE")')
    assert shop("rows[1].status.text") == "searching..." and cloth() == [2589, 2589, 2589]
    # and now nobody lists it
    lua.execute('C_AuctionHouse.GetNumCommoditySearchResults = function() return 0 end')
    lua.execute('Fire("COMMODITY_SEARCH_RESULTS_UPDATED", 2589)')
    assert shop("rows[1].status.text") == "none listed" and shop("rows[1].buy.shown") is False
    # the house closed: the docked list goes; /fwcs shop off keeps it from opening
    lua.execute('Fire("AUCTION_HOUSE_CLOSED")')
    assert shop("shown") is False
    lua.execute('ns.ShopCommand("off"); Fire("AUCTION_HOUSE_SHOW")')
    assert shop("shown") is False
    lua.execute('ns.ShopCommand("")')
    assert "does not open with the auction house" in lua.eval("printed[#printed]")


# ---- the reload reminder (Remind.lua) ---------------------------------------------------------
def test_the_reminder_to_reload_comes_when_due_and_waits_while_busy():
    lua = _game()
    r = lambda: lua.eval("ns.remind")  # noqa: E731
    assert r().Enabled() is True and lua.eval("ForeverWowCraftReload") is None            # nothing built until needed
    # not due yet: a quarter of an hour after the load
    lua.execute("ns.remind.Check()")
    assert lua.eval("ForeverWowCraftReload") is None
    # due, the helper runs (the routes may be newer): the box, with why; a sound once
    lua.execute("time = function() return os.time() + ns.remind.Every() + 1 end; ns.remind.Check()")
    assert lua.eval("ForeverWowCraftReload.shown") is True
    assert lua.eval("ForeverWowCraftReload.why.text") == "Reloading the UI allows for addons to update the client with new data."
    assert lua.eval("ForeverWowCraftReloadNow.text") == "Reload now"
    # a fight starts: the box goes, and is back as soon as it is over
    lua.execute("InCombatLockdown = function() return true end; ns.remind.Check()")
    assert lua.eval("ForeverWowCraftReload.shown") is False
    lua.execute("InCombatLockdown = function() return false end; ns.remind.Check()")
    assert lua.eval("ForeverWowCraftReload.shown") is True
    # Later: gone for a quarter of an hour
    lua.execute("ForeverWowCraftReloadLater.scripts.OnClick(ForeverWowCraftReloadLater); ns.remind.Check()")
    assert lua.eval("ForeverWowCraftReload.shown") is False
    lua.execute("time = function() return os.time() + 2 * ns.remind.Every() + 2 end; ns.remind.Check()")
    assert lua.eval("ForeverWowCraftReload.shown") is True
    # a merchant window open: not now
    lua.execute("ForeverWowCraftReload:Hide(); MerchantFrame = CreateFrame('Frame'); MerchantFrame:Show(); ns.remind.Check()")
    assert lua.eval("ForeverWowCraftReload.shown") is False
    lua.execute("MerchantFrame:Hide(); ns.remind.Check()")
    assert lua.eval("ForeverWowCraftReload.shown") is True
    # Reload now is a secure button with a macro of its own, /reload (the game lets no addon call ReloadUI on
    # Forever's client, 6 Nov 2026): no OnClick of the addon's; the box goes with the click
    assert "SecureActionButtonTemplate" in lua.eval("ForeverWowCraftReloadNow.template")
    assert lua.eval("ForeverWowCraftReloadNow.attributes.type") == "macro" and lua.eval("ForeverWowCraftReloadNow.attributes.macrotext") == "/reload"
    assert lua.eval("ForeverWowCraftReloadNow.scripts.OnClick") is None
    lua.execute("ForeverWowCraftReloadNow.scripts.PostClick(ForeverWowCraftReloadNow)")
    assert lua.eval("ForeverWowCraftReload.shown") is False
    # the scanner's own try (the typed /fwcs save): ReloadUI when the client has it, else C_UI.Reload; a refusal is said
    lua.execute("reloaded = 0; C_UI = { Reload = function() reloaded = reloaded + 1 end }; ns.scanner.Reload()")
    assert lua.eval("reloaded") == 1
    lua.execute("ReloadUI = function() reloaded = reloaded + 10 end; ns.scanner.Reload()")
    assert lua.eval("reloaded") == 11
    lua.execute("ReloadUI = function() error('blocked') end; ns.scanner.Reload()")
    assert lua.eval("reloaded") == 11 and "the reload was refused" in lua.eval("printed[#printed]") and "/reload" in lua.eval("printed[#printed]")
    lua.execute("ReloadUI = nil")
    # nothing to say without the helper and nothing recorded: no box; something met: a reason
    lua.execute("FWCS_PLANS_WRITTEN = nil; time = function() return os.time() + 4 * ns.remind.Every() end; ns.remind.Check()")
    assert lua.eval("ForeverWowCraftReload.shown") is False
    assert list(lua.eval("ns.remind.Reasons()").values()) == []
    lua.execute("ns.notedAt = time(); time = function() return os.time() + 6 * ns.remind.Every() end; ns.remind.Check()")
    assert lua.eval("ForeverWowCraftReload.why.text") == "Reloading the UI allows for addons to update the client with new data." and lua.eval("ForeverWowCraftReload.shown") is True
    assert lua.eval("ForeverWowCraftReload.title.text").endswith("reload to update addon data")
    assert "vendor" not in lua.eval("ForeverWowCraftReload.why.text") and "place" not in lua.eval("ForeverWowCraftReload.why.text")
    # off, by the box's own button: no more; on again by the command; the options page has the switch
    lua.execute("ForeverWowCraftReloadOff.scripts.OnClick(ForeverWowCraftReloadOff)")
    assert lua.eval("ForeverWowCraftReload.shown") is False and lua.eval("FWCS_DB.__ui.remind") is False and r().Enabled() is False
    lua.execute("time = function() return os.time() + 8 * ns.remind.Every() end; ns.remind.Check()")
    assert lua.eval("ForeverWowCraftReload.shown") is False
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("remind on")')
    assert r().Enabled() is True and "reload reminder on" in lua.eval("printed[#printed]")
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("remind now")')
    assert lua.eval("ForeverWowCraftReload.shown") is True
    lua.execute("time = os.time")


def _say(lua, text):
    """A /fwcs command typed; the last line it printed."""
    lua.execute(f'SlashCmdList.FOREVERWOWCRAFTSCANNER("{text}")')
    return lua.eval("printed[#printed]")


def test_how_often_the_reminder_comes_is_the_players_choice():
    """5 to 60 minutes in steps of 5 (FWCS_DB.__ui.remindEvery, 1.8.10): an hour unless said; what is kept is read
    to the nearest step (a half goes up) within the ends, and what is no number is an hour."""
    lua = _game()
    r = lambda name: lua.eval(f"ns.remind.{name}()")  # noqa: E731
    assert lua.eval("FWCS_DB.__ui.remindEvery") is None and r("Minutes") == 60 and r("Every") == 3600 and r("Words") == "every hour"
    assert [lua.eval(f"ns.remind.{k}") for k in ("MIN", "MAX", "STEP")] == [5, 60, 5]
    for kept, minutes in (("3", 5), ("7", 5), ("7.5", 10), ("8", 10), ("15", 15), ("58", 60), ("62", 60), ("-20", 5), ("0", 5), ("1/0", 60),
                          ("'soon'", 60), ("'15'", 60), ("true", 60), ("{}", 60), ("0/0", 60), ("nil", 60)):
        lua.execute(f"FWCS_DB.__ui.remindEvery = {kept}")
        assert r("Minutes") == minutes and r("Every") == minutes * 60, (kept, r("Minutes"))
    lua.execute("FWCS_DB.__ui.remindEvery = nil")
    # the command sets it, and says what it was set to; what was typed is rounded the same way, and that is said
    assert _say(lua, "remind 15").endswith("reload reminder: every 15 minutes") and lua.eval("FWCS_DB.__ui.remindEvery") == 15
    assert r("Words") == "every 15 minutes"
    assert _say(lua, "remind 7").endswith("reload reminder: every 5 minutes (5 to 60 minutes, in steps of 5)") and lua.eval("FWCS_DB.__ui.remindEvery") == 5
    assert _say(lua, "remind 3").endswith("reload reminder: every 5 minutes (5 to 60 minutes, in steps of 5)")
    assert _say(lua, "remind 62").endswith("reload reminder: every hour (5 to 60 minutes, in steps of 5)") and lua.eval("FWCS_DB.__ui.remindEvery") == 60
    assert _say(lua, "remind 60").endswith("reload reminder: every hour")
    assert _say(lua, "remind 20m").endswith("reload reminder: every 20 minutes") and _say(lua, "remind 25 minutes").endswith("every 25 minutes")
    # no number: what it stands at, and what can be typed; nothing changed
    assert _say(lua, "remind").endswith("reload reminder on, every 25 minutes: /fwcs remind on | off | now | <minutes, 5 to 60>")
    assert _say(lua, "remind soon").endswith("<minutes, 5 to 60>") and _say(lua, "remind nan").endswith("<minutes, 5 to 60>")
    assert lua.eval("FWCS_DB.__ui.remindEvery") == 25
    # off: the interval can still be set, the reminder stays off and that is said; on says the interval
    _say(lua, "remind off")
    assert _say(lua, "remind 10").endswith("reload reminder: every 10 minutes; it is off (/fwcs remind on brings it back)")
    assert lua.eval("FWCS_DB.__ui.remind") is False and lua.eval("FWCS_DB.__ui.remindEvery") == 10
    assert _say(lua, "remind").endswith("reload reminder off, every 10 minutes: /fwcs remind on | off | now | <minutes, 5 to 60>")
    assert _say(lua, "remind on").endswith("reload reminder on: every 10 minutes, when there is something to save or routes may have changed")
    lua.execute("FWCS_DB.__ui.remindEvery = nil")
    assert _say(lua, "remind on").endswith("reload reminder on: every hour, when there is something to save or routes may have changed")


def test_the_reminder_is_due_by_the_players_interval_and_later_is_no_longer_than_it():
    lua = _game()
    lua.execute("FWCS_PLANS_WRITTEN = true")                         # a reason: the helper has fetched routes

    def at(seconds):
        lua.execute(f"time = function() return os.time() + {seconds} end; ns.remind.Check()")
        return bool(lua.eval("ForeverWowCraftReload and ForeverWowCraftReload.shown"))

    _say(lua, "remind 15")
    assert at(14 * 60) is False                                      # a quarter of an hour from the load, not before
    assert at(15 * 60 + 2) is True
    # Later: an hour at the most, and never longer than the interval itself: a quarter of an hour here
    lua.execute("ForeverWowCraftReloadLater.scripts.OnClick(ForeverWowCraftReloadLater)")
    assert at(15 * 60 + 3) is False and at(29 * 60) is False
    assert at(30 * 60 + 4) is True
    # a new interval counts at once, from the last reminder and not from the change: a longer one waits longer...
    lua.execute("ForeverWowCraftReloadLater.scripts.OnClick(ForeverWowCraftReloadLater)")      # at 30 min 4 s
    _say(lua, "remind 60")
    assert at(46 * 60) is False and at(89 * 60) is False
    # ...and a shorter one already past shows at the next look, once: put off, it is not back at the look after
    _say(lua, "remind 5")
    assert at(89 * 60 + 1) is True
    lua.execute("ForeverWowCraftReloadLater.scripts.OnClick(ForeverWowCraftReloadLater)")      # at 89 min 1 s
    assert at(89 * 60 + 31) is False and at(93 * 60) is False
    assert at(94 * 60 + 3) is True
    # in the way when due: it waits, and comes when the way is clear (as it did by the hour)
    lua.execute("ForeverWowCraftReloadLater.scripts.OnClick(ForeverWowCraftReloadLater); InCombatLockdown = function() return true end")
    assert at(100 * 60) is False
    lua.execute("InCombatLockdown = function() return false end")
    assert at(100 * 60 + 30) is True
    # nothing a reload would change when due: passed over, and looked at again an interval later
    lua.execute("ForeverWowCraftReloadLater.scripts.OnClick(ForeverWowCraftReloadLater); FWCS_PLANS_WRITTEN = nil")
    assert at(106 * 60) is False                                     # passed over at 106 min
    lua.execute("FWCS_PLANS_WRITTEN = true")
    assert at(110 * 60) is False and at(111 * 60 + 2) is True
    # by the hour, as it was, for a player who never chose: nothing before the hour
    lua = _game()
    lua.execute("FWCS_PLANS_WRITTEN = true")
    assert at(59 * 60) is False and at(60 * 60 + 2) is True
    # and counted from the load, not from the change, where the choice comes late
    lua = _game()
    lua.execute("FWCS_PLANS_WRITTEN = true")
    assert at(20 * 60) is False
    _say(lua, "remind 10")
    assert at(20 * 60 + 1) is True
    lua.execute("time = os.time")


def test_the_options_page_has_a_slider_for_how_often_the_reminder_comes():
    lua = _game()
    lua.execute("ns.options:refresh(); s = ns.options.remindEvery")
    assert lua.eval("s == ForeverWowCraftOptionsRemindEvery") and lua.eval("#ns.options.boxes") == 16       # beside the boxes, not one of them
    # the box no longer says "every hour": how often is the slider's, in words beside it
    assert lua.eval("ns.options.boxes[13].label.text") == "A reminder to reload"
    assert "hour" not in lua.eval("ns.options.boxes[13].note.text") and "slider" in lua.eval("ns.options.boxes[13].note.text")
    assert [lua.eval(f"s.{k}") for k in ("min", "max", "step", "value")] == [5, 60, 5, 60] and lua.eval("s.text.text") == "every hour"
    # it reads what is kept (rounded as the command rounds), when the page is shown and when a command is typed
    lua.execute("FWCS_DB.__ui.remindEvery = 17; ns.options:OnRefresh()")
    assert lua.eval("s.value") == 15 and lua.eval("s.text.text") == "every 15 minutes"
    _say(lua, "remind 20")
    assert lua.eval("s.value") == 20 and lua.eval("s.text.text") == "every 20 minutes"
    # the thumb moved: kept at the nearest step, within the ends, with nothing said in chat
    lua.execute("said = #printed; s:Moved(32)")
    assert lua.eval("FWCS_DB.__ui.remindEvery") == 30 and lua.eval("s.text.text") == "every 30 minutes" and lua.eval("#printed == said")
    lua.execute("s:Moved(2)")
    assert lua.eval("FWCS_DB.__ui.remindEvery") == 5 and lua.eval("s.value") == 5 and lua.eval("ns.remind.Every()") == 300
    lua.execute("s:Moved(400)")
    assert lua.eval("FWCS_DB.__ui.remindEvery") == 60 and lua.eval("s.text.text") == "every hour"
    # a click on the track: the value under the mouse (220 wide, 8 in at each end: 45 minutes is 156 along)
    lua.execute("s.GetEffectiveScale = function() return 1 end; s.GetLeft = function() return 100 end")
    lua.execute("GetCursorPosition = function() return 257, 300 end; s.scripts.OnMouseDown(s)")
    assert lua.eval("FWCS_DB.__ui.remindEvery") == 45 and lua.eval("s.dragging") is True
    lua.execute("GetCursorPosition = function() return 150, 300 end; s.scripts.OnUpdate(s)")      # dragged on
    assert lua.eval("FWCS_DB.__ui.remindEvery") == 15
    lua.execute("s.scripts.OnMouseUp(s); GetCursorPosition = function() return 300, 300 end; s.scripts.OnUpdate(s)")
    assert lua.eval("FWCS_DB.__ui.remindEvery") == 15 and lua.eval("s.dragging") is False
    # the reminder unticked: the interval is kept, and the slider still sets it
    lua.execute("local b = ns.options.boxes[13]; b.GetChecked = function() return false end; b.scripts.OnClick(b)")
    assert lua.eval("FWCS_DB.__ui.remind") is False and lua.eval("s.value") == 15
    lua.execute("s:Moved(25)")
    assert lua.eval("FWCS_DB.__ui.remindEvery") == 25 and lua.eval("FWCS_DB.__ui.remind") is False
    # the Settings window's Defaults: on, by the hour
    lua.execute("ns.options:OnDefault()")
    assert lua.eval("FWCS_DB.__ui.remindEvery") is None and lua.eval("FWCS_DB.__ui.remind") is None
    assert lua.eval("s.value") == 60 and lua.eval("s.text.text") == "every hour" and lua.eval("ns.remind.Every()") == 3600


def test_the_window_says_which_camp_object_the_route_makes():
    doc = document()
    doc["plans"]["tailoring-trainer"]["camp"] = [[279941, 44, "Tanning Rack"]]
    doc["items"]["279941"] = "Tanning Rack"
    lua = _game(doc)
    lua.execute("ns.ToggleWindow()")
    text = lua.eval("ForeverWowCraftWindow.notice.text") if lua.eval("ForeverWowCraftWindow.notice") is not None else lua.globals().AllText()
    assert "At your camp:" in text and "makes Tanning Rack once, from skill 44" in text


def test_a_recipe_the_character_cannot_learn_yet_gives_way_to_the_next_best_or_says_so():
    """The site's planner keeps the two next-best recipes of each stretch (step.alt). A step whose
    scroll asks for a character level the character lacks is swapped for the first that fits:
    the Make button makes it, the tooltip says for which, the /fwc window lists it "instead of";
    none fitting, the stretch is blocked and both say so. The box "Routes for my level" turns it
    off (8 Nov 2026: a player below 45 sent for Recipe: Elixir of Intellect)."""
    doc = document()
    shirt = doc["plans"]["tailoring-trainer"]["steps"][1]
    shirt["learn"] = [6000, 500, 45]                                          # Pattern: White Linen Shirt asks for level 45
    shirt["alt"] = [{"recipe": "Simple Linen Boots", "spell": 2386, "uses": [[2996, 2], [2320, 1]], "makes": [2577, 1], "per": [1] * 10,
                     "crafts": 10, "at": [1, 45, 55, 65], "cpp": 300, "buy": [2320], "craft": [2996], "learn": [6001, 300, 50]},
                    {"recipe": "Linen Belt", "spell": 3915, "uses": [[2996, 1], [2320, 1]], "makes": [4309, 1], "per": [1] * 10,
                     "crafts": 10, "at": [1, 45, 55, 65], "cpp": 400, "buy": [2320], "craft": [2996]}]
    doc["items"].update({"6000": "Pattern: White Linen Shirt", "6001": "Pattern: Simple Linen Boots", "2577": "Simple Linen Boots", "4309": "Linen Belt"})
    lua = _game(doc)
    lua.execute('''
      learned = { [2963] = true, [2386] = true, [3915] = true }
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 197, professionName = "Tailoring", skillLevel = skill } end,
        GetRecipeInfo = function(id) return { recipeID = id, learned = learned[id] or false } end,
        GetRecipeRequirements = function() return {} end, CraftRecipe = function() end, StopRecipeRepeat = function() end,
      }
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button") } }
      UnitLevel = function() return 30 end
      skill = 44; bags[0] = { { 2996, 40 }, { 2320, 20 } }; money = 100000
      Fire("TRADE_SKILL_SHOW")
    ''')
    strip = lambda s: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", s)  # noqa: E731
    text = lambda: strip(lua.eval("ForeverWowCraftMake.verdict.text"))  # noqa: E731
    tips = lambda: [strip(line) for line in lua.eval("ForeverWowCraftMake.verdict.tip").values()]  # noqa: E731
    # level 30: the shirt (45) and the boots (50) are out of reach, the belt stands in
    assert text() == "Make 7 Linen Belt" and any("Linen Belt stands in for White Linen Shirt, which asks for character level 45: about 4s 00c a skill point." in t for t in tips())
    lua.execute("ns.ToggleWindow()")
    shown = lua.globals().AllText()
    assert "Linen Belt" in shown and "instead of White Linen Shirt" in shown and "no recipe at your level" not in shown
    # the belt too asks for more than the character has: nothing fits, and both say so
    lua.execute('FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps[2].alt[2].level = 40; Fire("BAG_UPDATE_DELAYED"); ns.RefreshWindow()')
    assert text() == "Needs a higher level for skill 44 to 51" and lua.eval("ForeverWowCraftMake.mode") == "Needs"
    assert any("No recipe of the route fits at character level 30 for skill 44 to 51: White Linen Shirt asks for level 45, and so do the 2 next best." in t for t in tips())
    assert "no recipe at your level for skill 44 - 51: White Linen Shirt asks for level 45" in lua.globals().AllText()
    # a level gained: the belt again; at 45 the shirt itself, to buy
    lua.execute('UnitLevel = function() return 40 end; Fire("PLAYER_LEVEL_UP")')
    assert text() == "Make 7 Linen Belt"
    lua.execute('UnitLevel = function() return 45 end; Fire("PLAYER_LEVEL_UP")')
    # the bags hold 7 belts' worth, a recipe the planner listed for the stretch: on this profit route (the document's two-part
    # variants) the shirt's own scroll first all the same, as the profit route keeps its own recipes (15 Nov 2026; a skill-up
    # route makes the belts first: test_bags_first.py)
    assert text() == "Buy the recipe for White Linen Shirt first" and lua.eval("ForeverWowCraftMake.verdict.aside") is None
    lua.execute('bags[0] = { { 2320, 20 } }; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Buy the recipe for White Linen Shirt first"
    lua.execute('bags[0] = { { 2996, 40 }, { 2320, 20 } }; Fire("BAG_UPDATE_DELAYED")')
    # the box off: the route as planned, whatever the level
    lua.execute('UnitLevel = function() return 30 end; FWCS_DB.__ui.levelRoutes = false; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Needs level 45 for White Linen Shirt"
    # the profession window closed, the verdict is the background pass's: in a fight it waits (no route walk on a bag
    # change there), and comes when the fight is over
    lua.execute('Fire("TRADE_SKILL_CLOSE"); ForeverWowCraftMake:Hide(); runs = 0; local was = ns.Effective; ns.Effective = function(...) runs = runs + 1; return was(...) end')
    assert text() == "Needs level 45 for White Linen Shirt"
    lua.execute('runs = 0; InCombatLockdown = function() return true end; FWCS_DB.__ui.levelRoutes = nil; Fire("BAG_UPDATE_DELAYED"); Fire("PLAYER_MONEY")')
    assert text() == "Needs level 45 for White Linen Shirt" and lua.eval("runs") == 0                  # no route looked at in the fight
    lua.execute('InCombatLockdown = function() return false end; Fire("PLAYER_REGEN_ENABLED")')
    assert lua.eval("runs") > 0                                                                       # the pass held back, run once it is over
    lua.execute('runs = 0; Fire("PLAYER_REGEN_ENABLED")')
    assert lua.eval("runs") == 0                                                                      # and only what was owed


WOOL, BELT, CAPE = 2592, 4309, 2570


def _owned_doc(focus="skill"):
    """The document with a next-best for the shirts and the vests that takes Wool Cloth (40c at the house). Its tailoring route is
    a skill-up one ("skill"), where what the character has chooses among a stretch's recipes; "profit" makes it the profit route,
    which keeps its own recipes (15 Nov 2026)."""
    doc = document()
    doc["variants"] = [["trainer", "Skill-up" if focus == "skill" else "Profit", "plans", focus]]
    doc["focus"] = [["profit", "Profit"], ["skill", "Skill-up"]]
    plan = doc["plans"]["tailoring-trainer"]
    plan["buy"][str(WOOL)] = [40, "ah"]
    plan["steps"][1]["alt"] = [{"recipe": "Linen Belt", "spell": 3915, "uses": [[WOOL, 3], [THREAD, 1]], "makes": [BELT, 1], "per": [1] * 10,
                                "crafts": 10, "at": [40, 50, 60, 70], "cpp": 900, "buy": [WOOL, THREAD], "craft": []}]
    plan["steps"][2]["alt"] = [{"recipe": "Woolen Cape", "spell": 3916, "uses": [[WOOL, 2], [THREAD, 1]], "makes": [CAPE, 1], "per": [1.333] * 9,
                                "crafts": 12, "at": [45, 55, 65, 75], "cpp": 1200, "buy": [WOOL, THREAD], "craft": []}]
    doc["items"].update({str(WOOL): "Wool Cloth", str(BELT): "Linen Belt", str(CAPE): "Woolen Cape"})
    return doc


def test_what_the_character_has_chooses_among_the_stretchs_recipes():
    """"Use what I already have first" (10 Nov 2026: a player's farmed herbs were skipped for the auction
    house's). Among a stretch's recipe and its next-best, the one that costs this character least out of
    pocket, owned reagents free, stands in: the Make button, the tooltip, the arrow's note, the shopping
    list and the /fwc window follow it. At 44 the shirts (7 crafts) cost 381.5c with nothing in hand
    (bolts made of 60c of cloth, 10c thread, 25c bleach, less 40.5c a shirt); the belts 910c (3 wool at
    40c and a thread, worth nothing): the route's. With 20 thread in the bags the shirts come to 311.5c."""
    lua = _game(_owned_doc())
    lua.execute('''
      learned = { [2963] = true, [2393] = true, [2385] = true, [3915] = true, [3916] = true }
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 197, professionName = "Tailoring", skillLevel = skill } end,
        GetRecipeInfo = function(id) return { recipeID = id, learned = learned[id] or false } end,
        GetRecipeRequirements = function() return {} end, CraftRecipe = function() end, StopRecipeRepeat = function() end,
      }
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button") } }
      UnitLevel = function() return 30 end
      skill = 44; bags[0] = { { 2320, 20 } }; money = 100000
      Fire("TRADE_SKILL_SHOW")
    ''')
    strip = lambda s: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", s)  # noqa: E731
    text = lambda: strip(lua.eval("ForeverWowCraftMake.verdict.text"))  # noqa: E731
    tips = lambda: [strip(line) for line in lua.eval("ForeverWowCraftMake.verdict.tip").values()]  # noqa: E731
    route = lambda n: lua.eval(f'ns.RouteFor("tailoring").steps[{n}].recipe')  # noqa: E731
    plain = 'FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"]'

    def bags(wool):
        lua.execute(f'bags[0] = {{ {{ 2320, 20 }}, {{ 2592, {wool} }} }}; Fire("BAG_UPDATE_DELAYED")')

    # nothing of the belts' owned: the route as planned, the very same table
    assert route(2) == "White Linen Shirt" and route(3) == "Brown Linen Vest"
    assert lua.eval(f'ns.RouteFor("tailoring") == {plain}') and "Using your" not in " ".join(tips())
    # 21 wool: the belts cost 0c of the shirts' 311.5c; the Make button makes them and says why
    bags(21)
    assert route(2) == "Linen Belt" and text() == "Make 7 Linen Belt"
    assert "Using your 21 Wool Cloth and 7 Coarse Thread: Linen Belt stands in for White Linen Shirt, about 45c a skill point less for you." \
        " The box \"Use what I already have first\" in Interface > AddOns turns this off." in tips()
    assert lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].arrow.note') == "Using your 21 Wool Cloth and 7 Coarse Thread"
    # the same stack is not spent twice: the vests' next-best (2 wool a craft) finds none left after the belts
    assert route(3) == "Brown Linen Vest"
    # past the shirts, the 21 wool go to the capes (240c: 3 wool to buy, against 840c of vests)
    lua.execute('skill = 51; Fire("CHAT_MSG_SKILL")')
    assert route(3) == "Woolen Cape" and lua.eval('#ns.RouteFor("tailoring").steps[3].mine') == 2
    lua.execute('skill = 44; Fire("CHAT_MSG_SKILL")')
    # the tie margin: the larger of 10c a point (70c) and 5% of 381.5c. 15 wool: the belts 240c, 71.5c under; 14: 280c, 31.5c under
    bags(15)
    assert route(2) == "Linen Belt"
    bags(14)
    assert route(2) == "White Linen Shirt"
    # a partial cover: 18 of the 21 wool; 6 belts from the bags, and the list buys the 3 wool short, nothing of the shirts
    bags(18)
    assert route(2) == "Linen Belt" and text() == "Make 6 Linen Belt"
    shopping = lua.eval("ns.craft.Shopping()")
    assert sorted((shopping[i].item, shopping[i].units - shopping[i].have) for i in range(1, len(shopping) + 1)) == [(WOOL, 3)]
    assert strip(shopping.title) == "Linen Belt, skill 44 to 51"
    # the /fwc window: the step says so, and the totals are the belts' (3 wool, 120c; the vests' 72 cloth, 2160c)
    lua.execute("ns.ToggleWindow()")
    shown = strip(lua.globals().AllText())
    assert "Linen Belt" in shown and "using your 18 Wool Cloth and 7 Coarse Thread, instead of White Linen Shirt" in shown, shown
    assert strip(lua.eval("ForeverWowCraftWindow.tiles.buy.tip")).startswith("To buy: 22s 80c") and strip(lua.eval("ForeverWowCraftWindow.tiles.buy.value.text")) == "22s 80c"
    # what is in the bank counts too, and the button sends the character for it before anything is bought
    lua.execute('bags[0] = { { 2320, 20 } }; FWCS_DB.__chars["Stonespine|Thrallson"].items[2592] = { 0, 21, 0, 0 }; ns.HaveChanged(); Fire("TRADE_SKILL_SHOW")')
    assert route(2) == "Linen Belt" and text() == "Take 21 Wool Cloth from the bank"
    assert lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].arrow.note') == "Using your 21 Wool Cloth and 7 Coarse Thread; 21 Wool Cloth: bank"
    lua.execute('FWCS_DB.__chars["Stonespine|Thrallson"].items[2592] = nil; ns.HaveChanged()')
    # a next-best the character's level cannot learn is not chosen, whatever is owned
    bags(21)
    lua.execute(f'{plain}.steps[2].alt[1].level = 40; ns.HaveChanged()')
    assert route(2) == "White Linen Shirt"
    lua.execute(f'{plain}.steps[2].alt[1].level = nil; ns.HaveChanged()')
    assert route(2) == "Linen Belt"
    # nor one learned above the stretch's start, or a scroll not owned that the gold does not reach
    lua.execute(f'{plain}.steps[2].alt[1].at[1] = 45; ns.HaveChanged()')
    assert route(2) == "White Linen Shirt"
    lua.execute(f'{plain}.steps[2].alt[1].at[1] = 40; {plain}.steps[2].alt[1].learn = {{ 6001, 200000 }}; ns.HaveChanged()')
    assert route(2) == "White Linen Shirt"
    lua.execute(f'{plain}.steps[2].alt[1].learn = nil; ns.HaveChanged()')
    # the setting off: today's route, the very same table, and the bank is not the button's
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("have off"); Fire("TRADE_SKILL_SHOW")')
    assert lua.eval(f'ns.RouteFor("tailoring") == {plain}') and route(2) == "White Linen Shirt"
    assert "Using your" not in " ".join(tips()) and text() == "Buy from a vendor (1) and the auction house (1)"
    assert lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].arrow.note') == "7 Bleach: vendor, 14 Linen Cloth: AH"
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("have on")')
    assert route(2) == "Linen Belt"
    # worked out again only when something changed: not per call, and not in a fight
    walks = lua.eval("ns.haveWalks")
    for _ in range(5):
        route(2)
    assert lua.eval("ns.haveWalks") == walks
    lua.execute('InCombatLockdown = function() return true end; bags[0] = { { 2320, 20 } }; Fire("BAG_UPDATE_DELAYED")')
    assert route(2) == "Linen Belt" and lua.eval("ns.haveWalks") == walks             # the last answer stands in the fight
    lua.execute('InCombatLockdown = function() return false end; Fire("PLAYER_REGEN_ENABLED")')
    assert route(2) == "White Linen Shirt" and lua.eval("ns.haveWalks") == walks + 1


def test_the_profit_route_keeps_its_own_recipes_whatever_is_had():
    """15 Nov 2026: the profit route is the site's for the most profit, sell-backs counted, and follows its own recipes. The same
    21 wool that make the belts stand in on the skill-up route change nothing on the profit route: the shirts, in the Make button,
    the arrow, the shopping list and the /fwc window alike; what the bags hold of the shirts' own reagents is still taken off."""
    lua = _game(_owned_doc("profit"))
    lua.execute('''
      learned = { [2963] = true, [2393] = true, [2385] = true, [3915] = true, [3916] = true }
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 197, professionName = "Tailoring", skillLevel = skill } end,
        GetRecipeInfo = function(id) return { recipeID = id, learned = learned[id] or false } end,
        GetRecipeRequirements = function() return {} end, CraftRecipe = function() end, StopRecipeRepeat = function() end,
      }
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button") } }
      UnitLevel = function() return 30 end
      skill = 44; bags[0] = { { 2320, 20 }, { 2592, 21 } }; money = 100000
      Fire("TRADE_SKILL_SHOW")
    ''')
    strip = lambda s: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", s or "")  # noqa: E731
    plain = 'FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"]'
    assert lua.eval(f'ns.RouteFor("tailoring") == {plain}') and lua.eval('ns.RouteFor("tailoring").steps[2].recipe') == "White Linen Shirt"
    v = lua.eval("ForeverWowCraftMake.verdict")
    assert strip(v.text) == "Buy from a vendor (1) and the auction house (1)" and v.using is None, strip(v.text)
    assert not any("Linen Belt" in strip(t) for t in v.tip.values())
    shopping = lua.eval("ns.craft.Shopping()")
    assert strip(shopping.title) == "White Linen Shirt, skill 44 to 51"
    lua.execute("ns.ToggleWindow()")
    shown = strip(lua.globals().AllText())
    assert "instead of White Linen Shirt" not in shown and "White Linen Shirt" in shown
    # the 20 thread in the bags are the shirts' own: off the list (only the bleach and the cloth to buy)
    assert sorted(shopping[i].item for i in range(1, len(shopping) + 1)) == sorted([CLOTH, DYE])
    # the same document on the skill-up route: the belts
    lua = _game(_owned_doc("skill"))
    lua.execute("UnitLevel = function() return 30 end; skill = 44; bags[0] = { { 2320, 20 }, { 2592, 21 } }; Fire('BAG_UPDATE_DELAYED')")
    assert lua.eval('ns.RouteFor("tailoring").steps[2].recipe') == "Linen Belt"


def test_the_arrow_says_what_to_do_where_it_points_then_what_of_yours_it_uses():
    """The live game, 15 Nov 2026: Hillman's Belt stood in for Dark Leather Tunic with the character's 64 Medium Leather, its
    recipe to buy first; the arrow at the auctioneer said only "(Using your 64 Medium Leather)", not what to do there. Here the
    belts stand in for the shirts with 21 wool, their recipe a scroll to buy: the arrow's note is the verdict's words, then the
    wool. A verdict with a note of its own (the bank's) keeps both, the using-text first, as before."""
    lua = _game(_owned_doc())
    lua.execute('''
      learned = { [2963] = true, [2393] = true, [2385] = true, [3916] = true }
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 197, professionName = "Tailoring", skillLevel = skill } end,
        GetRecipeInfo = function(id) return { recipeID = id, learned = learned[id] or false } end,
        GetRecipeRequirements = function() return {} end, CraftRecipe = function() end, StopRecipeRepeat = function() end,
      }
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button") } }
      UnitLevel = function() return 30 end
      local plan = FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"]
      plan.steps[2].alt[1].learn = { 6001, 200 }; plan.buy[6001] = { 200, "ah" }
      skill = 44; bags[0] = { { 2320, 20 }, { 2592, 21 } }; money = 100000
      Fire("TRADE_SKILL_SHOW")
    ''')
    strip = lambda s: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", s or "")  # noqa: E731
    v = lua.eval("ForeverWowCraftMake.verdict")
    assert strip(v.text) == "Buy the recipe for Linen Belt first" and v.place[1] == "auction", strip(v.text)
    arrow = lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].arrow')
    assert strip(arrow.note) == "Buy the recipe for Linen Belt first; using your 21 Wool Cloth and 7 Coarse Thread", strip(arrow.note)
    assert strip(v.note) == "Using your 21 Wool Cloth and 7 Coarse Thread"          # the verdict's own fields as they were
    # the scroll learned, the wool in the bank: the bank's verdict has its note, kept after the using-text
    lua.execute('learned[3915] = true; bags[0] = { { 2320, 20 } }; FWCS_DB.__chars["Stonespine|Thrallson"].items[2592] = { 0, 21, 0, 0 }; '
                'ns.HaveChanged(); Fire("TRADE_SKILL_SHOW")')
    assert strip(lua.eval("ForeverWowCraftMake.verdict.text")) == "Take 21 Wool Cloth from the bank"
    assert strip(lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].arrow.note')) == "Using your 21 Wool Cloth and 7 Coarse Thread; 21 Wool Cloth: bank"


BOUGHT_SCROLL_GAME = """
      learned, reqs = { [2963] = true, [2393] = true, [2385] = false }, {}
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 197, skillLevel = skill } end,
        GetRecipeInfo = function(id) return { recipeID = id, learned = learned[id] or false } end,
        GetRecipeRequirements = function(id) return reqs[id] or {} end,
        CraftRecipe = function() end, StopRecipeRepeat = function() end,
      }
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button") } }
      local doc = FWCS_PLANS["stonespine--horde"]
      doc.plans["tailoring-trainer"].steps[3].learn = { 6000, 500 }
      doc.plans["tailoring-trainer"].buy[6000] = { 500, "ah" }
      doc.items[6000] = "Pattern: Brown Linen Vest"
      skill = 51
      bags[0] = { { 2996, 36 }, { 2320, 6 } }          -- 6 of the 12 thread: the other 6 are to buy
      Fire("TRADE_SKILL_SHOW")
"""


SEED_MAILBOX = (1411, 0.1298, 0.6389)           # the first of the seed's mailboxes (Seed.lua)


def _bought_scroll(mailbox=True):
    """The vests' step, its recipe a scroll the route buys at the house; a mailbox met 50 yd south."""
    lua = _game()
    lua.execute(PLACES_GAME + BOUGHT_SCROLL_GAME)
    if mailbox:
        lua.execute('px, py = 0.50, 0.55; Fire("MAIL_SHOW"); Fire("MAIL_CLOSED"); px, py = 0.50, 0.50')
    strip = lambda s: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", s)  # noqa: E731
    text = lambda: strip(lua.eval("ForeverWowCraftMake.verdict.text"))  # noqa: E731
    tip = lambda: [strip(line) for line in lua.eval("ForeverWowCraftMake.verdict.tip").values()]  # noqa: E731
    return lua, text, tip


def _inbox(lua, items):
    lua.execute("mail[1] = %s; Fire('MAIL_SHOW'); Fire('MAIL_INBOX_UPDATE'); RunTimers(); Fire('MAIL_CLOSED'); Fire('TRADE_SKILL_LIST_UPDATE')"
                % ("{ " + ", ".join("{ %d, %d }" % i for i in items) + " }" if items else "nil"))


def test_a_recipe_bought_and_in_the_mail_sends_the_arrow_to_the_mailbox():
    lua, text, tip = _bought_scroll()
    shopping = lambda: [e for e in lua.eval("ns.craft.Shopping()").values() if lupa.lua_type(e) == "table"]  # noqa: E731
    assert text() == "Buy the recipe for Brown Linen Vest first" and lua.eval("ForeverWowCraftMake.verdict.place[1]") == "auction"
    assert any(e["recipe"] for e in shopping())
    # bought, noted as mailed: the mailbox (the nearest known), and the recipe is not offered again
    lua.execute("ns.inv.NoteMailed(6000, 1); Fire('TRADE_SKILL_LIST_UPDATE')")
    assert text() == "Collect Pattern: Brown Linen Vest from the mailbox" and lua.eval("ForeverWowCraftMake.verdict.place[1]") == "mailbox"
    assert lua.eval("ForeverWowCraftMake.verdict.note") == "Pattern: Brown Linen Vest: mailbox" and lua.eval("ForeverWowCraftMake.verdict.learn") == 2385
    assert "Then learn the recipe from it." in tip() and "The arrow points at the nearest: Mailbox, 50 yd." in tip()
    assert "1 more item to buy after the mailbox." in tip()                       # the thread
    assert not any(e["recipe"] for e in shopping())
    # the scroll and the thread both in the mail: one verdict naming both
    lua.execute("ns.inv.NoteMailed(2320, 6); Fire('TRADE_SKILL_LIST_UPDATE')")
    assert text() == "Collect from the mailbox: 2 items"
    assert lua.eval("ForeverWowCraftMake.verdict.note") == "Pattern: Brown Linen Vest: mailbox, 6 Coarse Thread: mailbox"
    assert "  Pattern: Brown Linen Vest" in tip() and "  6 Coarse Thread" in tip() and lua.eval("ForeverWowCraftMake.verdict.place[1]") == "mailbox"
    # only the thread in the mail: the recipe is still to buy first
    lua.execute("ns.inv.Char().mailed = { [2320] = 6 }; Fire('TRADE_SKILL_LIST_UPDATE')")
    assert text() == "Buy the recipe for Brown Linen Vest first"
    # the inbox seen without the scroll: the note is cleared and the verdict is the seller's again
    lua.execute("ns.inv.Char().mailed = nil; ns.inv.NoteMailed(6000, 1); Fire('TRADE_SKILL_LIST_UPDATE')")
    assert text() == "Collect Pattern: Brown Linen Vest from the mailbox"
    _inbox(lua, [])
    assert lua.eval("ns.inv.Char().mailed") is None and text() == "Buy the recipe for Brown Linen Vest first"
    # seen in the inbox: the same words; taken into the bags: the existing verdict (the bags' count decides)
    _inbox(lua, [(6000, 1)])
    assert text() == "Collect Pattern: Brown Linen Vest from the mailbox"
    lua.execute("bags[0][3] = { 6000, 1 }")
    _inbox(lua, [])
    assert text() == "Learn Brown Linen Vest: use Pattern: Brown Linen Vest in your bags" and not any(e["recipe"] for e in shopping())


def test_a_bought_recipe_with_no_mailbox_known_still_says_to_collect_it():
    lua, text, tip = _bought_scroll(mailbox=False)
    lua.execute("ns.inv.NoteMailed(6000, 1); Fire('TRADE_SKILL_LIST_UPDATE')")
    assert text() == "Collect Pattern: Brown Linen Vest from the mailbox" and lua.eval("ForeverWowCraftMake.verdict.place[1]") == "mailbox"
    assert tip()[-1] == "No mailbox seen yet: open a mailbox, and the arrow points there from then on."
    assert lua.eval("ns.NearestPlace('mailbox')") is None
    # the mailboxes the addon comes with are known too: none on this map (the seed has none in Stormwind), so the
    # nearest through the world, said as another place
    lua.execute("FWCS_SEED.places = seedplaces; Fire('TRADE_SKILL_LIST_UPDATE')")
    p, d, here = lua.eval("ns.NearestPlace('mailbox')")
    assert p.kind == "mailbox" and here is False
    assert tip()[-1].startswith("The nearest seen is in ") and "Mailbox" in tip()[-1]
    # and on a map that has one, the arrow points at it
    lua.execute("map = %d; px, py = %f, %f; Fire('TRADE_SKILL_LIST_UPDATE')" % (SEED_MAILBOX[0], SEED_MAILBOX[1], SEED_MAILBOX[2]))
    assert tip()[-1].startswith("The arrow points at the nearest: Mailbox")


def test_a_purchase_by_hand_at_the_house_is_noticed_once():
    saved = """
      auctions = { [77] = { itemKey = { itemID = 6000 }, buyoutAmount = 500, bidAmount = 100, quantity = 1 } }
      C_AuctionHouse.GetAuctionInfoByID = function(id) return auctions[id] end
      C_AuctionHouse.PlaceBid = function() end
      C_AuctionHouse.StartCommoditiesPurchase = function() end
      C_AuctionHouse.ConfirmCommoditiesPurchase = function() end
    """
    lua = _game(saved=saved)
    mailed = lambda item: lua.eval(f"ns.inv.InMail({item})")  # noqa: E731
    # a commodity, confirmed by hand: counted when the house says it went through, once
    lua.execute("C_AuctionHouse.StartCommoditiesPurchase(2589, 20); C_AuctionHouse.ConfirmCommoditiesPurchase(2589, 20)")
    assert mailed(2589) == 0
    lua.execute('Fire("COMMODITY_PURCHASE_SUCCEEDED"); Fire("COMMODITY_PURCHASE_SUCCEEDED")')
    assert mailed(2589) == 20
    # a failed one, and one the house closed on: nothing
    lua.execute('C_AuctionHouse.ConfirmCommoditiesPurchase(2320, 5); Fire("COMMODITY_PURCHASE_FAILED"); Fire("COMMODITY_PURCHASE_SUCCEEDED")')
    lua.execute('C_AuctionHouse.ConfirmCommoditiesPurchase(2320, 5); Fire("AUCTION_HOUSE_CLOSED"); Fire("COMMODITY_PURCHASE_SUCCEEDED")')
    assert mailed(2320) == 0
    # an item auction: a plain bid is not a purchase; the buyout is, counted once at the completed event
    lua.execute('C_AuctionHouse.PlaceBid(77, 200); Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 77)')
    assert mailed(6000) == 0
    lua.execute("C_AuctionHouse.PlaceBid(77, 500)")
    assert mailed(6000) == 0
    lua.execute('Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 77); Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 77)')
    assert mailed(6000) == 1
    # a buyout the house closed on, or an auction the client cannot name: nothing
    lua.execute('C_AuctionHouse.PlaceBid(77, 500); Fire("AUCTION_HOUSE_CLOSED"); Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 77); '
                'C_AuctionHouse.PlaceBid(78, 500); Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 78)')
    assert mailed(6000) == 1
    # a client without GetAuctionInfoByID: the addon loads and an item buyout is not noticed
    lua = _game(saved="C_AuctionHouse.PlaceBid = function() end")
    lua.execute('C_AuctionHouse.PlaceBid(77, 500); Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 77)')
    assert lua.eval("ns.inv.InMail(6000)") == 0


def test_the_buy_button_and_the_hooks_do_not_count_a_purchase_twice():
    saved = """
      C_AuctionHouse.MakeItemKey = function(item) return { itemID = item } end
      C_AuctionHouse.GetItemKeyInfo = function(key) return { isCommodity = true } end
      C_AuctionHouse.IsThrottledMessageSystemReady = function() return true end
      C_AuctionHouse.SendSearchQuery = function(key) end
      C_AuctionHouse.GetNumCommoditySearchResults = function(item) return item == 2589 and 3 or 0 end
      C_AuctionHouse.GetCommoditySearchResultInfo = function(item, i) return { quantity = 20 } end
      C_AuctionHouse.StartCommoditiesPurchase = function() end
      C_AuctionHouse.ConfirmCommoditiesPurchase = function() end
      C_AuctionHouse.PlaceBid = function() end
    """
    lua = _game(saved=saved)
    lua.execute(PLACES_GAME)
    lua.execute('''
      C_Item.GetItemCount = GetItemCount; GetItemCount = nil
      AuctionHouseFrame = CreateFrame("Frame")
      skill = 44
      bags[0] = { { 2589, 4 } }
      Fire("AUCTION_HOUSE_SHOW")
      Fire("COMMODITY_SEARCH_RESULTS_UPDATED", 2589)
    ''')
    click = lambda: lua.execute("ForeverWowCraftShop.rows[1].buy.scripts.OnClick(ForeverWowCraftShop.rows[1].buy)")  # noqa: E731
    click()
    lua.execute('Fire("COMMODITY_PRICE_UPDATED", 35, 350)')
    click()
    lua.execute('Fire("COMMODITY_PURCHASE_SUCCEEDED")')
    assert lua.eval("ns.inv.InMail(2589)") == 10                 # the 10 missing, once: not 20
    # by hand afterwards: counted as well, on top
    lua.execute('C_AuctionHouse.ConfirmCommoditiesPurchase(2589, 3); Fire("COMMODITY_PURCHASE_SUCCEEDED")')
    assert lua.eval("ns.inv.InMail(2589)") == 13


def test_a_purchase_by_hand_is_noticed_without_get_auction_info_by_id():
    """The item of an auction id from the item last searched, its results read for the id and the buyout."""
    saved = """
      results = { [6000] = { { auctionID = 77, buyoutAmount = 500, quantity = 1 }, { auctionID = 78, buyoutAmount = 0, quantity = 1 } } }
      C_AuctionHouse.GetNumItemSearchResults = function(key) return #(results[key.itemID] or {}) end
      C_AuctionHouse.GetItemSearchResultInfo = function(key, i) return results[key.itemID][i] end
      C_AuctionHouse.PlaceBid = function() end
    """
    lua = _game(saved=saved)
    mailed = lambda: lua.eval("ns.inv.InMail(6000)")  # noqa: E731
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("debug"); Fire("AUCTION_HOUSE_SHOW")')
    # the item page opened (the client's search), a plain bid and a bid on an auction with no buyout: nothing
    lua.execute("C_AuctionHouse.SendSearchQuery({ itemID = 6000 }, {}, false)")
    lua.execute('C_AuctionHouse.PlaceBid(77, 200); Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 77)')
    lua.execute('C_AuctionHouse.PlaceBid(78, 500); Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 78)')
    assert mailed() == 0
    lua.execute("C_AuctionHouse.PlaceBid(77, 500)")
    lua.execute('Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 77); Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 77)')
    assert mailed() == 1
    assert "a purchase by hand noticed (results): 1 x item 6000" in lua.eval("printed[#printed]")
    # the item key learned from the search results event instead of the query hook; an auction not in the results: nothing
    lua.execute('results[6001] = { { auctionID = 90, buyoutAmount = 9, quantity = 1 } }; Fire("ITEM_SEARCH_RESULTS_UPDATED", { itemID = 6001 })')
    lua.execute('C_AuctionHouse.PlaceBid(77, 500); Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 77)')
    assert mailed() == 1
    lua.execute('C_AuctionHouse.PlaceBid(90, 9); Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 90)')
    assert lua.eval("ns.inv.InMail(6001)") == 1


def test_the_systems_line_for_a_won_auction_notes_a_purchase_once():
    """Neither the info call nor the item's results known: the game's own line, in any language."""
    saved = 'ERR_AUCTION_WON_S = "Ihr habt eine Auktion gewonnen: %s"; C_AuctionHouse.PlaceBid = function() end'
    lua = _game(saved=saved)
    lua.execute('FWCS_PLANS["stonespine--horde"].items[6000] = "Pattern: Brown Linen Vest"; ns.inv.Retrack()')
    mailed = lambda item=6000: lua.eval(f"ns.inv.InMail({item})")  # noqa: E731
    link = "|cff0070dd|Hitem:6000::::::::60:::::|h[Pattern: Brown Linen Vest]|h|r"
    line = lambda text: lua.execute(f'Fire("CHAT_MSG_SYSTEM", "{text}")')  # noqa: E731
    # the house not yet opened: no chat listened to
    line("Ihr habt eine Auktion gewonnen: " + link)
    assert mailed() == 0
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("debug"); Fire("AUCTION_HOUSE_SHOW")')
    line("Ihr habt eine Auktion gewonnen: |cffffffff|Hitem:12345::::::::60:::::|h[Something Else]|h|r")      # an item the route does not track
    line("You won an auction for " + link)                                                                      # another language's line
    line("Ein anderer Satz " + link)
    assert mailed() == 0
    line("Ihr habt eine Auktion gewonnen: " + link)
    assert mailed() == 1 and "a purchase by hand noticed (system line): 1 x item 6000" in lua.eval("printed[#printed]")
    line("Ihr habt eine Auktion gewonnen: " + link)                                                              # the same line again, at once
    assert mailed() == 1
    # the hook's event after the line, or the Buy button's: not counted again
    lua.execute('ns.inv.NoteMailed(6000, 1); ns.inv.NoteMailed(6000, 1)')
    assert mailed() == 1
    # the house closed: the chat is let go after a while
    lua.execute('Fire("AUCTION_HOUSE_CLOSED"); RunTimers(); ns.inv.Char().mailed = nil')
    line("Ihr habt eine Auktion gewonnen: " + link)
    assert mailed() == 0
    # the English line, from the client's own string, with its full stop
    lua = _game(saved='ERR_AUCTION_WON_S = "You won an auction for %s."; C_AuctionHouse.PlaceBid = function() end')
    lua.execute('FWCS_PLANS["stonespine--horde"].items[6000] = "Pattern: Brown Linen Vest"; ns.inv.Retrack(); Fire("AUCTION_HOUSE_SHOW")')
    lua.execute(f'Fire("CHAT_MSG_SYSTEM", "You won an auction for {link}.")')
    assert lua.eval("ns.inv.InMail(6000)") == 1


def test_the_recipe_bought_by_hand_goes_from_the_mailbox_to_the_bags_to_learned():
    saved = """
      auctions = { [77] = { itemKey = { itemID = 6000 }, buyoutAmount = 500, quantity = 1 } }
      C_AuctionHouse.GetAuctionInfoByID = function(id) return auctions[id] end
      C_AuctionHouse.PlaceBid = function() end
    """
    lua = _game(saved=saved)
    lua.execute(PLACES_GAME + BOUGHT_SCROLL_GAME)
    lua.execute('px, py = 0.50, 0.55; Fire("MAIL_SHOW"); Fire("MAIL_CLOSED"); px, py = 0.50, 0.50')
    strip = lambda s: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", s)  # noqa: E731
    text = lambda: strip(lua.eval("ForeverWowCraftMake.verdict.text"))  # noqa: E731
    tip = lambda: [strip(line) for line in lua.eval("ForeverWowCraftMake.verdict.tip").values()]  # noqa: E731
    assert text() == "Buy the recipe for Brown Linen Vest first"
    # bought by hand at the house (a buyout): the mailbox
    lua.execute('Fire("AUCTION_HOUSE_SHOW"); C_AuctionHouse.PlaceBid(77, 500); Fire("AUCTION_HOUSE_PURCHASE_COMPLETED", 77); Fire("AUCTION_HOUSE_CLOSED"); Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Collect Pattern: Brown Linen Vest from the mailbox" and lua.eval("ForeverWowCraftMake.verdict.place[1]") == "mailbox"
    # collected: in the bags, the inbox seen empty: use it, no place
    lua.execute("bags[0][3] = { 6000, 1 }")
    _inbox(lua, [])
    assert text() == "Learn Brown Linen Vest: use Pattern: Brown Linen Vest in your bags" and lua.eval("ForeverWowCraftMake.verdict.place") is None
    assert "Pattern: Brown Linen Vest is in your bags: use it to learn the recipe." in tip() and lua.eval("ForeverWowCraftMake.mode") == "Learn"
    assert lua.eval("ForeverWowCraftMake.verdict.learn") == 2385
    # short of the level the scroll asks for: the level text, not "use it"
    lua.execute('UnitLevel = function() return 30 end; FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps[3].learn = { 6000, 500, 50 }; Fire("BAG_UPDATE_DELAYED")')
    assert text() == "Needs level 50 for Brown Linen Vest"
    lua.execute('UnitLevel = nil; FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps[3].learn = { 6000, 500 }; Fire("BAG_UPDATE_DELAYED")')
    assert text().startswith("Learn Brown Linen Vest: use")
    # learned (the scroll used up): the step goes on to the making
    lua.execute('learned[2385] = true; bags[0][3] = nil; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert not text().startswith("Learn") and not text().startswith("Buy the recipe") and not text().startswith("Collect Pattern")


def test_a_recipe_scroll_in_the_bank_is_taken_from_it():
    lua, text, tip = _bought_scroll()
    lua.execute('bank[6000] = 1; Fire("BANKFRAME_OPENED"); RunTimers(); Fire("BANKFRAME_CLOSED"); bank[6000] = nil; RunTimers(); Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Take Pattern: Brown Linen Vest from the bank" and lua.eval("ForeverWowCraftMake.verdict.place") is None
    assert lua.eval("ForeverWowCraftMake.verdict.learn") == 2385 and "In your bank (as counted when it was last open):" in tip()
    assert not any(e["recipe"] for e in lua.eval("ns.craft.Shopping()").values() if lupa.lua_type(e) == "table")


def test_the_profession_list_makes_no_mouse_frame_in_combat():
    """The client refuses SetPropagateMouseClicks and SetPropagateMouseMotion from an addon in combat lockdown (one chat
    line a row). In a fight a row is painted without its hit frame and neither is called; when combat ends the rows
    shown are painted again and get it (1.8.5)."""
    doc = document()
    doc["recipes"] = {"2963": [60, 70, 90, 0.5, 50]}
    lua = _game(doc)
    lua.execute('''
      calls = 0
      local made = CreateFrame
      function CreateFrame(...)
        local f = made(...)
        f.SetPropagateMouseClicks = function() calls = calls + 1; if combat then error("ADDON_ACTION_BLOCKED") end end
        f.SetPropagateMouseMotion = function() calls = calls + 1; if combat then error("ADDON_ACTION_BLOCKED") end end
        return f
      end
      combat = true
      function InCombatLockdown() return combat end
      ScrollBoxListViewMixin = { Event = { OnInitializedFrame = "OnInitializedFrame" } }
      ScrollBoxListMixin = { Event = { OnUpdate = "OnUpdate" } }
      local box, view = CreateFrame("Frame"), { callbacks = {} }
      function view:RegisterCallback(event, fn, owner) self.callbacks[event] = fn end
      box.callbacks = {}
      function box:GetView() return view end
      function box:RegisterCallback(event, fn, owner) self.callbacks[event] = fn end
      row = CreateFrame("Button")
      box.frames = { { row, { recipeInfo = { recipeID = 2963 } } } }
      function box:ForEachFrame(fn) for _, f in ipairs(self.frames) do fn(f[1], f[2]) end end
      ProfessionsFrame = { CraftingPage = { RecipeList = { ScrollBox = box } } }
      calls = 0
      Fire("ADDON_LOADED", "Blizzard_Professions")
      view.callbacks.OnInitializedFrame(nil, row, box.frames[1][2])
    ''')
    assert lua.eval("row.fwcText.text") == "|cff40ff40+30c|r"                 # painted all the same
    assert lua.eval("calls") == 0 and lua.eval("rawget(row, 'fwcHit')") is None
    lua.execute("combat = false; Fire('PLAYER_REGEN_ENABLED')")
    assert lua.eval("rawget(row, 'fwcHit') ~= nil") and lua.eval("calls") == 2
    lua.execute("row.fwcHit.scripts.OnEnter()")
    assert lua.eval("rawget(GameTooltip, 'fwcFor') == row")
    lua.execute("Fire('PLAYER_REGEN_ENABLED')")                                    # painted again: not made twice
    assert lua.eval("calls") == 2


if __name__ == "__main__":
    if lupa is None:
        print("skipped: no Lua here (pip install lupa); tests/lua_check.py still reads the addon's files")
        sys.exit(0)
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
