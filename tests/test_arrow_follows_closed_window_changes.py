"""The arrow moves on with the profession window closed (9 Dec 2026). A player's arrow said to make something from the bags,
with the note "Then learn <recipe> at the trainer"; they trained the recipe with the window closed, and the arrow did not change
until they opened the window again. The same after taking an item out of the bank or the mailbox, or buying one from a vendor.

The cause: the pass without the window (Craft.lua, Headless) left an arrow the window had set alone unless its own verdict had a
place to point at, or the arrow was for a recipe now known or a rank. A make-from-the-bags arrow is neither, and "make the new
recipe" or "make the soup" has no place, so the right verdict was worked out and dropped.

What is held here: with the window closed, the pass takes over the window's arrow as soon as its own verdict differs from what it
made of the same things the first time it ran after the window set the arrow (another step, recipe, count or words). The window
knows more than the pass (whether the character stands at an anvil), so the two may differ on the same bags; the pass compares
itself with itself, and while nothing changes the window's arrow stays, over any number of passes, and after a reload. Once moved,
the arrow is the pass's and nothing turns it back until the window opens again.

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_bags_first import (CLAM, FIN, LEG, MILD, MILK, SPELL_CHOWDER, SPICES, chowder_doc,  # noqa: E402
                             cooking_doc, lua_literal, strip)
from test_ingame import _game, lupa  # noqa: E402

# before the addon's files: the 5 s tickers kept so that a test can run the pass without the window itself, and the client's
# skill list (cooking) so that a login reads it
BEFORE = """
  tickers = {}
  C_Timer.NewTicker = function(s, fn) table.insert(tickers, { s, fn }); return { Cancel = function() end } end
  skill = 120
  function GetNumSkillLines() return 2 end
  function GetSkillLineInfo(i) if i == 1 then return "Professions", true end return "Cooking", false, false, skill, 0, 0, 150 end
  function UnitLevel() return 30 end
  window = false                     -- the profession window on screen
  learned, reqs = {}, {}             -- what the client says is known; what a recipe asks for while the window is open
  C_TradeSkillUI = {
    GetBaseProfessionInfo = function() if window then return { professionID = 185, skillLevel = skill } end end,
    GetRecipeInfo = function(id) return { recipeID = id, learned = learned[id] or false } end,
    GetRecipeRequirements = function(id) if window then return reqs[id] or {} end return {} end,   -- the window's word only
    CraftRecipe = function() end, StopRecipeRepeat = function() end,
  }
  IsPlayerSpell = function(id) return learned[id] == true end
  -- the Make button is visible with the window alone (in the game a hidden parent hides it: IsVisible)
  local made = CreateFrame
  CreateFrame = function(kind, name, ...)
    local f = made(kind, name, ...)
    if name == "ForeverWowCraftMake" then f.IsVisible = function() return window end end
    return f
  end
"""
AFTER = """
  ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button") } }
  ns.inv.Char().skills[185] = skill
  Fire("SKILL_LINES_CHANGED"); RunTimers()
"""


def game(doc, known, saved=""):
    lua = _game(doc, saved=saved + BEFORE + "".join(f"learned[{s}] = true; " for s in known))
    lua.execute(AFTER)
    return lua


def bags(lua, held):
    """The bags hold `held` ({item: units}) now; the game says so (BAG_UPDATE_DELAYED), and the window's count follows."""
    slots = ", ".join(f"{{ {i}, {n} }}" for i, n in held.items())
    lua.execute(f"bags[0] = {{ {slots} }}; Fire('BAG_UPDATE_DELAYED'); RunTimers()")


def open_window(lua):
    lua.execute('window = true; Fire("TRADE_SKILL_SHOW")')


def close_window(lua):
    lua.execute('window = false; Fire("TRADE_SKILL_CLOSE")')


