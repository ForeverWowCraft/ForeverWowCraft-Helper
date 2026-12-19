-- The /fwc window: the site's routes for this character's auction house, less what the
-- character has (Inventory.lua), walked by Tailor.lua.
--
-- FWCS_PLANS (Plans.lua, written by the helper from the site) holds the routes.
--
-- The look (since 1.9.0, Style.lua): a title bar; on the left the character's professions,
-- the goal (the route's mode), the second profession counted, what of the character's is
-- counted, and help; on the right the next step with a button to the arrow, the skill bar with
-- the range and the gold, four tiles of what the route comes to, and the route, the shopping
-- and what is left to sell, one tab each. With no route to show, a three-step guide in its place.

local _, ns = ...
local Char, House, CountBags, CountBank, CountMail, NoteSkills, Have, PLACES =
  ns.inv.Char, ns.inv.House, ns.inv.CountBags, ns.inv.CountBank, ns.inv.CountMail,
  ns.inv.NoteSkills, ns.inv.Have, ns.inv.PLACES
local RangeSlider = ns.RangeSlider
local S = ns.style

-- The skill range: two sliders that plan a part of the route (the site's slider). Meant to be
-- behind a subscription at go-live: with RANGE false the sliders are not built and the route
-- runs from the character's skill to its end, as before.
local RANGE = true

local WIDTH, HEIGHT = 760, 660
local BAR, LEFT = 34, 190                  -- the title bar's height; the left panel's width
local PAD = 14                             -- the right side's margin
local CW = WIDTH - LEFT - 2 - 2 * PAD      -- the right side's content width
local BODY = CW - 24                       -- the list's width, the scroll bar beside it
local COLS = { 76, 46, 46, 46 }            -- the four number columns, right to left: cost, buy, have, need
local ROW_ITEM, ROW_HEAD = 32, 24          -- a list row with an icon and a note; a section's heading
local REFRESH_DELAY = 0.4                  -- seconds bag changes are gathered for before the window is drawn again
local DOT = " \194\183 "                   -- a middle dot between two parts of a line

local win, Refresh, SetSliders, ShowRange, picker, DrawPicker, DrawProfessions
local reloadSwitchesOn = false        -- the empty window is in state A and the client can enable an addon: the Reload button also switches the Plans addon on (set by Refresh)
local last      -- what the window shows: { house, plan, mine = the route less what is had, from }

-- the window drawn again after a click that changes the route, and the arrow, the Make button
-- and the shopping list moved to it at once (Craft.lua)
local function Repoint()
  Refresh()
  if ns.RoutePicked then ns.RoutePicked() end
end

-- ================================================================ text
local function Money(copper)
  if not copper then return "|cff808080?|r" end
  local sign = copper < 0 and "-" or ""
  copper = math.floor(math.abs(copper) + 0.5)
  local g, s, c = math.floor(copper / 10000), math.floor(copper % 10000 / 100), copper % 100
  if g > 0 then return string.format("%s|cffffd700%dg|r |cffc7c7cf%02ds|r", sign, g, s) end
  if s > 0 then return string.format("%s|cffc7c7cf%ds|r |cffeda55f%02dc|r", sign, s, c) end
  return string.format("%s|cffeda55f%dc|r", sign, c)
end
ns.Money = Money

-- the same without colour, for an edit box: "12g 40s", "5c"
local function PlainMoney(copper)
  copper = math.floor(math.max(0, copper or 0) + 0.5)
  local g, s, c = math.floor(copper / 10000), math.floor(copper % 10000 / 100), copper % 100
  local parts = {}
  if g > 0 then table.insert(parts, g .. "g") end
  if s > 0 then table.insert(parts, s .. "s") end
  if c > 0 or #parts == 0 then table.insert(parts, c .. "c") end
  return table.concat(parts, " ")
end

-- an amount as typed: "12g 40s 5c", "12g40s", "40s", a bare number is gold ("12", "12.5").
-- Nil for nothing or nonsense.
local function ParseMoney(text)
  text = (text or ""):lower():gsub(",", "")
  if text:match("^%s*$") or text:match("[^%d%.%sgsc]") then return nil end
  local copper, any = 0, false
  for n, unit in text:gmatch("(%d+%.?%d*)%s*([gsc]?)") do
    any = true
    copper = copper + tonumber(n) * (unit == "s" and 100 or unit == "c" and 1 or 10000)
  end
  return any and math.floor(copper + 0.5) or nil
end

local function Age(t)
  if not t or t == 0 then return "never" end
  local mins = math.floor((time() - t) / 60)
  if mins < 90 then return mins .. " min ago" end
  if mins < 48 * 60 then return math.floor(mins / 60) .. " h ago" end
  return math.floor(mins / 1440) .. " days ago"
end
ns.Age = Age

local function Title(profession)
  return (profession:gsub("%-", " "):gsub("(%a)(%a*)", function(a, b) return a:upper() .. b end))
end
ns.Title = Title

-- ================================================================ names in the client's language
-- The routes come with English names. The client knows every item's name in its own language,
-- but only hands it over for an item it has met since login (`GetItemInfo` is nil for the
-- rest): so the window asks for the rest and is drawn again as they come, English in the
-- meantime. Recipes are spells, which the client knows at once.
local asked = {}                             -- item ids the client was asked to load

-- a client in another language, where the English names are not what it shows
local function Foreign()
  local locale = GetLocale and GetLocale() or "enUS"
  return locale ~= "enUS" and locale ~= "enGB"
end

-- the item's name as this client shows it, and whether it is the client's (else the English one)
local function ItemName(item, english)
  local get = C_Item and C_Item.GetItemInfo or GetItemInfo
  local name = get and get(item)
  if name and name ~= "" then return name, true end
  if not asked[item] and C_Item and C_Item.RequestLoadItemDataByID then
    asked[item] = true
    pcall(C_Item.RequestLoadItemDataByID, item)
  end
  return english or ("item " .. item), false
end
ns.ItemName = ItemName

local function RecipeName(step)
  if step.spell then
    local name = C_Spell and C_Spell.GetSpellName and C_Spell.GetSpellName(step.spell) or GetSpellInfo and GetSpellInfo(step.spell)
    if name and name ~= "" then return name end
  end
  return step.recipe
end
ns.RecipeName = RecipeName

-- what of the character's own a stretch's recipe uses, in words: "Using your 40 Briarthorn and
-- 12 Mageroyal" (lower: "using your ..."); a third and more are "+N more". `name` gives an
-- item's name (the house's English one until the client has it)
function ns.UsingText(step, name, lower)
  local parts = {}
  for i, m in ipairs(step.mine or {}) do
    if i > 2 then parts[#parts] = parts[#parts] .. string.format(" (+%d more)", #step.mine - 2); break end
    table.insert(parts, m[2] .. " " .. name(m[1]))
  end
  return (lower and "using your " or "Using your ") .. table.concat(parts, " and ")
end

-- the window drawn again in a moment, once, however many changes come before then
local due = false
local function RedrawSoon()
  if due or not win or not win:IsShown() then return end
  due = true
  C_Timer.After(REFRESH_DELAY, function() due = false; Refresh() end)
end

local loads = CreateFrame("Frame")          -- an item's data came: draw again if it was asked for
for _, event in ipairs({ "ITEM_DATA_LOAD_RESULT", "GET_ITEM_INFO_RECEIVED" }) do pcall(loads.RegisterEvent, loads, event) end
loads:SetScript("OnEvent", function(_, _, item) if asked[item] then RedrawSoon() end end)

-- ================================================================ the gold ceiling
-- What the character can afford: the gold in the bags, or an amount typed in. The summary says
-- how far it reaches; with the box ticked the route is cut there.
local purse = CreateFrame("Frame")          -- the gold changed: draw again while it is what counts
pcall(purse.RegisterEvent, purse, "PLAYER_MONEY")
purse:SetScript("OnEvent", function() if not Char().budget.copper then RedrawSoon() end end)

local function Budget()
  local b = Char().budget or {}
  return b.copper or (GetMoney and GetMoney()) or 0, b.copper == nil
end

-- the highest skill, up to `upto`, the route from `from` with `have` in hand can be bought up to
-- for `budget` (what it spends grows with the skill; a search by halves). `from` when not even
-- the first point.
local function Reach(plan, from, have, upto, budget)
  if ns.Tailor(plan, from, have, upto).spent <= budget then return upto end
  local lo, hi = from, upto                 -- lo is within the budget, hi is not
  while hi - lo > 1 do
    local mid = math.floor((lo + hi) / 2)
    if ns.Tailor(plan, from, have, mid).spent <= budget then lo = mid else hi = mid end
  end
  return lo
end

-- The skill the gold reaches from `from` with `have` in hand, when the window's "only as far as
-- the gold goes" box is ticked; nil when it is not. The Make button and the shopping list cut
-- the step there too, so that the list asks for what the gold buys and no more (56 venom sacs for 50s
-- asked of a 20s cap).
function ns.BudgetReach(plan, from, have)
  local b = Char().budget
  if not RANGE or not (b and b.on) then return nil end
  return Reach(plan, from, have, plan.target, (Budget()))
end

-- The right end of the window's range the player chose (the slider, /fwc to), when it lies above
-- `skill`; nil when none is chosen or the skill has reached it (the route goes on from there, as
-- before). The arrow and the shopping list count the step to it, as the window does (Verdict.lua)
function ns.RangeEnd(plan, skill)
  if not RANGE then return nil end
  local upto = tonumber(Char().upto[plan.profession])
  if upto and upto > skill and upto < plan.target then return upto end
  return nil
end

-- ================================================================ tooltips
-- a title and a paragraph, under `owner`
local function Tip(owner, title, text, anchor)
  owner:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, anchor or "ANCHOR_BOTTOM")
    GameTooltip:AddLine(type(title) == "function" and title(self) or title)
    local body = type(text) == "function" and text(self) or text
    if body and body ~= "" then GameTooltip:AddLine(body, 1, 1, 1, true) end
    GameTooltip:Show()
  end)
  owner:SetScript("OnLeave", GameTooltip_Hide)
end

local function ShowItemTip(row)
  if not row.item then return end
  GameTooltip:SetOwner(row, "ANCHOR_RIGHT")
  if GameTooltip.SetItemByID then GameTooltip:SetItemByID(row.item) else GameTooltip:AddLine(row.name:GetText() or "") end
  local spots = last and ns.Catches(last.plan, row.item) and ns.CatchSpots(last.plan, row.item)       -- the fishing route: where the fish is caught
  if spots then
    GameTooltip:AddLine("Catch: " .. spots, 0.6, 0.9, 0.6, true)
    GameTooltip:AddLine(ns.CATCH_NOTE, 0.7, 0.7, 0.7, true)
  end
  -- the characters that can hand things to this one: the same auction house and faction
  local me, alts = Char(), ns.Settings().alts ~= false
  for _, c in pairs(FWCS_DB.__chars or {}) do
    local n = c.items and c.items[row.item]
    if n and c.house == me.house and c.faction == me.faction then
      local where = {}
      for i, place in ipairs(PLACES) do
        if (n[i] or 0) > 0 then table.insert(where, n[i] .. " in " .. place) end
      end
      GameTooltip:AddDoubleLine(c.name .. (c == me and "" or (alts and " (counted)" or " (not counted: 'other characters' is off)")),
        table.concat(where, ", "), 0.6, 0.8, 1, 1, 1, 1)
    end
  end
  GameTooltip:Show()
end

-- ================================================================ the window
local TABS = { { "route", "Route" }, { "shopping", "Shopping" }, { "sell", "Sell" } }

