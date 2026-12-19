-- Spam Folder: the window that lists what was hidden, to read, search and sort.  Built from the game's own window,
-- search box, list and button parts the first time it is opened.
local _, NS = ...

local WIDTH, HEIGHT, ROW_HEIGHT = 880, 520, 20
local MIN_WIDTH, MIN_HEIGHT, MAX_WIDTH, MAX_HEIGHT = 680, 320, 1800, 1200 -- the window can be dragged between these
-- Above the list: the line that was clicked.  Then the column headings, then the list.
local PANE_TOP, PANE_HEIGHT = 64, 78
local LIST_TOP = PANE_TOP + PANE_HEIGHT + 26
-- The columns before the line are placed from the list's left edge and those after it from its right edge.  The line
-- takes the room between them, so it is the line that grows when the window is made wider.
local COLUMNS = {
	{ key = "last", title = "Last hidden", width = 92, descending = true },
	{ key = "name", title = "Player", width = 130 },
	{ key = "where", title = "Where", width = 116 },
	{ key = "text", title = "Line" },
	{ key = "hidden", title = "Hidden", width = 56, descending = true },
	{ key = "always", title = "Always hide", width = 84, descending = true,
		tip = "Ticked only by you, never by Spam Folder: a ticked line is hidden every time, even the first, and stays in"
			.. " this list until you untick it.  Repeats are hidden without it." },
}
do
	-- left: how far a column starts from the list's left edge; right: how far from its right edge;
	-- room (the line only): what the columns after it take.
	local X, Fill = 0, #COLUMNS
	for Index, Column in ipairs(COLUMNS) do
		Column.left = X
		if not Column.width then
			Fill = Index
			break
		end
		X = X + Column.width
	end
	X = 0
	for Index = #COLUMNS, Fill + 1, -1 do
		X = X + COLUMNS[Index].width
		COLUMNS[Index].left, COLUMNS[Index].right = nil, X
	end
	COLUMNS[Fill].room = X
end

local Frame, List, Search, Only, Tally, Empty, Kept
local OnPhrases -- the window shows the player's phrases in place of the hidden lines
local Pane, Selected, ShowSelected -- the line that was clicked: its place above the list, its key, and what fills it
local Listed = {} -- the lines the list shows, in its order
local Headers = {}
local SortKey, Descending = "last", true
local Pending

local function When(Stamp)
	Stamp = tonumber(Stamp)
	if not Stamp or Stamp <= 0 then return "" end
	if date("%Y%m%d", Stamp) == date("%Y%m%d") then return date("%H:%M", Stamp) end
	return date("%d %b %H:%M", Stamp)
end

-- A line as it reads, in lower case and with single spaces: what is searched and sorted, so the codes of a colour or
-- a link in it are not.  Worked out once per line.
local Read = setmetatable({}, { __mode = "k" })
local function Plain(Record)
	local Entry = Read[Record]
	if not Entry or Entry.of ~= Record.text then
		Entry = { of = Record.text, text = (NS.Lower(NS.Bare(Record.text)):gsub("%s+", " ")) }
		Read[Record] = Entry
	end
	return Entry.text
end

local function SortValue(Record)
	if SortKey == "always" then return Record.always and 1 or 0 end
	if SortKey == "text" then return Plain(Record) end
	if SortKey == "last" or SortKey == "hidden" then return tonumber(Record[SortKey]) or 0 end
	if SortKey == "name" then return NS.Short(Record.name):lower() end
	return tostring(Record[SortKey] or ""):lower()
end

local function Before(A, B)
	local X, Y = A.sort, B.sort
	if X ~= Y then
		if Descending then return X > Y end
		return X < Y
	end
	local Last, Other = tonumber(A.record.last) or 0, tonumber(B.record.last) or 0
	if Last ~= Other then return Last > Other end
	return A.key < B.key
end

-- The words typed in the search box are looked for in the line as it reads, the player's name and the place.
local function Matches(Record, Query)
	return Plain(Record):find(Query, 1, true) ~= nil
		or NS.Lower(Record.name):find(Query, 1, true) ~= nil
		or NS.Lower(tostring(Record.where or "")):find(Query, 1, true) ~= nil
end

