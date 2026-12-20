"""The rage-to-good-prompt translator xQc asked for on stream.

    "What if I took all the good word prompts, right? And I built myself a
    translator. And it translates some of the mumbo jumbo that I'm throwing
    into it. And it says, oh, he's saying this garbage. He probably means
    this good word that we know how to operate with. And it translates me
    into being a good prompter."
    — xQc, via The Coding Gopher, M7znDYBC70o [07:30]

Deterministic on purpose: a dictionary and constraint templates, no model,
no API, no spend. Same words in, same prompt out, every time. Memory is a
hash-chained local store (shard_memory.py), so the second session starts
knowing the game instead of re-asking about it.

Usage:
    python3 translator.py "make the water watery and swarm it"
    python3 translator.py --project "Fish Bones" "the fish aren't dying"
    python3 translator.py --recall            # everything memory knows
    python3 translator.py --verify            # check the hash chain
"""

from __future__ import annotations

import argparse
import json
import re
import textwrap
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "native"))
import universal_llm as u  # the checks in native/, as they ran in the video

from schema_mode import LLMAdapter, generate_schema_spec, generate_seasons_spec
from shard_memory import ShardMemory
from vocabulary import GATE_INPUTS, GENERAL, GLOSSARY, INTENTS, PROJECTS, RAGE_SIGNALS

DEFAULT_MEMORY = Path(__file__).parent / "memory" / "shards.jsonl"

# Added when this went public, so the video doesn't show it: the bridge out
# of the demo. Memory here is one local file. NouGenShards is the real thing
# -- memory your AI tools share across sessions and machines.
NOUGENSHARDS_DOWNLOAD = "https://join.nougenai.com"
NOUGENSHARDS_CODE = "https://github.com/Who-Visions/NouGenShards"
BRIDGE_LINE = ("This demo remembers in one local file. NouGenShards is the "
               "real memory your AI tools share: " + NOUGENSHARDS_DOWNLOAD +
               " (code: " + NOUGENSHARDS_CODE + ")")


def detect_project(raw: str) -> str | None:
    for pattern, name in PROJECTS:
        if re.search(pattern, raw, re.IGNORECASE):
            return name
    return None


def detect_intents(raw: str) -> list[dict]:
    """Every intent whose triggers clear its bar, best match first. A prompt
    can carry more than one ask — xQc's usually carry four — so the
    translator keeps them all instead of picking a winner and dropping work."""
    scored = []
    for intent in INTENTS:
        hits = sum(1 for p in intent["triggers"] if re.search(p, raw, re.IGNORECASE))
        if hits >= intent.get("min_hits", 1):
            scored.append((hits, intent))
    scored.sort(key=lambda pair: -pair[0])
    return [intent for _, intent in scored]


def rage_signals(raw: str) -> list[str]:
    return [note for pattern, note in RAGE_SIGNALS if re.search(pattern, raw, re.IGNORECASE)]


def _project_from_memory(memory: ShardMemory, keywords) -> str | None:
    """\"Whenever you block, bonk\" names no game at all. If the prompt's
    keywords point at exactly one project memory knows, that's the game —
    the same way a human collaborator would know. Ambiguous stays unnamed;
    the translator doesn't guess between two games."""
    hits = {}
    for rec in memory.recall(project=None, keywords=keywords):
        if rec["project"] != "unnamed project":
            hits[rec["project"]] = hits.get(rec["project"], 0) + 1
    if not hits or max(hits.values()) < 2:
        return None  # one keyword brush isn't evidence of which game this is
    ranked = sorted(hits.items(), key=lambda pair: -pair[1])
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return None
    return ranked[0][0]


def _dedupe(items):
    seen, out = set(), []
    for item in items:
        key = item if isinstance(item, str) else item[0]
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


# --- Build numbers (the first demo showed text, never a roll) -------------
# The prose spec said "roughly 0.6s total: short startup, invulnerable
# middle, recovery you can cancel out of" and then told the agent to write
# the numbers down. Nothing downstream could build from that, so the
# translator now writes them down itself, deterministically, and labels
# every number with where it came from:
#
#   "his words"   -- xQc said it ("I do shift key. I want him to roll")
#   "the spec"    -- a number already in the constraint text, parsed out
#   "starting default" -- the translator's own first guess, named as a
#        guess. The spec still says tune from the webcam clip; these are
#        the numbers you start tuning FROM, not measurements of the clip.
#
# Same words in, same numbers out. A renderer can read this and animate
# the actual move instead of describing it.
GAME_FPS = 60