-- the left panel: what is the character's and how the route is planned
local function BuildLeft()
  local left = CreateFrame("Frame", nil, win)
  left:SetPoint("TOPLEFT", 1, -(BAR + 1))
  left:SetPoint("BOTTOMLEFT", 1, 1)
  left:SetWidth(LEFT)
  S.Fill(left, "navy"):SetAllPoints()
  local edge = S.Fill(left, "steelDeep", "BORDER")
  edge:SetPoint("TOPRIGHT", 0, 0)
  edge:SetPoint("BOTTOMRIGHT", 0, 0)
  edge:SetWidth(1)
  win.left = left
  local W = LEFT - 20

  win.profLabel = S.Label(left, "Your professions")
  win.profLabel:SetPoint("TOPLEFT", 10, -12)
  win.profs = {}                   -- a button per profession the routes cover, made as they are known (DrawProfessions)
  -- the professions the character does not have, to look at their routes: a menu under a button
  win.others = S.Button(left, W, 20, "Other professions", "ForeverWowCraftOtherProfessions")
  win.others:SetPoint("TOPLEFT", win.profLabel, "BOTTOMLEFT", 0, -8)
  win.othersMenu = CreateFrame("Frame", "ForeverWowCraftOthersMenu", win, "BackdropTemplate")
  S.Backdrop(win.othersMenu, "navy", "goldDeep", 0.98)
  win.othersMenu:SetFrameStrata("DIALOG")
  win.othersMenu:SetWidth(W)
  win.othersMenu:SetPoint("TOPLEFT", win.others, "TOPRIGHT", 6, 0)
  win.othersMenu:EnableMouse(true)
  win.othersMenu:Hide()
  win.others:SetScript("OnClick", function()
    if win.othersMenu:IsShown() then win.othersMenu:Hide() else win.othersMenu:Show() end
  end)
  Tip(win.others, "Other professions", "Look at the route of a profession this character does not have: the whole route "
    .. "is shown, from the trainer on.", "ANCHOR_RIGHT")

  -- the goal: the route's mode (its focus), a choice of two, or three on cooking with the fishing route
  win.goalLabel = S.Label(left, "Goal")
  win.goalLabel:SetPoint("TOPLEFT", win.others, "BOTTOMLEFT", 0, -16)
  local half = (W - 4) / 2
  win.goals = {
    profit = S.Button(left, half, 22, "Profit", "ForeverWowCraftGoalProfit", "toggle"),
    skill = S.Button(left, half, 22, "Skill-up", "ForeverWowCraftGoalSkill", "toggle"),
    fishing = S.Button(left, W, 22, "Fishing only", "ForeverWowCraftGoalFishing", "toggle"),
  }
  win.goals.profit:SetPoint("TOPLEFT", win.goalLabel, "BOTTOMLEFT", 0, -6)
  win.goals.skill:SetPoint("LEFT", win.goals.profit, "RIGHT", 4, 0)
  win.goals.fishing:SetPoint("TOPLEFT", win.goals.profit, "BOTTOMLEFT", 0, -4)
  win.goalNote = S.Text(left, "GameFontHighlightSmall", "muted")
  win.goalNote:SetWidth(W)
  win.goalNote:SetWordWrap(true)

  -- the second profession counted ("also have")
  win.also = S.Button(left, W, 22, "", "ForeverWowCraftAlso")

  -- from the bottom up: help, Auctionator, and what of the character's is counted
  win.feedback = S.Button(left, W, 22, "Help and feedback", "ForeverWowCraftFeedback")
  win.feedback:SetPoint("BOTTOMLEFT", 10, 10)
  win.feedback:SetScript("OnClick", function() ns.ShowFeedback() end)
  Tip(win.feedback, "Help and feedback", "Something wrong, or an idea? The project's Discord link, to copy.", "ANCHOR_RIGHT")
  win.auctionator = S.Button(left, W, 22, "Auctionator list", "ForeverWowCraftAuctionator")
  win.auctionator:SetPoint("BOTTOMLEFT", win.feedback, "TOPLEFT", 0, 6)
  win.alts = CreateFrame("CheckButton", "ForeverWowCraftAlts", left, "UICheckButtonTemplate")
  win.alts:SetSize(22, 22)
  win.alts:SetPoint("BOTTOMLEFT", win.auctionator, "TOPLEFT", -3, 10)
  win.alts.label = S.Text(left, "GameFontHighlightSmall", "steelLight")
  win.alts.label:SetPoint("LEFT", win.alts, "RIGHT", 2, 0)
  win.alts.label:SetText("Other characters")
  -- one line each for the bags, the bank, the mail and the auctions: counted, and when; the
  -- whole of it in the line's tooltip
  win.counts = {}
  local below = win.alts
  for i = 4, 1, -1 do
    local line = CreateFrame("Frame", nil, left)
    line:SetSize(W, 15)
    line:SetPoint("BOTTOMLEFT", below, "TOPLEFT", i == 4 and 3 or 0, i == 4 and 2 or 1)
    line.text = S.Text(line, "GameFontHighlightSmall", "steelLight")
    line.text:SetPoint("LEFT", 0, 0)
    line:EnableMouse(true)
    line:SetScript("OnEnter", function(self)
      GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
      GameTooltip:AddLine(self.title or "")
      if self.tip then GameTooltip:AddLine(self.tip, 1, 1, 1, true) end
      GameTooltip:Show()
    end)
    line:SetScript("OnLeave", GameTooltip_Hide)
    win.counts[i] = line
    below = line
  end
  win.countLabel = S.Label(left, "Count what I have")
  win.countLabel:SetPoint("BOTTOMLEFT", win.counts[1], "TOPLEFT", 0, 6)
end

-- the next step, at the top of the right side: what to do now, and a button to the arrow
local function BuildCard(route)
  local card = CreateFrame("Frame", "ForeverWowCraftNextStep", route, "BackdropTemplate")
  card:SetPoint("TOPLEFT", PAD, -12)
  card:SetPoint("TOPRIGHT", -PAD, -12)
  card:SetHeight(86)
  S.Backdrop(card, "navy", "gold")
  card.icon = S.ItemTile(card, 44)
  card.icon:SetPoint("LEFT", 12, 0)
  card.way = S.Button(card, 132, 26, "Show me the way", "ForeverWowCraftShowWay", "primary")
  card.way:SetPoint("TOPRIGHT", -12, -14)
  card.list = S.Button(card, 132, 20, "Shopping list", "ForeverWowCraftShowList")
  card.list:SetPoint("TOP", card.way, "BOTTOM", 0, -8)
  local textWidth = CW - 12 - 44 - 12 - 132 - 24
  card.label = S.Label(card, "Next step")
  card.label:SetTextColor(unpack(S.C.gold))
  card.label:SetPoint("TOPLEFT", card.icon, "TOPRIGHT", 12, 6)
  card.text = S.Text(card, "GameFontHighlightLarge", "white")
  card.text:SetPoint("TOPLEFT", card.label, "BOTTOMLEFT", 0, -4)
  card.text:SetWidth(textWidth)
  card.text:SetWordWrap(true)
  if card.text.SetMaxLines then card.text:SetMaxLines(2) end
  card.detail = S.Text(card, "GameFontHighlightSmall", "steelLight")
  card.detail:SetPoint("TOPLEFT", card.text, "BOTTOMLEFT", 0, -4)
  card.detail:SetWidth(textWidth)
  card.detail:SetWordWrap(true)
  if card.detail.SetMaxLines then card.detail:SetMaxLines(2) end
  card:EnableMouse(true)
  card:SetScript("OnEnter", function(self)          -- the whole story, as the Make button's tooltip has it
    local v = self.verdict
    if not v then return end
    GameTooltip:SetOwner(self, "ANCHOR_BOTTOM")
    GameTooltip:AddLine("ForeverWowCraft: " .. tostring(v.text))
    for _, line in ipairs(v.tip or {}) do GameTooltip:AddLine(line, 1, 1, 1, true) end
    GameTooltip:Show()
  end)
  card:SetScript("OnLeave", GameTooltip_Hide)
  card.way:SetScript("OnClick", function()
    if card.verdict and ns.ShowTheWay then ns.ShowTheWay(card.verdict) end
    if win.arrowBox then win.arrowBox:SetChecked(ns.Settings().arrow ~= false) end
  end)
  Tip(card.way, "Show me the way", "The arrow to where this step is done: a trainer, a vendor, the auction house, the "
    .. "mailbox or a crafting station. Right-click the arrow to put it away.")
  card.list:SetScript("OnClick", function()
    local v = card.verdict
    if v and v.shopping and ns.ShowShopping then ns.ShowShopping(v.shopping) else win.SetTab("shopping") end
  end)
  Tip(card.list, "Shopping list", "What this step needs bought, with a Buy button an item. With nothing to buy for this "
    .. "step, the Shopping tab below has the whole route's list.")
  win.card = card
end

local function NumberBox(which)
  -- the two numbers of the skill bar, typed as well as dragged: Enter takes the number, Escape leaves it
  local e = CreateFrame("EditBox", nil, win.route, "InputBoxTemplate")
  e:SetSize(36, 20)
  e:SetAutoFocus(false)
  e:SetNumeric(true)
  e:SetMaxLetters(3)
  e:SetJustifyH("CENTER")
  e:SetScript("OnEnterPressed", function(self)
    local v = tonumber(self:GetText())
    if v then win.range:Moved(which, v) end
    self:SetText(win.range[which])
    self:ClearFocus()
  end)
  e:SetScript("OnEscapePressed", function(self) self:SetText(win.range[which]); self:ClearFocus() end)
  e:SetScript("OnEditFocusLost", function(self) self:SetText(win.range[which]) end)
  return e
end

