"""The dictionary Lauren Tan told xQc to read, as data.

Each intent is one kind of ask a game developer would recognise: how to spot
it in raw streamer words, the goal restated in dev language, constraints,
acceptance criteria an agent can actually check, the vocabulary upgrade with
one-line definitions, the references to attach, guardrails, and what memory
should keep so nobody re-explains it next session.

This is a rules table, not a model. It covers the domains xQc actually
yelled about on stream, and it says so when a prompt falls outside them.
"""

from __future__ import annotations

# Rage and filler carry real signal. Threats are acceptance criteria wearing
# a costume; "don't worry about the tokens" is a budget nobody has set.
RAGE_SIGNALS = [
    (r"terminating everybody|fire everybody|everybody'?s going down|lose lose their job|about to be fired",
     "The threat is an acceptance test. It names the one thing that must be "
     "visible when you check, so the translator promotes it to a pass/fail "
     "criterion instead of passing the yelling along."),
    (r"don'?t worry about the tokens|i have the tokens|pinching pennies|hallucinate as much",
     "No budget has been set. Agents don't get more careful when the budget "
     "is infinite — they get more parallel, and parallel fuzzy work is how "
     "edits collide. The translator asks for a cap instead of assuming one."),
    (r"mega (hard|cook)|swarm (it|this|everything|all)|128 agents|cook hard|cooking more",
     "\"Mega cook\" means urgency, not scope. Speed comes from splitting "
     "non-overlapping work, so the translator converts the swarm order into "
     "a task list with file ownership."),
    (r"still yapping|not fixing|better be fixed|making me angry",
     "A fix was claimed and didn't hold. The translator demands a "
     "reproduction first and a verification step after, because a second "
     "guess at the same bug is what produced this prompt."),
    (r"if you know what i mean|you know what i mean",
     "The important part is the part that didn't get said. The translator "
     "spells out the implied constraint — and flags it as inferred, so you "
     "can correct it before an agent builds on it."),
    (r"i'?ll give you references when i got time|did not give (me|it) any reference",
     "References are being deferred, which xQc himself named as his biggest "
     "weakness: \"I'm making it go out in the wilderness and connect too "
     "many dots by itself.\" The checklist below is the fix."),
]

