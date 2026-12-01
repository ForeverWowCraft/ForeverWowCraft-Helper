"""The seed's trainers, vendors and auctioneers say which faction they serve (29 Nov 2026). An Alliance leatherworker in Kalimdor,
on the step to train Artisan, was sent to Hahrana Ironhide of Camp Mojache in Feralas, the Horde's: a contested zone, where the
seed's rows said nothing of a faction, and only a quest giver's row did. And a Horde character in the Eastern Kingdoms was sent to
Deneb Walker, the Alliance's seller of the Expert First Aid book. The rows now carry the faction as a named field
(`faction = "Horde"`, places.py), which released addons, reading a row by position, never look at; ns.NearestPlace passes over a
place of the other faction, and names the nearest that serves the character, on another continent if it must, in the words it
has for another map.

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_ingame import ADDON, GAME, PLACES_GAME, _game, lupa  # noqa: E402

HELPER = Path(__file__).resolve().parent.parent
RELEASE_1_8_10 = "8c53d9d"         # the commit that made the version 1.8.10, the last addon released before the field
MAP_NAMES = {1444: "Feralas", 1445: "Dustwallow Marsh", 1446: "Tanaris", 1440: "Ashenvale", 1443: "Desolace", 1424: "Hillsbrad Foothills",
             1425: "The Hinterlands", 1434: "Stranglethorn Vale", 1435: "Swamp of Sorrows", 1417: "Arathi Highlands"}
# a spot in a zone open to both, on each continent
KALIMDOR, EASTERN = (1446, 0.50, 0.50), (1434, 0.40, 0.30)
# the Artisan trainers of the seed (rank training to 300) and the faction each serves (none: both)
ARTISANS = {"alchemy": {"Kylanna Windwhisper": "Alliance", "Rogvar": "Horde"},
            "blacksmithing": {"Brikk Keencraft": None},
            "engineering": {"Buzzek Bracketswing": None},
            "leatherworking": {"Drakk Stonehand": "Alliance", "Hahrana Ironhide": "Horde"},
            "tailoring": {"Timothy Worthington": "Alliance", "Daryl Stack": "Horde"}}


def _seeded(lua, side, at):
    """The shipped seed's places, the character of `side` at `at` (map, x, y)."""
    names = "{ " + ", ".join(f'[{m}] = "{n}"' for m, n in MAP_NAMES.items()) + " }"
    lua.execute(PLACES_GAME + f"FWCS_SEED.places = seedplaces; map, px, py = {at[0]}, {at[1]}, {at[2]}; "
                f"UnitFactionGroup = function() return '{side}' end; local names = {names}; "
                "C_Map.GetMapInfo = function(m) return { name = names[m] or ('map ' .. m) } end")


def _near(lua, args):
    """(name, map, here) of ns.NearestPlace(args), or None."""
    out = lua.eval("(function() local p, _, here = ns.NearestPlace(%s); if not p then return nil end; return { p.name, p.map, here } end)()" % args)
    return None if out is None else (out[1], out[2], out[3])


def _artisan(prof):
    return '"trainer", "%s", nil, 226, nil, nil, 210' % prof       # the Artisan step: rank training to 226, at skill 210


def test_every_artisan_trainer_named_serves_the_character():
    """For each profession with an Artisan trainer in the seed, an Alliance and a Horde character on either continent, on the
    "train Artisan" step, is given one that serves them: the faction's own, or a neutral one for both."""
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = _game()
    for prof, trainers in ARTISANS.items():
        for side in ("Alliance", "Horde"):
            for at in (KALIMDOR, EASTERN):
                _seeded(lua, side, at)
                got = _near(lua, _artisan(prof))
                assert got is not None, (prof, side, at)
                assert got[0] in trainers and trainers[got[0]] in (None, side), (prof, side, at, got)
    # the reports' case: an Alliance leatherworker in Kalimdor is sent across the sea to Drakk Stonehand, not to Feralas
    _seeded(lua, "Alliance", KALIMDOR)
    assert _near(lua, _artisan("leatherworking")) == ("Drakk Stonehand", 1425, False)
    _seeded(lua, "Horde", EASTERN)
    assert _near(lua, _artisan("leatherworking")) == ("Hahrana Ironhide", 1444, False)
    _seeded(lua, "Alliance", (1444, 0.75, 0.45))                  # in Feralas, a stone's throw from Camp Mojache
    assert _near(lua, _artisan("leatherworking"))[0] == "Drakk Stonehand"
    _seeded(lua, "Horde", (1444, 0.75, 0.45))
    assert _near(lua, _artisan("leatherworking")) == ("Hahrana Ironhide", 1444, True)


