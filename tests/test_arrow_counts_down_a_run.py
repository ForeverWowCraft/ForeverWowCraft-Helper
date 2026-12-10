"""The count on the arrow follows a Make-button run (9 Dec 2026). A player crafting with the Make button saw "Make 4 Murloc Fin
Soup" stand still craft after craft: while a click's crafting is under way the verdict holds until the cast ends (Craft.lua,
Refresh: the bags change with every craft, and the words and the arrow flickered along, 12 Oct 2026), so nothing moved.

What is held here: each craft of the run the client says succeeded (UNIT_SPELLCAST_SUCCEEDED, the run's spell) takes one off the
count in the words, on the button and on the arrow, and nothing else: the verdict is not worked out again mid-run, so the arrow's
target, the step, the note and the note's next thing stay as they are, whatever the bags say between two casts. Another spell's
cast counts nothing; the last craft changes nothing (the verdict after the run says what is next). Crafting by hand, without the
Make button, nothing is held and the words follow the bags as before.

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_arrow_follows_closed_window_changes import SOUP_KNOWN, arrow, bags, game, open_window  # noqa: E402
from test_bags_first import FIN, SPICES, cooking_doc, strip  # noqa: E402
from test_ingame import lupa  # noqa: E402

SOUP = 3372                         # Murloc Fin Soup's spell


def words(lua):
    return strip(lua.eval("ForeverWowCraftMake.verdict.text"))


def whole(lua):
    """Everything about the arrow but its words: what it points at, its note, its next thing, who set it, its symbol."""
    a = lua.eval("ns.inv.Char().arrow")
    aside = lua.eval("ForeverWowCraftMake.verdict.aside")
    return (a.place, a.note, a.profession, a.by, a.make, aside and aside.text, lua.eval("ForeverWowCraftMake.verdict.to"),
            lua.eval("ForeverWowCraftMake.verdict.spell"))


def click(lua):
    lua.execute("crafted = {}; C_TradeSkillUI.CraftRecipe = function(id, n) table.insert(crafted, { id, n }) end; "
                "ForeverWowCraftMake.scripts.OnClick(ForeverWowCraftMake); casting = true; "
                "UnitCastingInfo = function() if casting then return 'Murloc Fin Soup' end end")


def made(lua, fins, spices, spell=SOUP):
    """A craft done: the bags as they are after it, the client's events in the order it gives them."""
    bags(lua, {FIN: fins, SPICES: spices})
    lua.execute(f'Fire("UNIT_SPELLCAST_SUCCEEDED", "player", "Cast-1", {spell})')


def test_each_craft_of_a_run_takes_one_off_the_count_and_nothing_else_moves():
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = game(cooking_doc(), SOUP_KNOWN)
    bags(lua, {FIN: 8, SPICES: 4})
    open_window(lua)
    assert words(lua) == "Make 4 Murloc Fin Soup" and arrow(lua)[0] == "Make 4 Murloc Fin Soup"
    before = whole(lua)
    click(lua)
    assert [list(r.values()) for r in lua.eval("crafted").values()] == [[SOUP, 4]]
    made(lua, 6, 3)
    assert words(lua) == "Make 3 Murloc Fin Soup" and arrow(lua)[0] == "Make 3 Murloc Fin Soup", arrow(lua)
    assert lua.eval("ForeverWowCraftArrow.text.text") == "Cooking\nMake 3 Murloc Fin Soup"
    assert whole(lua) == before
    # between two casts the bags may say anything (a stack split, a loot): the verdict holds, the count is the run's
    bags(lua, {FIN: 1, SPICES: 0})
    lua.execute("Fire('TRADE_SKILL_LIST_UPDATE')")
    assert words(lua) == "Make 3 Murloc Fin Soup" and whole(lua) == before
    made(lua, 4, 2)
    assert arrow(lua)[0] == "Make 2 Murloc Fin Soup" and words(lua) == "Make 2 Murloc Fin Soup" and whole(lua) == before
    # another spell's cast (a mount, a buff) counts nothing
    lua.execute('Fire("UNIT_SPELLCAST_SUCCEEDED", "player", "Cast-2", 458); Fire("UNIT_SPELLCAST_SUCCEEDED", "party1", "Cast-3", 3372)')
    assert arrow(lua)[0] == "Make 2 Murloc Fin Soup"
    made(lua, 2, 1)
    assert arrow(lua)[0] == "Make 1 Murloc Fin Soup"
    made(lua, 0, 0)                                                  # the last: nothing said until the run is over
    assert arrow(lua)[0] == "Make 1 Murloc Fin Soup" and whole(lua) == before
    # the run over (the cast ended): the verdict again, from the bags as they are
    lua.execute("casting = false; Fire('BAG_UPDATE_DELAYED'); RunTimers()")
    assert words(lua).startswith("Buy"), words(lua)
    assert arrow(lua)[0] != "Make 1 Murloc Fin Soup"


def test_the_count_survives_a_reload_and_a_right_click_keeps_the_arrow_away():
    if lupa is None:
        return
    lua = game(cooking_doc(), SOUP_KNOWN)
    bags(lua, {FIN: 8, SPICES: 4})
    open_window(lua)
    click(lua)
    lua.execute('ForeverWowCraftArrow.scripts.OnMouseUp(ForeverWowCraftArrow, "RightButton")')
    assert lua.eval("ForeverWowCraftArrow.shown") is False
    made(lua, 6, 3)
    assert lua.eval("ForeverWowCraftArrow.shown") is False                       # put away: it stays away
    assert arrow(lua)[0] == "Make 3 Murloc Fin Soup"                              # what a reload brings back is the count now
    assert lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].arrow.title') == "Make 3 Murloc Fin Soup"


def test_crafting_by_hand_follows_the_bags_as_before():
    """Create All in the game's own window, not the Make button: nothing is held, the words follow each bag change."""
    if lupa is None:
        return
    lua = game(cooking_doc(), SOUP_KNOWN)
    bags(lua, {FIN: 8, SPICES: 4})
    open_window(lua)
    lua.execute("UnitCastingInfo = function() return 'Murloc Fin Soup' end")
    bags(lua, {FIN: 6, SPICES: 3})
    assert words(lua) == "Make 3 Murloc Fin Soup" and arrow(lua)[0] == "Make 3 Murloc Fin Soup"
    lua.execute(f'Fire("UNIT_SPELLCAST_SUCCEEDED", "player", "Cast-1", {SOUP})')     # no run: the success counts nothing on its own
    assert arrow(lua)[0] == "Make 3 Murloc Fin Soup"


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