local function Refresh()
	Pending = nil
	if not Frame or not Frame:IsShown() or OnPhrases then return end
	local Query = NS.Lower(strtrim(Search:GetText() or "")):gsub("%s+", " ")
	local Chosen = Only:GetChecked() and true or false
	local Rows, Total = {}, 0
	for Key, Record in pairs(NS.Saved().records) do
		Total = Total + 1
		if (not Chosen or Record.always) and (Query == "" or Matches(Record, Query)) then
			Rows[#Rows + 1] = { key = Key, record = Record, sort = SortValue(Record) }
		end
	end
	table.sort(Rows, Before)
	Listed = Rows
	if Selected then -- the line shown above the list is one of the list: gone from it, it is no longer shown
		local Still = false
		for _, Data in ipairs(Rows) do
			if Data.key == Selected then
				Still = true
				break
			end
		end
		if not Still then Selected = nil end
	end
	List:SetDataProvider(CreateDataProvider(Rows), ScrollBoxConstants and ScrollBoxConstants.RetainScrollPosition)
	ShowSelected()
	if #Rows == Total then
		Tally:SetText(NS.Lines(Total))
	else
		Tally:SetText(#Rows .. " of " .. NS.Lines(Total))
	end
	if Total == 0 then
		Empty:SetText("Nothing has been hidden yet.\nWhen a player repeats a chat line, the repeat is listed here.")
	elseif #Rows == 0 then
		Empty:SetText("No line in the folder matches.")
	end
	Empty:SetShown(#Rows == 0)
	Kept:SetText(NS.KeptText())
	for _, Header in ipairs(Headers) do
		local Mine = Header.key == SortKey
		Header.arrow:SetShown(Mine)
		if Mine then
			if Descending then
				Header.arrow:SetTexCoord(0, 0.5625, 0, 1)
			else
				Header.arrow:SetTexCoord(0, 0.5625, 1, 0)
			end
		end
	end
end

-- Called by the addon when a line was added to the folder or changed: the open window follows, at most twice a second.
function NS.RecordsChanged()
	if Pending or not Frame or not Frame:IsShown() then return end
	Pending = true
	if C_Timer and C_Timer.After then
		C_Timer.After(0.5, Refresh)
	else
		Refresh()
	end
end

-- How often a line was hidden, and from when to when.
local function Tale(Record)
	local Times = tonumber(Record.hidden) or 0
	if Times < 1 then return nil end
	return ("Hidden %d %s, first on %s, last on %s."):format(Times, Times == 1 and "time" or "times",
		date("%d %b %H:%M", tonumber(Record.first) or 0), date("%d %b %H:%M", tonumber(Record.last) or 0))
end

local function ShowRowTip(Row)
	local Record, Tip = Row.record, GameTooltip
	if not Record or not Tip then return end
	Tip:SetOwner(Row, "ANCHOR_CURSOR_RIGHT") -- beside the pointer: the row is as wide as the window
	Tip:SetText(NS.Short(Record.name) .. (Record.where and Record.where ~= "" and (" in " .. Record.where) or ""))
	Tip:AddLine(NS.WithIcons(Record.text), 1, 1, 1, true)
	Tip:AddLine(" ")
	local Told = Tale(Record)
	if Told then Tip:AddLine(Told, nil, nil, nil, true) end
	if Record.always then
		Tip:AddLine("You chose to always hide this line of this player.", nil, nil, nil, true)
	end
	if Record.phrase then
		Tip:AddLine('It has your phrase "' .. tostring(Record.phrase) .. '".', nil, nil, nil, true)
	end
	Tip:AddLine("Click: show this line above the list, to read it and work with it.", 0.6, 0.6, 0.6, true)
	Tip:AddLine("Right-click: a menu for this line.", 0.6, 0.6, 0.6, true)
	Tip:Show()
end

local function HideTip()
	if GameTooltip then GameTooltip:Hide() end
end

-- A player's name as chat writes it: in the class colour where the class is known, and as the link the game puts
-- on a name in chat.
local function NameLink(Key, Record)
	local Name = NS.Short(Record.name)
	local Colour = NS.ClassColour(Key, Record)
	if Colour then Name = "|c" .. Colour .. Name .. "|r" end
	if Record.name == "" or Record.name == "?" or Record.name:find("[|:]") then return Name end
	return "|Hplayer:" .. Record.name .. "|h" .. Name .. "|h"
end

-- A click on a name or on a link is handed to the game, which does what it does for such a click in chat: a click
-- on a name whispers, a right-click on it opens the game's menu for that player, a click on an item shows it.
local function ClickLink(_, Link, Text, MouseButton)
	if type(SetItemRef) == "function" then SetItemRef(Link, Text, MouseButton) end
end

-- Pointing at a link the game's tooltip can show (an item, an enchant, a spell, a quest) shows it.
local SHOWABLE = { item = true, enchant = true, spell = true, quest = true }
local function ShowLink(Owner, Link)
	local Tip = GameTooltip
	if Tip and Tip.SetHyperlink and type(Link) == "string" and SHOWABLE[Link:match("^(%a+):") or ""] then
		Tip:SetOwner(Owner, "ANCHOR_CURSOR_RIGHT")
		if pcall(Tip.SetHyperlink, Tip, Link) then
			Tip:Show()
			return true
		end
	end
	return false
end

-- In a row, anything else shows the row's own tooltip.
local function EnterLink(Row, Link)
	if not ShowLink(Row, Link) then ShowRowTip(Row) end
end

local function LeaveLink(Row)
	if Row.IsMouseOver and Row:IsMouseOver() then
		ShowRowTip(Row)
	else
		HideTip()
	end
end

-- Above the list, pointing at the name says what a click on it does.
local function EnterPaneLink(self, Link)
	if ShowLink(self, Link) then return end
	local Tip = GameTooltip
	if Tip and self.record and type(Link) == "string" and Link:find("^player:") then
		Tip:SetOwner(self, "ANCHOR_CURSOR_RIGHT")
		Tip:SetText(NS.Short(self.record.name))
		Tip:AddLine("Click: whisper", 1, 1, 1)
		Tip:AddLine("Right-click: the game's menu for this player", 1, 1, 1)
		Tip:Show()
	else
		HideTip()
	end
end

-- A whisper to the player of a line, as a click on a name in chat starts one.
local function Whisper(Record)
	local Name = Record.name
	local Tell = (ChatFrameUtil and ChatFrameUtil.SendTell) or ChatFrame_SendTell
	if type(Name) ~= "string" or Name == "" or Name == "?" or not Tell then return end
	Tell(Name)
end

-- The line that was clicked, above the list: all of it, who said it, where and how often, and buttons for what can
-- be done with it.  The name and the links in it work as they do in chat.
function ShowSelected()
	if not Pane then return end
	local Record = Selected and NS.Saved().records[Selected]
	if type(Record) ~= "table" then
		Selected, Pane.key, Pane.record = nil, nil, nil
		Pane.head:SetText("")
		Pane.body:SetText("|cff808080Click a line in the list to read it here and to work with it.|r")
		for _, Button in ipairs(Pane.buttons) do Button:Hide() end
		return
	end
	Pane.key, Pane.record = Selected, Record
	local Notes = { (Record.where and Record.where ~= "") and (" in " .. Record.where .. ".") or "" }
	Notes[#Notes + 1] = Tale(Record)
	if Record.always then Notes[#Notes + 1] = "You always hide it." end
	if Record.phrase then Notes[#Notes + 1] = 'It has your phrase "' .. tostring(Record.phrase) .. '".' end
	Pane.head:SetText(NameLink(Selected, Record) .. "|cff999999" .. table.concat(Notes, "  ") .. "|r")
	Pane.body:SetText(NS.WithIcons(Record.text))
	for _, Button in ipairs(Pane.buttons) do Button:Show() end
	Pane.whisper:SetEnabled(Record.name ~= "" and Record.name ~= "?")
	Pane.always:SetText(Record.always and "Stop hiding" or "Always hide")
end

-- Marks the clicked line in the list, on the rows that are on screen.  (Rows scrolled into view are marked as filled.)
local function Select(Key)
	Selected = Key
	ShowSelected()
	if List and List.ForEachFrame then
		List:ForEachFrame(function(Row)
			if Row.mark then Row.mark:SetShown(Row.key == Selected) end
		end)
	end
end

-- Takes a line out of the folder.  Was it the one shown above the list, the next line of the list is shown.
local function TakeOut(Key)
	local Next
	if Key == Selected then
		for Index, Data in ipairs(Listed) do
			if Data.key == Key then
				Next = Listed[Index + 1] or Listed[Index - 1]
				break
			end
		end
		Selected = Next and Next.key
	end
	NS.Remove(Key)
	Refresh()
end

-- The right button: what can be done with the line, in a menu of the game's own kind.
local function RowMenu(Row)
	local Key, Record = Row.key, Row.record -- the row frame may show another line by the time an entry is chosen
	if not (MenuUtil and MenuUtil.CreateContextMenu) then return end
	MenuUtil.CreateContextMenu(Row, function(_, Root)
		Root:CreateTitle(NS.Short(Record.name))
		Root:CreateButton("Whisper", function() Whisper(Record) end)
		Root:CreateButton("Copy the line", function() NS.CopyLine(Record) end)
		if Record.always then
			Root:CreateButton("Stop always hiding this line", function() NS.SetAlways(Key, false) end)
		else
			Root:CreateButton("Always hide this line", function() NS.SetAlways(Key, true) end)
		end
		Root:CreateButton("Take it out of the folder", function() TakeOut(Key) end)
	end)
end

-- A click on a row shows its line above the list; the right button also opens the menu.
local function ClickRow(Row, MouseButton)
	if not Row.record then return end
	Select(Row.key)
	if MouseButton == "RightButton" then RowMenu(Row) end
end

-- A click on a name or a link in a row is a click on the row.  With Shift, Ctrl or Alt held it goes to the game,
-- which does what it does for such a click in chat: Shift puts the link in the chat box.
local function ClickRowLink(Row, Link, Text, MouseButton)
	if IsModifierKeyDown and IsModifierKeyDown() then
		ClickLink(Row, Link, Text, MouseButton)
	else
		ClickRow(Row, MouseButton)
	end
end

-- One row of the list.  The game hands out the same row frames again while the list is scrolled.
local function FillRow(Row, Data)
	if not Row.cells then
		Row.cells = {}
		Row:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight", "ADD")
		Row.mark = Row:CreateTexture(nil, "BACKGROUND") -- on the line that is shown above the list
		Row.mark:SetAllPoints()
		Row.mark:SetColorTexture(1, 0.82, 0, 0.18)
		for _, Column in ipairs(COLUMNS) do
			if Column.key == "always" then
				local Check = CreateFrame("CheckButton", nil, Row, "UICheckButtonTemplate")
				Check:SetSize(22, 22)
				Check:SetPoint("LEFT", Row, "RIGHT", 26 - Column.right, 0)
				Check:SetScript("OnClick", function(self)
					NS.SetAlways(Row.key, self:GetChecked() and true or false)
				end)
				Row.check = Check
			else
				local Cell = Row:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
				if Column.right then
					Cell:SetPoint("LEFT", Row, "RIGHT", 4 - Column.right, 0)
				else
					Cell:SetPoint("LEFT", Row, "LEFT", Column.left + 4, 0)
				end
				if Column.room then
					Cell:SetPoint("RIGHT", Row, "RIGHT", -Column.room - 4, 0)
				else
					Cell:SetWidth(Column.width - 8)
				end
				Cell:SetJustifyH("LEFT")
				Cell:SetWordWrap(false)
				Row.cells[Column.key] = Cell
			end
		end
		Row:SetScript("OnEnter", ShowRowTip)
		Row:SetScript("OnLeave", HideTip)
		Row:RegisterForClicks("LeftButtonUp", "RightButtonUp")
		Row:SetScript("OnClick", ClickRow)
		if Row.SetHyperlinksEnabled then
			Row:SetHyperlinksEnabled(true)
			Row:SetScript("OnHyperlinkClick", ClickRowLink)
			Row:SetScript("OnHyperlinkEnter", EnterLink)
			Row:SetScript("OnHyperlinkLeave", LeaveLink)
		end
	end
	local Record = Data.record
	Row.key, Row.record = Data.key, Record
	Row.cells.last:SetText(When(Record.last))
	Row.cells.name:SetText(NameLink(Data.key, Record))
	Row.cells.where:SetText(Record.where or "")
	Row.cells.text:SetText(NS.WithIcons(Record.text))
	Row.cells.hidden:SetText(tonumber(Record.hidden) or 0)
	Row.check:SetChecked(Record.always and true or false)
	Row.mark:SetShown(Data.key == Selected)
end

local function SortBy(Column)
	if SortKey == Column.key then
		Descending = not Descending
	else
		SortKey, Descending = Column.key, Column.descending or false
	end
	Refresh()
end

-- Where the window is and how large, kept for the next time it is opened.
local function SavePlace()
	local Point, _, Relative, X, Y = Frame:GetPoint(1)
	if not Point then return end
	NS.Saved().window = {
		point = Point, relative = Relative, x = X, y = Y,
		width = math.floor(Frame:GetWidth() + 0.5), height = math.floor(Frame:GetHeight() + 0.5),
	}
end

---------------------------------------------------------------------------------------------------------------------
-- The player's own phrases, in the same window: a box to add a phrase, and the list with a button on each phrase that
-- takes it off.  The button at the bottom of the window changes between the hidden lines and this.  Its parts are made
-- the first time it is shown.

local Words, Switch, LineParts

local function ListPhrases()
	if not Words or not Words:IsShown() then return end
	local Saved, Rows = NS.Saved().phrases, {}
	for Index = #Saved, 1, -1 do Rows[#Rows + 1] = { phrase = Saved[Index] } end -- the newest on top
	Words.list:SetDataProvider(CreateDataProvider(Rows), ScrollBoxConstants and ScrollBoxConstants.RetainScrollPosition)
	Words.count:SetText(#Rows == 0 and "No phrases yet, so no line is hidden for its words."
		or ("Your phrases (%d of %d)"):format(#Rows, NS.MAX_PHRASES))
end
NS.PhrasesChanged = ListPhrases -- also when a phrase is added or taken off with a command

local function AddTyped()
	local Told, Added = NS.AddPhrase(Words.box:GetText())
	if Added then
		Words.box:SetText("")
		Told = '"' .. Added .. '" is on the list.'
	end
	Words.said:SetText((Told:gsub("^Spam Folder: ", ""):gsub("^%l", string.upper)))
end

local function FillPhrase(Row, Data)
	if not Row.text then
		Row.text = Row:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
		Row.text:SetPoint("LEFT", 6, 0)
		Row.text:SetPoint("RIGHT", -96, 0)
		Row.text:SetJustifyH("LEFT")
		Row.text:SetWordWrap(false)
		Row.remove = CreateFrame("Button", nil, Row, "UIPanelButtonTemplate")
		Row.remove:SetSize(84, 20)
		Row.remove:SetPoint("RIGHT", -4, 0)
		Row.remove:SetText(REMOVE or "Remove")
		Row.remove:SetScript("OnClick", function()
			local Gone = Row.phrase
			NS.RemovePhrase(Gone)
			Words.said:SetText('"' .. Gone .. '" was taken off.')
		end)
	end
	Row.phrase = Data.phrase
	Row.text:SetText(Data.phrase)
end

-- The box, the button and the list on the left; what a phrase does on the right, in the room a wider window gives.
local function BuildWords()
	Words = CreateFrame("Frame", "SpamFolderFramePhrases", Frame)
	Words:SetPoint("TOPLEFT", Frame, "TOPLEFT", 18, -34)
	Words:SetPoint("BOTTOMRIGHT", Frame, "BOTTOMRIGHT", -18, 32)
	local Title = Words:CreateFontString(nil, "ARTWORK", "GameFontNormalLarge")
	Title:SetPoint("TOPLEFT", Words, "TOPLEFT", 0, -4)
	Title:SetText("Phrases of your own")

	Words.box = CreateFrame("EditBox", "SpamFolderFramePhraseBox", Words, "InputBoxTemplate")
	Words.box:SetSize(280, 22)
	Words.box:SetPoint("TOPLEFT", Title, "BOTTOMLEFT", 6, -12)
	Words.box:SetAutoFocus(false)
	Words.box:SetMaxLetters(NS.MAX_PHRASE + 2) -- and a * on either side
	Words.box:SetScript("OnEnterPressed", AddTyped)
	Words.box:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
	local Add = CreateFrame("Button", "SpamFolderFramePhraseAdd", Words, "UIPanelButtonTemplate")
	Add:SetSize(100, 22)
	Add:SetPoint("LEFT", Words.box, "RIGHT", 8, 0)
	Add:SetText(ADD or "Add")
	Add:SetScript("OnClick", AddTyped)
	Words.said = Words:CreateFontString(nil, "ARTWORK", "GameFontNormalSmall") -- what the last click did
	Words.said:SetPoint("TOPLEFT", Words.box, "BOTTOMLEFT", -6, -8)
	Words.said:SetWidth(410)
	Words.said:SetHeight(12)
	Words.said:SetJustifyH("LEFT")
	Words.said:SetWordWrap(false)
	Words.count = Words:CreateFontString(nil, "ARTWORK", "GameFontNormal")
	Words.count:SetPoint("TOPLEFT", Words.said, "BOTTOMLEFT", 0, -10)

	Words.list = CreateFrame("Frame", "SpamFolderFramePhraseList", Words, "WowScrollBoxList")
	Words.list:SetPoint("TOPLEFT", Words.count, "BOTTOMLEFT", 0, -6)
	Words.list:SetPoint("BOTTOMLEFT", Words, "BOTTOMLEFT", 0, 0)
	Words.list:SetWidth(400)
	local Bar = CreateFrame("EventFrame", "SpamFolderFramePhraseScrollBar", Words, "MinimalScrollBar")
	Bar:SetPoint("TOPLEFT", Words.list, "TOPRIGHT", 6, 0)
	Bar:SetPoint("BOTTOMLEFT", Words.list, "BOTTOMRIGHT", 6, 0)
	local View = CreateScrollBoxListLinearView()
	View:SetElementExtent(24)
	View:SetElementInitializer("Frame", FillPhrase)
	ScrollUtil.InitScrollBoxListWithScrollBar(Words.list, Bar, View)

	local Intro = Words:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
	Intro:SetPoint("TOPLEFT", Words, "TOPLEFT", 450, -34)
	Intro:SetPoint("RIGHT", Words, "RIGHT", 0, 0)
	Intro:SetJustifyH("LEFT")
	Intro:SetJustifyV("TOP")
	Intro:SetText("A chat line that has one of your phrases is hidden the first time it is said, and listed in the folder"
		.. " like a repeat, marked with the phrase.\n\nSpam Folder brings no phrases of its own: nothing is hidden for its"
		.. " words until you add one.\n\nA phrase counts as whole words: hr does not hide \"three\".\n\nA * stands for any"
		.. " ending or beginning: boost* also hides boosting.\n\nYour own lines and those of your group are always shown.")
end

-- The window with the hidden lines (Phrases false) or with the player's phrases.
local function ShowView(Phrases)
	OnPhrases = Phrases and true or false
	if OnPhrases and not Words then BuildWords() end
	for _, Part in ipairs(LineParts) do Part:SetShown(not OnPhrases) end
	if Words then Words:SetShown(OnPhrases) end
	Switch:SetText(OnPhrases and "Hidden lines" or "Phrases")
	if OnPhrases then
		Words.said:SetText("")
		ListPhrases()
	else
		Refresh()
	end
end

local function Build()
	Frame = CreateFrame("Frame", "SpamFolderFrame", UIParent, "ButtonFrameTemplate")
	Frame:Hide()
	local Place = NS.Saved().window
	local Width, Height = WIDTH, HEIGHT
	if type(Place) == "table" and tonumber(Place.width) and tonumber(Place.height) then
		Width = math.max(MIN_WIDTH, math.min(MAX_WIDTH, tonumber(Place.width)))
		Height = math.max(MIN_HEIGHT, math.min(MAX_HEIGHT, tonumber(Place.height)))
	end
	Frame:SetSize(Width, Height)
	local Placed = type(Place) == "table" and type(Place.point) == "string" and tonumber(Place.x) and tonumber(Place.y)
		and pcall(Frame.SetPoint, Frame, Place.point, UIParent, type(Place.relative) == "string" and Place.relative or Place.point,
			Place.x, Place.y)
	if not Placed then -- no place saved, or one the game does not take
		Frame:ClearAllPoints()
		Frame:SetPoint("CENTER")
	end
	Frame:SetToplevel(true)
	Frame:HookScript("OnHide", function(Self) Self:SetFrameStrata("MEDIUM") end) -- (above the options only while they are open)
	Frame:EnableMouse(true)
	Frame:SetMovable(true)
	Frame:SetClampedToScreen(true)
	Frame:RegisterForDrag("LeftButton")
	Frame:SetScript("OnDragStart", Frame.StartMoving)
	Frame:SetScript("OnDragStop", function(self)
		self:StopMovingOrSizing()
		SavePlace()
	end)
	-- Larger or smaller by its bottom right corner, with the corner piece the game's own resizable windows have.
	if Frame.SetResizable and Frame.StartSizing then
		Frame:SetResizable(true)
		if Frame.SetResizeBounds then Frame:SetResizeBounds(MIN_WIDTH, MIN_HEIGHT, MAX_WIDTH, MAX_HEIGHT) end
		local Grip = CreateFrame("Button", "SpamFolderFrameResize", Frame)
		Grip:SetSize(16, 16)
		Grip:SetPoint("BOTTOMRIGHT", Frame, "BOTTOMRIGHT", -4, 4)
		Grip:SetNormalTexture("Interface\\ChatFrame\\UI-ChatIM-SizeGrabber-Up")
		Grip:SetHighlightTexture("Interface\\ChatFrame\\UI-ChatIM-SizeGrabber-Highlight")
		Grip:SetPushedTexture("Interface\\ChatFrame\\UI-ChatIM-SizeGrabber-Down")
		Grip:SetScript("OnMouseDown", function() Frame:StartSizing("BOTTOMRIGHT") end)
		Grip:SetScript("OnMouseUp", function()
			Frame:StopMovingOrSizing()
			SavePlace()
		end)
		Grip:SetScript("OnEnter", function(self)
			GameTooltip:SetOwner(self, "ANCHOR_TOP")
			GameTooltip:SetText("Drag to make the folder larger or smaller")
			GameTooltip:Show()
		end)
		Grip:SetScript("OnLeave", function() GameTooltip:Hide() end)
	end
	if ButtonFrameTemplate_HidePortrait then ButtonFrameTemplate_HidePortrait(Frame) end
	if Frame.SetTitle then
		Frame:SetTitle("Spam Folder")
	elseif Frame.TitleText then
		Frame.TitleText:SetText("Spam Folder")
	end
	if UISpecialFrames then tinsert(UISpecialFrames, "SpamFolderFrame") end -- closes with the Escape key

	Search = CreateFrame("EditBox", "SpamFolderFrameSearch", Frame, "SearchBoxTemplate")
	Search:SetSize(220, 20)
	Search:SetPoint("TOPLEFT", Frame, "TOPLEFT", 18, -32)
	Search:HookScript("OnTextChanged", Refresh)

	Only = CreateFrame("CheckButton", "SpamFolderFrameOnly", Frame, "UICheckButtonTemplate")
	Only:SetSize(24, 24)
	Only:SetPoint("LEFT", Search, "RIGHT", 14, 0)
	local Label = Only.Text or Only.text
	if Label then Label:SetText("Only lines I always hide") end
	Only:SetScript("OnClick", Refresh)

	Tally = Frame:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
	Tally:SetPoint("TOPRIGHT", Frame, "TOPRIGHT", -16, -37)

	-- The line that was clicked: a darker strip above the list with the name and the notes on one line, the buttons
	-- to its right, and the line itself below over up to three lines.
	Pane = CreateFrame("Frame", "SpamFolderFramePane", Frame)
	Pane:SetPoint("TOPLEFT", Frame, "TOPLEFT", 10, -PANE_TOP)
	Pane:SetPoint("TOPRIGHT", Frame, "TOPRIGHT", -10, -PANE_TOP)
	Pane:SetHeight(PANE_HEIGHT)
	local Back = Pane:CreateTexture(nil, "BACKGROUND")
	Back:SetAllPoints()
	Back:SetColorTexture(0, 0, 0, 0.3)
	local Edge = Pane:CreateTexture(nil, "BORDER")
	Edge:SetPoint("BOTTOMLEFT", Pane, "BOTTOMLEFT", 0, 0)
	Edge:SetPoint("BOTTOMRIGHT", Pane, "BOTTOMRIGHT", 0, 0)
	Edge:SetHeight(1)
	Edge:SetColorTexture(1, 1, 1, 0.15)
	Pane.buttons = {}
	local function PaneButton(Name, Text, Wide, Hint, Click)
		local Button = CreateFrame("Button", "SpamFolderFrame" .. Name, Pane, "UIPanelButtonTemplate")
		Button:SetSize(Wide, 22)
		Button:SetText(Text)
		Button:SetScript("OnClick", function()
			if Pane.record then Click(Pane.key, Pane.record) end
		end)
		Button:SetScript("OnEnter", function(self)
			GameTooltip:SetOwner(self, "ANCHOR_TOP")
			GameTooltip:SetText(Hint, nil, nil, nil, nil, true)
			GameTooltip:Show()
		end)
		Button:SetScript("OnLeave", HideTip)
		local Earlier = Pane.buttons[#Pane.buttons] -- the buttons are set from the right
		if Earlier then
			Button:SetPoint("RIGHT", Earlier, "LEFT", -4, 0)
		else
			Button:SetPoint("TOPRIGHT", Pane, "TOPRIGHT", -6, -5)
		end
		Pane.buttons[#Pane.buttons + 1] = Button
		return Button
	end
	PaneButton("TakeOut", "Take out", 84,
		"Take this line out of the folder.  When the player repeats it, it is hidden and listed again.", TakeOut)
	Pane.always = PaneButton("Always", "Always hide", 104,
		"Keep this line of this player hidden for good, or stop doing so.", function(Key, Record)
			NS.SetAlways(Key, not Record.always)
			Refresh()
		end)
	PaneButton("Copy", "Copy", 64, "Put the line in a box it can be copied from.", function(_, Record) NS.CopyLine(Record) end)
	Pane.whisper = PaneButton("Whisper", "Whisper", 84, "Start a whisper to this player.",
		function(_, Record) Whisper(Record) end)
	Pane.head = Pane:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
	Pane.head:SetPoint("TOPLEFT", Pane, "TOPLEFT", 8, -9)
	Pane.head:SetPoint("RIGHT", Pane.whisper, "LEFT", -10, 0)
	Pane.head:SetJustifyH("LEFT")
	Pane.head:SetWordWrap(false)
	Pane.body = Pane:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
	Pane.body:SetPoint("TOPLEFT", Pane, "TOPLEFT", 8, -32)
	Pane.body:SetPoint("BOTTOMRIGHT", Pane, "BOTTOMRIGHT", -8, 5)
	Pane.body:SetJustifyH("LEFT")
	Pane.body:SetJustifyV("TOP")
	Pane.body:SetWordWrap(true)
	if Pane.body.SetMaxLines then Pane.body:SetMaxLines(3) end
	if Pane.SetHyperlinksEnabled then
		Pane:SetHyperlinksEnabled(true)
		Pane:SetScript("OnHyperlinkClick", ClickLink)
		Pane:SetScript("OnHyperlinkEnter", EnterPaneLink)
		Pane:SetScript("OnHyperlinkLeave", HideTip)
	end

	List = CreateFrame("Frame", "SpamFolderFrameList", Frame, "WowScrollBoxList")
	List:SetPoint("TOPLEFT", Frame, "TOPLEFT", 10, -LIST_TOP)
	List:SetPoint("BOTTOMRIGHT", Frame, "BOTTOMRIGHT", -26, 30)
	-- (named like every other part, so that an addon that restyles the game's windows can reach it)
	local Bar = CreateFrame("EventFrame", "SpamFolderFrameScrollBar", Frame, "MinimalScrollBar")
	Bar:SetPoint("TOPLEFT", List, "TOPRIGHT", 6, 0)
	Bar:SetPoint("BOTTOMLEFT", List, "BOTTOMRIGHT", 6, 0)
	local View = CreateScrollBoxListLinearView()
	View:SetElementExtent(ROW_HEIGHT)
	View:SetElementInitializer("Button", FillRow)
	ScrollUtil.InitScrollBoxListWithScrollBar(List, Bar, View)

	for _, Column in ipairs(COLUMNS) do
		local Header = CreateFrame("Button", "SpamFolderFrameSort_" .. Column.key, Frame)
		Header:SetHeight(20)
		if Column.right then
			Header:SetPoint("BOTTOMLEFT", List, "TOPRIGHT", -Column.right, 2)
		else
			Header:SetPoint("BOTTOMLEFT", List, "TOPLEFT", Column.left, 2)
		end
		if Column.room then
			Header:SetPoint("BOTTOMRIGHT", List, "TOPRIGHT", -Column.room, 2)
		else
			Header:SetWidth(Column.width)
		end
		local Text = Header:CreateFontString(nil, "ARTWORK", "GameFontNormalSmall")
		Text:SetPoint("LEFT", Header, "LEFT", 4, 0)
		Text:SetText(Column.title)
		local Arrow = Header:CreateTexture(nil, "ARTWORK")
		Arrow:SetTexture("Interface\\Buttons\\UI-SortArrow")
		Arrow:SetSize(9, 8)
		Arrow:SetPoint("LEFT", Text, "RIGHT", 3, -1)
		Header.key, Header.arrow = Column.key, Arrow
		Header:SetScript("OnClick", function() SortBy(Column) end)
		Header:SetScript("OnEnter", function(self)
			GameTooltip:SetOwner(self, "ANCHOR_TOP")
			GameTooltip:SetText("Sort by " .. Column.title:lower())
			GameTooltip:AddLine("Click again to turn the order around.", 1, 1, 1)
			if Column.tip then GameTooltip:AddLine(Column.tip, nil, nil, nil, true) end
			GameTooltip:Show()
		end)
		Header:SetScript("OnLeave", HideTip)
		Headers[#Headers + 1] = Header
	end

	Empty = Frame:CreateFontString(nil, "ARTWORK", "GameFontDisable")
	Empty:SetPoint("CENTER", List, "CENTER", 0, 0)

	local Clear = CreateFrame("Button", "SpamFolderFrameEmpty", Frame, "UIPanelButtonTemplate")
	Clear:SetSize(130, 22)
	Clear:SetPoint("BOTTOMLEFT", Frame, "BOTTOMLEFT", 8, 4)
	Clear:SetText("Empty the folder")
	Clear:SetScript("OnClick", NS.EmptyFolder)
	local Options = CreateFrame("Button", "SpamFolderFrameOptions", Frame, "UIPanelButtonTemplate")
	Options:SetSize(90, 22)
	Options:SetPoint("BOTTOMRIGHT", Frame, "BOTTOMRIGHT", -24, 4) -- the corner itself is for resizing
	Options:SetText("Options")
	Options:SetScript("OnClick", function()
		Frame:Hide()
		NS.OpenOptions()
	end)
	Switch = CreateFrame("Button", "SpamFolderFrameSwitch", Frame, "UIPanelButtonTemplate")
	Switch:SetSize(110, 22)
	Switch:SetPoint("RIGHT", Options, "LEFT", -4, 0)
	Switch:SetText("Phrases")
	Switch:SetScript("OnClick", function() ShowView(not OnPhrases) end)
	Switch:SetScript("OnEnter", function(self)
		GameTooltip:SetOwner(self, "ANCHOR_TOP")
		GameTooltip:SetText(OnPhrases and "Back to the lines that were hidden"
			or "Phrases of your own: a line that has one is hidden the first time it is said", nil, nil, nil, nil, true)
		GameTooltip:Show()
	end)
	Switch:SetScript("OnLeave", HideTip)
	Kept = Frame:CreateFontString(nil, "ARTWORK", "GameFontDisableSmall")
	Kept:SetPoint("LEFT", Clear, "RIGHT", 10, 0)
	Kept:SetPoint("RIGHT", Switch, "LEFT", -10, 0)
	Kept:SetJustifyH("LEFT")
	Kept:SetWordWrap(true) -- (two lines when the window is narrow)
	if Kept.SetMaxLines then Kept:SetMaxLines(2) end
	-- what makes up the view of the hidden lines, to hide while the phrases are shown
	LineParts = { Search, Only, Tally, Pane, List, Bar, Empty, Clear, Kept }
	for _, Header in ipairs(Headers) do LineParts[#LineParts + 1] = Header end
end

-- Opens the folder, or closes it when it is open.
function NS.ToggleFolder()
	if not NS.Saved() then return end
	if not Frame then Build() end
	if Frame:IsShown() then
		Frame:Hide()
	else
		Frame:Show()
		ShowView(false)
	end
end

-- Opens the folder on the player's phrases.
-- Above: over the game's options window, which stays open.
function NS.ShowPhrases(Above)
	if not NS.Saved() then return end
	if not Frame then Build() end
	Frame:SetFrameStrata(Above and "DIALOG" or "MEDIUM")
	Frame:Show()
	ShowView(true)
end
