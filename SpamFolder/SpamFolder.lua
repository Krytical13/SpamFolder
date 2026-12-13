-- Spam Folder: a public chat line is shown the first time; the same player's exact repeats of it are hidden for a while,
-- listed in a chat tab named "Spam" and kept in a folder that can be read, searched and sorted (Folder.lua).  Nothing is
-- judged by its words, so a line is never hidden the first time it is said, unless the player chose that line or put
-- a phrase of their own on the phrase list.  That list is empty until the player adds to it.
local AddonName, NS = ...

local Defaults = {
	enabled = true, minutes = 30, list = true,
	channels = true, say = true, yell = true, emote = true,
	button = true, keep = 7,
}
local EVENTS = { "CHAT_MSG_CHANNEL", "CHAT_MSG_SAY", "CHAT_MSG_YELL", "CHAT_MSG_EMOTE" }
local SWITCH = { CHAT_MSG_CHANNEL = "channels", CHAT_MSG_SAY = "say", CHAT_MSG_YELL = "yell", CHAT_MSG_EMOTE = "emote" }
local SWITCH_NAMES = { { "channels", "channels" }, { "say", "/say" }, { "yell", "/yell" }, { "emote", "custom emotes" } }
local MIN_LENGTH = 12 -- shorter lines ("ty", "lol", "thanks") are never hidden by themselves
local MIN_MINUTES, MAX_MINUTES = 5, 43200 -- (30 days)
-- The times a repeat can stay hidden for, in minutes.  0: for good.
local MINUTE_CHOICES = { 5, 10, 15, 30, 60, 120, 240, 480, 1440, 4320, 10080, 43200, 0 }
local MAX_LINES, MAX_KEYS, MAX_CHOSEN, MAX_RECORDS = 1024, 3000, 500, 2000
local MAX_SEEN = MAX_KEYS * 4 -- how many shown lines are remembered at most
local MAX_STALE = 2000 -- how many replaced lines of the Spam tab are remembered, for Chattynator
local MAX_PHRASES, MAX_PHRASE, MIN_PHRASE = 50, 60, 2 -- the player's own phrases: how many, and how long each may be
-- How long a hidden line stays in the folder, in days.
local KEEP_CHOICES = {
	{ 0, "Until I log out" }, { 1, "1 day" }, { 3, "3 days" }, { 7, "7 days" }, { 14, "14 days" }, { 30, "30 days" },
}
local PLACES = { SAY = "Say", YELL = "Yell", EMOTE = "Emote" }
local TAB_NAME = "Spam"
local TAB_COLOUR = "8c8c8c"
local NOTE_COLOUR = "ff8c8c8c"
local PREVIEW_LENGTH = 32
local ICON = "Interface\\AddOns\\" .. AddonName .. "\\Icon"
local BUTTON_ANGLE = 205 -- degrees around the minimap, counted from its right side

local DB, CharDB
local ShownAt, Sent, Keys = {}, {}, 0 -- player and text -> when that line was last shown, and how often it was sent
local SweepAt = MAX_KEYS -- how many lines are remembered before the old ones are looked through
local Lines, Ring, RingAt = {}, {}, 0 -- chat line id -> what was decided, because one line reaches every chat window
local Hidden, Judged = 0, 0
local Feed, UpdateFeed -- what an info bar shows of this addon, where there is such a bar (made further down)
local RecordCount = 0 -- lines in the folder
local Frame = CreateFrame("Frame")

-- Forever hands addons some values they may not look at.  The game's check takes one value, so each is asked about.
local function Readable(...)
	local Check = _G.canaccessvalue
	if not Check then return true end
	for Index = 1, select("#", ...) do
		local Value = select(Index, ...)
		if Value ~= nil and not Check(Value) then return false end
	end
	return true
end

-- Two lines are the same line when this gives the same text: case and the amount of white space do not count.
local function Normal(Message)
	return (strtrim(Message):lower():gsub("%s+", " "))
end

-- {star}, {rt1} and the like as chat shows them.
local function WithIcons(Message)
	local Replace = C_ChatInfo and C_ChatInfo.ReplaceIconAndGroupExpressions
	if not Replace then return Message end
	local Ok, Text = pcall(Replace, Message, false, true)
	if Ok and type(Text) == "string" then return Text end
	return Message
end

-- The player's own lines and those of group members are always shown.
local function Mine(GUID)
	if type(GUID) ~= "string" then return false end
	if GUID == UnitGUID("player") then return true end
	local InGroup = (C_PartyInfo and C_PartyInfo.IsGUIDInGroup) or _G.IsGUIDInGroup
	return InGroup and InGroup(GUID) and true or false
end

local function Short(Name)
	return (_G.Ambiguate and _G.Ambiguate(Name, "short")) or Name
end

local function HowMany(Count)
	return Count == 1 and "1 line" or (Count .. " lines")
end

-- The class of a player the game has met, as it names classes ("MAGE"); nil for a player it does not know.
local function ClassOf(GUID)
	local Info = _G.GetPlayerInfoByGUID
	if type(GUID) ~= "string" or not Info then return nil end
	local _, Class = Info(GUID)
	return type(Class) == "string" and Class or nil
end

-- A chat line as it reads: without the codes for colours, links, pictures and line breaks.
local function Bare(Text)
	Text = Text:gsub("|c[nN][^:|]*:", ""):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|H.-|h(.-)|h", "%1")
	return (Text:gsub("|T.-|t", ""):gsub("|A.-|a", ""):gsub("|n", " "))
end

---------------------------------------------------------------------------------------------------------------------
-- The player's own phrases.  A line that has one of them is hidden the first time it is said.  The list is empty until
-- the player writes one: Spam Folder brings no phrases of its own and never adds any.
--
-- A phrase counts as whole words: "hr" hides "HR on plate" and "(HR)", not "three".  A * at its start or end stands for
-- any beginning or ending: "boost*" also hides "boosting".

local Phrases = {} -- { shown = "boost*", text = "boost", open = false, close = true }, in the order of DB.phrases
local LETTER = "[%w\128-\255]"
local PhrasesChanged -- set by the page of the options that shows the list

-- What the player typed as the phrase it is kept as, and its parts; nil when too little is left of it.
local function Phrase(Typed)
	local Shown = strtrim((tostring(Typed or ""):lower():gsub("%s+", " ")))
	local Open, Close = Shown:sub(1, 1) == "*", #Shown > 1 and Shown:sub(-1) == "*"
	local Text = strtrim((Shown:gsub("^%*+", ""):gsub("%*+$", "")))
	if #Text < MIN_PHRASE or #Text > MAX_PHRASE then return nil end
	return { shown = (Open and "*" or "") .. Text .. (Close and "*" or ""), text = Text, open = Open, close = Close }
end