-- the skill bar (the range's two ends on it), the gold, the four tiles, the tabs and the list
local function BuildRoute(route)
  BuildCard(route)
  win.summary = S.Text(route, "GameFontHighlight", "steelLight")
  win.summary:SetPoint("TOPLEFT", win.card, "BOTTOMLEFT", 2, -10)
  win.summary:SetWidth(CW - 4)
  win.summary:SetWordWrap(false)

  if RANGE then
    -- the skill bar: the route from its start to its end, the part planned between the two ends
    -- in gold, the character's skill marked on it; the ends dragged, typed, or put back by Reset
    win.range = RangeSlider(route, CW - 36 - 8 - 8 - 36 - 8 - 60 - 6)
    win.range.track:SetColorTexture(unpack(S.C.steelDeep))
    win.range.track:SetHeight(8)
    win.range.fill:SetColorTexture(unpack(S.C.gold))
    win.range.fill:SetHeight(8)
    win.range.mark = win.range:CreateTexture(nil, "ARTWORK")
    win.range.mark:SetColorTexture(unpack(S.C.steelLight))
    win.range.mark:SetSize(2, 14)
    win.range.fromText = NumberBox("from")
    win.range.fromText:SetPoint("TOPLEFT", win.summary, "BOTTOMLEFT", 4, -8)
    win.range:SetPoint("LEFT", win.range.fromText, "RIGHT", 8, 0)
    win.range.uptoText = NumberBox("upto")
    win.range.uptoText:SetPoint("LEFT", win.range, "RIGHT", 8, 0)
    win.reset = S.Button(route, 60, 20, "Reset", "ForeverWowCraftReset")
    win.reset:SetPoint("LEFT", win.range.uptoText, "RIGHT", 6, 0)

    -- the gold ceiling: the amount, typed or from the bags; and whether the route is cut at it
    win.goldLabel = S.Label(route, "Gold")
    win.goldLabel:SetPoint("TOPLEFT", win.range.fromText, "BOTTOMLEFT", -4, -12)
    win.gold = CreateFrame("EditBox", "ForeverWowCraftGold", route, "InputBoxTemplate")
    win.gold:SetSize(100, 20)
    win.gold:SetPoint("LEFT", win.goldLabel, "RIGHT", 14, 0)
    win.gold:SetAutoFocus(false)
    win.gold:SetMaxLetters(24)
    win.gold:SetScript("OnEnterPressed", function(self)
      local text = self:GetText() or ""
      Char().budget.copper = ParseMoney(text)   -- nil for empty or nonsense: the bags again
      self:ClearFocus()
      Refresh()
    end)
    win.gold:SetScript("OnEscapePressed", function(self) self:SetText(PlainMoney((Budget()))); self:ClearFocus() end)
    win.gold:SetScript("OnEditFocusLost", function(self) self:SetText(PlainMoney((Budget()))) end)
    win.cap = CreateFrame("CheckButton", "ForeverWowCraftCap", route, "UICheckButtonTemplate")
    win.cap:SetSize(22, 22)
    win.cap:SetPoint("LEFT", win.gold, "RIGHT", 8, 0)
    win.cap:SetScript("OnClick", function()
      local b = Char().budget
      b.on = not b.on or nil
      Refresh()
    end)
    win.capLabel = S.Text(route, "GameFontHighlightSmall", "steelLight")
    win.capLabel:SetPoint("LEFT", win.cap, "RIGHT", 2, 0)
    win.capLabel:SetText("only as far as this gold goes")
    win.goldLine = S.Text(route, "GameFontHighlightSmall", "muted")      -- how far the gold reaches, in words
    win.goldLine:SetPoint("TOPLEFT", win.goldLabel, "BOTTOMLEFT", 0, -9)
    win.goldLine:SetWidth(CW - 4)
  end

  -- four tiles: to buy, what selling back brings, the two together, and the gold there is
  win.tiles = {}
  local tw = math.floor((CW - 3 * 8) / 4)
  for i, key in ipairs({ "buy", "sold", "net", "bags" }) do
    local t = CreateFrame("Frame", nil, route, "BackdropTemplate")
    t:SetSize(tw, 52)
    S.Backdrop(t, "navy", "steelDeep")
    if i == 1 then
      t:SetPoint("TOPLEFT", RANGE and win.goldLine or win.summary, "BOTTOMLEFT", -2, -10)
    else
      t:SetPoint("LEFT", win.tiles[i - 1], "RIGHT", 8, 0)
    end
    t.label = S.Label(t, "")
    t.label:SetPoint("TOPLEFT", 9, -7)
    t.value = S.Text(t, "GameFontHighlightLarge", "white")
    t.value:SetPoint("TOPLEFT", t.label, "BOTTOMLEFT", 0, -3)
    t.note = S.Text(t, "GameFontHighlightSmall", "muted")
    t.note:SetPoint("TOPLEFT", t.value, "BOTTOMLEFT", 0, -2)
    t.note:SetWidth(tw - 14)
    t.note:SetWordWrap(false)
    t:EnableMouse(true)
    t:SetScript("OnEnter", function(self)
      if not self.tip then return end
      GameTooltip:SetOwner(self, "ANCHOR_BOTTOM")
      GameTooltip:AddLine(self.title or "")
      GameTooltip:AddLine(self.tip, 1, 1, 1, true)
      GameTooltip:Show()
    end)
    t:SetScript("OnLeave", GameTooltip_Hide)
    win.tiles[key] = t
    win.tiles[i] = t
  end

  -- the tabs: the route, the shopping, what is left to sell
  win.tabs = {}
  for i, tab in ipairs(TABS) do
    local b = S.Button(route, 150, 22, "", "ForeverWowCraftTab" .. tab[2], "tab")
    if i == 1 then b:SetPoint("TOPLEFT", win.tiles[1], "BOTTOMLEFT", 0, -12) else b:SetPoint("LEFT", win.tabs[i - 1], "RIGHT", 16, 0) end
    b.key = tab[1]
    b:SetScript("OnClick", function() win.SetTab(tab[1]) end)
    win.tabs[i] = b
  end
  local rule = S.Fill(route, "steelDeep", "BORDER")
  rule:SetPoint("TOPLEFT", win.tabs[1], "BOTTOMLEFT", 0, 0)
  rule:SetWidth(CW)
  rule:SetHeight(1)

  -- what needs knowing before the numbers are right: a profession not had, a tool, the camp
  win.notice = S.Text(route, "GameFontHighlightSmall", "steelLight")
  win.notice:SetPoint("TOPLEFT", win.tabs[1], "BOTTOMLEFT", 0, -8)
  win.notice:SetWidth(CW)
  win.notice:SetSpacing(2)
  win.notice:SetWordWrap(true)

  -- the list, with a scroll bar of the game's
  win.scroll = CreateFrame("ScrollFrame", "ForeverWowCraftWindowScroll", route, "UIPanelScrollFrameTemplate")
  win.body = CreateFrame("Frame", nil, win.scroll)
  win.body:SetSize(BODY, 10)
  win.scroll:SetScrollChild(win.body)
  win.rows = {}
end

-- the guide in the place of a route: three steps, Done, Now and Then, the Now one's words, and
-- its one button. Laid out at fixed places, so that the secure Reload button never moves
local function BuildGuide(guide)
  guide.title = S.Text(guide, "GameFontHighlightLarge", "white")
  guide.title:SetPoint("TOPLEFT", PAD + 6, -26)
  guide.title:SetText("Three steps to your first route")
  guide.steps = {}
  for i = 1, 3 do
    local fs = S.Text(guide, "GameFontHighlight", "steelLight")
    fs:SetPoint("TOPLEFT", i == 1 and guide.title or guide.steps[i - 1], "BOTTOMLEFT", 0, i == 1 and -18 or -10)
    fs:SetWidth(CW - 12)
    fs:SetWordWrap(true)
    guide.steps[i] = fs
  end
  guide.rule = S.Fill(guide, "steelDeep", "BORDER")
  guide.rule:SetPoint("TOPLEFT", guide.steps[3], "BOTTOMLEFT", 0, -16)
  guide.rule:SetSize(CW - 12, 1)
  guide.lead = S.Text(guide, "GameFontHighlight", "white")
  guide.lead:SetPoint("TOPLEFT", guide.rule, "BOTTOMLEFT", 0, -14)
  guide.lead:SetWidth(CW - 12)
  guide.lead:SetWordWrap(true)
  guide.detail = S.Text(guide, "GameFontHighlightSmall", "steelLight")
  guide.detail:SetPoint("TOPLEFT", guide.lead, "BOTTOMLEFT", 0, -8)
  guide.detail:SetWidth(CW - 12)
  guide.detail:SetWordWrap(true)
  guide.detail:SetSpacing(3)
  guide.actions = CreateFrame("Frame", nil, guide)
  guide.actions:SetPoint("TOPLEFT", PAD + 6, -290)
  guide.actions:SetSize(CW - 12, 26)
  -- the realm's kind, where the game does not say it (as /fwc realm <kind>)
  guide.realms = {}
  local x = 0
  for _, kind in ipairs({ { "pve", "PvE" }, { "pvp", "PvP" }, { "rp", "RP" }, { "rppvp", "RP PvP" } }) do
    local b = S.Button(guide.actions, kind[2] == "RP PvP" and 72 or 60, 24, kind[2], "ForeverWowCraftRealm" .. kind[2]:gsub(" ", ""))
    b:SetPoint("LEFT", x, 0)
    x = x + (kind[2] == "RP PvP" and 72 or 60) + 6
    b:SetScript("OnClick", function() ns.Print(ns.SayRealmKind(kind[1])); Refresh() end)
    table.insert(guide.realms, b)
  end
  win.guide = guide
end

local function Build()
  win = CreateFrame("Frame", "ForeverWowCraftWindow", UIParent, "BackdropTemplate")
  win:SetSize(WIDTH, HEIGHT)
  win:SetFrameStrata("HIGH")
  win:SetClampedToScreen(true)
  win:SetMovable(true)
  win:EnableMouse(true)
  win:RegisterForDrag("LeftButton")
  win:SetScript("OnDragStart", win.StartMoving)
  win:SetScript("OnDragStop", function(self)
    self:StopMovingOrSizing()
    local point, _, relPoint, x, y = self:GetPoint()
    ns.Settings().winPos = { point, relPoint, x, y }
  end)
  local pos = ns.Settings().winPos
  if pos then win:SetPoint(pos[1], UIParent, pos[2], pos[3], pos[4]) else win:SetPoint("CENTER") end
  table.insert(UISpecialFrames, "ForeverWowCraftWindow")      -- Escape closes it

  -- the title bar: the name, the house and its prices' age, then Settings, the arrow and the X
  S.Window(win, "ForeverWowCraft", BAR)
  win.settings = S.Button(win.bar, 72, 20, "Settings", "ForeverWowCraftSettings")
  win.settings:SetPoint("RIGHT", win.close, "LEFT", -6, 0)
  win.settings:SetScript("OnClick", function() ns.OpenOptions() end)
  Tip(win.settings, "Settings", "Interface > AddOns > ForeverWowCraft: every switch of the addon.")
  -- the arrow on or off: the same switch as /fwcs arrow on|off (an easy way to it, in this window)
  win.arrowBox = CreateFrame("CheckButton", "ForeverWowCraftArrowBox", win.bar, "UICheckButtonTemplate")
  win.arrowBox:SetSize(22, 22)
  win.arrowBox:SetPoint("RIGHT", win.settings, "LEFT", -8, 0)
  win.arrowBox.label = S.Text(win.bar, "GameFontHighlightSmall", "steelLight")
  win.arrowBox.label:SetPoint("RIGHT", win.arrowBox, "LEFT", -2, 0)
  win.arrowBox.label:SetText("Arrow")
  win.arrowBox:SetChecked(ns.Settings().arrow ~= false)
  win.arrowBox:SetScript("OnClick", function(s) ns.ArrowCommand(s:GetChecked() and "on" or "off", true) end)   -- the box shows the switch: quiet
  Tip(win.arrowBox, "The arrow", "Ticked, an arrow on the screen leads to what the next step needs. The same switch as on the options page.")
  -- shown while no helper has written to the addon (ShowHelper): in the guide, or in the title bar
  win.gethelper = S.Button(win, 110, 22, "Get the helper", "ForeverWowCraftGetHelper")
  win.gethelper:SetScript("OnClick", function() ns.ShowHelper() end)
  win.gethelper:SetFrameLevel((win:GetFrameLevel() or 0) + 10)      -- over the right side's background, wherever it is put
  win.gethelper:Hide()

  BuildLeft()
  local right = CreateFrame("Frame", nil, win)
  right:SetPoint("TOPLEFT", win.left, "TOPRIGHT", 0, 0)
  right:SetPoint("BOTTOMRIGHT", -1, 1)
  S.Fill(right, "panel"):SetAllPoints()
  win.right = right
  win.route = CreateFrame("Frame", nil, right)
  win.route:SetAllPoints()
  BuildRoute(win.route)
  BuildGuide(CreateFrame("Frame", nil, right))
  win.guide:SetAllPoints()

  -- the empty window's way on: a reload (a secure button running /reload: the game lets no addon call
  -- ReloadUI). Shown while the helper runs and this character's house has no routes here yet. While the Plans
  -- addon is there but off (state A) it reads "Switch on and reload" and its PreClick enables the addon first, so one
  -- click does both; the secure OnClick is left alone. PreClick reads the state Refresh set, never EmptyState().
  -- Anchored once, to the guide's fixed place for its button: a secure button is not moved in a fight.
  win.reload = S.Button(win, 120, 24, "Reload now", "ForeverWowCraftWindowReload", "primary", "SecureActionButtonTemplate")
  win.reload:SetPoint("TOPLEFT", win.guide.actions, "TOPLEFT", 0, 0)
  win.reload:SetFrameLevel((win:GetFrameLevel() or 0) + 10)
  win.reload:SetAttribute("type", "macro")
  win.reload:SetAttribute("macrotext", "/reload")
  win.reload:RegisterForClicks("AnyDown", "AnyUp")
  win.reload:SetScript("PreClick", function()
    if reloadSwitchesOn then ns.EnablePlans() end
  end)
  win.reload:Hide()

  -- the small print, under the list: the helper when it is not there or not running, else how to see who has what
  win.foot = S.Text(right, "GameFontHighlightSmall", "muted")
  win.foot:SetPoint("BOTTOMLEFT", PAD, 9)
  win.foot:SetWidth(CW)
  win.foot:SetWordWrap(true)

  win:SetScript("OnShow", function() Refresh() end)
  win:Hide()
end

-- A quiet line about the helper when it is not there or not running (the helper stamps
-- Plans.lua when it writes it): what is recorded stays on the PC until it is. Nil when fine.
local HELPER_STALE = 2 * 86400
local function HelperNote()
  if not FWCS_PLANS_WRITTEN then
    return "|cff808080The helper is not installed on this PC: foreverwowcraft.com/helper. It sends the prices the addon records, and fetches the routes.|r"
  elseif time() - FWCS_PLANS_WRITTEN > HELPER_STALE then
    return string.format("|cff808080The helper last ran %s: start it (the icon by the clock), and what the addon recorded is sent.|r", Age(FWCS_PLANS_WRITTEN))
  end
end

-- ================================================================ why the window is empty
-- When no house is found for the character, the one cause the addon can tell, and its one next step. Worked
-- out only when the window is drawn empty: nothing on a timer, nothing recorded or sent. From the files the helper
-- writes (Plans.lua: FWCS_PLANS_WRITTEN, FWCS_SITE, FWCS_PLANS_PROBLEM) and the game's AddOns list.
local PLANS_ADDON = "ForeverWowCraftPlans"
local COVERED = { regions = { US = true, AU = true, EU = true, TW = true, KR = true },
                  rules = { ["PvE"] = true, ["PvP"] = true, ["RP"] = true, ["RP PvP"] = true } }      -- the core's config.HOUSE_PATTERNS

-- A function of the game's AddOns list: C_AddOns' where the client has it, else the old global, under pcall.
-- Returns pcall's results, or false when the client has no such function.
local function AddOnCall(name, ...)
  local api = (type(C_AddOns) == "table" and C_AddOns[name]) or _G[name]
  if type(api) ~= "function" then return false end
  return pcall(api, ...)
end

