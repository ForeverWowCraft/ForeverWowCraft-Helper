-- Pieces of the window the game does not have ready-made, or has differently by client.

local _, ns = ...

-- a standard button, with a name when something has to find it
local function Button(parent, width, text, name)
  local b = CreateFrame("Button", name, parent, "UIPanelButtonTemplate")
  b:SetSize(width, 22)
  b:SetText(text)
  return b
end
ns.Button = Button

-- A slider with two ends, which the game does not have: a track, a thumb at each end dragged
-- along it, the part between them filled. Values are whole skill points; the ends keep a
-- point apart. r.OnChanged(from, upto) is called when the mouse moves an end; r:Set does not.
local PAD = 8                                 -- the track's inset, so a thumb at an end is whole
local function RangeSlider(parent, width)
  local r = CreateFrame("Frame", "ForeverWowCraftRange", parent)
  r:SetSize(width, 20)
  r:EnableMouse(true)
  r.min, r.max, r.from, r.upto, r.dragging = 1, 2, 1, 2, false
  r.track = r:CreateTexture(nil, "BACKGROUND")
  r.track:SetPoint("LEFT", PAD, 0)
  r.track:SetPoint("RIGHT", -PAD, 0)
  r.track:SetHeight(4)
  r.track:SetColorTexture(0.25, 0.25, 0.3, 1)
  r.fill = r:CreateTexture(nil, "BORDER")
  r.fill:SetHeight(4)
  r.fill:SetColorTexture(0.2, 0.8, 1, 1)
  local function X(v) return PAD + (v - r.min) / math.max(1, r.max - r.min) * (width - 2 * PAD) end
  local function V(x) return r.min + (x - PAD) / (width - 2 * PAD) * math.max(1, r.max - r.min) end
  local function Under()                      -- the value under the mouse
    local x = GetCursorPosition() / r:GetEffectiveScale() - r:GetLeft()
    return V(x)
  end
  local function Thumb(which)
    local t = CreateFrame("Button", nil, r)
    t:SetSize(16, 16)
    t:SetFrameLevel(r:GetFrameLevel() + 2)
    t:SetNormalTexture("Interface\\Buttons\\UI-SliderBar-Button-Horizontal")
    t:SetHighlightTexture("Interface\\Buttons\\UI-SliderBar-Button-Horizontal", "ADD")
    t:SetScript("OnMouseDown", function() r.dragging = which end)
    t:SetScript("OnMouseUp", function() r.dragging = false end)
    return t
  end
  r.fromThumb, r.uptoThumb = Thumb("from"), Thumb("upto")
  function r:Draw()
    self.fromThumb:SetPoint("CENTER", self, "LEFT", X(self.from), 0)
    self.uptoThumb:SetPoint("CENTER", self, "LEFT", X(self.upto), 0)
    self.fill:SetPoint("LEFT", self, "LEFT", X(self.from), 0)
    self.fill:SetPoint("RIGHT", self, "LEFT", X(self.upto), 0)
    for _, box in ipairs({ { self.fromText, self.from }, { self.uptoText, self.upto } }) do
      if box[1] and not box[1]:HasFocus() then box[1]:SetText(box[2]) end     -- not under what is being typed
    end
  end
  function r:Set(min, max, from, upto)
    self.min, self.max, self.from, self.upto = min, max, from, upto
    self:Draw()
  end
  function r:Moved(which, value)              -- an end put at a value, by the mouse or by hand
    value = math.floor(value + 0.5)
    if which == "from" then value = math.max(self.min, math.min(value, self.upto - 1))
    else value = math.min(self.max, math.max(value, self.from + 1)) end
    if value == self[which] then return end
    self[which] = value
    self:Draw()
    if self.OnChanged then self.OnChanged(self.from, self.upto) end
  end
  r:SetScript("OnUpdate", function(self)
    if not self.dragging then return end
    if IsMouseButtonDown and not IsMouseButtonDown("LeftButton") then self.dragging = false return end
    self:Moved(self.dragging, Under())
  end)
  r:SetScript("OnMouseDown", function(self)   -- a click on the track: the nearer end comes to it
    local v = Under()
    self.dragging = math.abs(v - self.from) <= math.abs(v - self.upto) and "from" or "upto"
    self:Moved(self.dragging, v)
  end)
  r:SetScript("OnMouseUp", function(self) self.dragging = false end)
  r:SetScript("OnMouseWheel", function(self, delta)       -- the wheel moves the nearer end a point
    local v = Under()
    self:Moved(math.abs(v - self.from) <= math.abs(v - self.upto) and "from" or "upto",
      (math.abs(v - self.from) <= math.abs(v - self.upto) and self.from or self.upto) + delta)
  end)
  r:EnableMouseWheel(true)
  return r