def test_the_artisan_trainer_on_another_continent_is_named_in_the_words_for_another_map():
    if lupa is None:
        return
    lua = _game()
    _seeded(lua, "Alliance", KALIMDOR)
    lua.execute('''
      local p = ns.NearestPlace("trainer", "leatherworking", nil, 226, nil, nil, 210)
      ns.SetArrow(p, "Leatherworking trainer: " .. p.name, false, "Train Artisan Leatherworking", "Leatherworking")
      ForeverWowCraftArrow.scripts.OnUpdate(ForeverWowCraftArrow, 1)''')
    assert lua.eval("ForeverWowCraftArrow.tex.shown") is False             # across the sea: no way to point, the words alone
    assert lua.eval("ForeverWowCraftArrow.text.text") == "Leatherworking\nTrainer: Drakk Stonehand\nin The Hinterlands\n(Train Artisan Leatherworking)"


def test_the_expert_books_are_bought_from_the_characters_own_faction():
    """Expert First Aid - Under Wraps (16084; the code's 16112 until 1.8.11 is a manual they sell too): Deneb Walker, Arathi Highlands, the Alliance's; Balai Lok'Wein, Dustwallow Marsh, the
    Horde's. The Expert Cookbook (16072): Shandrina, Ashenvale, the Alliance's; Wulan, Desolace, the Horde's."""
    if lupa is None:
        return
    lua = _game()
    want = {(16084, "Horde"): ("Balai Lok'Wein", 1445), (16084, "Alliance"): ("Deneb Walker", 1417),
            (16072, "Horde"): ("Wulan", 1443), (16072, "Alliance"): ("Shandrina", 1440)}
    for (item, side), (name, where) in want.items():
        for at in (KALIMDOR, EASTERN, (1424, 0.5, 0.5)):
            _seeded(lua, side, at)
            got = _near(lua, '"vendor", nil, %d' % item)
            assert got is not None and got[:2] == (name, where), (item, side, at, got)
    # the Discord report's case: a Horde character in Hillsbrad Foothills, the book on another continent
    _seeded(lua, "Horde", (1424, 0.5, 0.5))
    lua.execute('''
      local p = ns.NearestPlace("vendor", nil, 16084)
      ns.SetArrow(p, "Seller of Expert First Aid - Under Wraps: " .. p.name, false, "Buy Expert First Aid - Under Wraps", "First Aid")
      ForeverWowCraftArrow.scripts.OnUpdate(ForeverWowCraftArrow, 1)''')
    assert lua.eval("ForeverWowCraftArrow.text.text") == ("First Aid\nSeller of Expert First Aid - Under Wraps: Balai Lok'Wein\nin Dustwallow Marsh\n"
                                                          "(Buy Expert First Aid - Under Wraps)")


