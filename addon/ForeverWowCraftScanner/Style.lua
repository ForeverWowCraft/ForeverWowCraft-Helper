-- The look every window of ours shares (docs/brand.md): navy frames with a thin gold-deep
-- border and a title bar, a gold button for the one thing to do, ghost buttons for the rest,
-- small capital labels over each part, item icons framed in their quality's colour, thin
-- progress bars. Only plain textures, backdrops and the game's stock fonts: nothing a client
-- of the three in the .toc may lack. Exported as ns.style.

local _, ns = ...
local B = ns.BRAND
local S = {}
ns.style = S

local WHITE = "Interface\\Buttons\\WHITE8X8"      -- a plain white square: any colour by SetColorTexture or the backdrop's colour
local MARK = "Interface\\AddOns\\ForeverWowCraftScanner\\icon"
local QUESTION = "Interface\\Icons\\INV_Misc_QuestionMark"
S.WHITE, S.MARK, S.QUESTION = WHITE, MARK, QUESTION

-- the colours as hex (for "|cff..") and as 0-1 triples (for textures). `muted` (grey-blue
-- secondary text) and `green` (done, money back) are the mock-ups' own, beside the palette
S.HEX = { gold = B.gold, goldLight = B.goldLight, goldDeep = B.goldDeep, steel = B.steelFace, steelLight = B.steelLight,
          steelDeep = B.steelDeep, navy = B.navy, panel = B.panel, ink = B.ink, muted = "9fb0cf", green = "3ddc4b",
          white = "ffffff", red = "ff6060" }
local function RGB(hex) return tonumber(hex:sub(1, 2), 16) / 255, tonumber(hex:sub(3, 4), 16) / 255, tonumber(hex:sub(5, 6), 16) / 255 end
S.RGB = RGB
S.C = {}
for name, hex in pairs(S.HEX) do S.C[name] = { RGB(hex) } end

-- text in a colour of the palette: S.Paint("Done", "green")
function S.Paint(text, colour) return "|cff" .. S.HEX[colour] .. text .. "|r" end

-- a backdrop of one colour with a one-pixel border of another (names of S.C), on a frame made
-- with "BackdropTemplate"
function S.Backdrop(f, bg, border, alpha)
  f:SetBackdrop({ bgFile = WHITE, edgeFile = WHITE, edgeSize = 1, insets = { left = 1, right = 1, top = 1, bottom = 1 } })
  local c = S.C[bg or "navy"]
  f:SetBackdropColor(c[1], c[2], c[3], alpha or 1)
  local e = S.C[border or "goldDeep"]
  f:SetBackdropBorderColor(e[1], e[2], e[3], 1)
end

-- a flat texture filling `f` (or set later by points), in a palette colour
function S.Fill(f, colour, layer, alpha)
  local t = f:CreateTexture(nil, layer or "BACKGROUND")
  local c = S.C[colour]
  t:SetColorTexture(c[1], c[2], c[3], alpha or 1)
  return t
end

-- a font string in a stock font, coloured from the palette
function S.Text(parent, font, colour, layer)
  local fs = parent:CreateFontString(nil, layer or "OVERLAY", font or "GameFontHighlightSmall")
  if colour then local c = S.C[colour]; fs:SetTextColor(c[1], c[2], c[3]) end
  fs:SetJustifyH("LEFT")
  return fs
end

-- the small capital heading over a part of a window: "YOUR PROFESSIONS"
function S.Label(parent, text)
  local fs = S.Text(parent, "GameFontNormalSmall", "muted")
  fs:SetText(text:upper())
  return fs
end

-- A button of ours. kind: "primary" (gold, ink text: the one thing to do), "ghost" (no fill, a
-- steel border, light text: everything else), "toggle" (a ghost that fills gold when on, for a
-- choice of two or three), "tab" (text with a gold line under it when on). The label is the
-- button's own font string, so SetText and GetText are the game's. `template`: more templates
-- before the backdrop's ("SecureActionButtonTemplate" for a button that runs a macro).
function S.Button(parent, width, height, text, name, kind, template)
  kind = kind or "ghost"
  local b = CreateFrame("Button", name, parent, template and (template .. ", BackdropTemplate") or "BackdropTemplate")
  b:SetSize(width, height or 22)
  b.kind = kind
  local fs = b:CreateFontString(nil, "OVERLAY", kind == "primary" and "GameFontNormal" or "GameFontHighlightSmall")
  fs:SetPoint("CENTER", 0, 0)
  b:SetFontString(fs)
  b.label = fs
  if kind == "tab" then
    b.line = S.Fill(b, "gold", "ARTWORK")
    b.line:SetPoint("BOTTOMLEFT", 0, 0)
    b.line:SetPoint("BOTTOMRIGHT", 0, 0)
    b.line:SetHeight(2)
  end
  b:SetHighlightTexture(WHITE, "ADD")
  local h = b:GetHighlightTexture()
  if type(h) == "table" then h:SetVertexColor(1, 1, 1, 0.08) end
  b:SetText(text or "")
  S.SetOn(b, false)
  return b
end

-- a button's look for on (picked, lit) or off
function S.SetOn(b, on)
  b.on = on and true or false
  local kind, fill, border, ink = b.kind, nil, nil, "steelLight"
  if kind == "primary" then fill, border, ink = "gold", "goldDeep", "ink"
  elseif kind == "toggle" then
    if on then fill, border, ink = "gold", "goldDeep", "ink" else border = "steel" end
  elseif kind == "tab" then ink = on and "gold" or "muted"
  else border = on and "gold" or "steel" end
  if kind == "tab" then
    b:SetBackdrop(nil)
    if on then b.line:Show() else b.line:Hide() end
  else
    S.Backdrop(b, fill or "navy", border, fill and 1 or 0)
  end
  local c = S.C[ink]
  b.label:SetTextColor(c[1], c[2], c[3])
