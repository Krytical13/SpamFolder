"""Loads SpamFolder.lua with stand-ins for the game and checks what the filter hides and where it lists the hidden lines.

usage: python -I -X utf8 tests/test_once.py
Three chat set-ups (Chattynator with its Spam tab, Chattynator without it, the game's own chat windows), then the
counts, the reset, the switches per chat type, the player's own list, the minimap button and the options page.
"""
import pathlib
import sys

from lupa.lua51 import LuaRuntime

ADDON = pathlib.Path(__file__).resolve().parent.parent / "SpamFolder"
TOC = (ADDON / "SpamFolder.toc").read_text(encoding="utf-8")
FILES = [line.strip() for line in TOC.splitlines() if line.strip() and not line.startswith("#")]
SOURCES = [(name, (ADDON / name).read_text(encoding="utf-8")) for name in FILES]

STUBS = """
now, filters, frames, printed, secret, group, later, sent = 1000, {}, {}, {}, {}, {}, {}, {}
combat, refreshes, active_box = false, 0, nil
tab_filters, invalidated = {}, {}
menus, rows, settings, opened, cursor = {}, {}, {}, nil, { 0, 0 }
function GetTime() return now end
clock, popups, reloaded, NS = 1000000, {}, false, {}
function time() return clock end
date, tinsert, UISpecialFrames = os.date, table.insert, {}
StaticPopupDialogs = {}
visible = {}
function StaticPopup_Show(name) popups[#popups + 1] = name visible[name] = true end
function StaticPopup_Hide(name) visible[name] = nil end
function StaticPopup_Visible(name) return visible[name] end
function ReloadUI() reloaded = true end
C_AddOns = { GetAddOnMetadata = function(_, field) return field == "Version" and "9.9.9" or "https://example.test/spam-folder" end }
function ButtonFrameTemplate_HidePortrait() end
function CreateDataProvider(list) return list end
function CreateScrollBoxListLinearView() -- fill is the newest list's way to fill a row; each list keeps its own as view.fill
  local view = { SetElementExtent = function() end }
  function view:SetElementInitializer(kind, fn) row_kind, fill = kind, fn self.kind, self.fill = kind, fn end
  return view
end
ScrollUtil = { InitScrollBoxListWithScrollBar = function(list, bar, view) list.view = view end }
function UnitGUID() return "Player-1-Me" end
function InCombatLockdown() return combat end
function GetCursorPosition() return cursor[1], cursor[2] end
function strtrim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
function print(s) printed[#printed + 1] = s end
function Ambiguate(name) return (name:gsub("%-.*", "")) end
function GetPlayerInfoByGUID(guid) if guid == "Player-1-Mage" then return "Mage", "MAGE" end end
RAID_CLASS_COLORS = { MAGE = { colorStr = "ff3fc7eb" } }
ChatTypeInfo = { SAY = { r = 1, g = 1, b = 1 }, YELL = { r = 1, g = 0.25, b = 0.25 }, CHANNEL2 = { r = 1, g = 0.75, b = 0.75 } }
function canaccessvalue(value) return not secret[value] end -- the game's looks at one value only
said = {} -- every chat line by its number, as the game can give it back
C_ChatInfo = {
  GetChatLineText = function(id) return said[id] and said[id].text end,
  GetChatLineSenderGUID = function(id) return said[id] and said[id].guid end,
  GetChatLineSenderName = function(id) return said[id] and said[id].name end,
}
C_PartyInfo = { IsGUIDInGroup = function(guid) return group[guid] or false end }
C_Timer = { After = function(_, fn) later[#later + 1] = fn end }
ChatFrameUtil = {
  AddMessageEventFilter = function(event, fn) filters[event] = fn end,
  SetLastActiveWindow = function(box) active_box = box end,
}
told, context = {}, nil -- whispers started, and the last menu opened on something
function ChatFrameUtil.SendTell(name) told[#told + 1] = name end
MenuUtil = { CreateContextMenu = function(owner, generator)
  local root = { entries = {} }
  function root:CreateTitle(text) self.entries[#self.entries + 1] = { kind = "title", text = text } end
  function root:CreateButton(text, click) self.entries[#self.entries + 1] = { kind = "button", text = text, click = click } end
  function root:CreateDivider() self.entries[#self.entries + 1] = { kind = "divider" } end
  generator(owner, root)
  context = { owner = owner, entries = root.entries }
end }
modifier = false -- whether Shift, Ctrl or Alt is held
function IsModifierKeyDown() return modifier end
SlashCmdList = {}

-- Frames, buttons and textures: what the addon reads back is kept, every other call does nothing.
local function widget(kind, name, parent)
  local f = { kind = kind, name = name, parent = parent, scripts = {}, shown = true, points = {} }
  function f:SetScript(what, fn) self.scripts[what] = fn if what == "OnEvent" then self.handler = fn end end
  function f:Show() self.shown = true end
  function f:Hide() self.shown = false end
  function f:IsShown() return self.shown end
  function f:GetWidth() return self.w or 140 end
  function f:GetHeight() return self.h or 140 end
  function f:SetSize(w, h) self.w, self.h = w, h end
  function f:SetWidth(w) self.w = w end
  function f:SetHeight(h) self.h = h end
  function f:SetResizable(on) self.resizable = on end
  function f:SetResizeBounds(...) self.bounds = { ... } end
  function f:StartSizing(corner) self.sizing = corner end
  function f:StopMovingOrSizing() self.sizing = nil end
  function f:GetPoint(index) local p = self.points[index] if p then return p.point, p.to, p.at, p.x, p.y end end
  function f:GetCenter() return 500, 500 end
  function f:GetEffectiveScale() return 1 end
  function f:ClearAllPoints() self.points = {} end
  function f:SetPoint(point, to, at, x, y) self.points[#self.points + 1] = { point = point, to = to, at = at, x = x, y = y } end
  function f:CreateTexture() return widget("Texture") end
  function f:CreateFontString() return widget("FontString") end
  function f:SetDesaturated(on) self.grey = on end
  function f:HookScript(what, fn) self.scripts[what] = fn end
  function f:SetFrameStrata(strata) self.strata = strata end
  function f:SetShown(shown) self.shown = shown and true or false end
  function f:SetText(text) self.text = text end
  function f:GetText() return self.text end
  function f:SetChecked(checked) self.checked = checked end
  function f:GetChecked() return self.checked end
  function f:SetDataProvider(list) self.rows = list end
  function f:SetHyperlinksEnabled(on) self.links = on end
  function f:RegisterForClicks(...) self.clicks = { ... } end
  function f:IsMouseOver() return self.over end
  function f:SetEnabled(on) self.enabled = on and true or false end
  function f:ForEachFrame(fn) for _, row in ipairs(self.live or {}) do fn(row) end end
  -- a call the stand-in does not know does nothing; a field it does not have is nil
  return setmetatable(f, { __index = function(_, key)
    if type(key) == "string" and key:match("^%u") then return function() end end
  end })
end
UIParent = widget("Frame", "UIParent")
function CreateFrame(kind, name, parent)
  local f = widget(kind, name, parent)
  if kind == "CheckButton" then f.Text = widget("FontString") end
  if name then _G[name] = f end
  frames[#frames + 1] = f
  return f
end
Minimap = widget("Frame", "Minimap")
SettingsPanel = widget("Frame", "SettingsPanel") -- the game's options window
SettingsPanel.shown = false
function HideUIPanel(frame) frame:Hide() end
GameTooltip = { lines = {} }
function GameTooltip:SetOwner(owner, anchor) self.owner, self.anchor, self.link, self.lines = owner, anchor, nil, {} end
function GameTooltip:SetHyperlink(link) if link == "item:0" then error("not a link the tooltip knows") end self.link = link end
refs = {} -- what was handed to the game's own handling of a clicked link
function SetItemRef(link, text, button) refs[#refs + 1] = { link, text, button } end
function GameTooltip:GetOwner() return self.owner end
function GameTooltip:SetText(text) self.lines[#self.lines + 1] = text end
function GameTooltip:AddLine(text) self.lines[#self.lines + 1] = text end
function GameTooltip:Show() end
function GameTooltip:Hide() self.owner = nil end

-- The menu of a name clicked in chat: menu(name, line number) returns what addons added to it.
Menu = { ModifyMenu = function(tag, fn) menus[tag] = fn end }
function menu(name, line, kind)
  local out, root = {}, {}
  function root:CreateDivider() out[#out + 1] = { kind = "divider" } end
  function root:CreateTitle(text) out[#out + 1] = { kind = "title", text = text } end
  function root:CreateButton(text, click) out[#out + 1] = { kind = "button", text = text, click = click } end
  menus.MENU_UNIT_FRIEND(nil, root, { name = name, lineID = line, chatType = kind })
  return out
end

-- The game's settings page: rows holds what the addon put on its page, in order.
Settings = { VarType = { Boolean = "boolean", Number = "number" } }
function Settings.RegisterVerticalLayoutCategory(name)
  return { name = name, GetID = function() return 77 end }, { AddInitializer = function(_, row) rows[#rows + 1] = row end }
end
function Settings.RegisterProxySetting(category, variable, kind, name, default, get, set)
  local setting = { variable = variable, name = name }
  function setting:GetValue() return get() end
  function setting:SetValue(value) set(value) end
  settings[variable] = setting
  return setting
end
function Settings.CreateCheckbox(category, setting, tooltip)
  rows[#rows + 1] = { kind = "checkbox", name = setting.name, setting = setting, tooltip = tooltip }
end
function Settings.CreateSliderOptions(low, high, step) return { low = low, high = high, step = step } end
function Settings.CreateSlider(category, setting, options, tooltip)
  rows[#rows + 1] = { kind = "slider", name = setting.name, setting = setting, tooltip = tooltip }
end
function Settings.CreateControlTextContainer()
  local data = {}
  return { Add = function(_, value, label) data[#data + 1] = { value = value, label = label } end, GetData = function() return data end }
end
function Settings.CreateDropdown(category, setting, options, tooltip)
  rows[#rows + 1] = { kind = "dropdown", name = setting.name, setting = setting, tooltip = tooltip, options = options }
end
function Settings.RegisterAddOnCategory(category) registered = category.name end
function Settings.OpenToCategory(id) opened = id end
function CreateSettingsListSectionHeaderInitializer(text) return { kind = "header", name = text } end
function CreateSettingsButtonInitializer(name, text, click, tooltip, tags)
  assert(tags ~= nil)
  return { kind = "button", name = name, text = text, click = click, tooltip = tooltip }
end

function run()
  while #later > 0 do
    local batch = later
    later = {}
    for _, fn in ipairs(batch) do fn() end
  end
end
function fire(event, ...)
  for _, f in ipairs(frames) do if f.handler then f.handler(f, event, ...) end end
  run()
end
loaded = {}
function load(name, source)
  loaded[#loaded + 1] = { name, source }
  assert(loadstring(source, name))("SpamFolder", NS)
end
function start()
  fire("ADDON_LOADED", "SpamFolder")
  fire("PLAYER_LOGIN")
  fire("PLAYER_ENTERING_WORLD", not reloading, reloading or false) -- set reloading for a /reload instead of a login
  -- the line the addon writes at the top of its tab is taken away again, so the checks count hidden lines only
  first_lines = { sent = sent }
  sent = {}
  for i = 1, 10 do
    local f = _G["ChatFrame" .. i]
    if f and f.lines then first_lines[i] = f.lines f.lines = {} end
  end
end
-- The game going through a reload (or a logout and login): the addon is loaded afresh, its saved settings stay.
-- timer is what the game's own timer reads afterwards (it starts again with the game); clock_then is the time of day
-- when the player is back, for a break between logout and login.
function again(as_reload, timer, clock_then)
  fire("PLAYER_LOGOUT")
  if timer then now = timer end
  if clock_then then clock = clock_then end
  frames, filters, menus, rows, settings, later, NS = {}, {}, {}, {}, {}, {}, {}
  reloading = as_reload
  local files = loaded
  loaded = {}
  for _, f in ipairs(files) do load(f[1], f[2]) end
  start()
end
function chat(kind, text, sender, line, flag)
  local event = "CHAT_MSG_" .. kind
  said[line] = { text = text, guid = "Player-1-" .. sender, name = sender }
  local hide = filters[event](nil, event, text, sender, "", "2. Trade - City", sender, flag or "", 2, 2, "Trade", 0, line,
    "Player-1-" .. sender)
  run()
  return hide and true or false
end
function slash(text) SlashCmdList.SPAMFOLDER(text) run() return printed[#printed] end

-- Chattynator: its settings, and the calls other addons may use.
function chattynator(windows)
  CHATTYNATOR_CURRENT_PROFILE = "DEFAULT"
  CHATTYNATOR_CONFIG = { Profiles = { DEFAULT = { windows = windows } } }
  Chattynator = { API = {
    GetWindowsAndTabs = function()
      local out = {}
      for i, w in ipairs(CHATTYNATOR_CONFIG.Profiles.DEFAULT.windows) do
        out[i] = {}
        for j, t in ipairs(w.tabs) do out[i][j] = t.name end
      end
      return out
    end,
    AddMessageToWindowAndTab = function(w, t, line, r, g, b) sent[#sent + 1] = { w = w, t = t, line = line, r = r, g = g, b = b } end,
    AddFilter = function(fn, w, t) refreshes = refreshes + 1 tab_filters[w .. "_" .. t] = fn end,
    RemoveFilter = function(fn, w, t)
      refreshes = refreshes + 1
      if tab_filters[w .. "_" .. t] == fn then tab_filters[w .. "_" .. t] = nil end
    end,
    InvalidateMessage = function(id) invalidated[#invalidated + 1] = id end,
  } }
end
function tab(name, extra)
  local t = { name = name, groups = {}, channels = {}, addons = {}, filters = {}, whispersTemp = {}, isTemporary = false,
    backgroundColor = "1a1a1a", tabColor = "06a1ff" }
  for k, v in pairs(extra or {}) do t[k] = v end
  return t
end
function tabs() return CHATTYNATOR_CONFIG.Profiles.DEFAULT.windows[1].tabs end

-- The game's own chat windows: "stored" is what the game keeps per window, the frames are what is on screen, and
-- rebuild() is the game setting its frames up from the stored settings, as it does at login and on /reload.
function game_windows(free)
  stored, look = {}, {}
  for i = 1, 10 do
    local f = { id = i, lines = {} }
    function f:AddMessage(line, r, g, b) self.lines[#self.lines + 1] = { line = line, r = r, g = g, b = b } end
    function f:RemoveMessagesByPredicate(gone)
      local kept = {}
      for _, l in ipairs(self.lines) do
        if not gone(l.line, l.r, l.g, l.b) then kept[#kept + 1] = l end
      end
      self.lines = kept
    end
    function f:IsShown() return self.shown or false end
    _G["ChatFrame" .. i] = f
    stored[i] = { name = free == false and "Tab" or "", shown = free == false, groups = {}, channels = {} }
  end
  stored[1] = { name = "General", shown = true, docked = 1, groups = { "SAY" }, channels = {} }
  stored[2] = { name = "Combat Log", shown = false, docked = 2, groups = {}, channels = {} }
  stored[3].groups, stored[3].channels = { "SAY", "YELL" }, { "General", 1, "Trade", 2 }
  DEFAULT_CHATFRAME_COLOR, DEFAULT_CHATFRAME_ALPHA = { r = 0, g = 0, b = 0 }, 0.25
  C_ChatInfo.GetNumReservedChatWindows = function() return 2 end
  function GetChatWindowInfo(i) local w = stored[i] return w.name, w.size or 0, 0, 0, 0, 0, w.shown, false, w.docked, w.still end
  function SetChatWindowName(i, name) stored[i].name = name end
  function SetChatWindowShown(i, shown) stored[i].shown = shown end
  function SetChatWindowDocked(i, place) stored[i].docked = place end
  function SetChatWindowColor(i, r, g, b) look[i] = (look[i] or "") .. "colour " end
  function SetChatWindowAlpha(i, a) look[i] = (look[i] or "") .. "alpha " .. a .. " " end
  function SetChatWindowLocked(i, locked) look[i] = (look[i] or "") .. "locked " .. tostring(locked) end
  function GetChatWindowMessages(i) return unpack(stored[i].groups) end
  function RemoveChatWindowMessages(i, group)
    for k, v in ipairs(stored[i].groups) do if v == group then table.remove(stored[i].groups, k) break end end
  end
  function GetChatWindowChannels(i) return unpack(stored[i].channels) end
  function RemoveChatWindowChannel(i, name)
    for k = 1, #stored[i].channels, 2 do
      if stored[i].channels[k] == name then table.remove(stored[i].channels, k) table.remove(stored[i].channels, k) break end
    end
  end
  function rebuild()
    for i = 1, 10 do
      local f, w = _G["ChatFrame" .. i], stored[i]
      f.isDocked = w.docked and 1 or nil
      f.shown = w.shown and not w.docked
    end
  end
  function close(i) stored[i] = { name = "", shown = false, groups = {}, channels = {} } rebuild() end
  function GetCVar(name) if name == "showTimestamps" then return "%H:%M " end end
  TimeUtil = { BetterDate = function() return "12:00 " end } -- there is no global BetterDate in the game
  rebuild()
end
"""

