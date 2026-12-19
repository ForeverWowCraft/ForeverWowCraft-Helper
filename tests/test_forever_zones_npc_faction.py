"""An Alliance cook past 210 in the Riverglades, a zone Forever added, was sent to Gorg, a cooking trainer whom only Horde
players were seen to meet (12 Dec 2026): the zone is no faction's own and the world database does not know him, so his seed
row said nothing of a faction. The seed now marks such an NPC from the sightings (places.sighted_side) or by hand
(data/overrides/npc_factions.json), and ns.NearestPlace passes over him for an Alliance character, as for any NPC of the other
faction.

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_ingame import PLACES_GAME, _game, lupa  # noqa: E402

RIVERGLADES_MID = (2548, 0.70, 0.60)


def _near(lua, side, args):
    lua.execute(PLACES_GAME + "FWCS_SEED.places = seedplaces; map, px, py = %d, %r, %r; UnitFactionGroup = function() return '%s' end"
                % (*RIVERGLADES_MID, side))
    return lua.eval("(function() local p = ns.NearestPlace(%s); return p and p.name end)()" % args)


def test_an_alliance_cook_in_the_riverglades_is_not_sent_to_gorg():
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = _game()
    for args in ('"trainer", "cooking"', '"trainer", "cooking", nil, 226, nil, nil, 210', '"trainer", "cooking", nil, nil, 210, 999999, 210'):
        assert _near(lua, "Horde", args) == "Gorg", args
        assert _near(lua, "Alliance", args) not in (None, "Gorg"), args
    # and the Alliance's blacksmith of the zone for an Alliance smith, the Horde's for a Horde one
    assert _near(lua, "Alliance", '"trainer", "blacksmithing"') == "Alphonse Dumas"
    assert _near(lua, "Horde", '"trainer", "blacksmithing"') == "Gur'dok"


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