INTENTS = [
    {
        "id": "dodge-roll",
        "label": "Character movement — dodge roll",
        "triggers": [r"\broll\b", r"\bdodge\b", r"shift key", r"acted it out|video of what the"],
        "min_hits": 2,
        "heard": "You want a dodge roll, you can't describe the timing in words, "
                 "and you're sending a clip of yourself doing it instead.",
        "goal": "Add a directional dodge roll to the knight, bound to Shift, "
                "with the timing taken from the attached webcam clip.",
        "constraints": [
            "Roll in the direction the player is currently inputting, not the "
            "direction the character happens to be facing.",
            "Roughly 0.6s total: short startup, invulnerable middle, recovery "
            "you can cancel out of with an attack. Tune from the clip, then "
            "write the numbers down.",
            "Stamina cost per roll, so it can't be spammed into permanent safety.",
            "Root motion from the animation drives the distance; don't teleport "
            "the character and play a roll on top.",
            "Rolling into a wall slides along it instead of sticking or clipping through.",
        ],
        "acceptance": [
            "Pressing Shift mid-fight rolls immediately, in the input direction, "
            "every time — including right after an attack lands.",
            "An enemy swing that connects during the i-frames does no damage; "
            "the same swing during recovery does.",
            "Side-by-side with the reference clip, the roll's tuck, contact, and "
            "stand-up land on the same beats.",
            "The agent reports the frame numbers it chose. \"Feels good\" isn't a receipt.",
        ],
        "vocabulary": [
            ("i-frames (invulnerability frames)", "the frames during the roll where hits simply don't count; this is the whole reason a dodge roll feels fair."),
            ("cancel window", "the slice of recovery where another action can interrupt the animation, so the game never feels like it's ignoring you."),
            ("startup / active / recovery", "the three phases of any move; naming them turns \"make it snappier\" into a number someone can change."),
            ("root motion", "movement that comes from the animation itself rather than code sliding the character underneath it."),
            ("input buffering", "remembering a button press for a few frames so a slightly-early press still counts."),
            ("animation state machine", "the graph of what the character can do from where — idle to roll to attack — and what transitions are legal."),
        ],
        "references": [
            "The webcam clip you already shot. Keep it: it's the timing reference, "
            "and one five-second clip beat five hundred words of prompt prose.",
            "One clip of a roll you like from a shipped game, with the game named. "
            "\"Souls-like\" means six different rolls to six different agents.",
            "A screenshot of your knight at rest, so proportions and armor bulk "
            "don't get reinvented while the animation gets built.",
        ],
        "guardrails": [
            "One agent, one system. Movement code and combat code edited in "
            "parallel is how the roll ends up fighting the sword.",
            "Playtest loop: build, roll through one enemy swing, adjust one "
            "number, repeat. Don't batch ten tuning changes between tests.",
            "Commit before tuning. A roll that felt right at 2 a.m. should be "
            "recoverable at 3 a.m.",
        ],
        "memory": [
            ("decision", "Dodge roll is bound to Shift and rolls toward input direction, not facing."),
            ("reference", "The dodge roll timing reference is xQc's own webcam clip of himself rolling on the bedroom rug."),
            ("taste", "Movement gets judged by feel in a playtest, not by description; send a clip whenever words stall."),
            ("vocabulary", "i-frames, cancel window, startup/active/recovery, root motion, input buffering."),
        ],
        "keywords": ("roll", "dodge", "movement", "knight", "combat", "i-frames"),
    },
    {
        "id": "vehicle-asset",
        "label": "Vehicle asset — original muscle car",
        "triggers": [r"charger", r"buffalo", r"\bcar\b", r"garage"],
        "min_hits": 1,
        "heard": "\"A Dodge Charger, but not a Dodge Charger, more like a Buffalo\" "
                 "is a real brief hiding in a shrug: American muscle-car presence, "
                 "original enough that it isn't Dodge's car, and heavier and "
                 "bulkier than the reference — buffalo, not racehorse.",
        "goal": "Model one original hero muscle car with late-60s/early-70s "
                "American proportions pushed heavier: long hood, cabin set far "
                "back, fastback roofline, swollen rear haunches.",
        "constraints": [
            "Original design, not a rebadge. No Dodge badging, no Charger grille "
            "or taillight signature, no copied body creases. The silhouette can "
            "quote the era; the details can't quote the car. (Inferred from \"not "
            "a Dodge Charger if you know what I mean\" — correct it if it's wrong.)",
            "\"More like a buffalo\" as proportions: wider track, higher beltline, "
            "thicker C-pillar, more mass over the rear wheels than the reference.",
            "Game-ready topology with a stated triangle budget and LODs, because "
            "\"make a car\" without a budget returns either a film asset or a box.",
            "PBR materials — paint with clearcoat, worn chrome, rubber — and UVs "
            "laid out so damage and dirt can be painted later.",
            "Wheels, doors, and steering wheel as separate pivoted meshes if "
            "anyone will ever drive it or open it.",
        ],
        "acceptance": [
            "In silhouette, black on white, it reads \"muscle car\" in two seconds "
            "and doesn't read as any specific production car.",
            "Parked next to the character in the garage, the scale is right: roof "
            "around chest height, wheels not swallowing the body.",
            "The agent delivers turntable renders and the triangle count, not "
            "just a file and a promise.",
        ],
        "vocabulary": [
            ("silhouette", "the outline alone; if the read fails in pure black, no amount of chrome saves it."),
            ("trade dress", "the recognizable design language a company owns — grille shapes, light signatures — which is the legal line \"not a Charger\" was pointing at."),
            ("hero asset", "the one asset players stare at, so it earns the detail budget the background props don't."),
            ("topology / triangle budget", "how the mesh is built and how much geometry it's allowed; the number that keeps a pretty car from tanking the frame rate."),
            ("LOD (level of detail)", "cheaper versions of the model swapped in at distance."),
            ("PBR materials", "physically based rendering: paint, metal, and rubber described by how they actually bounce light, so the car survives any lighting change."),
            ("beltline / haunches / fastback", "the car-design words for the shoulder line, the muscle over the rear wheels, and the sloping roof — the exact knobs \"buffalo\" was asking someone to turn."),
        ],
        "references": [
            "A reference board, not one photo: three muscle cars you like, with "
            "the part you like circled on each. One photo tells an agent \"copy "
            "this\"; a board tells it \"design in this family.\"",
            "One buffalo photo, genuinely. You said the word for a reason, and "
            "the hump-to-shoulder mass is easier to show than to argue.",
            "A screenshot of the garage the car lives in, for scale and lighting.",
            "One \"not this\" image. Negative references stop more bad iterations "
            "than positive ones start good ones.",
        ],
        "guardrails": [
            "Blockout first, approval, then detail. Swarming detail onto a "
            "silhouette nobody approved is expensive sculpture.",
            "One agent owns the car. Ten agents on one mesh is ten cars in a trench coat.",
            "Check it in engine, in the garage's lighting, before calling it done.",
        ],
        "memory": [
            ("decision", "The hero car is an original muscle car: era proportions, no Dodge trade dress, mass pushed rearward (\"more like a buffalo\")."),
            ("taste", "References come as boards with circled details plus one \"not this\" image, never a single photo to copy."),
            ("vocabulary", "silhouette, trade dress, hero asset, triangle budget, LOD, PBR, beltline/haunches/fastback."),
        ],
        "keywords": ("car", "charger", "buffalo", "garage", "vehicle", "muscle"),
    },
    {
        "id": "aura-arena",
        "label": "Lighting and VFX — the arena entrance",
        "triggers": [r"\baura\b", r"\barena\b", r"test realm", r"global illumination"],
        "min_hits": 1,
        "heard": "\"If I don't see Aura when I enter that arena\" is a pass/fail "
                 "test with a deadline attached: the entrance moment has to land "
                 "in the first frame you see, not after you walk to the middle.",
        "goal": "Give the test arena an unmistakable entrance read: the knight "
                "silhouetted against a glowing, dust-filled space, with an aura "
                "effect on the character that's visible the instant the arena loads.",
        "constraints": [
            "The aura is on the character at spawn, at full strength, not faded "
            "in, not unlocked, not behind a debug key. First frame counts.",
            "Backlight the entrance so the knight reads as a rim-lit silhouette, "
            "then let global illumination carry the bounce into the room instead "
            "of faking it with a dozen point lights.",
            "Volumetric shafts through the arena openings plus drifting dust "
            "motes; \"aura\" is mostly light you can see the air in.",
            "Bloom threshold set so the aura and the shafts glow and the stone "
            "doesn't. Everything glowing is the same as nothing glowing.",
            "State the performance budget up front — target frame rate on your "
            "machine — because volumetrics will happily eat it.",
        ],
        "acceptance": [
            "Load the arena, touch nothing, screenshot frame one: aura visible, "
            "knight readable, entrance backlit. That screenshot is the deliverable.",
            "The same screenshot at gameplay camera distance still reads; aura "
            "that only works in a beauty shot doesn't count.",
            "Frame rate in the arena reported as a number, with the settings it was measured at.",
        ],
        "vocabulary": [
            ("global illumination (GI)", "light that bounces off surfaces onto other surfaces, the difference between a lit room and a real one. Lauren Tan named this one on stream."),
            ("volumetrics / god rays", "light shafts made visible by dust or fog in the air; most of what people call aura is this."),
            ("rim light", "a light behind the subject that draws a bright edge around the silhouette and separates it from the background."),
            ("bloom (and its threshold)", "the post-process glow, and the brightness line above which things glow; the threshold is the whole art."),
            ("post-process stack", "the ordered camera effects — bloom, vignette, color grade — applied after the scene renders."),
            ("color grading / LUT", "the final color treatment that makes a scene feel cold, holy, or rotten on purpose."),
            ("hero shot vs gameplay read", "how it looks in a posed screenshot versus at the distance and speed you actually play at."),
        ],
        "references": [
            "Three arena entrances you love, screenshotted at the moment of entry. "
            "\"Aura\" is a feeling; three frames turn it into a palette.",
            "One clip, ten seconds, of an aura effect moving. Still images can't "
            "say whether it pulses, rises, or trails, and that's most of the effect.",
            "Your current arena screenshot with \"this, but\" written on it, so "
            "the agent fixes your arena instead of designing its own.",
        ],
        "guardrails": [
            "Lighting pass before more geometry. New models under unfinished "
            "light get judged for the lighting's sins.",
            "One agent on lighting and post, one on the aura effect, and they "
            "don't touch each other's files.",
            "Screenshot gate on every iteration. Lighting claims without a "
            "frame attached are opinions.",
        ],
        "memory": [
            ("decision", "The arena entrance is judged on frame one: aura on the knight at spawn, rim-lit silhouette, no fade-in."),
            ("taste", "\"Aura\" means visible air — volumetrics, dust, backlight — with bloom reserved for the effect, not the stone."),
            ("vocabulary", "global illumination, volumetrics, rim light, bloom threshold, post-process stack, color grading."),
        ],
        "keywords": ("aura", "arena", "lighting", "knight", "bloom", "volumetric"),
    },
    {
        "id": "swarm-orchestration",
        "label": "Orchestration — the swarm order",
        "triggers": [r"swarm", r"128 agents", r"mega (hard|cook)", r"supervise|progress.*board|live update board"],
        "min_hits": 1,
        "heard": "You want speed and you want to stop paying for work you can't "
                 "see. Those are two different asks, and the second one — the "
                 "progress board you asked for on stream — is the one that saves "
                 "the money.",
        "goal": "Split the current build into independent tasks with named file "
                "ownership, run only the tasks that don't touch each other in "
                "parallel, and keep a live board showing what each agent is "
                "doing, what it has produced, and what it has spent.",
        "constraints": [
            "No two agents edit the same files at the same time. Conflicting "
            "edits, not slow agents, are what a hundred-agent swarm on a fuzzy "
            "prompt actually produces.",
            "Every task carries its own acceptance test before it starts, so "
            "\"done\" is checkable instead of vibes.",
            "A token cap per task and a cap for the session, stated in numbers. "
            "\"Don't worry about the tokens\" is how a session burns its "
            "whole budget before the game gets better.",
            "Sandbox honesty: a tight sandbox like Roblox forgives parallel "
            "chaos; Unreal Engine 5, with huge C++ codebases and binary assets, "
            "doesn't. Same guy, same week, same models — Rot Run reached a "
            "playable beta and the UE5 snowboarding build got its folder wiped.",
            "Work lands in reviewable chunks with screenshots or playtests "
            "attached, so you can fire a bad direction before it finishes.",
        ],
        "acceptance": [
            "The board answers, at a glance: who's working on what, what changed, "
            "what it cost, and what's blocked.",
            "You can stop any single agent without breaking the build for the rest.",
            "The build still launches after every merge, and the agent that broke "
            "it is identifiable from the board, not from archaeology.",
        ],
        "vocabulary": [
            ("task graph / dependencies", "which jobs must finish before others can start; the map that says what can honestly run in parallel."),
            ("file ownership", "one agent per file or system at a time, the cheapest collision insurance there is."),
            ("sandbox / guardrails", "the boundaries the engine enforces for you — types, tests, standardized blocks — which is why the boat matters more than how hard you row."),
            ("integration", "merging parallel work back into one build that runs; where swarms quietly go to die."),
            ("acceptance criteria", "the checkable definition of done, written before the work, not negotiated after it."),
            ("version control (Git)", "the save system for code you asked about on stream; it's what makes \"trash that branch\" a shrug instead of a wiped folder."),
        ],
        "references": [
            "The current build, running, with the three things you most want "
            "changed pointed at on screen. A swarm aimed at a screenshot beats "
            "a swarm aimed at a feeling.",
            "A one-page list of the game's systems — movement, combat, shops, "
            "art, audio — so ownership can be assigned by system instead of by guess.",
        ],
        "guardrails": [
            "Your own conclusion, thirty-five minutes into your edit: \"I can't "
            "just send it out to do 10,000 things.\" One or two focused agents "
            "per system, tested every few minutes.",
            "Never swarm: the core movement feel, the save format, binary assets, "
            "or anything nobody has written an acceptance test for.",
            "Trash a broken branch early. Sunk cost is the tax on not using Git.",
        ],
        "memory": [
            ("decision", "Parallel work splits by system with file ownership and a live progress board; no agent shares files with another."),
            ("decision", "Every task gets an acceptance test and a token cap before it starts."),
            ("fix", "The UE5 snowboarding build collapsed under an unplanned swarm and the folder was wiped; Roblox Rot Run survived because the sandbox forgave it."),
            ("vocabulary", "task graph, file ownership, guardrails, integration, acceptance criteria, version control."),
        ],
        "keywords": ("swarm", "agents", "board", "tokens", "parallel", "unreal", "roblox"),
    },
    {
        "id": "bugfix-notification",
        "label": "Bug fix — the notification that wouldn't die",
        "triggers": [r"notification", r"not fixing", r"better be fixed", r"\bbug\b|\bbroken\b"],
        "min_hits": 1,
        "heard": "Something was reported, an agent talked instead of fixing it, "
                 "and you're leaving the room with an ultimatum. The ultimatum "
                 "is the useful part: it sets a deadline and a single check.",
        "goal": "Fix the notification bug and only the notification bug, then "
                "prove the fix with a before/after capture.",
        "constraints": [
            "Reproduce it first, on camera or in a log, and write down the exact "
            "steps. A fix for a bug nobody reproduced is a guess with confidence.",
            "Name the root cause in one sentence before changing code. If the "
            "agent can't, it isn't ready to change code.",
            "Smallest possible change. No drive-by refactors, no \"while I was in "
            "there,\" no restyling the UI around the bug.",
            "Check the neighbors: whatever shares state with notifications gets "
            "exercised once, because fixes move bugs as often as they kill them.",
        ],
        "acceptance": [
            "The reproduction steps that failed before now pass, shown, not described.",
            "The report says what the cause was, what changed, and which files — "
            "short enough to read while you're still annoyed.",
            "Nothing else changed. The diff proves it.",
        ],
        "vocabulary": [
            ("reproduction steps", "the exact clicks that make the bug happen every time; the difference between debugging and guessing."),
            ("root cause", "why it broke, as opposed to where you saw it break."),
            ("regression", "a thing that used to work and doesn't anymore, usually a gift from the last fix."),
            ("diff", "the line-by-line record of what changed; small diffs are reviewable, huge ones are faith."),
            ("state", "what the program currently believes — most notification bugs are two parts of the program believing different things."),
        ],
        "references": [
            "A ten-second screen recording of the bug happening, cursor and all. "
            "Pointing at what feels off beats describing it three times.",
            "The console or log output from the moment it breaks, if there is any.",
        ],
        "guardrails": [
            "One agent. Bug fixes are serial work; a swarm on one notification "
            "produces five theories and no fix.",
            "No status essays mid-fix. The next message is the capture of it working, or the exact blocker.",
            "Commit the fix alone, so it can be reverted alone.",
        ],
        "memory": [
            ("fix", "Notification bug: reproduction first, root cause in one sentence, smallest diff, before/after capture as proof."),
            ("taste", "No status essays while a fix is open; the next message is proof or the exact blocker."),
            ("vocabulary", "reproduction steps, root cause, regression, diff, state."),
        ],
        "keywords": ("notification", "bug", "fix", "regression"),
    },
    {
        "id": "combat-audio",
        "label": "Combat audio — bonk, kablau, shpank",
        "triggers": [r"bonk|kablau|shpank", r"\baudio\b|\bsound\b", r"\bblock\b|\bkick\b"],
        "min_hits": 2,
        "heard": "You're not asking for a soundtrack. You're asking for impact "
                 "feedback — every combat verb should announce itself — and "
                 "you've already supplied the sound palette out loud.",
        "goal": "Wire combat events to distinct impact sounds: block, hit, and "
                "kick each get their own voice, with variation so the hundredth "
                "hit doesn't sound like a photocopier.",
        "constraints": [
            "One sound family per event — block is dull and wooden (bonk), hit is "
            "big and wet (kablau), kick is sharp and fast (shpank) — each with "
            "several variations and slight pitch randomization.",
            "Sounds trigger on the animation event, the exact frame contact "
            "happens, not when the button was pressed.",
            "Layer a transient click under each impact so it reads on stream "
            "compression and laptop speakers, not just good headphones.",
            "Duck music and ambience briefly under big hits instead of just "
            "making the hits louder.",
            "Cap simultaneous voices, so a brawl doesn't turn into clipping noise.",
        ],
        "acceptance": [
            "Eyes closed, you can tell block from hit from kick, every time.",
            "Twenty hits in a row don't sound identical and don't clip.",
            "A short capture with sound attached to the report. Audio claims "
            "without audio are the yapping problem again.",
        ],
        "vocabulary": [
            ("animation events / notifies", "markers on an animation that fire code — like a sound — on an exact frame."),
            ("transient", "the first few milliseconds of a sound, where \"impact\" actually lives."),
            ("variation and pitch randomization", "multiple takes plus small pitch shifts, the cure for machine-gun repetition."),
            ("ducking / sidechain", "automatically dipping other audio under an important sound so it cuts through without getting louder."),
            ("voice limiting", "capping how many copies of a sound can play at once before they turn to mush."),
            ("diegetic feedback", "information delivered inside the game's world — the bonk tells you the block worked before any UI does."),
        ],
        "references": [
            "Thirty seconds of combat audio you love, from any game, with the "
            "moments timestamped. \"Bonk\" is a great start and a terrible spec.",
            "Your own clip of the current combat, so the agent hears the timing "
            "it's scoring instead of imagining it.",
        ],
        "guardrails": [
            "Audio follows locked animation timing. Scoring a roll that's still "
            "being tuned means scoring it twice.",
            "Judge it in a capture with game audio only, mic muted, the way a viewer hears it.",
        ],
        "memory": [
            ("decision", "Combat audio palette: block = bonk (dull, wooden), hit = kablau (big, wet), kick = shpank (sharp, fast), fired on animation events."),
            ("vocabulary", "animation events, transient, pitch randomization, ducking, voice limiting."),
        ],
        "keywords": ("audio", "bonk", "kablau", "shpank", "combat", "movement", "roll", "arena"),
    },
    {
        "id": "water-fish",
        "label": "Simulation and feel — make the water watery",
        "triggers": [r"watery|water physics", r"\bfish\b|pellets|aquarium"],
        "min_hits": 1,
        "heard": "\"Make the water watery\" plus the pellet rules you gave in the "
                 "same breath: the tank has to look alive, and feeding has to be "
                 "a skill — money wasted on uneaten pellets is the whole game.",
        "goal": "Make the tank read as water and make feeding a timing game: "
                "pellets sink slowly, fish hunger is hidden and random, and a "
                "pellet that reaches the floor is money gone.",
        "constraints": [
            "Pellet sink speed slow enough to aim, fast enough to punish daydreaming; "
            "expose it as a tunable number, not a buried constant.",
            "Hunger is per-fish, randomized, and not shown directly — the player "
            "reads behavior (hovering, darting) instead of a meter. That's your "
            "design; the agent shouldn't UI it away.",
            "Water look from caustics on the tank floor, refraction at the surface, "
            "gentle particulate drift, and depth fog — in that order of payoff.",
            "Feeding costs money, floor pellets despawn, grown fish drop cash. "
            "The economy loop closes or the tank is a screensaver.",
        ],
        "acceptance": [
            "A screenshot that reads \"underwater\" with no fish in frame.",
            "A one-minute playtest where a careless feeder loses money and a "
            "careful one profits. If both profit, the timing isn't a game yet.",
            "The tunable numbers listed in the report, so the next session tunes "
            "instead of rediscovering.",
        ],
        "vocabulary": [
            ("caustics", "the dancing light patterns water throws on surfaces; the single fastest \"this is wet\" signal."),
            ("refraction", "light bending at the surface, why things underwater wobble at the edges."),
            ("depth fog / absorption", "color and clarity falling off with distance underwater, reds first."),
            ("tunable / exposed parameter", "a number pulled out where a designer can turn it without a programmer."),
            ("core loop", "feed, grow, cash, defend, repeat — the circle the whole game exists to spin."),
            ("sinks and sources", "where money leaves and enters the economy; pellets are the sink, fish are the source."),
        ],
        "references": [
            "The Insane Aquarium link you mentioned sending. The agent guessing "
            "at a 2001 PopCap game from vibes is the wilderness problem again.",
            "One tank photo or game screenshot for the water look, and one for "
            "the fish style — you said stylized realism and killed the clay; "
            "a picture keeps that ruling from drifting.",
        ],
        "guardrails": [
            "Round one only, the way you scoped it: a few fish, occasional "
            "predators, two prototypes to compare. Roguelike choices wait until "
            "feeding is fun.",
            "Water visuals and feeding logic are separate agents with separate files.",
        ],
        "memory": [
            ("decision", "Fish Bones: stylized realism (clay animation explicitly killed), hidden random hunger, slow-sinking pellets, floor pellets are lost money."),
            ("decision", "Scope is round one first — a few fish, occasional predators, two prototypes — before roguelike layers."),
            ("vocabulary", "caustics, refraction, depth fog, tunable, core loop, sinks and sources."),
        ],
        "keywords": ("water", "fish", "pellets", "tank", "aquarium", "fish bones"),
    },
    {
        "id": "physics-combat",
        "label": "Physics combat — heavy weapons, wobbling knights",
        "triggers": [r"weight values|ragdoll|wobble|jiggle", r"physics to make sense|directional swinging"],
        "min_hits": 1,
        "heard": "The sell of the game is physics: heavy weapons that drag the "
                 "body around, hits that cost you balance, and monsters that "
                 "actually fight back. You also said attacking has to feel "
                 "responsive and intentional, which is the hard half.",
        "goal": "Give weapons real mass that the character's body has to answer "
                "for — lean, wobble, balance loss on swings and hits — while "
                "keeping input responsive enough that it feels intentional, "
                "not drunk.",
        "constraints": [
            "Active ragdoll, not full ragdoll: physics pushes the body, animation "
            "fights to stay upright. Full ragdoll is comedy; active ragdoll is a game.",
            "Weapon mass and center of mass per weapon, so a sword and a maul "
            "genuinely handle differently.",
            "Distinct attack types — stab, overhead, smash, jumping — with "
            "directional swinging, each with its own startup/active/recovery.",
            "Hit reactions scaled by impact: flinch, stagger, knockdown. Blood "
            "on contact, because you asked twice.",
            "Enemies that fight back with readable windups. Physics comedy "
            "against mannequins gets old in ninety seconds.",
        ],
        "acceptance": [
            "The same swing with a light and a heavy weapon visibly differs in "
            "lean, recovery, and knockback.",
            "You can still hit what you aimed at. If intentional play is "
            "impossible, the physics is winning and the player isn't.",
            "A capture of one full exchange — swing, hit, stagger, recovery — "
            "attached to the report.",
        ],
        "vocabulary": [
            ("active ragdoll", "physics and animation wrestling over the same body, which is where wobble-with-intent comes from."),
            ("center of mass", "where a weapon's weight lives; move it toward the head and the swing drags the wielder."),
            ("procedural animation", "motion computed from forces at runtime instead of keyframed by hand."),
            ("hit reaction / stagger thresholds", "how much impact it takes to flinch, stagger, or fall, tuned as numbers."),
            ("game feel / juice", "the layer of response — hitstop, shake, sound, blood — that makes contact feel like contact."),
            ("hitstop", "freezing the game for a few frames on impact; tiny, cheap, and most of why hits feel heavy."),
        ],
        "references": [
            "A clip of the physics combat you want to feel like, named game and "
            "all. You said it yourself this session: you gave no reference for "
            "the movement, and it showed.",
            "One clip that's too far — pure ragdoll comedy — so \"intentional\" "
            "has a boundary, not just a hope.",
        ],
        "guardrails": [
            "Core mechanics only until one exchange is fun, which is the "
            "conclusion you reached on stream. Models and realism wait.",
            "One agent owns character physics. Parallel physics edits don't merge, they haunt.",
        ],
        "memory": [
            ("decision", "Combat is active ragdoll: heavy weapons drag the body, but input stays responsive and intentional."),
            ("taste", "Physics is the sell of the game; graphics realism comes after one exchange is fun."),
            ("vocabulary", "active ragdoll, center of mass, procedural animation, stagger thresholds, hitstop."),
        ],
        "keywords": ("physics", "ragdoll", "weapons", "wobble", "knight", "combat"),
    },
]