failures = []
AD = "WTS [Enchanting] your mats, tips appreciated"
AD_START = "WTS [Enchanting] your mats, tips..."
WITH_TAB = 'chattynator({ { tabs = { tab("GENERAL"), tab("Spam", { addons = { SpamFolder = true } }) } } })'


def check(name, got, want):
    if got != want:
        failures.append(f"{name}: got {got!r}, want {want!r}")


def note(times):
    """The grey words after a listed line."""
    return f" |cff8c8c8c(sent {times} times)|r"


def fresh(setup):
    lua = LuaRuntime(encoding="utf-8")
    lua.execute(STUBS)
    lua.execute(setup)
    g = lua.globals()
    for name, source in SOURCES:
        g.load(name, source)
    g.start()
    return lua, g


def with_spam_tab():
    """Chattynator that already has the tab: what is hidden, and what is listed."""
    lua, g = fresh('chattynator({ { tabs = { tab("GENERAL", { invert = true }), tab("GUILD"),'
                   ' tab("COMBAT_LOG", { custom = "combat_log" }), tab("Spam", { addons = { SpamFolder = true } }) } } })')

    def at(minutes):
        g.now = 1000 + minutes * 60

    check("filters", sorted(g.filters.keys()), ["CHAT_MSG_CHANNEL", "CHAT_MSG_EMOTE", "CHAT_MSG_SAY", "CHAT_MSG_YELL"])
    check("saved settings", (g.SpamFolderDB.enabled, g.SpamFolderDB.minutes, g.SpamFolderDB.list), (True, 30, True))
    check("existing tab left alone", (len(g.tabs()), g.refreshes), (4, 0))
    check("existing tab noted", g.SpamFolderDB.madeTabs["chattynator:DEFAULT"], True)

    check("first time shown", g.chat("CHANNEL", AD, "Seller", 1), False)
    at(1)
    check("repeat hidden", g.chat("CHANNEL", AD, "Seller", 2), True)
    check("listed in the Spam tab", (g.sent[1].w, g.sent[1].t, g.sent[1].line),
          (1, 4, "[2. Trade - City] |Hplayer:Seller:2:CHANNEL:2|h[Seller]|h: " + AD + note(2)))
    check("with the channel colour", (g.sent[1].r, g.sent[1].g, g.sent[1].b), (1, 0.75, 0.75))
    check("same line asked again, shown", g.chat("CHANNEL", AD, "Seller", 1), False)
    check("same line asked again, hidden", g.chat("CHANNEL", AD, "Seller", 2), True)
    check("asked again is not listed twice", len(g.sent), 1)
    check("another player, same text", g.chat("CHANNEL", AD, "Other", 3), False)
    check("other chat type, other case and spacing",
          g.chat("YELL", "  wts [enchanting]  YOUR mats, tips appreciated ", "Seller", 4), True)
    check("yell wording", g.sent[2].line,
          "|Hplayer:Seller:4:YELL:|h[Seller]|h yells:   wts [enchanting]  YOUR mats, tips appreciated " + note(3))
    check("a different line by the same player", g.chat("CHANNEL", AD + "!", "Seller", 5), False)
    at(29)
    check("still inside the 30 minutes", g.chat("SAY", AD, "Seller", 6), True)
    at(31)
    check("30 minutes after it was shown", g.chat("CHANNEL", AD, "Seller", 7), False)
    at(32)
    check("and hidden again after that", g.chat("CHANNEL", AD, "Seller", 8), True)

    check("short line", (g.chat("SAY", "ty", "Polite", 10), g.chat("SAY", "ty", "Polite", 11)), (False, False))
    check("eleven characters", (g.chat("SAY", "thank you!!", "Polite", 12), g.chat("SAY", "thank you!!", "Polite", 13)),
          (False, False))
    check("own line", (g.chat("YELL", AD, "Me", 14), g.chat("YELL", AD, "Me", 15)), (False, False))
    g.group["Player-1-Tank"] = True
    check("group member", (g.chat("SAY", "wait for mana please", "Tank", 16), g.chat("SAY", "wait for mana please", "Tank", 17)),
          (False, False))
    check("game master", (g.chat("SAY", AD, "Gm", 18, "GM"), g.chat("SAY", AD, "Gm", 19, "GM")), (False, False))
    check("no line number", (g.chat("SAY", AD, "Zero", 0), g.chat("SAY", AD, "Zero", 0)), (False, False))
    g.chat("YELL", "LFM Deadmines need tank", "Mage", 20)
    check("class colour: hidden", g.chat("YELL", "LFM Deadmines need tank", "Mage", 21), True)
    check("class colour", g.sent[len(g.sent)].line,
          "|Hplayer:Mage:21:YELL:|h|cff3fc7eb[Mage]|r|h yells: LFM Deadmines need tank" + note(2))
    g.chat("SAY", "selling ports to every city", "Far-Realm", 24)
    check("other realm: hidden", g.chat("SAY", "selling ports to every city", "Far-Realm", 25), True)
    check("other realm: short name", g.sent[len(g.sent)].line,
          "|Hplayer:Far-Realm:25:SAY:|h[Far]|h says: selling ports to every city" + note(2))
    g.chat("SAY", "a secret line of chat", "Hidden", 22)
    g.secret["a secret line of chat"] = True
    check("unreadable text", g.chat("SAY", "a secret line of chat", "Hidden", 23), False)

    check("status", "on.  A repeated line stays hidden for 30 minutes" in g.slash("status"), True)
    check("status names the tab", "listed in the chat tab named Spam" in g.slash("status"), True)
    check("off", ("Spam Folder: off" in g.slash("off"), g.chat("CHANNEL", AD, "Seller", 32)), (True, False))
    check("on", ("Spam Folder: on" in g.slash("on"), g.chat("CHANNEL", AD, "Seller", 33)), (True, True))
    check("minutes", ("for 10 minutes" in g.slash("10"), g.SpamFolderDB.minutes), (True, 10))
    at(44)
    check("eleven minutes later with 10 set", g.chat("CHANNEL", AD, "Seller", 34), False)
    check("minutes kept in range", ("for 5 minutes" in g.slash("1"), "for 30 days" in g.slash("99999")), (True, True))
    check("said in hours and days where that fits", ("for 90 minutes" in g.slash("90"), "for 1 day" in g.slash("1440"),
          "for 4 hours" in g.slash("240")), (True, True, True))

    count = len(g.sent)
    g.SpamFolderDB.list = False
    at(45)
    check("listing off: still hidden", g.chat("CHANNEL", AD, "Seller", 35), True)
    check("listing off: nothing listed", len(g.sent), count)
    check("listing off: status", "not listed anywhere" in g.slash("status"), True)

    lua, g = fresh('chattynator({ { tabs = { tab("GENERAL") } }, { tabs = { tab("Loot"), tab("SPAM") } } })')
    g.chat("CHANNEL", AD, "Seller", 1)
    check("tab in another window, any case", (g.chat("CHANNEL", AD, "Seller", 2), g.sent[1].w, g.sent[1].t), (True, 2, 2))


def without_spam_tab():
    """Chattynator without the tab: added once, never forced back, never added to settings it does not understand."""
    lua, g = fresh('chattynator({ { tabs = { tab("GENERAL", { invert = true, groups = { TRADESKILLS = false } }), tab("GUILD"),'
                   ' tab("COMBAT_LOG", { custom = "combat_log" }) } } })')
    new = g.tabs()[4]
    check("tab added at the end", (len(g.tabs()), new.name, new.addons.SpamFolder), (4, "Spam", True))
    check("nothing else shown in it", (len(list(new.groups.keys())), len(list(new.channels.keys())), new.invert, new.custom),
          (0, 0, False, None))
    check("look taken from the first tab", (new.backgroundColor, new.tabColor, new.isTemporary), ("1a1a1a", "8c8c8c", False))
    check("Chattynator told to draw its tabs again", g.refreshes, 2)
    check("first tab untouched", (g.tabs()[1].invert, g.tabs()[1].groups.TRADESKILLS, g.tabs()[1].addons.SpamFolder), (True, False, None))
    g.chat("CHANNEL", AD, "Seller", 1)
    check("hidden line goes there", (g.chat("CHANNEL", AD, "Seller", 2), g.sent[1].w, g.sent[1].t), (True, 1, 4))

    lua.execute("table.remove(tabs(), 4)")
    g.fire("PLAYER_LOGIN")
    check("a removed tab stays removed", len(g.tabs()), 3)
    g.now = 1000 + 31 * 60
    g.chat("CHANNEL", AD, "Seller", 3)
    check("then hidden lines are only hidden", (g.chat("CHANNEL", AD, "Seller", 4), len(g.sent)), (True, 1))
    check("status says how to get it", "/spamfolder tab adds it" in g.slash("status"), True)
    g.combat = True
    check("not during a fight", (g.slash("tab"), len(g.tabs())), ("Spam Folder: the tab is added when the fight is over.", 3))
    g.combat = False
    g.fire("PLAYER_REGEN_ENABLED")
    check("added after the fight", (len(g.tabs()), g.tabs()[4].name), (4, "Spam"))
    lua.execute("table.remove(tabs(), 4)")
    check("/spamfolder tab brings it back", ("listed in the chat tab named Spam" in g.slash("tab"), len(g.tabs())), (True, 4))
    lua.execute("table.remove(tabs(), 4)")
    g.rows[12].click()
    check("so does the button on the options page", (g.rows[12].text, len(g.tabs()), g.tabs()[4].name), ("Add it again", 4, "Spam"))
    g.rows[12].click()
    check("which says when there is nothing to do", (g.printed[len(g.printed)], len(g.tabs())),
          ("Spam Folder: the chat tab named Spam is already there.", 4))

    lua, g = fresh('chattynator({ { tabs = { tab("COMBAT_LOG", { custom = "combat_log" }), { name = "Odd" } } } })')
    check("unexpected settings are left alone", (len(g.tabs()), g.refreshes), (2, 0))
    lua, g = fresh('chattynator({ { tabs = { tab("GENERAL") } } }) CHATTYNATOR_CONFIG.Profiles = nil')
    check("missing settings: no error", "There is no chat tab named Spam" in g.slash("status"), True)
    lua, g = fresh('chattynator({ { tabs = { tab("GENERAL") } } }) SpamFolderDB = { list = false }')
    check("listing off: no tab added", len(g.tabs()), 1)
    g.settings.SPAMFOLDER_LIST.SetValue(g.settings.SPAMFOLDER_LIST, True)
    check("ticking the option adds it", (g.SpamFolderDB.list, len(g.tabs())), (True, 2))


