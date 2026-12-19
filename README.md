# Spam Folder

A World of Warcraft Forever addon (interface 16001). It shows every public chat line the first time, hides the same
player's exact repeats of it for a while, and keeps what it hid where you can still read it.

On CurseForge: https://www.curseforge.com/wow/addons/spam-folder

![Spam Folder logo](art/logo.png)

## What it does

- A line in a channel, /say, /yell or a custom emote is shown the first time it is said.
- When the same player sends exactly the same text again within 30 minutes, the repeat is hidden. The same line posted
  to several channels at once counts as a repeat. The time can be set from 5 minutes to 30 days, or to Forever, and
  counts from the last time the line was shown. Spam Folder remembers up to 12,000 different lines for this, also
  through a logout; when there are more, the oldest tenth is forgotten and shown once more.
- Nothing is judged by its wording unless you ask for it. Spam Folder brings no word lists and no scores, so a line is
  never hidden the first time, unless you chose that line yourself or wrote a phrase of your own (below).
- Never hidden: lines shorter than 12 letters ("ty", "lol"; in any alphabet, links counted by their names), your own
  lines, lines from your party or raid, and lines from game masters.
- Channels, /say, /yell and custom emotes each have their own switch.

## Where the hidden lines go

**The Spam tab** is the running list: every hidden line as chat would have shown it, with the player's name clickable
and a note of how often that player has sent the line. It has one line per player and text: when that line is hidden
again, the newer line takes the place of the earlier one, with the count as it is then.

- The game's own chat, and addons that keep its chat windows: a chat window named Spam is set up at the first login
  and appears after one reload, which the introduction offers as a button. When the game builds the tab by itself a
  moment later, the request to reload is taken back.
- Chattynator: the tab is added to the first chat window by itself.
- A tab you close stays closed; the options page or `/spamfolder tab` brings it back. A tab or window named Spam that
  you made yourself is used as it is.

**The folder** is the record: one row per player and line, with where it was last said, when, and how often it was
hidden. Click the minimap button or type `/spamfolder`.

- Type in the search box to find a line, a player or a place.
- Click a column heading to sort by it; click again to turn the order around.
- Tick "Always hide" on a row to keep that line of that player hidden for good; untick it to stop.
- Drag the bottom right corner to make the window larger or smaller; a wider window shows more of each line.
- Click a line to show it above the list: the whole line, with buttons to whisper the player, copy the line, always
  hide it or take it out of the folder. Right-click a line for the same in a menu.
- In the line shown above the list, the player's name and the links work as in chat: click the name to whisper,
  right-click it for the game's menu, click an item or profession link to open it.
- Lines are kept for 7 days by default: until logout, 1, 3, 7, 14 or 30 days, or forever. The folder holds 2,000
  lines (with Forever, the newest 2,000). This is separate from how long a repeat stays hidden.

You can also right-click a player's name in chat and choose **Always hide** for one of their lines.

## Phrases of your own

Optional, and empty until you write one: a list of phrases. A line that has one of them is hidden the first time it
is said, by any player, and goes to the Spam tab and the folder like a repeat, marked with the phrase that hid it. So
you can always see what a phrase is hiding.

- The list is in the folder window: click **Phrases** at the bottom of the folder. Type a phrase in the box and click
  Add; every phrase on the list has a Remove button. The same button takes you back to the hidden lines.
- `/spamfolder block tank for hire` and `/spamfolder unblock tank for hire` do the same from chat.
- A phrase counts as whole words: `hr` hides "HR on plate" and "(HR)", not "three".
- A `*` stands for any ending or beginning: `boost*` also hides "boosting".
- Capitals and extra spaces do not matter. A phrase has 2 to 60 characters and the list holds 50.
- Your own lines, your group's and game masters' are always shown, and the switches for channels, /say, /yell and
  custom emotes apply here too.

## Commands

| Command | What it does |
|---|---|
| `/spamfolder` | opens or closes the folder |
| `/spamfolder status` | shows the state and the counts |
| `/spamfolder on`, `off` | turns the hiding on or off |
| `/spamfolder 60` | sets the minutes a repeat stays hidden |
| `/spamfolder forever` | a line is shown once and its repeats stay hidden for good |
| `/spamfolder reset` | forgets the lines it has seen, so every line is shown once more |
| `/spamfolder tab` | adds the Spam tab again |
| `/spamfolder clear` | empties your own list of always hidden lines |
| `/spamfolder block <phrase>` | hides lines that have this phrase of yours |
| `/spamfolder unblock <phrase>` | takes the phrase off your list |
| `/spamfolder phrases` | shows your phrases |
| `/spamfolder minimap` | hides or shows the minimap button |

All options are in Settings > AddOns > Spam Folder. Settings and the folder are shared by all characters of an account.

## With other addons

- Chat addons that keep the game's chat windows (Prat, ElvUI, EllesmereUI's chat, Glass) get the Spam tab the way the
  game's own chat does. Chattynator keeps its own windows and gets its own tab.
- Info bars that show what other addons hand them (Titan Panel, ChocolateBar, EllesmereUI's Data Bars) can show Spam
  Folder: the number of lines hidden since login, with the minimap button's tooltip and clicks. Pick "Spam Folder" in
  the bar's own list. Nothing extra is installed for it.
- Addons that gather the minimap buttons gather this one (`SpamFolderMinimapButton`) like any other. It is also in the
  game's own list of addons at the minimap.
- The folder is made of the game's own window parts, all named (`SpamFolderFrame` and what is in it), so an addon
  that restyles the game's windows can restyle it.
- Other spam filters can run beside it. Spam Folder only hides a line; it never changes one.

## Status

Used in the game: the filter, the Spam tab in the game's own chat and in Chattynator, the folder window, the
introduction, the options page and the minimap button. The right-click menu on a name and the feed for
info bars have only been run in the tests so far. Reports are welcome.

## Ideas and bug reports

Open an issue here, or leave a comment on the CurseForge page. For a bug, please say which chat addon you use and
include the error text if the game showed one.

## Development

Nothing is needed to use the addon. To work on it you need Python with `lupa` (and `Pillow` for the logo).

- `python tests/test_spam_folder.py` loads the addon in Lua 5.1 with stand-ins for the game and checks the filter, the
  three chat set-ups, the folder, the menus, the dialogs, the minimap button and the options page.
- `python tools/time_filter.py` times the filter: about 10 microseconds for a new chat line and half a microsecond when
  another chat window asks about the same line.
- `python tools/package.py` builds `dist/SpamFolder-<version>.zip` for upload.
- `python tools/make_logo.py` draws `art/logo.png` and `SpamFolder/Icon.tga` with code. No game art is used.
- `python tools/add_spam_tab.py` adds the Chattynator tab to its saved settings with the game closed. The addon does
  this by itself in the game; the script is for repairs.

The rule was measured on 1,119 yells and says saved from one realm: it hid 445 of 640 trade offers and 5 of 279
ordinary lines, each of those a sentence its sender had repeated.

## Licence

MIT, see `LICENSE`. Author: Krytical13.