# The honest fallback. A rules table that pretends to understand everything
# would be the exact kind of fake this demo exists to not be.
GENERAL = {
    "id": "general",
    "label": "Unmatched — structured, not invented",
    "heard": "This one falls outside the domains the demo's dictionary covers, "
             "so the translator won't pretend otherwise. It structures what you "
             "said, names what's missing, and leaves the inventing to nobody.",
    "constraints": [
        "State the goal in one sentence before any agent starts; if the agent "
        "can't repeat it back, it isn't ready.",
        "Name what's out of scope. Unbounded asks are how swarms spend a "
        "session building the wrong game beautifully.",
        "Set a token cap and a check-in point in numbers.",
    ],
    "acceptance": [
        "You can see or play the result, and the report shows it instead of describing it.",
        "The agent lists the decisions it made on its own, so you can overrule them cheaply.",
    ],
    "vocabulary": [
        ("scope", "the boundary of the ask; most blown budgets are scope that nobody drew."),
        ("acceptance criteria", "the checkable definition of done, written before the work."),
        ("blockout / prototype", "the cheap ugly version that proves the idea before anyone spends on the pretty one."),
        ("iteration", "one build-test-adjust loop; short loops beat big plans, which was your edge from minute one."),
    ],
    "references": [
        "One image or ten-second clip of the closest thing to what you want, "
        "plus one \"not this.\" References are paramount — your words, and "
        "they're right.",
        "A screenshot of the current build with the spot you mean pointed at.",
    ],
    "guardrails": [
        "One or two focused agents until the ask has an acceptance test.",
        "Commit before and after, so a bad direction costs a branch, not a folder.",
    ],
    "memory": [],
    "keywords": (),
}

