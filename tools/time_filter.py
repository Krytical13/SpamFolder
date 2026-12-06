"""Times the addon's chat filter inside Lua 5.1, with the test file's stand-ins for the game.

usage: python tools/time_filter.py
Prints microseconds per chat line for the cases that matter.
"""
import pathlib

repo = pathlib.Path(__file__).resolve().parent.parent
source = (repo / "tests" / "test_spam_folder.py").read_text(encoding="utf-8")
setup = source[:source.index("\nwith_spam_tab()\n")]  # everything but the calls that run the checks
scope = {"__file__": str(repo / "tests" / "test_spam_folder.py")}
exec(compile(setup, "test_spam_folder.py", "exec"), scope)
lua, g = scope["fresh"](scope["WITH_TAB"])

lua.execute("""
local f = filters["CHAT_MSG_CHANNEL"]
local function call(text, sender, line)
  return f(nil, "CHAT_MSG_CHANNEL", text, sender, "", "2. Trade - City", sender, "", 2, 2, "Trade", 0, line, "Player-1-" .. sender)
end
results = {}
local line = 0
local function timed(name, count, fn)
  collectgarbage()
  local t = os.clock()
  for i = 1, count do line = line + 1 fn(i, line) end
  results[name] = (os.clock() - t) / count * 1e6
end
-- a line no chat window has asked about yet: the most work for a shown line
timed("1 new line, shown", 2500, function(i, n) call("WTS [Thing] number " .. i .. " cheap, whisper me for the price", "S" .. (i % 500), n) end)
-- the same line asked about again by the next chat window
call("a line that every other chat window asks about again", "Asker", 900001)
timed("2 asked again by another chat window", 200000, function() call("a line that every other chat window asks about again", "Asker", 900001) end)
timed("3 short line", 50000, function(i, n) call("ty " .. (i % 9), "Polite", n) end)
-- a repeat: hidden, written for the Spam tab and noted in the folder
call("WTS the very same thing again and again, whisper me", "Macro", 900002)
timed("4 repeat, hidden", 50000, function(i, n) call("WTS the very same thing again and again, whisper me", "Macro", n) later = {} end)
-- many different lines remembered at once, as on a busy server with a long hiding time
timed("5 new line with 3,000 to 8,000 remembered", 5000, function(i, n) call("LFM some dungeon run number " .. i .. " need all roles", "L" .. i, n) end)
""")
for name, micro in sorted(dict(g.results).items()):
    print(f"{name:40s} {micro:6.2f} microseconds")