def passes(lua, n=1):
    """The 5 s pass without the window, `n` times (Craft.lua's own ticker)."""
    lua.execute("for _ = 1, %d do for _, t in ipairs(tickers) do if t[1] == 5 and debug.getinfo(t[2], 'S').source == 'Craft.lua' then t[2]() end end end" % n)


def arrow(lua):
    """The arrow as kept for the character: (title, note, by)."""
    a = lua.eval("ns.inv.Char().arrow")
    return (strip(a.title), strip(a.note) if a.note else None, a.by) if a else None


def trainer_doc():
    """The Clam Chowder stretch, its recipe a trainer's (no scroll): the bags' cakes first, "Then learn Clam Chowder at the
    trainer" the arrow's note."""
    doc = chowder_doc()
    del doc["plans"]["cooking-trainer"]["steps"][2]["learn"]
    return doc


# the soup's stretch of the cooking route at 120: the spells a cook has, and a trainer's recipe not learned yet
SOUP_KNOWN = (2549, 3372, 3377, 6500)
CHOWDER_KNOWN = (3377, 6418, 3371, 3372)


def test_a_recipe_learned_at_the_trainer_with_the_window_closed_moves_the_arrow_on():
    """The report: the window says to make cakes from the bags, then learn Clam Chowder at the trainer; the window closed, the
    recipe trained: the arrow says to make the chowder from the bags, the window still closed."""
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = game(trainer_doc(), CHOWDER_KNOWN)
    bags(lua, {FIN: 6, LEG: 9, SPICES: 7, CLAM: 3, MILK: 3, MILD: 3})
    open_window(lua)
    assert strip(lua.eval("ForeverWowCraftMake.verdict.text")) == "Make 4 Gooey Spider Cake"
    assert strip(lua.eval("ForeverWowCraftMake.verdict.aside.text")) == "Then learn Clam Chowder at the trainer"
    assert arrow(lua)[0] == "Make 4 Gooey Spider Cake" and arrow(lua)[2] == "panel"
    close_window(lua)
    passes(lua, 3)
    assert arrow(lua)[0] == "Make 4 Gooey Spider Cake" and arrow(lua)[2] == "panel"           # nothing changed: the window's arrow
    lua.execute(f'learned[{SPELL_CHOWDER}] = true; Fire("NEW_RECIPE_LEARNED", {SPELL_CHOWDER})')
    assert arrow(lua)[0] == "Make 3 Clam Chowder" and arrow(lua)[2] == "headless", arrow(lua)
    assert lua.eval("ForeverWowCraftArrow.text.text") == "Cooking\nMake 3 Clam Chowder"
    passes(lua, 3)
    assert arrow(lua)[0] == "Make 3 Clam Chowder"


def test_an_item_from_the_bank_moves_the_arrow_on():
    if lupa is None:
        return
    lua = game(cooking_doc(), SOUP_KNOWN)
    lua.execute(f"bank[{FIN}] = 1; Fire('BANKFRAME_OPENED')")
    bags(lua, {FIN: 1, LEG: 1, SPICES: 1})
    lua.execute("Fire('BANKFRAME_CLOSED')")
    open_window(lua)
    assert arrow(lua)[:2] == ("Take 1 Murloc Fin from the bank", "1 Murloc Fin: bank") and arrow(lua)[2] == "panel"
    close_window(lua)
    passes(lua, 2)
    assert arrow(lua)[0] == "Take 1 Murloc Fin from the bank"
    lua.execute(f"bank[{FIN}] = 0; Fire('BANKFRAME_OPENED')")                     # at the bank: the fin taken out
    bags(lua, {FIN: 2, LEG: 1, SPICES: 1})
    lua.execute("Fire('BANKFRAME_CLOSED')")
    passes(lua)
    assert arrow(lua)[0] == "Make 1 Murloc Fin Soup" and arrow(lua)[2] == "headless", arrow(lua)