local function ReadPhrases()
	Phrases = {}
	local Kept, Seen = {}, {}
	for _, Typed in ipairs(DB.phrases) do
		local Made = Phrase(Typed)
		if Made and not Seen[Made.shown] and #Phrases < MAX_PHRASES then
			Seen[Made.shown] = true
			Phrases[#Phrases + 1], Kept[#Kept + 1] = Made, Made.shown
		end
	end
	DB.phrases = Kept
	if PhrasesChanged then PhrasesChanged() end
end

-- The phrase of the player's that a line has, as the player wrote it; nil when it has none.
local function Blocked(Message)
	if not Phrases[1] then return nil end
	local Text = (Bare(Message):lower():gsub("%s+", " "))
	for _, Made in ipairs(Phrases) do
		local From = 1
		while true do
			local Start, End = Text:find(Made.text, From, true)
			if not Start then break end
			if (Made.open or not Text:sub(Start - 1, Start - 1):find(LETTER))
				and (Made.close or not Text:sub(End + 1, End + 1):find(LETTER)) then
				return Made.shown
			end
			From = Start + 1
		end
	end
end

local function PhraseText()
	return table.concat(DB.phrases, ", ")
end

local function PhraseStatus()
	local Count = #DB.phrases
	if Count == 0 then return "Spam Folder: no phrases of your own are hidden." end
	return ("Spam Folder: lines with %s are hidden the first time they are said: %s."):format(
		Count == 1 and "this phrase" or ("one of these " .. Count .. " phrases"), PhraseText())
end

-- Returns what to tell the player, and the phrase as it is kept when it was added.
local function AddPhrase(Typed)
	local Made = Phrase(Typed)
	if not Made then
		return ("Spam Folder: a phrase has %d to %d characters."):format(MIN_PHRASE, MAX_PHRASE)
	end
	for _, Old in ipairs(DB.phrases) do
		if Old == Made.shown then return 'Spam Folder: "' .. Made.shown .. '" is already on your list of phrases.' end
	end
	if #DB.phrases >= MAX_PHRASES then return "Spam Folder: your list of phrases is full (" .. MAX_PHRASES .. ")." end
	DB.phrases[#DB.phrases + 1] = Made.shown
	ReadPhrases()
	return PhraseStatus(), Made.shown
end

local function RemovePhrase(Typed)
	local Made = Phrase(Typed)
	for Index, Old in ipairs(DB.phrases) do
		if Made and Old == Made.shown then
			table.remove(DB.phrases, Index)
			ReadPhrases()
			return PhraseStatus()
		end
	end
	return 'Spam Folder: "' .. strtrim(tostring(Typed or "")) .. '" is not on your list of phrases.  ' .. PhraseStatus()
end

---------------------------------------------------------------------------------------------------------------------

-- Key, Sender and Message are kept for the lines a player may put on, or take off, their list.
local function Remember(LineID, Hide, Key, Sender, Message)
	RingAt = RingAt % MAX_LINES + 1
	local Old = Ring[RingAt]
	if Old then Lines[Old] = nil end
	Ring[RingAt], Lines[LineID] = LineID, { hide = Hide, key = Key, sender = Sender, text = Message }
	Judged = Judged + 1
	return Hide
end

-- How long a repeat stays hidden, in minutes.  0: for good.
local function Minutes()
	local Value = tonumber(DB and DB.minutes) or Defaults.minutes
	if Value <= 0 then return 0 end
	return math.max(MIN_MINUTES, math.min(MAX_MINUTES, math.floor(Value)))
end

local function Window()
	local Value = Minutes()
	return Value == 0 and math.huge or Value * 60
end

-- "45 minutes", "4 hours", "7 days", "forever"
local function InWords(Value)
	if Value == 0 then return "forever" end
	local Number, Unit = Value, "minute"
	if Value % 1440 == 0 then
		Number, Unit = Value / 1440, "day"
	elseif Value % 60 == 0 then
		Number, Unit = Value / 60, "hour"
	end
	return Number .. " " .. Unit .. (Number == 1 and "" or "s")
end

local function IsTabName(Name)
	return type(Name) == "string" and Name:lower() == TAB_NAME:lower()
end

---------------------------------------------------------------------------------------------------------------------
-- The Spam tab in Chattynator, which keeps its own chat windows.

local function ChattyAPI()
	local API = _G.Chattynator and _G.Chattynator.API
	if type(API) == "table" and API.GetWindowsAndTabs and API.AddMessageToWindowAndTab then return API end
end

-- Chattynator's own way for an addon to write into one tab: the window and tab number of the tab named TAB_NAME.
local function ChattyTab()
	local API = ChattyAPI()
	if not API then return end
	local Ok, Windows = pcall(API.GetWindowsAndTabs)
	if not Ok or type(Windows) ~= "table" then return end
	for WindowIndex, Tabs in ipairs(Windows) do
		if type(Tabs) == "table" then
			for TabIndex, Name in ipairs(Tabs) do
				if IsTabName(Name) then return API, WindowIndex, TabIndex end
			end
		end
	end
end

-- The tabs of Chattynator's first window in the profile this character uses.
local function ChattyTabList()
	local Config, Profile = _G.CHATTYNATOR_CONFIG, _G.CHATTYNATOR_CURRENT_PROFILE
	local Profiles = type(Config) == "table" and Config.Profiles
	local Current = type(Profiles) == "table" and type(Profile) == "string" and Profiles[Profile]
	local Windows = type(Current) == "table" and Current.windows
	local Tabs = type(Windows) == "table" and type(Windows[1]) == "table" and Windows[1].tabs
	if type(Tabs) == "table" then return Tabs, Profile end
end

-- Chattynator has no call for adding a tab, so the tab is added to its settings: an empty copy of one of its ordinary
-- tabs that shows this addon's lines only.  When the settings do not look as expected, nothing is touched.
local function MakeChattyTab()
	local API, Tabs = ChattyAPI(), ChattyTabList()
	if not API or not API.AddFilter or not API.RemoveFilter or not Tabs then return false end
	local Template
	for _, Tab in ipairs(Tabs) do
		if type(Tab) == "table" and Tab.custom == nil and not Tab.isTemporary and type(Tab.name) == "string"
			and type(Tab.groups) == "table" and type(Tab.channels) == "table" and type(Tab.addons) == "table"
			and type(Tab.filters) == "table" then
			Template = Tab
			break
		end
	end
	if not Template then return false end
	local New = {}
	for Key, Value in pairs(Template) do
		local Kind = type(Value)
		if Kind == "table" then
			New[Key] = {}
		elseif Kind == "boolean" then
			New[Key] = false
		elseif Kind == "string" and Key:find("Color$") then
			New[Key] = Value
		end
	end
	New.name = TAB_NAME
	New.addons[AddonName] = true
	if New.tabColor then New.tabColor = TAB_COLOUR end
	if New.notificationColor then New.notificationColor = TAB_COLOUR end
	table.insert(Tabs, New)
	-- Chattynator draws its tabs again when a filter is added or taken away.
	local function Accept() return true end
	API.AddFilter(Accept, 1, #Tabs)
	API.RemoveFilter(Accept, 1, #Tabs)
	return true
end

---------------------------------------------------------------------------------------------------------------------
-- The Spam tab in the game's own chat windows, which most other chat addons keep and restyle.

local function WindowCount()
	local Limits = _G.Constants and _G.Constants.ChatFrameConstants
	return (Limits and Limits.MaxChatWindows) or _G.NUM_CHAT_WINDOWS or 10
end

-- The chat window named TAB_NAME that is on screen as a tab or a window of its own.
local function GameTab()
	local Info = _G.GetChatWindowInfo
	if not Info then return end
	for Index = 1, WindowCount() do
		local Chat = _G["ChatFrame" .. Index]
		if Chat and Chat.AddMessage and IsTabName((Info(Index))) and (Chat.isDocked or (Chat.IsShown and Chat:IsShown())) then
			return Chat
		end
	end
end

-- Asks for the tab through the game's stored chat window settings only: a free window gets the name, nothing to
-- listen to and a place at the end of the tab row, and the game builds the tab itself at the next reload or login.
-- Opening the window from addon code would show it at once, but would leave the chat frames marked as changed by an
-- addon until the next reload.
local function AskGameTab()
	local Info, SetName = _G.GetChatWindowInfo, _G.SetChatWindowName
	local SetShown, SetDocked = _G.SetChatWindowShown, _G.SetChatWindowDocked
	if not Info or not SetName or not SetShown or not SetDocked then return false end
	local Reserved = (C_ChatInfo and C_ChatInfo.GetNumReservedChatWindows and C_ChatInfo.GetNumReservedChatWindows()) or 3
	local Builtin = _G.IsBuiltinChatWindow -- the game's own windows, which have no Close in their menu
	local Free, Docked = nil, 0
	for Index = 1, WindowCount() do
		local Chat = _G["ChatFrame" .. Index]
		local _, _, _, _, _, _, Shown, _, DockIndex = Info(Index)
		if type(DockIndex) == "number" and DockIndex > Docked then Docked = DockIndex end
		if not Free and Index > Reserved and Chat and not Shown and not DockIndex and not Chat.isDocked
			and not (Builtin and Builtin(Chat)) then
			Free = Index
		end
	end
	if not Free then return false end
	if _G.GetChatWindowMessages and _G.RemoveChatWindowMessages then
		for _, Group in ipairs({ _G.GetChatWindowMessages(Free) }) do _G.RemoveChatWindowMessages(Free, Group) end
	end
	if _G.GetChatWindowChannels and _G.RemoveChatWindowChannel then
		local Channels = { _G.GetChatWindowChannels(Free) } -- name, zone, name, zone, ...
		for Index = 1, #Channels, 2 do _G.RemoveChatWindowChannel(Free, Channels[Index]) end
	end
	-- The look the game gives a window made with Create New Window.
	local Colour, Alpha = _G.DEFAULT_CHATFRAME_COLOR, _G.DEFAULT_CHATFRAME_ALPHA
	if _G.SetChatWindowColor and type(Colour) == "table" then _G.SetChatWindowColor(Free, Colour.r, Colour.g, Colour.b) end
	if _G.SetChatWindowAlpha and Alpha then _G.SetChatWindowAlpha(Free, Alpha) end
	if _G.SetChatWindowLocked then _G.SetChatWindowLocked(Free, false) end
	-- Text size and "non-interactive" as the main chat window has them.  A docked tab that differs in the second
	-- makes the game switch that setting off for every tab.
	local _, Size, _, _, _, _, _, _, _, Still = Info(1)
	if _G.SetChatWindowSize and type(Size) == "number" and Size > 0 then _G.SetChatWindowSize(Free, Size) end
	if _G.SetChatWindowUninteractable then _G.SetChatWindowUninteractable(Free, Still and true or false) end
	SetName(Free, TAB_NAME)
	SetShown(Free, true)
	SetDocked(Free, math.max(Docked, 1) + 1) -- place 1 is the main chat window's
	return true
end

-- The game's own time stamp, which it only puts on chat it prints itself.
local function Stamp()
	local Format = _G.GetCVar and _G.GetCVar("showTimestamps")
	local Better = (_G.TimeUtil and _G.TimeUtil.BetterDate) or _G.BetterDate
	if type(Format) ~= "string" or Format == "" or Format == "none" or not Better then return "" end
	return Better(Format, time())
end

---------------------------------------------------------------------------------------------------------------------
-- The game's own dialog box, for the few things worth interrupting the player for.

local function Popup(Name, Text, Fields)
	local Dialogs, Show = _G.StaticPopupDialogs, _G.StaticPopup_Show
	if type(Dialogs) ~= "table" or not Show then
		print("Spam Folder: " .. (Text:gsub("\n+", "  ")))
		return
	end
	local Dialog = { text = Text, button1 = _G.OKAY or "Okay", timeout = 0, whileDead = true, hideOnEscape = true }
	for Key, Value in pairs(Fields or {}) do Dialog[Key] = Value end
	Dialogs[Name] = Dialog
	Show(Name)
end

local RELOAD = {
	button1 = "Reload now", button2 = "Later",
	OnAccept = function()
		if _G.ReloadUI then _G.ReloadUI() end
	end,
}

---------------------------------------------------------------------------------------------------------------------

local function HasTab()
	if ChattyAPI() then return ChattyTab() ~= nil end
	return GameTab() ~= nil
end

-- Adds the tab where it is missing.  Without Force only once per character (per Chattynator profile), so a tab the
-- player closed stays closed.
local Waiting, Asked
local function EnsureTab(Force)
	if not DB or not DB.list then return false end
	local Key, Tally = "game", CharDB
	if ChattyAPI() then
		local _, Profile = ChattyTabList()
		Key, Tally = "chattynator:" .. tostring(Profile), DB.madeTabs
	end
	if HasTab() then
		Tally[Key] = true
		return true
	end
	if Asked or (Tally[Key] and not Force) then return false end
	if _G.InCombatLockdown and _G.InCombatLockdown() then
		Waiting = Force and "force" or "once"
		Frame:RegisterEvent("PLAYER_REGEN_ENABLED")
		return false
	end
	if ChattyAPI() then
		local Ok, Done = pcall(MakeChattyTab)
		if Ok and Done and HasTab() then
			Tally[Key] = true
			print("Spam Folder: the lines it hides are listed in the new chat tab named " .. TAB_NAME .. ".")
			return true
		end
		if Force then
			print("Spam Folder: could not add the chat tab named " .. TAB_NAME .. " to Chattynator.  Add a tab with that name"
				.. " yourself, leave every message type off in it and tick the addon " .. AddonName .. ".")
		end
		return false
	end
	local Ok, Done = pcall(AskGameTab)
	if not (Ok and Done) and Force then
		print("Spam Folder: no chat window is free for the tab named " .. TAB_NAME .. ".  Close a chat tab you do not need"
			.. " and try again.")
	end
	if Ok and Done then
		Tally[Key] = true
		Asked = true
		-- (the game may yet build the tab by itself: see TabArrived)
		Frame:RegisterEvent("UPDATE_CHAT_WINDOWS")
		Frame:RegisterEvent("UPDATE_FLOATING_CHAT_WINDOWS")
		print("Spam Folder: the lines it hides will be listed in a chat tab named " .. TAB_NAME
			.. ".  The tab appears after /reload or at your next login.")
		-- At the first login the introduction offers the reload.
		if DB.welcomed then
			local Text = "Spam Folder set up the chat tab named " .. TAB_NAME .. ".  It appears after a reload."
			Popup("SPAMFOLDER_RELOAD", Text, RELOAD)
		end
	end
	return false
end

-- The hidden line as chat would have shown it, with the colour of its chat type.  The name carries the link the game
-- puts on it, line number included, so its right-click menu works as it does on the line itself.
local function Describe(Event, Message, Sender, ChannelName, ChannelIndex, GUID, LineID)
	Sender = type(Sender) == "string" and Sender or "?"
	local Kind = Event:sub(10)
	local Name = Short(Sender)
	if Kind ~= "EMOTE" then Name = "[" .. Name .. "]" end -- the game writes an emote's name without brackets
	local Class = ClassOf(GUID)
	local Colour = Class and _G.RAID_CLASS_COLORS and _G.RAID_CLASS_COLORS[Class]
	if Colour and Colour.colorStr then Name = "|c" .. Colour.colorStr .. Name .. "|r" end
	Message = WithIcons(Message)
	Name = ("|Hplayer:%s:%s:%s:%s|h%s|h"):format(Sender, tostring(LineID or 0), Kind,
		Kind == "CHANNEL" and tostring(ChannelIndex or "") or "", Name)
	local Types = _G.ChatTypeInfo
	local Info = Types and (Kind == "CHANNEL" and Types["CHANNEL" .. tostring(ChannelIndex)] or Types[Kind])
	local Line
	if Kind == "CHANNEL" then
		Line = "[" .. tostring(ChannelName) .. "] " .. Name .. ": " .. Message
	elseif Kind == "YELL" then
		Line = Name .. " yells: " .. Message
	elseif Kind == "SAY" then
		Line = Name .. " says: " .. Message
	else
		Line = Name .. " " .. Message
	end
	if type(Info) ~= "table" then return Line end
	return Line, Info.r, Info.g, Info.b
end

-- The grey words after a listed line: why it was hidden when that was the player's doing (the line is on their list,
-- or has a phrase of theirs), and how often its player has sent it since login.
local function Note(Chosen, Count, Found)
	local Words = Chosen and "on your list" or Found and ('your phrase "' .. Found .. '"') or nil
	if not Words then
		Words = "sent " .. Count .. " times"
	elseif Count > 1 then
		Words = Words .. ", sent " .. Count .. " times"
	end
	return " |c" .. NOTE_COLOUR .. "(" .. Words .. ")|r"
end

-- The tab has one line per player and text.  When that line is hidden again, the line the tab already has about it
-- is taken out, and the new one, which says how often the line has been sent by now, is added at the bottom.
local TabLine = {} -- player and text -> its line in the tab
local InTab = {} -- Chattynator: a line in the tab -> true, or what Chattynator calls it once it has drawn it
local Replaced, Ring2, Ring2At = {}, {}, 0 -- Chattynator: the lines a newer one replaced
local Watched, Redraw = {}, false -- Chattynator: the tabs it asks us about, and whether a redraw is on its way

-- Chattynator keeps every line it was given and asks, for each line of the tab it is about to draw, whether to show it.
local function ChattyShows(Data)
	local Text = type(Data) == "table" and Data.text
	if not Readable(Text) or type(Text) ~= "string" then return true end
	if Replaced[Text] then return false end
	if InTab[Text] and type(Data.id) == "string" then InTab[Text] = Data.id end
	return true
end

local function ChattyReplace(API, WindowIndex, TabIndex, Old)
	if not API.AddFilter then return end
	Ring2At = Ring2At % MAX_STALE + 1
	if Ring2[Ring2At] then Replaced[Ring2[Ring2At]] = nil end
	Ring2[Ring2At], Replaced[Old] = Old, true
	local Name, Known = WindowIndex .. "_" .. TabIndex, InTab[Old]
	InTab[Old] = nil
	if not Watched[Name] then
		Watched[Name] = pcall(API.AddFilter, ChattyShows, WindowIndex, TabIndex) -- (Chattynator draws the tab again on this)
		return
	end
	-- The replaced line is on screen.  Chattynator draws its lines again when told that one of them changed; it is told
	-- a moment later, because it leaves that out while it is busy with a line that was just added.
	if type(Known) ~= "string" or Redraw or not API.InvalidateMessage or not (C_Timer and C_Timer.After) then return end
	Redraw = true
	C_Timer.After(0.2, function()
		Redraw = false
		pcall(API.InvalidateMessage, Known)
	end)
end

-- Key: the player and text the line is about.  Without it the line is only added.
local function ToSpamTab(Line, R, G, B, Key)
	if not DB or not DB.list then return end
	local Old = Key and TabLine[Key]
	if Key then TabLine[Key] = Line end
	local API, WindowIndex, TabIndex = ChattyTab()
	if API then
		if Old then ChattyReplace(API, WindowIndex, TabIndex, Old) end
		if Key then InTab[Line] = true end
		-- Chattynator names the sending addon from its caller, so the call sits in a function of this file.
		pcall(function()
			API.AddMessageToWindowAndTab(WindowIndex, TabIndex, Line, R, G, B)
		end)
		return
	end
	if ChattyAPI() then return end -- Chattynator without the tab: the game's own windows are not on screen
	local Chat = GameTab()
	if not Chat then return end
	if Old and Chat.RemoveMessagesByPredicate then
		-- The game's own way to take a line out of a chat window.  The line may have a time in front of it.
		pcall(Chat.RemoveMessagesByPredicate, Chat, function(Text)
			local Ok, At = pcall(string.find, Text, Old, 1, true)
			return Ok and At ~= nil
		end)
	end
	Chat:AddMessage(Stamp() .. Line, R, G, B)
end

---------------------------------------------------------------------------------------------------------------------
-- The folder: one record per player and line that was hidden, kept between sessions for as long as the player set.
-- A record with "always" set is a line the player chose: it stays hidden, and is kept, until they take it off.

local function Changed()
	if NS.RecordsChanged then NS.RecordsChanged() end
end

local function KeepSeconds()
	return math.max(0, tonumber(DB.keep) or Defaults.keep) * 86400
end

-- Drops what is older than the player wants to keep, and the oldest lines when there are too many.
local function Prune(AtLogin)
	local Now, Keep = time(), KeepSeconds()
	local Count, Loose = 0, {}
	for Key, Record in pairs(DB.records) do
		local Stale = type(Key) ~= "string" or type(Record) ~= "table" or type(Record.text) ~= "string"
			or type(Record.name) ~= "string"
		if not Stale and type(Record.where) ~= "string" then Record.where = "" end
		if not Stale and not Record.always then
			if Keep == 0 then
				Stale = AtLogin
			else
				Stale = Now - (tonumber(Record.last) or 0) > Keep
			end
		end
		if Stale then
			DB.records[Key] = nil
		else
			Count = Count + 1
			if not Record.always then Loose[#Loose + 1] = Key end
		end
	end
	if #Loose > MAX_RECORDS then
		table.sort(Loose, function(A, B) return (tonumber(DB.records[A].last) or 0) < (tonumber(DB.records[B].last) or 0) end)
		for Index = 1, #Loose - MAX_RECORDS do
			DB.records[Loose[Index]] = nil
			Count = Count - 1
		end
	end
	RecordCount = Count
end

-- Notes a hidden line in the folder, with the player's class while the game knows it, for the colour of the name.
local function File(Key, Sender, Message, Place, GUID, Found)
	local Now = time()
	local Record = DB.records[Key]
	if not Record then
		Record = { first = Now, hidden = 0 }
		DB.records[Key] = Record
		RecordCount = RecordCount + 1
	end
	Record.name, Record.text, Record.where, Record.last = type(Sender) == "string" and Sender or "?", Message, Place, Now
	Record.phrase = Found -- the phrase of the player's that hid it this time, if one did
	Record.hidden = (tonumber(Record.hidden) or 0) + 1
	Record.class = ClassOf(GUID) or Record.class
	if RecordCount > MAX_RECORDS + MAX_CHOSEN + 100 then Prune() end
	Changed()
end

local function Filter(_, Event, Message, Sender, _, ChannelName, _, Flag, _, ChannelIndex, BaseName, _, LineID, GUID)
	if not DB or not DB.enabled or not DB[SWITCH[Event]] then return false end
	if not Readable(Message, Sender, ChannelName, Flag, ChannelIndex, BaseName, LineID, GUID) then return false end
	if type(Message) ~= "string" or type(LineID) ~= "number" or LineID == 0 then return false end
	local Known = Lines[LineID]
	if Known then return Known.hide end
	if Flag == "GM" or Flag == "DEV" or Mine(GUID) then return Remember(LineID, false) end
	local Text = Normal(Message)
	local Key = tostring(GUID or Sender) .. "\n" .. Text
	local Record = DB.records[Key]
	local Chosen = Record and Record.always and true or false
	local Found = not Chosen and Blocked(Message) or nil
	if not Chosen and not Found and #Text < MIN_LENGTH then return Remember(LineID, false, Key, Sender, Message) end
	local Now, Span = GetTime(), Window()
	local Last = ShownAt[Key]
	local Count = (Sent[Key] or 0) + 1
	Sent[Key] = Count
	if Chosen or Found or (Last and Now - Last < Span) then
		Hidden = Hidden + 1
		if Feed then UpdateFeed() end
		local Place = PLACES[Event:sub(10)]
		if not Place then Place = (type(BaseName) == "string" and BaseName ~= "" and BaseName) or tostring(ChannelName or "") end
		File(Key, Sender, Message, Place, GUID, Found)
		local Line, R, G, B = Describe(Event, Message, Sender, ChannelName, ChannelIndex, GUID, LineID)
		Line = Line .. Note(Chosen, Count, Found)
		-- After the chat window has finished with the line that is being hidden.
		if C_Timer and C_Timer.After then
			C_Timer.After(0, function() ToSpamTab(Line, R, G, B, Key) end)
		else
			ToSpamTab(Line, R, G, B, Key)
		end
		return Remember(LineID, true, Key, Sender, Message)
	end
	if not Last then
		Keys = Keys + 1
		if Keys > SweepAt then
			-- Forget the lines whose time is over.  When far too many are left, also those shown longest ago.
			local Limit = Span
			repeat
				local Oldest = 0
				for Old, When in pairs(ShownAt) do
					local Age = Now - When
					if Age >= Limit then
						ShownAt[Old], Sent[Old] = nil, nil
						Keys = Keys - 1
					elseif Age > Oldest then
						Oldest = Age
					end
				end
				Limit = math.min(Limit, Oldest) / 2 -- (next, when too many are left: the older half of the time they span)
			until Keys <= MAX_SEEN or Limit < 60
			SweepAt = math.max(MAX_KEYS, Keys + MAX_KEYS / 4)
		end
	end
	ShownAt[Key] = Now
	return Remember(LineID, false, Key, Sender, Message)
end

-- Forgets which lines were shown, so every line is shown once more.
local function Forget()
	ShownAt, Sent, Keys, SweepAt = {}, {}, 0, MAX_KEYS
end

-- What was shown is kept through a reload or a relog, so a repeat stays hidden for its full time.  Kept by the clock,
-- because the game's own timer starts again with the game.
local function SaveSeen()
	local Now, Clock, Span = GetTime(), time(), Window()
	local Ages, Order = {}, {}
	for Key, When in pairs(ShownAt) do
		local Age = Now - When
		if Age < Span then
			Ages[Key] = Age
			Order[#Order + 1] = Key
		end
	end
	if #Order > MAX_SEEN then -- the newest are kept
		table.sort(Order, function(A, B) return Ages[A] < Ages[B] end)
	end
	local Seen = {}
	for Index = 1, math.min(#Order, MAX_SEEN) do
		local Key = Order[Index]
		local At, Count = math.floor(Clock - Ages[Key]), tonumber(Sent[Key]) or 1
		-- (a line that was sent once is kept as its time alone, which keeps the saved file small)
		if Count > 1 then Seen[Key] = { at = At, n = Count } else Seen[Key] = At end
	end
	DB.seen = Seen
end

local function RestoreSeen()
	local Seen = DB.seen
	DB.seen = nil
	if type(Seen) ~= "table" then return end
	local Now, Clock, Span = GetTime(), time(), Window()
	for Key, Entry in pairs(Seen) do
		local At, Count = Entry, 1
		if type(Entry) == "table" then At, Count = Entry.at, Entry.n end
		local Age = type(Key) == "string" and type(At) == "number" and Clock - At
		if Age and Age >= 0 and Age < Span and not ShownAt[Key] then
			ShownAt[Key], Sent[Key] = Now - Age, tonumber(Count) or 1
			Keys = Keys + 1
		end
	end
end

---------------------------------------------------------------------------------------------------------------------
-- The player's own list: lines of one player that stay hidden however much time passes.

local function ChosenCount()
	local Count = 0
	for _, Record in pairs(DB.records) do
		if Record.always then Count = Count + 1 end
	end
	return Count
end

-- A line that is no longer chosen stays in the folder only if it was ever hidden.
local function Unchoose(Key, Record)
	Record.always, Record.chosen = nil, nil
	if (tonumber(Record.hidden) or 0) == 0 then
		DB.records[Key] = nil
		RecordCount = RecordCount - 1
	end
end

-- Puts a line on the player's list or takes it off.  Line is what Remember kept of a chat line; it is needed for a
-- line that is not in the folder yet.
local function Choose(Key, On, Line)
	local Record = DB.records[Key]
	if not On then
		if Record then Unchoose(Key, Record) end
		Changed()
		return
	end
	if not Record then
		if not Line then return end
		local Now = time()
		Record = { name = Line.sender, text = Line.text, where = "", first = Now, last = Now, hidden = 0 }
		DB.records[Key] = Record
		RecordCount = RecordCount + 1
	end
	Record.always, Record.chosen = true, time()
	local Count, OldestKey, Oldest = 0, nil, nil
	for Other, Entry in pairs(DB.records) do
		if Entry.always then
			Count = Count + 1
			local When = tonumber(Entry.chosen) or 0
			if Other ~= Key and (not Oldest or When < Oldest) then OldestKey, Oldest = Other, When end
		end
	end
	if Count > MAX_CHOSEN and OldestKey then Unchoose(OldestKey, DB.records[OldestKey]) end
	Changed()
end

local function ClearChosen()
	local Count = 0
	for Key, Record in pairs(DB.records) do
		if Record.always then
			Count = Count + 1
			Unchoose(Key, Record)
		end
	end
	Changed()
	return ("Spam Folder: your list of always hidden lines is empty now (it had %d)."):format(Count)
end

-- Takes everything out of the folder except the lines the player chose.  Returns how many lines went.
local function EmptyFolder()
	local Count = 0
	for Key, Record in pairs(DB.records) do
		if not Record.always then
			DB.records[Key] = nil
			Count = Count + 1
		end
	end
	RecordCount = RecordCount - Count
	Changed()
	return Count
end

local function KeepLabel()
	local Days = tonumber(DB.keep) or Defaults.keep
	for _, Choice in ipairs(KEEP_CHOICES) do
		if Choice[1] == Days then return Choice[2]:lower() end
	end
	return Days .. " days"
end

-- The start of a chat line as plain text, for a menu entry.
local function Preview(Text)
	Text = strtrim(Bare(Text))
	if #Text <= PREVIEW_LENGTH then return Text end
	local Cut = PREVIEW_LENGTH
	while Cut > 1 do -- not in the middle of a letter that takes several bytes
		local Byte = Text:byte(Cut + 1)
		if Byte < 128 or Byte >= 192 then break end
		Cut = Cut - 1
	end
	return Text:sub(1, Cut) .. "..."
end

-- A chat line the addon no longer remembers, such as one from before a reload, asked back from the game.
local RECALLED = { CHANNEL = "channels", SAY = "say", YELL = "yell" }
local function Recall(LineID, ChatType)
	local Info = C_ChatInfo
	if not LineID or not Readable(ChatType) or type(ChatType) ~= "string" or not DB[RECALLED[ChatType] or ""] then return end
	if not Info or not Info.GetChatLineText or not Info.GetChatLineSenderGUID or not Info.GetChatLineSenderName then return end
	local Ok, Text, GUID, Name = pcall(function()
		return Info.GetChatLineText(LineID), Info.GetChatLineSenderGUID(LineID), Info.GetChatLineSenderName(LineID)
	end)
	if not Ok or not Readable(Text, GUID, Name) then return end
	if type(Text) ~= "string" or Text == "" or type(GUID) ~= "string" or type(Name) ~= "string" or Mine(GUID) then return end
	return { key = GUID .. "\n" .. Normal(Text), sender = Name, text = Text }
end

-- The menu of a player's name in chat.  The game hands over the number of the chat line the name was clicked on.
local function AddMenuEntries(_, Root, Context)
	pcall(function()
		if not DB or not DB.enabled or type(Context) ~= "table" or not Readable(Context.lineID, Context.name) then return end
		local LineID = tonumber(Context.lineID)
		local Line = Lines[LineID or 0] or Recall(LineID, Context.chatType)
		if not Line or not Line.key or type(Context.name) ~= "string" or type(Line.sender) ~= "string" then return end
		if Context.name ~= Line.sender and Short(Context.name) ~= Short(Line.sender) then return end
		local Key, Words = Line.key, '"' .. Preview(Line.text) .. '" from ' .. Short(Line.sender)
		Root:CreateDivider()
		Root:CreateTitle("Spam Folder")
		local Record = DB.records[Key]
		if Record and Record.always then
			Root:CreateButton("Stop hiding: " .. Preview(Line.text), function()
				Choose(Key, false)
				print("Spam Folder: " .. Words .. " is no longer always hidden.")
			end)
		else
			Root:CreateButton("Always hide: " .. Preview(Line.text), function()
				Choose(Key, true, Line)
				print("Spam Folder: " .. Words .. " is always hidden from now on.")
			end)
		end
	end)
end

---------------------------------------------------------------------------------------------------------------------
-- Settings are changed through the game's settings page when it knows them, so an open page shows the new value.

local Bound, OnChange, Category = {}, {}, nil

local function Set(Key, Value)
	local Setting = Bound[Key]
	if Setting and Setting.SetValue then pcall(Setting.SetValue, Setting, Value) end
	if DB[Key] ~= Value then
		DB[Key] = Value
		if OnChange[Key] then OnChange[Key](Value) end
	end
end

local function OpenOptions()
	if _G.InCombatLockdown and _G.InCombatLockdown() then
		print("Spam Folder: the options cannot be opened during a fight.")
		return
	end
	local S = _G.Settings
	if Category and Category.GetID and type(S) == "table" and S.OpenToCategory then S.OpenToCategory(Category:GetID()) end
end

---------------------------------------------------------------------------------------------------------------------
-- The minimap button.  Drawn the way the game draws its own round minimap buttons, a child of the minimap with a
-- name, so addons that collect or restyle minimap buttons find it.

local Button

local function TipLines(Tip, InList)
	Tip:AddLine("Spam Folder", 1, 0.82, 0)
	if DB.enabled then
		Tip:AddLine(("On.  Hidden since login: %d of %d lines."):format(Hidden, Judged), 1, 1, 1)
	else
		Tip:AddLine("Off.  Nothing is hidden.", 1, 1, 1)
	end
	Tip:AddLine("In the folder: " .. HowMany(RecordCount) .. ".", 1, 1, 1)
	Tip:AddLine("Click: open the folder")
	Tip:AddLine("Right-click: options")
	if not InList then Tip:AddLine("Drag: move this button") end
end

local function ShowTip(Owner, InList)
	local Tip = _G.GameTooltip
	if not Tip or not DB then return end
	Tip:SetOwner(Owner, "ANCHOR_LEFT")
	TipLines(Tip, InList)
	Tip:Show()
end

local function Clicked(MouseButton)
	if not DB then return end
	if MouseButton == "RightButton" then
		OpenOptions()
	elseif NS.ToggleFolder then
		NS.ToggleFolder()
	end
end

local function PlaceButton()
	local Map = _G.Minimap
	if not Button or not Map then return end
	local Angle = math.rad(tonumber(DB.buttonAngle) or BUTTON_ANGLE)
	local X, Y = math.cos(Angle), math.sin(Angle)
	local Shape = _G.GetMinimapShape and _G.GetMinimapShape()
	if Shape and Shape ~= "ROUND" then -- a square minimap: along its edge
		local Longest = math.max(math.abs(X), math.abs(Y))
		X, Y = X / Longest, Y / Longest
	end
	local Reach = Map:GetWidth() / 2 + 5
	Button:ClearAllPoints()
	Button:SetPoint("CENTER", Map, "CENTER", X * Reach, Y * Reach)
end

local function Dragging()
	local Map = _G.Minimap
	local X, Y = Map:GetCenter()
	local Scale = Map:GetEffectiveScale()
	local CursorX, CursorY = GetCursorPosition()
	if not X or not Scale or Scale == 0 then return end
	DB.buttonAngle = math.floor(math.deg(math.atan2(CursorY / Scale - Y, CursorX / Scale - X)) % 360 + 0.5)
	PlaceButton()
end

local function UpdateButton()
	if not DB then return end
	if not DB.button then
		if Button then Button:Hide() end
		return
	end
	if not Button then
		if not _G.Minimap then return end
		Button = CreateFrame("Button", "SpamFolderMinimapButton", _G.Minimap)
		Button:SetSize(31, 31)
		Button:SetFrameStrata("MEDIUM")
		Button:SetFrameLevel(8)
		Button:RegisterForClicks("LeftButtonUp", "RightButtonUp")
		Button:RegisterForDrag("LeftButton")
		Button:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")
		local Back = Button:CreateTexture(nil, "BACKGROUND")
		Back:SetTexture("Interface\\Minimap\\UI-Minimap-Background")
		Back:SetSize(24, 24)
		Back:SetPoint("CENTER")
		local Icon = Button:CreateTexture(nil, "ARTWORK")
		Icon:SetTexture(ICON)
		Icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
		Icon:SetSize(18, 18)
		Icon:SetPoint("CENTER")
		Button.icon = Icon
		local Border = Button:CreateTexture(nil, "OVERLAY")
		Border:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")
		Border:SetSize(52, 52)
		Border:SetPoint("TOPLEFT")
		Button:SetScript("OnClick", function(_, MouseButton) Clicked(MouseButton) end)
		Button:SetScript("OnEnter", function(self) ShowTip(self) end)
		Button:SetScript("OnLeave", function() if _G.GameTooltip then _G.GameTooltip:Hide() end end)
		Button:SetScript("OnDragStart", function(self) self:SetScript("OnUpdate", Dragging) end)
		Button:SetScript("OnDragStop", function(self) self:SetScript("OnUpdate", nil) end)
		PlaceButton()
	end
	if Button.icon.SetDesaturated then Button.icon:SetDesaturated(not DB.enabled) end
	Button:Show()
end

-- The game's own list of addons at the minimap (named in the TOC): same clicks as the minimap button.
function SpamFolder_AddonCompartmentClick(_, MouseButton)
	Clicked(MouseButton)
end
function SpamFolder_AddonCompartmentEnter(_, Entry)
	if type(Entry) == "table" then ShowTip(Entry, true) end
end
function SpamFolder_AddonCompartmentLeave()
	if _G.GameTooltip then _G.GameTooltip:Hide() end
end

---------------------------------------------------------------------------------------------------------------------
-- A feed for the bars that show what other addons hand them (Titan Panel, ChocolateBar, EllesmereUI's Data Bars):
-- the number of lines hidden since login, with the minimap button's tooltip and clicks.  Such bars read their feeds
-- from the library LibDataBroker.  Spam Folder carries no library: the feed is made when another addon brought that
-- one along, and a bar shows it once the player picks it there.

function UpdateFeed()
	if not Feed or not DB then return end
	if DB.enabled then
		Feed.value, Feed.suffix, Feed.text = tostring(Hidden), "hidden", Hidden .. " hidden"
	else
		Feed.value, Feed.suffix, Feed.text = "Off", "", "Off"
	end
end

local function StartFeed()
	local Stub = _G.LibStub
	if Feed or not DB or type(Stub) ~= "table" or type(Stub.GetLibrary) ~= "function" then return end
	local Ok, Broker = pcall(Stub.GetLibrary, Stub, "LibDataBroker-1.1", true)
	if not Ok or type(Broker) ~= "table" or type(Broker.NewDataObject) ~= "function" then return end
	local Made
	Ok, Made = pcall(Broker.NewDataObject, Broker, "Spam Folder", {
		type = "data source",
		label = "Spam Folder",
		text = "",
		icon = ICON,
		iconCoords = { 0.07, 0.93, 0.07, 0.93 },
		OnTooltipShow = function(Tip)
			if DB and type(Tip) == "table" and Tip.AddLine then TipLines(Tip, true) end
		end,
		OnClick = function(_, MouseButton) Clicked(MouseButton) end,
	})
	if not Ok or type(Made) ~= "table" then return end -- (the name is taken: another addon's, left alone)
	Feed = Made
	UpdateFeed()
end

OnChange.enabled = function()
	UpdateButton()
	UpdateFeed()
end
OnChange.button = UpdateButton
OnChange.keep = function()
	Prune()
	Changed()
end
OnChange.list = function(Value)
	if Value then EnsureTab(true) end
end

---------------------------------------------------------------------------------------------------------------------

local function Status()
	if not DB then return "Spam Folder: not loaded yet." end
	local Where
	if not DB.list then
		Where = "They are not listed anywhere (the option is off)."
	elseif HasTab() then
		Where = "They are listed in the chat tab named " .. TAB_NAME .. "."
	elseif Asked then
		Where = "The chat tab named " .. TAB_NAME .. " that lists them appears after /reload or at your next login."
	elseif ChattyAPI() then
		Where = "There is no chat tab named " .. TAB_NAME .. ".  /spamfolder tab adds it; or add a Chattynator tab with that"
			.. " name yourself, leave every message type off in it and tick the addon " .. AddonName .. "."
	else
		Where = "There is no chat tab named " .. TAB_NAME .. ".  /spamfolder tab asks for it; or right-click a chat tab,"
			.. " choose Create New Window and give it that name."
	end
	local Skipped = {}
	for _, Pair in ipairs(SWITCH_NAMES) do
		if not DB[Pair[1]] then Skipped[#Skipped + 1] = Pair[2] end
	end
	local Extra = ""
	if #Skipped > 0 then Extra = "  Not looked at: " .. table.concat(Skipped, ", ") .. "." end
	local Chosen = ChosenCount()
	if Chosen > 0 then
		Extra = Extra .. ("  Lines you chose to always hide: %d (/spamfolder clear empties that list)."):format(Chosen)
	end
	if #DB.phrases > 0 then
		Extra = Extra .. ("  Phrases of your own that hide a line: %d (/spamfolder phrases lists them)."):format(#DB.phrases)
	end
	local Time = Minutes()
	return ("Spam Folder: %s.  A repeated line stays hidden %s.  Hidden since login: %d of %d lines.%s  %s  "
		.. "The folder holds %s and keeps them %s.  /spamfolder opens it; /spamfolder on, off, <minutes>, forever, reset,"
		.. " tab, clear, minimap, block <phrase>, unblock <phrase>, phrases; or Settings > AddOns > Spam Folder."):format(
		DB.enabled and "on" or "off", Time == 0 and "forever" or ("for " .. InWords(Time)), Hidden, Judged, Extra, Where,
		HowMany(RecordCount),
		(tonumber(DB.keep) or Defaults.keep) == 0 and "until you log out" or ("for " .. KeepLabel()))
end

---------------------------------------------------------------------------------------------------------------------
-- The introduction shown once, and where to send ideas and bug reports.

local function Meta(Field)
	local Get = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata
	local Value = Get and Get(AddonName, Field)
	return type(Value) == "string" and Value or ""
end

local function Welcome()
	DB.welcomed = true
	local Listed = (Asked or HasTab()) and (" and listed in the chat tab named " .. TAB_NAME) or ""
	local Text = "Spam Folder is on.\n\nWhen a player repeats a chat line, the repeat is hidden" .. Listed
		.. ".  Nothing is hidden the first time it is said.\n\nClick the minimap button to open the folder with"
		.. " everything that was hidden, to read, search and sort.  Right-click a player's name in chat to always hide one"
		.. " of their lines.\n\nOptions: right-click the minimap button, or Settings > AddOns > Spam Folder."
	if Asked then
		Popup("SPAMFOLDER_WELCOME", Text .. "\n\nThe " .. TAB_NAME .. " tab appears after a reload.", RELOAD)
	else
		Popup("SPAMFOLDER_WELCOME", Text)
	end
end

-- Not in the middle of a fight.
local Greeting
local function Greet()
	if not DB or DB.welcomed then return end
	if _G.InCombatLockdown and _G.InCombatLockdown() then
		Greeting = true
		Frame:RegisterEvent("PLAYER_REGEN_ENABLED")
		return
	end
	Welcome()
end

-- A dialog with a box that holds something to copy with Ctrl+C: the game has no other way to copy an address or a
-- chat line.  (maxLetters 0 is no limit; without it the box keeps the limit of whichever dialog used it last.)
local function CopyBox(Name, Text, Value)
	Popup(Name, Text, {
		hasEditBox = true, editBoxWidth = 320, maxLetters = 0,
		OnShow = function(self)
			local Box = (self.GetEditBox and self:GetEditBox()) or self.EditBox or self.editBox
			if Box then
				Box:SetText(Value)
				Box:HighlightText()
				Box:SetFocus()
			end
		end,
		EditBoxOnEscapePressed = _G.StaticPopup_StandardEditBoxOnEscapePressed,
	})
end

-- The player's phrases as a page of the game's options, under Spam Folder: a box to add a phrase, and the list with a
-- button on each phrase that takes it off.  Its parts are made when the page is first shown.
local PhraseCategory
local function PhrasePage()
	local Page = CreateFrame("Frame", "SpamFolderPhrases")
	Page:Hide()
	local Box, Said, Count, List

	local function Refresh()
		if not List then return end
		local Rows = {}
		for Index = #DB.phrases, 1, -1 do Rows[#Rows + 1] = { phrase = DB.phrases[Index] } end -- the newest on top
		List:SetDataProvider(CreateDataProvider(Rows), ScrollBoxConstants and ScrollBoxConstants.RetainScrollPosition)
		Count:SetText(#Rows == 0 and "No phrases yet, so no line is hidden for its words."
			or ("Your phrases (%d of %d)"):format(#Rows, MAX_PHRASES))
	end
	PhrasesChanged = function()
		if Page:IsShown() then Refresh() end
	end

	local function Add()
		local Told, Added = AddPhrase(Box:GetText())
		if Added then
			Box:SetText("")
			Told = '"' .. Added .. '" is on the list.'
		end
		Said:SetText((Told:gsub("^Spam Folder: ", ""):gsub("^%l", string.upper)))
	end

	local function Fill(Row, Data)
		if not Row.text then
			Row.text = Row:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
			Row.text:SetPoint("LEFT", 6, 0)
			Row.text:SetPoint("RIGHT", -96, 0)
			Row.text:SetJustifyH("LEFT")
			Row.text:SetWordWrap(false)
			Row.remove = CreateFrame("Button", nil, Row, "UIPanelButtonTemplate")
			Row.remove:SetSize(84, 20)
			Row.remove:SetPoint("RIGHT", -4, 0)
			Row.remove:SetText(_G.REMOVE or "Remove")
			Row.remove:SetScript("OnClick", function()
				local Gone = Row.phrase
				RemovePhrase(Gone)
				Said:SetText('"' .. Gone .. '" was taken off.')
			end)
		end
		Row.phrase = Data.phrase
		Row.text:SetText(Data.phrase)
	end

	local function Build()
		local Title = Page:CreateFontString(nil, "ARTWORK", "GameFontNormalLarge")
		Title:SetPoint("TOPLEFT", 7, -22)
		Title:SetText("Phrases of your own")
		local Intro = Page:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
		Intro:SetPoint("TOPLEFT", Title, "BOTTOMLEFT", 0, -10)
		Intro:SetPoint("RIGHT", Page, "RIGHT", -30, 0)
		Intro:SetJustifyH("LEFT")
		Intro:SetText("A chat line that has one of these phrases is hidden the first time it is said, and listed in the "
			.. TAB_NAME .. " tab and the folder like a repeat.  Spam Folder brings no phrases of its own.\n\nA phrase counts as"
			.. " whole words: hr does not hide \"three\".  A * stands for any ending or beginning: boost* also hides boosting."
			.. "  Your own lines and those of your group are always shown.")

		Box = CreateFrame("EditBox", "SpamFolderPhrasesBox", Page, "InputBoxTemplate")
		Box:SetSize(260, 22)
		Box:SetPoint("TOPLEFT", Intro, "BOTTOMLEFT", 6, -14)
		Box:SetAutoFocus(false)
		Box:SetMaxLetters(MAX_PHRASE + 2) -- and a * on either side
		Box:SetScript("OnEnterPressed", Add)
		Box:SetScript("OnEscapePressed", function(Self) Self:ClearFocus() end)
		local AddButton = CreateFrame("Button", "SpamFolderPhrasesAdd", Page, "UIPanelButtonTemplate")
		AddButton:SetSize(100, 22)
		AddButton:SetPoint("LEFT", Box, "RIGHT", 8, 0)
		AddButton:SetText(_G.ADD or "Add")
		AddButton:SetScript("OnClick", Add)
		Said = Page:CreateFontString(nil, "ARTWORK", "GameFontNormalSmall") -- what the last click did
		Said:SetPoint("TOPLEFT", Box, "BOTTOMLEFT", -6, -8)
		Said:SetPoint("RIGHT", Page, "RIGHT", -30, 0)
		Said:SetJustifyH("LEFT")
		Said:SetHeight(12)
		Count = Page:CreateFontString(nil, "ARTWORK", "GameFontNormal")
		Count:SetPoint("TOPLEFT", Said, "BOTTOMLEFT", 0, -10)
		Page.note, Page.count = Said, Count

		-- (named like the parts of the folder window, so that an addon that restyles the game's windows can reach them)
		List = CreateFrame("Frame", "SpamFolderPhrasesList", Page, "WowScrollBoxList")
		List:SetPoint("TOPLEFT", Count, "BOTTOMLEFT", 0, -6)
		List:SetPoint("BOTTOMLEFT", Page, "BOTTOMLEFT", 7, 10)
		List:SetWidth(400)
		local Bar = CreateFrame("EventFrame", "SpamFolderPhrasesScrollBar", Page, "MinimalScrollBar")
		Bar:SetPoint("TOPLEFT", List, "TOPRIGHT", 6, 0)
		Bar:SetPoint("BOTTOMLEFT", List, "BOTTOMRIGHT", 6, 0)
		local View = CreateScrollBoxListLinearView()
		View:SetElementExtent(24)
		View:SetElementInitializer("Frame", Fill)
		ScrollUtil.InitScrollBoxListWithScrollBar(List, Bar, View)
	end

	Page:SetScript("OnShow", function()
		if not List then Build() end
		Said:SetText("")
		Refresh()
	end)
	return Page
end

-- Opens that page.  Without it (a game that has no such pages) the list is told in chat.
local function OpenPhrases()
	local S = _G.Settings
	if PhraseCategory and PhraseCategory.GetID and type(S) == "table" and S.OpenToCategory then
		if Category and Category.SetExpanded then Category:SetExpanded(true) end
		S.OpenToCategory(PhraseCategory:GetID())
	else
		print(PhraseStatus() .. "  /spamfolder block <phrase> adds one, /spamfolder unblock <phrase> takes one off.")
	end
end

local function Feedback()
	local Address = Meta("X-Website")
	CopyBox("SPAMFOLDER_FEEDBACK", "Ideas and bug reports for Spam Folder " .. Meta("Version") .. " are welcome on its page:\n"
		.. Address .. "\n\nThe address is in the box below.  Copy it with Ctrl+C and open it in your browser.", Address)
end

-- What the folder window (Folder.lua) uses.
NS.Short, NS.Lines, NS.OpenOptions, NS.KeepLabel, NS.WithIcons = Short, HowMany, OpenOptions, KeepLabel, WithIcons
NS.Bare = Bare
-- The colour of a line's player as chat colours names: by the class noted when the line was hidden, else by what the
-- game knows of the player now.  Nil when neither is known.
function NS.ClassColour(Key, Record)
	local Class = Record.class
	if type(Class) ~= "string" then Class = ClassOf(Key:match("^(Player%-[^\n]+)\n")) end
	local Colour = Class and _G.RAID_CLASS_COLORS and _G.RAID_CLASS_COLORS[Class]
	return type(Colour) == "table" and Colour.colorStr or nil
end
function NS.Saved() return DB end
function NS.SetAlways(Key, On)
	if DB then Choose(Key, On) end
end
function NS.EmptyFolder()
	local Count = 0
	for _, Record in pairs(DB.records) do
		if not Record.always then Count = Count + 1 end
	end
	if Count == 0 then return end
	Popup("SPAMFOLDER_EMPTY", "Take " .. HowMany(Count) .. " out of the folder?  Lines you always hide stay.", {
		button1 = _G.YES or "Yes", button2 = _G.NO or "No", OnAccept = function() EmptyFolder() end,
	})
end

-- Takes one line out of the folder, and with that off the player's list when it was on it.
function NS.Remove(Key)
	if not DB or type(DB.records[Key]) ~= "table" then return end
	DB.records[Key] = nil
	RecordCount = RecordCount - 1
	Changed()
end
-- A line as it reads, in a box it can be copied from.
function NS.CopyLine(Record)
	CopyBox("SPAMFOLDER_COPY", "This line of " .. Short(Record.name) .. " is in the box below.  Copy it with Ctrl+C.",
		strtrim(Bare(Record.text)))
end

-- Brings the Spam tab back after the player closed it.  Returns what to tell the player, if anything.
local function AddTabAgain()
	local Had = HasTab()
	if DB.list then
		EnsureTab(true)
	else
		Set("list", true) -- switching the listing on asks for the tab
	end
	if Waiting then return "Spam Folder: the tab is added when the fight is over." end
	if Had then return "Spam Folder: the chat tab named " .. TAB_NAME .. " is already there." end
end

local Registered
local function RegisterOptions()
	local S = _G.Settings
	if Registered or not DB or type(S) ~= "table" or not S.RegisterVerticalLayoutCategory or not S.RegisterProxySetting
		or not S.CreateCheckbox or not S.CreateSlider or not S.CreateSliderOptions or not S.RegisterAddOnCategory then
		return
	end
	Registered = true
	local Layout
	Category, Layout = S.RegisterVerticalLayoutCategory("Spam Folder")
	local MakeHeader, MakeButton = _G.CreateSettingsListSectionHeaderInitializer, _G.CreateSettingsButtonInitializer
	local function Header(Text)
		if Layout and Layout.AddInitializer and MakeHeader then Layout:AddInitializer(MakeHeader(Text)) end
	end
	local function ButtonRow(Title, ButtonText, Click, Tooltip)
		if Layout and Layout.AddInitializer and MakeButton then
			Layout:AddInitializer(MakeButton(Title, ButtonText, Click, Tooltip, true))
		end
	end
	local function Proxy(Key, Kind, Title)
		local Setting = S.RegisterProxySetting(Category, "SPAMFOLDER_" .. Key:upper(), Kind, Title, Defaults[Key],
			function()
				if DB[Key] ~= nil then return DB[Key] end
				return Defaults[Key]
			end,
			function(Value)
				DB[Key] = Value
				if OnChange[Key] then OnChange[Key](Value) end
			end)
		Bound[Key] = Setting
		return Setting
	end
	local function Checkbox(Key, Title, Tooltip)
		S.CreateCheckbox(Category, Proxy(Key, S.VarType.Boolean, Title), Tooltip)
	end

	Header("Repeated lines")
	Checkbox("enabled", "Hide repeated chat lines",
		"A line is shown the first time.  When the same player sends exactly the same text again, it is hidden.  Lines"
		.. " shorter than " .. MIN_LENGTH .. " characters, your own lines and those of your group are always shown.")
	if S.CreateDropdown and S.CreateControlTextContainer then
		local function TimeOptions()
			local Texts, Own = S.CreateControlTextContainer(), Minutes()
			for _, Choice in ipairs(MINUTE_CHOICES) do
				if Choice == Own then
					Own = 0
				elseif Own > 0 and (Choice == 0 or Choice > Own) then
					Texts:Add(Own, InWords(Own)) -- a time set with /spamfolder <minutes> that is not one of the choices
					Own = 0
				end
				Texts:Add(Choice, Choice == 0 and "Forever" or InWords(Choice))
			end
			return Texts:GetData()
		end
		S.CreateDropdown(Category, Proxy("minutes", S.VarType.Number, "How long a repeat stays hidden"), TimeOptions,
			"Counted from the last time the line was shown.  After that the line is shown once more and the count starts"
			.. " again.  With Forever a line is shown once and its repeats stay hidden.  Spam Folder remembers up to "
			.. ("%d,%03d"):format(MAX_SEEN / 1000, MAX_SEEN % 1000) .. " different lines, also through a logout; when there"
			.. " are more, the oldest are shown once more.  /spamfolder <minutes> sets any other time.")
	end
	ButtonRow("Lines seen so far", "Forget them", function()
			Forget()
			print("Spam Folder: forgot the lines it has seen.  Every line is shown once more.")
		end,
		"Spam Folder forgets which lines it has already shown, so every line is shown one more time.  For when you are"
		.. " looking for a port or a craft right now.  Same as /spamfolder reset.")

	Header("Where repeats are hidden")
	Checkbox("channels", "In channels", "General, Trade and every other numbered channel.")
	Checkbox("say", "In /say", "What players near you say.")
	Checkbox("yell", "In /yell", "What players in your area yell.")
	Checkbox("emote", "In custom emotes", "Lines players write with /e or /me.")

	Header("The " .. TAB_NAME .. " tab")
	Checkbox("list", "List hidden lines in a chat tab named " .. TAB_NAME,
		"The hidden lines go to a chat tab named " .. TAB_NAME .. ", which Spam Folder adds by itself, until you log out or"
		.. " reload.  The tab has one line per player and text: when that line is hidden again, the newer line takes the"
		.. " place of the earlier one and says how often its player has sent it.  A tab you close stays closed.")
	ButtonRow("A closed " .. TAB_NAME .. " tab", "Add it again", function()
			local Told = AddTabAgain()
			if Told then print(Told) end
		end,
		"Adds the chat tab named " .. TAB_NAME .. " again after you closed it.  Same as /spamfolder tab.")

	Header("The folder")
	if S.CreateDropdown and S.CreateControlTextContainer then
		local function KeepOptions()
			local Texts = S.CreateControlTextContainer()
			for _, Choice in ipairs(KEEP_CHOICES) do Texts:Add(Choice[1], Choice[2]) end
			return Texts:GetData()
		end
		S.CreateDropdown(Category, Proxy("keep", S.VarType.Number, "Keep hidden lines for"), KeepOptions,
			"The folder lists every line that was hidden, with its player, where it was said, when, and how often.  It can"
			.. " be searched and sorted.  Open it with a click on the minimap button or with /spamfolder.  Lines you always"
			.. " hide are kept until you take them off.")
	end

	Header("Lines you chose yourself")
	ButtonRow("Lines you always hide", "Empty the list", function() print(ClearChosen()) end,
		"Right-click a player's name in chat and choose Always hide under Spam Folder: that line from that player then"
		.. " stays hidden however much time passes.  The same menu on the line in the " .. TAB_NAME .. " tab takes it off"
		.. " the list again.  This button empties the whole list.  Same as /spamfolder clear.")

	Header("Phrases of your own")
	ButtonRow("Lines with these words are hidden", "Open the list", OpenPhrases,
		"Off until you add a phrase: Spam Folder brings none of its own.  A line that has one of your phrases is hidden"
		.. " the first time it is said, and listed in the " .. TAB_NAME .. " tab and the folder like a repeat, so you can"
		.. " see what a phrase hides.  The list is the page named Phrases under Spam Folder, where you add and remove"
		.. " them.  /spamfolder block <phrase> and /spamfolder unblock <phrase> do the same.")

	Header("Minimap button")
	Checkbox("button", "Show the minimap button",
		"Click the button to open the folder, right-click it for these options, drag it to move it.  Spam Folder is also"
		.. " in the game's own list of addons at the minimap.  Same as /spamfolder minimap.")

	Header("Help")
	ButtonRow("Short introduction", "Show it", Welcome, "The introduction that was shown when Spam Folder was first used.")
	ButtonRow("Ideas and bug reports", "Show the address", Feedback,
		"Shows the address of Spam Folder's page, ready to copy, where ideas and bug reports are welcome.")
	S.RegisterAddOnCategory(Category)
	if S.RegisterCanvasLayoutSubcategory and _G.CreateScrollBoxListLinearView and _G.ScrollUtil then
		local Fine, Made = pcall(S.RegisterCanvasLayoutSubcategory, Category, PhrasePage(), "Phrases")
		if Fine then PhraseCategory = Made end
	end
end

-- The tab starts every session empty: one line says what it is for.
local function FirstLine()
	if not HasTab() then return end
	ToSpamTab("Hidden repeats are listed here as they happen.  Everything hidden earlier is in the folder:"
		.. " click the minimap button or type /spamfolder.", 0.6, 0.6, 0.6)
end

-- The game sets its chat windows up again when the character's chat settings arrive from its server, which at a login
-- can be after the tab was asked for.  The tab is then there without a reload, so the request for one is taken back.
local function TabArrived()
	if not Asked or not GameTab() then return end
	Asked = false
	Frame:UnregisterEvent("UPDATE_CHAT_WINDOWS")
	Frame:UnregisterEvent("UPDATE_FLOATING_CHAT_WINDOWS")
	local Hide, Visible = _G.StaticPopup_Hide, _G.StaticPopup_Visible
	if Hide then Hide("SPAMFOLDER_RELOAD") end
	if Hide and Visible and Visible("SPAMFOLDER_WELCOME") then -- the introduction again, without the reload
		Hide("SPAMFOLDER_WELCOME")
		Welcome()
	end
	print("Spam Folder: the chat tab named " .. TAB_NAME .. " is there now.  No reload is needed.")
	FirstLine()
end

Frame:RegisterEvent("ADDON_LOADED")
Frame:RegisterEvent("PLAYER_LOGIN")
Frame:RegisterEvent("PLAYER_ENTERING_WORLD")
Frame:RegisterEvent("PLAYER_LOGOUT")
Frame:SetScript("OnEvent", function(_, Event, Name)
	if Event == "PLAYER_LOGOUT" then -- also sent before a reload
		if DB then SaveSeen() end
		return
	end
	if Event == "PLAYER_ENTERING_WORLD" then
		-- Name is the event's first value here: true when the player logged in, false after a reload or a loading screen.
		Frame:UnregisterEvent("PLAYER_ENTERING_WORLD")
		if Name == true and DB then
			Prune(true)
			Changed()
		end
		return
	end
	if Event == "PLAYER_LOGIN" then
		RegisterOptions()
		UpdateButton()
		StartFeed()
		-- Once the chat windows, the game's own or a chat addon's, have been set up.
		if C_Timer and C_Timer.After then
			C_Timer.After(3, function()
				EnsureTab(false)
				FirstLine()
				Greet()
			end)
		end
		return
	end
	if Event == "PLAYER_REGEN_ENABLED" then
		Frame:UnregisterEvent("PLAYER_REGEN_ENABLED")
		if Waiting then
			local Force = Waiting == "force"
			Waiting = nil
			EnsureTab(Force)
		end
		if Greeting then
			Greeting = nil
			Greet()
		end
		return
	end
	if Event == "UPDATE_CHAT_WINDOWS" or Event == "UPDATE_FLOATING_CHAT_WINDOWS" then
		-- After the chat windows have dealt with it.
		if C_Timer and C_Timer.After then C_Timer.After(0, TabArrived) else TabArrived() end
		return
	end
	if Name ~= AddonName or DB then
		StartFeed() -- an addon that loads later may be the one that brings the library for the feed
		return
	end
	if type(SpamFolderDB) ~= "table" then SpamFolderDB = {} end
	if type(SpamFolderCharDB) ~= "table" then SpamFolderCharDB = {} end
	DB, CharDB = SpamFolderDB, SpamFolderCharDB
	for Key, Value in pairs(Defaults) do
		if type(DB[Key]) ~= type(Value) then DB[Key] = Value end
	end
	if type(DB.madeTabs) ~= "table" then DB.madeTabs = {} end
	if type(DB.records) ~= "table" then DB.records = {} end
	if type(DB.phrases) ~= "table" then DB.phrases = {} end
	ReadPhrases()
	Prune()
	RestoreSeen()
	local Add = (ChatFrameUtil and ChatFrameUtil.AddMessageEventFilter) or _G.ChatFrame_AddMessageEventFilter
	if Add then
		for _, ChatEvent in ipairs(EVENTS) do Add(ChatEvent, Filter) end
	end
	-- "FRIEND" is the menu the game opens for a name clicked in chat.
	if _G.Menu and _G.Menu.ModifyMenu then pcall(_G.Menu.ModifyMenu, "MENU_UNIT_FRIEND", AddMenuEntries) end
end)

SLASH_SPAMFOLDER1 = "/spamfolder"
SlashCmdList.SPAMFOLDER = function(Message)
	Message = strtrim(Message or ""):lower()
	if not DB then
		print(Status())
		return
	end
	if Message == "" and NS.ToggleFolder then
		NS.ToggleFolder()
		return
	end
	if Message == "on" or Message == "off" then
		Set("enabled", Message == "on")
	elseif Message == "tab" then
		local Told = AddTabAgain()
		if Waiting then
			print(Told)
			return
		end
	elseif Message == "reset" then
		Forget()
		print("Spam Folder: forgot the lines it has seen.  Every line is shown once more.")
		return
	elseif Message == "clear" then
		print(ClearChosen())
		return
	elseif Message == "minimap" then
		Set("button", not DB.button)
		print("Spam Folder: the minimap button is " .. (DB.button and "shown." or "hidden."))
		return
	elseif Message == "phrases" then
		print(PhraseStatus())
		return
	elseif Message == "block" or Message == "unblock" then
		print("Spam Folder: /spamfolder " .. Message .. " <phrase>, for example /spamfolder " .. Message .. " tank for hire.  "
			.. PhraseStatus())
		return
	elseif Message:sub(1, 6) == "block " then
		print(AddPhrase(Message:sub(7)))
		return
	elseif Message:sub(1, 8) == "unblock " then
		print(RemovePhrase(Message:sub(9)))
		return
	elseif Message == "forever" then
		Set("minutes", 0)
	elseif tonumber(Message) then
		Set("minutes", math.max(MIN_MINUTES, math.min(MAX_MINUTES, math.floor(tonumber(Message)))))
	end
	print(Status())
end
