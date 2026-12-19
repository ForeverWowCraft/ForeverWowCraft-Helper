"""The arrow as a card (1.9.0, the UI experiment). Until then the arrow was bare: the arrow's texture with its words under
it in the game's yellow, the note in brackets, hard to read over bright scenery.

What is held here: by default the arrow is a card, the arrow in a round well at its left and the words beside it, each line
in its colour (the profession grey-blue, where to go in white, how far in gold, the note grey and without brackets), as tall
as its words. The options page's box "A backing behind the arrow" (on by default, Defaults puts it back) gives the bare
arrow, its words as they were, and back. What the words say is the same either way (arrow.words, which the other tests read).
The options page's arrow and reminder boxes print nothing in chat (they show the switch); the commands typed still answer.

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_ingame import _game, lupa  # noqa: E402

BOX = 8                             # the options page's box "A backing behind the arrow", after the arrow's own two


def tick(lua, on):
    lua.execute(f"local b = ns.options.boxes[{BOX}]; b.GetChecked = function() return {'true' if on else 'false'} end; b.scripts.OnClick(b)")


def test_the_arrow_is_a_card_unless_the_box_says_bare():
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = _game()
    assert lua.eval(f"ns.options.boxes[{BOX}].label.text") == "A backing behind the arrow"
    assert lua.eval(f"ns.options.boxes[{BOX}].get()") is True                       # on by default
    lua.execute('ns.SetArrow(nil, "Tailoring trainer: Thrallson", false, "Learn Brown Linen Vest first", "Tailoring")')
    arrow = lambda path: lua.eval("ForeverWowCraftArrow." + path)  # noqa: E731
    words = "Tailoring\nTrainer: Thrallson\n(Learn Brown Linen Vest first)"
    assert arrow("shown") is True and arrow("words") == words and arrow("well.shown") is True
    assert arrow("text.text") == "|cff9fb0cfTailoring|r\n|cffffffffTrainer: Thrallson|r\n|cff9fb0cfLearn Brown Linen Vest first|r"
    assert arrow("height") == 62                                                     # the well and its margins: the words are short
    lua.execute("ForeverWowCraftArrow.text.GetStringHeight = function() return 70 end; ForeverWowCraftArrow.scripts.OnUpdate(ForeverWowCraftArrow, 1)")
    assert arrow("height") == 90                                                     # as tall as its words
    tick(lua, False)
    assert lua.eval("FWCS_DB.__ui.arrowCard") is False and arrow("well.shown") is False
    assert arrow("text.text") == words and arrow("words") == words                    # the bare arrow's words, as before
    tick(lua, True)
    assert arrow("well.shown") is True and arrow("text.text").startswith("|cff9fb0cfTailoring|r")
    tick(lua, False)
    lua.execute("ns.options:OnDefault()")
    assert lua.eval("FWCS_DB.__ui.arrowCard") is None and arrow("well.shown") is True


def test_the_options_boxes_say_nothing_in_chat_and_the_typed_command_still_does():
    """Less chat (1.9.0): a box shows its switch itself, so ticking it prints nothing; the command typed still answers."""
    if lupa is None:
        return
    lua = _game()
    count = lambda: len(lua.eval("printed"))  # noqa: E731
    before = count()
    for box, on in ((6, False), (6, True), (13, False), (13, True)):          # the arrow, the reload reminder
        lua.execute(f"local b = ns.options.boxes[{box}]; b.GetChecked = function() return {'true' if on else 'false'} end; b.scripts.OnClick(b)")
    assert count() == before and lua.eval("ns.Settings().arrow") is None and lua.eval("ns.remind.Enabled()") is True
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("arrow off")')
    assert lua.eval("printed[#printed]").endswith("the arrow is off (/fwcs arrow on brings it back)")
    lua.execute('SlashCmdList.FOREVERWOWCRAFTSCANNER("remind off")')
    assert "reload reminder off" in lua.eval("printed[#printed]")


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
