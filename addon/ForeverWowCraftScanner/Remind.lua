-- A reminder to reload, now and then: a small box at the top of the screen with a red "Reload
-- now" button (another addon does this every quarter of an hour, and it
-- keeps what goes in and out in step).
--
-- Why a reload: what the addon records reaches the disk, and so the helper and the site,
-- only when the interface reloads or the character logs out;
-- and the routes the helper writes (Plans.lua, as the site has them) load only then. So every
-- so many minutes (the player's choice, 5 to 60 in steps of 5; an hour unless said), when there
-- is a reason, the box is shown. It waits while a reload would get
-- in the way: in combat, dead, while the scanner records, while the auction house, a merchant
-- or a profession window is open (the auction house has its own Save Prices button).
--
-- "Later" puts it off for LATER seconds, or the chosen interval where that is shorter; the small "off" turns the reminder off for good (the
-- box in Interface > AddOns > ForeverWowCraft, or /fwcs remind on, brings it back).

local _, ns = ...

local MIN, MAX, STEP = 5, 60, 5            -- minutes between reminders: the ends of the choice, and its steps
local DEFAULT = 60                         -- unless the player says (an hour since 1.7.0; a quarter of an hour before)
local LATER = 60 * 60                      -- what "Later" buys, at most (never longer than the interval: Due)
local RETRY = 30                           -- seconds between looks while something is in the way

local box
local loadedAt = time()
local since = loadedAt                     -- from when the interval is counted: the load, or the last reminder put off or passed over
local wait                                 -- seconds from `since` where it is not the interval: LATER after "Later", 0 to come back at once

local function Settings() return ns.Settings() end
local function Enabled() return Settings().remind ~= false end

-- minutes as they are kept: the nearest step (a half goes up: 7 is 5, 8 is 10), within the
-- ends (3 is 5, 62 is 60); nil for what is no number
local function Whole(n)
  if type(n) ~= "number" or n ~= n then return nil end
  return math.max(MIN, math.min(MAX, math.floor(n / STEP + 0.5) * STEP))
end
-- the player's interval, in minutes: FWCS_DB.__ui.remindEvery; absent, or not a number, the default
local function Minutes() return Whole(Settings().remindEvery) or DEFAULT end
local function Every() return Minutes() * 60 end
-- "every 15 minutes", "every hour"
local function Words(minutes)
  minutes = minutes or Minutes()
  return minutes == 60 and "every hour" or string.format("every %d minutes", minutes)
end
-- When the next reminder is due. Read from the setting at each look, so a new interval counts
-- at once, from the last reminder (or the load) and not from the change: one already past due
-- shows at the next look, once. "Later" is never longer than the interval itself.
local function Due() return since + math.min(wait or Every(), Every()) end
-- the interval set (the command, the options page's slider); returns the minutes kept, nil for no number
local function SetMinutes(n)
  local minutes = Whole(n)
  if minutes then Settings().remindEvery = minutes end
  return minutes
end
local function Scanner() return ns.scanner end

-- what a reload would do now; nothing when nothing
local function Reasons()
  local out = {}
  local sc = Scanner()
  -- prices named; the rest of what the addon notes is not spelt out
  if sc and sc.Dirty() then table.insert(out, "The prices you recorded reach the helper and the site at a reload")
  elseif (ns.notedAt or 0) > loadedAt then table.insert(out, "What the addon noted since the last reload reaches the helper then") end
  -- the helper runs (it writes the routes as the site has them; a reload loads them): the routes
  -- may be newer than those on show
  if FWCS_PLANS_WRITTEN then table.insert(out, "The helper has fetched routes from the site since; a reload loads them") end
  return out
end

-- whether a reload now would get in the way
local function Busy()
  if InCombatLockdown and InCombatLockdown() then return true end
  if UnitAffectingCombat and UnitAffectingCombat("player") then return true end
  if UnitIsDeadOrGhost and UnitIsDeadOrGhost("player") then return true end
  local sc = Scanner()
  if sc and (sc.Running() or sc.Open()) then return true end
  for _, name in ipairs({ "MerchantFrame", "TradeSkillFrame", "ProfessionsFrame", "CraftFrame" }) do
    local f = _G[name]
    if f and f.IsShown and f:IsShown() then return true end
  end
  return false
end

local function Build()
  box = CreateFrame("Frame", "ForeverWowCraftReload", UIParent, "BackdropTemplate")
  box:SetSize(560, 64)
  box:SetPoint("TOP", UIParent, "TOP", 0, -140)
  box:SetFrameStrata("DIALOG")
  if box.SetBackdrop then
    box:SetBackdrop({ bgFile = "Interface\\DialogFrame\\UI-DialogBox-Background", edgeFile = "Interface\\DialogFrame\\UI-DialogBox-Border",
                      tile = true, tileSize = 32, edgeSize = 24, insets = { left = 6, right = 6, top = 6, bottom = 6 } })
  end
  box:EnableMouse(true)
  box.title = box:CreateFontString(nil, "OVERLAY", "GameFontNormal")
  box.title:SetPoint("TOPLEFT", 14, -12)
  box.title:SetWidth(412)                    -- short of the buttons: the title ran under them; wide enough for its words
  box.title:SetJustifyH("LEFT")
  box.title:SetWordWrap(false)
  box.title:SetText("|cff" .. ns.BRAND.gold .. "ForeverWowCraft|r: reload to update addon data")
  box.why = box:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  box.why:SetPoint("TOPLEFT", box.title, "BOTTOMLEFT", 0, -4)
  box.why:SetWidth(412)
  box.why:SetJustifyH("LEFT")
  box.why:SetWordWrap(true)
  box.why:SetTextColor(0.78, 0.78, 0.78)      -- not the template's white: the words say what the reload does, softly
  -- a secure button with a macro of its own, /reload: the game lets no addon call ReloadUI
  -- on Forever's client (the box showed and the button did nothing, two players, 6 Nov 2026),
  -- but a macro run by a click of a secure button it reloads for. The box goes with the click
  box.now = CreateFrame("Button", "ForeverWowCraftReloadNow", box, "SecureActionButtonTemplate, UIPanelButtonTemplate")
  box.now:SetSize(100, 22)
  box.now:SetText("Reload now")
  box.now:SetPoint("TOPRIGHT", -12, -12)
  box.now:SetAttribute("type", "macro")
  box.now:SetAttribute("macrotext", "/reload")
  box.now:RegisterForClicks("AnyDown", "AnyUp")
  box.now:SetScript("PostClick", function() box:Hide() end)
  box.later = ns.Button(box, 56, "Later", "ForeverWowCraftReloadLater")
  box.later:SetPoint("TOPRIGHT", box.now, "BOTTOMRIGHT", 0, -2)
  box.later:SetScript("OnClick", function() box:Hide(); since, wait = time(), LATER end)
  box.off = CreateFrame("Button", "ForeverWowCraftReloadOff", box)
  box.off:SetSize(30, 20)
  box.off:SetPoint("RIGHT", box.later, "LEFT", -4, 0)
  box.off.text = box.off:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  box.off.text:SetPoint("CENTER")
  box.off.text:SetText("off")
  box.off:SetScript("OnClick", function() ns.RemindCommand("off") end)
  box.off:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_BOTTOM")
    GameTooltip:AddLine("No more reminders. Interface > AddOns > ForeverWowCraft, or /fwcs remind on, brings them back.", 1, 1, 1, true)
    GameTooltip:Show()
  end)
  box.off:SetScript("OnLeave", function() GameTooltip:Hide() end)
  box:Hide()
end

local function Show(reasons)
  if not box then Build() end
  box.why:SetText("Reloading the UI allows for addons to update the client with new data.")     -- the reasons decide when, not what is said
  if not box:IsShown() then
    box:Show()
    if PlaySound and SOUNDKIT and SOUNDKIT.IG_MAINMENU_OPEN then PlaySound(SOUNDKIT.IG_MAINMENU_OPEN, "Master") end
  end
end

-- every RETRY seconds: when the reminder is due, and nothing is in the way, and there is a
-- reason, the box; shown, it stays until a button is clicked, hiding while a fight is on
local function Check()
  if not Enabled() then if box then box:Hide() end return end
  if box and box:IsShown() then
    if Busy() then box:Hide(); since, wait = time(), 0 end     -- back as soon as the way is clear
    return
  end
  if time() < Due() or Busy() then return end
  local reasons = Reasons()
  if #reasons == 0 then since, wait = time(), nil; return end
  Show(reasons)
end

-- `quiet`: from the options page's box, which shows the switch itself: on and off said in chat
-- only when typed
function ns.RemindCommand(arg, quiet)
  local typed = tonumber(arg) or tonumber(tostring(arg or ""):match("^(%d+)%s*m"))        -- "15", "15m", "15 minutes"
  local minutes = SetMinutes(typed)
  if minutes then
    ns.Print("reload reminder: " .. Words(minutes)
      .. (minutes ~= typed and string.format(" (%d to %d minutes, in steps of %d)", MIN, MAX, STEP) or "")
      .. (Enabled() and "" or "; it is off (/fwcs remind on brings it back)"))
  elseif arg == "on" then
    Settings().remind = nil
    since, wait = time(), nil
    if not quiet then ns.Print("reload reminder on: " .. Words() .. ", when there is something to save or routes may have changed") end
  elseif arg == "off" then
    Settings().remind = false
    if box then box:Hide() end
    if not quiet then ns.Print("reload reminder off (/fwcs remind on brings it back)") end
  elseif arg == "now" then
    local reasons = Reasons()
    if #reasons == 0 then ns.Print("nothing a reload would change right now") else Show(reasons) end
  else
    ns.Print(string.format("reload reminder %s, %s: /fwcs remind on | off | now | <minutes, %d to %d>", Enabled() and "on" or "off", Words(), MIN, MAX))
  end
  if ns.options and ns.options.refresh then ns.options:refresh() end      -- the box and the slider on the options page
end

-- Every(): the interval in seconds, as it stands; Minutes, Words, SetMinutes and the ends are the options page's
ns.remind = { Check = Check, Enabled = Enabled, Reasons = Reasons, Every = Every, Minutes = Minutes, Words = Words,
              SetMinutes = SetMinutes, MIN = MIN, MAX = MAX, STEP = STEP }
if C_Timer and C_Timer.NewTicker then C_Timer.NewTicker(RETRY, Check) end