def game_chat():
    """No Chattynator: a chat window of the game, as Prat, ElvUI and the default chat use them."""
    lua, g = fresh("game_windows()")
    asked = g.stored[3]
    check("first free window asked for, at the end of the tab row", (asked.name, asked.shown, asked.docked), ("Spam", True, 3))
    check("listening to nothing", (len(list(asked.groups.values())), len(list(asked.channels.values()))), (0, 0))
    check("with the usual look", g.look[3], "colour alpha 0.25 locked false")
    check("the frames on screen are not touched", (g.ChatFrame3.isDocked, g.ChatFrame3.IsShown(g.ChatFrame3)), (None, False))
    check("other windows untouched", (g.stored[1].name, g.stored[1].docked, len(list(g.stored[1].groups.values())), g.stored[4].name),
          ("General", 1, 1, ""))
    check("the player is told once", [str(p) for p in g.printed.values() if "appears after /reload" in str(p)].__len__(), 1)
    check("noted for this character", g.SpamFolderCharDB.game, True)
    check("status until the reload", "appears after /reload" in g.slash("status"), True)
    g.chat("YELL", AD, "Seller", 1)
    check("hidden meanwhile", (g.chat("YELL", AD, "Seller", 2), len(g.ChatFrame3.lines)), (True, 0))
    g.fire("PLAYER_LOGIN")
    check("not asked twice", g.stored[4].name, "")

    after = ('game_windows() stored[3] = { name = "Spam", shown = true, docked = 3, groups = {}, channels = {} } rebuild()'
             ' SpamFolderCharDB = { game = true }')
    lua, g = fresh(after)
    check("after the reload nothing more is asked", (g.stored[4].name, len(list(g.printed.values()))), ("", 0))
    g.chat("YELL", AD, "Seller", 1)
    check("hidden", g.chat("YELL", AD, "Seller", 2), True)
    line = g.ChatFrame3.lines[1]
    check("listed with the game's time stamp", (line.line, line.r, line.g, line.b),
          ("12:00 |Hplayer:Seller:2:YELL:|h[Seller]|h yells: " + AD + note(2), 1, 0.25, 0.25))
    check("nowhere else", (len(g.ChatFrame1.lines), len(g.ChatFrame2.lines)), (0, 0))

    g.close(3)
    g.fire("PLAYER_LOGIN")
    check("a closed tab stays closed", g.stored[3].name, "")
    g.now = 1000 + 31 * 60
    g.chat("YELL", AD, "Seller", 3)
    check("then hidden lines are only hidden", (g.chat("YELL", AD, "Seller", 4), len(g.ChatFrame3.lines)), (True, 1))
    check("status says how to get it", "Create New Window" in g.slash("status"), True)
    check("/spamfolder tab asks again", ("appears after /reload" in g.slash("tab"), g.stored[3].name), (True, "Spam"))

    lua, g = fresh('game_windows() stored[4] = { name = "spam", shown = true, groups = {}, channels = {} } rebuild()')
    check("a window the player made is used", (g.stored[3].name, g.SpamFolderCharDB.game), ("", True))
    g.chat("SAY", AD, "Seller", 1)
    check("and written to", (g.chat("SAY", AD, "Seller", 2), len(g.ChatFrame4.lines)), (True, 1))

    lua, g = fresh("game_windows(false)")
    check("no free chat window: nothing asked", ("Spam" in [w.name for w in g.stored.values()],
                                                 "There is no chat tab named Spam" in g.slash("status")), (False, True))
    g.chat("SAY", AD, "Seller", 1)
    check("still hidden", g.chat("SAY", AD, "Seller", 2), True)


def counts_reset_switches():
    """How often a line was sent, the totals, forgetting what was seen, and the switch per chat type."""
    lua, g = fresh(WITH_TAB)
    g.chat("CHANNEL", AD, "Seller", 1)
    g.chat("SAY", "ty", "Polite", 2)
    check("repeat hidden", g.chat("CHANNEL", AD, "Seller", 3), True)
    check("status counts hidden and seen", "Hidden since login: 1 of 3 lines." in g.slash("status"), True)
    check("listed with how often it was sent", g.sent[1].line.endswith(AD + note(2)), True)
    g.chat("YELL", AD, "Seller", 4)
    check("third time", g.sent[2].line.endswith(AD + note(3)), True)

    check("reset says so", g.slash("reset"), "Spam Folder: forgot the lines it has seen.  Every line is shown once more.")
    check("after the reset shown once more, then hidden", (g.chat("CHANNEL", AD, "Seller", 5), g.chat("CHANNEL", AD, "Seller", 6)),
          (False, True))
    check("and counted from the start", g.sent[3].line.endswith(AD + note(2)), True)
    g.rows[4].click()
    check("the button on the options page does the same", (g.rows[4].text, g.chat("CHANNEL", AD, "Seller", 7)), ("Forget them", False))

    g.SpamFolderDB.say = False
    check("/say switched off", (g.chat("SAY", AD, "Seller", 8), g.chat("YELL", AD, "Seller", 9)), (False, True))
    check("status names what is not looked at", "Not looked at: /say." in g.slash("status"), True)
    g.SpamFolderDB.say = True
    check("/say switched on again", g.chat("SAY", AD, "Seller", 10), True)
    line = 20
    for key, kind in (("channels", "CHANNEL"), ("yell", "YELL"), ("emote", "EMOTE")):
        line += 2
        check(kind + " hidden", g.chat(kind, AD, "Seller", line), True)
        g.SpamFolderDB[key] = False
        check(kind + " switched off", g.chat(kind, AD, "Seller", line + 1), False)
        g.SpamFolderDB[key] = True
    g.settings.SPAMFOLDER_YELL.SetValue(g.settings.SPAMFOLDER_YELL, False)
    check("switched from the options page", (g.SpamFolderDB.yell, g.chat("YELL", AD, "Seller", 40)), (False, False))


def through_a_reload():
    """What was shown is remembered through a reload or relog, and the tab says what it is for."""
    lua, g = fresh(WITH_TAB)
    check("the tab starts with one line saying what it is for", (len(g.first_lines.sent), "Hidden repeats are listed here" in g.first_lines.sent[1].line),
          (1, True))
    g.chat("CHANNEL", AD, "Seller", 1)
    g.chat("CHANNEL", AD, "Seller", 2)
    g.chat("SAY", "selling ports to every city", "Mage", 3)
    g.now, g.clock = 1000 + 5 * 60, 1000000 + 5 * 60
    g.again(True, 40)
    check("after a reload a repeat is still hidden", (g.chat("CHANNEL", AD, "Seller", 4), g.chat("SAY", "selling ports to every city", "Mage", 5)),
          (True, True))
    check("and counted on", (g.sent[1].line.endswith(AD + note(3)), g.sent[2].line.endswith(note(2))), (True, True))
    check("nothing is left in the saved settings while playing", g.SpamFolderDB.seen, None)
    g.now, g.clock = 40 + 10 * 60, 1000000 + 15 * 60
    g.again(False, 5)
    check("after a relog too, inside the 30 minutes", g.chat("CHANNEL", AD, "Seller", 6), True)
    g.now, g.clock = 5 + 60, 1000000 + 16 * 60
    g.again(False, 5, 1000000 + 46 * 60)
    check("but not after the time is over", (g.chat("CHANNEL", AD, "Seller", 7), g.chat("CHANNEL", AD, "Seller", 8)), (False, True))
    g.slash("reset")
    g.again(True)
    check("a reset is not undone by a reload", g.chat("CHANNEL", AD, "Seller", 9), False)
    lua, g = fresh(WITH_TAB + ' SpamFolderDB = { welcomed = true, seen = { [5] = 1, bad = "x", ok = { at = "never" } } }')
    check("damaged memory is ignored", (g.chat("CHANNEL", AD, "Seller", 1), g.SpamFolderDB.seen), (False, None))

    lua, g = fresh('game_windows() stored[3] = { name = "Spam", shown = true, docked = 3, groups = {}, channels = {} } rebuild()'
                   ' SpamFolderCharDB = { game = true } SpamFolderDB = { welcomed = true }')
    check("the game's own chat tab gets the line too", (len(g.first_lines[3]), "type /spamfolder" in g.first_lines[3][1].line), (1, True))
    lua, g = fresh("game_windows()")
    check("no tab yet: no line anywhere", [len(g.first_lines[i]) for i in range(1, 5)], [0, 0, 0, 0])


def longer_and_forever():
    """A repeat can stay hidden for days or for good, and what was shown is remembered up to a limit."""
    lua, g = fresh(WITH_TAB)
    check("the times to choose from", [(o.value, o.label) for o in g.rows[3].options().values()],
          [(5, "5 minutes"), (10, "10 minutes"), (15, "15 minutes"), (30, "30 minutes"), (60, "1 hour"), (120, "2 hours"),
           (240, "4 hours"), (480, "8 hours"), (1440, "1 day"), (4320, "3 days"), (10080, "7 days"), (43200, "30 days"), (0, "Forever")])
    g.slash("45")
    check("a time of one's own is listed in its place", [(o.value, o.label) for o in g.rows[3].options().values()][3:6],
          [(30, "30 minutes"), (45, "45 minutes"), (60, "1 hour")])
    check("30 days", "stays hidden for 30 days." in g.slash("43200"), True)
    g.chat("CHANNEL", AD, "Seller", 1)
    g.now = 1000 + 29 * 86400
    check("29 days later a repeat is hidden", g.chat("CHANNEL", AD, "Seller", 2), True)
    g.now = 1000 + 30 * 86400
    check("30 days after it was shown it is shown again", (g.chat("CHANNEL", AD, "Seller", 3), g.chat("CHANNEL", AD, "Seller", 4)), (False, True))

    lua, g = fresh(WITH_TAB)
    check("forever", ("stays hidden forever." in g.slash("forever"), g.SpamFolderDB.minutes), (True, 0))
    g.chat("CHANNEL", AD, "Seller", 1)
    g.chat("SAY", "selling ports to every city", "Mage", 2)
    g.now, g.clock = 1000 + 400 * 86400, 1000000 + 400 * 86400
    check("a repeat more than a year later is hidden", g.chat("CHANNEL", AD, "Seller", 3), True)
    g.fire("PLAYER_LOGOUT")
    check("saved: a line sent once as its time alone, a repeated one with its count",
          lua.eval('(function() local n, t = 0, 0 for _, v in pairs(SpamFolderDB.seen) do if type(v) == "number" then n = n + 1'
                   ' elseif v.n == 2 then t = t + 1 end end return n * 10 + t end)()'), 11)
    g.again(False, 50, 1000000 + 900 * 86400)
    check("and after a relog much later", (g.chat("CHANNEL", AD, "Seller", 4), g.chat("SAY", "selling ports to every city", "Mage", 5)),
          (True, True))
    g.settings.SPAMFOLDER_MINUTES.SetValue(g.settings.SPAMFOLDER_MINUTES, 30)
    check("back to 30 minutes in the options: its time is long over", (g.chat("CHANNEL", AD, "Seller", 6), "for 30 minutes" in g.slash("status")),
          (False, True))
    g.settings.SPAMFOLDER_MINUTES.SetValue(g.settings.SPAMFOLDER_MINUTES, 0)
    check("Forever chosen in the options", "stays hidden forever." in g.slash("status"), True)

    # more lines than are remembered: the oldest are forgotten, and the game does not hang over it
    lua, g = fresh(WITH_TAB)
    g.slash("forever")
    lua.execute('for i = 1, 13000 do now = 1000 + i chat("CHANNEL", "LFM some dungeon run number " .. i .. " need all roles", "L" .. i, 1000 + i) end')
    check("forever, 13,000 different lines: the newest are remembered, the oldest are not",
          (g.chat("CHANNEL", "LFM some dungeon run number 13000 need all roles", "L13000", 20000),
           g.chat("CHANNEL", "LFM some dungeon run number 9000 need all roles", "L9000", 20001),
           g.chat("CHANNEL", "LFM some dungeon run number 1 need all roles", "L1", 20002)), (True, True, False))

    lua, g = fresh(WITH_TAB + ' SpamFolderDB = { welcomed = true, minutes = 0, seen = {} }'
                   ' for i = 1, 11990 do SpamFolderDB.seen["k" .. i] = 1000000 - 100000 + i end')
    lua.execute('for i = 1, 500 do now, clock = 1000 + i, 1000000 + i chat("CHANNEL", "WTS some other thing number " .. i .. " whisper me", "W" .. i, 100 + i) end')
    g.fire("PLAYER_LOGOUT")
    check("at most 12,000 lines are kept through a logout: the newest",
          (lua.eval('(function() local n = 0 for _ in pairs(SpamFolderDB.seen) do n = n + 1 end return n end)()'),
           g.SpamFolderDB.seen.k490, g.SpamFolderDB.seen.k491), (12000, None, 900491))


def one_line_per_message():
    """The Spam tab has one line per player and text: a newer line about it takes the place of the earlier one."""
    lua, g = fresh('game_windows() stored[3] = { name = "Spam", shown = true, docked = 3, groups = {}, channels = {} } rebuild()'
                   ' SpamFolderCharDB = { game = true }')

    def tab_lines():
        return [l.line for l in g.ChatFrame3.lines.values()]

    for line in range(1, 5):
        g.chat("CHANNEL", AD, "Seller", line)
    g.chat("SAY", "selling ports to every city", "Mage", 5)
    g.chat("SAY", "selling ports to every city", "Mage", 6)
    g.chat("CHANNEL", AD, "Seller", 7)
    lines = tab_lines()
    check("the game's chat: one line for each, the newest, with the count by then",
          (len(lines), lines[0].endswith("selling ports to every city" + note(2)), lines[1].endswith(AD + note(5)), lines[1].startswith("12:00 ")),
          (2, True, True, True))
    g.chat("CHANNEL", AD, "Other", 8)
    g.chat("CHANNEL", AD, "Other", 9)
    check("the same text from another player has its own line", len(tab_lines()), 3)
    g.ChatFrame3.RemoveMessagesByPredicate = None
    g.chat("CHANNEL", AD, "Seller", 10)
    check("a chat window that cannot take a line out: the line is added as before", len(tab_lines()), 4)

    lua, g = fresh('chattynator({ { tabs = { tab("GENERAL", { invert = true }), tab("Spam", { addons = { SpamFolder = true } }) } } })')
    g.chat("CHANNEL", AD, "Seller", 1)
    g.chat("CHANNEL", AD, "Seller", 2)
    check("Chattynator: nothing is asked of it for a single line", (len(g.sent), g.tab_filters["1_2"]), (1, None))
    g.chat("CHANNEL", AD, "Seller", 3)
    shows = g.tab_filters["1_2"]
    first, second = g.sent[1].line, g.sent[2].line
    check("a second line about it: Chattynator is told which lines the tab shows",
          (shows(lua.table_from({"text": first, "id": "l1"})), shows(lua.table_from({"text": second, "id": "l2"})),
           shows(lua.table_from({"text": "a line of another addon", "id": "l3"})), shows(None), len(g.invalidated)),
          (False, True, True, True, 0))
    g.chat("CHANNEL", AD, "Seller", 4)
    check("the replaced line was on screen: Chattynator is told to draw its lines again",
          (shows(lua.table_from({"text": second, "id": "l2"})), shows(lua.table_from({"text": g.sent[3].line, "id": "l4"})),
           list(g.invalidated.values())), (False, True, ["l2"]))
    g.chat("SAY", "selling ports to every city", "Mage", 5)
    g.chat("SAY", "selling ports to every city", "Mage", 6)
    g.chat("SAY", "selling ports to every city", "Mage", 7)
    check("a replaced line it has not drawn yet: no redraw is asked for",
          (shows(lua.table_from({"text": g.sent[4].line, "id": "l5"})), len(g.invalidated)), (False, 1))


