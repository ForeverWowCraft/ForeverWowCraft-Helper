"""A camp object the route gets (plan.camp: item, skill, name, how, copper, recipe item; how
since 1.8.11): on the list once, before the first step made beside it (step.camp), bought whole
or made from its reagents with its recipe bought first, unless the character holds one or has
crafted beside one; the Make button buys it, or buys its recipe, rather than sending the player
to a trainer that does not teach it (a tailor at 165 and the Spinning Wheel, 25 Nov 2026).

Needs a Lua (lupa), as test_ingame.py; without it, this says so and passes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_ingame import PLACES_GAME, _game, _tailor, lupa  # noqa: E402
from test_plans import document  # noqa: E402

CLOTH, THREAD, VEST = 2589, 2320, 2568
WHEEL, BLUEPRINT, WHEEL_SPELL = 279943, 273099, 1263032


def _doc(how="buy"):
    """The document's tailoring route, its vests (51 to 60) made beside a Spinning Wheel."""
    doc = document()
    plan = doc["plans"]["tailoring-trainer"]
    doc["items"][str(WHEEL)] = "Spinning Wheel"
    plan["steps"][2]["camp"] = WHEEL
    if how == "buy":
        plan["camp"] = [[WHEEL, 51, "Spinning Wheel", "buy", 6400, 0]]
        plan["steps"][2]["buy"].append(WHEEL)
        plan["buy"][str(WHEEL)] = [6400, "ah"]
    else:
        doc["items"][str(BLUEPRINT)] = "Blueprint: Spinning Wheel"
        plan["camp"] = [[WHEEL, 51, "Spinning Wheel", "learn", 1650, BLUEPRINT]]
        plan["steps"][2]["buy"].append(BLUEPRINT)
        plan["buy"][str(BLUEPRINT)] = [1500, "ah"]
        plan["made"][str(WHEEL)] = [1, [[CLOTH, 5]], WHEEL_SPELL]
    return doc


def test_a_wheel_to_buy_is_on_the_list_once_and_in_the_gold():
    if lupa is None:
        print("lupa is not installed: skipped")
        return
    lua = _game(_doc())
    plain = _tailor(_game(), 1, {})
    out = _tailor(lua, 1, {})
    assert out["buy"] == {**plain["buy"], WHEEL: 1} and out["spent"] == plain["spent"] + 6400
    tools = [dict(t) for t in out["tools"].values()]
    assert tools == [{"item": WHEEL, "name": "Spinning Wheel", "at": 51, "made": False, "camp": True}]
    assert _tailor(lua, 55, {})["buy"][WHEEL] == 1                          # within the stretch, still needed
    assert WHEEL not in _tailor(lua, 1, {WHEEL: 1})["buy"]                   # one in the bags or the bank
    lua.execute('FWCS_DB.__chars["Stonespine|Thrallson"].camp = { [%d] = true }' % WHEEL)
    assert WHEEL not in _tailor(lua, 1, {})["buy"]                           # crafted beside one already: placed
    old = _doc()
    old["plans"]["tailoring-trainer"]["camp"] = [[WHEEL, 51, "Spinning Wheel"]]        # a document from before 1.8.11
    assert WHEEL not in _tailor(_game(old), 1, {})["buy"]


def test_a_wheel_made_from_a_bought_blueprint_lists_the_blueprint_and_the_reagents():
    if lupa is None:
        print("lupa is not installed: skipped")
        return
    lua = _game(_doc("learn"))
    plain = _tailor(_game(), 1, {})
    out = _tailor(lua, 1, {})
    assert [dict(r) for r in out["learn"].values()] == [{"item": BLUEPRINT, "cost": 1500, "owned": False}]
    assert out["make"][WHEEL] == 1 and out["buy"][CLOTH] == plain["buy"][CLOTH] + 5
    assert out["spent"] == plain["spent"] + 1500 + 5 * 30


def test_the_window_says_it_is_on_the_list():
    if lupa is None:
        print("lupa is not installed: skipped")
        return
    lua = _game(_doc())
    lua.execute("ns.ToggleWindow()")
    text = lua.globals().AllText()
    assert "the route needs Spinning Wheel placed at your camp from skill 51, and you have none: one is on the list, to buy" in text
    assert "makes Spinning Wheel once" not in text


