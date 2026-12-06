"""The arrow when the /fwc window's pick is a profession the character has not learned (3 Dec 2026). Players asked how to
track another profession: the arrow stayed on cooking while the window showed the alchemy route they had picked, by design,
since nothing may be made or bought for a profession the character cannot craft in. Now the arrow says so and leads to
learning it: "Learn Enchanting from a trainer first", at the nearest trainer of it that serves the character (its faction,
and one that trains from the first point and teaches the first rank), and the window says the same in one line. The
shopping list has nothing meanwhile. A third primary profession cannot be learned: the arrow and the window say "You
already have two primary professions" instead. Once learned, the arrow walks the route as ever, and a pick of a profession
the character has is served as before.

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_ingame import PLACES_GAME, _game, lupa  # noqa: E402
from test_plans import document  # noqa: E402

# enchanting trainers in Orgrimmar, the player (Horde) at 0.50, 0.50 on a map 1000 yd across: the nearest trains from
# enchanting 50, the next serves the Alliance alone, the next teaches recipes only (a rank reach of 0); Kray, 100 yd off,
# is the Apprentice trainer for the Horde
TRAINERS = ('{ { 1454, 0.50, 0.505, "trainer", "enchanting", "Journeyman", 150, nil, nil, 50, faction = "Horde" }, '
            '{ 1454, 0.50, 0.51, "trainer", "enchanting", "Alliance Only", 75, faction = "Alliance" }, '
            '{ 1454, 0.50, 0.52, "trainer", "enchanting", "Specialist", 0 }, '
            '{ 1454, 0.50, 0.60, "trainer", "enchanting", "Kray", 75, faction = "Horde" }, '
            '{ 1454, 0.50, 0.55, "trainer", "cooking", "Cook", 75 } }')
LEARN_LINE = "Learn Enchanting from a trainer first: Enchanting trainer: Kray, 100 yd. The whole route is shown, from skill 1."
SKILLS = ('GetNumSkillLines = function() return %d end; '
          'GetSkillLineInfo = function(i) if i == 1 then return "Professions", true end %s return "Tailoring", false, false, skill end')


def _plain(text):
    return re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", text)


def _setup(doc=None):
    lua = _game(doc)
    lua.execute(PLACES_GAME)
    lua.execute("C_Item.GetItemCount = GetItemCount; GetItemCount = nil; skill = 44; bags[0] = {}; "
                "map = 1454; FWCS_SEED.places = %s; px, py = 0.50, 0.50; ns.NotePlace('auction', '')" % TRAINERS)
    return lua


def _arrow(lua):
    """The arrow as kept for the character: (title, note, profession)."""
    a = lua.eval("ns.inv.Char().arrow")
    return (a.title, a.note, a.profession) if a else None


def _pick(lua, name):
    """A click on the window's profession button."""
    lua.execute('if not ForeverWowCraftWindow or not ForeverWowCraftWindow:IsShown() then ns.ToggleWindow() end')
    lua.execute('_G["ForeverWowCraftProfession%s"].scripts.OnClick()' % name)


def _window(lua):
    return _plain(lua.eval("AllText()"))


def test_a_pick_not_learned_leads_to_its_trainer_and_the_window_says_the_same():
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = _setup()
    lua.execute('ns.inv.Char().making = "tailoring"')          # the tailoring panel was opened before: the arrow was "stuck" on it
    lua.execute('Fire("BAG_UPDATE_DELAYED")')
    assert _arrow(lua)[2] == "Tailoring"
    _pick(lua, "Enchanting")
    assert lua.eval("ns.UnlearnedPick()") == "enchanting" and lua.eval("ns.ChosenProfession()") == "enchanting"
    assert _arrow(lua) == ("Enchanting trainer: Kray", "Learn Enchanting from a trainer first", "Enchanting")
    assert lua.eval("ns.inv.Char().arrow.place.name") == "Kray"
    assert LEARN_LINE in _window(lua), _window(lua)
    assert "You do not have Enchanting" not in _window(lua)          # the one line in the place of the old notice
    # the shopping list has nothing for it, nor for the tailoring the button served before
    assert lua.eval("#ns.craft.Shopping()") == 0
    # the 5 s pass and a bag change keep it there
    lua.execute('Fire("BAG_UPDATE_DELAYED")')
    assert _arrow(lua)[1] == "Learn Enchanting from a trainer first"


def test_a_pick_the_character_has_is_served_as_before():
    if lupa is None:
        return
    lua = _setup()
    _pick(lua, "Enchanting")
    assert _arrow(lua)[2] == "Enchanting"
    _pick(lua, "Tailoring")                                          # back to its own: the arrow and the list follow it again
    assert lua.eval("ns.UnlearnedPick()") is None
    title, note, profession = _arrow(lua)
    assert profession == "Tailoring" and "Learn Enchanting" not in (note or "") and "Enchanting" not in title
    assert lua.eval("ns.craft.Shopping().title").startswith("White Linen Shirt")
    assert "Learn Enchanting" not in _window(lua) and "two primary" not in _window(lua)