def tab_without_a_reload():
    """The game builds the tab by itself when its chat settings arrive after the tab was asked for: no reload then."""
    def told():
        return len([p for p in g.printed.values() if "No reload is needed" in str(p)])

    lua, g = fresh("game_windows() SpamFolderDB = { welcomed = true }")
    check("asked for, with the dialog that offers the reload",
          (g.stored[3].name, list(g.popups.values()), g.visible.SPAMFOLDER_RELOAD, "appears after /reload" in g.slash("status")),
          ("Spam", ["SPAMFOLDER_RELOAD"], True, True))
    g.fire("UPDATE_CHAT_WINDOWS")
    check("the game's windows are as they were: nothing changes", (g.visible.SPAMFOLDER_RELOAD, told()), (True, 0))
    g.rebuild()
    g.fire("UPDATE_CHAT_WINDOWS")
    check("the game built the tab: the dialog goes, and the player is told",
          (g.visible.SPAMFOLDER_RELOAD, "listed in the chat tab named Spam" in g.slash("status"), told(), len(g.ChatFrame3.lines),
           "Hidden repeats are listed here" in g.ChatFrame3.lines[1].line), (None, True, 1, 1, True))
    g.chat("YELL", AD, "Seller", 1)
    check("and hidden lines are listed there", (g.chat("YELL", AD, "Seller", 2), len(g.ChatFrame3.lines)), (True, 2))
    g.fire("UPDATE_FLOATING_CHAT_WINDOWS")
    check("said once", (told(), len(g.ChatFrame3.lines)), (1, 2))

    lua, g = fresh("game_windows()")
    first = g.StaticPopupDialogs.SPAMFOLDER_WELCOME
    check("first login: the introduction offers the reload", (first.button1, "appears after a reload" in first.text), ("Reload now", True))
    g.rebuild()
    g.fire("UPDATE_FLOATING_CHAT_WINDOWS")
    plain = g.StaticPopupDialogs.SPAMFOLDER_WELCOME
    check("the tab came by itself: the introduction no longer does",
          (plain.button1, "reload" in plain.text.lower(), "listed in the chat tab named Spam" in plain.text, g.visible.SPAMFOLDER_WELCOME,
           list(g.popups.values())), ("Okay", False, True, True, ["SPAMFOLDER_WELCOME", "SPAMFOLDER_WELCOME"]))


def closer_to_the_game():
    """What a review against the game's own code found: checked so it stays right."""
    lua, g = fresh(WITH_TAB)
    g.chat("SAY", "a line by a player the addon may not see", "Veiled", 1)
    g.secret["Veiled"] = True
    check("an unreadable name: every value is asked about, the line is left alone",
          g.chat("SAY", "a line by a player the addon may not see", "Veiled", 2), False)
    g.chat("EMOTE", "waves the very same flag again", "Seller", 3)
    check("emote hidden", g.chat("EMOTE", "waves the very same flag again", "Seller", 4), True)
    check("an emote is written as the game writes it, name without brackets", g.sent[1].line,
          "|Hplayer:Seller:4:EMOTE:|hSeller|h waves the very same flag again" + note(2))
    lua.execute('C_ChatInfo.ReplaceIconAndGroupExpressions = function(text, no_icons, no_groups)'
                ' return (text:gsub("{star}", no_icons and "{star}" or "<star>")) end')
    g.chat("YELL", "{star} LFM for the old keep, need a healer", "Lead", 5)
    g.chat("YELL", "{star} LFM for the old keep, need a healer", "Lead", 6)
    check("raid icons as chat shows them", "yells: <star> LFM for the old keep" in g.sent[2].line, True)
    g.slash("")
    row = lua.eval('CreateFrame("Button")')
    g.fill(row, g.SpamFolderFrameList.rows[1])
    check("in the folder too, while the saved line stays as it was sent",
          (row.cells.text.text, g.SpamFolderFrameList.rows[1].record.text),
          ("<star> LFM for the old keep, need a healer", "{star} LFM for the old keep, need a healer"))

    # many different lines at once: the old ones are looked through now and then, and repeats are still caught
    lua.execute('for i = 1, 4000 do chat("CHANNEL", "LFM some dungeon run number " .. i .. " need all roles", "L" .. i, 1000 + i) end')
    check("after 4,000 different lines a repeat is still hidden",
          (g.chat("CHANNEL", "LFM some dungeon run number 4000 need all roles", "L4000", 6000),
           g.chat("CHANNEL", "LFM some dungeon run number 1 need all roles", "L1", 6001)), (True, True))
    g.now = 1000 + 40 * 60
    lua.execute('for i = 1, 4000 do chat("CHANNEL", "WTS some other thing number " .. i .. " whisper me", "W" .. i, 7000 + i) end')
    check("and what is past its time is shown again", g.chat("CHANNEL", "LFM some dungeon run number 2 need all roles", "L2", 12000), False)

    # a line the addon no longer remembers, such as one from before a reload
    lua.execute('said[500] = { text = "WTS a thing from before the reload, whisper me", guid = "Player-1-Old", name = "Old" }')
    entries = g.menu("Old", "500", "CHANNEL")
    check("a line from before a reload can still be chosen", entries[3].text if len(entries) == 3 else len(entries),
          "Always hide: WTS a thing from before the relo...")
    entries[3].click()
    check("and is hidden from then on", g.chat("CHANNEL", "WTS a thing from before the reload, whisper me", "Old", 501), True)
    check("not for a whisper or guild line", (len(g.menu("Old", "500", "WHISPER")), len(g.menu("Old", "500", "GUILD")), len(g.menu("Old", "500"))),
          (0, 0, 0))
    lua.execute('said[502] = { text = "another old line said out loud here", guid = "Player-1-Old", name = "Old" }')
    g.SpamFolderDB.say = False
    check("nor where that kind of chat is switched off", (len(g.menu("Old", "502", "SAY")), len(g.menu("Old", "502", "YELL"))), (0, 3))
    g.SpamFolderDB.say = True
    check("nor under another name, nor an own line", (len(g.menu("Stranger", "502", "SAY")),
                                                   lua.eval('(function() said[503] = { text = "my own old line of chat", guid = "Player-1-Me", name = "Me" }'
                                                            ' return #menu("Me", "503", "SAY") end)()')), (0, 0))

    # the game's own chat windows
    setup = ('game_windows() IsBuiltinChatWindow = function(f) return f == ChatFrame1 or f == ChatFrame2 or f == ChatFrame3 end'
             ' stored[1].size, stored[1].still = 14, true'
             ' function SetChatWindowSize(i, size) stored[i].size = size end'
             ' function SetChatWindowUninteractable(i, still) stored[i].still = still end')
    lua, g = fresh(setup)
    check("a window of the game's own is not taken", (g.stored[3].name, g.stored[4].name, g.stored[4].docked), ("", "Spam", 3))
    check("text size and non-interactive as the main window has them", (g.stored[4].size, g.stored[4].still), (14, True))
    lua, g = fresh("game_windows() stored[1].docked, stored[2].docked = nil, nil rebuild()")
    check("no window says where it is docked: never the main window's place", g.stored[3].docked, 2)
    g.chat("YELL", AD, "Seller", 1)
    g.chat("YELL", AD, "Seller", 2)
    lua, g = fresh('game_windows() stored[3] = { name = "Spam", shown = true, docked = 3, groups = {}, channels = {} } rebuild()'
                   ' SpamFolderCharDB = { game = true } SpamFolderDB = { welcomed = true } BetterDate = nil')
    g.chat("YELL", AD, "Seller", 1)
    g.chat("YELL", AD, "Seller", 2)
    check("the time stamp comes from the game's own function", g.ChatFrame3.lines[1].line.startswith("12:00 |Hplayer:Seller"), True)

    lua, g = fresh("game_windows(false)")
    first = g.StaticPopupDialogs.SPAMFOLDER_WELCOME
    check("no chat window free: not noted as done, and the introduction does not promise a tab",
          (g.SpamFolderCharDB.game, "listed in the chat tab" in first.text, "the repeat is hidden.  Nothing is hidden" in first.text),
          (None, False, True))
    g.slash("tab")
    check("asked for by hand, it says why not", [str(p) for p in g.printed.values() if "no chat window is free" in str(p)].__len__(), 1)
    lua.execute("close(5)")
    g.fire("PLAYER_LOGIN")
    check("and it is tried again at the next login", (g.stored[5].name, g.SpamFolderCharDB.game), ("Spam", True))
    lua, g = fresh('chattynator({ { tabs = { tab("COMBAT_LOG", { custom = "combat_log" }), { name = "Odd" } } } })')
    check("Chattynator settings it does not understand: not noted as done", g.SpamFolderDB.madeTabs["chattynator:DEFAULT"], None)
    g.slash("tab")
    check("asked for by hand, it says what to do", [str(p) for p in g.printed.values() if "could not add the chat tab" in str(p)].__len__(), 1)

    # saved settings
    kept = ('SpamFolderDB = { welcomed = true, keep = 0, records = {'
            ' a = { name = "A", text = "a line hidden before the reload", hidden = 1, last = 5 },'
            ' [7] = { name = "B", text = "a record under a number", hidden = 1, last = 5 },'
            ' c = { name = "C", text = "a record with a damaged place", hidden = 1, last = 5, where = 12 } } }')
    lua, g = fresh(WITH_TAB + " reloading = true " + kept)
    check("until logout: a reload is not a logout", sorted(str(k) for k in g.SpamFolderDB.records.keys()), ["a", "c"])
    check("damaged records are dropped or mended", (g.SpamFolderDB.records[7], g.SpamFolderDB.records.c.where), (None, ""))
    g.slash("")
    check("and the folder opens with them", len(g.SpamFolderFrameList.rows), 2)
    lua, g = fresh(WITH_TAB + " " + kept)
    check("until logout: gone after a real login", lua.eval("next(SpamFolderDB.records)"), None)


def own_list():
    """Lines the player chose from the menu of a name in chat."""
    lua, g = fresh(WITH_TAB)
    key = "Player-1-Seller\n" + AD.lower()

    def last():
        return g.printed[len(g.printed)]

    g.chat("CHANNEL", AD, "Seller", 1)
    entries = g.menu("Seller", "1")
    check("menu on a name in chat", [(e.kind, e.text) for e in entries.values()],
          [("divider", None), ("title", "Spam Folder"), ("button", "Always hide: " + AD_START)])
    entries[3].click()
    check("the player is told", last(), 'Spam Folder: "' + AD_START + '" from Seller is always hidden from now on.')
    r = g.SpamFolderDB.records[key]
    check("it is in the folder as chosen, not yet hidden", (r.name, r.text, r.hidden, r.always), ("Seller", AD, 0, True))
    g.now = 1000 + 120 * 60
    check("hidden long after the minutes have passed", g.chat("CHANNEL", AD, "Seller", 2), True)
    check("marked in the Spam tab", g.sent[1].line.endswith(AD + " |cff8c8c8c(on your list, sent 2 times)|r"), True)
    check("the same text by another player is not on the list", g.chat("CHANNEL", AD, "Other", 3), False)
    check("status counts the list", "Lines you chose to always hide: 1 (/spamfolder clear" in g.slash("status"), True)
    entries = g.menu("Seller", "2")
    check("menu on the listed line", entries[3].text, "Stop hiding: " + AD_START)
    entries[3].click()
    check("the player is told again", last(), 'Spam Folder: "' + AD_START + '" from Seller is no longer always hidden.')
    check("it stays in the folder, because it was hidden", (g.SpamFolderDB.records[key].always, g.SpamFolderDB.records[key].hidden), (None, 1))
    g.now = 1000 + 200 * 60
    check("taken off the list", g.chat("CHANNEL", AD, "Seller", 4), False)

    g.chat("SAY", "LF tank", "Lead", 5)
    g.menu("Lead", "5")[3].click()
    check("a short line can be chosen", g.chat("SAY", "LF tank", "Lead", 6), True)
    check("first time it is listed", g.sent[len(g.sent)].line.endswith("LF tank |cff8c8c8c(on your list)|r"), True)
    g.chat("SAY", "|cffffffff|Hitem:1:0|h[Linen Cloth]|h|r x20 for sale, whisper me now", "Cloth", 7)
    check("links read as their text", g.menu("Cloth", "7")[3].text, "Always hide: [Linen Cloth] x20 for sale, whis...")
    g.chat("SAY", "ÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄ", "Umlaut", 8)
    check("cut between letters, not inside one", g.menu("Umlaut", "8")[3].text, "Always hide: " + "Ä" * 16 + "...")
    g.chat("SAY", "never said again", "Once", 20)
    g.menu("Once", "20")[3].click()
    g.menu("Once", "20")[3].click()
    check("chosen and taken off before it was ever hidden: not kept", g.SpamFolderDB.records["Player-1-Once\nnever said again"], None)

    check("unknown line: nothing added to the menu", len(g.menu("Seller", "999")), 0)
    check("another name on that line number: nothing", len(g.menu("Stranger", "4")), 0)
    check("the name with its realm", len(g.menu("Seller-Realm", "4")), 3)
    g.chat("YELL", AD, "Me", 9)
    check("own line: nothing", len(g.menu("Me", "9")), 0)
    g.secret["4"] = True
    check("unreadable line number: nothing", len(g.menu("Seller", "4")), 0)
    g.secret["4"] = None
    g.slash("off")
    check("switched off: nothing", len(g.menu("Seller", "4")), 0)
    g.slash("on")

    check("clear", (g.slash("clear"), "always hide" in g.slash("status")),
          ("Spam Folder: your list of always hidden lines is empty now (it had 1).", False))
    check("then shown again", g.chat("SAY", "LF tank", "Lead", 10), False)
    g.menu("Lead", "10")[3].click()
    g.rows[16].click()
    check("the button on the options page empties it too", (g.rows[16].text, last(), g.chat("SAY", "LF tank", "Lead", 11)),
          ("Empty the list", "Spam Folder: your list of always hidden lines is empty now (it had 1).", False))

    lua.execute('for i = 1, 500 do SpamFolderDB.records["k" .. i] ='
                ' { name = "N", text = "line " .. i, hidden = 1, last = i, always = true, chosen = i } end')
    g.menu("Lead", "11")[3].click()
    lua.execute("n = 0 for _, r in pairs(SpamFolderDB.records) do if r.always then n = n + 1 end end")
    check("the list keeps 500 lines, the oldest goes off it", (g.n, g.SpamFolderDB.records.k1.always, g.SpamFolderDB.records.k2.always),
          (500, None, True))
    check("and the new one is on it", g.chat("SAY", "LF tank", "Lead", 12), True)

    saved = ('SpamFolderDB = { welcomed = true, records = { ["Player-1-Seller\\n' + AD.lower() + '"] ='
             ' { name = "Seller", text = "' + AD + '", hidden = 0, last = 5, always = true, chosen = 5 } } }')
    lua, g = fresh(WITH_TAB + " " + saved)
    check("the list is kept between sessions: hidden the first time", g.chat("CHANNEL", AD, "Seller", 1), True)
    check("listed as chosen", g.sent[1].line.endswith(AD + " |cff8c8c8c(on your list)|r"), True)