# Projects the demo recognises by name, so memory lands in the right game.
PROJECTS = [
    (r"fish bones|insane aquarium|\bfish\b|pellets|aquarium", "Fish Bones"),
    (r"last drive|garage|charger|buffalo|post-apocalyptic", "The Last Drive"),
    (r"rot run|roblox", "Rot Run"),
    (r"snowboard", "UE5 snowboarding build"),
    (r"knight|arena|\broll\b|sword|combat|monsters", "the knight game"),
]

# --- caller-supplied glossary + gate inputs for native/universal_llm.py ----
# The checks module's translate_intent(raw, glossary) and vocabulary_upgrade(domain,
# terms) are deliberately content-free: "Terms are supplied/verified by
# caller; none invented here." This is the caller supplying them.
GLOSSARY = {
    "mega cook": "execute at full intensity, one system at a time",
    "mega hard": "at full intensity, within a stated cap",
    "swarm everything very hard": "parallelize the independent tasks, with file ownership",
    "swarm it": "split the independent tasks across agents",
    "swarm": "parallelize independent work",
    "Aura": "volumetric backlight, rim-lit silhouette, bloom on the effect",
    "watery": "caustics, refraction, depth fog, particulate drift",
    "bonk": "dull wooden block impact, transient-led",
    "kablau": "big wet hit impact with ducking",
    "shpank": "sharp fast kick impact",
    "gulp": "feeding event sound on the animation notify",
    "buffalo": "mass pushed rearward: wider track, higher beltline, swollen haunches",
    "still yapping": "reporting status instead of producing a fix",
    "roll": "directional dodge roll with i-frames and a cancel window",
    "cook": "build and playtest in a tight loop",
}

