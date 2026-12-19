"""A recipe nobody is known to teach leads the arrow to no trainer (12 Dec 2026). Spinefin Halibut, new in Forever, is called
trainer-taught by the client's tables, and no trainer was ever seen teaching it: its step sent a cook past 210 to "the nearest
cooking trainer", who did not teach it, and players could not find where it is learned. The routes leave it out now
(data/overrides/recipe_gates.json, "no_teacher"), and the seed lists it (FWCS_SEED.untaught, places.py): ns.NearestPlace then
names a trainer for it only when one is seen teaching it, and else nothing, so that the words say none is known.

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_ingame import ADDON, PLACES_GAME, _game, lupa  # noqa: E402

SPINEFIN, OTHER = 1247741, 2541           # Spinefin Halibut; Coyote Steak, a recipe the trainers teach
COOKS = '''
  UnitFactionGroup = function() return "Alliance" end      -- in Stormwind
  FWCS_SEED.places = {
    { 1453, 0.52, 0.52, "trainer", "cooking", "Near Cook", 300, 225 },
    { 1453, 0.90, 0.90, "trainer", "cooking", "Far Cook", 300, 225 },
  }
'''


def _near(lua, spell):
    """The name of ns.NearestPlace for the learning step of `spell` at cooking 215, or None."""
    return lua.eval('(function() local p = ns.NearestPlace("trainer", "cooking", nil, nil, 210, %d, 215); return p and p.name end)()' % spell)


def test_a_recipe_nobody_teaches_leads_to_no_trainer():
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = _game()
    lua.execute(PLACES_GAME + COOKS + "FWCS_SEED.untaught = nil")
    assert _near(lua, SPINEFIN) == "Near Cook"                            # a seed without the list: as before, the nearest cook
    lua.execute('FWCS_SEED.untaught = { [%d] = "Spinefin Halibut" }' % SPINEFIN)
    assert _near(lua, SPINEFIN) is None                                     # nobody known: no trainer, the words say so
    assert _near(lua, OTHER) == "Near Cook"                                 # another recipe: as ever
    # once a trainer is seen teaching it, that one is named
    lua.execute('local rows = { unpack(FWCS_SEED.places) }; '
                'rows[3] = { 1453, 0.95, 0.95, "trainer", "cooking", "Teaching Cook", 300, 225, { %d } }; FWCS_SEED.places = rows' % SPINEFIN)
    assert _near(lua, SPINEFIN) == "Teaching Cook"


def test_the_shipped_seed_lists_spinefin_halibut():
    text = (ADDON / "Seed.lua").read_text(encoding="utf-8")
    assert '  untaught = {\n    [%d] = "Spinefin Halibut",\n  },' % SPINEFIN in text


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