def test_an_item_from_the_mailbox_moves_the_arrow_on():
    """The window's arrow says to make one soup from the bags (no place to point at: the arrow the pass left be); two fins
    and a Hot Spices waiting in the mail are taken: two soups."""
    if lupa is None:
        return
    lua = game(cooking_doc(), SOUP_KNOWN)
    bags(lua, {FIN: 2, SPICES: 1})
    lua.execute(f'mail[1] = {{ {{ {FIN}, 2 }}, {{ {SPICES}, 1 }} }}; Fire("MAIL_SHOW"); Fire("MAIL_INBOX_UPDATE"); RunTimers(); Fire("MAIL_CLOSED")')
    open_window(lua)
    assert arrow(lua)[0] == "Make 1 Murloc Fin Soup" and arrow(lua)[2] == "panel", arrow(lua)
    close_window(lua)
    passes(lua, 2)
    assert arrow(lua)[0] == "Make 1 Murloc Fin Soup" and arrow(lua)[2] == "panel"
    lua.execute('Fire("MAIL_SHOW"); mail[1] = nil')                                 # at the mailbox: both taken
    bags(lua, {FIN: 4, SPICES: 2})
    lua.execute('Fire("MAIL_INBOX_UPDATE"); RunTimers(); Fire("MAIL_CLOSED")')
    assert arrow(lua)[0] == "Make 2 Murloc Fin Soup" and arrow(lua)[2] == "headless", arrow(lua)
    passes(lua, 3)
    assert arrow(lua)[0] == "Make 2 Murloc Fin Soup"


def test_an_item_bought_from_a_vendor_moves_the_arrow_on():
    """Four fins and one Hot Spices: one soup, the window says; a second Hot Spices bought from a vendor: two."""
    if lupa is None:
        return
    lua = game(cooking_doc(), SOUP_KNOWN)
    bags(lua, {FIN: 4, SPICES: 1})
    open_window(lua)
    assert arrow(lua)[0] == "Make 1 Murloc Fin Soup" and arrow(lua)[2] == "panel", arrow(lua)
    close_window(lua)
    passes(lua, 2)
    assert arrow(lua)[0] == "Make 1 Murloc Fin Soup" and arrow(lua)[2] == "panel"
    lua.execute("money = money - 20; Fire('PLAYER_MONEY')")                        # bought: the gold first, then the bags
    assert arrow(lua)[0] == "Make 1 Murloc Fin Soup"
    bags(lua, {FIN: 4, SPICES: 2})
    assert arrow(lua)[0] == "Make 2 Murloc Fin Soup" and arrow(lua)[2] == "headless", arrow(lua)


def test_the_same_verdict_leaves_the_windows_arrow_though_the_pass_knows_less():
    """The window says the soup needs an anvil (a stand-in's place; the client says so with the window open only): the pass
    without the window would make the soup. Nothing having changed, the window's arrow stays, pass after pass, bag event after
    bag event, and after a reload; something changing moves it on, and nothing turns it back."""
    if lupa is None:
        return
    lua = game(cooking_doc(), SOUP_KNOWN)
    lua.execute('reqs[3372] = { { name = "Anvil", met = false, type = 0 } }')
    bags(lua, {FIN: 2, SPICES: 1})
    open_window(lua)
    assert strip(lua.eval("ForeverWowCraftMake.verdict.text")) == "Needs Anvil"
    windows = arrow(lua)
    assert windows[1:] == ("Needs Anvil", "panel"), windows
    close_window(lua)
    for _ in range(4):
        passes(lua, 3)
        lua.execute("Fire('BAG_UPDATE_DELAYED'); Fire('PLAYER_MONEY'); RunTimers()")
        assert arrow(lua) == windows, arrow(lua)
    # a reload: the arrow back as it was, and the passes after it leave it (they make the same of things as the first one)
    saved = "FWCS_DB = " + lua_literal(lua.eval("FWCS_DB")) + f"\nbags = {{ [0] = {{ {{ {FIN}, 2 }}, {{ {SPICES}, 1 }} }} }}\n"
    fresh = game(cooking_doc(), SOUP_KNOWN, saved=saved)
    fresh.execute("reqs[3372] = { { name = 'Anvil', met = false, type = 0 } }")
    assert arrow(fresh) == windows, arrow(fresh)
    fresh.execute('Fire("PLAYER_ENTERING_WORLD"); RunTimers()')
    assert arrow(fresh) == windows, arrow(fresh)
    passes(fresh, 3)
    assert arrow(fresh) == windows, arrow(fresh)
    # the bags change: two soups now, the pass's own verdict, and it stays the pass's
    for lu in (lua, fresh):
        bags(lu, {FIN: 4, SPICES: 2})
        assert arrow(lu)[0] == "Make 2 Murloc Fin Soup" and arrow(lu)[2] == "headless", arrow(lu)
        passes(lu, 3)
        lu.execute("Fire('BAG_UPDATE_DELAYED'); RunTimers()")
        assert arrow(lu)[0] == "Make 2 Murloc Fin Soup" and arrow(lu)[2] == "headless", arrow(lu)
    # the window opened again sets its own, and closed, keeps it while nothing changes
    open_window(lua)
    assert arrow(lua) == windows
    close_window(lua)
    passes(lua, 3)
    assert arrow(lua) == windows


