-- The route, made: the FWC button on the game's profession panel crafts the next step of the
-- /fwc route of the profession the panel shows, as Create All would. One click is one thing
-- made: the step's recipe, or first what the step makes on the way (bolts for a bag). Each
-- click starts from the character's skill as it is then, so a step cut short carries on and a
-- finished one hands over to the next; nothing is kept between clicks. The crafting stops by
-- itself when the skill reaches the step's end (the game says each point), so a lucky run
-- wastes no reagents. When a click can make nothing, the button says why instead, on its card
-- and in its tooltip (in chat too until 1.9.0), and the arrow leads to what it needs
-- (Places.lua) with the words beside it. What the verdict is comes from Verdict.lua; this file is the button, the arrow it sets,
-- the pass that keeps the arrow with the window closed, and the events.

local _, ns = ...
local Char, House = ns.inv.Char, ns.inv.House
local PREFIX = "|cff" .. ns.BRAND.gold .. "ForeverWowCraft|r: "
local V = ns.verdict
local Verdict, api, NoteStations, Selected = V.Verdict, V.api, V.NoteStations, V.Selected

-- ================================================================ the button
-- A card above the recipe page's Create All (1.9.0; the mark alone with a glow until then):
-- the project's mark in a well whose border, and a glow pulsing round it, are in the colour of
-- what the click does (cyan to make, green to buy or collect, violet to learn, orange for a
-- station or a camp object it needs, red when the gold in the bags is short of what the step
-- buys); beside it that word in small capitals, what it is about ("15 Heavy Linen Gloves"),
-- and a grey line with what comes after, or why the crafting stopped; during a click's run a
-- thin bar and "6 of 15, a dot, stops at skill 90". No colour, and the mark grey, when it can do
-- nothing. The tooltip has the whole story; the arrow, when there is one, has the words too.
local S = ns.style
local button, running          -- running = { to, line, spell, crafts, done, text, shown, total, made } while a click's crafting may be going
local pointed                  -- the last { target, title, text } the arrow was set to, for the Keep arrow box

local GLOWS = { Make = { 0.3, 0.95, 1 }, Buy = { 0.3, 1, 0.4 }, Collect = { 0.3, 1, 0.4 }, Learn = { 0.75, 0.55, 1 }, Needs = { 1, 0.55, 0.2 },   -- cyan, green, green, violet, orange
                Short = { 1, 0.35, 0.35 }, ["Place"] = { 1, 0.55, 0.2 },                                                    -- red: the gold is short; orange: a camp object to place
                Split = { 0.3, 0.95, 1 }, Combine = { 0.3, 0.95, 1 } }   -- cyan as Make: an essence to convert by a right-click in the bags (the button cannot use an item)
local function ModeOf(v)
  local word = v and v.text and v.text:match("^(%a+)")
  if word == "Make" and not v.spell then word = nil end             -- "Make N X first": nothing to make yet
  return GLOWS[word] and word or nil
end

-- the words a verdict starts with that the card shows as its small capital word, the rest of
-- the words under it ("Buy 74 Linen Cloth" is BUY over "74 Linen Cloth"); any other verdict
-- ("Route done at skill 90", "No profession open") is said whole under the project's name
local VERBS = { Make = true, Buy = true, Collect = true, Learn = true, Needs = true, ["Place"] = true, Short = true,
                Split = true, Combine = true, Take = true, Train = true, Catch = true }
local function Words(text)
  text = tostring(text or "")
  local word, rest = text:match("^(%a+) (.+)$")
  if word and VERBS[word] then return word:upper(), rest end
  return "FOREVERWOWCRAFT", text
end
ns.craft = ns.craft or {}
ns.craft.CardWords = Words                  -- the tests read the split

-- what the arrow is set to, kept for the character (FWCS_DB, with its other things) so that
-- a reload or a login brings it back as it was, with no window opened; nil when it is cleared
local function Remember()
  local c = Char()
  if not pointed then c.arrow = nil; return end
  local p = pointed.target
  c.arrow = { title = pointed.title, note = pointed.note, profession = pointed.profession, learn = pointed.learn, by = pointed.by, make = pointed.make,
              place = p and { map = p.map, x = p.x, y = p.y, kind = p.kind, what = p.what, name = p.name } or nil }
end

-- The words when the only trainers for it do not train the character yet (ns.NearestPlace's
-- fourth and fifth values: the nearest of them and the skill it trains from): "Drakk Stonehand
-- teaches it from leatherworking 200", never an arrow there (29 Nov 2026)
local function ShutWords(shut, gate, profession)
  local prof = profession and ns.Title(profession):lower() or "skill"
  return string.format("%s teaches it from %s %d", shut.name or "The trainer", prof, gate)
end
ns.ShutWords = ShutWords

-- the words for the nearest of a place a verdict names ({ kind, what, item, label, ... } as
-- ns.NearestPlace takes them): "Tailoring trainer: Name, in Zone", "..., 40 yd", the trainer's
-- gate when it trains nobody so low yet, or that none is known. `none`: the words when none is
-- known, in the place of the usual
local function PlaceWords(place, none)
  local p, d, here, shut, gate = ns.NearestPlace(place[1], place[2], place[3], place[5], place[6], place[7], place[8])
  if not p and shut then return ShutWords(shut, gate, place[2]) end
  if not p then
    return none or (place[1] == "trainer" and ("no " .. place[4]:lower() .. " seen yet that teaches it") or ("no " .. place[4]:lower() .. " known yet"))
  end
  local who = p.name and (": " .. p.name .. ns.places.Inside(p)) or ""
  if p.inside then return string.format("%s%s (the entrance in %s)", place[4], who, ns.places.MapName(p.map)) end
  if here and d then return string.format("%s%s, %d yd", place[4], who, math.floor(d + 0.5)) end
  if here then return place[4] .. who end
  return string.format("%s%s, in %s", place[4], who, ns.places.MapName(p.map))