def _n(value, source, note=""):
    return {"value": value, "source": source, "note": note}

def build_numbers(raw: str, intents: list[dict]) -> dict:
    out = {}
    low = raw.lower()
    for intent in intents:
        text = " ".join(intent["constraints"])
        if intent["id"] == "dodge-roll":
            m = re.search(r"([0-9]+\.[0-9]+)s total", text)
            total_s = float(m.group(1)) if m else 0.6
            total = round(total_s * GAME_FPS)          # 36 frames
            startup = round(total / 6)                 # "short startup": 6
            iframes = round(total * 4 / 9)             # invulnerable middle: 16
            recovery = total - startup - iframes       # 14
            cancel_from = startup + iframes + recovery // 2 + 1   # frame 30
            key = "Shift" if "shift" in low else None
            out["dodge_roll"] = {
                "fps": _n(GAME_FPS, "starting default", "the rate frame data is quoted at"),
                "input_key": _n(key, "his words", '"And I do shift key. I want him to roll."'),
                "direction": _n("input direction, not facing", "the spec"),
                "total_seconds": _n(total_s, "the spec", '"Roughly 0.6s total" -- parsed from the constraint'),
                "total_frames": _n(total, "the spec", "0.6s at 60fps"),
                "startup_frames": _n([1, startup], "starting default", '"short startup" as a sixth of the move'),
                "iframes": _n([startup + 1, startup + iframes], "starting default",
                              '"invulnerable middle" -- hits during these frames do not count'),
                "recovery_frames": _n([startup + iframes + 1, total], "starting default",
                                      "what is left of the 0.6s"),
                "cancel_window": _n([cancel_from, total], "starting default",
                                    '"recovery you can cancel out of with an attack" -- the back half of recovery'),
                "cancel_into": _n("attack", "the spec"),
                "distance_character_heights": _n(1.8, "starting default",
                                                 "root motion drives it; no teleporting the character and playing a roll on top"),
                "stamina_cost_pct": _n(25, "starting default",
                                       '"stamina cost per roll, so it can\'t be spammed into permanent safety"'),
                "tune_from": _n("his webcam clip of himself rolling on the bedroom rug", "his words",
                                '"I\'m going to send you a video of what the roll should look like"'),
            }
        elif intent["id"] == "aura-arena":
            out["arena_aura"] = {
                "aura_at_spawn": _n(True, "the spec", '"on the character at spawn, at full strength, not faded in"'),
                "aura_strength": _n(1.0, "the spec", '"at full strength. First frame counts."'),
                "fade_in_seconds": _n(0.0, "the spec", '"not faded in, not unlocked, not behind a debug key"'),
                "judged_on_frame": _n(1, "the spec", '"screenshot frame one: aura visible, knight readable"'),
                "backlight": _n(True, "the spec", '"backlight the entrance so the knight reads as a rim-lit silhouette"'),
                "dust_motes": _n(220, "starting default", '"drifting dust motes; aura is mostly light you can see the air in"'),
                "light_shafts": _n(3, "starting default", '"volumetric shafts through the arena openings"'),
                "bloom_on": _n(["aura", "shafts"], "the spec",
                               '"bloom threshold set so the aura and the shafts glow and the stone doesn\'t"'),
            }
        elif intent["id"] == "vehicle-asset":
            # Deliberately no numbers. "More like a buffalo" is a proportions
            # brief -- wider track, higher beltline, thicker C-pillar -- and
            # wider than WHAT is a reference-board question the spec itself
            # leaves open. Inventing millimetres here would be the translator
            # pretending a shrug was a measurement.
            out["buffalo_car"] = {
                "numbers": _n(None, "the spec",
                              "none, on purpose: the brief is proportions against a reference board that does not exist yet"),
                "mass": _n("over the rear wheels", "his words", '"a little more like a buffalo"'),
                "badging": _n("none", "his words", '"but make it not a Dodge Charger"'),
            }
    return out


