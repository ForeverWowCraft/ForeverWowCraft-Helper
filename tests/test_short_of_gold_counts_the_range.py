"""The arrow's "Short of gold" counts the range the /fwc window counts (30 Nov 2026). A leatherworker at skill 145, the window's range
145 to 150 (the slider's right end, and the rank's cap until Expert is trained), 9g 10s in the bags, 2 Heavy Leather and 4 Moss Agate
in hand, the next stretch Barbaric Leggings (145 to 175, 36 crafts, its pattern to buy). The window said "5 crafts. To buy: 1g 36s ...
Gold in your bags, 9g 10s: enough for all of this." The arrow said "Short 2g 54s: farm gold or farm 360 Heavy Leather, 36 Moss Agate".

Cause: the arrow's verdict and the shopping list took the next thing to make (ns.NextCraft) for the step's whole stretch, cut only by
"only as far as the gold goes"; the window counts from the skill to its range's right end. The verdict's list (36 crafts' goods and the
pattern) was held against the gold (Verdict.lua, Short), and came out short.

Now both count from the character's skill to the first of the window's chosen end, the rank's cap (while crafts still come before
training it) and the gold's reach with the box ticked. With nothing chosen and the cap far off, the step is whole as before, in either mode.

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_bags_first import CLOSED, GAME, strip  # noqa: E402
from test_ingame import _game, lupa  # noqa: E402
from test_plans import document  # noqa: E402

LEATHERWORKING = 165
HEAVY, THREAD, AGATE, LEGGINGS_ITEM, PATTERN = 4234, 2321, 1206, 5739, 5973
SPELL_LEGGINGS, SPELL_EARLIER = 7149, 3760
GOLD = 9 * 10000 + 10 * 100 + 73                # 9g 10s 73c


def leather_doc(skill_up=True) -> dict:
    doc = copy.deepcopy(document())
    if skill_up:
        doc["variants"] = [["trainer", "Skill-up", "plans", "skill"]]
        doc["focus"] = [["profit", "Profit"], ["skill", "Skill-up"]]
    earlier = {"from": 125, "to": 145, "recipe": "Earlier Belt", "spell": SPELL_EARLIER, "crafts": 20, "uses": [[HEAVY, 4], [THREAD, 1]],
               "makes": [4237, 1], "per": [1] * 20, "buy": [HEAVY, THREAD], "craft": []}
    leggings = {"from": 145, "to": 175, "recipe": "Barbaric Leggings", "spell": SPELL_LEGGINGS, "crafts": 36,
                "uses": [[HEAVY, 10], [AGATE, 1], [THREAD, 2]], "makes": [LEGGINGS_ITEM, 1], "per": [1] * 24 + [2] * 6,
                "buy": [HEAVY, AGATE, THREAD], "craft": [], "learn": [PATTERN, 2000]}
    doc["plans"]["leatherworking-trainer"] = {
        "profession": "leatherworking", "skill_line": LEATHERWORKING, "variant": "trainer", "start": 125, "target": 175, "net": -20000,
        "spent": 20000, "sold": 0, "gaps": [], "steps": [earlier, leggings], "made": {}, "sell": {}, "disenchant": [],
        "buy": {str(HEAVY): [200, "ah"], str(THREAD): [100, "vendor"], str(AGATE): [1000, "ah"]}}
    doc["items"].update({str(HEAVY): "Heavy Leather", str(THREAD): "Fine Thread", str(AGATE): "Moss Agate", "4237": "Earlier Belt",
                         str(LEGGINGS_ITEM): "Barbaric Leggings", str(PATTERN): "Pattern: Barbaric Leggings"})
    return doc


def leather_game(skill_up=True):
    """The window closed (the arrow's pass), the character knowing the earlier recipe and not the leggings."""
    lua = _game(leather_doc(skill_up))
    lua.execute(GAME + CLOSED + f"""
      C_TradeSkillUI.GetBaseProfessionInfo = function() return {{ professionID = {LEATHERWORKING}, skillLevel = skill }} end
      cap = 150
      function GetSkillLineInfo(i) if i == 1 then return "Professions", true end return "Leatherworking", false, false, skill, 0, 0, cap end
      learned = {{ [{SPELL_EARLIER}] = true }}
      IsPlayerSpell = function(spell) return learned[spell] == true end
      level = 10
      ns.inv.Char().making = "leatherworking"
      {'ns.Settings().variant = "plans-skill"' if skill_up else ''}
    """)
    return lua


def arrow(lua, skill=145, cap=150, upto=150, gold=GOLD, bags=None, budget=None):
    """The arrow's verdict, as the arrow's pass makes it with the window closed, and the shopping list that follows it."""
    bags = {HEAVY: 2, AGATE: 4} if bags is None else bags
    slots = ", ".join(f"{{ {i}, {n} }}" for i, n in bags.items())
    lua.execute(f"skill = {skill}; cap = {cap or 0}; money = {gold}; ns.inv.Char().skills[{LEATHERWORKING}] = skill; "
                f"ns.inv.Char().upto.leatherworking = {upto or 'nil'}; ns.inv.Char().budget = {budget or '{}'}; "
                f"bags[0] = {{ {slots} }}; ns.inv.Char().mailed = nil; Fire('SKILL_LINES_CHANGED'); Fire('BAG_UPDATE_DELAYED'); RunTimers(); "
                "ns.inv.Char().items = {}; ns.HaveChanged(); ns.inv.NoteSkills()")
    v = lua.eval('ns.craft.Standing and ns.craft.Standing("leatherworking")') or lua.eval(
        f'ns.verdict.Verdict({{ open = {{ id = {LEATHERWORKING}, rank = skill, max = {cap or "nil"} }}, profession = "leatherworking" }})')
    shopping = {}
    if v.shopping:
        for i in range(1, len(v.shopping) + 1):
            e = v.shopping[i]
            shopping[int(e.item)] = (int(e.units), int(e.have or 0))
    lua.execute("__l = ns.craft.Shopping()")
    listed = {int(lua.eval(f"__l[{i}].item")): (int(lua.eval(f"__l[{i}].units")), int(lua.eval(f"__l[{i}].have")))
              for i in range(1, int(lua.eval("#__l")) + 1) if lua.eval(f"__l[{i}].heading") is None}
    return {"text": strip(v.text), "aside": strip(v.aside.text) if v.aside else None, "short": v.short,
            "tip": [strip(t) for t in v.tip.values()], "shopping": shopping, "list": listed, "title": lua.eval("__l.title")}


def test_the_screenshots_case_is_not_short_and_counts_the_5_crafts_to_150():
    if lupa is None:
        return
    lua = leather_game()
    v = arrow(lua)
    assert not v["text"].startswith("Short"), v["text"]
    assert v["text"] == "Buy the recipe for Barbaric Leggings first", v
    assert v["aside"] == "Train Expert Leatherworking", v
    assert v["short"] is None
    # the 5 crafts to 150, as the window counts them: need 50 leather (2 had), 10 thread, 5 agates (4 had), and the pattern
    assert v["shopping"] == {PATTERN: (1, 0), HEAVY: (50, 2), THREAD: (10, 0), AGATE: (5, 4)}, v["shopping"]
    assert "Step: Barbaric Leggings, skill 145 to 150, about 5 crafts." in v["tip"], v["tip"]
    assert "Skill 150 is your cap until the next rank: this step is counted to there." in v["tip"], v["tip"]
    # the list the arrow's click and the auction house show is the same range
    assert v["title"] == "Barbaric Leggings, skill 145 to 150, needs", v["title"]
    assert v["list"][HEAVY] == (50, 2) and v["list"][AGATE] == (5, 4) and v["list"][THREAD] == (10, 0), v["list"]


def test_gold_really_short_for_the_range_says_short_with_the_ranges_quantities():
    if lupa is None:
        return
    lua = leather_game()
    v = arrow(lua, gold=10000)                  # 1g against the range's 1g 36s
    assert v["text"] == "Short 36s 00c: farm gold or farm 48 Heavy Leather, 1 Moss Agate", v["text"]
    assert v["short"] == 3600


def test_a_chosen_end_above_the_cap_is_counted_to_the_cap():
    if lupa is None:
        return
    lua = leather_game()
    v = arrow(lua, upto=160)
    assert v["shopping"][HEAVY] == (50, 2), v["shopping"]
    assert "Skill 150 is your cap until the next rank: this step is counted to there." in v["tip"], v["tip"]


def test_no_cap_near_the_chosen_end_counts():
    if lupa is None:
        return
    lua = leather_game()
    v = arrow(lua, cap=225, upto=160)           # Expert trained: the window's end, 160, holds; 15 crafts
    assert v["shopping"][HEAVY] == (150, 2), v["shopping"]
    assert "The /fwc window's range ends at skill 160: this step is counted to there, as the window counts it." in v["tip"], v["tip"]
    assert v["title"] == "Barbaric Leggings, skill 145 to 160, needs", v["title"]
    # nothing chosen and no cap near: the whole stretch, as before; 9g 10s does not buy it, and the arrow says so
    v = arrow(lua, cap=225, upto=None)
    assert v["shopping"][HEAVY] == (360, 2), v["shopping"]
    assert v["text"].startswith("Short ") and "farm 358 Heavy Leather, 32 Moss Agate" in v["text"], v["text"]
    # no cap read at all: the chosen end alone
    v = arrow(lua, cap=None, upto=150)
    assert v["shopping"][HEAVY] == (50, 2) and not v["text"].startswith("Short"), v


def test_only_as_far_as_the_gold_goes_still_cuts_first():
    if lupa is None:
        return
    lua = leather_game()
    v = arrow(lua, budget="{ on = true, copper = 5000 }")     # 50s typed: the pattern and one craft
    assert "Only as far as the gold goes (the box in the /fwc window): this step is cut at skill 146." in v["tip"], v["tip"]
    assert v["shopping"][HEAVY] == (10, 2), v["shopping"]
    assert v["title"] == "Barbaric Leggings, skill 145 to 146 (as far as the gold goes), needs", v["title"]
    assert not v["text"].startswith("Short")


def test_at_one_below_the_cap_training_leads_as_before():
    if lupa is None:
        return
    lua = leather_game()
    assert arrow(lua, skill=149)["text"] == "Train Expert Leatherworking first"
    assert arrow(lua, skill=150)["text"] == "Train Expert Leatherworking first"


def test_profit_mode_whole_where_nothing_cuts_and_the_range_where_it_does():
    if lupa is None:
        return
    lua = leather_game(skill_up=False)
    v = arrow(lua, cap=225, upto=None)
    assert "Step: Barbaric Leggings, skill 145 to 175, about 36 crafts." in v["tip"], v["tip"]
    assert v["text"].startswith("Short "), v["text"]
    v = arrow(lua)
    assert v["text"] == "Buy the recipe for Barbaric Leggings first", v["text"]
    assert v["shopping"][HEAVY] == (50, 2), v["shopping"]


if __name__ == "__main__":
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        sys.exit(0)
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
