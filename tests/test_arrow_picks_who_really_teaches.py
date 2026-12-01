"""The arrow picks a trainer who really teaches the recipe (30 Nov 2026). An audit of every "go here to learn" step of the
built routes against the world database and the players' sightings found it sending players to trainers who do not teach
what they came for: the seed's trainer lists lost a recipe whose name a Season of Discovery copy shares (Long Silken Cloak,
seen taught by 136 senders), held only what senders saw (so Truesilver Gauntlets sent the Alliance to Brikk Keencraft, whom
the database does not have teach it, and never to Grumnus Steelshaper, a recipes-only trainer who does), and had no place
for a trainer inside a dungeon: Annora of Uldaman, the database's one Artisan enchanter and one teacher of Enchanted Leather,
and Henry Stern of Razorfen Downs, who teaches Goldthorn Tea by a line of his talk. Now the seed's lists take the database's
where no sighting says who teaches a recipe to a faction, and a teacher inside a dungeon is a place at its entrance, marked
`inside` (a named field 1.8.10 does not read), which the arrow takes only when nothing outside fits, and names: "Enchanting
trainer: Annora, inside Uldaman", the way to "the entrance in Badlands". Annora's place comes from the seed database alone,
not yet seen by a player.

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_ingame import ADDON, GAME, PLACES_GAME, _game, lupa  # noqa: E402
from test_plans import document  # noqa: E402

HELPER = Path(__file__).resolve().parent.parent
RELEASE_1_8_10 = "8c53d9d"          # the commit that made the version 1.8.10, the last addon released before these fields
ENCHANTED_LEATHER, GOLDTHORN_TEA, TRUESILVER_GAUNTLETS, LONG_SILKEN_CLOAK = 17181, 13028, 9954, 3861
BADLANDS, LOCH_MODAN, IRONFORGE = 1418, 1432, 1455
ROWS = ('{ { 1418, 0.3519, 0.099, "trainer", "enchanting", "Annora", 0, nil, { 17181, 17180 }, inside = "Uldaman", upto = 300 }, '
        '{ 1455, 0.60, 0.45, "trainer", "enchanting", "City Enchanter", 225, 220, { 13612 } }, '
        '{ 1441, 0.4781, 0.2386, "teacher", "cooking", "Henry Stern", false, { 13028 }, inside = "Razorfen Downs" } }')
WORDS = '{ [13028] = { skill = 175, lines = { ["Henry Stern"] = "You can cook?  So can I!  Is there a recipe you can teach me?" } } }'
NAMES = '{ [1418] = "Badlands", [1455] = "Ironforge", [1432] = "Loch Modan", [1441] = "Thousand Needles", [1413] = "The Barrens" }'


def _enchanting(faction="Alliance"):
    """The stand-in document with an enchanting route at 250: Enchanted Leather, trainer-taught."""
    doc = document(house="stonespine--" + faction.lower(), faction=faction)
    doc["items"].update({"8170": "Rugged Leather", "16203": "Greater Eternal Essence", "12810": "Enchanted Leather"})
    doc["plans"]["enchanting-trainer"] = {
        "profession": "enchanting", "skill_line": 333, "variant": "trainer", "start": 250, "target": 300,
        "net": -9000, "spent": 9000, "sold": 0, "gaps": [],
        "steps": [{"from": 250, "to": 265, "recipe": "Enchanted Leather", "spell": ENCHANTED_LEATHER, "crafts": 15,
                   "uses": [[8170, 1], [16203, 1]], "makes": [12810, 1], "per": [1] * 15, "buy": [], "craft": [], "at": [250, 250, 260, 270]}],
        "made": {}, "buy": {}, "sell": {}, "disenchant": []}
    return doc


def _enchanter(lua, skill, cap=300, here=(LOCH_MODAN, 0.5, 0.5), rows=ROWS):
    """An Alliance enchanter at `skill` (its cap `cap`), the reagents of the whole step in the bags, the window open."""
    lua.execute(PLACES_GAME)
    lua.execute('''
      UnitFactionGroup = function() return "Alliance" end
      local names = %s
      C_Map.GetMapInfo = function(m) return { name = names[m] or ("map " .. m) } end
      FWCS_SEED.places, FWCS_SEED.words = %s, %s
      learned = { [17181] = false }
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 333, professionName = "Enchanting", skillLevel = skill, maxSkillLevel = cap } end,
        GetRecipeInfo = function(id) return { recipeID = id, learned = learned[id] or false } end,
        GetRecipeRequirements = function() return {} end,
        CraftRecipe = function() end, StopRecipeRepeat = function() end,
      }
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button"),
                                            SchematicForm = { GetRecipeInfo = function() return { recipeID = 17181 } end } } }
      GetNumSkillLines = function() return 2 end
      GetSkillLineInfo = function(i) if i == 1 then return "Professions", true end return "Enchanting", false, false, skill, 0, 0, cap end
      skill, cap, map, px, py = %d, %d, %d, %f, %f
      bags[0] = { { 8170, 15 }, { 16203, 15 } }
      Fire("TRADE_SKILL_SHOW")
    ''' % (NAMES, rows, WORDS, skill, cap, here[0], here[1], here[2]))


def _arrow(lua):
    """(the verdict's words, what /fwc arrow says, the verdict's tooltip, the arrow's own words) after a pass."""
    lua.execute("ns.NotePlace('auction', ''); Fire('BAG_UPDATE_DELAYED'); ns.ArrowCommand(''); "
                "if ForeverWowCraftArrow then ForeverWowCraftArrow.scripts.OnUpdate(ForeverWowCraftArrow, 1) end")
    v = lua.eval("ForeverWowCraftMake.verdict")
    words = lua.eval("ForeverWowCraftArrow and ForeverWowCraftArrow.text.text")
    return v.text, lua.eval("printed[#printed]"), list(v.tip.values()), words


def _near(lua, args):
    """(name, inside) of ns.NearestPlace(args), or None."""
    out = lua.eval("(function() local p = ns.NearestPlace(%s); if not p then return nil end; return { p.name, p.inside or false } end)()" % args)
    return None if out is None else (out[1], out[2])


def test_enchanted_leather_is_learned_from_annora_inside_uldaman():
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = _game(_enchanting())
    _enchanter(lua, 250)
    text, said, tip, words = _arrow(lua)
    assert text == "Learn Enchanted Leather first", text
    assert "the arrow points at Enchanting trainer: Annora, inside Uldaman, in Badlands" in said, said
    assert words.startswith("Enchanting\nTrainer: Annora, inside Uldaman\nthe entrance in Badlands, about "), words
    assert any(line.startswith("Annora stands inside Uldaman, a dungeon: the arrow leads to its entrance in Badlands")
               and line.endswith("Nobody outside is known to teach it.") for line in tip), tip
    # at the entrance itself: the words say so, no yards
    lua.execute("map, px, py = 1418, 0.3519, 0.099")
    assert _arrow(lua)[3] == "Enchanting\nTrainer: Annora, inside Uldaman\nthe entrance\n(Learn Enchanted Leather first)", _arrow(lua)[3]


def test_a_trainer_outside_comes_before_one_inside_even_beside_the_dungeon():
    if lupa is None:
        return
    lua = _game(_enchanting())
    _enchanter(lua, 250, here=(BADLANDS, 0.36, 0.10), rows=ROWS.replace("{ 13612 }", "{ 13612, 17181 }"))   # beside Uldaman's door; a city
    assert _near(lua, '"trainer", "enchanting", nil, 250, 250, 17181, 250') == ("City Enchanter", False)       # enchanter teaches it too
    _enchanter(lua, 250, here=(BADLANDS, 0.36, 0.10))
    assert _near(lua, '"trainer", "enchanting", nil, 250, 250, 17181, 250') == ("Annora", "Uldaman")          # she alone does
    # a recipe band (no spell list): the city's Expert trainer, though Annora's reach is further and she is nearer
    assert _near(lua, '"trainer", "enchanting", nil, 200, 210, nil, 210') == ("City Enchanter", False)
    # the rank no trainer outside teaches: Annora
    assert _near(lua, '"trainer", "enchanting", nil, 226, nil, nil, 210') == ("Annora", "Uldaman")


def test_artisan_enchanting_names_annora_and_her_dungeon():
    if lupa is None:
        return
    lua = _game(_enchanting())
    _enchanter(lua, 224, cap=225)
    text, said, tip, words = _arrow(lua)
    assert text == "Train Artisan Enchanting first", text
    assert "Enchanting trainer: Annora, inside Uldaman" in said and words.startswith("Enchanting\nTrainer: Annora, inside Uldaman\nthe entrance in Badlands"), (said, words)
    # from 25 below the cap: the note under the arrow names her and the dungeon
    _enchanter(lua, 210, cap=225)
    lua.execute("ns.Settings().asideOpen = true")
    words = _arrow(lua)[3]
    assert "Train Artisan Enchanting: Enchanting trainer: Annora, inside Uldaman (the entrance in Badlands) (from skill 200; the cap is 225)" in words, words


def test_goldthorn_tea_goes_to_henry_stern_inside_razorfen_downs():
    if lupa is None:
        return
    lua = _game(_enchanting())
    _enchanter(lua, 250)
    assert _near(lua, '"teacher", "cooking", nil, nil, nil, 13028') == ("Henry Stern", "Razorfen Downs")
    lua.execute("UnitFactionGroup = function() return 'Horde' end")
    assert _near(lua, '"teacher", "cooking", nil, nil, nil, 13028') == ("Henry Stern", "Razorfen Downs")      # both factions
    # the cooking route's step: the words name him and his dungeon, the arrow its entrance
    doc = _enchanting()
    doc["items"].update({"3821": "Goldthorn", "159": "Refreshing Spring Water", "10841": "Goldthorn Tea"})
    doc["plans"]["cooking-trainer"] = dict(doc["plans"]["enchanting-trainer"], profession="cooking", skill_line=185, start=175, target=200,
                                           steps=[{"from": 175, "to": 190, "recipe": "Goldthorn Tea", "spell": GOLDTHORN_TEA, "crafts": 15,
                                                   "uses": [[3821, 1], [159, 1]], "makes": [10841, 1], "per": [1] * 15, "buy": [], "craft": [],
                                                   "at": [175, 175, 195, 215]}])
    lua = _game(doc)
    _enchanter(lua, 180)
    lua.execute('''learned = { [13028] = false }; bags[0] = { { 3821, 15 }, { 159, 15 } }
      C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionID = 185, professionName = "Cooking", skillLevel = 180, maxSkillLevel = 225 } end
      ProfessionsFrame.CraftingPage.SchematicForm.GetRecipeInfo = function() return { recipeID = 13028 } end
      GetSkillLineInfo = function(i) if i == 1 then return "Professions", true end return "Cooking", false, false, 180, 0, 0, 225 end
      Fire("TRADE_SKILL_SHOW")''')
    text, said, tip, words = _arrow(lua)
    assert text == "Learn Goldthorn Tea from Henry Stern in Razorfen Downs first", text
    assert "the arrow points at Cooking teacher: Henry Stern, inside Razorfen Downs, in Thousand Needles" in said, said
    assert words == ('Cooking\nTeacher: Henry Stern, inside Razorfen Downs\nthe entrance in Thousand Needles\n'      # across the sea: no yards
                     '(Ask them: "You can cook?  So can I!  Is there a recipe you can teach me?")'), words
    assert any(line.startswith("No trainer teaches Goldthorn Tea: Henry Stern inside Razorfen Downs (a dungeon; its entrance is in Thousand Needles) does")
               for line in tip), tip


def test_the_expert_first_aid_book_is_item_16084():
    """Expert First Aid - Under Wraps is item 16084 (the world database's item_template and the client's ItemSparse agree); the
    code had 16112, Manual: Heavy Silk Bandage, and landed right only because the same two vendors sell both."""
    if lupa is None:
        return
    from test_recipes_taught_by_a_word import _first_aid
    doc = _first_aid("Horde")
    plan = doc["plans"]["first-aid-trainer"]
    plan["start"], plan["steps"][0]["from"] = 140, 140
    lua = _game(doc)
    lua.execute(PLACES_GAME + '''
      FWCS_SEED.places = seedplaces; map, px, py = 1445, 0.5, 0.5; UnitFactionGroup = function() return "Horde" end
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 129, professionName = "First Aid", skillLevel = 149, maxSkillLevel = 150 } end,
        GetRecipeInfo = function(id) return { recipeID = id, learned = true } end, GetRecipeRequirements = function() return {} end,
        CraftRecipe = function() end, StopRecipeRepeat = function() end }
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button"),
                                            SchematicForm = { GetRecipeInfo = function() return { recipeID = 10840 } end } } }
      GetNumSkillLines = function() return 2 end
      GetSkillLineInfo = function(i) if i == 1 then return "Professions", true end return "First Aid", false, false, 149, 0, 0, 150 end
      Fire("TRADE_SKILL_SHOW"); Fire("BAG_UPDATE_DELAYED")''')
    assert lua.eval("ForeverWowCraftMake.verdict.text") == "Buy Expert First Aid - Under Wraps first"
    assert lua.eval("ForeverWowCraftMake.verdict.place[3]") == 16084 and lua.eval("ForeverWowCraftMake.verdict.target.name") == "Balai Lok'Wein"


def test_the_shipped_seed():
    """Annora at Uldaman's entrance in the Badlands, her rank reach a named field and 0 where 1.8.10 reads it; Henry Stern at
    Razorfen Downs' for cooking; the lists that came back: Long Silken Cloak at Josef Gregorian (two senders and more saw it),
    Truesilver Gauntlets at Grumnus Steelshaper (the database's list, no sighting for the Alliance); the Expert First Aid book
    (16084) and the bandage manual (16112) both at their two sellers."""
    if lupa is None:
        return
    lua = _game()
    get = '''(function(kind, what, name)
      for _, r in ipairs(FWCS_SEED.places) do
        if r[4] == kind and r[5] == what and r[6] == name then return r end
      end
    end)'''
    annora = lua.eval(get)("trainer", "enchanting", "Annora")
    assert (annora[1], annora[7], annora.upto, annora.inside) == (BADLANDS, 0, 300, "Uldaman")
    assert ENCHANTED_LEATHER in list(annora[9].values())
    henry = lua.eval(get)("teacher", "cooking", "Henry Stern")
    assert (henry[1], henry[7], henry.inside, list(henry[8].values())) == (1441, False, "Razorfen Downs", [GOLDTHORN_TEA])
    assert lua.eval("FWCS_SEED.words[13028].skill") == 175
    assert LONG_SILKEN_CLOAK in list(lua.eval(get)("trainer", "tailoring", "Josef Gregorian")[9].values())
    assert TRUESILVER_GAUNTLETS in list(lua.eval(get)("trainer", "blacksmithing", "Grumnus Steelshaper")[9].values())
    for seller in ("Deneb Walker", "Balai Lok'Wein"):
        sells = list(lua.eval(get)("vendor", seller, seller)[7].values())
        assert 16084 in sells and 16112 in sells, (seller, sells)
    # the branch's own arrow over it: an Alliance blacksmith for Truesilver Gauntlets is sent to Grumnus Steelshaper
    lua.execute(PLACES_GAME + "FWCS_SEED.places = seedplaces; map, px, py = 1455, 0.5, 0.5; UnitFactionGroup = function() return 'Alliance' end")
    assert _near(lua, '"trainer", "blacksmithing", nil, 200, 200, 9954, 200') == ("Grumnus Steelshaper", False)
    assert _near(lua, '"trainer", "enchanting", nil, 226, nil, nil, 210') == ("Annora", "Uldaman")


def test_released_addons_read_the_new_seed_as_before():
    """1.8.10's own Places.lua over the shipped seed: it loads, never takes Annora for a rank (her seventh value is 0, a
    specialist's), nor for a recipe band beside her door, and finds her only for a recipe nobody outside teaches."""
    if lupa is None:
        return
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
    lua.execute(PLACES_GAME + "FWCS_SEED.places = seedplaces; map, px, py = 1418, 0.36, 0.10; UnitFactionGroup = function() return 'Alliance' end")
    rank = lua.eval('(ns.NearestPlace("trainer", "enchanting", nil, 226, nil, nil, 210))')
    assert rank is None or rank.name != "Annora", rank and rank.name
    band = lua.eval('(ns.NearestPlace("trainer", "enchanting", nil, 200, 210, nil, 210))')
    assert band is not None and band.name != "Annora", band and band.name
    assert lua.eval('(ns.NearestPlace("trainer", "enchanting", nil, 250, 250, 17181, 250))').name == "Annora"
    assert lua.eval('(ns.NearestPlace("trainer", "blacksmithing", nil, 200, 200, 9954, 200))').name == "Grumnus Steelshaper"
    assert lua.eval('(ns.NearestPlace("vendor", nil, 16112))') is not None        # 1.8.10's Expert First Aid book (the wrong id) still lands


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