# Per-intent inputs for the checks. task_kind drives reference_first;
# guardrails/sprawl drive boat_score; agents drives swarm_guard, which
# refuses outright when no cap is stated — which is most of xQc's stream.
GATE_INPUTS = {
    "dodge-roll": dict(task_kind="motion", agents=1,
                       guardrails=["one system, one owner", "playtest loop", "commit before tuning"],
                       sprawl=[]),
    "vehicle-asset": dict(task_kind="visual", agents=1,
                          guardrails=["blockout approval", "triangle budget", "in-engine check"],
                          sprawl=["binary asset"] ),
    "aura-arena": dict(task_kind="visual", agents=2,
                       guardrails=["screenshot gate", "separate files for lighting and VFX"],
                       sprawl=["UE5 lighting rebuild"]),
    "swarm-orchestration": dict(task_kind="orchestration", agents=128,
                                guardrails=[],
                                sprawl=["huge C++ codebase", "blueprints", "binary assets"]),
    "bugfix-notification": dict(task_kind="bugfix", agents=1,
                                guardrails=["reproduction first", "smallest diff", "commit alone"],
                                sprawl=[]),
    "combat-audio": dict(task_kind="game_feel", agents=1,
                         guardrails=["locked animation timing first", "capture with sound"],
                         sprawl=[]),
    "water-fish": dict(task_kind="game_feel", agents=2,
                       guardrails=["round one scope", "tunables exposed"],
                       sprawl=["UE5", "roguelike layer before feeding is fun"]),
    "physics-combat": dict(task_kind="motion", agents=1,
                           guardrails=["one owner for character physics", "core mechanics only"],
                           sprawl=["realism pass before fun"]),
    "general": dict(task_kind="general", agents=1, guardrails=[], sprawl=[]),
}
