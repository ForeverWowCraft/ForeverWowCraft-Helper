-- A route, less what the character has.
--
-- ns.Tailor(plan, skill, have) walks a route of FWCS_PLANS (fwchelper/plans.py says what a plan
-- holds) from `skill` on, with `have` = { [itemID] = units } in hand, and says what is left to
-- do: what to buy, what to make on the way (and how, for the Make button), what of `have` gets
-- used, and what is left to sell. Nothing here asks the game anything, so it runs outside it
-- too (tests/test_ingame.py).
--
-- Each step's reagents come, in this order, from what the character has, from what earlier
-- steps made, from crafting them (where the route does: step.craft and plan.made), and from
-- buying. A reagent the step both buys and makes is bought first, as far as the route bought it,
-- and the rest made (ToBuy, below). A reagent the route took from an earlier step that the
-- character is already past is made the way that step made it. Prices are the route's average
-- for one unit, so a shorter list is an estimate: the cheapest auctions go first, and fewer
-- units cost less each.
--
-- A tool a step's recipe needs beside its reagents (an enchanter's Runed Copper Rod) is got
-- once, before the first step that needs it, unless `have` holds it: made, its reagents taken
-- like a step's (a Copper Rod from a vendor and a Strange Dust), or bought when no recipe of
-- the profession makes it. The routes' documents do not say which recipe needs which tool; the
-- client does, with the profession's recipes open, and ns.LearnTools (Verdict.lua) keeps what
-- it says in FWCS_DB.__tools, read here (a player's shopping list left out the rod the Make
-- button then had them make, 10 Nov 2026).

local _, ns = ...

local function Spelt(name) return ((name or ""):lower():gsub("[^a-z0-9]", "")) end

-- ================================================================ the tools the recipes need
-- FWCS_DB.__tools = { v = changes made, spells = { [recipe spell] = { tool name, ... } },
--                     made = { [spelt tool name] = { item, name, spell (its recipe; nil: bought),
--                              uses = { { item, units }, ... }, needs = { tool name, ... },
--                              met = true when the client said a recipe had it and none was counted } } }
-- What a lookup needs, made again only when ns.LearnTools changed something (v)
local index, indexOf, indexV
function ns.ToolsKnown()
  local k = FWCS_DB and FWCS_DB.__tools
  if not k then return nil end
  if index and indexOf == k and indexV == k.v then return index end
  local byItem = {}
  for _, t in pairs(k.made or {}) do if t.item then byItem[t.item] = t end end
  index, indexOf, indexV = { spells = k.spells or {}, made = k.made or {}, byItem = byItem }, k, k.v
  return index
end

-- a tool's name as the client gave it when it was learned, for a route whose items do not name it
function ns.ToolName(item)
  local known = ns.ToolsKnown()
  local t = known and known.byItem[item]
  return t and t.name or nil
end