-- The Plans addon in the AddOns list: "loaded", "off" (there, not loaded: unticked, or ticked and not yet
-- reloaded), "missing" (no folder), "other" (there, and not loadable for a reason a tick does not mend), or nil when the
-- client cannot say; and the reason the game gave (GetAddOnInfo's fifth value: "DISABLED", "MISSING", ...).
local function PlansAddOnState()
  local ok, first, _, _, _, fifth = AddOnCall("GetAddOnInfo", PLANS_ADDON)
  if not ok then return nil end
  local name, reason = first, fifth
  if type(first) == "table" then name, reason = first.name, first.reason end       -- newer clients answer with a table
  if name == nil or reason == "MISSING" then return "missing", reason end
  local lok, loaded = AddOnCall("IsAddOnLoaded", PLANS_ADDON)
  if not lok then return nil end
  if loaded then return "loaded", reason end
  if reason == nil or reason == "" or reason == "DISABLED" then return "off", reason or "" end
  return "other", reason
end

local function CanSwitchOn()
  return (type(C_AddOns) == "table" and type(C_AddOns.EnableAddOn) == "function") or type(EnableAddOn) == "function"
end

-- Enables the Plans addon (the secure reload button's PreClick, in state A only).
function ns.EnablePlans()
  AddOnCall("EnableAddOn", PLANS_ADDON)
end

local PROBLEMS = { reach = true, update = true, unusable = true }

-- The guide's three steps: the helper, this character's routes, a profession and its window. Each
-- state says which is the step to do now (`now`), may name a step its own way (`steps`), and gives
-- the lines under them (`text`, as the window said them before 1.9.0) and its one button (`action`:
-- "reload", "helper", "realm").
local STEPS = {
  { done = "The helper is on this PC", todo = "Install the helper on this PC" },
  { done = "Routes for this auction house are here", todo = "Get this character's routes" },
  { done = "A profession is picked", todo = "Open your profession window: the Make button on it walks the route" },
}
local RELOAD, SWITCH = "Reload now", "Switch on and reload"

-- { letter, summary (the one line chat says, and the guide's first under the steps), now, steps = { [i] = words },
-- text = lines, action, reload = whether the Reload button is shown, switch = whether that button also switches the
-- Plans addon on (state A with a client that can), debug = what the letter means and its inputs }
local function EmptyState()
  local summary = "No routes for this character's auction house yet."
  local helper = FWCS_PLANS_WRITTEN and true or false
  if not ns.RealmName() then                       -- the game names no realm (20 Nov 2026), and nothing remembered says which
    return { letter = "R", summary = "The game is not telling the addon which realm this is.", now = 2, helperDone = helper,
             steps = { [2] = "Say which kind of realm this is" }, action = "realm",
             text = { "Say which kind of realm you play on to get its auction house's routes: click one below,",
                      "or type /fwc realm pve, /fwc realm pvp, /fwc realm rp or /fwc realm rppvp.",
                      "The realm list at character select names the kind beside each realm.",
                      "Then type /reload." },
             debug = "the realm is not known" }
  end
  if not helper then
    local state, reason = PlansAddOnState()
    if state == "off" then
      local can = CanSwitchOn()
      return { letter = "A", summary = "The ForeverWowCraft Plans addon is switched off.", reload = true, switch = can, now = 1,
               steps = { [1] = "Switch on the ForeverWowCraft Plans addon" }, action = "reload",
               text = can and {
                 "The routes are kept in a second addon, ForeverWowCraft Plans, and it is not loaded.",
                 "Click " .. SWITCH .. " below.",
                 "Or tick it in the AddOns list (Esc > AddOns) and type /reload." } or {
                 "The routes are kept in a second addon, ForeverWowCraft Plans, and it is not loaded.",
                 "Tick it in the AddOns list (Esc > AddOns, or the AddOns button at character select),",
                 "then click " .. RELOAD .. " below, or type /reload." },
               debug = "plans addon off (reason " .. (reason ~= "" and reason or "none") .. ")" }
    end
    return { letter = "B", summary = summary, now = 1, action = "helper", text = {
               "The helper on this PC fetches the routes from foreverwowcraft.com and sends the prices the",
               "addon records. Until it is installed, what is recorded stays on this PC." },
             debug = "no helper has written Plans.lua (plans addon: " .. tostring(state) .. ")" }
  end
  local problem = FWCS_PLANS_PROBLEM
  if type(problem) == "table" and PROBLEMS[problem.kind] then
    local when = Age(problem.at)
    local texts = {
      reach = { string.format("The helper on this PC could not reach foreverwowcraft.com (%s).", when),
                "It tries again by itself about every ten minutes.",
                "Then click " .. RELOAD .. " below, or type /reload." },
      update = { "The site's routes need a newer helper than the one on this PC.",
                 "Update it from the helper's icon by the clock, or at foreverwowcraft.com/helper." },
      unusable = { string.format("The helper fetched routes it could not use (%s).", when),
                   "It tries again by itself about every ten minutes. Nothing for you to do." } }
    local why = { letter = "C", summary = "The helper could not fetch the routes.", reload = problem.kind == "reach", text = texts[problem.kind],
                  now = 2, steps = { [2] = "Wait for the helper to reach foreverwowcraft.com" }, action = "reload",
                  debug = "helper could not fetch (" .. problem.kind .. ", " .. when .. ")" }
    if problem.kind == "update" then why.now, why.steps, why.action = 1, { [1] = "Update the helper" }, "helper"
    elseif problem.kind == "unusable" then why.steps, why.action = { [2] = "Wait for routes the helper can use" }, nil end
    return why
  end
  local realm, faction = ns.RealmName() or "?", (UnitFactionGroup and UnitFactionGroup("player")) or ""
  local ruled = ns.inv.Ruled(realm)
  local site = type(FWCS_SITE) == "table" and type(FWCS_SITE.houses) == "table" and FWCS_SITE or nil
  local again = { "Click " .. RELOAD .. " below, or type /reload. The helper sees a new character at its",
                  "first reload and fetches the routes of its auction house within a minute;",
                  "a second reload shows them here." }
  local reloadStep = { [2] = "Reload to get this character's routes" }
  if site and ruled then
    local listed = false
    for _, h in ipairs(site.houses) do
      if type(h) == "table" and h[1] == ruled and h[2] == faction then listed = true end
    end
    if listed then
      table.insert(again, "Still empty after that? Check that the helper is running: its icon is by the clock.")
      return { letter = "D", summary = summary, reload = true, text = again, now = 2, steps = reloadStep, action = "reload",
               debug = "the site lists this house, Plans.lua does not have it (" .. #site.houses .. " houses listed)" }
    end
    local region, rules = realm:match("^CAMWOW (%a+)%d+ Realm %d+ (.+)$")
    local step, remedy = "Wait for this auction house's routes", { "Routes for this auction house are not planned yet.",
                                                                  "They arrive here by themselves once they are." }
    if not COVERED.regions[region or ""] then step, remedy = "This region is not covered yet", { "ForeverWowCraft does not cover this region yet." }
    elseif not COVERED.rules[rules or ""] then step, remedy = "This kind of realm is not covered yet", { "ForeverWowCraft does not cover this kind of realm yet." } end
    local out = { string.format("No routes on foreverwowcraft.com for %s (%s).", realm, faction ~= "" and faction or "?") }
    for _, line in ipairs(remedy) do table.insert(out, line) end
    return { letter = "E", summary = "The site has no routes for this auction house right now.", text = out, now = 2, steps = { [2] = step },
             debug = "the site has no routes for this house (" .. #site.houses .. " listed, region " .. tostring(region) .. ")" }
  end
  table.insert(again, site and "Still empty after that? ForeverWowCraft does not cover this realm yet."
                            or "Still empty? Check that the helper is running and up to date: its icon is by the clock.")
  return { letter = "F", summary = summary, reload = true, text = again, now = 2, steps = reloadStep, action = "reload",
           debug = site and "cannot tell: the realm's name names no auction house" or "cannot tell: Plans.lua has no list of the site's houses" }
end

-- the guide for a character of a house with routes and no profession trained, none picked
local function NoProfession(house)
  return { letter = "P", summary = "This character has no profession yet.", now = 3,
           steps = { [2] = string.format("Routes for %s (%s) are here", house.realm or "?", house.faction or "?"), [3] = "Train a profession" },
           text = { "Train one, and its route shows here, from your skill, less what you have.",
                    "To look at a route before you train it, pick one under Other professions on the left." } }
end

local STATE_WORDS = { Done = "green", Now = "gold", Then = "muted" }
local function DrawGuide(why)
  local g = win.guide
  for i = 1, 3 do
    local state = i < why.now and "Done" or i == why.now and "Now" or "Then"
    if i == 1 and why.helperDone == false then state = "Then" end         -- the realm first, the helper still to come
    local words = why.steps and why.steps[i] or (state == "Done" and STEPS[i].done or STEPS[i].todo)
    g.steps[i]:SetText(S.Paint(state, STATE_WORDS[state]) .. DOT .. S.Paint(words, state == "Now" and "white" or state == "Done" and "steelLight" or "muted"))
  end
  g.lead:SetText(why.summary or "")
  g.detail:SetText(table.concat(why.text or {}, "\n"))
  for _, b in ipairs(g.realms) do if why.action == "realm" then b:Show() else b:Hide() end end
end

local debugged
-- the slider set to the plan's range and the part of it shown; the character's own skill marked
SetSliders = function(plan, from, upto, rank)
  win.range:Set(plan.start, plan.target, from, upto)
  local w = win.range:GetWidth()
  if rank and w and w > 16 and plan.target > plan.start then
    win.range.mark:SetPoint("CENTER", win.range, "LEFT", 8 + (math.max(plan.start, math.min(rank, plan.target)) - plan.start) / (plan.target - plan.start) * (w - 16), 0)
    win.range.mark:Show()
  else
    win.range.mark:Hide()
  end
end

-- the slider, its numbers and Reset: there only while a route is shown
ShowRange = function(on)
  if not RANGE then return end
  for _, f in ipairs({ win.range, win.range.fromText, win.range.uptoText, win.reset, win.goldLabel, win.gold, win.cap, win.capLabel, win.goldLine }) do
    if on then f:Show() else f:Hide() end
  end
end

-- The notices under the tabs, and the list starting under them: a notice's height is only
-- known once it is drawn. The list ends over the footnote, however many lines that takes.
local function SetNotice(text)
  win.notice:SetText(text)
  win.scroll:ClearAllPoints()
  if text ~= "" then
    win.notice:Show()
    win.scroll:SetPoint("TOPLEFT", win.notice, "BOTTOMLEFT", 0, -8)
  else
    win.notice:Hide()
    win.scroll:SetPoint("TOPLEFT", win.tabs[1], "BOTTOMLEFT", 0, -6)
  end
  win.scroll:SetPoint("BOTTOMRIGHT", win.route, "BOTTOMRIGHT", -PAD - 22, 12 + math.max(win.foot:GetStringHeight() or 0, 14))
end

-- A box over the window, of the window's look: a title, a close X; `w` by `h`
local function Dialog(w, h, y)
  local box = CreateFrame("Frame", nil, win, "BackdropTemplate")
  box:SetSize(w, h)
  box:SetPoint("CENTER", win, "CENTER", 0, y)
  box:SetFrameStrata("DIALOG")
  box:EnableMouse(true)
  S.Backdrop(box, "navy", "gold", 0.99)
  box.title = S.Text(box, "GameFontNormal", "gold")
  box.title:SetPoint("TOPLEFT", 12, -10)
  local close = S.Button(box, 22, 18, "X")
  close:SetPoint("TOPRIGHT", -8, -6)
  close:SetScript("OnClick", function() box:Hide() end)
  win:HookScript("OnHide", function() box:Hide() end)
  return box
end

-- An addon cannot write the clipboard: the Auctionator import string is put in a box, selected,
-- for Ctrl+C. Two of them to choose from: what is left after what the character has (the
-- default), or everything, as if from nothing.
local copyBox
local function ShowCopyBox(whole)
  local box = copyBox
  local w = WIDTH - 60
  if not box then
    box = Dialog(w, 150, 40)
    copyBox = box
    box.title:SetText("Auctionator shopping list")
    box.left = S.Button(box, 190, 22, "Less what you have", nil, "toggle")
    box.left:SetPoint("TOPLEFT", 12, -32)
    box.left:SetScript("OnClick", function() ShowCopyBox(false) end)
    box.whole = S.Button(box, 190, 22, "Everything, from nothing", nil, "toggle")
    box.whole:SetPoint("LEFT", box.left, "RIGHT", 6, 0)
    box.whole:SetScript("OnClick", function() ShowCopyBox(true) end)
    box.stats = S.Text(box, "GameFontHighlight")
    box.stats:SetPoint("TOPLEFT", 12, -62)
    box.stats:SetWidth(w - 24)
    box.help = S.Text(box, "GameFontHighlightSmall", "steelLight")
    box.help:SetPoint("TOPLEFT", 12, -82)
    box.help:SetWidth(w - 24)
    box.help:SetWordWrap(true)
    box.edit = CreateFrame("EditBox", nil, box, "InputBoxTemplate")
    box.edit:SetSize(w - 36, 24)
    box.edit:SetPoint("BOTTOMLEFT", 18, 12)
    box.edit:SetAutoFocus(false)
    box.edit:SetScript("OnEscapePressed", function() box:Hide() end)
    box.edit:SetScript("OnTextChanged", function(self)        -- the text is to copy, not to edit
      if self:GetText() ~= box.text then self:SetText(box.text or ""); self:HighlightText() end
    end)
    box.edit:SetScript("OnEditFocusGained", function(self) self:HighlightText() end)
  end
  S.SetOn(box.left, not whole)
  S.SetOn(box.whole, whole)
  local text, sum = ns.AuctionatorImport(whole)
  box.text = text
  box.stats:SetText(string.format("|cff%s%d|r distinct item%s, |cff%s%s|r units%s, about %s at the route's prices%s",
    S.HEX.goldLight, sum.items, sum.items == 1 and "" or "s", S.HEX.goldLight, FormatLargeNumber(sum.units),
    sum.recipes > 0 and string.format(" (%d recipe%s)", sum.recipes, sum.recipes == 1 and "" or "s") or "",
    Money(sum.cost), sum.unpriced > 0 and string.format(" (%d without a price)", sum.unpriced) or ""))
  box.help:SetText((whole and "Every auction house purchase of the route from here, whatever you have. "
      or "What is still to buy on the auction house after your bags and bank. ")
    .. (text == "" and "Nothing: there is nothing to buy." or "Ctrl+C copies it (it is selected). Then Auction House, Shopping tab, Import, paste, Import.")
    .. (sum.english > 0 and string.format("\n|cff%s%d name%s still in English:|r the game has not handed over its own yet. "
      .. "Close this and open it again in a moment; Auctionator finds an item by the name your game shows.", S.HEX.goldLight, sum.english, sum.english == 1 and " is" or "s are") or ""))
  box.edit:SetText(box.text)
  box:Show()
  box.edit:SetFocus()
  box.edit:HighlightText()
end

-- A link shown selected, for Ctrl+C (the game opens no browser): the project's Discord for
-- feedback and help (ns.DISCORD), and the helper's page for an install without one (ns.HELPER_URL).
local linkBox
function ns.ShowLink(title, help, link)
  if not win then return end
  local box = linkBox
  if not box then
    box = Dialog(440, 116, 60)
    linkBox = box
    box.help = S.Text(box, "GameFontHighlightSmall", "steelLight")
    box.help:SetPoint("TOPLEFT", 12, -32)
    box.help:SetWidth(440 - 24)
    box.help:SetWordWrap(true)
    box.edit = CreateFrame("EditBox", nil, box, "InputBoxTemplate")
    box.edit:SetSize(440 - 36, 24)
    box.edit:SetPoint("BOTTOMLEFT", 18, 12)
    box.edit:SetAutoFocus(false)
    box.edit:SetScript("OnEscapePressed", function() box:Hide() end)
    box.edit:SetScript("OnTextChanged", function(self)        -- the link is to copy, not to edit
      if self:GetText() ~= box.link then self:SetText(box.link); self:HighlightText() end
    end)
    box.edit:SetScript("OnEditFocusGained", function(self) self:HighlightText() end)
  end
  box.link = link
  box.title:SetText(title)
  box.help:SetText(help)
  box.edit:SetText(link)
  box:Show()
  box.edit:SetFocus()
  box.edit:HighlightText()
end

function ns.ShowFeedback()
  ns.ShowLink("Feedback and help", "Something wrong, or an idea? Say so on the project's Discord. "
    .. "Ctrl+C copies the link (it is selected); paste it into your browser.", ns.DISCORD)
end

function ns.ShowHelper()
  ns.ShowLink("The helper", "The helper runs beside the game, an icon by the clock: it sends the prices the addon records and fetches "
    .. "the routes /fwc shows. For Windows; it installs the addon too. Ctrl+C copies the address (it is selected); "
    .. "paste it into your browser.", ns.HELPER_URL)
end

-- ================================================================ the list's rows
-- A row of the list: an item's (its icon framed in its quality's colour, the name, a grey note
-- under it, four numbers at the right), a section's heading (its name and the numbers' heads),
-- or a line of words that wraps
local function Row(i)
  local row = win.rows[i]
  if row then return row end
  row = CreateFrame("Frame", nil, win.body)
  row:SetWidth(BODY)
  row.bg = S.Fill(row, "navy", "BACKGROUND", 0.55)
  row.bg:SetPoint("TOPLEFT", 0, -1)
  row.bg:SetPoint("BOTTOMRIGHT", 0, 1)
  row.icon = S.ItemTile(row, 24)
  row.icon:SetPoint("LEFT", 3, 0)
  row.cells = {}
  local right = -6
  for n, width in ipairs(COLS) do
    local fs = S.Text(row, "GameFontHighlightSmall")
    fs:SetWidth(width)
    fs:SetJustifyH("RIGHT")
    fs:SetPoint("RIGHT", row, "RIGHT", right, 0)
    right = right - width - 4
    row.cells[n] = fs
  end
  row.room = BODY + right                  -- what is left of the row for the name, left of the numbers
  row.name = S.Text(row, "GameFontHighlight")
  row.note = S.Text(row, "GameFontHighlightSmall", "muted")
  row.note:SetWordWrap(false)
  row:EnableMouse(true)
  row:SetScript("OnEnter", ShowItemTip)
  row:SetScript("OnLeave", GameTooltip_Hide)
  win.rows[i] = row
  return row
end

-- the row laid out for its kind, at `y` from the top of the list; returns its height
local function Lay(row, line, y)
  local kind = line.kind
  row.name:ClearAllPoints()
  row.name:SetText(line[1])
  row.note:SetText(line.note or "")
  for n = 1, 4 do row.cells[n]:SetText(line[6 - n]) end      -- cells run right to left: cost, buy, have, need
  row.item = line.item
  local h
  if kind == "item" then
    row.icon:Show()
    if line.item then row.icon:SetItem(line.item) else row.icon:SetMark() end
    row.bg:Show()
    row.name:SetFontObject("GameFontHighlight")
    row.name:SetWordWrap(false)
    row.name:SetWidth(row.room - 40)
    if line.note and line.note ~= "" then
      row.name:SetPoint("TOPLEFT", 36, -3)
      row.note:SetPoint("TOPLEFT", row.name, "BOTTOMLEFT", 0, -2)
      row.note:SetWidth(row.room - 40)
      row.note:Show()
    else
      row.name:SetPoint("LEFT", 36, 0)
      row.note:Hide()
    end
    h = ROW_ITEM
  else
    row.icon:Hide()
    row.bg:Hide()
    row.note:Hide()
    if kind == "head" then
      row.name:SetFontObject("GameFontNormalSmall")
      row.name:SetWordWrap(false)
      row.name:SetWidth(row.room - 8)
      row.name:SetPoint("BOTTOMLEFT", 4, 3)
      h = ROW_HEAD
    else                                                     -- words that wrap at the row's width
      row.name:SetFontObject("GameFontHighlightSmall")
      row.name:SetWordWrap(true)
      row.name:SetWidth(BODY - 8)
      row.name:SetPoint("TOPLEFT", 4, -2)
      h = math.max(16, math.ceil(tonumber(row.name:GetStringHeight()) or 0) + 5)
    end
  end
  row:SetHeight(h)
  row:ClearAllPoints()
  row:SetPoint("TOPLEFT", 0, -y)
  return h
end

-- ================================================================ what it shows
local lines     -- the rows being put together: { text, need, have, buy, cost, item = itemID, note, kind }
local tabs      -- the rows of each tab: { route = {...}, shopping = {...}, sell = {...} }
-- (last: what the window shows, { house, plan, mine = the route less what is had, from }; declared at the top)

-- a row of the list: an item's (with numbers, or an item), or else words
local function Line(text, need, have, buy, cost, item, note)
  local numbers = (need or "") ~= "" or (have or "") ~= "" or (buy or "") ~= "" or (cost or "") ~= ""
  table.insert(lines, { text, need or "", have or "", buy or "", cost or "", item = item, note = note,
                        kind = (item or numbers) and "item" or "text" })
end

local function Head(text, need, have, buy, cost)
  local function h(s) return s and ("|cff" .. S.HEX.muted .. s .. "|r") or "" end
  table.insert(lines, { "|cff" .. S.HEX.gold .. text .. "|r", h(need), h(have), h(buy), h(cost), kind = "head" })
end

local function Sorted(t, weight)
  local keys = {}
  for k in pairs(t) do table.insert(keys, k) end
  table.sort(keys, function(a, b)
    local wa, wb = weight(a), weight(b)
    if wa ~= wb then return wa > wb end
    return a < b
  end)
  return keys
end

-- the plans of a house as { profession = { variant = plan } }, and the professions in order:
-- the character's own first
local function Professions(house)
  local by, names = {}, {}
  for _, plan in pairs(house.plans or {}) do
    if not by[plan.profession] then by[plan.profession] = {}; table.insert(names, plan.profession) end
    by[plan.profession][plan.variant] = plan
  end
  local fish = house.fish                      -- the fishing route (Inventory.lua): one more route of its profession, picked apart from the variants
  if fish and by[fish.profession] then by[fish.profession].fishing = fish end
  local skills = Char().skills
  local function rank(name) local _, p = next(by[name]); return skills[p.skill_line] end
  table.sort(names, function(a, b)
    if (rank(a) ~= nil) ~= (rank(b) ~= nil) then return rank(a) ~= nil end
    return a < b
  end)
  return by, names
end

local function Rank(by, name)
  local _, p = next(by[name] or {})
  return p and Char().skills[p.skill_line]
end

-- The secondary professions, by skill line: every character can have them, so they are not
-- a second profession to count (not yet, at least). Cooking, First Aid, Fishing.
local SECONDARY = { [185] = true, [129] = true, [356] = true }
local function IsSecondary(by, name)
  local _, p = next(by[name] or {})
  return p and SECONDARY[p.skill_line] or false
end

-- The second profession counted for a route ("also have" on the site): the one the player
-- picked for this profession, or, left to itself, the other primary one the character has.
-- Returns the name and whether it was picked by the player (false for "none").
local function Companion(profession, by)
  local pick = Char().also[profession]        -- a name; false for none; nil for by itself
  if pick ~= nil then return pick or nil, true end
  local names = {}
  for name in pairs(by) do
    if name ~= profession and Rank(by, name) and not IsSecondary(by, name) then table.insert(names, name) end
  end
  table.sort(names)
  return names[1], false
end

-- the route that counts a companion, where the site found it changes something
local function WithCompanion(house, plan, also)
  return plan and also and house.also and house.also[plan.profession .. "-" .. plan.variant .. "+" .. also] or nil
end

-- A variant of the document, { key, label, recipes, focus }: the recipes a route may use times
-- what it is for (profit: what is made is sold; skill: nothing is). A document from before has
-- two parts: its recipes are the key and its focus is profit.
local function Variant(house, key)
  for _, v in ipairs(house.variants or {}) do
    if v[1] == key then return { key = v[1], label = v[2], recipes = v[3] or v[1], focus = v[4] or "profit" } end
  end
end

-- the key of the variant with these recipes and this focus, or nil
local function VariantFor(house, recipes, focus)
  for _, v in ipairs(house.variants or {}) do
    if (v[3] or v[1]) == recipes and (v[4] or "profit") == focus then return v[1] end
  end
end

-- the route of a profession: the variant picked, or the first it has; with its companion where
-- that changes it. Returns the plan, the companion, and whether the plan counts it
local function Effective(plan) return ns.Effective and ns.Effective(plan) or plan end     -- the route at the character's level (Tailor.lua)

local function RouteOf(house, by, profession)
  local s = ns.Settings()
  local variants = by[profession or ""] or {}
  -- "Fishing only" (Char().fishing, per character) is the route of the profession that has it,
  -- and no other's: the choice stays while another profession is looked at
  local plan = variants.fishing and Char().fishing and variants.fishing or variants[s.variant or ""]
  if not plan then
    for _, v in ipairs(house.variants or {}) do
      if variants[v[1]] then plan = variants[v[1]]; break end
    end
  end
  local also = profession and Companion(profession, by)
  local with = WithCompanion(house, plan, also)
  local route = Effective(with or plan)
  -- the recipe of each stretch that costs this character least, what it has counted (Tailor.lua):
  -- from the skill the window plans from, as Fill below has it
  if route and ns.UseWhatIHave then
    local c = Char()
    route = ns.UseWhatIHave(route, c.from[route.profession] or c.skills[route.skill_line] or route.start)
  end
  return route, also, with ~= nil
end

-- the plan to show: { plan, by, names, also = companion or nil, applied = whether the plan counts it }
local function Chosen(house)
  local by, names = Professions(house)
  local s, c = ns.Settings(), Char()
  -- the player's pick from the list; else the one last shown, while the character has it;
  -- else the first the character has trained (they come first). A character without any,
  -- and no pick, gets none: nothing is shown until one is picked
  local profession
  if c.picked ~= false then                   -- false: "none yet" picked from the list
    profession = by[c.picked or ""] and c.picked
      or (by[c.profession or ""] and Rank(by, c.profession) and c.profession)
      or (Rank(by, names[1] or "") and names[1]) or nil
  end
  local variants = by[profession or ""] or {}
  if not variants[s.variant or ""] then
    s.variant = nil
    for _, v in ipairs(house.variants or {}) do
      if variants[v[1]] then s.variant = v[1]; break end
    end
  end
  local plan, also, applied = RouteOf(house, by, profession)
  return { plan = plan, profession = profession, by = by, names = names, also = also, applied = applied }
end

-- the profession the window shows, or would
function ns.ChosenProfession()
  local house = House()
  return house and Chosen(house).profession or nil
end

-- The profession the arrow and the shopping list serve without a panel: one the character
-- has. The window's pick when the character has it, else the one last shown, else the first
-- trained; nil for a character with none. A pick of a profession the character does not have
-- is the window's to show, not the arrow's to walk or the list's to buy for (engineering
-- unlearned, and the list at the house said to make Light Shot, 12 Oct 2026); the arrow says to
-- learn it instead (ns.UnlearnedPick below)
function ns.OwnProfession()
  local house = House()
  if not house then return nil end
  local by, names = Professions(house)
  local c = Char()
  for _, p in ipairs({ c.picked, c.profession }) do
    if type(p) == "string" and by[p] and Rank(by, p) then return p end
  end
  for _, p in ipairs(names) do                -- a primary profession before a secondary one (cooking is everyone's)
    if Rank(by, p) and not IsSecondary(by, p) then return p end
  end
  for _, p in ipairs(names) do
    if Rank(by, p) then return p end
  end
  return nil
end

-- The window's pick when it is a profession the character has not learned, else nil. The arrow
-- then leads to learning it (ns.LearnFirst, Craft.lua) and the shopping list has nothing, and the
-- window says the same in one line: never a craft step or a list for a profession the
-- character cannot craft in. Only once the client's skill list can be read: at the first moments
-- of a login it is empty, and an empty list says nothing (SkillsReadable)
function ns.UnlearnedPick()
  local c = Char()
  if type(c.picked) ~= "string" then return nil end
  local house = House()
  if not house then return nil end
  local by = Professions(house)
  if not by[c.picked] or Rank(by, c.picked) or not ns.inv.SkillsReadable() then return nil end
  return c.picked
end

-- The route of a profession as the window shows it, or would: the variant picked (the first
-- the profession has when it lacks that one) with the companion counted. For the Make button
-- on the game's profession panel, which follows the panel's profession, not the window's.
function ns.RouteFor(profession)
  local house = House()
  if not (house and profession) then return nil end
  return (RouteOf(house, (Professions(house)), profession))
end

-- "Fishing only" (the site's cooking route that needs no auction house: the fish you catch, a
-- vendor's goods and recipes), picked under the window's Goal or in Interface > AddOns
-- (/fwcs fishing). The choice is the character's (Char().fishing), kept while another
-- profession is looked at; only a house with the route (Inventory.lua) can have it.
ns.FISHING_ABOUT = "cooking from the fish you catch, a vendor's goods and a vendor's recipes, nothing from the auction house."
function ns.FishingAvailable()
  local house = House()
  return house ~= nil and house.fish ~= nil
end
function ns.FishingOn() return Char().fishing == true and ns.FishingAvailable() end
function ns.FishingCommand(arg, quiet)
  local on
  if arg == "on" then on = true elseif arg == "off" then on = false else on = not ns.FishingOn() end
  local there = ns.FishingAvailable()
  if on and not there then
    on = false
    if not quiet and ns.Print then ns.Print("there is no fishing route for this character's auction house yet (it needs the helper, and a site that has it)") end
  elseif not quiet and ns.Print then
    ns.Print(on and ("Fishing only: " .. ns.FISHING_ABOUT .. " Choose it for cooking in the /fwc window (under Goal), or /fwcs fishing off.")
      or "cooking is planned as before (/fwcs fishing on for Fishing only)")
  end
  Char().fishing = on or nil
  Repoint()
end

-- ================================================================ the goal, the counts, the next step
-- The modes, as the Goal buttons name them and their tooltip says them
local MODES = {
  { "profit", "Profit", "What you make is sold at the auction house, and the route is the cheapest once it is.",
    "What you make is sold at the auction house." },
  { "skill", "Skill-up", "Nothing is listed: what you make goes to a vendor, and the route is the cheapest per skill point net of that "
    .. "(a dearer craft that a vendor pays well for can beat a cheaper one).", "What you make goes to a vendor: the cheapest per skill point." },
  { "fishing", "Fishing only", ns.FISHING_ABOUT, "The fish you catch and a vendor's goods; nothing from the auction house." },
}

-- the Goal buttons: which the document has, which is on, and its one line
local function DrawGoal(house, plan)
  local fishing = plan.kind == "fishing"       -- the route is the fishing one
  local variant = Variant(house, plan.variant) or { focus = "profit" }
  local active = fishing and "fishing" or variant.focus
  local offered = {}
  for _, v in ipairs(house.variants or {}) do offered[v[4] or "profit"] = true end
  local canFish = house.fish and ns.ChosenProfession() == house.fish.profession
  local any = house.focus or fishing                   -- a document from before: profit alone, and no choice to show
  for _, m in ipairs(MODES) do
    local b = win.goals[m[1]]
    local there = any and (m[1] == "fishing" and canFish or m[1] ~= "fishing" and (offered[m[1]] or m[1] == "profit"))
    if there then b:Show() else b:Hide() end
    S.SetOn(b, m[1] == active)
    if m[1] == active then win.goalNote:SetText(m[4]) end
  end
  if not (MODES[1][1] == active or MODES[2][1] == active or active == "fishing") then
    win.goalNote:SetText(string.format("%s: the site's own route.", tostring(active)))
  end
  if any then win.goalLabel:Show(); win.goalNote:Show() else win.goalLabel:Hide(); win.goalNote:Hide() end
  win.goalNote:ClearAllPoints()
  win.goalNote:SetPoint("TOPLEFT", canFish and any and win.goals.fishing or win.goals.profit, "BOTTOMLEFT", 0, -6)
  win.also:ClearAllPoints()
  if any then win.also:SetPoint("TOPLEFT", win.goalNote, "BOTTOMLEFT", 0, -12)
  else win.also:SetPoint("TOPLEFT", win.others, "BOTTOMLEFT", 0, -16) end
end

-- a choice under Goal: the focus with the same recipes, or Fishing only on cooking with the route
local function PickGoal(to)
  local house = House()
  local s = ns.Settings()
  local at = house and Variant(house, s.variant)
  if not at then return end
  local fishing = house.fish and ns.ChosenProfession() == house.fish.profession
  local c = Char()
  if to == "fishing" then
    if not fishing then return end
    c.fishing = true
  else
    if fishing then c.fishing = nil end
    s.variant = VariantFor(house, at.recipes, to) or s.variant
  end
  Repoint()
end

-- the bags, the bank, the mail and the auctions: counted, and when (the orange notices before 1.9.0)
local function DrawCounts(c)
  local function set(line, text, title, tip, todo)
    line.text:SetText(todo and S.Paint(text, "goldLight") or text)
    line.title, line.tip = title, tip
  end
  set(win.counts[1], "Bags: counted", "Bags", "Bags are counted as they are.")
  if c.bankSeen then
    set(win.counts[2], "Bank: counted " .. Age(c.bankSeen), "Bank", string.format("Counted as it was when last open, %s. Open it again to count it afresh.", Age(c.bankSeen)))
  else
    set(win.counts[2], "Bank: open it once", "Your bank is not counted yet", "Open it once, and what is in it is taken off the list from then on.", true)
  end
  if c.mailSeen then
    set(win.counts[3], "Mail: counted " .. Age(c.mailSeen), "Mail", string.format("Counted as it was when a mailbox was last open, %s.", Age(c.mailSeen)))
  else
    set(win.counts[3], "Mail: open a mailbox once", "Your mail is not counted yet", "Open a mailbox once, and the items in it are counted from then on.", true)
  end
  if c.ahSeen then
    set(win.counts[4], "Auctions: counted " .. Age(c.ahSeen), "Auctions", string.format("Counted as they were when the auction house was last open, %s.", Age(c.ahSeen)))
  else
    set(win.counts[4], "Auctions: open the AH once", "Your auctions are not counted yet", "Open the auction house once, and what you have up is counted from then on.", true)
  end
  win.alts:SetChecked(ns.Settings().alts ~= false)
end

-- what the window's route asks for next, as the Make button would say it with the profession
-- window closed (Craft.lua's Standing); a profession picked and not learned: learning it
local function NextVerdict(chosen)
  local p = chosen.profession
  if ns.UnlearnedPick and ns.UnlearnedPick() == p then return ns.LearnFirst and ns.LearnFirst(p) or nil end
  if not Rank(chosen.by, p) then return nil end
  local standing = ns.craft and ns.craft.Standing
  if not standing then return nil end
  local ok, v = pcall(standing, p)
  return ok and type(v) == "table" and not v.idle and v or nil
end

-- the next step's card: the verdict's words, its first line of detail, the item it is about
local function DrawCard(chosen, mine, from)
  local card = win.card
  local v = NextVerdict(chosen)
  card.verdict = v
  local item
  if v and type(v.shopping) == "table" and type(v.shopping[1]) == "table" then item = v.shopping[1].item end
  local first = mine.steps[1]
  if not item and first and first.step.makes then item = first.step.makes[1] end
  if item then card.icon:SetItem(item) else card.icon:SetMark() end
  if v then
    card.text:SetText(v.text or "")
    local detail = v.note or (v.tip and v.tip[2]) or (v.tip and v.tip[1]) or ""
    card.detail:SetText((tostring(detail):gsub("\n", " ")))
  elseif from >= chosen.plan.target then
    card.text:SetText("You are at the route's end")
    card.detail:SetText("Nothing left to do on this route.")
  elseif first then
    card.text:SetText(string.format("Make %d %s", first.crafts, RecipeName(first.step)))
    card.detail:SetText(string.format("Skill %d to %d.", first.from, first.to))
  else
    card.text:SetText("Nothing between those two skills")
    card.detail:SetText("Move an end of the skill bar.")
  end
  local go = v ~= nil and (v.place ~= nil or v.show or v.spell ~= nil or (v.text or ""):match("^Needs ") ~= nil)
  S.Enable(card.way, go and true or false)
end

-- a tile's words: its heading, the figure, a short line under it, and the whole in its tooltip
local function SetTile(key, label, value, note, title, tip)
  local t = win.tiles[key]
  t.label:SetText(label:upper())
  t.value:SetText(value)
  t.note:SetText(note or "")
  t.title, t.tip = title, tip
end

local function Fill(house, chosen)
  local c, plan = Char(), chosen.plan
  c.profession = chosen.profession            -- once shown, it stays the one shown
  local name = house.items or {}
  local function N(item) return (ItemName(item, name[item] or ns.ToolName(item))) end
  local rank = c.skills[plan.skill_line]
  local from = c.from[plan.profession] or rank or plan.start
  from = math.max(plan.start, math.min(from, plan.target))
  local upto = RANGE and c.upto[plan.profession] or plan.target
  upto = math.max(from, math.min(upto, plan.target))
  local have = ns.OwnTools(Have())            -- a tool counted as this character has it, bank and all
  -- the gold: how far it reaches, and the route cut there when asked
  local wanted = upto
  local budget, bags, reach
  if RANGE then
    budget, bags = Budget()
    reach = Reach(plan, from, have, upto, budget)
    if c.budget.on and reach < upto then upto = reach end
    win.gold:SetText(PlainMoney(budget))
    win.cap:SetChecked(c.budget.on or false)
    win.goldLine:SetText(string.format("Gold %s, %s: %s", bags and "in your bags" or "as typed", Money(budget),
      reach >= wanted and "enough for all of this."
      or c.budget.on and string.format("as far as skill %d, where the list stops. Untick the box to see the rest.", reach)
      or string.format("as far as skill %d of the %d.", reach, wanted)))
  end
  if RANGE then SetSliders(plan, from, upto, rank) end
  local all, mine = ns.Tailor(plan, from, {}, upto), ns.Tailor(plan, from, have, upto)

  local also = chosen.also and chosen.applied and (" with " .. Title(chosen.also)) or ""
  win.also:SetText("Also: " .. (chosen.also and Title(chosen.also) or "none"))
  local fishing = plan.kind == "fishing"       -- the route is the fishing one: its costs are fish to catch (a count), not copper
  DrawGoal(house, plan)
  DrawCounts(c)
  win.sub:SetText(string.format("%s (%s), site prices scanned %s", house.realm or "?", house.faction or "?", Age(house.scanned_at)))
  local whose = c.from[plan.profession] and "from the skill you gave (/fwc from auto undoes it)"
    or rank and "from your skill" or "a profession you do not have: the whole route"
  local ends = upto < plan.target and string.format(" (of %d)", plan.target) or ""
  if fishing then
    win.summary:SetText(string.format("%s, Fishing only, %d to %d%s, %s. %d crafts.", Title(plan.profession), from, upto, ends, whose, mine.crafts))
  else
    win.summary:SetText(string.format("%s%s %d to %d%s, %s. %d crafts.", Title(plan.profession), also, from, upto, ends, whose, mine.crafts))
  end
  -- the tiles: what the route buys (or catches), what it sells back, the two together, the gold
  if fishing then              -- fish are a count: the gold is for the vendor's goods and recipes alone, and nothing is sold
    SetTile("buy", "To catch", mine.fish .. " fish", string.format("you save %d", all.fish - mine.fish), "To catch",
      string.format("To catch: %d fish  (%d with nothing in hand; what you have saves %d)", mine.fish, all.fish, all.fish - mine.fish))
    SetTile("sold", "From vendors", Money(mine.spent), "goods and recipes", "To buy from vendors",
      "To buy from vendors (goods and recipes): " .. (Money(mine.spent):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")))
    SetTile("net", "Sells back", "-", "nothing is sold", "Sells back", "The fishing route sells nothing: what you cook is yours.")
  else
    SetTile("buy", "To buy", Money(mine.spent), "you save " .. Money(all.spent - mine.spent), "To buy",
      string.format("To buy: %s  (%s with nothing in hand; what you have saves %s)", Money(mine.spent), Money(all.spent), Money(all.spent - mine.spent)))
    SetTile("sold", "Sells back", "|cff" .. S.HEX.green .. (Money(mine.sold):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) .. "|r", "what is left to sell",
      "Left to sell", "Left to sell: " .. Money(mine.sold) .. ", at the route's prices, after the house's cut.")
    local net = mine.spent - mine.sold
    SetTile("net", net >= 0 and "Net cost" or "Net gain", Money(math.abs(net)), "bought less sold", "Net",
      "Net: " .. Money(mine.sold - mine.spent) .. ". What is bought, less what selling the rest brings.")
  end
  if RANGE then
    SetTile("bags", bags and "In your bags" or "Gold as typed", Money(budget),
      reach >= wanted and "|cff" .. S.HEX.green .. "enough|r" or string.format("to skill %d", reach), "Gold", win.goldLine:GetText())
  else
    SetTile("bags", "In your bags", Money(GetMoney and GetMoney() or 0), "", "Gold", nil)
  end
  last = { house = house, plan = plan, mine = mine, all = all, from = from, upto = upto, capped = upto < wanted }

  -- what needs knowing before the numbers are right
  local notices = {}
  local lead = function(text) return "|cff" .. S.HEX.goldLight .. text .. "|r" end
  if fishing then
    table.insert(notices, lead("Fishing only:") .. " " .. ns.CATCH_NOTE .. " It plans your cooking, not your Fishing skill, and no arrow leads to a fishing spot.")
  end
  if chosen.also and not chosen.applied and not fishing then
    table.insert(notices, string.format("%s it changes nothing in this route, so the plain one is shown.", lead("Also " .. Title(chosen.also) .. ":")))
  end
  local learn = ns.UnlearnedPick() == plan.profession and ns.LearnFirst and ns.LearnFirst(plan.profession)
  if learn then                                            -- the arrow's words, in one line: learn it first (Craft.lua)
    table.insert(notices, learn.line)
  elseif not rank and not c.from[plan.profession] then
    local any = false
    for _, r in pairs(c.skills) do if r then any = true end end
    table.insert(notices, any
      and string.format("%s the whole route is shown, from skill %d. Your own professions are on the left.", lead("You do not have " .. Title(plan.profession) .. ":"), from)
      or string.format("%s The whole of %s is shown, from skill %d, as it "
        .. "would be after the trainer. Other professions, on the left, shows another; /fwc from <skill> plans from a skill you give.",
        lead("This character has no profession the routes cover."), Title(plan.profession), from))
  end
  for _, cp in ipairs(plan.camp or {}) do                  -- [item, skill first needed at, name]: made once, placed at the camp
    if cp[2] <= upto and type(cp[4]) ~= "string" then      -- a document from before 1.8.11: the walk does not list it (the tools below do)
      table.insert(notices, string.format("%s the route makes %s once, from skill %d, and places it; the recipes that need it "
        .. "are made beside it. Its reagents are on the list.", lead("At your camp:"), N(cp[1]), cp[2]))
    end
  end
  -- a tool a step needs that the character lacks (an enchanter's rod): got first, its reagents on
  -- the list; a camp object likewise, placed at the camp (Tailor.lua)
  for _, t in ipairs(mine.tools or {}) do
    if t.camp then
      table.insert(notices, string.format("%s the route needs %s placed at your camp from skill %d, and you have none: %s. "
        .. "The recipes that need it are made beside it.", lead("At your camp:"), N(t.item), t.at,
        t.made and "it is made on the way, and what it takes is on the list" or "one is on the list, to buy"))
    else
      table.insert(notices, string.format("%s the route needs %s from skill %d and you do not have one: %s.",
        lead("A tool:"), N(t.item), t.at, t.made and "it is made on the way, and what it takes is on the list" or "it is on the list"))
    end
  end
  win.foot:SetText(HelperNote() or "Hover an item to see which of your characters has it.")
  SetNotice(table.concat(notices, "\n"))

  -- ---------------------------------------------------------------- the route
  lines = tabs.route
  if from >= plan.target then Line("You are at the route's end: nothing left to do.")
  elseif from >= upto then Line("Nothing between those two skills: move an end of the skill bar.") end
  if #mine.steps > 0 then Head("The route", "", "", "Crafts", "Skill") end
  for _, s in ipairs(mine.steps) do
    local why = s.step.instead and ("instead of " .. s.step.instead)
      or s.step.over and (ns.UsingText(s.step, N, true) .. ", instead of " .. s.step.over) or nil
    Line(RecipeName(s.step), "", "", s.crafts, s.from .. " - " .. s.to, s.step.makes and s.step.makes[1], why)
  end
  for _, b in ipairs(mine.blocked or {}) do                 -- nothing fits at the character's level (ns.Effective)
    Line(string.format("|cffff6060no recipe at your level for skill %d - %d: %s asks for level %s|r", b.from, b.to, RecipeName(b.step), tostring(b.step.asks or "?")))
  end
  for _, gap in ipairs(plan.gaps or {}) do
    if gap[2] > from and gap[1] < upto then Line(string.format("|cffff6060no recipe with a price for skill %d - %d|r", math.max(from, gap[1]), gap[2])) end
  end
  local keys = Sorted(mine.make, function(item) return mine.make[item] end)
  if #keys > 0 then Head("Make on the way", "", "", "Units") end
  for _, item in ipairs(keys) do
    local how, cv = mine.how[item], ns.Conversion(plan, item)        -- an enchanter's essence from the other kind: said so
    local as = how and not how[3] and cv and string.format("%s from %s", cv[3] > cv[2] and "split" or "combined", N(cv[1])) or nil
    Line(N(item), "", "", mine.make[item], "", item, as)
  end
  -- the fishing route's notes, once, here and not on every step: the era of the catch data and
  -- the fishing skill's note; the rank notes (the Artisan quest) are in the rank-up verdict's tooltip
  if fishing then
    local any = false
    for _, n in ipairs(plan.notes or {}) do
      if n[3] ~= "rank" and (n[1] <= 1 or n[1] >= from) then      -- a rank's note is the rank-up verdict's (its tooltip), not the window's
        if not any then Head("About this route"); any = true end
        Line("|cffc7c7cf" .. n[2] .. "|r")
      end
    end
  end

  -- ---------------------------------------------------------------- the shopping
  -- what to buy: everything the route would buy from here, and how much of it is still needed
  lines = tabs.shopping
  local price = setmetatable({}, { __index = function(_, item) return ns.BuyRow(plan, item) end })   -- a tool's reagents too
  local function cost(item, units) return price[item] and units * price[item][1] or nil end
  keys = Sorted(all.buy, function(item) return cost(item, mine.buy[item] or 0) or 0 end)
  for item in pairs(mine.buy) do if not all.buy[item] then table.insert(keys, item) end end
  local toBuy = 0
  if #keys > 0 or #mine.learn > 0 then Head("Shopping list", "Need", "Have", "Buy", "Cost") end
  for _, item in ipairs(keys) do
    local buy = mine.buy[item] or 0
    local catch = price[item] and price[item][2] == "catch"           -- a fish to catch: no price, the zones in the row's tooltip
    local where = (price[item] and price[item][2] == "vendor") and "vendor" or catch and "catch" or "auction house"
    if buy > 0 then toBuy = toBuy + 1 end
    Line(buy == 0 and ("|cff808080" .. N(item) .. "|r") or N(item), all.buy[item] or 0, have[item] or 0, buy > 0 and buy or "|cff40ff40-|r",
      buy > 0 and not catch and Money(cost(item, buy)) or "", item, buy == 0 and "you have enough" or where)
  end
  for _, learn in ipairs(mine.learn) do
    if not learn.owned then toBuy = toBuy + 1 end
    Line(N(learn.item), 1, learn.owned and 1 or 0, learn.owned and "|cff40ff40-|r" or 1,
      learn.owned and "" or Money(learn.cost), learn.item, learn.owned and "recipe: you have it" or "recipe")
  end
  if mine.unpriced > 0 then Line("|cff808080? = nothing listed when the prices were scanned; not in the totals|r") end
  -- what is taken from the bags and the bank
  keys = Sorted(mine.used, function(item) return mine.used[item] end)
  if #keys > 0 then Head("From what you have", "", "Have", "Used") end
  for _, item in ipairs(keys) do Line(N(item), "", have[item] or 0, mine.used[item], "", item, "yours, used on the way") end
  if #tabs.shopping == 0 then Line("Nothing to buy: what you have covers this part of the route.") end

  -- ---------------------------------------------------------------- what is left to sell
  lines = tabs.sell
  local worth = plan.sell or {}
  local melt = {}
  for _, item in ipairs(plan.disenchant or {}) do melt[item] = true end
  keys = fishing and {} or Sorted(mine.sell, function(item) return (worth[item] or 0) * mine.sell[item] end)      -- the fishing route sells nothing
  if #keys > 0 then Head("Left to sell", "", "Units", "Each", "Total") end
  for _, item in ipairs(keys) do
    Line(N(item), "", mine.sell[item], worth[item] and Money(worth[item]) or "|cff808080-|r", worth[item] and Money(worth[item] * mine.sell[item]) or "",
      item, melt[item] and "disenchant" or "auction house")
  end
  if fishing then Line("The fishing route sells nothing: what you cook is yours.")
  elseif #keys == 0 then Line("Nothing left to sell on this part of the route.") end

  -- the tabs' names, with how much each holds
  win.tabs[1]:SetText("The route" .. DOT .. mine.crafts .. " crafts")
  win.tabs[2]:SetText("Shopping" .. DOT .. toBuy .. (toBuy == 1 and " item" or " items"))
  win.tabs[3]:SetText("To sell" .. DOT .. #keys .. (#keys == 1 and " item" or " items"))
  DrawCard(chosen, mine, from)
end

-- The Auctionator import string of what is to buy on the auction house (vendor items left
-- out), with quantities, as the site's "Copy import" gives it: what is left after what the
-- character has, or with `whole` everything, as if from nothing. "" when there is nothing.
-- One list a line: name^term^term; a term is "Exact Name" and 13 ';'-separated fields, the
-- last the quantity (Auctionator.Shopping.Lists.BatchImportFromString). Auctionator matches
-- the names against the client's own, so they are the client's, in its language.
-- Also returned: what the list comes to, { items, units, recipes, cost, unpriced, english },
-- the cost at the route's average prices, `unpriced` the items without one, `english` the
-- names a client in another language has not handed over yet (0 on an English client).
function ns.AuctionatorImport(whole)
  local sum = { items = 0, units = 0, recipes = 0, cost = 0, unpriced = 0, english = 0 }
  if not last then return "", sum end
  local plan, out, english = last.plan, whole and last.all or last.mine, last.house.items or {}
  local price, terms, name, foreign = setmetatable({}, { __index = function(_, item) return ns.BuyRow(plan, item) end }), {}, {}, Foreign()
  local function term(item, n)
    local shown, own = ItemName(item, english[item])
    if foreign and not own then sum.english = sum.english + 1 end
    table.insert(terms, string.format('"%s"%s%d', shown, string.rep(";", 13), n))
  end
  local keys = {}
  for item, n in pairs(out.buy) do
    if n > 0 and not (price[item] and (price[item][2] == "vendor" or price[item][2] == "catch")) then table.insert(keys, item); name[item] = (ItemName(item, english[item])) end
  end
  table.sort(keys, function(a, b) return name[a] < name[b] end)
  for _, item in ipairs(keys) do
    local n = out.buy[item]
    term(item, n)
    sum.items, sum.units = sum.items + 1, sum.units + n
    if price[item] then sum.cost = sum.cost + n * price[item][1] else sum.unpriced = sum.unpriced + 1 end
  end
  for _, learn in ipairs(out.learn) do
    if not learn.owned and plan.kind ~= "fishing" then          -- the fishing route's recipes are a vendor's: not for the auction house
      term(learn.item, 1)
      sum.items, sum.units, sum.recipes = sum.items + 1, sum.units + 1, sum.recipes + 1
      if learn.cost then sum.cost = sum.cost + learn.cost else sum.unpriced = sum.unpriced + 1 end
    end
  end
  if #terms == 0 then return "", sum end
  return string.format("FWC %s %d-%d%s", Title(plan.profession), last.from, last.upto, whole and " all" or "")
    .. "^" .. table.concat(terms, "^"), sum
end

-- the rows of the tab shown, one under another
local function DrawRows()
  local shown = tabs[win.tab] or {}
  local y = 0
  for i, line in ipairs(shown) do
    local row = Row(i)
    row:Show()
    y = y + Lay(row, line, y)
  end
  for i = #shown + 1, #win.rows do win.rows[i]:Hide() end
  win.body:SetHeight(math.max(10, y))
  for _, b in ipairs(win.tabs) do S.SetOn(b, b.key == win.tab) end
  local most = math.max(0, win.body:GetHeight() - win.scroll:GetHeight())
  if win.scroll:GetVerticalScroll() > most then win.scroll:SetVerticalScroll(most) end
end

-- the left panel's parts that belong to a route, shown with one
local function ShowRouteParts(on)
  for _, f in ipairs({ win.goalLabel, win.goals.profit, win.goals.skill, win.goals.fishing, win.goalNote, win.also,
                       win.countLabel, win.counts[1], win.counts[2], win.counts[3], win.counts[4], win.alts, win.alts.label, win.auctionator }) do
    if on then f:Show() else f:Hide() end
  end
end

Refresh = function()
  if not win or not win:IsShown() then return end
  CountBags()
  NoteSkills()
  win.arrowBox:SetChecked(ns.Settings().arrow ~= false)              -- as /fwcs arrow may have set it meanwhile
  local house = House()
  local chosen = house and Chosen(house)
  local plan = chosen and chosen.plan
  ShowRange(plan ~= nil)
  DrawProfessions(chosen)
  local why = not chosen and EmptyState() or nil          -- the empty window's cause (only worked out when it is empty)
  local guide = why or (not plan and NoProfession(house)) or nil
  -- the helper's page: the guide's button where the step is the helper, else in the title bar while none has written
  win.gethelper:ClearAllPoints()
  if guide and guide.action == "helper" then
    win.gethelper:SetPoint("TOPLEFT", win.guide.actions, "TOPLEFT", 0, 0)
    win.gethelper:Show()
  elseif not FWCS_PLANS_WRITTEN and not (why and why.letter == "A") then
    win.gethelper:SetPoint("RIGHT", win.arrowBox.label, "LEFT", -10, 0)
    win.gethelper:Show()
  else
    win.gethelper:Hide()
  end
  local combat = InCombatLockdown and InCombatLockdown()          -- a secure button is left as it is in a fight
  if win.reload and not combat then
    reloadSwitchesOn = why ~= nil and why.letter == "A" and why.switch == true      -- what the button's PreClick reads
    win.reload:SetText(reloadSwitchesOn and "Switch on and reload" or "Reload now")
    win.reload:SetWidth(reloadSwitchesOn and 170 or 120)
    if why and why.reload then win.reload:Show() else win.reload:Hide() end
  end
  tabs = { route = {}, shopping = {}, sell = {} }
  lines = tabs.route
  win.tab = win.tab or ns.Settings().winTab or "route"
  if not tabs[win.tab] then win.tab = "route" end
  if guide then
    last = nil
    win.route:Hide()
    win.guide:Show()
    ShowRouteParts(false)
    win.also:SetText("-")
    win.sub:SetText(house and string.format("%s (%s), site prices scanned %s", house.realm or "?", house.faction or "?", Age(house.scanned_at)) or "")
    DrawGuide(guide)
    win.foot:SetText(not (why and why.letter == "A") and HelperNote() or "")
    if why and debugged ~= why.debug and ns.Debug and ns.Debug("empty window: " .. why.debug) then      -- `/fwcs debug`: which of the empty window's causes, once a change
      debugged = why.debug                              -- remembered only when it was said (debug switched on later says it at the next draw)
    end
  else
    win.guide:Hide()
    win.route:Show()
    ShowRouteParts(true)
    Fill(house, chosen)
  end
  if picker and picker:IsShown() then DrawPicker() end
  DrawRows()
end

local pending = false
local function RefreshSoon()
  if pending then return end
  pending = true
  C_Timer.After(REFRESH_DELAY, function()
    pending = false
    -- the bags slot by slot only for the window shown (its Refresh counts them too, and so does
    -- the logout): every bag change, loot in a fight included, read them all before (9 Nov 2026)
    if win and win:IsShown() then CountBags() end
    CountBank()
    CountMail()
    Refresh()
  end)
end

-- A button per profession the routes cover: the character's own (and the one picked, if not its
-- own) down the left panel, with the skill, the cap and a bar; the rest in the Other professions
-- menu, grey. The one shown is framed in gold. Made the first time a house's routes are seen.
local function ProfessionButton(name)
  local b = win.profs[name]
  if b then return b end
  b = S.Button(win.left, LEFT - 20, 34, "", "ForeverWowCraftProfession" .. Title(name):gsub(" ", ""))
  b.label:SetFontObject("GameFontHighlight")
  b.skill = S.Text(b, "GameFontHighlightSmall", "muted")
  b.skill:SetPoint("TOPRIGHT", -8, -6)
  b.bar = S.Bar(b, LEFT - 20 - 16, 4)
  b.bar:SetPoint("BOTTOMLEFT", 8, 7)
  b:SetScript("OnClick", function()
    Char().picked = name
    win.othersMenu:Hide()
    win.scroll:SetVerticalScroll(0)
    Repoint()
  end)
  b:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
    GameTooltip:AddLine(Title(name))
    GameTooltip:AddLine(self.rank and string.format("Your skill: %d.", self.rank)
      or "Not yours: the whole route is shown, from the trainer on.", 1, 1, 1, true)
    GameTooltip:Show()
  end)
  b:SetScript("OnLeave", GameTooltip_Hide)
  win.profs[name] = b
  return b
end

DrawProfessions = function(chosen)
  local names = {}
  for name in pairs(chosen and chosen.by or {}) do table.insert(names, name) end
  table.sort(names)
  local above, others = win.profLabel, 0
  local c = Char()
  for _, name in ipairs(names) do
    local b = ProfessionButton(name)
    local lit, rank = chosen.profession == name, Rank(chosen.by, name)
    b.rank = rank
    b:SetText(rank and Title(name) or ("|cff808080" .. Title(name) .. "|r"))
    S.SetOn(b, lit)
    b:ClearAllPoints()
    b.label:ClearAllPoints()
    if rank or lit then                                    -- down the left panel
      b:SetParent(win.left)
      b:SetSize(LEFT - 20, 34)
      b.label:SetPoint("TOPLEFT", 8, -5)
      local _, p = next(chosen.by[name])
      local cap = rank and ((c.caps or {})[p.skill_line] or p.target) or nil
      b.skill:SetText(rank and string.format("%d / %d", rank, cap) or "not yours")
      b.skill:Show()
      b.bar:SetValue(rank and cap and cap > 0 and rank / cap or 0)
      b.bar:Show()
      b:SetPoint("TOPLEFT", above, "BOTTOMLEFT", 0, above == win.profLabel and -8 or -4)
      above = b
    else                                                   -- in the menu of the others
      b:SetParent(win.othersMenu)
      b:SetSize(LEFT - 36, 22)
      b.label:SetPoint("LEFT", 8, 0)
      b.skill:Hide()
      b.bar:Hide()
      b:SetPoint("TOPLEFT", 8, -8 - others * 24)
      others = others + 1
    end
    b:SetFrameStrata((rank or lit) and "HIGH" or "DIALOG")
    b:Show()
  end
  for name, b in pairs(win.profs) do
    if not (chosen and chosen.by[name]) then b:Hide() end
  end
  win.others:ClearAllPoints()
  win.others:SetPoint("TOPLEFT", above, "BOTTOMLEFT", 0, -8)
  win.othersMenu:SetHeight(16 + others * 24)
  S.Enable(win.others, others > 0)
  if chosen and #names > 0 then win.profLabel:Show(); win.others:Show() else win.profLabel:Hide(); win.others:Hide(); win.othersMenu:Hide() end
  if others == 0 then win.othersMenu:Hide() end
end

-- The list beside the Also button: the second profession to count ("also have": one or
-- none), each with the character's skill in it; a companion that changes nothing in this
-- route says so. Drawn again at every refresh.
local PICK_ROW = 20
DrawPicker = function()
  local house = House()
  local chosen = house and Chosen(house)
  if not chosen or not chosen.profession then picker:Hide() return end
  local c, by, mine, rows = Char(), chosen.by, chosen.profession, {}
  local function label(name)
    local rank = Rank(by, name)
    return Title(name) .. (rank and string.format(" |cff40ff40(%d)|r", rank) or " |cff808080(not yours)|r")
  end
  table.insert(rows, { text = "|cff" .. S.HEX.gold .. "Also have|r  |cff808080(counts a second profession)|r" })
  table.insert(rows, { text = (chosen.also == nil and "|cff40ff40(x)|r " or "( ) ") .. "None",
    click = function() c.also[mine] = false; Repoint() end })
  for _, name in ipairs(chosen.names) do
    if name ~= mine and not IsSecondary(by, name) then
      local on = chosen.also == name
      local changes = WithCompanion(house, by[mine][ns.Settings().variant or ""], name) ~= nil
      table.insert(rows, { text = (on and "|cff40ff40(x)|r " or "( ) ") .. label(name) .. (changes and "" or "  |cff808080changes nothing|r"),
        click = function() c.also[mine] = name; Repoint() end })
    end
  end
  for i, row in ipairs(rows) do
    local b = picker.rows[i]
    if not b then
      b = CreateFrame("Button", nil, picker)
      b:SetSize(340, PICK_ROW)
      b:SetPoint("TOPLEFT", 10, -8 - (i - 1) * PICK_ROW)
      b.text = S.Text(b, "GameFontHighlightSmall")
      b.text:SetPoint("LEFT", 4, 0)
      b:SetHighlightTexture(S.WHITE, "ADD")
      local h = b:GetHighlightTexture()
      if type(h) == "table" then h:SetVertexColor(1, 1, 1, 0.08) end
      b:SetScript("OnClick", function(self) if self.click then self.click() end end)
      picker.rows[i] = b
    end
    b.text:SetText(row.text)
    b.click = row.click
    b:Show()
  end
  for i = #rows + 1, #picker.rows do picker.rows[i]:Hide() end
  picker:SetHeight(#rows * PICK_ROW + 16)
end

local function TogglePicker()
  if not picker then
    picker = CreateFrame("Frame", "ForeverWowCraftPicker", win, "BackdropTemplate")
    picker:SetSize(360, 100)
    picker:SetPoint("TOPLEFT", win.also, "TOPRIGHT", 6, 0)
    picker:SetFrameStrata("DIALOG")
    picker:EnableMouse(true)
    S.Backdrop(picker, "navy", "goldDeep", 0.98)
    picker.rows = {}
    win:HookScript("OnHide", function() picker:Hide() end)
    picker:Hide()
  end
  if picker:IsShown() then picker:Hide() else DrawPicker(); picker:Show() end
end

local function Wire()
  win:HookScript("OnHide", function() win.othersMenu:Hide() end)
  -- the tab shown: the route, the shopping or what is left to sell (kept for the account)
  win.SetTab = function(key)
    win.tab = key
    ns.Settings().winTab = key ~= "route" and key or nil
    win.scroll:SetVerticalScroll(0)
    DrawRows()
  end
  win.also:SetScript("OnClick", function()
    if last then TogglePicker() end
  end)
  Tip(win.also, "A second profession counted", "The site's \"also have\": the route may make a reagent with it instead of buying. Your other "
    .. "profession by itself, or the one you pick from the list.", "ANCHOR_RIGHT")
  if RANGE then
    win.reset:SetScript("OnClick", function()        -- from the character's own skill to the route's end
      if not last then return end
      local c = Char()
      c.from[last.plan.profession], c.upto[last.plan.profession] = nil, nil
      Refresh()
    end)
    Tip(win.reset, "Reset the skill range", "From your own skill in the profession to the route's end.")
    Tip(win.gold, "Gold to spend", "The gold in your bags, or an amount you type (12g 40s, or 12 for 12 gold) and Enter. The line under it says "
      .. "how far up the route it goes, at the route's prices for what is still to buy. Empty the box to go by your bags again.")
    Tip(win.cap, "Only as far as this gold goes", "Ticked, the list and the Auctionator import stop at the skill the gold reaches: what to buy now. "
      .. "Selling what you make on the way gets some of it back, so you will get a little further than that.")
  end
  -- the goal: a button a mode, the one in use gold; each says all the modes in its tooltip
  for _, m in ipairs(MODES) do
    local b = win.goals[m[1]]
    b:SetScript("OnClick", function() PickGoal(m[1]) end)
    b:SetScript("OnEnter", function(self)
      GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
      GameTooltip:AddLine("Goal")
      for _, mode in ipairs(MODES) do
        if win.goals[mode[1]]:IsShown() then
          local on = win.goals[mode[1]].on
          GameTooltip:AddLine((on and "|cff40ff40> " .. mode[2] .. "|r" or "   " .. mode[2]) .. ": " .. mode[3], 1, 1, 1, true)
        end
      end
      GameTooltip:Show()
    end)
    b:SetScript("OnLeave", GameTooltip_Hide)
  end
  win.alts:SetScript("OnClick", function()
    ns.Settings().alts = ns.Settings().alts == false        -- counted unless switched off (the shipped default, 7 Nov 2026)
    Refresh()
  end)
  Tip(win.alts, "Count your other characters", "Also take from the bags and banks of this account's other characters of the same auction house, "
    .. "as they were when each was last played with this addon. Getting the items to this character is yours to do.", "ANCHOR_RIGHT")
  if RANGE then
    -- an end of the slider moved: the part of the route from here to there. The left end at
    -- the character's own skill, and the right at the route's end, are the plain route again
    -- (nothing kept).
    win.range.OnChanged = function(from, upto)
      if not last then return end
      local c, plan = Char(), last.plan
      local own = math.max(plan.start, math.min(c.skills[plan.skill_line] or plan.start, plan.target))
      c.from[plan.profession] = from ~= own and from or nil
      -- the right end where the gold cut the route is the gold's, not the player's: kept as it was
      if upto ~= last.upto or not last.capped then c.upto[plan.profession] = upto < plan.target and upto or nil end
      Refresh()
    end
    Tip(win.range, "A part of the route", "Drag an end, click the bar, or turn the wheel: the list, the costs and the Auctionator list are "
      .. "for the part between the two ends. The left end at your own skill and the right at the route's end is the "
      .. "whole route from where you are. The light mark is your skill.")
  end
  win.auctionator:SetScript("OnClick", function() ns.ShowAuctionator() end)
  Tip(win.auctionator, "Auctionator shopping list", "The shopping list as an Auctionator import string, to copy: what is still to buy on the auction house "
    .. "after your bags and bank, with quantities, or everything from nothing. Vendor items are left out.", "ANCHOR_RIGHT")
end

function ns.ShowAuctionator(whole)
  if not win or not last then ns.Print("no route to list: /fwc first") return end
  ShowCopyBox(whole or false)
end

function ns.ToggleWindow()
  if not win then Build(); Wire() end
  if win:IsShown() then win:Hide() else win:Show() end
end

-- whether the window is open (the minimap button's tooltip)
function ns.WindowShown() return win ~= nil and win:IsShown() end

-- ================================================================ events + the /fwc command
local watcher = CreateFrame("Frame")
for _, event in ipairs({ "PLAYER_ENTERING_WORLD", "BAG_UPDATE_DELAYED", "BANKFRAME_OPENED", "BANKFRAME_CLOSED",
                         "PLAYERBANKSLOTS_CHANGED", "MAIL_SHOW", "MAIL_CLOSED", "MAIL_INBOX_UPDATE",
                         "AUCTION_HOUSE_SHOW", "AUCTION_HOUSE_CLOSED", "OWNED_AUCTIONS_UPDATED", "AUCTION_OWNED_LIST_UPDATE",
                         "SKILL_LINES_CHANGED", "CHAT_MSG_SKILL", "PLAYER_LOGOUT" }) do
  pcall(watcher.RegisterEvent, watcher, event)      -- a client without one of them refuses it: the others still count
end
watcher:SetScript("OnEvent", function(_, event)
  if event == "PLAYER_LOGOUT" then
    CountBags()
    NoteSkills()
    return
  end
  RefreshSoon()
end)

-- for the options page: the window drawn again (a switch of its changed there), and back in the middle
function ns.RefreshWindow() if win then Refresh() end end
function ns.ResetWindowPosition()
  ns.Settings().winPos = nil
  if win then win:ClearAllPoints(); win:SetPoint("CENTER") end
end

SLASH_FOREVERWOWCRAFT1 = "/fwc"
SlashCmdList.FOREVERWOWCRAFT = function(msg)
  msg = (msg or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
  local cmd, arg = msg:match("^(%S*)%s*(.-)$")
  local house, chosen, plan = House()
  if cmd == "from" or cmd == "to" or cmd == "also" then
    NoteSkills()                            -- the default profession is the character's own
    chosen = house and Chosen(house)
    plan = chosen and chosen.plan
  end
  if (cmd == "from" or cmd == "to" or cmd == "also") and not plan then
    ns.Print(chosen and "no profession shown yet: pick one in the window, under Other professions" or EmptyState().summary)
  elseif cmd == "from" then
    local c = Char()
    c.from[plan.profession] = tonumber(arg)
    ns.Print(c.from[plan.profession] and string.format("%s is planned from skill %d. /fwc from auto goes by your own skill again.",
      Title(plan.profession), c.from[plan.profession]) or (Title(plan.profession) .. " is planned from your own skill."))
    Refresh()
  elseif cmd == "to" and RANGE then
    local c = Char()
    c.upto[plan.profession] = tonumber(arg)
    ns.Print(c.upto[plan.profession] and string.format("%s is planned up to skill %d. /fwc to auto goes to the route's end again.",
      Title(plan.profession), c.upto[plan.profession]) or (Title(plan.profession) .. " is planned to the route's end."))
    Refresh()
  elseif cmd == "also" then                 -- the second profession counted: a name, none, or auto
    local c = Char()
    local name = arg:gsub("%s+", "-")
    if arg == "auto" or arg == "" then c.also[plan.profession] = nil
    elseif arg == "none" then c.also[plan.profession] = false
    elseif chosen.by[name] and IsSecondary(chosen.by, name) then ns.Print(Title(name) .. " is a secondary profession: not counted as a second one yet") return
    elseif chosen.by[name] and name ~= plan.profession then c.also[plan.profession] = name
    else ns.Print("no such profession: " .. arg .. ". /fwc also <profession> | none | auto") return end
    Repoint()
    chosen = Chosen(house)
    ns.Print(chosen.also and string.format("%s is planned with %s%s.", Title(plan.profession), Title(chosen.also),
      chosen.applied and "" or " (which changes nothing in it)") or (Title(plan.profession) .. " is planned on its own."))
  elseif cmd == "realm" then                -- which kind of realm this is, where the game does not say (1.8.8)
    ns.Print(ns.SayRealmKind(arg))
    Refresh()
  elseif cmd == "alts" then
    ns.Settings().alts = ns.Settings().alts == false
    ns.Print(ns.Settings().alts ~= false and "your other characters' bags and banks are counted too" or "only this character's bags and bank are counted")
    Refresh()
  elseif cmd == "help" or cmd == "?" then
    ns.Print("/fwc shows what your professions still need, less what you have. /fwc from <skill> | from auto"
      .. (RANGE and " | to <skill> | to auto" or "") .. " | also <profession> | also none | also auto | alts | realm <kind>. /fwcs is the scanner.")
  else
    ns.ToggleWindow()
  end
end
