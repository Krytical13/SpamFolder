"""Adds a tab named Spam to Chattynator's saved settings: a tab that shows only what the addon Spam Folder sends to it.

usage: python -I -X utf8 add_spam_tab.py <account folder> [--check]
The tab goes at the end of the first chat window of every Chattynator profile that has no tab of that name yet.
The game must be closed, because it writes its settings back when it closes.  One backup is made when something changes.
"""
import pathlib
import shutil
import subprocess
import sys
import time

from lupa.lua51 import LuaRuntime

TAB = [
    "{",
    '["tabColor"] = "b5926c",',
    '["notificationColor"] = "b5926c",',
    '["channels"] = {',
    "},",
    '["whispersTemp"] = {',
    "},",
    '["addons"] = {',
    '["SpamFolder"] = true,',
    "},",
    '["isTemporary"] = false,',
    '["backgroundColor"] = "1a1a1a",',
    '["groups"] = {',
    "},",
    '["name"] = "Spam",',
    '["filters"] = {',
    "},",
    "},",
]


def parse(config_text):
    """The saved settings as plain Python values."""
    lua = LuaRuntime(encoding="utf-8", register_eval=False, register_builtins=False)
    load = lua.eval("function(s) local f = assert(loadstring(s)); local e = {}; setfenv(f, e); f(); return e end")
    kind = lua.eval("type")

    def plain(value):
        if kind(value) != "table":
            return value
        keys = list(value.keys())
        if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
            return [plain(value[i]) for i in range(1, len(keys) + 1)]
        return {str(k): plain(value[k]) for k in keys}

    return plain(load(config_text).CHATTYNATOR_CONFIG)


def add_tabs(lines):
    """Inserts the tab into the first window's tab list of every profile; returns how many lists were changed."""
    out, changed, i, first_window = [], 0, 0, False
    while i < len(lines):
        line = lines[i]
        if line == '["windows"] = {':
            first_window = True
        if line == '["tabs"] = {' and first_window:
            first_window = False
            depth, j, names = 1, i + 1, []
            while depth:
                inner = lines[j]
                if inner == "{" or inner.endswith("= {"):
                    depth += 1
                elif inner in ("},", "}"):
                    depth -= 1
                elif depth == 2 and inner.startswith('["name"] = "'):
                    names.append(inner[len('["name"] = "'):-2].lower())
                j += 1
            block = lines[i:j]          # from the opening line to the line that closes the list
            if "spam" not in names:
                block = block[:-1] + TAB + block[-1:]
                changed += 1
            out += block
            i = j
            continue
        out.append(line)
        i += 1
    return changed, out


def main():
    args = sys.argv[1:]
    path = pathlib.Path(args[0]) / "SavedVariables" / "Chattynator.lua"
    text = path.read_bytes().decode("utf-8", errors="surrogateescape")
    start, end = text.index("CHATTYNATOR_CONFIG = {"), text.index("CHATTYNATOR_MESSAGE_LOG = {")
    assert start < end, "settings are expected before the message log"
    config = text[start:end]
    newline = "\r\n" if "\r\n" in config else "\n"
    changed, lines = add_tabs(config.split(newline))
    if not changed:
        print("Chattynator: a tab named Spam is already there")
        return
    new_config = newline.join(lines)
    before, after = parse(config), parse(new_config)
    for name, profile in after["Profiles"].items():
        tabs = profile["windows"][0]["tabs"]
        if [t["name"].lower() for t in tabs].count("spam") == 1 and tabs[-1]["name"] == "Spam":
            old = before["Profiles"][name]["windows"][0]["tabs"]
            if len(tabs) == len(old) + 1:
                assert tabs[-1]["addons"] == {"SpamFolder": True} and tabs[-1]["groups"] in ({}, [])
                tabs.pop()
    assert before == after, "something other than the new tab changed"
    print(f"Chattynator: Spam tab to add in {changed} profile(s): {', '.join(after['Profiles'])}")
    if "--check" in args:
        return
    running = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Wow.exe"], capture_output=True, text=True).stdout
    if "Wow.exe" in running:
        sys.exit("the game is running: close it first (it writes its settings back when it closes)")
    shutil.copy2(path, path.with_name(f"Chattynator.lua.bak-{time.strftime('%Y%m%d-%H%M%S')}"))
    path.write_bytes((text[:start] + new_config + text[end:]).encode("utf-8", errors="surrogateescape"))
    print("written")


main()