-- How many of a tool this character has: the bags, and the bank as counted when last open (a
-- tool is had wherever it is kept; the step's own check at the panel wants it in the bags).
-- One when the client said a recipe had the tool while none was counted (a better one standing
-- in for it). 0 outside the game
function ns.ToolOwned(item)
  local inv = ns.inv
  if not (inv and inv.Count) then return 0 end
  local n = inv.Count(item) or 0
  local c = inv.Char and inv.Char()
  local row = c and c.items and c.items[item]
  n = n + (row and row[2] or 0)
  local known = ns.ToolsKnown()
  local t = known and known.byItem[item]
  if n == 0 and t and t.met then n = 1 end
  return n
end

-- `have` with every tool the addon knows of counted as this character has it (ns.ToolOwned):
-- another character's does not help, a rod being soulbound; the bank's does
function ns.OwnTools(have)
  local known = ns.ToolsKnown()
  if not known then return have end
  for item in pairs(known.byItem) do have[item] = ns.ToolOwned(item) end
  return have
end

-- The price of one where the route gets it, as plan.buy has it ({ copper, "ah" | "vendor" }):
-- the route's own, else another route of the house that buys it, else a merchant met that
-- sells it for gold alone (FWCS_DB.__vendors: the price of one purchase over its bundle); nil
-- when nothing says. For what a tool takes, which the route itself may not buy (Copper Rod)
local houseRows = setmetatable({}, { __mode = "k" })
local vendorRows, vendorsAt, vendorsOf          -- the merchants met, by item: made again when one is noted
local function Vendors()
  local all = FWCS_DB and FWCS_DB.__vendors
  if vendorRows and vendorsAt == ns.notedAt and vendorsOf == all then return vendorRows end
  vendorRows, vendorsAt, vendorsOf = {}, ns.notedAt, all
  for _, v in pairs(all or {}) do
    for item, w in pairs(type(v) == "table" and type(v.items) == "table" and v.items or {}) do
      if not vendorRows[item] and type(w) == "table" and (w.price or 0) > 0 and w.usable ~= false and not w.cost then
        vendorRows[item] = { w.price / math.max(1, w.stack or 1), "vendor" }
      end
    end
  end
  return vendorRows
end
function ns.BuyRow(plan, item)
  local row = plan and plan.buy and plan.buy[item]
  if row then return row end
  local house = ns.inv and ns.inv.House and ns.inv.House()
  if house then
    local rows = houseRows[house]
    if not rows then
      rows = {}
      for _, p in pairs(house.plans or {}) do
        for i, r in pairs(p.buy or {}) do
          i = tonumber(i) or i
          if not rows[i] or (r[2] == "vendor" and rows[i][2] ~= "vendor") then rows[i] = r end
        end
      end
      houseRows[house] = rows
    end
    if rows[item] then return rows[item] end
  end
  return Vendors()[item]
end

-- ================================================================ the fishing route
-- The fishing route (Plans.lua FWCS_ROUTES, joined to the house by Inventory.lua) is a plan of
-- kind "fishing": its fish are buy rows with the source "catch" (a weight, never copper), and
-- plan.catch = { [fish] = { { zone, chance }, ... } } says where each is caught, from the
-- Classic-era world's tables, which may differ from Forever's. Nothing here asks the game.
ns.CATCH_NOTE = "Catch spots are from the Classic-era world and may differ."

-- whether the route buys the item by catching it
function ns.Catches(plan, item)
  local row = plan and plan.buy and plan.buy[item]
  return row ~= nil and row[2] == "catch"
end

-- where a fish is caught, from the plan: "Wetlands 100%, Teldrassil 100%, Loch Modan 88%", or with
-- `names` only the zones' names; nil when the plan names none. Made once a plan, a fish and a kind
local spots = setmetatable({}, { __mode = "k" })
function ns.CatchSpots(plan, item, names)
  local all = plan and plan.catch
  local rows = all and all[item]
  if type(rows) ~= "table" or #rows == 0 then return nil end
  local held = spots[all]
  if not held then held = {}; spots[all] = held end
  local key = names and -item or item
  if held[key] == nil then
    local parts = {}
    for _, z in ipairs(rows) do
      local chance = tonumber(z[2]) or 0
      table.insert(parts, names and z[1] or string.format(chance >= 10 and "%s %d%%" or "%s %.1f%%", z[1], chance >= 10 and math.floor(chance + 0.5) or chance))
    end
    held[key] = table.concat(parts, ", ")
  end
  return held[key]
end

local function In(list, item)
  for _, v in ipairs(list or {}) do
    if v == item then return true end
  end
  return false
end

-- ================================================================ bought or made, where a step does both
-- A step that lists an item under both "buy" and "craft" bought some of it and made the rest:
-- the planner buys at the auction house until the next unit there costs more than making one,
-- or the house runs out (foreverwowcraft/planner.py, _simulate). Since 18 Dec 2026 the
-- step says how many it bought, step.bought = { { item, units }, ... } (houseplan.py): up to
-- that many are bought and the rest made. A document from before says nothing of the split:
-- the item is bought where the route's own prices say that costs no more than making it the
-- step's way, less MAKE_SAVES, and made otherwise. Either way only what the character still
-- needs is split, after what it holds: before, all of it was made, all the way down, so that a
-- leatherworker at 277 with most of the Rugged Leather in hand was sent to buy 659 Heavy
-- Leather, at nearly three times the price of the Rugged Leather it makes and some 130 more
-- crafts (18 Dec 2026). An item the step only makes, or only buys, is as before.
local MAKE_SAVES = 0.05       -- making is chosen over buying only when it costs this share less (a craft each takes time)

-- the units of `item` the step bought, as the document says; nil when it does not say (from before 18 Dec 2026)
local function Bought(step, item)
  local rows = step.bought
  if type(rows) ~= "table" then return nil end
  for _, r in ipairs(rows) do
    if type(r) == "table" and r[1] == item then return tonumber(r[2]) or 0 end
  end
  return 0
end

-- copper for one `item` made the step's way, at the route's prices: each reagent made where the
-- step makes it (the cheaper way where it also buys it), else bought; nil when something has no
-- price in copper
local MadeCost
local function Each(plan, step, item, depth)
  local row = ns.BuyRow(plan, item)
  local buy = row and row[2] ~= "catch" and tonumber(row[1]) or nil
  if In(step.craft, item) then
    local made = MadeCost(plan, step, item, depth + 1)
    if made and not (buy and In(step.buy, item) and buy <= made) then return made end
  end
  return buy
end
MadeCost = function(plan, step, item, depth)
  local how = plan.made and plan.made[item]
  if type(how) ~= "table" or depth > 3 then return nil end
  local copper = 0
  for _, u in ipairs(how[2] or {}) do
    local each = Each(plan, step, u[1], depth)
    if not each then return nil end
    copper = copper + u[2] * each
  end
  return copper / math.max(1, tonumber(how[1]) or 1)
end

-- how many of `need` units of `item` to buy before making the rest, for a step that makes it
-- (step.craft); `spent` = { [step] = { [item] = units already bought for it } }, the budget of
-- step.bought used so far
local function ToBuy(plan, step, item, need, spent)
  local cap = Bought(step, item)
  if cap then
    spent[step] = spent[step] or {}
    local n = math.max(0, math.min(need, cap - (spent[step][item] or 0)))
    spent[step][item] = (spent[step][item] or 0) + n
    return n
  end
  if not In(step.buy, item) then return 0 end
  local row = plan.buy and plan.buy[item]
  local each = row and row[2] ~= "catch" and tonumber(row[1]) or nil
  if not each then return 0 end
  local made = MadeCost(plan, step, item, 0)
  if made and made < each * (1 - MAKE_SAVES) then return 0 end
  return need
end
ns.MadeCost, ns.ToBuy = MadeCost, ToBuy        -- for the tests

-- ================================================================ an enchanter's essences
-- A plan's "convert" (since 1.8.4; plans.py) = { [item made] = { item used, units used, units
-- made, spell } }: a Lesser Magic Essence and a Greater one are each other, three to one, by
-- using the item (the client's tables, read by the site). Both ways are there for every essence
-- the route uses. A conversion the route makes is in "made" too, without a spell: it is no
-- recipe of the profession's window. The row for `item`, or nil (a document from before, or an
-- item that does not convert: nothing changes then)
function ns.Conversion(plan, item)
  local c = plan and plan.convert and plan.convert[item]
  if type(c) == "table" and type(c[1]) == "number" and (tonumber(c[2]) or 0) > 0 and (tonumber(c[3]) or 0) > 0 then return c end
  return nil