def test_the_make_button_buys_the_wheel_the_route_buys_and_has_it_placed():
    if lupa is None:
        print("lupa is not installed: skipped")
        return
    lua = _game(_doc())
    lua.execute(PLACES_GAME)
    lua.execute('''
      crafted, learned, reqs = {}, { [2963] = true, [2393] = true, [2385] = true, [%d] = false }, {}
      names = { [%d] = "Spinning Wheel" }
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 197, skillLevel = skill } end,
        GetRecipeInfo = function(id) return { recipeID = id, name = names[id], learned = learned[id] or false } end,
        GetAllRecipeIDs = function() return { 2385, %d } end,
        GetRecipeRequirements = function(id) return reqs[id] or {} end,
        CraftRecipe = function(id, n) table.insert(crafted, { id, n }) end,
        StopRecipeRepeat = function() end,
      }
      selected = 2385
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button"),
                                            SchematicForm = { GetRecipeInfo = function() return { recipeID = selected } end } } }
      skill = 51
      bags[0] = { { 2996, 36 }, { 2320, 12 } }
      reqs[2385] = { { name = "Spinning Wheel", met = false, type = 1 } }
      Fire("TRADE_SKILL_SHOW")
    ''' % (WHEEL_SPELL, WHEEL_SPELL, WHEEL_SPELL))
    text = lambda: lua.eval("ForeverWowCraftMake.verdict.text")  # noqa: E731
    tip = lambda: list(lua.eval("ForeverWowCraftMake.verdict.tip").values())  # noqa: E731
    # its recipe is a blueprint's, not known: the route buys the wheel, no trainer is asked
    assert text() == "Buy Spinning Wheel first"
    assert any("bought at the auction house" in t for t in tip())
    entry = dict(lua.eval("ForeverWowCraftMake.verdict.shopping[1]"))
    assert entry["item"] == WHEEL and entry["units"] == 1 and entry["price"] == 6400
    lua.execute('bags[0][5] = { %d, 1 }; Fire("BAG_UPDATE_DELAYED")' % WHEEL)
    assert text() == "Place Spinning Wheel first"
    lua.execute('bags[0][5] = nil; reqs[2385] = { { name = "Spinning Wheel", met = true, type = 1 } }; Fire("TRADE_SKILL_LIST_UPDATE")')
    assert text() == "Make 12 Brown Linen Vest"
    assert lua.eval('FWCS_DB.__chars["Stonespine|Thrallson"].camp[%d]' % WHEEL) is True
    lua.globals().have = lua.table_from({})
    assert lua.eval('ns.Tailor(FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"], 51, have).buy[%d]' % WHEEL) is None


def test_the_make_button_buys_the_blueprint_where_the_route_makes_the_wheel():
    if lupa is None:
        print("lupa is not installed: skipped")
        return
    lua = _game(_doc("learn"))
    lua.execute(PLACES_GAME)
    lua.execute('''
      crafted, learned, reqs = {}, { [2963] = true, [2393] = true, [2385] = true, [%d] = false }, {}
      names = { [%d] = "Spinning Wheel" }
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 197, skillLevel = skill } end,
        GetRecipeInfo = function(id) return { recipeID = id, name = names[id], learned = learned[id] or false } end,
        GetAllRecipeIDs = function() return { 2385, %d } end,
        GetRecipeRequirements = function(id) return reqs[id] or {} end,
        CraftRecipe = function(id, n) table.insert(crafted, { id, n }) end,
        StopRecipeRepeat = function() end,
      }
      selected = 2385
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button"),
                                            SchematicForm = { GetRecipeInfo = function() return { recipeID = selected } end } } }
      skill = 51
      bags[0] = { { 2996, 36 }, { 2320, 12 } }
      reqs[2385] = { { name = "Spinning Wheel", met = false, type = 1 } }
      Fire("TRADE_SKILL_SHOW")
    ''' % (WHEEL_SPELL, WHEEL_SPELL, WHEEL_SPELL))
    text = lambda: lua.eval("ForeverWowCraftMake.verdict.text")  # noqa: E731
    assert text() == "Buy the recipe for Spinning Wheel first"
    entry = dict(lua.eval("ForeverWowCraftMake.verdict.shopping[1]"))
    assert entry["item"] == BLUEPRINT and entry["price"] == 1500 and entry["recipe"] is True


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