end
ns.RangeSlider = RangeSlider

-- A slider with one end, for a setting kept in steps (how often the reload reminder comes, on
-- the options page): the pieces of the one above, so nothing a client may lack. Values go from
-- min to max a step at a time. s.OnChanged(value) is called when the mouse moves the thumb;
-- s:Set does not. No mouse wheel: the page it is on scrolls by the wheel.
local function StepSlider(parent, width, name)
  local s = CreateFrame("Frame", name, parent)
  s:SetSize(width, 20)
  s:EnableMouse(true)
  s.min, s.max, s.step, s.value, s.dragging = 0, 1, 1, 0, false
  s.track = s:CreateTexture(nil, "BACKGROUND")
  s.track:SetPoint("LEFT", PAD, 0)
  s.track:SetPoint("RIGHT", -PAD, 0)
  s.track:SetHeight(4)
  s.track:SetColorTexture(0.25, 0.25, 0.3, 1)
  s.fill = s:CreateTexture(nil, "BORDER")
  s.fill:SetHeight(4)
  s.fill:SetColorTexture(0.2, 0.8, 1, 1)
  local function X(v) return PAD + (v - s.min) / math.max(1, s.max - s.min) * (width - 2 * PAD) end
  local function Under()                      -- the value under the mouse
    local x = GetCursorPosition() / s:GetEffectiveScale() - s:GetLeft()
    return s.min + (x - PAD) / (width - 2 * PAD) * math.max(1, s.max - s.min)
  end
  s.thumb = CreateFrame("Button", nil, s)
  s.thumb:SetSize(16, 16)
  s.thumb:SetFrameLevel(s:GetFrameLevel() + 2)
  s.thumb:SetNormalTexture("Interface\\Buttons\\UI-SliderBar-Button-Horizontal")
  s.thumb:SetHighlightTexture("Interface\\Buttons\\UI-SliderBar-Button-Horizontal", "ADD")
  s.thumb:SetScript("OnMouseDown", function() s.dragging = true end)
  s.thumb:SetScript("OnMouseUp", function() s.dragging = false end)
  function s:Draw()
    self.thumb:SetPoint("CENTER", self, "LEFT", X(self.value), 0)
    self.fill:SetPoint("LEFT", self, "LEFT", PAD, 0)
    self.fill:SetPoint("RIGHT", self, "LEFT", X(self.value), 0)
  end
  function s:Set(min, max, step, value)
    self.min, self.max, self.step, self.value = min, max, step, value
    self:Draw()
  end
  function s:Moved(value)                     -- the thumb put at a value: the nearest step, within the ends
    value = self.min + math.floor((value - self.min) / self.step + 0.5) * self.step
    value = math.max(self.min, math.min(self.max, value))
    if value == self.value then return end
    self.value = value
    self:Draw()
    if self.OnChanged then self.OnChanged(value) end
  end
  s:SetScript("OnUpdate", function(self)
    if not self.dragging then return end
    if IsMouseButtonDown and not IsMouseButtonDown("LeftButton") then self.dragging = false return end
    self:Moved(Under())
  end)
  s:SetScript("OnMouseDown", function(self)   -- a click on the track: the thumb comes to it
    self.dragging = true
    self:Moved(Under())
  end)
  s:SetScript("OnMouseUp", function(self) self.dragging = false end)
  return s
end
ns.StepSlider = StepSlider