def test_keep_arrow_unticked_and_a_fight_are_as_before():
    if lupa is None:
        return
    lua = game(trainer_doc(), CHOWDER_KNOWN)
    bags(lua, {FIN: 6, LEG: 9, SPICES: 7, CLAM: 3, MILK: 3, MILD: 3})
    open_window(lua)
    lua.execute("ns.Settings().arrowKeep = false")
    close_window(lua)
    assert arrow(lua) is None
    lua.execute(f'learned[{SPELL_CHOWDER}] = true; Fire("NEW_RECIPE_LEARNED", {SPELL_CHOWDER})')
    passes(lua)
    assert arrow(lua) is None
    # in a fight the pass waits, and runs once it is over
    lua = game(trainer_doc(), CHOWDER_KNOWN)
    bags(lua, {FIN: 6, LEG: 9, SPICES: 7, CLAM: 3, MILK: 3, MILD: 3})
    open_window(lua)
    close_window(lua)
    lua.execute(f'InCombatLockdown = function() return true end; learned[{SPELL_CHOWDER}] = true; Fire("NEW_RECIPE_LEARNED", {SPELL_CHOWDER})')
    passes(lua)
    assert arrow(lua)[0] == "Make 4 Gooey Spider Cake"
    lua.execute('InCombatLockdown = function() return false end; Fire("PLAYER_REGEN_ENABLED")')
    assert arrow(lua)[0] == "Make 3 Clam Chowder"


def test_a_recipe_just_learned_that_the_window_never_listed():
    """The open question of the change: a recipe learned with the window closed is in no record of the window's list, so its
    colour is the client's (api.Colour) or none. The step's own recipe needs no colour to be made from the bags; a stand-in's
    colour, where the client gives none, is the route's chance (the cake's here), so the verdict is the same either way."""
    if lupa is None:
        return
    lua = game(trainer_doc(), CHOWDER_KNOWN)
    assert lua.eval("(ns.inv.Char().learned or {})[185]") is None                     # the window never listed anything
    bags(lua, {FIN: 6, LEG: 9, SPICES: 7, CLAM: 3, MILK: 3, MILD: 3})
    lua.execute(f'learned[{SPELL_CHOWDER}] = true; Fire("NEW_RECIPE_LEARNED", {SPELL_CHOWDER})')
    assert lua.eval('ns.craft.Standing("cooking").text') == "Make 3 Clam Chowder"
    bags(lua, {FIN: 6, LEG: 9, SPICES: 7})                                             # no chowder from the bags: the cake, by the route's chance
    assert lua.eval('ns.craft.Standing("cooking").text') == "Make 4 Gooey Spider Cake"


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