def phrases():
    """The player's own phrases: none until one is written, whole words, hidden the first time and listed like a repeat."""
    lua, g = fresh(WITH_TAB)
    hr = "LFM UBRS, HR on Dal'Rend swords, need three dps"
    one = "Spam Folder: lines with this phrase are hidden the first time they are said: hr."

    def tab_line():
        return g.sent[len(g.sent)].line

    check("no phrases at the start", (len(g.SpamFolderDB.phrases), g.slash("phrases")),
          (0, "Spam Folder: no phrases of your own are hidden."))
    check("so nothing is hidden by its words", g.chat("CHANNEL", hr, "Leader", 1), False)
    check("a phrase is added", g.slash("block HR"), one)
    check("hidden the first time it is said", g.chat("CHANNEL", hr, "Other", 2), True)
    check("listed with the phrase", tab_line().endswith(hr + ' |cff8c8c8c(your phrase "hr")|r'), True)
    record = g.SpamFolderDB.records["Player-1-Other\n" + hr.lower()]
    check("in the folder with the phrase", (record.text, record.hidden, record.phrase), (hr, 1, "hr"))
    check("whole words: not inside another word", g.chat("CHANNEL", "LFM UBRS need three more, chrome plate welcome", "Other", 3), False)
    check("punctuation around it", g.chat("SAY", "Strat live (HR: orb) need healer", "Other", 4), True)
    check("a short line too", g.chat("SAY", "HR?", "Other", 5), True)
    check("in a link's text", g.chat("SAY", "|cffffffff|Hitem:1:0|h[HR Token]|h|r anyone selling this", "Other", 6), True)
    check("not in a link's codes", g.chat("SAY", "|cffffffff|Hitem:hr:0|h[Linen Cloth]|h|r anyone selling this", "Other", 7), False)
    check("own line", g.chat("YELL", hr, "Me", 8), False)
    g.group["Player-1-Tank"] = True
    check("group member", g.chat("SAY", "this run is HR by the way", "Tank", 9), False)
    check("game master", g.chat("SAY", "HR is not against the rules", "Gm", 10, "GM"), False)

    g.slash("block boost*")
    check("a * for any ending", (g.chat("SAY", "selling boosting runs tonight", "Seller", 11),
          g.chat("SAY", "anyone seen a booster seat", "Seller", 12), g.chat("SAY", "please reboost me now", "Seller", 13)),
          (True, True, False))
    g.slash("block  Tank  For Hire ")
    check("several words, any case and spacing", g.chat("YELL", "TANK for   hire, 5g a run", "Seller", 14), True)
    check("said again: counted", (g.chat("YELL", "TANK for   hire, 5g a run", "Seller", 15),
          tab_line().endswith('|cff8c8c8c(your phrase "tank for hire", sent 2 times)|r')), (True, True))
    check("the list", g.slash("phrases"),
          "Spam Folder: lines with one of these 3 phrases are hidden the first time they are said: hr, boost*, tank for hire.")
    check("status counts them", "Phrases of your own that hide a line: 3 (/spamfolder phrases lists them)." in g.slash("status"), True)
    check("already on the list", g.slash("block hr"), 'Spam Folder: "hr" is already on your list of phrases.')
    check("one letter is no phrase", (g.slash("block x"), g.slash("block *")),
          ("Spam Folder: a phrase has 2 to 60 characters.",) * 2)
    check("the command alone says how", "/spamfolder block <phrase>" in g.slash("block"), True)
    check("not on the list", g.slash("unblock gdkp").startswith('Spam Folder: "gdkp" is not on your list of phrases.'), True)
    g.slash("unblock HR")
    check("taken off: shown again", g.chat("CHANNEL", hr, "Third", 16), False)
    g.slash("off")
    check("switched off: nothing is hidden", g.chat("SAY", "tank for hire, cheap", "Fourth", 17), False)
    g.slash("on")
    g.SpamFolderDB.say = False
    check("not looked at in /say: nothing is hidden there", g.chat("SAY", "tank for hire, cheap", "Fifth", 18), False)
    g.SpamFolderDB.say = True

    # the list in the folder window
    check("the folder window is not made yet", g.SpamFolderFrame, None)
    g.SettingsPanel.shown = True
    g.rows[18].click()
    frame, switch, words, lines = g.SpamFolderFrame, g.SpamFolderFrameSwitch, g.SpamFolderFramePhrases, g.SpamFolderFrameList
    check("the button on the options page closes the options and opens the folder on the phrases",
          (g.rows[18].text, g.SettingsPanel.shown, frame.shown, words.shown, switch.text),
          ("Open the list", False, True, True, "Hidden lines"))
    check("the hidden lines and what belongs to them are out of sight",
          [g[name].shown for name in ("SpamFolderFrameList", "SpamFolderFrameSearch", "SpamFolderFrameOnly", "SpamFolderFramePane",
                                      "SpamFolderFrameScrollBar", "SpamFolderFrameEmpty", "SpamFolderFrameSort_name")], [False] * 7)
    box, add, listed = g.SpamFolderFramePhraseBox, g.SpamFolderFramePhraseAdd, g.SpamFolderFramePhraseList

    def state():
        return [row.phrase for row in listed.rows.values()], words.count.text, words.said.text

    check("it lists the phrases, the newest on top", state(), (["tank for hire", "boost*"], "Your phrases (2 of 50)", ""))
    box.text = "  WTS "
    add.scripts.OnClick(add)
    check("the Add button adds what is in the box", (state(), box.text, list(g.SpamFolderDB.phrases.values())),
          ((["wts", "tank for hire", "boost*"], "Your phrases (3 of 50)", '"wts" is on the list.'), "",
           ["boost*", "tank for hire", "wts"]))
    box.text = "For Hire"
    box.scripts.OnEnterPressed(box)
    check("Enter in the box does too", (state()[0][0], state()[2], g.chat("SAY", "healer for hire, cheap", "Sixth", 19)),
          ("for hire", '"for hire" is on the list.', True))
    check("a line hidden meanwhile leaves the phrases in view", (lines.rows, words.shown), (None, True))
    box.text = "x"
    add.scripts.OnClick(add)
    check("too short: said in the window, the box is kept", (state()[1:], box.text),
          (("Your phrases (4 of 50)", "A phrase has 2 to 60 characters."), "x"))
    box.text = "wts"
    add.scripts.OnClick(add)
    check("already there: said in the window", state()[2], '"wts" is already on your list of phrases.')
    row = lua.eval('CreateFrame("Frame")')
    listed.view.fill(row, listed.rows[1])
    check("a row has the phrase and a button", (listed.view.kind, row.text.text, row.remove.text), ("Frame", "for hire", "Remove"))
    count = len(g.printed)
    row.remove.scripts.OnClick(row.remove)
    check("the button takes the phrase off", (state(), g.chat("SAY", "healer for hire, cheap", "Seventh", 20), len(g.printed) - count),
          ((["wts", "tank for hire", "boost*"], "Your phrases (3 of 50)", '"for hire" was taken off.'), False, 0))
    g.slash("block gdkp")
    check("a phrase added by command shows in the open window", state()[0][0], "gdkp")

    switch.scripts.OnClick(switch)
    held = lua.eval("(function() local n = 0 for _ in pairs(SpamFolderDB.records) do n = n + 1 end return n end)()")
    check("the button at the bottom goes back to the hidden lines",
          (switch.text, words.shown, lines.shown, g.SpamFolderFrameSearch.shown, len(list(lines.rows.values())) == held, held > 0),
          ("Phrases", False, True, True, True, True))
    for phrase in ("gdkp", "wts", "boost*", "tank for hire"):
        g.slash("unblock " + phrase)
    switch.scripts.OnClick(switch)
    check("and to the phrases again: an empty list says so", (switch.text, lines.shown, state()),
          ("Hidden lines", False, ([], "No phrases yet, so no line is hidden for its words.", "")))
    for index in range(1, 61):
        said = g.slash("block phrase %d" % index)
    check("the list holds fifty", (len(g.SpamFolderDB.phrases), said, state()[1]),
          (50, "Spam Folder: your list of phrases is full (50).", "Your phrases (50 of 50)"))
    box.text = "one more"
    add.scripts.OnClick(add)
    check("a full list: said in the window", state()[2], "Your list of phrases is full (50).")
    g.NS.ToggleFolder()
    g.NS.ToggleFolder()
    check("closed and opened again, the folder shows the hidden lines", (frame.shown, switch.text, words.shown, lines.shown),
          (True, "Phrases", False, True))
    g.SettingsPanel.shown, g.combat = True, True
    g.rows[18].click()
    check("in a fight the options are left open", (g.SettingsPanel.shown, words.shown), (True, True))
    g.combat = False

    lua, g = fresh(WITH_TAB + ' SpamFolderDB = { welcomed = true, phrases = { "hr", "HR", "x", 5 } }')
    check("kept between sessions, and tidied", (list(g.SpamFolderDB.phrases.values()), g.chat("CHANNEL", hr, "Leader", 1)), (["hr"], True))