end

-- a button usable or not: greyed when not
function S.Enable(b, on)
  if on then b:Enable(); b:SetAlpha(1) else b:Disable(); b:SetAlpha(0.45) end
end

-- the frame every window of ours has: navy, a gold-deep border, a title bar with the name in
-- gold, a line in light steel beside it (f.sub), and a close X. Returns the bar; f.close is the X
function S.Window(f, title, barHeight)
  barHeight = barHeight or 34
  S.Backdrop(f, "navy", "goldDeep", 0.97)
  local bar = CreateFrame("Frame", nil, f)
  bar:SetPoint("TOPLEFT", 1, -1)
  bar:SetPoint("TOPRIGHT", -1, -1)
  bar:SetHeight(barHeight)
  S.Fill(bar, "navy"):SetAllPoints()
  local line = S.Fill(bar, "goldDeep", "BORDER")
  line:SetPoint("BOTTOMLEFT", 0, 0)
  line:SetPoint("BOTTOMRIGHT", 0, 0)
  line:SetHeight(1)
  f.title = S.Text(bar, "GameFontNormalLarge", "gold")
  f.title:SetPoint("LEFT", 14, 0)
  f.title:SetText(title)
  f.sub = S.Text(bar, "GameFontHighlightSmall", "muted")
  f.sub:SetPoint("LEFT", f.title, "RIGHT", 12, 0)
  f.close = S.Button(bar, 24, 20, "X", nil, "ghost")
  f.close:SetPoint("RIGHT", -10, 0)
  f.close:SetScript("OnClick", function() f:Hide() end)
  f.bar = bar
  return bar
end

-- ================================================================ items
-- the icon of an item, by whatever the client has; nil when it cannot say
function S.ItemIcon(item)
  if not item then return nil end
  for _, get in ipairs({ C_Item and C_Item.GetItemIconByID or false, GetItemIcon or false }) do
    if get then
      local ok, icon = pcall(get, item)
      if ok and icon then return icon end
    end
  end
  local instant = C_Item and C_Item.GetItemInfoInstant or GetItemInfoInstant
  if instant then
    local ok, _, _, _, _, icon = pcall(instant, item)
    if ok and icon then return icon end
  end
  return nil
end

-- an item's quality (0 grey to 5 orange), or nil until the client has the item
function S.ItemQuality(item)
  if not item then return nil end
  if C_Item and C_Item.GetItemQualityByID then
    local ok, q = pcall(C_Item.GetItemQualityByID, item)
    if ok and type(q) == "number" then return q end
  end
  local info = C_Item and C_Item.GetItemInfo or GetItemInfo
  if info then
    local ok, _, _, q = pcall(info, item)
    if ok and type(q) == "number" then return q end
  end
  return nil
end

local QUALITY = { [0] = "9d9d9d", [1] = "ffffff", [2] = "1eff00", [3] = "0070dd", [4] = "a335ee", [5] = "ff8000" }
-- a quality's colour as a 0-1 triple: the game's own table where it has one
function S.QualityColour(q)
  local c = q and type(ITEM_QUALITY_COLORS) == "table" and ITEM_QUALITY_COLORS[q]
  if type(c) == "table" and c.r then return c.r, c.g, c.b end
  if q and QUALITY[q] then return RGB(QUALITY[q]) end
  return RGB(S.HEX.steel)                                   -- not known yet: the frame's own steel
end

-- a square for an item's icon, framed in its quality's colour: tile:SetItem(id) (an item not yet
-- known to the client gets a question mark and a steel frame, and its icon at the next draw),
-- tile:SetMark(texture) for anything else
function S.ItemTile(parent, size)
  local t = CreateFrame("Frame", nil, parent, "BackdropTemplate")
  t:SetSize(size, size)
  S.Backdrop(t, "ink", "steel")
  t.icon = t:CreateTexture(nil, "ARTWORK")
  t.icon:SetPoint("TOPLEFT", 2, -2)
  t.icon:SetPoint("BOTTOMRIGHT", -2, 2)
  t.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)              -- the icon art's own rim cut off: the frame is ours
  function t:SetItem(item)
    self.icon:SetTexture(S.ItemIcon(item) or QUESTION)
    self:SetBackdropBorderColor(S.QualityColour(S.ItemQuality(item)))
  end
  function t:SetMark(texture)
    self.icon:SetTexture(texture or MARK)
    local c = S.C.goldDeep
    self:SetBackdropBorderColor(c[1], c[2], c[3], 1)
  end
  return t
end

-- ================================================================ bars
-- a thin bar: a steel-deep track and a fill from the left, bar:SetValue(0 to 1)
function S.Bar(parent, width, height, colour)
  local bar = CreateFrame("Frame", nil, parent)
  bar:SetSize(width, height or 4)
  bar.w = width
  S.Fill(bar, "steelDeep"):SetAllPoints()
  bar.fill = S.Fill(bar, colour or "steel", "ARTWORK")
  bar.fill:SetPoint("TOPLEFT", 0, 0)
  bar.fill:SetPoint("BOTTOMLEFT", 0, 0)
  function bar:SetValue(v)
    v = math.max(0, math.min(1, tonumber(v) or 0))
    if v <= 0 then self.fill:Hide() else self.fill:Show(); self.fill:SetWidth(math.max(1, v * self.w)) end
  end
  bar:SetValue(0)
  return bar
end
