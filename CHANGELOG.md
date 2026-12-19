# Changelog

## 1.7.2

- The folder can now keep lines forever: Settings > AddOns > Spam Folder > Keep hidden lines for > Forever. It then
  keeps the newest 2,000 lines, plus every line you always hide.
- The note at the bottom of the folder window names both times: how long the folder keeps a line, and how long its
  repeats stay hidden. Before, it named only the first, so "repeats hidden forever" looked like it had not been saved.
- The Always hide column explains itself when you point at its title: only you tick it, and a ticked line is hidden
  every time, even the first. Repeats are hidden without it.

## 1.7.1

- Your own phrases are now edited in the folder window instead of on a page of the options: the new Phrases button at
  the bottom of the folder shows a box with an Add button and your phrases below it, each with a Remove button. The
  same button goes back to the hidden lines.
- The button on the options page now opens the folder on that list. The Phrases page under Settings > AddOns > Spam
  Folder is gone.
- That button no longer throws away options you changed and had not applied yet: the options then stay open and the
  folder opens on top of them.
- When more than 12,000 different lines are remembered, only the oldest tenth is forgotten, not about half of them.
  After a logout with a full memory, the first new line no longer sets this off.
- Other alphabets: a short line is counted in letters, not bytes, so "спасибо!" is a short line and never hidden.
  Links count by their names. Capitals of accented Latin, Greek and Cyrillic letters count as small letters, for
  repeats, phrases and the folder's search.
- Always hide also works on a custom emote from before a reload.
- Long sessions: what is kept about lines a phrase hid before they were ever shown, and about the Spam tab's lines,
  no longer grows all session.

## 1.7.0

- New and optional: phrases of your own. A line that has one of your phrases is hidden the first time it is said, and
  listed in the Spam tab and the folder like a repeat, with the phrase that hid it. The list is empty until you write
  one, so nothing changes if you leave it alone.
- The list is a new page in the game's options, Settings > AddOns > Spam Folder > Phrases: a box with an Add button,
  and your phrases below it, each with a Remove button. The Spam Folder options page has a button that opens it.
- The same from chat: `/spamfolder block <phrase>`, `/spamfolder unblock <phrase>` and `/spamfolder phrases`.
- A phrase counts as whole words (`hr` does not hide "three"), and a `*` stands for any ending or beginning (`boost*`
  also hides "boosting"). Your own lines, your group's and game masters' are still always shown.

## 1.6.1

- The game's own chat: at a login the game sometimes builds the Spam tab by itself, a moment after Spam Folder asked
  for it. The request to reload is then taken back, since the tab is already there.

## 1.6.0

- A repeat can stay hidden for longer. The time is now a list from 5 minutes to 30 days, and Forever: a line is then
  shown once and its repeats stay hidden. (It was a slider that ended at 4 hours.) A time you had set stays as it is.
- For the long times Spam Folder remembers up to 12,000 different lines, also through a logout. When there are more,
  the oldest are shown once more.
- `/spamfolder forever` sets Forever, and `/spamfolder <minutes>` takes any time up to 30 days.
- The Spam tab has one line per player and text. When that line is hidden again, the newer line takes the place of the
  earlier one and says how often it has been sent by now. (Every repeat used to add a line, so the tab showed the same
  text again and again, each with its own count.)

## 1.5.0

- A click on a line in the folder shows it above the list: the whole line, who said it, where and how often, with
  buttons to whisper the player, copy the line, always hide it or take it out. The player's name and the links in the
  line work there as they do in chat. (A click used to start a whisper.)
- The line you clicked stays marked in the list. When you take it out, the next line is shown.
- In the list a click on a name or a link is a click on the line. With Shift held it still goes to the game, which
  puts the link in the chat box.
- Info bars that show what other addons hand them (Titan Panel, ChocolateBar, EllesmereUI's Data Bars) can show Spam
  Folder: the number of lines hidden since login, with the minimap button's tooltip and clicks. There is nothing to
  install for it. Pick "Spam Folder" in the bar's own list of things to show.
- The folder's scroll bar has a name, so an addon that restyles the game's windows can reach every part of the folder.

## 1.4.0

- In the folder, a player's name and the links in a line work as they do in chat: click the name to whisper,
  right-click it for the game's menu, click an item or profession link to open it, point at an item to see it.
- A click on a row whispers its player. A right-click opens a menu for the line: whisper, copy the line (to get at
  an address in it), always hide it, or take it out of the folder.
- Names in the folder are in their class colour.
- The search box and the sorting by line go by the line as it reads. Typing "item" used to match every line that had
  an item link in it, because the hidden code of the link was searched too.
- A row's tooltip opens beside the pointer, not at the far right end of the row.
- The folder window can be made larger or smaller by dragging its bottom right corner. The extra width goes to the
  line, and the size is remembered.
- Pointing at Spam Folder in the game's list of addons at the minimap shows the same tooltip as the minimap button.

## 1.3.2

- A reload or a relog no longer makes Spam Folder forget what it has shown: a repeat stays hidden for its full time.
- The Spam tab starts each session with one line saying what it is for, so an empty tab is not mistaken for a broken one.
- The folder window is a little wider, so long player and channel names fit.

## 1.3.1

- The filter no longer slows down when thousands of different lines are remembered at once.
- "Always hide" in a name's menu also works on chat lines from before a reload.
- The game's own chat: the Spam tab takes the main window's text size and non-interactive setting, never uses one of
  the game's own windows, and its lines carry the chat time stamp.
- "Until I log out" keeps the folder through a reload.
- Emotes and raid icons are written in the Spam tab the way chat shows them.
- If the Spam tab cannot be added, Spam Folder says so and tries again at the next login.
- Listed under Chat in the game's addon list.

## 1.3.0

- First release.
