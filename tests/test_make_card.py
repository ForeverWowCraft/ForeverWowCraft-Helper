"""The Make button says what it does (1.9.0, the UI experiment). Until then the button on the profession window was the
project's mark alone, a glow round it in the colour of what a click does, the words only in its tooltip and in chat.

What is held here: the button is a card with the mark, the word of what the click does in small capitals (MAKE, BUY, LEARN ...)
in that colour, what it is about under it ("4 Murloc Fin Soup"), and a grey line: the next thing, else what the click does.
During a run of crafts a bar and "N of M, stops at skill S" count the run's crafts; when the step's end stops the run, the grey
line says so until the next click. A verdict that is no action ("No profession open") is said whole under the project's name.
The click, the tooltip, the glow and the verdict itself are as before (the other tests hold those).

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_arrow_follows_closed_window_changes import SOUP_KNOWN, bags, game, open_window  # noqa: E402
from test_bags_first import FIN, SPICES, cooking_doc, strip  # noqa: E402
from test_ingame import lupa  # noqa: E402

SOUP = 3372                         # Murloc Fin Soup's spell
DOT = " · "


def card(lua):
    """The card as shown: (word, line, sub, bar shown)."""
    return (lua.eval("ForeverWowCraftMake.word.text"), strip(lua.eval("ForeverWowCraftMake.line.text")),
            strip(lua.eval("ForeverWowCraftMake.sub.text")), lua.eval("ForeverWowCraftMake.bar.shown"))


def click(lua):
    lua.execute("crafted = {}; C_TradeSkillUI.CraftRecipe = function(id, n) table.insert(crafted, { id, n }) end; "
                "ForeverWowCraftMake.scripts.OnClick(ForeverWowCraftMake); casting = true; "
                "UnitCastingInfo = function() if casting then return 'Murloc Fin Soup' end end")


def made(lua, fins, spices):
    bags(lua, {FIN: fins, SPICES: spices})
    lua.execute(f'Fire("UNIT_SPELLCAST_SUCCEEDED", "player", "Cast-1", {SOUP})')


def test_the_words_split_into_the_cards_word_and_line():
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = game(cooking_doc(), SOUP_KNOWN)
    split = lambda text: tuple(lua.eval(f'{{ ns.craft.CardWords("{text}") }}').values())  # noqa: E731
    assert split("Make 15 Heavy Linen Gloves") == ("MAKE", "15 Heavy Linen Gloves")
    assert split("Buy from a vendor (2) and the auction house (3)") == ("BUY", "from a vendor (2) and the auction house (3)")
    assert split("Needs Anvil") == ("NEEDS", "Anvil")
    assert split("Short 3g 20s: farm gold") == ("SHORT", "3g 20s: farm gold")
    assert split("Route done at skill 90") == ("FOREVERWOWCRAFT", "Route done at skill 90")
    assert split("No profession open") == ("FOREVERWOWCRAFT", "No profession open")


def test_the_card_says_the_verdict_and_counts_a_run():
    if lupa is None:
        return
    lua = game(cooking_doc(), SOUP_KNOWN)
    bags(lua, {FIN: 8, SPICES: 4})
    open_window(lua)
    word, line, sub, bar = card(lua)
    assert (word, line, bar) == ("MAKE", "4 Murloc Fin Soup", False)
    tip = list(lua.eval("ForeverWowCraftMake.verdict.tip").values())
    aside = lua.eval("ForeverWowCraftMake.verdict.aside")
    assert sub == strip(aside.text if aside else tip[-1])                 # the next thing, else what the click does
    to = lua.eval("ForeverWowCraftMake.verdict.to")
    click(lua)
    assert card(lua)[2:] == (f"0 of 4{DOT}stops at skill {to}", True)
    made(lua, 6, 3)
    assert card(lua)[:2] == ("MAKE", "3 Murloc Fin Soup")                 # the count in the words goes down, as on the arrow
    assert card(lua)[2:] == (f"1 of 4{DOT}stops at skill {to}", True)
    made(lua, 4, 2)
    made(lua, 2, 1)
    assert card(lua)[2] == f"3 of 4{DOT}stops at skill {to}"
    made(lua, 0, 0)
    assert card(lua)[2] == f"4 of 4{DOT}stops at skill {to}"              # the last: the run is whole


def test_the_steps_end_stops_the_run_and_the_card_says_so_until_the_next_click():
    if lupa is None:
        return
    lua = game(cooking_doc(), SOUP_KNOWN)
    bags(lua, {FIN: 8, SPICES: 4})
    open_window(lua)
    to = lua.eval("ForeverWowCraftMake.verdict.to")
    click(lua)
    lua.execute(f"skill = {to}; ns.inv.Char().skills[185] = skill; casting = false; Fire('SKILL_LINES_CHANGED')")
    assert card(lua)[2:] == (f"Stopped at skill {to}, the step's end. Click for what comes next.", False)
    lua.execute("Fire('BAG_UPDATE_DELAYED'); RunTimers()")
    assert card(lua)[2].startswith(f"Stopped at skill {to}")                 # it stays while nothing is clicked
    click(lua)
    assert not card(lua)[2].startswith("Stopped ")


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
