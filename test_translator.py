"""Demo tests. Run: python3 test_translator.py"""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from shard_memory import ShardMemory
from translator import translate, render, detect_intents

PASS = []
def check(name, cond):
    assert cond, name; PASS.append(name)

def fresh():
    return ShardMemory(Path(tempfile.mkdtemp()) / "shards.jsonl")

# His real prompts land in the right domain
check("charger -> vehicle", detect_intents("A Dodge Charger, but make it not a Dodge Charger. A little more like a buffalo")[0]["id"] == "vehicle-asset")
check("aura -> lighting", detect_intents("If I don't see Aura when I enter that arena I am terminating everybody's CPU")[0]["id"] == "aura-arena")
check("roll -> movement", detect_intents("I'm going to send you a video of what the roll should look like. And I do shift key. I want him to roll")[0]["id"] == "dodge-roll")
check("notification -> bugfix", detect_intents("You're still yapping and you're not fixing the notification")[0]["id"] == "bugfix-notification")
check("fish audio isn't combat", "combat-audio" not in [i["id"] for i in detect_intents("give me some audio, I want the fish to go gulp, make the water watery, pellets")])
check("multi-ask kept", len(detect_intents("Whenever you block, bonk. Whenever you kick, shpank. Swarm this mega hard. Use 128 agents")) >= 2)

# Unmatched stays honest
m = fresh(); r = translate("do the thing with the stuff over there", m)
check("unmatched labeled", r["intents"][0]["id"] == "general" and "won't pretend" in r["intents"][0]["heard"])

# The checks actually run and actually refuse
m = fresh(); r = translate("swarm everything very hard. Don't worry about the tokens.", m)
g = [x for x in r["gates"] if x["agents_asked"] == 128][0]
check("swarm_guard refuses no cap", g["swarm"]["approved"] is False)
check("boat leaky", "leaky" in g["boat"]["verdict"])
check("verbatim preserved", r["captured"]["verbatim"].startswith("swarm everything"))
r2 = translate("I want him to roll, shift key, video of what the roll should look like", fresh())
check("reference_first blocks motion w/o ref", r2["gates"][0]["reference"]["ready"] is False)
check("vocab ready", r2["gates"][0]["vocabulary"]["ready"] is True)
check("glossary applied", "roll" in r2["terms_applied"])

# Memory: run 2 recalls run 1 through the file alone
d = Path(tempfile.mkdtemp()) / "shards.jsonl"
m1 = ShardMemory(d)
translate("I'm going to send you a video of what the roll should look like. And I do shift key. I want him to roll.",
          m1, project="the knight game", when="2026-12-18T16:00:00+00:00")
del m1
m2 = ShardMemory(d)  # cold open
r = translate("Whenever you block, bonk. Whenever you kick, shpank.", m2, project="the knight game")
texts = " ".join(x["text"] for x in r["recalled"])
check("session 2 knows the roll", "bound to Shift" in texts and "webcam clip" in texts)
check("recall rides in prompt", "Standing decisions" in render(r))

# Chain integrity + tamper evidence
ok, _ = m2.verify(); check("chain intact", ok)
lines = d.read_text().splitlines()
rec = json.loads(lines[1]); rec["text"] = "edited after the fact"; lines[1] = json.dumps(rec, sort_keys=True)
d.write_text("\n".join(lines) + "\n")
ok, verdict = ShardMemory(d).verify()
check("tamper caught", not ok and "shard-0002" in verdict)

# No duplicates, deterministic
m = fresh()
a = translate("If I don't see Aura when I enter that arena", m, project="k", when="2026-12-18T16:00:00+00:00")
n = len(m); b = translate("If I don't see Aura when I enter that arena", m, project="k", when="2026-12-18T17:00:00+00:00")
check("no duplicate memory", len(m) == n and b["remembered_now"] == [])
m3, m4 = fresh(), fresh()
check("deterministic", render(translate("make the water watery, pellets sink, fish", m3, when="2026-12-18T16:00:00+00:00"))
      == render(translate("make the water watery, pellets sink, fish", m4, when="2026-12-18T16:00:00+00:00")))

# Project inference needs evidence, not a brush
m = fresh(); translate("swarm everything very hard", m)
check("weak evidence stays unnamed", translate("swarm it again", m)["project"] == "unnamed project")

print(f"{len(PASS)}/{len(PASS)} pass")
