"""A recipe an NPC teaches by a line of its talk, not a trainer's window (29 Nov 2026). An Alliance character at first aid
261 was sent to "First Aid Trainer: Angelique Butler, in Alterac Mountains" for Runecloth Bandage, while Doctor Gustaf
VanHowzen in Theramore teaches it by the line "Teach me how to create and apply a Runecloth Bandage, Doctor." The world
database has it (places.word_teachers): the seed's `words` say, by spell, the skill the line asks for, the quest first and
each teacher's line, and its rows of kind "teacher" are the teachers. The learn step's arrow goes to the Doctor of the
character's own faction, never to a trainer, and the words say to ask; below the skill, or before the quest as the client
says, the words say so and point nowhere. A recipe a trainer teaches still goes to a trainer.

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_ingame import PLACES_GAME, _game, lupa  # noqa: E402
from test_plans import document  # noqa: E402

MAGEWEAVE_BANDAGE, HEAVY_MAGEWEAVE, RUNECLOTH, HEAVY_RUNECLOTH = 10840, 10841, 18629, 18630
MAGE, RUNE = 4338, 14047
LINE = "Teach me how to create and apply a Runecloth Bandage, Doctor."
ROWS = ('{ { 1445, 0.6776, 0.4897, "teacher", "first-aid", "Doctor Gustaf VanHowzen", "Alliance", { 10841, 18629, 18630 } }, '
        '{ 1417, 0.7341, 0.3689, "teacher", "first-aid", "Doctor Gregory Victor", "Horde", { 10841, 18629, 18630 } }, '
        '{ 1445, 0.6800, 0.4900, "trainer", "first-aid", "Angelique Butler", 300 }, '
        '{ 1417, 0.7300, 0.3700, "trainer", "first-aid", "Horde Medic", 300 } }')
WORDS = ('{ [18629] = { skill = 260, quest = "Triage", quests = { 6622, 6624 }, lines = { ["Doctor Gregory Victor"] = "%s", '
         '["Doctor Gustaf VanHowzen"] = "%s" } } }' % (LINE, LINE))


def _first_aid(faction="Alliance"):
    """The stand-in document with a first aid route: Mageweave Bandage (a trainer's), Heavy Mageweave Bandage, Runecloth Bandage."""
    doc = document(house="stonespine--" + faction.lower(), faction=faction)
    doc["items"].update({str(MAGE): "Mageweave Cloth", str(RUNE): "Runecloth", "8544": "Mageweave Bandage", "8545": "Heavy Mageweave Bandage",
                         "14529": "Runecloth Bandage"})
    doc["plans"]["first-aid-trainer"] = {
        "profession": "first-aid", "skill_line": 129, "variant": "trainer", "start": 210, "target": 300,
        "net": -9000, "spent": 9000, "sold": 0, "gaps": [],
        "steps": [{"from": 210, "to": 240, "recipe": "Mageweave Bandage", "spell": MAGEWEAVE_BANDAGE, "crafts": 30, "uses": [[MAGE, 1]],
                   "makes": [8544, 1], "per": [1] * 30, "buy": [MAGE], "craft": [], "at": [210, 240, 255, 270]},
                  {"from": 240, "to": 260, "recipe": "Heavy Mageweave Bandage", "spell": HEAVY_MAGEWEAVE, "crafts": 20, "uses": [[MAGE, 2]],
                   "makes": [8545, 1], "per": [1] * 20, "buy": [MAGE], "craft": [], "at": [240, 240, 270, 300]},
                  {"from": 260, "to": 300, "recipe": "Runecloth Bandage", "spell": RUNECLOTH, "crafts": 40, "uses": [[RUNE, 1]],
                   "makes": [14529, 1], "per": [1] * 40, "buy": [RUNE], "craft": [], "at": [260, 260, 290, 320]}],
        "made": {}, "buy": {str(MAGE): [100, "ah"], str(RUNE): [200, "ah"]}, "sell": {}, "disenchant": []}
    return doc


def _medic(lua, faction, skill, here=(1445, 0.66, 0.49)):
    """The character, of `faction`, at first aid `skill`, with runecloth for the whole step, the first aid window open."""
    lua.execute(PLACES_GAME)
    lua.execute('''
      UnitFactionGroup = function() return "%s" end
      FWCS_SEED.places, FWCS_SEED.words = %s, %s
      learned = { [10840] = true, [10841] = true, [18629] = false }
      C_TradeSkillUI = {
        GetBaseProfessionInfo = function() return { professionID = 129, professionName = "First Aid", skillLevel = skill, maxSkillLevel = 300 } end,
        GetRecipeInfo = function(id) return { recipeID = id, learned = learned[id] or false } end,
        GetRecipeRequirements = function() return {} end,
        CraftRecipe = function() end, StopRecipeRepeat = function() end,
      }
      ProfessionsFrame = { CraftingPage = { CreateAllButton = CreateFrame("Button"),
                                            SchematicForm = { GetRecipeInfo = function() return { recipeID = 18629 } end } } }
      GetNumSkillLines = function() return 2 end
      GetSkillLineInfo = function(i) if i == 1 then return "Professions", true end return "First Aid", false, false, skill, 0, 0, 300 end
      skill, map, px, py = %d, %d, %f, %f
      bags[0] = { { 14047, 40 } }
      Fire("TRADE_SKILL_SHOW")
    ''' % (faction, ROWS, WORDS, skill, here[0], here[1], here[2]))


def _arrow(lua):
    """(the verdict's words, what /fwc arrow says, the arrow's note, the verdict's tooltip) after a pass."""
    lua.execute("ns.NotePlace('auction', ''); Fire('BAG_UPDATE_DELAYED'); ns.ArrowCommand('')")
    v = lua.eval("ForeverWowCraftMake.verdict")
    return v.text, lua.eval("printed[#printed]"), v.arrowNote, list(v.tip.values())


def test_each_faction_is_sent_to_its_own_doctor_with_the_words_to_ask():
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = _game(_first_aid())
    _medic(lua, "Alliance", 261)
    text, said, note, tip = _arrow(lua)
    assert text == "Learn Runecloth Bandage from Doctor Gustaf VanHowzen first", text
    assert "the arrow points at First Aid teacher: Doctor Gustaf VanHowzen" in said and "rainer" not in said, said
    assert note == 'Ask them: "%s"' % LINE, note
    assert lua.eval("ForeverWowCraftMake.verdict.place[1]") == "teacher" and lua.eval("ForeverWowCraftMake.verdict.target.name") == "Doctor Gustaf VanHowzen"
    assert any(line.startswith("No trainer teaches Runecloth Bandage: Doctor Gustaf VanHowzen in ")
               and line.endswith(' does, by a line of their talk, not a training window: talk to them and pick "%s".' % LINE) for line in tip), tip
    assert "They offer it from first aid 260, after the quest Triage." in tip, tip
    # no runecloth in the bags: the Doctor first, the cloth to buy after, as the arrow's note
    lua.execute("bags[0] = {}")
    text, _, _, tip = _arrow(lua)
    assert text == "Learn Runecloth Bandage from Doctor Gustaf VanHowzen first", text
    assert lua.eval("ForeverWowCraftMake.verdict.aside.text").startswith("Then buy "), lua.eval("ForeverWowCraftMake.verdict.aside.text")
    assert "The teacher first; the needs come after (the arrow's note)." in tip, tip
    # the Horde character, a few yards from Angelique Butler: Doctor Gregory Victor in Hammerfall, never the trainer
    lua = _game(_first_aid("Horde"))
    _medic(lua, "Horde", 261)
    text, said, note, _ = _arrow(lua)
    assert text == "Learn Runecloth Bandage from Doctor Gregory Victor first" and "First Aid teacher: Doctor Gregory Victor" in said, (text, said)
    assert lua.eval("ForeverWowCraftMake.verdict.target.name") == "Doctor Gregory Victor"


def test_below_the_skill_or_before_the_quest_the_words_say_so():
    if lupa is None:
        return
    lua = _game(_first_aid())
    _medic(lua, "Alliance", 261)
    # a route that learns it sooner than the Doctor offers it (one planned before the rule): the words, no arrow
    lua.execute("FWCS_SEED.words[18629].skill = 265")
    text, said, _, tip = _arrow(lua)
    assert text == "Doctor Gustaf VanHowzen teaches it from first aid 265", text
    assert "the arrow shows: Doctor Gustaf VanHowzen teaches it from first aid 265" in said, said
    assert "You are at 261: below 265 they do not offer it." in tip, tip
    lua.execute("FWCS_SEED.words[18629].skill = 260")
    # the client says the quest is not done: said, not pointed at; done, or the client unable to say: the Doctor
    lua.execute("C_QuestLog = { IsQuestFlaggedCompleted = function(id) return false end }")
    text, said, _, tip = _arrow(lua)
    assert text == "Doctor Gustaf VanHowzen teaches it after the quest Triage" and "the arrow shows: " in said, (text, said)
    lua.execute("C_QuestLog = { IsQuestFlaggedCompleted = function(id) return id == 6624 end }")
    assert _arrow(lua)[0] == "Learn Runecloth Bandage from Doctor Gustaf VanHowzen first"
    lua.execute("C_QuestLog = { IsQuestFlaggedCompleted = function(id) error('no such api') end }")
    assert _arrow(lua)[0] == "Learn Runecloth Bandage from Doctor Gustaf VanHowzen first"
    lua.execute("C_QuestLog = nil")
    # no Doctor known for the faction (the seed's row missing): no trainer instead, the words say none is known
    lua.execute("local rows = {}; for i = 2, #FWCS_SEED.places do rows[#rows + 1] = FWCS_SEED.places[i] end; FWCS_SEED.places = rows")
    text, said, _, tip = _arrow(lua)
    assert text == "No teacher known for Runecloth Bandage" and "rainer" not in said, (text, said)


def test_a_trainers_bandage_still_goes_to_a_trainer_and_an_old_seed_as_before():
    if lupa is None:
        return
    lua = _game(_first_aid())
    _medic(lua, "Alliance", 211)
    lua.execute("learned[10840] = false; bags[0] = { { 4338, 60 } }")      # the cloth in hand: the trainer, not the house, first
    text, said, _, _ = _arrow(lua)
    assert text == "Learn Mageweave Bandage first" and "the arrow points at First Aid trainer: Angelique Butler" in said, (text, said)
    # a seed without the words (one of 1.8.10 and before): the trainer, as before, and no error
    lua = _game(_first_aid())
    _medic(lua, "Alliance", 261)
    lua.execute("FWCS_SEED.words = nil")
    text, said, _, _ = _arrow(lua)
    assert text == "Learn Runecloth Bandage first" and "First Aid trainer: Angelique Butler" in said, (text, said)


def test_a_teacher_is_never_a_trainer_place_and_a_teacher_of_other_recipes_is_not_this_ones():
    if lupa is None:
        return
    lua = _game(_first_aid())
    _medic(lua, "Alliance", 261)
    near = "(function() local p = ns.NearestPlace(%s); return p and p.name or false end)()"
    assert lua.eval(near % '"trainer", "first-aid", nil, nil, 260, 18629, 261') == "Angelique Butler"
    assert lua.eval(near % '"teacher", "first-aid", nil, nil, nil, 18629') == "Doctor Gustaf VanHowzen"
    # a teacher row of the profession that teaches other recipes only: never this one's
    lua.execute('FWCS_SEED.places = { { 1445, 0.6776, 0.4897, "teacher", "first-aid", "Someone Else", "Alliance", { 1 } } }')
    text, _, _, _ = _arrow(lua)
    assert text == "No teacher known for Runecloth Bandage", text


def test_the_shipped_seed_has_both_doctors_and_their_words():
    if lupa is None:
        return
    lua = _game()
    rows = lua.eval('''(function()
      local out = {}
      for _, r in ipairs(FWCS_SEED.places) do
        if r[4] == "teacher" and r[5] == "first-aid" then table.insert(out, r[6] .. ":" .. tostring(r[7]) .. ":" .. r[1] .. ":" .. #r[8]) end
      end
      table.sort(out)
      return table.concat(out, ",")
    end)()''')
    assert rows == "Doctor Gregory Victor:Horde:1417:3,Doctor Gustaf VanHowzen:Alliance:1445:3", rows
    assert lua.eval("FWCS_SEED.words[18629].skill") == 260 and lua.eval("FWCS_SEED.words[18629].quest") == "Triage"
    assert lua.eval("FWCS_SEED.words[18629].lines['Doctor Gustaf VanHowzen']") == LINE
    assert lua.eval("FWCS_SEED.words[10841].skill") == 240 and lua.eval("FWCS_SEED.words[18630].skill") == 290


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