def folder():
    """What the folder keeps, for how long, and the window that lists it."""
    lua, g = fresh(WITH_TAB)
    g.chat("CHANNEL", AD, "Seller", 1)
    check("a line shown once is not in the folder", lua.eval("next(SpamFolderDB.records)"), None)
    g.chat("CHANNEL", AD, "Seller", 2)
    r = g.SpamFolderDB.records["Player-1-Seller\n" + AD.lower()]
    check("a hidden line is", (r.name, r.text, r.where, r.hidden, r.first, r.last, r.always), ("Seller", AD, "Trade", 1, 1000000, 1000000, None))
    g.clock = 1000060
    g.chat("YELL", AD, "Seller", 3)
    check("hidden again: counted, with the last place and time", (r.where, r.hidden, r.first, r.last), ("Yell", 2, 1000000, 1000060))
    g.clock = 1000120
    g.chat("SAY", "selling ports to every city", "Mage-Realm", 4)
    g.chat("SAY", "selling ports to every city", "Mage-Realm", 5)
    g.clock = 1000180
    g.chat("CHANNEL", "LFM Deadmines need a tank", "Lead", 6)
    g.chat("CHANNEL", "LFM Deadmines need a tank", "Lead", 7)
    check("status tells of the folder", "The folder holds 3 lines and keeps them for 7 days." in g.slash("status"), True)
    # the window's foot names both times, so "forever" on one is not read as forever on the other
    check("the foot of the window: how long the list keeps a line, and how long repeats stay hidden", g.NS.KeptText(),
          "This list keeps lines for 7 days; their repeats stay hidden for 30 minutes.  Lines you always hide stay until you untick them.")
    g.SpamFolderDB.minutes = 0
    check("... repeats hidden forever, the list still for 7 days", g.NS.KeptText(),
          "This list keeps lines for 7 days; their repeats stay hidden forever.  Lines you always hide stay until you untick them.")
    g.SpamFolderDB.minutes = 30

    def names():
        return [row.record.name for row in g.SpamFolderFrameList.rows.values()]

    def click(name):
        g[name].scripts.OnClick(g[name])
        g.run()

    def search(words):
        g.SpamFolderFrameSearch.text = words
        g.SpamFolderFrameSearch.scripts.OnTextChanged(g.SpamFolderFrameSearch)

    g.slash("")
    check("/spamfolder opens the window, newest first", (g.SpamFolderFrame.shown, names(), g.row_kind), (True, ["Lead", "Mage-Realm", "Seller"], "Button"))
    check("it closes with Escape", list(g.UISpecialFrames.values()), ["SpamFolderFrame"])
    click("SpamFolderFrameSort_hidden")
    check("sorted by how often", names(), ["Seller", "Lead", "Mage-Realm"])
    g.SpamFolderFrameSort_always.scripts.OnEnter(g.SpamFolderFrameSort_always)
    check("the Always hide column says it is ticked only by you", "Ticked only by you" in (list(g.GameTooltip.lines.values()) + [""])[2], True)
    click("SpamFolderFrameSort_hidden")
    check("the other way around", names(), ["Lead", "Mage-Realm", "Seller"])
    click("SpamFolderFrameSort_name")
    click("SpamFolderFrameSort_name")
    check("sorted by player, Z first", names(), ["Seller", "Mage-Realm", "Lead"])
    click("SpamFolderFrameSort_where")
    check("sorted by place", names(), ["Mage-Realm", "Lead", "Seller"])
    click("SpamFolderFrameSort_text")
    check("sorted by line", names(), ["Lead", "Mage-Realm", "Seller"])
    click("SpamFolderFrameSort_last")
    search("deadmines")
    check("search in the line", names(), ["Lead"])
    search("  MAGE ")
    check("search in the player's name, any case", names(), ["Mage-Realm"])
    search("yell")
    check("search in the place", names(), ["Seller"])
    search("player-1")
    check("nothing else is searched", names(), [])
    search("")

    row = lua.eval('CreateFrame("Button")')
    g.fill(row, g.SpamFolderFrameList.rows[2])
    check("a row", (row.cells.name.text, row.cells.where.text, row.cells.text.text, row.cells.hidden.text, row.check.checked, bool(row.cells.last.text)),
          ("|Hplayer:Mage-Realm|hMage|h", "Say", "selling ports to every city", 1, False, True))
    row.scripts.OnEnter(row)
    check("its tooltip", (g.GameTooltip.lines[1], g.GameTooltip.lines[2]), ("Mage in Say", "selling ports to every city"))
    row.check.checked = True
    row.check.scripts.OnClick(row.check)
    g.run()
    check("ticking Always hide puts the line on the list", (g.SpamFolderDB.records["Player-1-Mage-Realm\nselling ports to every city"].always,
                                                           g.chat("SAY", "selling ports to every city", "Mage-Realm", 8)), (True, True))
    g.now = 1000 + 300 * 60
    check("for good", g.chat("SAY", "selling ports to every city", "Mage-Realm", 9), True)
    g.SpamFolderFrameOnly.checked = True
    click("SpamFolderFrameOnly")
    check("only the chosen lines", names(), ["Mage-Realm"])
    g.SpamFolderFrameOnly.checked = False
    click("SpamFolderFrameOnly")
    g.fill(row, g.SpamFolderFrameList.rows[1])
    check("the row frame is used again for another line", (row.cells.name.text, row.check.checked), ("|Hplayer:Lead|hLead|h", False))
    g.clock = 1000240
    g.chat("CHANNEL", "LFM Deadmines need a tank", "Lead", 10)
    g.chat("CHANNEL", "LFM Deadmines need a tank", "Lead", 11)
    check("the open window follows", (names(), g.SpamFolderFrameList.rows[1].record.hidden), (["Lead", "Mage-Realm", "Seller"], 2))

    click("SpamFolderFrameEmpty")
    asked = g.StaticPopupDialogs.SPAMFOLDER_EMPTY
    check("emptying asks first", (g.popups[len(g.popups)], asked.text, names()),
          ("SPAMFOLDER_EMPTY", "Take 2 lines out of the folder?  Lines you always hide stay.", ["Lead", "Mage-Realm", "Seller"]))
    asked.OnAccept()
    g.run()
    check("then only the chosen lines are left", names(), ["Mage-Realm"])
    count = len(g.popups)
    g.fill(row, g.SpamFolderFrameList.rows[1])
    row.check.checked = False
    row.check.scripts.OnClick(row.check)
    g.run()
    click("SpamFolderFrameEmpty")
    check("unticked, it is an ordinary line again", (names(), len(g.popups) - count, g.StaticPopupDialogs.SPAMFOLDER_EMPTY.text),
          (["Mage-Realm"], 1, "Take 1 line out of the folder?  Lines you always hide stay."))
    g.StaticPopupDialogs.SPAMFOLDER_EMPTY.OnAccept()
    g.run()
    click("SpamFolderFrameEmpty")
    check("an empty folder asks nothing", (names(), len(g.popups) - count), ([], 1))
    redrawn = []
    real = g.NS.RecordsChanged
    g.NS.RecordsChanged = lambda *args: (redrawn.append(1), real(*args))[1]
    g.slash("60")
    check("a new hide time redraws the open window (its note names it)", (bool(redrawn), "for 1 hour" in g.NS.KeptText()), (True, True))
    g.NS.RecordsChanged = real
    g.slash("30")
    click("SpamFolderFrameOptions")
    check("the Options button", (g.SpamFolderFrame.shown, g.opened), (False, 77))
    g.slash("")
    g.slash("")
    check("/spamfolder closes the open window", g.SpamFolderFrame.shown, False)

    old = ('clock = 5000000 SpamFolderDB = { welcomed = true, keep = 7, records = {'
           ' old = { name = "A", text = "an old line of chat", hidden = 3, last = 5000000 - 8 * 86400 },'
           ' new = { name = "B", text = "a newer line of chat", hidden = 1, last = 5000000 - 6 * 86400 },'
           ' kept = { name = "C", text = "a chosen line of chat", hidden = 1, last = 1, always = true }, bad = 5 } }')
    lua, g = fresh(WITH_TAB + " " + old)
    check("at login: older than the 7 days dropped, chosen lines kept", sorted(g.SpamFolderDB.records.keys()), ["kept", "new"])
    g.settings.SPAMFOLDER_KEEP.SetValue(g.settings.SPAMFOLDER_KEEP, 3)
    check("a shorter time set in the options", (g.SpamFolderDB.keep, sorted(g.SpamFolderDB.records.keys())), (3, ["kept"]))
    g.settings.SPAMFOLDER_KEEP.SetValue(g.settings.SPAMFOLDER_KEEP, 0)
    g.chat("CHANNEL", AD, "Seller", 1)
    g.chat("CHANNEL", AD, "Seller", 2)
    check("until logout: kept while playing", (len(list(g.SpamFolderDB.records.keys())), "keeps them until you log out" in g.slash("status")), (2, True))
    lua, g = fresh(WITH_TAB + " " + old.replace("keep = 7", "keep = 0"))
    check("until logout: gone at the next login", sorted(g.SpamFolderDB.records.keys()), ["kept"])
    lua, g = fresh(WITH_TAB + " " + old.replace("keep = 7", "keep = -1"))
    check("forever: nothing dropped for its age", sorted(g.SpamFolderDB.records.keys()), ["kept", "new", "old"])
    check("... and status and the window say so", ("keeps them forever" in g.slash("status"), g.NS.KeptText().startswith("This list keeps lines forever;")), (True, True))
    keep_row = [r for r in g.rows.values() if r.kind == "dropdown" and r.setting.name == "Keep hidden lines for"][0]
    check("Forever is one of the choices, last", [(o.value, o.label) for o in keep_row.options().values()][-1], (-1, "Forever"))

    lua, g = fresh(WITH_TAB + " SpamFolderDB = { welcomed = true }")
    lua.execute('for i = 1, 2700 do SpamFolderDB.records["x" .. i] = { name = "N", text = "line number " .. i, hidden = 1, last = clock - 3000 + i } end')
    g.settings.SPAMFOLDER_KEEP.SetValue(g.settings.SPAMFOLDER_KEEP, 14)
    check("never more than 2000 lines, the oldest go", (len(list(g.SpamFolderDB.records.keys())), g.SpamFolderDB.records.x700, bool(g.SpamFolderDB.records.x701)),
          (2000, None, True))
    check("the choices for how long", [(o.value, o.label) for o in g.rows[14].options().values()],
          [(0, "Until I log out"), (1, "1 day"), (3, "3 days"), (7, "7 days"), (14, "14 days"), (30, "30 days"), (-1, "Forever")])


def folder_rows():
    """Rows of the folder: the line as it reads is searched and sorted; names and links act as they do in chat."""
    lua, g = fresh(WITH_TAB)
    item = "WTS |cnIQ4:|Hitem:12345::::::::60:::::|h[Hide of the Wild]|h|r cheap, whisper me"
    craft = "|cffffd000|Htrade:Player-1-Smith:2018:164|h[Blacksmithing]|h|r LFW  your mats"
    for line, (text, sender) in enumerate([(item, "Mage"), (item, "Mage"), (craft, "Smith"), (craft, "Smith"),
                                           ("an ordinary line said twice", "Lead"), ("an ordinary line said twice", "Lead")]):
        g.chat("CHANNEL", text, sender, line + 1)
    mage = g.SpamFolderDB.records["Player-1-Mage\n" + item.lower()]
    check("the class is noted with the line while the game knows it", (mage["class"], g.SpamFolderDB.records["Player-1-Lead\nan ordinary line said twice"]["class"]),
          ("MAGE", None))
    check("a name's menu shows the line as it reads", [e.text for e in g.menu("Mage", 1).values() if e.kind == "button"],
          ["Always hide: WTS [Hide of the Wild] cheap, wh..."])

    def names():
        return [row.record.name for row in g.SpamFolderFrameList.rows.values()]

    def search(words):
        g.SpamFolderFrameSearch.text = words
        g.SpamFolderFrameSearch.scripts.OnTextChanged(g.SpamFolderFrameSearch)
        return names()

    g.slash("")
    check("the codes of a link or a colour are not searched", (search("item"), search("iq4"), search("cffffd000"), search("trade:")), ([], [], [], []))
    check("what a link reads as is", (search("hide of the wild"), search("[Blacksmithing] lfw your")), (["Mage"], ["Smith"]))
    search("")
    g.SpamFolderFrameSort_text.scripts.OnClick(g.SpamFolderFrameSort_text)
    g.run()
    check("sorted by the line as it reads", names(), ["Smith", "Lead", "Mage"])

    def owner_is(frame):
        """Whether the tooltip belongs to this frame, asked inside Lua where two tables can be compared."""
        g.probe = frame
        return lua.eval("GameTooltip.owner == probe")

    def row_of(name):
        row = lua.eval('CreateFrame("Button")')
        g.fill(row, [r for r in g.SpamFolderFrameList.rows.values() if r.record.name == name][0])
        return row

    row = row_of("Mage")
    check("a name: class colour, and the link chat puts on a name", (row.cells.name.text, row.links), ("|Hplayer:Mage|h|cff3fc7ebMage|r|h", True))
    check("a name of a player the game does not know: plain", row_of("Lead").cells.name.text, "|Hplayer:Lead|hLead|h")
    mage["class"] = None
    check("a line from before the class was noted: asked from the game", row_of("Mage").cells.name.text, "|Hplayer:Mage|h|cff3fc7ebMage|r|h")
    row.scripts.OnEnter(row)
    tip = g.GameTooltip
    check("a row's tooltip: beside the pointer",
          (tip.anchor, tip.lines[1], tip.lines[len(tip.lines)]),
          ("ANCHOR_CURSOR_RIGHT", "Mage in Trade", "Right-click: a menu for this line."))
    row.scripts.OnHyperlinkEnter(row, "item:12345::::::::60:::::")
    check("pointing at an item link shows the item", (tip.link, owner_is(row), tip.anchor), ("item:12345::::::::60:::::", True, "ANCHOR_CURSOR_RIGHT"))
    row.scripts.OnHyperlinkEnter(row, "trade:Player-1-Smith:2018:164")
    check("pointing at another kind of link: the row's tooltip", (tip.link, tip.lines[1]), (None, "Mage in Trade"))
    row.scripts.OnHyperlinkEnter(row, "item:0")
    check("a link the game's tooltip refuses: the row's tooltip", tip.lines[1], "Mage in Trade")
    row.over = True
    row.scripts.OnHyperlinkLeave(row)
    check("off the link, still on the row: the row's tooltip", (owner_is(row), tip.lines[1]), (True, "Mage in Trade"))
    row.over = False
    row.scripts.OnHyperlinkLeave(row)
    check("off the row: no tooltip", tip.owner, None)

    entry = lua.eval('CreateFrame("Button")')
    g.SpamFolder_AddonCompartmentEnter("SpamFolder", entry)
    lines = list(tip.lines.values())
    check("the game's list of addons: the button's tooltip without the dragging", (owner_is(entry), lines[0], "Drag: move this button" in lines, "Click: open the folder" in lines),
          (True, "Spam Folder", False, True))
    g.SpamFolder_AddonCompartmentLeave("SpamFolder", entry)
    check("and it goes away", tip.owner, None)
    check("the TOC names both", all(("## AddonCompartmentFunc%s: SpamFolder_AddonCompartment%s" % pair) in TOC for pair in (("OnEnter", "Enter"), ("OnLeave", "Leave"))), True)


def folder_window():
    """The folder window: its size, the corner that resizes it, and what is remembered of both."""
    lua, g = fresh(WITH_TAB)
    g.chat("CHANNEL", AD, "Seller", 1)
    g.chat("CHANNEL", AD, "Seller", 2)
    g.slash("")
    frame, grip = g.SpamFolderFrame, g.SpamFolderFrameResize
    check("the window: its usual size, and how far it can be dragged", (frame.w, frame.h, frame.resizable, list(frame.bounds.values())),
          (880, 520, True, [680, 320, 1800, 1200]))
    row = lua.eval('CreateFrame("Button")')
    g.fill(row, g.SpamFolderFrameList.rows[1])

    def at(region):
        return [(p.point, p.at, p.x) for p in region.points.values()]

    check("columns before the line: from the left edge", (at(row.cells.last), at(row.cells.where), row.cells.where.w), ([("LEFT", "LEFT", 4)], [("LEFT", "LEFT", 226)], 108))
    check("the line: between them, so it grows with the window", (at(row.cells.text), row.cells.text.w), ([("LEFT", "LEFT", 342), ("RIGHT", "RIGHT", -144)], None))
    check("columns after the line: from the right edge", (at(row.cells.hidden), at(row.check)), ([("LEFT", "RIGHT", -136)], [("LEFT", "RIGHT", -58)]))
    check("the headings stand over their columns", (at(g.SpamFolderFrameSort_where), at(g.SpamFolderFrameSort_text), at(g.SpamFolderFrameSort_always)),
          ([("BOTTOMLEFT", "TOPLEFT", 222)], [("BOTTOMLEFT", "TOPLEFT", 338), ("BOTTOMRIGHT", "TOPRIGHT", -140)], [("BOTTOMLEFT", "TOPRIGHT", -84)]))
    check("the Options button leaves the corner free", (at(g.SpamFolderFrameOptions), at(grip)), ([("BOTTOMRIGHT", "BOTTOMRIGHT", -24)], [("BOTTOMRIGHT", "BOTTOMRIGHT", -4)]))

    grip.scripts.OnMouseDown(grip)
    check("the corner drags the size", frame.sizing, "BOTTOMRIGHT")
    lua.execute('SpamFolderFrame.w, SpamFolderFrame.h = 1203.6, 512.2 SpamFolderFrame.points = { { point = "TOPLEFT", at = "TOPLEFT", x = 40, y = -60 } }')
    grip.scripts.OnMouseUp(grip)
    w = g.SpamFolderDB.window
    check("let go: place and size are kept", (frame.sizing, w.point, w.relative, w.x, w.y, w.width, w.height), (None, "TOPLEFT", "TOPLEFT", 40, -60, 1204, 512))
    lua.execute('SpamFolderFrame.points = { { point = "TOP", at = "TOP", x = 5, y = -9 } }')
    frame.scripts.OnDragStop(frame)
    w = g.SpamFolderDB.window
    check("moved: the size is kept with the new place", (w.point, w.x, w.width, w.height), ("TOP", 5, 1204, 512))

    saved = ' SpamFolderDB = { welcomed = true, window = { point = "TOPLEFT", relative = "TOPLEFT", x = 40, y = -60, width = %s, height = %s } }'
    lua, g = fresh(WITH_TAB + saved % (1204, 512))
    g.slash("")
    check("opened in a later session: as it was left", (g.SpamFolderFrame.w, g.SpamFolderFrame.h, at(g.SpamFolderFrame)), (1204, 512, [("TOPLEFT", "TOPLEFT", 40)]))
    lua, g = fresh(WITH_TAB + saved % (9000, 10))
    g.slash("")
    check("a kept size out of bounds is brought back in", (g.SpamFolderFrame.w, g.SpamFolderFrame.h), (1800, 320))
    lua, g = fresh(WITH_TAB + ' SpamFolderDB = { welcomed = true, window = { point = "CENTER", x = 12, y = 34 } }')
    g.slash("")
    check("a place kept by an earlier version: the usual size there", (g.SpamFolderFrame.w, g.SpamFolderFrame.h, at(g.SpamFolderFrame)), (880, 520, [("CENTER", "CENTER", 12)]))