def test_once_learned_the_arrow_walks_the_route():
    if lupa is None:
        return
    lua = _setup()
    lua.execute('ns.inv.Char().making = "tailoring"')
    _pick(lua, "Enchanting")
    assert _arrow(lua)[1] == "Learn Enchanting from a trainer first"
    # taught at the trainer: the skill line is there, at 1
    lua.execute(SKILLS % (3, 'if i == 2 then return "Enchanting", false, false, 1 end') + '; Fire("SKILL_LINES_CHANGED")')
    assert lua.eval("ns.UnlearnedPick()") is None and lua.eval("ns.OwnProfession()") == "enchanting"
    title, note, profession = _arrow(lua)
    assert profession == "Enchanting" and note != "Learn Enchanting from a trainer first" and not title.startswith("Enchanting trainer"), (title, note)
    assert lua.eval("ns.craft.Shopping().title").startswith("Enchant Bracer - Minor Health")
    lua.execute("ns.RefreshWindow()")
    assert "Learn Enchanting" not in _window(lua)


def test_a_secondary_profession_is_always_a_trainers():
    if lupa is None:
        return
    lua = _setup()
    lua.execute("GetProfessions = function() return 1, 2 end")      # two primary professions: cooking is no third
    _pick(lua, "Cooking")
    assert _arrow(lua) == ("Cooking trainer: Cook", "Learn Cooking from a trainer first", "Cooking")


def test_two_primary_professions_already():
    if lupa is None:
        return
    # the client says so: two primary professions (a gathering one among them, which no route covers)
    lua = _setup()
    lua.execute("GetProfessions = function() return 1, 2 end")
    _pick(lua, "Enchanting")
    assert _arrow(lua) == ("You already have two primary professions", "Unlearn one to learn Enchanting", "Enchanting")
    assert lua.eval("ns.inv.Char().arrow.place") is None             # pointed nowhere: the words alone
    assert ("You already have two primary professions: unlearn one to learn Enchanting. The whole route is shown, from skill 1."
            in _window(lua)), _window(lua)
    assert "Kray" not in _window(lua) and lua.eval("#ns.craft.Shopping()") == 0
    # one primary profession: the trainer
    lua.execute("GetProfessions = function() return 1, nil end; Fire('BAG_UPDATE_DELAYED')")
    assert _arrow(lua)[1] == "Learn Enchanting from a trainer first"
    # a client without GetProfessions: the professions with routes the character has tell, when there are two
    doc = document()
    doc["plans"]["alchemy-trainer"] = dict(doc["plans"]["enchanting-trainer"], profession="alchemy", skill_line=171)
    lua = _setup(doc)
    lua.execute(SKILLS % (3, 'if i == 2 then return "Enchanting", false, false, 30 end') + '; ns.inv.NoteSkills()')
    _pick(lua, "Alchemy")
    assert _arrow(lua)[0] == "You already have two primary professions"
    lua.execute(SKILLS % (2, "") + '; Fire("SKILL_LINES_CHANGED")')                    # one of them: the trainer (no alchemist seen)
    assert _arrow(lua)[1] == "Learn Alchemy from a trainer first"
    lua.execute("ns.RefreshWindow()")
    assert "Learn Alchemy from a trainer first: no alchemy trainer seen yet. The whole route is shown, from skill 1." in _window(lua)


def test_a_character_with_no_profession_is_sent_to_the_trainer_of_its_pick():
    if lupa is None:
        return
    lua = _setup()
    lua.execute('GetSkillLineInfo = function() return "Professions", true end; ns.inv.NoteSkills()')
    lua.execute("ns.ToggleWindow()")
    assert "This character has no profession yet." in _window(lua)    # nothing picked: as before
    assert lua.eval("ns.UnlearnedPick()") is None
    _pick(lua, "Enchanting")
    assert _arrow(lua)[1] == "Learn Enchanting from a trainer first" and LEARN_LINE in _window(lua)


def test_the_pick_is_kept_across_a_reload():
    if lupa is None:
        return
    saved = 'FWCS_DB = { __chars = { ["Stonespine|Thrallson"] = { picked = "enchanting" } } }'
    lua = _game(saved=saved)
    lua.execute(PLACES_GAME)
    lua.execute("map = 1454; FWCS_SEED.places = %s; px, py = 0.50, 0.50; ns.NotePlace('auction', ''); Fire('PLAYER_ENTERING_WORLD'); RunTimers()" % TRAINERS)
    assert lua.eval("ns.inv.Char().picked") == "enchanting"
    assert _arrow(lua) == ("Enchanting trainer: Kray", "Learn Enchanting from a trainer first", "Enchanting")
    # the client's skill list still empty at the first moments of a login: nothing is said of what it cannot tell
    lua.execute("GetNumSkillLines = function() return 0 end")
    assert lua.eval("ns.UnlearnedPick()") is None


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
