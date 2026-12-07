-- Spam Folder: the window that lists what was hidden, to read, search and sort.  Built from the game's own window,
-- search box, list and button parts the first time it is opened.
local _, NS = ...

local WIDTH, HEIGHT, ROW_HEIGHT = 880, 440, 20
local MIN_WIDTH, MIN_HEIGHT, MAX_WIDTH, MAX_HEIGHT = 680, 240, 1800, 1200 -- the window can be dragged between these
-- The columns before the line are placed from the list's left edge and those after it from its right edge.  The line
-- takes the room between them, so it is the line that grows when the window is made wider.
local COLUMNS = {
	{ key = "last", title = "Last hidden", width = 92, descending = true },
	{ key = "name", title = "Player", width = 130 },
	{ key = "where", title = "Where", width = 116 },
	{ key = "text", title = "Line" },
	{ key = "hidden", title = "Hidden", width = 56, descending = true },
	{ key = "always", title = "Always hide", width = 84, descending = true },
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
		Entry = { of = Record.text, text = (NS.Bare(Record.text):lower():gsub("%s+", " ")) }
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
		or Record.name:lower():find(Query, 1, true) ~= nil
		or tostring(Record.where or ""):lower():find(Query, 1, true) ~= nil
end

local function Refresh()
	Pending = nil
	if not Frame or not Frame:IsShown() then return end
	local Query = strtrim(Search:GetText() or ""):lower():gsub("%s+", " ")
	local Chosen = Only:GetChecked() and true or false
	local Rows, Total = {}, 0
	for Key, Record in pairs(NS.Saved().records) do
		Total = Total + 1
		if (not Chosen or Record.always) and (Query == "" or Matches(Record, Query)) then
			Rows[#Rows + 1] = { key = Key, record = Record, sort = SortValue(Record) }
		end
	end
	table.sort(Rows, Before)
	List:SetDataProvider(CreateDataProvider(Rows), ScrollBoxConstants and ScrollBoxConstants.RetainScrollPosition)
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
	Kept:SetText("Lines are kept " .. (NS.Saved().keep == 0 and "until you log out" or ("for " .. NS.KeepLabel()))
		.. ".  Lines you always hide are kept until you untick them.")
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

local function ShowRowTip(Row)
	local Record, Tip = Row.record, GameTooltip
	if not Record or not Tip then return end
	Tip:SetOwner(Row, "ANCHOR_CURSOR_RIGHT") -- beside the pointer: the row is as wide as the window
	Tip:SetText(NS.Short(Record.name) .. (Record.where and Record.where ~= "" and (" in " .. Record.where) or ""))
	Tip:AddLine(NS.WithIcons(Record.text), 1, 1, 1, true)
	Tip:AddLine(" ")
	local Times = tonumber(Record.hidden) or 0
	if Times > 0 then
		Tip:AddLine(("Hidden %d %s, first on %s, last on %s."):format(Times, Times == 1 and "time" or "times",
			date("%d %b %H:%M", tonumber(Record.first) or 0), date("%d %b %H:%M", tonumber(Record.last) or 0)), nil, nil, nil, true)
	end
	if Record.always then
		Tip:AddLine("You chose to always hide this line of this player.", nil, nil, nil, true)
	end
	Tip:AddLine("Click: whisper.  Right-click: more for this line.", 0.6, 0.6, 0.6, true)
	Tip:AddLine("The name and the links work as in chat.", 0.6, 0.6, 0.6, true)
	Tip:Show()
end

local function HideTip()
	if GameTooltip then GameTooltip:Hide() end
end

-- A player's name as chat writes it: in the class colour where the class is known, and as the link the game puts
-- on a name in chat, so a click whispers and a right-click opens the game's menu for that player.
local function NameLink(Key, Record)
	local Name = NS.Short(Record.name)
	local Colour = NS.ClassColour(Key, Record)
	if Colour then Name = "|c" .. Colour .. Name .. "|r" end
	if Record.name == "" or Record.name == "?" or Record.name:find("[|:]") then return Name end
	return "|Hplayer:" .. Record.name .. "|h" .. Name .. "|h"
end

-- A click on a name or on a link in a row is handed to the game, which does what it does for a click in chat.
local function ClickLink(_, Link, Text, MouseButton)
	if type(SetItemRef) == "function" then SetItemRef(Link, Text, MouseButton) end
end

-- Pointing at a link the game's tooltip can show (an item, an enchant, a spell, a quest) shows it; anything else
-- shows the row's own tooltip.
local SHOWABLE = { item = true, enchant = true, spell = true, quest = true }
local function EnterLink(Row, Link)
	local Tip = GameTooltip
	if Tip and Tip.SetHyperlink and type(Link) == "string" and SHOWABLE[Link:match("^(%a+):") or ""] then
		Tip:SetOwner(Row, "ANCHOR_CURSOR_RIGHT")
		if pcall(Tip.SetHyperlink, Tip, Link) then
			Tip:Show()
			return
		end
	end
	ShowRowTip(Row)
end

local function LeaveLink(Row)
	if Row.IsMouseOver and Row:IsMouseOver() then
		ShowRowTip(Row)
	else
		HideTip()
	end
end

-- A click on a row, outside its name and links: a whisper to the player, as a click on a name in chat starts one.
local function Whisper(Record)
	local Name = Record.name
	local Tell = (ChatFrameUtil and ChatFrameUtil.SendTell) or ChatFrame_SendTell
	if type(Name) ~= "string" or Name == "" or Name == "?" or not Tell then return end
	Tell(Name)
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
		Root:CreateButton("Take it out of the folder", function()
			NS.Remove(Key)
			Refresh()
		end)
	end)
end

local function ClickRow(Row, MouseButton)
	if not Row.record then return end
	if MouseButton == "RightButton" then
		RowMenu(Row)
	else
		Whisper(Row.record)
	end
end

-- One row of the list.  The game hands out the same row frames again while the list is scrolled.
local function FillRow(Row, Data)
	if not Row.cells then
		Row.cells = {}
		Row:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight", "ADD")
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
			Row:SetScript("OnHyperlinkClick", ClickLink)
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

	List = CreateFrame("Frame", "SpamFolderFrameList", Frame, "WowScrollBoxList")
	List:SetPoint("TOPLEFT", Frame, "TOPLEFT", 10, -86)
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
	Kept = Frame:CreateFontString(nil, "ARTWORK", "GameFontDisableSmall")
	Kept:SetPoint("LEFT", Clear, "RIGHT", 10, 0)
	Kept:SetPoint("RIGHT", Options, "LEFT", -10, 0)
	Kept:SetJustifyH("LEFT")
	Kept:SetWordWrap(false)
end

-- Opens the folder, or closes it when it is open.
function NS.ToggleFolder()
	if not NS.Saved() then return end
	if not Frame then Build() end
	if Frame:IsShown() then
		Frame:Hide()
	else
		Frame:Show()
		Refresh()
	end
end