def translate(raw: str, memory: ShardMemory, project: str | None = None,
              when: str | None = None, remember: bool = True) -> dict:
    """Raw streamer words in; a precise prompt, the vocabulary, the
    references, the guardrails, and the memory receipt out."""
    raw = " ".join(raw.split())
    intents = detect_intents(raw) or [GENERAL]
    keywords = tuple(k for i in intents for k in i.get("keywords", ()))
    project = project or detect_project(raw) or _project_from_memory(memory, keywords) \
        or "unnamed project"

    # Recall happens before translation, the way it should: what the game
    # already decided shapes the prompt instead of trailing behind it.
    recalled, _seen_text = [], set()
    for rec in memory.recall(project=project, keywords=keywords):
        if rec["text"] not in _seen_text:  # same lesson learned in two games, shown once
            _seen_text.add(rec["text"]); recalled.append(rec)

    result = {
        "raw": raw,
        "project": project,
        "intents": [{"id": i["id"], "label": i["label"], "heard": i["heard"]} for i in intents],
        "rage_signals": rage_signals(raw),
        "goals": _dedupe([i["goal"] for i in intents if "goal" in i])
                 or [f"Do what this asks, scoped and checkable: \"{raw}\""],
        "constraints": _dedupe([c for i in intents for c in i["constraints"]]),
        "acceptance": _dedupe([a for i in intents for a in i["acceptance"]]),
        "vocabulary": _dedupe([v for i in intents for v in i["vocabulary"]]),
        "references": _dedupe([r for i in intents for r in i["references"]]),
        "guardrails": _dedupe([g for i in intents for g in i["guardrails"]]),
        "recalled": recalled,
        "remembered_now": [],
        "build_numbers": build_numbers(raw, intents),
    }

    # --- The checks, run for real on this prompt ------------------------
    # universal_llm supplies the invariants; this demo supplies the domain
    # content, which is the split that module asks for in its own docstrings.
    captured = u.capture_intent(raw, source="stream_transcript")
    translated = u.translate_intent(raw, GLOSSARY)
    gates = []
    for intent in intents:
        g = GATE_INPUTS.get(intent["id"], GATE_INPUTS["general"])
        terms = [t for t, _ in intent["vocabulary"]]
        gates.append({
            "intent": intent["label"],
            "swing": u.swing_packet(
                result["goals"][0] if intent is intents[0] else intent.get("goal", raw),
                constraints=intent["constraints"][:3],
                kill_criteria=intent["acceptance"][:2]),
            "vocabulary": u.vocabulary_upgrade(intent["label"], terms),
            "reference": u.reference_first(g["task_kind"], [], captured["words"]),
            "boat": u.boat_score(g["guardrails"], g["sprawl"]),
            "swarm": u.swarm_guard(g["agents"], None),
            "agents_asked": g["agents"],
        })
    result["captured"] = captured
    result["terms_applied"] = translated["terms_applied"]
    result["gates"] = gates
    result["playtest"] = u.playtest_gate(5)

    if remember:
        wrote = []
        if project != "unnamed project":
            rec = memory.remember_if_new("project", project,
                                         f"Project: {project}.", when=when)
            if rec:
                wrote.append(rec)
        for intent in intents:
            for kind, text in intent.get("memory", []):
                rec = memory.remember_if_new(kind, project, text, when=when)
                if rec:
                    wrote.append(rec)
        result["remembered_now"] = wrote
    return result