end

-- crafts of a step still to do at `skill`, up to `upto` (the route's end when not given): all
-- of them when the step lies within, none when it lies outside, else the points in between
function ns.CraftsLeft(step, skill, upto)
  upto = math.min(upto or step.to, step.to)
  if skill <= step.from and upto >= step.to then return step.crafts end
  if skill >= upto or upto <= step.from then return 0 end
  local n = 0
  for point = math.max(skill, step.from), upto - 1 do n = n + (step.per[point - step.from + 1] or 0) end
  return math.min(step.crafts, math.max(1, math.ceil(n - 0.001)))
end

-- `upto` stops the route at that skill (the route's target when not given): a part of it
function ns.Tailor(plan, skill, have, upto)
  upto = math.min(upto or plan.target, plan.target)
  local own, stock, known = {}, {}, {}     -- what is left of `have`; made and not used yet; item -> how an earlier step makes it
  local spent = {}                         -- of what each step bought and made, the units bought so far (ToBuy)
  for item, units in pairs(have or {}) do own[item] = units end
  local out = { from = skill, to = upto, steps = {}, buy = {}, make = {}, how = {}, used = {}, sell = {}, learn = {}, blocked = {}, tools = {},
                spent = 0, sold = 0, crafts = 0, unpriced = 0, fish = 0 }

  -- an essence the step needs, from the other kind the character holds (plan.convert), in whole
  -- items: a Greater one makes three Lesser, three Lesser make one Greater; what one makes beyond
  -- the need waits for the next step. Before anything is made or bought, on the profit route as on
  -- skill-up routes: it is the route's own reagent, held in another form, and changes no recipe
  -- (the pure-profit rule is about not swapping recipes; this is in the class of held reagents
  -- taken off what a step buys). Returns what is still needed
  local function FromOtherKind(item, need)
    local c = ns.Conversion(plan, item)
    if not c then return need end
    local times = math.min(math.floor((own[c[1]] or 0) / c[2]), math.ceil(need / c[3]))
    if times <= 0 then return need end
    own[c[1]] = own[c[1]] - times * c[2]
    out.used[c[1]] = (out.used[c[1]] or 0) + times * c[2]
    local made = times * c[3]
    out.make[item] = (out.make[item] or 0) + made
    out.how[item] = { c[3], { { c[1], c[2] } } }        -- no spell: the use of an item, not a recipe
    if made > need then stock[item] = (stock[item] or 0) + made - need end
    return math.max(0, need - made)
  end

  local function Get(item, need, step, depth)
    local take = math.min(own[item] or 0, need)
    if take > 0 then
      own[item] = own[item] - take
      out.used[item] = (out.used[item] or 0) + take
      need = need - take
    end
    take = math.min(stock[item] or 0, need)
    if take > 0 then
      stock[item] = stock[item] - take
      need = need - take
    end
    if need > 0 then need = FromOtherKind(item, need) end
    if need <= 0 then return end
    local how
    if In(step.craft, item) then
      how = plan.made and plan.made[item]
      local bought = how and depth < 4 and ToBuy(plan, step, item, need, spent) or 0     -- bought first, as far as the route did
      if bought > 0 then
        out.buy[item] = (out.buy[item] or 0) + bought
        need = need - bought
        if need <= 0 then return end
      end
    elseif not In(step.buy, item) then
      how = (plan.made and plan.made[item]) or known[item]
    end
    if how and depth < 4 then
      local crafts = math.ceil(need / how[1])
      for _, use in ipairs(how[2]) do Get(use[1], use[2] * crafts, step, depth + 1) end
      out.make[item] = (out.make[item] or 0) + crafts * how[1]
      out.how[item] = how                      -- { units a craft, what a craft uses, the spell (where the route says) }
      stock[item] = (stock[item] or 0) + crafts * how[1] - need
      return
    end
    out.buy[item] = (out.buy[item] or 0) + need
  end

  -- the tools: got once (done) and held from then on (held: not left to sell, a rod being
  -- soulbound). One a later tool's recipe takes as a reagent is gone, and got again if a step
  -- after needs it
  local tools = ns.ToolsKnown and ns.ToolsKnown()
  local camp, held, gone, done = {}, {}, {}, {}
  for _, c in ipairs(plan.camp or {}) do camp[c[1]] = true end          -- the route makes those itself
  local TOOL = { buy = {}, craft = {} }
  local function Has(item) return held[item] or (not gone[item] and (own[item] or 0) > 0) end
  local function Tool(name, at, depth)
    local t = tools.made[Spelt(name)]
    if not t or not t.item or camp[t.item] or done[t.item] or depth > 3 then return end
    done[t.item] = true
    if Has(t.item) then return end
    for _, n in ipairs(t.needs or {}) do Tool(n, at, depth + 1) end      -- a tool its own recipe needs, first
    if t.spell and t.uses and #t.uses > 0 then
      for _, u in ipairs(t.uses) do
        local need = u[2]
        if tools.byItem[u[1]] and Has(u[1]) then                          -- an earlier tool, taken by this one's recipe
          if not held[u[1]] then own[u[1]] = own[u[1]] - 1; out.used[u[1]] = (out.used[u[1]] or 0) + 1 end
          held[u[1]], gone[u[1]], done[u[1]] = nil, true, nil
          need = need - 1
        end
        if need > 0 then Get(u[1], need, TOOL, 0) end
      end
      out.make[t.item] = (out.make[t.item] or 0) + 1
      out.how[t.item] = { 1, t.uses, t.spell }
    else
      out.buy[t.item] = (out.buy[t.item] or 0) + 1
    end
    held[t.item] = true
    table.insert(out.tools, { item = t.item, name = t.name, at = at, made = t.spell ~= nil })
  end

  local recipes = {}                      -- the recipes to buy, once each: a bought recipe's every stretch carries it

  -- a camp object (plan.camp: { item, skill, name, how, copper, recipe item }, how since 1.8.11):
  -- got once, before the first step made beside it (step.camp), unless the character holds one
  -- or has made something beside one (ns.CampPlaced): bought whole ("buy"), or made from its
  -- reagents (plan.made), its recipe bought first when the route says so ("learn")
  local camps, gotCamp = {}, {}
  for _, c in ipairs(plan.camp or {}) do
    if type(c) == "table" and type(c[1]) == "number" and type(c[4]) == "string" then camps[c[1]] = c end
  end
  local CAMP = { buy = {}, craft = {} }
  local function Camp(item, at)
    local c = camps[item]
    if not c or gotCamp[item] then return end
    gotCamp[item] = true
    if (own[item] or 0) > 0 or (ns.CampPlaced and ns.CampPlaced(item)) then return end
    local pattern = (tonumber(c[6]) or 0) > 0 and c[6] or nil
    if c[4] == "learn" and pattern and not recipes[pattern] then
      recipes[pattern] = true
      local owned = (own[pattern] or 0) > 0
      local row = ns.BuyRow(plan, pattern)
      table.insert(out.learn, { item = pattern, cost = row and row[1] or 0, owned = owned })
      if not owned and row then out.spent = out.spent + row[1] end
    end
    if c[4] ~= "buy" and plan.made and plan.made[item] then
      CAMP.craft = { item }
      Get(item, 1, CAMP, 0)
    else
      out.buy[item] = (out.buy[item] or 0) + 1
    end
    table.insert(out.tools, { item = item, name = c[3], at = at, made = c[4] ~= "buy", camp = true })
  end

  for _, step in ipairs(plan.steps) do
    local crafts = step.blocked and 0 or ns.CraftsLeft(step, skill, upto)
    if step.blocked and skill < step.to and step.from < upto then              -- nothing fits at the character's level (ns.Effective)
      table.insert(out.blocked, { from = math.max(skill, step.from), to = math.min(upto, step.to), step = step })
    end
    if crafts > 0 then
      if step.learn and skill <= step.from and not recipes[step.learn[1]] then
        recipes[step.learn[1]] = true
        local owned = (own[step.learn[1]] or 0) > 0
        table.insert(out.learn, { item = step.learn[1], cost = step.learn[2], owned = owned })
        if not owned then out.spent = out.spent + step.learn[2] end
      end
      if step.camp then Camp(step.camp, math.max(skill, step.from)) end
      if tools and step.spell then             -- again while one got took another the step needs (a rod into a rod)
        local names = tools.spells[step.spell] or {}
        for _ = 1, #names > 1 and 3 or 1 do
          for _, name in ipairs(names) do Tool(name, math.max(skill, step.from), 0) end
        end
      end
      for _, use in ipairs(step.uses) do Get(use[1], use[2] * crafts, step, 0) end
      if step.makes then stock[step.makes[1]] = (stock[step.makes[1]] or 0) + crafts * step.makes[2] end
      out.crafts = out.crafts + crafts
      table.insert(out.steps, { step = step, crafts = crafts, from = math.max(skill, step.from), to = math.min(upto, step.to) })
    end
    if step.makes then known[step.makes[1]] = { step.makes[2], step.uses, step.spell } end
  end

  for item, units in pairs(out.buy) do
    local price = ns.BuyRow(plan, item)
    if price and price[2] == "catch" then out.fish = out.fish + units         -- a fish the player catches: a count, never copper (the fishing route)
    elseif price then out.spent = out.spent + units * price[1] else out.unpriced = out.unpriced + 1 end
  end
  for item, units in pairs(stock) do
    if units > 0 then
      out.sell[item] = units
      out.sold = out.sold + units * ((plan.sell and plan.sell[item]) or 0)
    end
  end
  return out
end

-- ================================================================ the route at the character's level
-- A step whose recipe the character cannot learn yet (its scroll asks for a character level: the
-- client's word, else the route's) is swapped for the first of the step's next-best recipes
-- (step.alt, the site's planner: the two cheapest other recipes for that stretch) that fits and
-- is not grey before the stretch starts; none fitting, the step is blocked and says so. The plan
-- comes back with its steps resolved and the rest shared, the same table while nothing changed
-- (a player below 45 was sent for Recipe: Elixir of Intellect, 8 Nov 2026). The box "Routes for
-- my level" in Interface > AddOns turns it off.
local cache = setmetatable({}, { __mode = "k" })
local function Asks(rec)
  local learn = rec.learn
  local live = learn and ns.NoteRecipeLevel and ns.NoteRecipeLevel(learn[1])
  return live or (learn and learn[3]) or rec.level
end
local function Fits(rec, from, mine)
  local need = Asks(rec)
  if need and need > mine then return false, need end
  if rec.at and rec.at[4] and rec.at[4] <= from then return false end        -- grey before the stretch: no point from it
  return true, need
end
function ns.Effective(plan)
  if not plan or not plan.steps then return plan end
  if ns.Settings and ns.Settings().levelRoutes == false then return plan end
  local mine = UnitLevel and UnitLevel("player")
  if not mine then return plan end
  local steps, sig, changed = {}, tostring(mine), false
  for _, step in ipairs(plan.steps) do
    local ok, need = Fits(step, step.from, mine)
    if ok then
      table.insert(steps, step)
    else
      local picked
      for _, alt in ipairs(step.alt or {}) do
        if Fits(alt, step.from, mine) then picked = alt; break end
      end
      local out = {}
      for k, v in pairs(step) do out[k] = v end
      if picked then
        for k, v in pairs(picked) do out[k] = v end
        out.bought = picked.bought                 -- the route's split is its own recipe's, not the next-best's
        out.instead, out.asks = step.recipe, need
      else
        out.blocked, out.asks = true, need
      end
      out.alt, out.others = nil, #(step.alt or {})
      table.insert(steps, out)
      sig = sig .. "|" .. step.from .. ":" .. tostring(picked and picked.spell or "x")
      changed = true
    end
  end
  local hit = cache[plan]
  if hit and hit.sig == sig then return hit.plan end
  local out = plan
  if changed then
    out = {}
    for k, v in pairs(plan) do out[k] = v end
    out.steps, out.source = steps, plan
  end
  cache[plan] = { sig = sig, plan = out }
  return out
end

-- ================================================================ the route with what the character has
-- "Use what I already have first" (Interface > AddOns, /fwcs have; on by default), on a skill-up
-- route (ns.SkillUp; the profit route is left as planned). For each stretch of the route still ahead, the route's recipe and its next-best (step.alt, up to two)
-- are priced for THIS character: what each still has to buy at the route's prices, less what
-- the route counts its products as worth, a skill point, with what the character owns counted
-- as free. The cheapest stands in for the route's recipe, which keeps its place on a tie or a
-- near-tie (the larger of HAVE_TIE_POINT copper a point and HAVE_TIE_SHARE of its own cost with
-- nothing in hand), so that the route does not flip on a copper. With nothing owned the route
-- is never moved: a next-best is counted at no less than the route's own cost with nothing in
-- hand (the planner's word), less what the character's things save it. The route is walked in
-- order and each stretch takes from what is owned what it uses, so one stack is not counted
-- twice. Never picked: a recipe the character's level cannot learn, one learned above the
-- stretch's start or grey before it, one that gives no point somewhere in the stretch, a scroll
-- neither owned nor affordable, a reagent nothing prices; nor is a stretch moved whose product
-- a later one uses (bolts for the bags). A player farmed herbs that the route skipped for the
-- auction house's, 10 Nov 2026.
--
-- WHAT THIS READS: how many of each reagent of the route's recipes this character has, in the
-- bags (the client's count, now), the bank and the mail (as counted when each was last open,
-- Inventory.lua), its level, its gold (for a recipe scroll) and the recipes it knows; when the
-- bags, the bank, the mail, the skill, the level, the gold or the routes change, and never in
-- a fight (the last answer stands until it is over). Why: to choose the recipe of each stretch
-- that costs this character least. Kept in memory only; NEVER sent anywhere. Other characters'
-- things and the character's own auctions do not count here: the Make button cannot take from
-- them (the /fwc window still takes them off its list, as before).
-- Cost: at most three recipes a stretch, a few reagents each, priced twice (with and without
-- what is owned): some hundreds of table look-ups for a route, once per change, not per frame.
-- Skill-up routes only (15 Nov 2026): the profit route is the site's for the most profit,
-- sell-backs counted, and follows its own recipes and stretches exactly; what the character holds
-- of a step's own reagents is still taken off what the step buys (ns.Tailor, the bank and mail
-- trips), which changes no recipe. A skill-up route is one whose variant's focus is "skill" (the
-- document's variants, { key, label, recipes, focus }), or the fishing route, which sells
-- nothing; a document from before focus existed (two-part variants) has the profit routes alone.
-- The site writes the four parts on every house since 7 Oct 2026 (houseplan.py)
function ns.SkillUp(plan, house)
  if not plan then return false end
  if plan.kind == "fishing" then return true end
  house = house or (ns.inv and ns.inv.House and ns.inv.House())
  for _, v in ipairs(house and house.variants or {}) do
    if v[1] == plan.variant then return v[4] == "skill" end
  end
  return false
end

local HAVE_TIE_POINT, HAVE_TIE_SHARE = 10, 0.05
local haveGen = 0                                   -- moved on by every change that could change the answer
local haveCache = setmetatable({}, { __mode = "k" })
ns.haveWalks = 0                                    -- how many times the choice was worked out (for the tests)
function ns.HaveChanged() haveGen = haveGen + 1 end
function ns.HaveGen() return haveGen end            -- for what else is worked out once per change (Verdict.lua, KnownRecipes)

local function Knows(spell)
  if not spell then return false end
  if IsPlayerSpell and IsPlayerSpell(spell) then return true end
  if IsSpellKnown and IsSpellKnown(spell) then return true end
  return false
end

-- this character's units of an item: the bags now, the bank and the mail as last counted
local function Owned(item)
  local inv = ns.inv
  if not inv then return 0 end
  local n = inv.Count and inv.Count(item) or 0
  local c = inv.Char and inv.Char()
  local row = c and c.items and c.items[item]
  n = n + (row and row[2] or 0)
  return n + (inv.InMail and inv.InMail(item) or (row and row[3]) or 0)
end

-- what one craft of a recipe makes is worth as the route counts it: the document's recipes (the
-- profession panel's figures), else the route's own sale price, else nothing
local function Worth(plan, cand, house)
  if plan.kind == "fishing" then return 0 end          -- what a craft makes is worth nothing to the fishing route: the fish are what count
  local row = house and house.recipes and cand.spell and house.recipes[cand.spell]
  if type(row) == "table" and type(row[2]) == "number" then return row[2] end
  local m = cand.makes
  return m and plan.sell and plan.sell[m[1]] and plan.sell[m[1]] * (m[2] or 1) or 0
end

-- copper to buy for `crafts` of a candidate, taking first from `own` then from `stock` (what the
-- steps before made), the rest made the way the route makes it or bought at its price; and what
-- it took of each. nil when a reagent has no price
local function Buys(plan, cand, crafts, own, stock)
  local tookOwn, tookStock, copper, spent = {}, {}, 0, {}
  local function Need(item, n, depth)
    local t = math.min(n, (own[item] or 0) - (tookOwn[item] or 0))
    if t > 0 then tookOwn[item] = (tookOwn[item] or 0) + t; n = n - t end
    t = math.min(n, (stock[item] or 0) - (tookStock[item] or 0))
    if t > 0 then tookStock[item] = (tookStock[item] or 0) + t; n = n - t end
    if n <= 0 then return true end
    local how = plan.made and plan.made[item]
    if how and depth < 3 and In(cand.craft, item) then          -- bought first, as far as the route did (ToBuy), as ns.Tailor does
      t = ToBuy(plan, cand, item, n, spent)
      local row = t > 0 and ns.BuyRow(plan, item)
      if row then copper, n = copper + t * row[1], n - t end
      if n <= 0 then return true end
    end
    if how and depth < 3 and (In(cand.craft, item) or not In(cand.buy, item)) then
      local k = math.ceil(n / (how[1] or 1))
      for _, u in ipairs(how[2] or {}) do
        if not Need(u[1], u[2] * k, depth + 1) then return false end
      end
      return true
    end
    local row = ns.BuyRow(plan, item)
    if not row then return false end
    copper = copper + n * row[1]
    return true
  end
  for _, u in ipairs(cand.uses or {}) do
    if not Need(u[1], u[2] * crafts, 0) then return nil end
  end
  return copper, tookOwn, tookStock
end

-- one candidate of a stretch from `from`, priced: { cand, crafts, with, none, took, stockTook },
-- or nil when it cannot be had. `with`: copper out of pocket less its products' worth, what is
-- owned free; `none`: the same with nothing owned
local function Price(plan, step, cand, isRoute, ctx)
  local from = ctx.from
  if not isRoute then
    if not Fits(cand, from, ctx.level or math.huge) then return nil end
    if cand.at and cand.at[1] and cand.at[1] > from then return nil end            -- learned above the stretch's start
    for p = from, step.to - 1 do
      if ((cand.per or {})[p - step.from + 1] or 0) <= 0 then return nil end       -- no point from it there
    end
  end
  local crafts = ns.CraftsLeft({ from = step.from, to = step.to, per = cand.per or step.per, crafts = cand.crafts or step.crafts }, ctx.skill)
  local learn = 0
  -- a scroll the route buys for another stretch still ahead is bought anyway: not this one's to pay
  local elsewhere = (ctx.spells[cand.spell] or 0) - (isRoute and 1 or 0) > 0
  if cand.learn and not elsewhere and not Knows(cand.spell) and ctx.own[cand.learn[1]] == 0 then
    learn = cand.learn[2] or 0
    if not isRoute and learn > ctx.gold then return nil end                       -- a scroll not owned and not affordable
  end
  local worth = crafts * Worth(plan, cand, ctx.house)
  local with, took, stockTook = Buys(plan, cand, crafts, ctx.own, ctx.stock)
  local bare = Buys(plan, cand, crafts, {}, ctx.stock)
  if not with or not bare then return nil end
  return { cand = cand, crafts = crafts, with = with + learn - worth, none = bare + learn - worth, took = took, stockTook = stockTook }
end

-- whether a later stretch of the route uses what this one makes
local function FeedsLater(plan, i)
  local m = plan.steps[i].makes
  if not m then return false end
  for j = i + 1, #plan.steps do
    for _, u in ipairs(plan.steps[j].uses or {}) do if u[1] == m[1] then return true end end
  end
  return false
end

-- the step with a next-best in its place: the route's recipe named (over), what of the
-- character's it uses (mine, most first), what it saves a point (saves)
local SWAPPED = { "recipe", "spell", "uses", "per", "crafts", "at", "buy", "craft", "bought", "makes", "learn", "level", "cpp" }
local function Swapped(step, best, saves)
  local out = {}
  for k, v in pairs(step) do out[k] = v end
  for _, k in ipairs(SWAPPED) do out[k] = best.cand[k] end
  local mine = {}
  for item, n in pairs(best.took) do if n > 0 then table.insert(mine, { item, n }) end end
  table.sort(mine, function(a, b) if a[2] ~= b[2] then return a[2] > b[2] end return a[1] < b[1] end)
  out.alt, out.others, out.over, out.mine, out.saves = nil, #step.alt, step.recipe, mine, saves
  return out
end

function ns.UseWhatIHave(plan, skill)
  if not plan or not plan.steps then return plan end
  if ns.Settings and ns.Settings().haveFirst == false then return plan end
  if not ns.SkillUp(plan) then return plan end           -- the profit route: its own recipes, whatever is had
  skill = skill or plan.start or 1
  local level = UnitLevel and UnitLevel("player") or nil
  local hit = haveCache[plan]
  if hit and ((InCombatLockdown and InCombatLockdown()) or (hit.gen == haveGen and hit.skill == skill and hit.level == level)) then
    return hit.plan
  end
  local function Keep(out) haveCache[plan] = { gen = haveGen, skill = skill, level = level, plan = out }; return out end
  local any = false                                 -- a stretch ahead with a next-best at all
  for _, step in ipairs(plan.steps) do
    if step.alt and #step.alt > 0 and step.to > skill then any = true; break end
  end
  if not any then return Keep(plan) end
  ns.haveWalks = ns.haveWalks + 1
  local ctx = { skill = skill, level = level, gold = GetMoney and GetMoney() or 0, house = ns.inv and ns.inv.House and ns.inv.House(), stock = {}, spells = {},
                own = setmetatable({}, { __index = function(t, item) local n = Owned(item); rawset(t, item, n); return n end }) }
  for _, step in ipairs(plan.steps) do          -- the route's recipes still ahead, by stretch
    if step.spell and step.to > skill then ctx.spells[step.spell] = (ctx.spells[step.spell] or 0) + 1 end
  end
  local steps, changed = {}, false
  for i, step in ipairs(plan.steps) do
    local out = step
    if not step.blocked and ns.CraftsLeft(step, skill) > 0 then
      ctx.from = math.max(skill, step.from)
      local points = step.to - ctx.from
      local route = Price(plan, step, step, true, ctx)
      local best, bestCost
      if route and step.alt and points > 0 and not FeedsLater(plan, i) then
        local base = route.none
        for _, alt in ipairs(step.alt) do
          local p = Price(plan, step, alt, false, ctx)
          if p then
            local cost = base + math.max(0, p.none - base) - (p.none - p.with)     -- never below the route's with nothing owned
            if not bestCost or cost < bestCost then best, bestCost = p, cost end
          end
        end
        local tie = math.max(HAVE_TIE_POINT * points, HAVE_TIE_SHARE * math.abs(base))
        if best and not (bestCost < route.with - tie) then best = nil end
      end
      local chosen = best or route
      if chosen then                                -- what it takes is not there for the stretches after
        for item, n in pairs(chosen.took) do ctx.own[item] = ctx.own[item] - n end
        for item, n in pairs(chosen.stockTook) do ctx.stock[item] = ctx.stock[item] - n end
        local m = chosen.cand.makes
        if m then ctx.stock[m[1]] = (ctx.stock[m[1]] or 0) + chosen.crafts * (m[2] or 1) end
      end
      if best then out, changed = Swapped(step, best, (route.with - bestCost) / points), true end
    end
    table.insert(steps, out)
  end
  if not changed then return Keep(plan) end
  local out = {}
  for k, v in pairs(plan) do out[k] = v end
  out.steps, out.source = steps, plan.source or plan
  return Keep(out)
end

-- ================================================================ the bags first
-- The recipes the planner vouches for that a run made from the bags may use at `skill`, for the
-- Make button (Verdict.lua, BagsVerdict): it takes the first of them the bags alone hold a craft
-- of, once the stretch's chosen recipe has none there or is not learned yet, before it sends the
-- character to learn or buy that recipe, to the bank, the mailbox or a seller. What is in hand
-- is made now: a player with the spider legs for 4 cakes in the bags was sent to the bank for 1
-- fin of the soup the stretch had chosen, and then, the cakes made, to buy the recipe of the next
-- stretch with 3 soups' worth still in the bags (14 Nov 2026).
--
-- Vouched for: the stretch's own recipe and its next-best in the planner's order (cheapest a
-- point first), then the recipes and next-best of the stretches before it, nearest first, those
-- with the better chance at `skill` before the others (the planner ranked them for their own
-- stretch, not for this skill, so the chance is what is left to tell them apart). As the
-- stretches' records before any swap have them (plan.source: the route before Effective and
-- UseWhatIHave). Never one the character's level cannot learn, a next-best of this stretch
-- learned above its start, or one the planner's numbers say gives no point at `skill`; nothing
-- at all for a stretch whose product a later one uses (bolts for the bags), nor with "Use what I
-- already have first" off, nor on the profit route (ns.SkillUp: the route's own recipes, whatever
-- is had).
--
-- Each comes as { rec, chance = function(skill) -> 0..1 or nil, here = true for this stretch's }.
-- The chance a craft gives a point: the planner's own `per` (crafts a point, its skill-up model)
-- inside the stretch the recipe is listed in; else the classic curve from its `at` (orange,
-- yellow, green, grey: foreverwowcraft/planner.py Recipe.chance, without the model's factor),
-- the recipe's own or that of the same recipe listed as a next-best elsewhere in the route; nil
-- where nothing says (a route's recipe is sent without `at`): the client's colour decides then
-- (Verdict.lua). A run made from the bags needs a point only at the skills it is made at, not at
-- every skill of the stretch: the button stops it where the chance falls to 0.
--
-- Cost: nothing new to weigh. A craft made wholly from the bags buys nothing, and UseWhatIHave
-- counts what is owned as free, so by its own rule such a craft costs less than any that buys or
-- fetches; the stretch's whole-run choice is left as it is.
local function Curve(at, skill)
  if skill < at[1] or skill >= at[4] then return 0 end
  if skill < at[2] or at[4] <= at[2] then return 1 end
  return math.min(1, (at[4] - skill) / (at[4] - at[2]))
end
function ns.StandIns(plan, skill)
  if not plan or not plan.steps then return nil end
  if ns.Settings and ns.Settings().haveFirst == false then return nil end
  if not ns.SkillUp(plan) then return nil end            -- the profit route: no stand-in, no recipe off the route
  local i, step
  for k, s in ipairs(plan.steps) do               -- the stretch ns.NextCraft serves
    local left = s.blocked and ((s.to > skill) and 1 or 0) or ns.CraftsLeft(s, skill)
    if left > 0 then i, step = k, s; break end
  end
  if not step or step.blocked then return nil end
  if FeedsLater(plan, i) or (plan.source and FeedsLater(plan.source, i)) then return nil end
  local raws = (plan.source and plan.source.steps) or plan.steps
  local ats = {}                                  -- a recipe's colours, from wherever the route lists it as a next-best
  for _, s in ipairs(raws) do
    if s.spell and s.at then ats[s.spell] = ats[s.spell] or s.at end        -- a stretch's own colours (newer documents)
    for _, a in ipairs(s.alt or {}) do if a.spell and a.at then ats[a.spell] = ats[a.spell] or a.at end end
  end
  local from = math.max(skill, step.from)
  local level = UnitLevel and UnitLevel("player") or math.huge
  local out, seen = {}, {}
  local function Add(rec, s, here, list)
    if not rec.spell or seen[rec.spell] or not Fits(rec, from, level) then return end
    if here and rec ~= s and rec.at and rec.at[1] and rec.at[1] > from then return end
    local function Chance(at)
      if at >= s.from and at < s.to and rec.per and rec.per[at - s.from + 1] then
        local per = rec.per[at - s.from + 1]
        return per > 0 and math.min(1, 1 / per) or 0
      end
      local colours = rec.at or ats[rec.spell]
      return colours and Curve(colours, at) or nil
    end
    local now = Chance(from)
    if now == 0 then return end
    seen[rec.spell] = true
    table.insert(list, { rec = rec, chance = Chance, here = here or nil, now = now })
  end
  local raw = raws[i] or step
  Add(raw, raw, true, out)
  for _, alt in ipairs(raw.alt or {}) do Add(alt, raw, true, out) end
  local before = {}
  for k = i - 1, 1, -1 do
    local s = raws[k]
    if s and not s.blocked then
      Add(s, s, false, before)
      for _, alt in ipairs(s.alt or {}) do Add(alt, s, false, before) end
    end
  end
  for n, e in ipairs(before) do e.order = n end
  table.sort(before, function(a, b)               -- the better chance first; unknown (the client's to say) after the known
    local x, y = a.now or -1, b.now or -1
    if x ~= y then return x > y end
    return a.order < b.order
  end)
  for _, e in ipairs(before) do table.insert(out, e) end
  return out
end

-- what moves the answer on: the bags, the bank, the mail, the skill, the level, the gold, a
-- recipe learned (the routes themselves are new tables, and so new keys, at a reload)
local haveEvents = CreateFrame and CreateFrame("Frame")
if haveEvents then
  for _, event in ipairs({ "BAG_UPDATE_DELAYED", "BANKFRAME_OPENED", "BANKFRAME_CLOSED", "PLAYERBANKSLOTS_CHANGED", "MAIL_INBOX_UPDATE",
                           "MAIL_CLOSED", "SKILL_LINES_CHANGED", "CHAT_MSG_SKILL", "PLAYER_LEVEL_UP", "PLAYER_MONEY", "NEW_RECIPE_LEARNED",
                           "LEARNED_SPELL_IN_TAB", "LEARNED_SPELL_IN_SKILL_LINE", "PLAYER_ENTERING_WORLD" }) do
    pcall(haveEvents.RegisterEvent, haveEvents, event)   -- a client without one of them refuses it: the others still count
  end
  haveEvents:SetScript("OnEvent", function() haveGen = haveGen + 1 end)
end

-- /fwcs have on | off (no word: the other way round), and the box on the options page (quiet)
function ns.HaveCommand(arg, quiet)
  local s = ns.Settings()
  local on
  if arg == "on" then on = true elseif arg == "off" then on = false else on = s.haveFirst == false end
  if on then s.haveFirst = nil else s.haveFirst = false end
  haveGen = haveGen + 1
  if not quiet and ns.Print then
    ns.Print(on and "what you already have comes first on skill-up routes: a next-best recipe that costs you less with it stands in for the route's (/fwcs have off)"
      or "the route's own recipes, whatever you have (/fwcs have on)")
  end
  if ns.RefreshWindow then ns.RefreshWindow() end
  if ns.RoutePicked then ns.RoutePicked() end
end
