# NouGen Translator

**xQc asked for a translator that turns his mumbo jumbo into good prompts. We built him one.**

Mumbo jumbo goes in. A real spec comes out, with the constraints, the tests that tell you when it's done, and numbers a game can actually build from. Then it remembers what your game already decided, so the next session doesn't start from zero.

This is the code that ran in our video, not a cleaned-up rewrite for the repo. The `inputs/` folder holds the exact words it was fed on camera.

## Run it

You need Python 3.10 or newer. There's nothing to install, no model runs, and nothing costs anything.

```bash
git clone https://github.com/Who-Visions/nougen-translator.git
cd nougen-translator
python3 translator.py --screen --file inputs/roll.txt --project "the knight game"
```

That gives you the short version. Drop `--screen` for the full spec:

```bash
python3 translator.py --file inputs/roll.txt --project "the knight game"
python3 translator.py "make the water watery and swarm it"
python3 translator.py --schema "Store products with name, price, description, and stock status"
python3 translator.py --schema --schema-format json-schema "User profiles with name, email, age"
python3 translator.py --target seasons "Christmas theme 14 days before and 2 days after"
python3 translator.py --recall     # everything it remembers
python3 translator.py --verify     # check nobody edited the memory
python3 test_translator.py
```

## Schema mode and NouGenSeasons target

`--schema` (or `--target schema`) turns plain English into a validated API schema with entities, typed fields, required lists, JSON Schema definitions, and REST CRUD routes (including optional `X-API-Key` auth when requested). Add `--schema-format json-schema` for a standalone Draft 2020-12 JSON Schema object.

`--target seasons` emits a validated theme-pack spec for [NouGenSeasons](https://github.com/Who-Visions/NouGenSeasons) with a holiday id, calendar rule, lead/tail window, CSS custom property tokens, reduced-motion asset settings, and off-switch metadata.

Both modes run deterministically with the Python standard library first. Passing `--llm` enables an optional stdlib HTTP adapter that reads its endpoint and credentials from environment variables (`NOUGEN_LLM_BASE_URL`, `NOUGEN_LLM_API_KEY`, optional `NOUGEN_LLM_MODEL`, optional `NOUGEN_LLM_PROVIDER=openai|gemini`), lists available models first, probes the selected model before calling it, validates the response, and falls back to the deterministic output if anything fails. No model names or API keys are hardcoded.

## The dodge roll

Here's what xQc actually said, and what the translator made of it:

> "Also, you know what? I'm going to send you a video of what the roll should look like, and you do that. And I do shift key. I want him to roll. Okay? Like this. Ready? So, I'm fighting, and I go like this. Like that."

```
Shift · 0.6s · 36 frames
toward input, not facing
the middle can't be hit
an attack cancels recovery
saved to memory
```

The full spec goes further. Roll toward the direction the player is pressing, not the way the character happens to face. Root motion drives the distance, so nobody teleports the knight and plays a roll on top. Stamina cost per roll, or it becomes permanent safety. And it's done when a swing that lands during the i-frames does no damage, while the same swing during recovery does.

Add `--json` and you get the build numbers on their own: startup on frames 1–6, i-frames 7–22, recovery 23–36, and an attack can cancel recovery from frame 30. That's the file our animation read to draw the roll in the video.

One thing worth saying plainly: those frame splits are starting defaults you tune. Shift came from xQc's own words and 0.6 seconds came from the spec, but where startup ends and the i-frames begin is the translator's first guess. Every number in the JSON says where it came from, and the spec still tells you to tune against his webcam clip. The defaults give you somewhere real to start tuning from. They aren't measurements of the clip, and the code doesn't pretend otherwise.

## The part that matters: it remembers

Run the roll, then the arena, then this, which names no game at all:

```bash
python3 translator.py --screen --file inputs/aura.txt --project "the knight game"
python3 translator.py --screen --file inputs/bonk.txt
```

```
the knight game — I remember
Shift roll · frame-one arena
bonk · kablau · shpank: kept
128 agents? Not without a cap.
saved to memory
```

Nobody re-explained anything. It worked out which game this was from what it already knew, kept his sound words because they're the fun part, and refused to launch 128 agents without a spending cap. Memory here is a hash-chained file, so if anyone edits a line by hand, `--verify` catches it and names the record they touched.

## What this demo is, and what it isn't

The translator is a dictionary and a set of constraint templates. Same words in, same spec out, every time. It covers the things xQc yelled about — movement, lighting, vehicles, combat audio, the fish tank, bug fixes, agent swarms — and when a prompt falls outside them it says so instead of inventing a translation. Memory is one local file with keyword recall.

That's the shape of the idea, not the scale of it.

## Get the real memory: NouGenShards

**[Download NouGenShards at join.nougenai.com](https://join.nougenai.com)**

You sign in with Google, download one setup file, and open it. It installs everything, starts your own node, and connects the AI tools you already use, so Claude, ChatGPT, Cursor and the rest share one memory instead of each starting cold. Your memory stays on your computer.

The code is public too, if you'd rather read it first or install it yourself: [github.com/Who-Visions/NouGenShards](https://github.com/Who-Visions/NouGenShards). There's more on what it does at [nougenai.com/shards](https://nougenai.com/shards).

The translator points there itself, at the end of a full spec and after `--recall` or `--verify`. We added that line when this repo went public, so it isn't in the video. Everything else ran exactly as you saw it.

## What's in here

- `translator.py` — the translator, the build numbers, and the views (`--screen`, `--compact`, `--json`, `--schema`, `--target seasons`, full spec)
- `schema_mode.py` — deterministic plain-English-to-schema core, NouGenSeasons theme-pack emitter, validator, and optional discovery-first LLM adapter
- `vocabulary.py` — the game-dev dictionary, constraints, and acceptance tests
- `shard_memory.py` — the demo's hash-chained memory file
- `native/universal_llm.py` — the checks the translator runs on every prompt, copied from NouGen's internal module as they ran. The rest of that module handles private routing and accounting, so it stayed home.
- `inputs/` — the exact words from the video
- `test_translator.py` — unit tests, no framework needed

The video's renderer isn't in here. This repo is the translator.

---

Who Visions LLC creates NouGen AI so businesses' AIs and tools have memory that creates continuous work. The rage can stay — that's entertainment. The re-explaining doesn't have to.
