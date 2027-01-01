"""Names, colours and small writers that every part of the build uses."""

import json

import yaml


NS = "minijeux"
GAME_VERSION = "26.1.2"
DIM = NS + ":arenes"
WORLD = "world_" + NS + "_arenes"
SPAWN = "0.5 101 9.5"
SLOTS = 20
NAME, KANJI = "Hanami", "花見"  # the lobby's name, wherever players read it
_SC = dict(zip("abcdefghijklmnopqrstuvwxyz", "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢ"))
SC = lambda t: "".join(_SC.get(c, c) for c in t.lower())  # small capitals, readable without a resource pack
W = lambda p, t: (
    p.parent.mkdir(parents=True, exist_ok=True),
    p.write_text(t, encoding="utf-8", newline="\n"),
)
J = lambda o: json.dumps(o, ensure_ascii=False, indent=1)
SNBT = lambda o: json.dumps(o, ensure_ascii=False)
D = lambda o: yaml.safe_dump(o, allow_unicode=True, sort_keys=False, width=1000)
GRAD = "<gradient:#ff9ecf:#c77dff><b>%s</b></gradient>"
OUT = 'paper[custom_data~{mj:"quitter"}]'
# The way out: no window. A right click starts a 3 second countdown, another one cancels it.
# The trigger fires on every tick while the button is held, so only a click after a pause counts.
# Putting it away cancels it too: the wheel goes from the first slot to this one, and who holds the button to
# paint or to shoot would leave without knowing why.
bar = lambda *t: "title @s actionbar " + SNBT(list(t))
leave = f'function {NS}:menu {{menu:"mj_quitter"}}'
T = "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],scale:[%sf,%sf,%sf]}"
# Our own model: a red bed nobody else sees in the hand, which would give an invisible player away
BED = 'paper[item_model="minijeux:lit",custom_name={text:"Quitter la partie",color:"red",italic:false},lore=[{text:"Clic droit, puis garde-le en main 3 secondes",color:"gray",italic:false}],custom_data={mj:"quitter"},max_stack_size=1,consumable={consume_seconds:100000f,animation:"none",has_consume_particles:false}]'
say = lambda t, c, p: [
    "title @s times 0 25 5",
    'title @s subtitle ""',
    f'title @s title {{text:"{t}",color:"{c}",bold:true}}',
    f"playsound block.note_block.pling master @s ~ ~ ~ 1 {p}",
]
# The evening, led from MineControl: send everyone to a game, call everyone back, places of a game.
LOBBY = "tag=mj_hub"  # who is in no arena
shout = lambda who, small, big, col: [
    f"title {who} times 5 45 10",
    f"title {who} subtitle " + SNBT({"text": big, "color": col, "bold": True}),
    f"title {who} title " + SNBT({"text": SC(small), "color": "white"}),
    f"execute as {who} at @s run playsound block.note_block.chime master @s ~ ~ ~ 1 1.2",
]
ST = f"{NS}:hud"
GR = "#c9cfdb"