end

-- the note under the arrow from a verdict's aside: the rank, and the nearest trainer teaching it
local function Aside(v)
  local a = v.aside
  if not a then return nil end
  local detail = PlaceWords(a.place)
  if a.cap then detail = string.format("%s (from skill %d; the cap is %d)", detail, a.from, a.cap) end
  return { text = a.text, detail = detail }
end

-- ================================================================ a profession not learned yet
-- The /fwc window's pick may be a profession the character has not learned (ns.UnlearnedPick,
-- Window.lua): the window shows its whole route, and nothing is made or bought for it. The
-- arrow then leads to learning it, so that it and the window say the same: the nearest trainer
-- of it that serves the character (the faction rule, and its gate: skill 0, so only one that
-- trains from the first point; a rank reach of at least 1, so one that trains the first rank,
-- not a specialist). A primary profession past two cannot be learned: said instead, when the
-- client tells how many the character has. Cooking, First Aid and Fishing anyone can learn.
local SECONDARY = { [185] = true, [129] = true, [356] = true }

-- whether the character has two primary professions already: the client's own word (its first
-- two professions are the primary ones, gathering ones too), else the primary professions with
-- routes the character has (which cannot see a gathering one, so it says yes only when sure)
local function TwoPrimaries()
  if GetProfessions then
    local ok, first, second = pcall(GetProfessions)
    if ok and first and second then return true end
  end
  local house, n = House(), 0
  for _, plan in pairs(house and house.plans or {}) do
    if not SECONDARY[plan.skill_line] and Char().skills[plan.skill_line] then n = n + 1 end
  end
  return n >= 2
end