def folder_clicks():
    """A click on a row shows its line above the list, with what can be done with it; the right button adds a menu."""
    lua, g = fresh(WITH_TAB)
    ad = "WTS |cnIQ4:|Hitem:12345::::::::60:::::|h[Hide of the Wild]|h|r cheap, more on discord.gg/example"
    said = [(ad, "Mage"), ("an ordinary line said twice", "Lead"), ("a third line, said twice", "Smith")]
    for line, (text, sender) in enumerate([pair for pair in said for _ in (1, 2)]):
        g.chat("CHANNEL", text, sender, line + 1)
    key = "Player-1-Mage\n" + ad.lower()
    g.slash("")
    pane, tip = g.SpamFolderFramePane, g.GameTooltip
    buttons = {name: g["SpamFolderFrame" + name] for name in ("Whisper", "Copy", "Always", "TakeOut")}

    def names():
        return [row.record.name for row in g.SpamFolderFrameList.rows.values()]

    def on_screen():
        """Row frames for the lines of the list, as the game would have them on screen."""
        rows = {}
        for data in g.SpamFolderFrameList.rows.values():
            rows[data.record.name] = lua.eval('CreateFrame("Button")')
            g.fill(rows[data.record.name], data)
        g.SpamFolderFrameList.live = lua.table_from(list(rows.values()))
        return rows

    def menu(row):
        row.scripts.OnClick(row, "RightButton")
        return [(e.kind, e.text) for e in g.context.entries.values()]

    def press(row, text):
        row.scripts.OnClick(row, "RightButton")
        [e for e in g.context.entries.values() if e.text == text][0].click()

    def push(name):
        buttons[name].scripts.OnClick(buttons[name])

    def offered():
        return [name for name, button in buttons.items() if button.shown]

    def owner_is(frame):
        g.probe = frame
        return lua.eval("GameTooltip.owner == probe")

    check("nothing clicked yet: a word on what a click does, and no buttons",
          (pane.head.text, "Click a line in the list" in pane.body.text, offered()), ("", True, []))
    rows = on_screen()
    row = rows["Mage"]
    check("a row takes both mouse buttons", list(row.clicks.values()), ["LeftButtonUp", "RightButtonUp"])
    row.scripts.OnClick(row, "LeftButton")
    head = pane.head.text
    check("a click shows the line above the list: who, where, how often, and all of the line",
          (head.startswith("|Hplayer:Mage|h|cff3fc7ebMage|r|h|cff999999 in Trade.  Hidden 1 time, first on "), head.endswith(".|r"), pane.body.text, offered()),
          (True, True, ad, ["Whisper", "Copy", "Always", "TakeOut"]))
    check("it starts no whisper", len(g.told), 0)
    check("the clicked row is marked, the others are not", {name: r.mark.shown for name, r in rows.items()}, {"Mage": True, "Lead": False, "Smith": False})
    again = lua.eval('CreateFrame("Button")')
    g.fill(again, [r for r in g.SpamFolderFrameList.rows.values() if r.record.name == "Mage"][0])
    check("a row scrolled back into view is marked as it is filled", again.mark.shown, True)
    row.scripts.OnEnter(row)
    check("a row's tooltip says what the clicks do", (tip.lines[len(tip.lines) - 1], tip.lines[len(tip.lines)]),
          ("Click: show this line above the list, to read it and work with it.", "Right-click: a menu for this line."))

    push("Whisper")
    check("Whisper", list(g.told.values()), ["Mage"])
    push("Copy")
    box = g.StaticPopupDialogs.SPAMFOLDER_COPY
    lua.execute('copied = {} local box = { SetText = function(_, t) copied.text = t end, HighlightText = function() copied.marked = true end,'
                ' SetFocus = function() end } StaticPopupDialogs.SPAMFOLDER_COPY.OnShow({ GetEditBox = function() return box end })')
    check("Copy: the line as it reads, in a box without a length limit",
          (g.popups[len(g.popups)], box.hasEditBox, box.maxLetters, g.copied.text, g.copied.marked, "This line of Mage" in box.text),
          ("SPAMFOLDER_COPY", True, 0, "WTS [Hide of the Wild] cheap, more on discord.gg/example", True, True))
    push("Always")
    check("Always hide: at once, and the button turns",
          (g.SpamFolderDB.records[key].always, buttons["Always"].text, "  You always hide it.|r" in pane.head.text), (True, "Stop hiding", True))
    push("Always")
    check("and off again", (g.SpamFolderDB.records[key].always, buttons["Always"].text, "always" in pane.head.text), (None, "Always hide", False))
    g.run()

    pane.scripts.OnHyperlinkClick(pane, "player:Mage", "|Hplayer:Mage|hMage|h", "RightButton")
    check("above the list a click on the name or a link goes to the game", list(g.refs[len(g.refs)].values()), ["player:Mage", "|Hplayer:Mage|hMage|h", "RightButton"])
    pane.scripts.OnHyperlinkEnter(pane, "item:12345::::::::60:::::")
    check("pointing at an item link there shows the item", (tip.link, owner_is(pane), tip.anchor), ("item:12345::::::::60:::::", True, "ANCHOR_CURSOR_RIGHT"))
    pane.scripts.OnHyperlinkEnter(pane, "player:Mage")
    check("pointing at the name says what a click on it does", list(tip.lines.values()), ["Mage", "Click: whisper", "Right-click: the game's menu for this player"])
    pane.scripts.OnHyperlinkEnter(pane, "trade:Player-1-Smith:2018:164")
    check("another kind of link: no tooltip", tip.owner, None)
    pane.scripts.OnHyperlinkEnter(pane, "player:Mage")
    pane.scripts.OnHyperlinkLeave(pane)
    check("off the name: no tooltip", tip.owner, None)

    refs = len(g.refs)
    row.scripts.OnHyperlinkClick(row, "player:Lead", "|Hplayer:Lead|hLead|h", "LeftButton")
    check("in the list a click on a name is a click on its line", (len(g.refs), pane.record.name, len(g.told)), (refs, "Mage", 1))
    g.modifier = True
    row.scripts.OnHyperlinkClick(row, "item:12345::::::::60:::::", "[Hide of the Wild]", "LeftButton")
    g.modifier = False
    check("with Shift held it goes to the game", list(g.refs[len(g.refs)].values()), ["item:12345::::::::60:::::", "[Hide of the Wild]", "LeftButton"])

    other = rows["Lead"]
    check("the right button: the line is shown above the list, and a menu opens", (menu(other), pane.record.name, other.mark.shown, row.mark.shown),
          ([("title", "Lead"), ("button", "Whisper"), ("button", "Copy the line"), ("button", "Always hide this line"), ("button", "Take it out of the folder")],
           "Lead", True, False))
    press(other, "Whisper")
    check("Whisper in the menu", list(g.told.values()), ["Mage", "Lead"])
    press(other, "Always hide this line")
    g.run()
    check("Always hide in the menu", (menu(other)[3], buttons["Always"].text), (("button", "Stop always hiding this line"), "Stop hiding"))
    press(other, "Stop always hiding this line")
    g.run()

    order = names()
    place = order.index("Mage")
    after = order[place + 1] if place + 1 < len(order) else order[place - 1]
    press(other, "Take it out of the folder")
    check("a line taken out by the menu while it is shown above: the next one is shown", (names(), pane.record.name),
          ([name for name in order if name != "Lead"], [name for name in order if name != "Lead"][min(order.index("Lead"), len(order) - 2)]))
    rows = on_screen()
    rows["Mage"].scripts.OnClick(rows["Mage"], "LeftButton")
    order = names()
    push("TakeOut")
    left = [name for name in order if name != "Mage"]
    check("Take out: gone from the folder and the list at once, and the next line is shown",
          (g.SpamFolderDB.records[key], names(), pane.record.name, "The folder holds 1 line " in g.slash("status")), (None, left, left[0], True))
    g.SpamFolderFrameSearch.text = "no line reads like this"
    g.SpamFolderFrameSearch.scripts.OnTextChanged(g.SpamFolderFrameSearch)
    check("a search that leaves the shown line out of the list: it is no longer shown", (pane.record, offered(), names()), (None, [], []))
    g.SpamFolderFrameSearch.text = ""
    g.SpamFolderFrameSearch.scripts.OnTextChanged(g.SpamFolderFrameSearch)
    lua.execute('for _, record in pairs(SpamFolderDB.records) do record.name = "?" end')
    rows = on_screen()
    last = list(rows.values())[0]
    last.scripts.OnClick(last, "LeftButton")
    told = len(g.told)
    push("Whisper")
    check("a line whose player is not known: no link on the name, and no whisper", (pane.head.text.startswith("?|cff999999"), buttons["Whisper"].enabled, len(g.told)), (True, False, told))
    push("TakeOut")
    check("the last line taken out: nothing is shown", (names(), pane.record, offered()), ([], None, []))


BROKER = """
LibStub = { libs = {} }
function LibStub:GetLibrary(name, silent)
  if not self.libs[name] and not silent then error("no library named " .. name) end
  return self.libs[name]
end
broker = { made = {}, calls = 0 }
function broker:NewDataObject(name, object)
  self.calls = self.calls + 1
  if self.made[name] then error("the name is taken") end
  self.made[name] = object
  return object
end
LibStub.libs["LibDataBroker-1.1"] = broker
"""


def other_addons():
    """What other addons find: a feed for info bars where one brought LibDataBroker along, and names to reach."""
    lua, g = fresh(WITH_TAB)
    check("no library: nothing is asked of one", g.LibStub, None)
    lua.execute(BROKER)
    g.fire("ADDON_LOADED", "SomeBar")
    feed = g.broker.made["Spam Folder"]
    check("an addon that loads later brings the library: the feed is made",
          (feed.type, feed.label, feed.text, feed.icon, list(feed.iconCoords.values())),
          ("data source", "Spam Folder", "0 hidden", "Interface\\AddOns\\SpamFolder\\Icon", [0.07, 0.93, 0.07, 0.93]))
    g.fire("ADDON_LOADED", "Another")
    check("once", g.broker.calls, 1)

    lua, g = fresh(WITH_TAB + BROKER)
    feed = g.broker.made["Spam Folder"]
    check("the library is there at login: the feed is made", (g.broker.calls, feed.text, feed.value, feed.suffix), (1, "0 hidden", "0", "hidden"))
    g.chat("CHANNEL", AD, "Seller", 1)
    g.chat("CHANNEL", AD, "Seller", 2)
    check("it counts the hidden lines", (feed.text, feed.value), ("1 hidden", "1"))
    g.slash("off")
    check("switched off", (feed.text, feed.value, feed.suffix), ("Off", "Off", ""))
    g.slash("on")
    check("and on again", feed.text, "1 hidden")
    tip = g.GameTooltip
    lua.execute('GameTooltip:SetOwner(UIParent, "ANCHOR_NONE")')
    feed.OnTooltipShow(tip)
    check("its tooltip: the minimap button's, without the dragging", list(tip.lines.values()),
          ["Spam Folder", "On.  Hidden since login: 1 of 2 lines.", "In the folder: 1 line.", "Click: open the folder", "Right-click: options"])
    feed.OnTooltipShow(None)
    feed.OnClick(None, "LeftButton")
    check("a click opens the folder", g.SpamFolderFrame.shown, True)
    check("every part of the folder has a name", [name for name in ("SpamFolderFrameSearch", "SpamFolderFrameOnly", "SpamFolderFrameList",
          "SpamFolderFrameScrollBar", "SpamFolderFrameEmpty", "SpamFolderFrameOptions", "SpamFolderFrameSwitch", "SpamFolderFrameResize")
          if g[name] is None], [])
    feed.OnClick(None, "RightButton")
    check("a right-click opens the options", g.opened, 77)

    lua, g = fresh(WITH_TAB + BROKER + 'broker.made["Spam Folder"] = { text = "of another addon" }')
    g.chat("CHANNEL", AD, "Seller", 1)
    g.chat("CHANNEL", AD, "Seller", 2)
    check("the name is taken: that feed is left alone, and hiding goes on",
          (g.broker.made["Spam Folder"].text, "Hidden since login: 1 of 2 lines" in g.slash("status")), ("of another addon", True))
    lua, g = fresh(WITH_TAB + '\nLibStub = { GetLibrary = function() error("broken") end }')
    check("a library that fails: nothing goes wrong", "Spam Folder: on" in g.slash("status"), True)


