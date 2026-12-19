-- A way in that is always in sight (1.9.0): the project's mark at the edge of the minimap.
-- A click opens or closes the /fwc window, a right-click turns the arrow on or off; dragged, it
-- goes round the minimap and stays where it was put (an angle, FWCS_DB.__ui.minimapAngle, so it
-- follows the minimap's size). The box "A button on the minimap" on the options page shows or
-- hides it (FWCS_DB.__ui.minimap, shown unless false). On a client with the addon compartment
-- (the .toc's AddonCompartmentFunc), the same two clicks are there too. Plain textures of the
-- game's own minimap buttons and no library.

local _, ns = ...
local DEFAULT_ANGLE = 210            -- degrees from the minimap's right, anticlockwise: low on its left
local button

local function Shown() return ns.Settings().minimap ~= false end

-- the button at its angle round the minimap, just outside its edge
local function Place()
  if not button then return end
  local angle = math.rad(tonumber(ns.Settings().minimapAngle) or DEFAULT_ANGLE)
  local r = (Minimap:GetWidth() or 140) / 2 + 10
  button:ClearAllPoints()
  button:SetPoint("CENTER", Minimap, "CENTER", math.cos(angle) * r, math.sin(angle) * r)
end

-- the angle of the cursor round the minimap's centre, while the button is dragged
local function Dragged()
  local mx, my = Minimap:GetCenter()
  local px, py = GetCursorPosition()
  local scale = Minimap:GetEffectiveScale()
  if not (mx and my and px and py and scale and scale > 0) then return end
  local atan2 = math.atan2 or atan2
  ns.Settings().minimapAngle = math.floor(math.deg(atan2(py / scale - my, px / scale - mx)) + 0.5)
  Place()
end

-- the arrow on or off, as the /fwc window's Arrow box and /fwcs arrow; quiet in chat (the arrow
-- itself, and the button's tooltip drawn again, show which)
local function ToggleArrow()
  ns.ArrowCommand(ns.Settings().arrow == false and "on" or "off", true)
  if ns.RefreshWindow then ns.RefreshWindow() end
end

local function Click(which)
  if which == "RightButton" then ToggleArrow() else ns.ToggleWindow() end
end

local function Tooltip(owner, anchor)
  GameTooltip:SetOwner(owner, anchor or "ANCHOR_LEFT")
  GameTooltip:AddLine("|cff" .. ns.BRAND.gold .. "ForeverWowCraft|r")
  GameTooltip:AddLine("Click: " .. (ns.WindowShown and ns.WindowShown() and "close" or "open") .. " the window of your routes (/fwc).", 1, 1, 1, true)
  GameTooltip:AddLine("Right-click: turn the arrow " .. (ns.Settings().arrow == false and "on." or "off."), 1, 1, 1, true)
  if owner == button then GameTooltip:AddLine("Drag it round the minimap to move it.", 0.7, 0.7, 0.7, true) end
  GameTooltip:Show()
end

local function Build()
  if button or not Minimap then return end
  button = CreateFrame("Button", "ForeverWowCraftMinimapButton", Minimap)
  button:SetSize(31, 31)
  button:SetFrameStrata("MEDIUM")
  button:SetFrameLevel(8)
  button:RegisterForClicks("LeftButtonUp", "RightButtonUp")
  button:RegisterForDrag("LeftButton")
  button:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")
  local back = button:CreateTexture(nil, "BACKGROUND")
  back:SetSize(20, 20)
  back:SetTexture("Interface\\Minimap\\UI-Minimap-Background")
  back:SetPoint("TOPLEFT", 7, -5)
  button.icon = button:CreateTexture(nil, "ARTWORK")
  button.icon:SetSize(19, 19)
  button.icon:SetTexture(ns.style and ns.style.MARK or "Interface\\AddOns\\ForeverWowCraftScanner\\icon")
  button.icon:SetPoint("TOPLEFT", 7, -6)
  local ring = button:CreateTexture(nil, "OVERLAY")
  ring:SetSize(53, 53)
  ring:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")
  ring:SetPoint("TOPLEFT", 0, 0)
  button:SetScript("OnClick", function(self, which)
    Click(which)
    if GameTooltip.IsOwned and GameTooltip:IsOwned(self) then Tooltip(self) end                  -- the tooltip says the switch as it is now
  end)
  button:SetScript("OnDragStart", function(self) self:SetScript("OnUpdate", Dragged); GameTooltip:Hide() end)
  button:SetScript("OnDragStop", function(self) self:SetScript("OnUpdate", nil); Place() end)
  button:SetScript("OnEnter", function(self) Tooltip(self) end)
  button:SetScript("OnLeave", GameTooltip_Hide)
  Place()
end

-- the button shown or hidden as the setting says
local function Apply()
  if Shown() then
    Build()
    if button then button:Show(); Place() end
  elseif button then
    button:Hide()
  end
end

-- the options page's box: on (true) or off (false)
function ns.MinimapCommand(on)
  if on == false then ns.Settings().minimap = false else ns.Settings().minimap = nil end
  Apply()
end
function ns.MinimapShown() return Shown() end
-- back at its first place (the options page's "Put things back where they were")
function ns.ResetMinimapButton()
  ns.Settings().minimapAngle = nil
  Place()
end

local frame = CreateFrame("Frame")
frame:RegisterEvent("PLAYER_LOGIN")
frame:SetScript("OnEvent", function() Apply() end)

-- the addon compartment (a client that has it calls these by the names in the .toc; one without it
-- reads nothing of them)
function ForeverWowCraft_OnAddonCompartmentClick(_, which) Click(which) end
function ForeverWowCraft_OnAddonCompartmentEnter(_, owner) if owner then Tooltip(owner, "ANCHOR_LEFT") end end
function ForeverWowCraft_OnAddonCompartmentLeave() GameTooltip:Hide() end