def render(result: dict) -> str:
    lines = []
    lines.append(f"**What xQc said:** \"{result['raw']}\"")
    lines.append("")
    labels = ", ".join(i["label"] for i in result["intents"])
    lines.append(f"**What it is:** {labels} — {result['project']}")
    for intent in result["intents"]:
        lines.append("")
        lines.append(intent["heard"])
    if result["rage_signals"]:
        lines.append("")
        lines.append("**The rage, translated:**")
        for note in result["rage_signals"]:
            lines.append(f"- {note}")

    if result["recalled"]:
        lines.append("")
        lines.append("### Already known — nobody has to re-explain this")
        lines.append("")
        lines.append("Memory handed these to the translator before it wrote a "
                     "word, from earlier sessions:")
        for rec in result["recalled"]:
            lines.append(f"- [{rec['kind']}] {rec['text']}  (`{rec['id']}`)")

    lines.append("")
    lines.append("### The precise prompt")
    lines.append("")
    lines.append("> **Goal.** " + " ".join(result["goals"]))
    lines.append(">")
    lines.append("> **Constraints.**")
    for c in result["constraints"]:
        lines.append(f"> - {c}")
    lines.append(">")
    lines.append("> **Done when.**")
    for a in result["acceptance"]:
        lines.append(f"> - {a}")
    if result["recalled"]:
        lines.append(">")
        lines.append("> **Standing decisions from earlier sessions — don't "
                     "relitigate these.**")
        for rec in result["recalled"]:
            if rec["kind"] in ("decision", "taste", "fix"):
                lines.append(f"> - {rec['text']}")

    lines.append("")
    lines.append("### Vocabulary upgrade")
    lines.append("")
    lines.append("Lauren Tan's unlock, applied: the words game developers use "
                 "for exactly this ask.")
    lines.append("")
    for term, definition in result["vocabulary"]:
        lines.append(f"- **{term}** — {definition}")

    lines.append("")
    lines.append("### References to attach")
    lines.append("")
    lines.append("His named weakness, so it's a checklist, not a suggestion:")
    lines.append("")
    for r in result["references"]:
        lines.append(f"- [ ] {r}")

    lines.append("")
    lines.append("### Guardrails")
    lines.append("")
    for g in result["guardrails"]:
        lines.append(f"- {g}")

    lines.append("")
    lines.append("### The checks, run on this prompt")
    lines.append("")
    lines.append("These verdicts come from `native/universal_llm.py`, not from "
                 "the demo's opinion of itself.")
    if result.get("terms_applied"):
        applied = "; ".join(f"\"{k}\" \u2192 {v}" for k, v in result["terms_applied"].items())
        lines.append(f"- `translate_intent` applied: {applied}.")
    else:
        lines.append("- `translate_intent` applied nothing — no glossary term "
                     "matched, and the module flags that instead of guessing.")
    for gate in result.get("gates", []):
        ref, boat, swarm, vocab = gate["reference"], gate["boat"], gate["swarm"], gate["vocabulary"]
        lines.append(f"- **{gate['intent']}**: `swing_packet` ready="
                     f"{gate['swing']['ready']} (ambition in the ask, discipline "
                     f"in the guardrails); `vocabulary_upgrade` {vocab['count']} "
                     f"terms, ready={vocab['ready']}; `reference_first` "
                     f"ready={ref['ready']}"
                     + (f" — \"{ref['warning']}\" until the checklist above is attached" if ref["warning"] else "")
                     + f"; `boat_score` {boat['score']} ({boat['verdict']})"
                     + (f"; `swarm_guard({gate['agents_asked']}, cap=None)` "
                        f"approved={swarm['approved']} — {swarm['reason']}"
                        if gate['agents_asked'] > 1 else "; one agent, so no swarm to guard")
                     + ".")
    lines.append(f"- `playtest_gate(5)`: {result['playtest']['verdict']}. "
                 f"{result['playtest']['trash_rule']}.")
    lines.append("")
    lines.append("### What memory keeps from this")
    lines.append("")
    if result["remembered_now"]:
        for rec in result["remembered_now"]:
            lines.append(f"- [{rec['kind']}] {rec['text']}  "
                         f"(`{rec['id']}`, hash `{rec['hash'][:12]}…`)")
    elif result["recalled"]:
        lines.append("Nothing new — memory already held everything this "
                     "prompt would have taught it. That's the point of the "
                     "second session.")
    else:
        lines.append("Nothing durable this time. The demo only stores "
                     "decisions it can name; it doesn't hoard transcripts.")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(BRIDGE_LINE)
    return "\n".join(lines)