def introduction():
    """What a player sees the first time, and where ideas and bug reports go."""
    lua, g = fresh(WITH_TAB)
    first = g.StaticPopupDialogs.SPAMFOLDER_WELCOME
    check("shown once at the first login", (list(g.popups.values()), g.SpamFolderDB.welcomed), (["SPAMFOLDER_WELCOME"], True))
    check("it says what to do", ("Click the minimap button to open the folder" in first.text, "Right-click a player's name" in first.text,
                                 "%" in first.text), (True, True, False))
    check("nothing to do when the tab is there", (first.button1, first.button2, "reload" in first.text), ("Okay", None, False))
    lua, g = fresh(WITH_TAB + " SpamFolderDB = { welcomed = true }")
    check("not shown again", len(g.popups), 0)
    g.rows[22].click()
    check("the options page shows it again", (g.rows[22].text, list(g.popups.values())), ("Show it", ["SPAMFOLDER_WELCOME"]))
    g.rows[23].click()
    where = g.StaticPopupDialogs.SPAMFOLDER_FEEDBACK
    check("the address box has no length limit", where.maxLetters, 0)
    check("ideas and bug reports", (g.rows[23].text, "https://example.test/spam-folder" in where.text, "Spam Folder 9.9.9" in where.text, where.hasEditBox),
          ("Show the address", True, True, True))
    lua.execute('box = { SetText = function(self, t) self.text = t end, HighlightText = function(self) self.marked = true end,'
                ' SetFocus = function() end } StaticPopupDialogs.SPAMFOLDER_FEEDBACK.OnShow({ GetEditBox = function() return box end })')
    check("the address is ready to copy", (g.box.text, g.box.marked), ("https://example.test/spam-folder", True))

    lua, g = fresh("game_windows()")
    first = g.StaticPopupDialogs.SPAMFOLDER_WELCOME
    check("the game's own chat: the introduction offers the reload the tab needs",
          (list(g.popups.values()), "The Spam tab appears after a reload." in first.text, first.button1, first.button2),
          (["SPAMFOLDER_WELCOME"], True, "Reload now", "Later"))
    first.OnAccept()
    check("Reload now reloads", g.reloaded, True)
    lua, g = fresh("game_windows() SpamFolderDB = { welcomed = true }")
    check("later the tab is asked for with its own dialog", (list(g.popups.values()), g.StaticPopupDialogs.SPAMFOLDER_RELOAD.button1),
          (["SPAMFOLDER_RELOAD"], "Reload now"))

    lua, g = fresh(WITH_TAB + " combat = true")
    check("not in the middle of a fight", len(g.popups), 0)
    g.combat = False
    g.fire("PLAYER_REGEN_ENABLED")
    check("but after it", list(g.popups.values()), ["SPAMFOLDER_WELCOME"])
    lua, g = fresh(WITH_TAB + " StaticPopupDialogs, StaticPopup_Show = nil, nil")
    check("without the game's dialog box it is written to chat", str(g.printed[1]).startswith("Spam Folder: Spam Folder is on.  When a player"), True)


def minimap_and_options():
    """The minimap button, the game's own addon list, and the options page."""
    lua, g = fresh(WITH_TAB)
    b = g.SpamFolderMinimapButton
    check("minimap button", (b.kind, b.shown, lua.eval("SpamFolderMinimapButton.parent == Minimap")), ("Button", True, True))
    check("at the lower left of the minimap", (round(b.points[1].x), round(b.points[1].y)), (-68, -32))
    g.chat("CHANNEL", AD, "Seller", 1)
    g.chat("CHANNEL", AD, "Seller", 2)
    b.scripts.OnEnter(b)
    check("its tooltip", list(g.GameTooltip.lines.values()),
          ["Spam Folder", "On.  Hidden since login: 1 of 2 lines.", "In the folder: 1 line.", "Click: open the folder",
           "Right-click: options", "Drag: move this button"])
    b.scripts.OnClick(b, "LeftButton")
    check("click opens the folder", g.SpamFolderFrame.shown, True)
    b.scripts.OnClick(b, "LeftButton")
    check("and closes it", g.SpamFolderFrame.shown, False)
    b.scripts.OnClick(b, "RightButton")
    check("right-click opens the options", g.opened, 77)
    g.opened, g.combat = None, True
    b.scripts.OnClick(b, "RightButton")
    check("not during a fight", (g.opened, g.printed[len(g.printed)]), (None, "Spam Folder: the options cannot be opened during a fight."))
    g.combat = False
    g.slash("off")
    b.scripts.OnEnter(b)
    check("switched off: grey, and the tooltip says so", (b.icon.grey, g.GameTooltip.lines[2]), (True, "Off.  Nothing is hidden."))
    check("the options page shows it", g.settings.SPAMFOLDER_ENABLED.GetValue(g.settings.SPAMFOLDER_ENABLED), False)
    g.slash("on")
    check("and on again", (g.SpamFolderDB.enabled, b.icon.grey), (True, False))

    lua.execute("cursor = { 500, 600 }")
    b.scripts.OnDragStart(b)
    b.scripts.OnUpdate(b)
    b.scripts.OnDragStop(b)
    check("dragged to the top", (g.SpamFolderDB.buttonAngle, round(b.points[1].x), round(b.points[1].y), b.scripts.OnUpdate),
          (90, 0, 75, None))
    lua.execute('function GetMinimapShape() return "SQUARE" end cursor = { 600, 600 }')
    b.scripts.OnDragStart(b)
    b.scripts.OnUpdate(b)
    b.scripts.OnDragStop(b)
    check("square minimap: into the corner", (g.SpamFolderDB.buttonAngle, round(b.points[1].x), round(b.points[1].y)), (45, 75, 75))

    check("/spamfolder minimap hides it", (g.slash("minimap"), g.SpamFolderDB.button, b.shown),
          ("Spam Folder: the minimap button is hidden.", False, False))
    check("and shows it", (g.slash("minimap"), b.shown), ("Spam Folder: the minimap button is shown.", True))
    g.settings.SPAMFOLDER_BUTTON.SetValue(g.settings.SPAMFOLDER_BUTTON, False)
    check("the option hides it", b.shown, False)

    g.SpamFolder_AddonCompartmentClick("SpamFolder", "LeftButton")
    check("the game's addon list: click opens the folder", g.SpamFolderFrame.shown, True)
    g.opened = None
    g.SpamFolder_AddonCompartmentClick("SpamFolder", "RightButton")
    check("the game's addon list: right-click opens the options", g.opened, 77)

    check("options page", [(r.kind, r.name) for r in g.rows.values()], [
        ("header", "Repeated lines"),
        ("checkbox", "Hide repeated chat lines"),
        ("dropdown", "How long a repeat stays hidden"),
        ("button", "Lines seen so far"),
        ("header", "Where repeats are hidden"),
        ("checkbox", "In channels"),
        ("checkbox", "In /say"),
        ("checkbox", "In /yell"),
        ("checkbox", "In custom emotes"),
        ("header", "The Spam tab"),
        ("checkbox", "List hidden lines in a chat tab named Spam"),
        ("button", "A closed Spam tab"),
        ("header", "The folder"),
        ("dropdown", "Keep hidden lines for"),
        ("header", "Lines you chose yourself"),
        ("button", "Lines you always hide"),
        ("header", "Phrases of your own"),
        ("button", "Lines with these words are hidden"),
        ("header", "Minimap button"),
        ("checkbox", "Show the minimap button"),
        ("header", "Help"),
        ("button", "Short introduction"),
        ("button", "Ideas and bug reports"),
    ])
    check("registered with the game", g.registered, "Spam Folder")
    check("every row explains itself", [r.name for r in g.rows.values() if r.kind != "header" and not r.tooltip], [])

    lua, g = fresh(WITH_TAB + " SpamFolderDB = { button = false }")
    check("button switched off: not made", g.SpamFolderMinimapButton, None)
    check("saved settings get the new switches", (g.SpamFolderDB.channels, g.SpamFolderDB.say, g.SpamFolderDB.yell, g.SpamFolderDB.emote, g.SpamFolderDB.keep),
          (True, True, True, True, 7))

    lua, g = fresh(WITH_TAB + " Settings, Menu, Minimap, GameTooltip = nil, nil, nil, nil")
    g.chat("CHANNEL", AD, "Seller", 1)
    check("a game without these parts: still filters", (g.chat("CHANNEL", AD, "Seller", 2), g.SpamFolderMinimapButton), (True, None))
    check("and still takes commands", ("Spam Folder: off" in g.slash("off"), g.slash("minimap"), g.SpamFolderDB.minutes if g.slash("45") else 0),
          (True, "Spam Folder: the minimap button is hidden.", 45))
    g.SpamFolder_AddonCompartmentClick("SpamFolder", "RightButton")


def review_171():
    """Found by the review before 1.7.1."""
    def remembered(g):
        return tuple(g.NS.Remembered()) if g.NS.Remembered else (-1, -1, -1, -1)
    # the options window: settings changed and not yet applied are kept
    lua, g = fresh(WITH_TAB + ' SpamFolderDB = { welcomed = true }')
    g.SettingsPanel.shown = True
    lua.execute("SettingsPanel.HasUnappliedSettings = function() return true end")
    g.rows[18].click()
    frame = g.SpamFolderFrame
    check("changes waiting in the options: they stay open, the folder opens above them",
          (g.rows[18].text, g.SettingsPanel.shown, frame.shown, frame.strata), ("Open the list", True, True, "DIALOG"))
    frame.Hide(frame)
    if frame.scripts.OnHide:
        frame.scripts.OnHide(frame)
    check("and back to its own level once closed", frame.strata, "MEDIUM")
    lua.execute("SettingsPanel.HasUnappliedSettings = function() return false end")
    g.rows[18].click()
    check("nothing waiting: the options close", (g.SettingsPanel.shown, frame.shown, frame.strata), (False, True, "MEDIUM"))

    # more lines than are remembered: only the oldest tenth goes, not half
    lua, g = fresh(WITH_TAB)
    g.slash("forever")
    lua.execute('for i = 1, 13000 do now = 1000 + i chat("CHANNEL", "LFM some dungeon run number " .. i .. " need all roles", "L" .. i, 1000 + i) end')
    kept = remembered(g)[0]
    check("13,000 lines: about the newest 11,000 are remembered",
          (10800 <= kept <= 12000,
           g.chat("CHANNEL", "LFM some dungeon run number 2000 need all roles", "L2000", 20000),
           g.chat("CHANNEL", "LFM some dungeon run number 1000 need all roles", "L1000", 20001)), (True, True, False))

    # back from a logout with a full memory: the next new line does not throw half of it away
    lua, g = fresh(WITH_TAB + ' SpamFolderDB = { welcomed = true, minutes = 0, seen = {} }'
                   ' for i = 1, 12000 do SpamFolderDB.seen["Player-1-R" .. i .. "\\nwts some restored thing number " .. i .. " whisper me"]'
                   ' = 1000000 - 100000 + i end')
    g.chat("CHANNEL", "WTS a brand new thing, whisper me now", "New", 1)
    check("12,000 lines back from a logout, then a new one: all still remembered",
          (g.chat("CHANNEL", "WTS some restored thing number 1 whisper me", "R1", 2), remembered(g)[0]), (True, 12001))

    # lines a phrase hides before they are ever shown: their counts and tab lines do not pile up all session
    lua, g = fresh(WITH_TAB + ' SpamFolderDB = { welcomed = true, phrases = { "boost*" } }')
    lua.execute('for i = 1, 7000 do chat("CHANNEL", "boosting run number " .. i .. " cheap and fast", "B" .. i, i) end')
    shown, sent, tab, intab = remembered(g)
    check("7,000 lines hidden by a phrase: what is kept about them stays bounded",
          (shown, sent <= 2600 + 3000, tab <= 2000, intab <= 2000), (0, True, True, True))
    check("and a repeat of a recent one still says how often it was sent",
          g.chat("CHANNEL", "boosting run number 7000 cheap and fast", "B7000", 7001), True)

    # other alphabets: letters are counted, not bytes, and capitals count as small letters
    lua, g = fresh(WITH_TAB + ' SpamFolderDB = { welcomed = true, phrases = { "спам" } }')
    g.chat("CHANNEL", "спасибо!", "Ru", 1)
    check("eight Cyrillic letters are a short line: never hidden", g.chat("CHANNEL", "спасибо!", "Ru", 2), False)
    egg = "|cffffffff|Hitem:2589::::::::33:9:::::::::|h[Egg]|h|r"
    g.chat("CHANNEL", egg, "Cook", 3)
    check("a link alone counts by its name: short", g.chat("CHANNEL", egg, "Cook", 4), False)
    check("a phrase in small letters finds it in capitals", g.chat("CHANNEL", "КУПИ СПАМ ДЕШЕВО У МЕНЯ", "Ru", 5), True)
    g.chat("CHANNEL", "ÜBER ALLES schöne grüße an alle", "De", 6)
    check("the same line with other capitals is a repeat", g.chat("CHANNEL", "über alles schöne grüße an alle", "De", 7), True)
    if g.NS.Lower:
        check("Greek too", g.NS.Lower("ΚΑΛΗΜΕΡΑ Σας"), "καλημερα σας")
        check("and the sign for times stays", g.NS.Lower("2×3 Ä"), "2×3 ä")
    else:
        failures.append("no NS.Lower")

    # a line chosen before 1.7.1, kept with its capitals: still hidden
    lua, g = fresh(WITH_TAB + ' SpamFolderDB = { welcomed = true, records = { ["Player-1-Ru\\nкупи ЗОЛОТО дешево сейчас"] ='
                   ' { always = true, name = "Ru", text = "купи ЗОЛОТО дешево сейчас", where = "", last = 0 } } }')
    check("a line chosen before 1.7.1 is still hidden", g.chat("CHANNEL", "купи ЗОЛОТО дешево сейчас", "Ru", 1), True)
    check("kept under its new key", [str(k) for k in g.SpamFolderDB.records.keys()], ["Player-1-Ru\nкупи золото дешево сейчас"])

    # custom emotes from before a reload can be chosen too
    lua, g = fresh(WITH_TAB)
    lua.execute('said[500] = { text = "WTS a thing from before the reload, whisper me", guid = "Player-1-Old", name = "Old" }')
    check("a custom emote from before a reload can be chosen", len(g.menu("Old", "500", "EMOTE")), 3)


with_spam_tab()
without_spam_tab()
game_chat()
counts_reset_switches()
through_a_reload()
longer_and_forever()
one_line_per_message()
tab_without_a_reload()
closer_to_the_game()
own_list()
phrases()
folder()
folder_rows()
folder_window()
folder_clicks()
other_addons()
introduction()
minimap_and_options()
review_171()
if failures:
    print("\n".join(failures))
    sys.exit(f"{len(failures)} failed")
print("SpamFolder: all checks passed")