def test_a_vendor_of_no_faction_serves_both_and_a_note_takes_the_seeds_faction():
    if lupa is None:
        return
    lua = _game()
    lua.execute(PLACES_GAME)
    lua.execute('''FWCS_SEED.places = {
        { 1444, 0.51, 0.50, "vendor", "Horde Seller", "Horde Seller", { 2320 }, faction = "Horde" },
        { 1444, 0.60, 0.50, "vendor", "Goblin Seller", "Goblin Seller", { 2320 } },
        { 1444, 0.70, 0.50, "vendor", "Alliance Seller", "Alliance Seller", { 2320 }, faction = "Alliance" } }
      map, px, py = 1444, 0.50, 0.50''')
    for side, name in (("Horde", "Horde Seller"), ("Alliance", "Goblin Seller")):
        lua.execute(f"UnitFactionGroup = function() return '{side}' end; ns.NotePlace('auction', '')")
        assert _near(lua, '"vendor", nil, 2320')[0] == name, side
    lua.execute("px = 0.69; ns.NotePlace('auction', '')")
    assert _near(lua, '"vendor", nil, 2320')[0] == "Alliance Seller"
    # no faction said by the client: every place, as before
    lua.execute("UnitFactionGroup = function() return nil end; px = 0.50; ns.NotePlace('auction', '')")
    assert _near(lua, '"vendor", nil, 2320')[0] == "Horde Seller"
    # a place the account noted (a Horde character opened its window) is the seed's faction's by name: not the Alliance one's
    lua.execute('''UnitFactionGroup = function() return 'Horde' end; px, py = 0.52, 0.50
      ns.NotePlace("vendor", "Horde Seller", { name = "Horde Seller", sells = { 2320 } })
      UnitFactionGroup = function() return 'Alliance' end; px, py = 0.50, 0.50; ns.NotePlace('auction', '')''')
    assert _near(lua, '"vendor", nil, 2320')[0] == "Goblin Seller"


def test_the_shipped_seed_carries_the_factions_where_released_addons_do_not_look():
    """Every faction is a named field of a trainer, a vendor or an auctioneer, never a positional value: the length of a row and
    what its first ten values are stay as 1.8.10 reads them; and 1.8.10's own Places.lua, given this seed, reads it as before."""
    if lupa is None:
        return
    lua = _game()
    rows = lua.eval('''(function()
      local n, bad, kinds = 0, 0, {}
      for _, r in ipairs(FWCS_SEED.places) do
        if r.faction ~= nil then
          n = n + 1
          kinds[r[4]] = (kinds[r[4]] or 0) + 1
          if not (r.faction == "Alliance" or r.faction == "Horde") or r[4] == "quest" or type(r[7]) == "string" then bad = bad + 1 end
          for i = 1, #r do if type(r[i]) == "string" and (r[i] == "Alliance" or r[i] == "Horde") then bad = bad + 1 end end
        end
      end
      return n, bad, (kinds.trainer or 0) .. "/" .. (kinds.vendor or 0) .. "/" .. (kinds.auction or 0)
    end)()''')
    n, bad, kinds = rows
    assert n > 600 and bad == 0, rows
    trainers, vendors, auctions = (int(x) for x in kinds.split("/"))
    assert trainers > 200 and vendors > 400 and auctions > 0, kinds
    # 1.8.10's Places.lua over this seed: it loads and answers as it did (the Horde trainer for the Alliance, the old fault)
    old = subprocess.run(["git", "show", f"{RELEASE_1_8_10}:helper/addon/ForeverWowCraftScanner/Places.lua"], capture_output=True, cwd=HELPER, check=False)
    if old.returncode != 0:
        print("skipped: 1.8.10's Places.lua is not in this clone's history")
        return
    lua = lupa.LuaRuntime()
    lua.execute(GAME)
    toc = (ADDON / "ForeverWowCraftScanner.toc").read_text(encoding="utf-8")
    for name in [line.strip() for line in toc.splitlines() if line.strip().endswith(".lua")]:
        if name in ("Queue.lua", "Plans.lua"):
            continue
        lua.globals().Load(name, old.stdout.decode("utf-8") if name == "Places.lua" else (ADDON / name).read_text(encoding="utf-8"))
    lua.execute('Fire("PLAYER_LOGIN"); Fire("PLAYER_ENTERING_WORLD", true); RunTimers()')
    _seeded(lua, "Alliance", KALIMDOR)
    assert _near(lua, _artisan("leatherworking")) == ("Hahrana Ironhide", 1444, False)
    _seeded(lua, "Horde", EASTERN)
    assert _near(lua, '"vendor", nil, 16112')[0] == "Deneb Walker"


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
