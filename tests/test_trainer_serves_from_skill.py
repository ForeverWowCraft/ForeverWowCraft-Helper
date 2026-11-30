"""A trainer that trains a character only from a skill of its profession (29 Nov 2026). An Alliance leatherworker at 180 was
sent to Drakk Stonehand in The Hinterlands to learn Dusky Leather Armor (learned at 175), and he opens no training window below
leatherworking 200: the world database gives every Artisan trainer's "Train me." option that condition, every Expert's 125 and
every Journeyman's 50. The seed's trainer rows carry it as a tenth value (places.trainer_gates), and ns.NearestPlace, told the
character's skill, never chooses a trainer that does not serve it yet: another that teaches the recipe is chosen, and when the
only ones seen teaching it are shut, the arrow says so ("Drakk Stonehand teaches it from leatherworking 200") under a question
mark instead of pointing there.

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_ingame import PLACES_GAME, _game, _two_trainers, lupa  # noqa: E402

DUSKY = 9196
# an Artisan trainer seen teaching the recipe a few yards off, from 200; an Expert one further off, from 125, seen teaching it too
ROWS = ('{ { 1453, 0.50, 0.51, "trainer", "leatherworking", "Drakk Stonehand", 300, 225, { %(dusky)d }, 200 }, '
        '{ 1453, 0.50, 0.60, "trainer", "leatherworking", "Telonis", 225, 200, { %(dusky)d }, 125 } }')
# the Artisan one alone is seen teaching it; the Expert one's recipes are not known
ALONE = ('{ { 1453, 0.50, 0.51, "trainer", "leatherworking", "Drakk Stonehand", 300, 225, { %(dusky)d }, 200 }, '
         '{ 1453, 0.50, 0.60, "trainer", "leatherworking", "Simon Tanner", 150, 150, { 2153 } } }')


def _near(lua, args):
    """(name of the place chosen or None, name of the shut one or None, its gate) of ns.NearestPlace(args)."""
    out = lua.eval("(function() local p, _, _, shut, gate = ns.NearestPlace(%s); return { p and p.name or false, shut and shut.name or false, gate or false } end)()" % args)
    return tuple(v if v is not False else None for v in (out[1], out[2], out[3]))


def test_a_trainer_that_does_not_serve_the_character_yet_is_passed_over():
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = _game()
    lua.execute(PLACES_GAME)
    _two_trainers(lua, ROWS % {"dusky": DUSKY})
    ask = '"trainer", "leatherworking", nil, 180, 175, %d, %s' % (DUSKY, "%s")
    assert lua.eval("FWCS_SEED.places[1][10]") == 200 and lua.eval("FWCS_SEED.places[1][8]") == 225     # the old values where they were
    assert _near(lua, ask % 180) == ("Telonis", None, None)             # at 180: the Expert trainer, who serves from 125
    assert _near(lua, ask % 199) == ("Telonis", None, None)
    assert _near(lua, ask % 200) == ("Drakk Stonehand", None, None)     # at the gate: the nearer, the Artisan one
    assert _near(lua, ask % 250) == ("Drakk Stonehand", None, None)
    assert _near(lua, ask % "nil") == ("Drakk Stonehand", None, None)    # no skill said (an older caller): as before
    # with no spell said, the rank and reach rules choose among the trainers that serve the character
    assert _near(lua, '"trainer", "leatherworking", nil, 180, 175, nil, 180') == ("Telonis", None, None)
    # a rank to train: the Artisan training from 200 at the Artisan trainer, who serves from there
    assert _near(lua, '"trainer", "leatherworking", nil, 226, nil, nil, 200') == ("Drakk Stonehand", None, None)


def test_the_only_teacher_shut_is_said_not_pointed_at():
    if lupa is None:
        return
    lua = _game()
    lua.execute(PLACES_GAME)
    _two_trainers(lua, ALONE % {"dusky": DUSKY})
    # the only trainer seen teaching it is shut at 180: nothing to point at, the shut one and its gate after
    assert _near(lua, '"trainer", "leatherworking", nil, 180, 175, %d, 180' % DUSKY) == (None, "Drakk Stonehand", 200)
    assert _near(lua, '"trainer", "leatherworking", nil, 180, 175, %d, 200' % DUSKY) == ("Drakk Stonehand", None, None)
    # nobody known to teach it, and the one trainer that reaches that far is shut: said too
    assert _near(lua, '"trainer", "leatherworking", nil, 180, 175, 1, 180') == (None, "Drakk Stonehand", 200)
    # the words the arrow and the note say, in the addon's style
    shut = "(select(4, ns.NearestPlace('trainer', 'leatherworking', nil, 180, 175, %d, 180)))" % DUSKY
    assert lua.eval("ns.ShutWords(%s, 200, 'leatherworking')" % shut) == "Drakk Stonehand teaches it from leatherworking 200"
    assert lua.eval("ns.ShutWords(%s, 50, 'first-aid')" % shut) == "Drakk Stonehand teaches it from first aid 50"


def test_a_trainer_the_account_noted_keeps_the_seeds_gate():
    """Another character of the account may have opened the trainer's window at 250: its note (no gate of its own) has the
    seed's gate by profession and name."""
    if lupa is None:
        return
    lua = _game()
    lua.execute(PLACES_GAME)
    _two_trainers(lua, '{ { 1453, 0.50, 0.90, "trainer", "leatherworking", "Drakk Stonehand", 300, nil, nil, 200 }, '
                       '{ 1453, 0.50, 0.95, "trainer", "leatherworking", "Telonis", 225, nil, nil, 125 } }')
    lua.execute('px, py = 0.50, 0.50; ns.NotePlace("trainer", "leatherworking", { name = "Drakk Stonehand", upto = 300 })')
    # the nearest trainer for a recipe (no rank asked): the note, a few yards off, is shut at 180 and serves at 210
    lua.execute("ns.NotePlace('auction', '')")
    near = "(function() local p, d = ns.NearestPlace('trainer', 'leatherworking', nil, nil, nil, nil, %d); return p.name .. ':' .. math.floor(d) end)()"
    assert lua.eval(near % 180).startswith("Telonis:")
    assert lua.eval(near % 210) == "Drakk Stonehand:0"


