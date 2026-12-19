"""A reagent a step both buys and makes (its "buy" and "craft" lists name it): the route bought some and made the rest, the
planner buying at the auction house while that cost less than making one. ns.Tailor made ALL of what a character still needed, the
whole way down, so that a leatherworker at 277 with most of the Rugged Leather in hand was sent to buy 659 Heavy Leather, at nearly
three times the price of the Rugged Leather it makes, and some 130 crafts more (18 Dec 2026).

Now (Tailor.lua, ToBuy): a step that says what it bought ("bought", since 18 Dec 2026) is bought up to that many and the rest made;
a document from before is bought where the route's own prices say buying costs no more than making it the step's way (less
MAKE_SAVES, a craft taking time), and made otherwise. An item a step only makes, or only buys, is as before.

Needs a Lua for most of it: `pip install lupa`; without it those say so and pass. The checks of plans.py run anyway.
"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from fwchelper import plans  # noqa: E402
from test_ingame import _game, lupa  # noqa: E402
from test_plans import document  # noqa: E402

HEAVY, THICK, RUGGED, SCALE, BELT, LEGS = 4234, 4304, 8170, 15408, 15095, 15094
KEY = "leatherworking-plans-skill"


def leather_doc(bought=None, rugged=3514.84) -> dict:
    """Heavy Scorpid Belt 265 to 280 (6 Rugged Leather a craft) and Leggings 280 to 284 (8), a craft a point; each step buys and
    makes Rugged Leather, made of 6 Thick Leather, made of 6 Heavy Leather, which only the steps make. `bought`: the units each
    step bought ("bought"), None for a document from before; `rugged`: what the route paid for one."""
    def step(fr, to, recipe, uses, makes):
        s = {"from": fr, "to": to, "recipe": recipe, "spell": makes, "crafts": to - fr, "uses": [[RUGGED, uses], [SCALE, 1]],
             "makes": [makes, 1], "per": [1] * (to - fr), "buy": [HEAVY, RUGGED, SCALE], "craft": [THICK, RUGGED]}
        if bought is not None:
            s["bought"] = [[RUGGED, bought]]
        return s
    doc = copy.deepcopy(document())
    doc["plans"] = {KEY: {"profession": "leatherworking", "skill_line": 165, "variant": "plans-skill", "start": 265, "target": 284,
                          "net": -1, "spent": 1, "sold": 0, "gaps": [], "made": {str(THICK): [1, [[HEAVY, 6]], 20650],
                                                                                 str(RUGGED): [1, [[THICK, 6]], 22331]},
                          "steps": [step(265, 280, "Heavy Scorpid Belt", 6, BELT), step(280, 284, "Heavy Scorpid Leggings", 8, LEGS)],
                          "buy": {str(HEAVY): [272.02, "ah"], str(THICK): [562.25, "ah"], str(RUGGED): [rugged, "ah"],
                                  str(SCALE): [1300, "ah"]}, "sell": {}, "disenchant": []}}
    doc["also"] = {}
    doc["items"].update({str(HEAVY): "Heavy Leather", str(THICK): "Thick Leather", str(RUGGED): "Rugged Leather",
                         str(SCALE): "Heavy Scorpid Scale", str(BELT): "Heavy Scorpid Belt", str(LEGS): "Heavy Scorpid Leggings"})
    return doc


def tailor(doc, skill, have) -> dict:
    lua = _game(doc)
    lua.globals().have = lua.table_from(have)
    out = lua.eval(f'ns.Tailor(FWCS_PLANS["stonespine--horde"].plans["{KEY}"], {skill}, have)')
    return {k: dict(out[k]) for k in ("buy", "make", "used")}


def test_a_document_from_before_buys_where_the_route_pays_less_to_buy():
    if lupa is None:
        return
    out = tailor(leather_doc(), 277, {RUGGED: 40})          # 3 belts and 4 leggings: 50 Rugged Leather, 40 in hand
    assert out["buy"] == {RUGGED: 10, SCALE: 7} and out["make"] == {} and out["used"] == {RUGGED: 40}, out
    out = tailor(leather_doc(), 265, {})
    assert out["buy"] == {RUGGED: 122, SCALE: 19} and out["make"] == {}, out


def test_a_document_from_before_still_makes_where_making_costs_clearly_less():
    if lupa is None:
        return
    # one made: 36 Heavy Leather, 9,792.72c; bought at 10,400c making saves 5.8%, more than MAKE_SAVES: made, as before
    out = tailor(leather_doc(rugged=10400), 277, {RUGGED: 40})
    assert out["buy"] == {HEAVY: 360, SCALE: 7} and out["make"] == {RUGGED: 10, THICK: 60}, out
    # at 9,800c the saving is less than a craft is worth: bought
    out = tailor(leather_doc(rugged=9800), 277, {RUGGED: 40})
    assert out["buy"] == {RUGGED: 10, SCALE: 7} and out["make"] == {}, out


def test_a_step_that_says_what_it_bought_buys_that_many_and_makes_the_rest():
    if lupa is None:
        return
    out = tailor(leather_doc(bought=4), 265, {})            # 90 and 32 needed, 4 of each bought
    assert out["buy"] == {RUGGED: 8, HEAVY: 114 * 36, SCALE: 19} and out["make"] == {RUGGED: 114, THICK: 114 * 6}, out
    out = tailor(leather_doc(bought=4), 277, {RUGGED: 40})  # the belts from what is held; 10 more for the leggings: 4 bought, 6 made
    assert out["buy"] == {RUGGED: 4, HEAVY: 216, SCALE: 7} and out["make"] == {RUGGED: 6, THICK: 36}, out
    out = tailor(leather_doc(bought=40), 277, {RUGGED: 40})  # the route bought enough: nothing made
    assert out["buy"] == {RUGGED: 10, SCALE: 7} and out["make"] == {}, out


def test_the_cost_of_making_is_the_steps_way():
    if lupa is None:
        return
    lua = _game(leather_doc())
    made = lua.eval(f'ns.MadeCost(FWCS_PLANS["stonespine--horde"].plans["{KEY}"], FWCS_PLANS["stonespine--horde"].plans["{KEY}"].steps[1], {RUGGED}, 0)')
    assert abs(made - 36 * 272.02) < 0.01, made              # its Thick Leather made too, as the step makes it, not bought


def test_check_plans_keeps_a_good_split_and_drops_a_bad_one_without_the_step():
    doc = leather_doc(bought=4)
    assert plans.check_plans(doc) is None and doc["plans"][KEY]["steps"][0]["bought"] == [[RUGGED, 4]]
    assert "bought" in plans.lua(doc["plans"][KEY])
    for bad in ("8", [[RUGGED]], [[RUGGED, 0]], [[RUGGED, 2.5]], [[99, 4]], [[RUGGED, 10 ** 9]], {"8170": 4}, [[True, 4]]):
        doc = leather_doc(bought=4)
        doc["plans"][KEY]["steps"][0]["bought"] = bad
        assert plans.check_plans(doc) is None, bad                       # the document stands
        assert "bought" not in doc["plans"][KEY]["steps"][0], bad         # without the split
        assert doc["plans"][KEY]["steps"][0]["uses"] and doc["plans"][KEY]["steps"][1]["bought"] == [[RUGGED, 4]], bad


if __name__ == "__main__":
    if lupa is None:
        print("skipped the game's part: no Lua here (pip install lupa); tests/lua_check.py still reads the addon's files")
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