def render_compact(result: dict, width: int = 44) -> str:
    """The on-camera view: real fields from translate(), wrapped for a
    narrow terminal, ANSI-coloured the way the demo argues -- amber is his
    words, neon is what the program made of them, purple is memory. This
    selects (goal, two constraints, one acceptance test, the gates, the
    memory lines); it invents nothing. render() stays the full report."""
    A, N, P, D, B, R = "\x1b[33m", "\x1b[32m", "\x1b[35m", "\x1b[90m", "\x1b[1m", "\x1b[0m"
    out = []
    def add(colour, text, indent=""):
        for ln in textwrap.wrap(text, width - len(indent)) or [""]:
            out.append(f"{colour}{indent}{ln}{R}")
    add(D, "INPUT  his words, verbatim")
    add(A, f'"{result["raw"]}"')
    out.append("")
    labels = " + ".join(i["label"] for i in result["intents"])
    add(N + B, f'{result["project"]}  ·  {labels}')
    if result["recalled"]:
        kept = [r for r in result["recalled"] if r["kind"] in ("decision", "reference")]
        if kept:
            out.append("")
            add(P + B, "RECALLED  nobody re-explained this")
            for r in kept:
                add(P, f'[{r["id"]}] {r["text"]}', "  ")
    out.append("")
    add(N + B, "GOAL")
    for g in result["goals"]:
        add(N, g, "  ")
    out.append("")
    add(N + B, "CONSTRAINTS")
    for c in result["constraints"][:2]:
        add("", f"- {c}", "  ")
    out.append("")
    add(N + B, "DONE WHEN")
    add("", result["acceptance"][0], "  ")
    out.append("")
    for gate in result["gates"]:
        line = (f'gates: swing_packet ready={gate["swing"]["ready"]} · '
                f'boat_score {gate["boat"]["score"]} ({gate["boat"]["verdict"]})')
        add(D, line)
        if gate["agents_asked"] > 1:
            add(D, f'swarm_guard({gate["agents_asked"]}, cap=None) '
                   f'approved={gate["swarm"]["approved"]} — {gate['swarm']['reason'].split(';')[0]}')

    for move, nums in result.get("build_numbers", {}).items():
        if move == "dodge_roll":
            v = {k: x["value"] for k, x in nums.items()}
            out.append("")
            add(N + B, "BUILD NUMBERS")
            add(N, f"{v['input_key']} \u2192 roll toward input, {v['total_seconds']}s "
                   f"= {v['total_frames']} frames at {v['fps']}fps", "  ")
            add(N, f"startup {v['startup_frames'][0]}-{v['startup_frames'][1]} \u00b7 "
                   f"i-frames {v['iframes'][0]}-{v['iframes'][1]} \u00b7 "
                   f"recovery {v['recovery_frames'][0]}-{v['recovery_frames'][1]}", "  ")
            add(N, f"cancel into {v['cancel_into']} from frame {v['cancel_window'][0]} \u00b7 "
                   f"distance {v['distance_character_heights']} character heights", "  ")
    if result["remembered_now"]:
        kept = [r for r in result["remembered_now"] if r["kind"] in ("decision", "reference")]
        if kept:
            out.append("")
            add(P + B, "SAVED TO MEMORY")
            for r in kept:
                add(P, f'[{r["id"]}] {r["text"]}', "  ")
    return "\n".join(out)