def test_the_learn_verdict_says_the_gate_instead_of_pointing():
    """Through the verdict: "Learn Brown Linen Vest first" (the stand-in route's step at skill 51), the only trainer seen teaching
    it trains tailors from 60: the arrow shows the words under a question mark, and the tooltip says where and from what skill."""
    if lupa is None:
        return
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
      map = 1411
      Fire("TRADE_SKILL_SHOW")
    ''')
    assert lua.eval("ForeverWowCraftMake.verdict.text") == "Learn Brown Linen Vest first"
    spell = lua.eval('FWCS_PLANS["stonespine--horde"].plans["tailoring-trainer"].steps[3].spell')

    def arrow(rows):
        lua.execute("FWCS_SEED.places = %s; px, py = 0.50, 0.50; ns.NotePlace('auction', ''); Fire('BAG_UPDATE_DELAYED'); ns.ArrowCommand('')" % rows)
        tip = lua.eval("ForeverWowCraftMake.verdict.tip")
        return lua.eval("printed[#printed]"), tip[len(tip)]
    shut = '{ { 1411, 0.50, 0.51, "trainer", "tailoring", "Gated", 150, 150, { %d }, %d } }'
    said, tip = arrow(shut % (spell, 60))
    assert "the arrow shows: Gated teaches it from tailoring 60" in said, said
    assert tip == "Gated in Elwynn Forest trains characters from tailoring 60: below it, no training window opens. You are at 51.", tip
    said, tip = arrow(shut % (spell, 50))                                     # at the gate: pointed at, as before
    assert "the arrow points at Tailoring trainer: Gated" in said and tip.startswith("The arrow points at the nearest: Tailoring trainer: Gated"), (said, tip)


def test_the_shipped_seed_carries_the_gates_where_released_addons_do_not_look():
    if lupa is None:
        return
    lua = _game()
    rows = lua.eval('''(function()
      local gated, drakk, bad = 0, {}, 0
      for _, r in ipairs(FWCS_SEED.places) do
        if r[10] ~= nil then
          if r[4] ~= "trainer" or type(r[10]) ~= "number" or (r[8] ~= nil and type(r[8]) ~= "number") or (r[9] ~= nil and type(r[9]) ~= "table") then bad = bad + 1 end
          gated = gated + 1
        end
        if r[6] == "Drakk Stonehand" then table.insert(drakk, r[1] .. ":" .. tostring(r[7]) .. ":" .. tostring(r[10])) end
      end
      return gated, table.concat(drakk, ","), bad
    end)()''')
    gated, drakk, bad = rows
    assert gated > 60 and bad == 0, rows
    assert drakk == "1425:300:200", drakk            # one row, in The Hinterlands, where the players saw him; his rank reach and his gate


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