-- the verdict for a profession not learned: { text, tip, profession, place (to the trainer) or
-- full = true (two primary professions already), line = the window's one line saying the same }
function ns.LearnFirst(profession)
  local plan = profession and ns.RouteFor(profession)
  if not plan then return nil end
  local name = ns.Title(profession)
  if not SECONDARY[plan.skill_line] and TwoPrimaries() then
    local words = "unlearn one to learn " .. name
    return { text = "You already have two primary professions", note = words:sub(1, 1):upper() .. words:sub(2), unlearned = true, full = true, show = true, profession = profession,
             tip = { string.format("%s is a primary profession, and a character can have two.", name),
                     "The /fwc window shows its whole route. Pick one of your own professions there, and the arrow and the shopping list follow it." },
             line = string.format("|cffff8000You already have two primary professions:|r %s. The whole route is shown, from skill %d.", words, plan.start) }
  end
  local place = { "trainer", profession, nil, name .. " trainer", 1, nil, nil, 0 }
  local text = "Learn " .. name .. " from a trainer first"
  return { text = text, unlearned = true, profession = profession, place = place,
           tip = { string.format("You do not have %s yet: its route starts once a trainer has taught you Apprentice %s.", name, name),
                   "Until then nothing is made or bought for it. Pick one of your own professions in the /fwc window, and the arrow and the shopping list follow it." },
           line = string.format("|cffff8000%s:|r %s. The whole route is shown, from skill %d.", text,
                                PlaceWords(place, "no " .. name:lower() .. " trainer seen yet"), plan.start) }
end

-- the arrow set from a verdict: at the nearest of what it needs, with the way in its tooltip;
-- `by` says who set it ("panel" | "headless"), for Headless to know which it may clear
local function Point(v, by)
  -- a buy verdict's note lists the items and their sources; one with a place and no note of its
  -- own says its words there, and with what of the character's it uses, both (Verdict.lua, arrowNote)
  local note = v.arrowNote or v.note or v.text
  if v.place then
    local p, d, here, shut, gate = ns.NearestPlace(v.place[1], v.place[2], v.place[3], v.place[5], v.place[6], v.place[7], v.place[8])
    if not p and shut then
      -- the trainers seen teaching it train nobody at this skill yet: said, under a question mark, not pointed at
      local title = ShutWords(shut, gate, v.place[2])
      table.insert(v.tip, string.format("%s in %s trains characters from %s %d: below it, no training window opens.%s",
        shut.name or "The trainer", ns.places.MapName(shut.map), ns.Title(v.place[2]):lower(), gate,
        v.place[8] and string.format(" You are at %d.", v.place[8]) or ""))
      pointed = { title = title, note = note, by = by or "panel", profession = v.profession and ns.Title(v.profession) or nil, learn = v.learn }
      ns.SetArrow(nil, title, false, note, pointed.profession)
    elseif p then
      local title = v.place[4]
      if p.name and (p.kind == "vendor" or p.kind == "trainer" or p.kind == "quest" or p.kind == "teacher") then title = title .. ": " .. p.name .. ns.places.Inside(p) end
      v.target, v.title = p, title
      pointed = { target = p, title = title, note = note, by = by or "panel", profession = v.profession and ns.Title(v.profession) or nil, learn = v.learn, rank = v.rank }
      if p.inside then          -- inside a dungeon: the trip is into it, and the arrow goes as far as its entrance
        table.insert(v.tip, string.format("%s stands inside %s, a dungeon: the arrow leads to its entrance in %s%s. Nobody outside is known to teach it.",
          p.name or "The trainer", p.inside, ns.places.MapName(p.map), d and string.format(", about %d yd as the crow flies", math.floor(d + 0.5)) or ""))
      else
        table.insert(v.tip, here and (d and string.format("The arrow points at the nearest: %s, %d yd.", title, math.floor(d + 0.5)) or "The arrow points at the nearest: " .. title .. ".")
          or string.format("The nearest seen is in %s: %s%s.", ns.places.MapName(p.map), title, d and string.format(", about %d yd as the crow flies", math.floor(d + 0.5)) or ""))
      end
      ns.SetArrow(p, title, false, note, pointed.profession)
    else
      local what = v.place[1] == "station" and v.place[2]:lower() or v.place[1] == "auction" and "auctioneer" or v.place[1] == "quest" and "quest giver" or v.place[1]
      local how = v.place[1] == "station" and "open this panel at one" or v.place[1] == "trainer" and "open a trainer's window"
        or v.place[1] == "vendor" and "open a merchant's window" or v.place[1] == "mailbox" and "open a mailbox"
        or (v.place[1] == "quest" or v.place[1] == "teacher") and "the tooltip says who gives it and where" or "open the auction house"
      table.insert(v.tip, string.format("No %s seen yet: %s, and the arrow points there from then on.", what, how))
      -- nothing of the kind known: the arrow stays, a question mark for a point, and says so
      pointed = { title = "No " .. what .. " seen yet", note = note, by = by or "panel", profession = v.profession and ns.Title(v.profession) or nil, learn = v.learn }
      ns.SetArrow(nil, pointed.title, false, note, pointed.profession)
    end
  elseif v.show or v.text:match("^Needs ") then     -- a tool to buy, or needs of no place: the arrow says the words
    local note = (v.using or v.bank or v.catch or v.unlearned) and v.note or nil       -- what of yours the step uses, what to take from the bank, the zones of a fish to catch, what to do about a profession not learned; not a buy list cut short of gold
    -- a trip to the bank: the arrow at the nearest bank that serves the character, however far,
    -- on this continent (asked 15 Dec 2026: "the arrow to the closest bank, even if it's far");
    -- none known there (another continent: no way to measure; inside an instance) leaves the
    -- words under the banker's picture
    local bank, bd, bhere
    if v.bank and ns.NearestPlace then bank, bd, bhere = ns.NearestPlace("bank") end
    if bank and not (bhere or bd) then bank = nil end
    pointed = { target = bank, title = v.text, note = note, by = by or "panel", profession = v.profession and ns.Title(v.profession) or nil }
    if bank and type(v.tip) == "table" then
      table.insert(v.tip, bhere and (bd and string.format("The arrow points at the nearest bank, %d yd.", math.floor(bd + 0.5)) or "The arrow points at the nearest bank.")
        or string.format("The nearest bank is in %s, about %d yd as the crow flies.", ns.places.MapName(bank.map), math.floor(bd + 0.5)))
    end
    ns.SetArrow(bank, v.text, false, note, pointed.profession)
  elseif v.spell then                          -- something to make, here: the words, under a hammer (the note: what of yours it uses)
    pointed = { title = v.text, note = v.note, by = by or "panel", profession = v.profession and ns.Title(v.profession) or nil, make = true }
    ns.SetArrow(nil, v.text, false, v.note, pointed.profession, "make")
  elseif not v.idle then                       -- no profession open (the overview page), or none with a route: the arrow is left be
    pointed = nil
    ns.ClearArrow()
  end
  if pointed then pointed.aside = Aside(v); ns.SetArrowAside(pointed.aside) end
  Remember()
end

-- the arrow as it was for this character, back after a reload or a login, before any
-- window opens; the passes then move it on as they may
local function Restore()
  if ns.Settings().arrowKeep == false or ns.Settings().arrow == false then return end
  local saved = Char().arrow
  if type(saved) ~= "table" then return end
  pointed = { target = saved.place, title = saved.title, note = saved.note, profession = saved.profession, learn = saved.learn, by = saved.by or "panel", make = saved.make }
  ns.SetArrow(saved.place, saved.title, false, saved.note, saved.profession, saved.make and "make" or nil)
end

local Standing                           -- below: a profession's verdict as things stand, without its panel
local panelOpen = false                  -- by the trade skill events, for a client whose window cannot say

-- whether the profession window is on screen. The window says when it can; the trade skill
-- events are no guide: the overview tile fires "closed" with the window open, and K toggles
-- the window without them
local function PanelShown()
  local win = ProfessionsFrame or TradeSkillFrame
  if type(win) == "table" and win.IsShown then
    local ok, shown = pcall(win.IsShown, win)
    if ok and shown ~= nil then return shown and true or false end
  end
  return panelOpen
end

-- the profession the button last served, unlearned (engineering dropped to level tailoring,
-- 12 Oct 2026: the arrow kept engineering's step until a tile was clicked): the character's
-- skills say it is gone, so it is forgotten, and the arrow set for it goes. The pass without
-- the window then serves the next the character has; with the window open, the next tile clicked
local SkillsReadable = ns.inv.SkillsReadable     -- whether the client's skill list can be read now (Inventory.lua)
local function Unlearned()
  local c = Char()
  ns.inv.NoteSkills()
  local plan = c.making and ns.RouteFor(c.making)
  if not plan or not SkillsReadable() or c.skills[plan.skill_line] then return false end
  local was = ns.Title(c.making)
  c.making = nil
  if pointed and pointed.profession == was then pointed = nil; Remember(); ns.ClearArrow() end
  return true
end

-- the window open on a page without the button (the overview): the arrow of the profession
-- last shown, as things stand; the dashboard is no profession and must not touch the arrow
local function Overview()
  if Unlearned() or not Char().making then return end
  local alt = Standing(Char().making)
  if alt and not alt.idle then Point(alt, "panel") end
end

-- The card's words as the verdict, the run and its end say: the small capital word in the
-- colour of what the click does, what it is about, and the grey line (during a run: the bar and
-- how far it is; after a run stopped at the step's end: that; else the next thing, or what
-- the click does)
local DOT = " \194\183 "                       -- a middle dot, in the game's fonts
local function Draw()
  if not button or not button.word then return end
  local v = rawget(button, "verdict")
  local word, rest = Words(v and v.text or "No profession open")
  local mode = ModeOf(v)
  local c = mode and GLOWS[mode] or S.C.muted
  button.word:SetText(word)
  button.word:SetTextColor(c[1], c[2], c[3])
  button.line:SetText(rest)
  local ink = mode and S.C.white or S.C.steelLight
  button.line:SetTextColor(ink[1], ink[2], ink[3])
  local edge = mode and GLOWS[mode] or S.C.steel
  button.well:SetBackdropBorderColor(edge[1], edge[2], edge[3], 1)
  local sub
  local total = running and running.total or 0
  if running and total > 1 then                   -- a run of crafts: how far it is, and where it stops
    local made = math.min(running.made or 0, total)
    button.bar.fill:SetColorTexture(c[1], c[2], c[3], 1)
    button.bar:SetValue(made / total)
    button.bar:Show()
    sub = string.format("%d of %d%sstops at skill %d", made, total, DOT, running.to or 0)
  else
    button.bar:Hide()
    local stopped = rawget(button, "stopped")
    if stopped then
      sub = string.format("Stopped at skill %d, the step's end. Click for what comes next.", stopped)
    elseif v and v.aside and v.aside.text then
      sub = v.aside.text
    elseif v and v.tip and #v.tip > 0 then
      sub = tostring(v.tip[#v.tip])
    end
  end
  button.sub:ClearAllPoints()
  button.sub:SetPoint("TOPLEFT", button.line, "BOTTOMLEFT", 0, button.bar:IsShown() and -12 or -3)
  button.sub:SetText(sub or "")
end

local function Refresh()
  if not button or not button:IsShown() then return end
  local visible = button.IsVisible and button:IsVisible()
  if visible == false then                        -- the button is hidden with its page
    if PanelShown() then Overview() end
    return
  end
  -- a click's crafting under way: the verdict holds until the cast ends (the bags change
  -- with every craft, and the words and the arrow flickered along, 12 Oct 2026). The window's
  -- colours are still looked at, so each skill point of the run is recorded (V.NoteColours)
  if running and UnitCastingInfo and (UnitCastingInfo("player")) then V.NoteColours(); return end
  local ok, v = pcall(Verdict)
  if not ok then v = { text = "ForeverWowCraft: error", tip = { tostring(v) } } end
  button.verdict = v
  if V.Switched() then
    if ns.ReloadShopping then ns.ReloadShopping() end  -- the list open at the house: that profession's now
  end
  pcall(NoteStations, Selected())
  if v.recipe or v.spell then pcall(NoteStations, v.recipe or v.spell) end
  if v.idle then Overview() else Point(v) end        -- the overview page: the arrow of the profession last shown
  if running and running.spell and v.spell == running.spell then          -- read again between two casts: counted down from here
    running.crafts, running.done, running.text, running.shown = v.crafts or 0, 0, v.text, pointed and pointed.title
  end
  local mode = ModeOf(v)
  if mode ~= rawget(button, "mode") then
    button.mode = mode or false
    local pulse = rawget(button, "pulse")
    if mode then
      local c = GLOWS[mode]
      button.glow:SetVertexColor(c[1], c[2], c[3])                       -- the glow in the colour of what the click does
      button.glow:Show()
      button.icon:SetVertexColor(1, 1, 1)
      if button.icon.SetDesaturated then button.icon:SetDesaturated(false) end
      if pulse and not pulse:IsPlaying() then pulse:Play() end
    else
      button.glow:Hide()                                                 -- grey mark, no glow: nothing to do
      button.icon:SetVertexColor(0.6, 0.6, 0.6)
      if button.icon.SetDesaturated then button.icon:SetDesaturated(true) end
      if pulse and pulse:IsPlaying() then pulse:Stop() end
      button.face:SetAlpha(1)
    end
  end
  Draw()
  if GameTooltip:GetOwner() == button and GameTooltip:IsShown() then button:GetScript("OnEnter")() end
end

-- The arrow with the profession window closed, while Keep arrow is ticked: from the route
-- of the profession the button last served (else the one the /fwc window shows, which is the
-- first the character has trained when none was picked), at the character's skill, as far as
-- the route and the bags tell without the panel. What is known and what a recipe requires are
-- the panel's to say, so those two checks are left out. Run as the world is entered (a
-- reload, a login), as the bags or a skill change, and every five seconds, so the arrow is
-- there again after a reload without the window opened, and moves on as things are bought.
-- whether the character knows a recipe, by the spellbook (a recipe is a spell it knows):
-- true, or false when the client cannot say
local function Known(spell)
  if IsPlayerSpell and IsPlayerSpell(spell) then return true end
  if IsSpellKnown and IsSpellKnown(spell) then return true end
  return false
end

-- the verdict of a profession as things stand, without its panel: at the character's skill
-- and cap. Known: by the spellbook (a recipe is a spell: its no is a no, so nothing is
-- offered to make that is not known, 11 Oct 2026), or by the panel's data when that is
-- loaded; unknown only on a client whose spellbook cannot be asked. Requirements: the
-- client's, which answer once the panel has been open this session, and say nothing before
function Standing(profession)
  local plan = profession and ns.RouteFor(profession)
  if not plan then return nil end
  local c = Char()
  ns.inv.NoteSkills()
  local skill = c.skills[plan.skill_line]
  if not skill then return nil end
  local learned = api.Learned
  api.Learned = function(spell)
    if Known(spell) or learned(spell) == true then return true end
    if IsPlayerSpell or IsSpellKnown then return false end
    return nil
  end
  local ok, v = pcall(Verdict, { open = { id = plan.skill_line, rank = skill, max = (c.caps or {})[plan.skill_line] }, profession = profession })
  api.Learned = learned
  if ok and type(v) == "table" then return v end
end
ns.craft.Standing = Standing                -- the list reads the verdict's own decision (Verdict.lua, Shopping)

-- What a verdict says, in one string: its words, the note under the arrow, what it makes and
-- how many, where it sends, the recipe it is about and the note's next thing. Tips are left
-- out (they hold distances, which change as the character walks)
local function Said(v)
  local p, a = v.place or {}, v.aside or {}
  local ap = a.place or {}
  return table.concat({ tostring(v.text), tostring(v.arrowNote or v.note), tostring(v.spell), tostring(v.crafts), tostring(v.to),
                        tostring(v.learn), tostring(v.rank), tostring(v.recipe), tostring(v.short),
                        tostring(p[1]), tostring(p[2]), tostring(p[3]), tostring(p[7]),
                        tostring(a.text), tostring(ap[1]), tostring(ap[3]) }, "\031")
end

-- Whether the arrow the window set may be moved on by the pass without it: things have changed
-- since. The window knows more than this pass (chiefly whether the character stands at an
-- anvil or a forge), so their two verdicts on the same bags may differ without anything having
-- changed. So this pass compares itself with itself: the first time it runs after the window
-- set the arrow, what it makes of things is kept with the arrow and the arrow is left; from
-- then on, a verdict that says anything else (another step, recipe, count or words: a recipe
-- learned at the trainer, an item from the bank, the mail or a vendor) moves the arrow on, and
-- the same verdict leaves the window's arrow be. Kept in memory only: after a reload the first
-- pass keeps it again. Once moved, the arrow is this pass's, so nothing turns it back until the
-- window is opened again
local function Moved(v)
  local said = Said(v)
  if pointed.seen == nil then pointed.seen = said; return false end
  return pointed.seen ~= said
end

-- in a fight the verdict waits (a bag change, a skill-up or the 5 s ticker would each run a
-- whole route walk there): it is owed, and run once the fight is over (PLAYER_REGEN_ENABLED)
local owed = false
local function Headless()
  if InCombatLockdown and InCombatLockdown() then owed = true; return end
  owed = false
  if not House() then return end
  Unlearned()
  if PanelShown() or ns.Settings().arrowKeep == false or ns.Settings().arrow == false then return end
  local c = Char()
  local v
  local pick = ns.UnlearnedPick and ns.UnlearnedPick()
  if pick then
    -- the window's pick, not learned yet: the arrow leads to learning it. The pick is the newer
    -- word than the profession the button last served, so that is let go: once learned, the
    -- pick's route is the arrow's (ns.OwnProfession) and the list's
    c.making = nil
    v = ns.LearnFirst(pick)
  else
    local profession = (c.making and ns.RouteFor(c.making)) and c.making or (ns.OwnProfession and ns.OwnProfession())
    v = Standing(profession)
  end
  if not v or v.idle then return end
  -- somewhere to go: pointed at. Else the arrow is this pass's to set when it set the one
  -- there, or none is there, or the one there was for a recipe now known, or things have
  -- changed since the window set it (Moved); the window's own (a trainer, an anvil: its
  -- checks) stays while they have not
  local mine = not pointed or pointed.by == "headless" or (pointed.learn and Known(pointed.learn)) or (pointed.rank ~= nil) or false
  if not mine and not v.place and not v.unlearned then mine = Moved(v) end
  if v.place or mine or v.unlearned then Point(v, "headless") end
end

local function Click()
  Refresh()
  local v = button and button.verdict
  if not v then return end
  button.stopped = nil                                     -- the last run's end, said on the card until the next click
  -- nothing said in chat (until 1.9.0 the words and the tooltip's last line were): the card
  -- has the words and what comes next, the tooltip the whole story, the arrow where to go
  if not v.spell then
    Draw()
    if pointed then ns.SetArrow(pointed.target, pointed.title, true, pointed.note, pointed.profession) end      -- brought back after a right-click
    if v.shopping then ns.ShowShopping(v.shopping) end
    return
  end
  running = { to = v.to, line = v.line, spell = v.spell, crafts = v.crafts or 0, done = 0, text = v.text, shown = pointed and pointed.title,
              total = v.crafts or 0, made = 0 }            -- total and made: the card's bar, the whole run (crafts and done start again when the verdict is read between two casts)
  if not api.Craft(v.spell, v.crafts) then
    print(PREFIX .. "the client would not craft from the button; use Create All with " .. (v.text:gsub("^Make %d+ ", "")) .. ".")
    running = nil
  end
  Draw()
end

local function Tip()
  local v = button and button.verdict
  if not v then return end
  GameTooltip:SetOwner(button, "ANCHOR_TOP")
  GameTooltip:AddLine("ForeverWowCraft: " .. v.text)
  local stopped = rawget(button, "stopped")
  if stopped then                                          -- the run's end (in chat until 1.9.0)
    GameTooltip:AddLine(string.format("Crafting stopped at skill %d, the step's end: press Escape to cancel the craft under way, which keeps its reagents. Click for what comes next.", stopped), 1, 0.82, 0, true)
  end
  for _, line in ipairs(v.tip or {}) do GameTooltip:AddLine(line, 1, 1, 1, true) end
  GameTooltip:Show()
end

-- the button on the recipe page, just above the page's own Create All, once the page is there:
-- a card (Draw), the window's frame holding the Keep arrow box. Its bottom right corner is where
-- the mark's was until 1.9.0 (Create All's top left, 170 to the right and 8 up), and it is no
-- taller, so it reaches over nothing new to the right or above: only further left, over the
-- corner art of the recipe's detail
local CARD_W, CARD_H, WELL = 236, 68, 48
local function Place()
  if button then return end
  local win, page = ProfessionsFrame, ProfessionsFrame and ProfessionsFrame.CraftingPage
  local parent, above = page, page and (page.CreateAllButton or page.CreateButton)
  if not above then
    win, parent, above = TradeSkillFrame, TradeSkillFrame, TradeSkillCreateAllButton or TradeSkillCreateButton
  end
  if not (win and parent and above) then return end
  button = CreateFrame("Button", "ForeverWowCraftMake", parent, "BackdropTemplate")
  button:SetSize(CARD_W, CARD_H)
  button:SetPoint("BOTTOMLEFT", above, "TOPLEFT", 0, 8)       -- inside the recipe's pane, its left edge on Create All's: reaching left of it covered the list and its scroll bar
  button:SetFrameLevel((above.GetFrameLevel and above:GetFrameLevel() or 1) + 3)
  S.Backdrop(button, "navy", "goldDeep", 0.95)
  -- the mark (icon.tga, 128 px, from the brand's icon) in a well whose border is in the colour
  -- of what the click does, with a glow round it pulsing in brightness in that colour (the pulse
  -- is the alpha of the frame that holds the glow, animated there and back; the mark itself
  -- stays, grey when there is nothing to do)
  button.well = CreateFrame("Frame", nil, button, "BackdropTemplate")
  button.well:SetSize(WELL, WELL)
  button.well:SetPoint("LEFT", 10, 0)
  S.Backdrop(button.well, "ink", "steel")
  button.icon = button.well:CreateTexture(nil, "ARTWORK")
  button.icon:SetPoint("TOPLEFT", 3, -3)
  button.icon:SetPoint("BOTTOMRIGHT", -3, 3)
  button.icon:SetTexture(S.MARK)
  button.icon:SetVertexColor(0.6, 0.6, 0.6)
  if button.icon.SetDesaturated then button.icon:SetDesaturated(true) end
  button.face = CreateFrame("Frame", nil, button)
  button.face:SetAllPoints()
  button.glow = button.face:CreateTexture(nil, "OVERLAY")
  button.glow:SetTexture("Interface\\Buttons\\UI-ActionButton-Border")
  button.glow:SetBlendMode("ADD")
  button.glow:SetSize(WELL * 1.75, WELL * 1.75)   -- the border art has room round its square: 124 for a 68 px mark until 1.9.0, so this much for the well
  button.glow:SetPoint("CENTER", button.well, "CENTER", 0, 0)
  button.glow:Hide()
  -- the words: the small capital word, what it is about, the grey line; the bar of a run between
  local textW = CARD_W - WELL - 30
  button.word = S.Text(button, "GameFontNormalSmall", "muted")
  button.word:SetPoint("TOPLEFT", button.well, "TOPRIGHT", 10, 0)
  button.word:SetWidth(textW)
  button.line = S.Text(button, "GameFontHighlight", "white")
  button.line:SetPoint("TOPLEFT", button.word, "BOTTOMLEFT", 0, -2)
  button.line:SetWidth(textW)
  button.line:SetWordWrap(false)
  button.bar = S.Bar(button, textW, 4, "steel")
  button.bar:SetPoint("TOPLEFT", button.line, "BOTTOMLEFT", 0, -4)
  button.bar:Hide()
  button.sub = S.Text(button, "GameFontHighlightSmall", "muted")
  button.sub:SetPoint("TOPLEFT", button.line, "BOTTOMLEFT", 0, -3)
  button.sub:SetWidth(textW)
  if button.sub.SetMaxLines then                  -- two lines where the client can hold it to two; else one, cut
    button.sub:SetWordWrap(true)
    button.sub:SetMaxLines(2)
  else
    button.sub:SetWordWrap(false)
  end
  local group = button.face.CreateAnimationGroup and button.face:CreateAnimationGroup()
  if type(group) == "table" and group.CreateAnimation then
    local a = group:CreateAnimation("Alpha")
    if a.SetFromAlpha then a:SetFromAlpha(0.35); a:SetToAlpha(1) elseif a.SetChange then a:SetChange(-0.65) end
    a:SetDuration(0.8)
    group:SetLooping("BOUNCE")
    button.pulse = group
  end
  button:SetHighlightTexture(S.WHITE, "ADD")              -- a faint light over the whole card under the mouse
  local lit = button:GetHighlightTexture()
  if type(lit) == "table" and lit.SetVertexColor then
    lit:SetVertexColor(1, 1, 1, 0.06)
    if lit.ClearAllPoints then lit:ClearAllPoints(); lit:SetPoint("TOPLEFT", 1, -1); lit:SetPoint("BOTTOMRIGHT", -1, 1) end
  end
  button:SetScript("OnClick", Click)
  button:SetScript("OnEnter", Tip)
  button:SetScript("OnLeave", function() if GameTooltip:GetOwner() == button then GameTooltip:Hide() end end)
  button:SetScript("OnShow", Refresh)
  if win.HookScript then                        -- the window's own showing and hiding, the surest word
    win:HookScript("OnShow", function() panelOpen = true; ns.ArrowBack(); Refresh() end)
    win:HookScript("OnHide", function()
      panelOpen, running, button.stopped = false, nil, nil
      if ns.Settings().arrowKeep == false then pointed = nil; Remember(); ns.ClearArrow() else Headless() end
    end)
  end
  -- the arrow kept when the panel closes: a box at the window's top right corner, by the X,
  -- on every page (its own strata: by the X it went unseen, 11 Oct 2026)
  local keep = CreateFrame("CheckButton", "ForeverWowCraftKeepArrow", win, "UICheckButtonTemplate")
  keep:SetSize(22, 22)
  keep:SetPoint("TOPRIGHT", win, "TOPRIGHT", -34, -6)
  keep:SetFrameStrata("HIGH")
  keep.label = keep:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
  keep.label:SetPoint("RIGHT", keep, "LEFT", -2, 0)
  keep.label:SetText("Keep arrow")
  keep:SetChecked(ns.Settings().arrowKeep ~= false)
  keep:SetScript("OnClick", function(s)
    local on = s:GetChecked() and true or false
    ns.Settings().arrowKeep = on
    if on then
      if pointed then ns.SetArrow(pointed.target, pointed.title, true, pointed.note, pointed.profession) end   -- ticked: the arrow back, if put away
      Headless()
    elseif not PanelShown() then
      ns.ClearArrow()                                                                       -- unticked with the window closed: as before, no arrow
      pointed = nil
      Remember()
    end                                                                                     -- unticked with it open: nothing until it closes
  end)
  keep:SetScript("OnEnter", function()
    GameTooltip:SetOwner(keep, "ANCHOR_TOP")
    GameTooltip:AddLine("Keep the arrow")
    GameTooltip:AddLine("Ticked, the arrow stays when this window closes, until what it points at is reached or it is right-clicked. Unticked, it goes with the window.", 1, 1, 1, true)
    GameTooltip:Show()
  end)
  keep:SetScript("OnLeave", function() GameTooltip:Hide() end)
  -- the panel's "Requires" changes as the character walks (to an anvil), with no event: looked at now and then
  if C_Timer and C_Timer.NewTicker then C_Timer.NewTicker(1.5, Refresh) end
  Refresh()
end

-- A craft of the run made (the client's word that the cast succeeded): the count in the words
-- goes down by one, on the button and on the arrow, and nothing else moves. The verdict itself
-- holds until the run ends (Refresh), so the arrow's target, the step and the note stay as they
-- are; only "Make 12" becomes "Make 11" (a player saw the count stand still craft after craft).
-- The last craft changes nothing: the verdict after the run says what is next
local function Counted(unit, spell)
  if unit ~= "player" or not running or not running.spell or spell ~= running.spell or not running.text then return end
  running.done = running.done + 1
  running.made = (running.made or 0) + 1                    -- the card's bar
  Draw()
  local left = running.crafts - running.done
  if left <= 0 then return end
  local text, n = running.text:gsub("^Make %d+", "Make " .. left, 1)
  if n == 0 then return end
  local v = button and button.verdict
  if v and v.spell == running.spell then v.text = text end
  if pointed and pointed.make and running.shown and pointed.title == running.shown then
    pointed.title = text
    ns.SetArrow(nil, text, false, pointed.note, pointed.profession, "make")
    ns.SetArrowAside(pointed.aside)
    Remember()
  end
  running.shown = text
  Draw()
  if button and GameTooltip:GetOwner() == button and GameTooltip:IsShown() then button:GetScript("OnEnter")() end
end

-- a skill point gained: the step's end reached stops the crafting
local function SkillChanged()
  if not running then return end
  local open = api.Open()
  local skill = open and open.rank
  if not skill then
    ns.inv.NoteSkills()
    skill = Char().skills[running.line]
  end
  if skill and skill >= running.to then
    api.Stop()
    running = nil                                          -- said on the card and in its tooltip, no longer in chat (1.9.0)
    if button then button.stopped = skill; Draw() end      -- said on the card until the next click
  end
end

local frame = CreateFrame("Frame")
for _, event in ipairs({ "ADDON_LOADED", "PLAYER_ENTERING_WORLD", "TRADE_SKILL_SHOW", "TRADE_SKILL_LIST_UPDATE", "TRADE_SKILL_UPDATE", "TRADE_SKILL_CLOSE",
                         "SKILL_LINES_CHANGED", "CHAT_MSG_SKILL", "BAG_UPDATE_DELAYED", "PLAYER_MONEY", "PLAYER_LEVEL_UP",
                         "NEW_RECIPE_LEARNED", "LEARNED_SPELL_IN_TAB", "LEARNED_SPELL_IN_SKILL_LINE", "ITEM_DATA_LOAD_RESULT",
                         "MAIL_SHOW", "MAIL_INBOX_UPDATE", "MAIL_CLOSED", "PLAYER_REGEN_ENABLED", "UNIT_SPELLCAST_SUCCEEDED" }) do
  pcall(frame.RegisterEvent, frame, event)
end
local named = false             -- a redraw for names that came is on its way
frame:SetScript("OnEvent", function(_, event, name, ...)
  if event == "UNIT_SPELLCAST_SUCCEEDED" then              -- (unit, cast, spell): a craft of a run made, the count down by one
    Counted(name, select(2, ...))
    return
  end
  if event == "ADDON_LOADED" then
    if name == "Blizzard_Professions" or name == "Blizzard_TradeSkillUI" then Place() end
    return
  end
  if event == "PLAYER_REGEN_ENABLED" then                  -- the fight is over: the verdict it held back
    if owed then Headless() end
    return
  end
  if event == "ITEM_DATA_LOAD_RESULT" then                 -- an item's name came from the client: the arrow's note names it as the game does
    -- they come in bursts (hundreds while a list is scanned): one redraw for a burst
    if pointed and not named then
      named = true
      local function redraw() named = false; if PanelShown() then Refresh() else Headless() end end
      if C_Timer and C_Timer.After then C_Timer.After(0.5, redraw) else redraw() end
    end
    return
  end
  if event == "PLAYER_ENTERING_WORLD" then                 -- a login or a reload: the arrow back as it was, then moved on
    local function back() Restore(); Headless() end
    if C_Timer and C_Timer.After then C_Timer.After(2, back) else back() end
    return
  end
  if event == "TRADE_SKILL_SHOW" then panelOpen = true; ns.ArrowBack() end     -- the profession window: the arrow put away comes back
  if event == "TRADE_SKILL_CLOSE" then                     -- fired for the overview tile too, with the window open
    running, panelOpen = nil, false
    if PanelShown() then Overview()
    elseif ns.Settings().arrowKeep == false then pointed = nil; Remember(); ns.ClearArrow()
    else Headless() end
    return
  end
  if event == "SKILL_LINES_CHANGED" or event == "CHAT_MSG_SKILL" then SkillChanged() end
  if event == "NEW_RECIPE_LEARNED" or event == "LEARNED_SPELL_IN_TAB" or event == "LEARNED_SPELL_IN_SKILL_LINE" then
    if panelOpen then Refresh() else Headless() end                    -- a recipe learned at the trainer: the arrow moves on
    return
  end
  Place()
  Refresh()
  if not PanelShown() then Headless() end
end)
Place()
if C_Timer and C_Timer.NewTicker then C_Timer.NewTicker(5, Headless) end

-- the route changed by a click in the /fwc window (skill-up, the second profession, another
-- profession picked): the Make button's words, the arrow and the shopping list at once, not at
-- the next pass (the arrow follows the skill-up box)
function ns.RoutePicked()
  if PanelShown() then Refresh() else Headless() end
  if ns.ReloadShopping then ns.ReloadShopping() end
end

-- The /fwc window's "Show me the way": the arrow set to the window's next step (a verdict as
-- Standing makes it, or ns.LearnFirst's), and brought back if it was put away. Set as the pass
-- without the panel sets it, so that it moves on as things are bought (1.9.0)
function ns.ShowTheWay(v)
  if type(v) ~= "table" or v.idle then return end
  if ns.Settings().arrow == false then ns.ArrowCommand("on", true) end           -- the arrow shown says it is on
  Point(v, "headless")
  if pointed then
    ns.SetArrow(pointed.target, pointed.title, true, pointed.note, pointed.profession, pointed.make and "make" or nil)
    ns.SetArrowAside(pointed.aside)
  end
end

-- /fwcs needs: what the client says a recipe requires, raw, for the recipe selected in the
-- panel and for the one the button's verdict is about (a spell id as the argument asks of
-- that one): to learn what the client answers, and when (11 Oct 2026: nothing for Copper
-- Tube, whose panel said Anvil and Blacksmith Hammer)
function ns.NeedsCommand(arg)
  local spells = {}
  local given = tonumber(arg)
  if given then table.insert(spells, { "asked", given }) end
  local sel = Selected()
  if sel then table.insert(spells, { "selected", sel }) end
  local v = button and button.verdict
  if v and (v.recipe or v.spell) then table.insert(spells, { "the verdict's", v.recipe or v.spell }) end
  if #spells == 0 then print(PREFIX .. "no recipe: open a profession and select one, or give a spell id (/fwcs needs 3922)"); return end
  for _, s in ipairs(spells) do
    local ok, reqs = pcall(C_TradeSkillUI and C_TradeSkillUI.GetRecipeRequirements or function() end, s[2])
    local parts = {}
    for _, r in ipairs(ok and type(reqs) == "table" and reqs or {}) do
      if type(r) == "table" then
        table.insert(parts, string.format("%s (type %s, met %s, place %s)", tostring(r.name), tostring(r.type), tostring(r.met), tostring(api.IsPlace(r))))
      else
        table.insert(parts, tostring(r))
      end
    end
    print(PREFIX .. string.format("%s recipe, spell %d (%s): %s", s[1], s[2], ns.RecipeName and (select(2, pcall(ns.RecipeName, { spell = s[2] }))) or "?",
      #parts > 0 and table.concat(parts, "; ") or (ok and "nothing" or ("error: " .. tostring(reqs)))))
  end
end