def render_screen(result: dict) -> str:
    """A few large human lines for a viewer, derived from the same result
    the full report uses. The internals (gate names, scores, shard ids)
    stay in the full report; a person watching a demo needs the move, the
    memory, and the refusal, in words. Every value here comes from
    build_numbers, recalled memory, or the swarm guard's own verdict."""
    A, N, P, D, B, R = "\x1b[33m", "\x1b[32m", "\x1b[35m", "\x1b[90m", "\x1b[1m", "\x1b[0m"
    out = []
    nums = result.get("build_numbers", {})
    if "dodge_roll" in nums:
        v = {k: x["value"] for k, x in nums["dodge_roll"].items()}
        out.append(f"{N}{B}{v['input_key']} · {v['total_seconds']}s · {v['total_frames']} frames{R}")
        out.append("toward input, not facing")
        out.append("the middle can't be hit")
        out.append(f"an {v['cancel_into']} cancels recovery")
        if result["remembered_now"]:
            out.append(f"{P}saved to memory{R}")
        return "\n".join(out)
    if "arena_aura" in nums:
        v = {k: x["value"] for k, x in nums["arena_aura"].items()}
        out.append(f"{N}{B}The arena entrance{R}")
        out.append(f"{N}aura at full strength, frame {v['judged_on_frame']}{R}")
        out.append("no fade-in, no debug key")
        if result["remembered_now"]:
            out.append(f"{P}saved to memory{R}")
        return "\n".join(out)
    # anything else: say what memory brought back, keep the fun words,
    # and put the guard's verdict in one human sentence
    recalled = " ".join(r["text"] for r in result["recalled"]).lower()
    out.append(f"{P}{B}{result['project']} — I remember{R}")
    known = []
    if "shift" in recalled: known.append("Shift roll")
    if "frame one" in recalled: known.append("frame-one arena")
    if known:
        out.append(f"{P}{' · '.join(known)}{R}")
    sounds = [w for w in ("bonk", "kablau", "shpank") if w in result["raw"].lower()]
    if sounds:
        out.append(f"{N}{' · '.join(sounds)}: kept{R}")
    for gate in result["gates"]:
        if gate["agents_asked"] > 1 and not gate["swarm"]["approved"]:
            out.append(f"{A}{gate['agents_asked']} agents? Not without a cap.{R}")
    if result["remembered_now"]:
        out.append(f"{P}saved to memory{R}")
    return "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("prompt", nargs="*", help="the raw words, exactly as yelled")
    parser.add_argument("--project", help="which game this belongs to")
    parser.add_argument("--memory", default=str(DEFAULT_MEMORY),
                        help="path to the shard store")
    parser.add_argument("--recall", action="store_true",
                        help="print everything memory knows and exit")
    parser.add_argument("--verify", action="store_true",
                        help="verify the hash chain and exit")
    parser.add_argument("--file", help="read the raw words from a text file")
    parser.add_argument("--compact", action="store_true",
                        help="narrow ANSI view for running on camera")
    parser.add_argument("--json", action="store_true",
                        help="print the build numbers as JSON, for a renderer to build from")
    parser.add_argument("--screen", action="store_true",
                        help="a few large human lines for a viewer")
    parser.add_argument("--no-remember", action="store_true",
                        help="translate without writing memory")
    parser.add_argument("--schema", action="store_true",
                        help="schema mode: plain English to validated API or JSON Schema")
    parser.add_argument("--schema-format", choices=("api", "json-schema", "flat"), default="api",
                        help="output format for schema mode (default: api)")
    parser.add_argument("--target", choices=("prompt", "schema", "seasons"), default="prompt",
                        help="output target: prompt, schema, or seasons (NouGenSeasons theme pack)")
    parser.add_argument("--llm", action="store_true",
                        help="enable optional LLM adapter in schema/seasons mode (lists and probes models first)")
    parser.add_argument("--llm-model",
                        help="optional model name for --llm (otherwise selected from endpoint discovery)")
    parser.add_argument("--llm-url",
                        help="optional base URL for --llm (otherwise NOUGEN_LLM_BASE_URL)")
    parser.add_argument("--llm-provider", choices=("openai", "gemini"), default=None,
                        help="optional API provider format for --llm (openai or gemini)")
    args = parser.parse_args(argv)

    memory = ShardMemory(args.memory)

    if args.verify:
        ok, verdict = memory.verify()
        print(("OK: " if ok else "BROKEN: ") + verdict)
        print(BRIDGE_LINE)
        return 0 if ok else 1
    if args.recall:
        records = memory.records()
        if not records:
            print("Memory is empty. Translate something first.")
            return 0
        for project in memory.projects():
            print(f"\n## {project}")
            for rec in records:
                if rec["project"] == project:
                    print(f"- [{rec['kind']}] {rec['text']}  (`{rec['id']}`)")
        ok, verdict = memory.verify()
        print(f"\n{verdict}.")
        print(BRIDGE_LINE)
        return 0
    raw = Path(args.file).read_text(encoding="utf-8").strip() if args.file else " ".join(args.prompt)
    if not raw:
        parser.print_usage(sys.stderr)
        return 2

    target = "schema" if args.schema else args.target
    if target in ("schema", "seasons"):
        if target == "seasons":
            spec = generate_seasons_spec(raw, project=args.project)
        else:
            spec = generate_schema_spec(raw, schema_format=args.schema_format, project=args.project)
        if args.llm:
            adapter = LLMAdapter(
                base_url=args.llm_url,
                model=args.llm_model,
                provider=args.llm_provider,
            )
            spec, adapter_meta = adapter.enhance_spec(raw, spec, target=target)
            spec["llm_adapter"] = adapter_meta
        if not args.no_remember:
            proj = spec.get("project") or args.project or "unnamed project"
            if target == "seasons":
                summary = (
                    f"Seasons pack '{spec['holiday']['id']}' "
                    f"(lead {spec['window']['lead_days']}d, tail {spec['window']['tail_days']}d)."
                )
            else:
                ent_names = ", ".join(e["slug"] for e in spec.get("entities", [])) or proj
                summary = f"Schema ({spec.get('format', 'api')}) for {ent_names}."
            memory.remember_if_new("decision", proj, summary)
        print(json.dumps(spec, indent=2))
        return 0 if spec.get("validation", {}).get("valid") else 1

    result = translate(raw, memory, project=args.project,
                       remember=not args.no_remember)
    if args.json:
        print(json.dumps({"input": result["raw"], "project": result["project"],
                          "intents": [i["id"] for i in result["intents"]],
                          "goal": result["goals"][0],
                          "constraints": result["constraints"],
                          "done_when": result["acceptance"],
                          "build_numbers": result["build_numbers"]}, indent=1))
    else:
        print(render_screen(result) if args.screen else render_compact(result) if args.compact else render(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
