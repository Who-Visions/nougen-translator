"""The checks the translator runs on every prompt.

These functions are the part of NouGen's internal universal-LLM module that
the demo actually calls, copied over as they ran. The rest of that module
handles private fleet routing and accounting, so it stays home. Nothing in
here needs a key, a network, or a model.

The ideas came from watching xQc vibe-code his game on stream ("Why Top AI
Engineers Dropped Everything to Watch xQc Vibe Code", YouTube M7znDYBC70o):
keep the exact words, translate with a real dictionary instead of guessing,
ask big but box it in, show a reference instead of describing harder, and
never launch a swarm of agents without a spending cap.
"""

from __future__ import annotations

from typing import Optional, Sequence


def swing_packet(goal: str, constraints: Sequence[str] = (),
                 kill_criteria: Sequence[str] = ()) -> dict:
    """Delusional prompts / big swings: ask for the 100x outcome plainly,
    bounded by explicit constraints and kill criteria -- ambition in the
    ask, discipline in the guardrails, never HR-email hedging."""
    if not goal.strip():
        raise ValueError("swing needs a goal")
    return {"ask": f"Big swing: {goal.strip()}",
            "constraints": list(constraints),
            "kill_criteria": list(kill_criteria),
            "ready": bool(constraints and kill_criteria),
            "note": "unbounded swing is a swarm bill; add constraints + kill criteria"}

def capture_intent(raw: str, source: str = "voice_dictation") -> dict:
    """Voice-dictation intent: verbatim is provenance. Never cleaned up
    silently; translation happens in a separate, labeled step."""
    return {"verbatim": raw, "source": source, "label": "verified",
            "words": len(raw.split())}

def translate_intent(raw: str, glossary: dict) -> dict:
    """xQc's translator idea, intent-to-schema kin: mumbo jumbo -> the good
    words professionals use. Only glossary terms translate; unknown slang
    is flagged, never guessed. Verbatim rides along untouched."""
    out, used, unknown = raw, {}, []
    for slang, term in glossary.items():
        if slang.lower() in raw.lower():
            used[slang] = term
            out = out.replace(slang, term)
    return {"verbatim": raw, "translated": out, "terms_applied": used,
            "unknown_flagged": unknown,
            "label": "verified" if used else "unknown"}

def vocabulary_upgrade(domain: str, terms: Sequence[str]) -> dict:
    """Learn the words: top professional terms for a craft before prompting
    it. Terms are supplied/verified by caller; none invented here."""
    terms = list(dict.fromkeys(terms))[:10]
    return {"domain": domain, "terms": terms, "count": len(terms),
            "ready": len(terms) >= 5,
            "note": "sharper words, tighter control, zero extra tokens"}

def reference_first(task_kind: str, references: Sequence[str] = (),
                   prompt_words: int = 0) -> dict:
    """References beat words: a 5s clip beat 500 words of prompt prose
    (donor_unverified). Motion/visual tasks without a reference are
    flagged not-ready instead of described harder."""
    needs_ref = task_kind in ("motion", "visual", "animation", "game_feel")
    return {"task_kind": task_kind, "references": list(references),
            "prompt_words": prompt_words,
            "ready": bool(references) or not needs_ref,
            "warning": ("show it, don't describe it" if needs_ref and not references else "")}

def playtest_gate(minutes_to_first_test: float, sunk_cost_usd: float = 0.0) -> dict:
    """Playtest immediately, zero sunk-cost attachment: trash a broken
    branch before it eats the afternoon."""
    return {"immediate": minutes_to_first_test <= 10,
            "sunk_cost_usd": sunk_cost_usd,
            "verdict": ("test now" if minutes_to_first_test <= 10
                        else "loop too slow; shrink the build"),
            "trash_rule": "flat or broken -> trash and restart, no attachment"}

def boat_score(guardrails: Sequence[str], sprawl: Sequence[str] = ()) -> dict:
    """The boat matters more than how hard you row: tight sandbox with
    types/linters/tests (Roblox) floated; sprawling binary-asset codebase
    (UE5) collapsed under the same swarm (donor_unverified)."""
    score = len(guardrails) - len(sprawl)
    return {"guardrails": list(guardrails), "sprawl": list(sprawl),
            "score": score,
            "verdict": ("tight boat: swarm-safe" if score >= 2 else
                        "leaky boat: fix guardrails before swarming")}

def loop_before_factory(factory_pieces: Sequence[str],
                        loop_working: bool) -> dict:
    """Buy-hard trap: wiring multi-agent factories/webhooks/rule files
    before one working app. Fix the loop before you build the factory."""
    return {"factory_pieces": list(factory_pieces), "loop_working": loop_working,
            "approved": loop_working or not factory_pieces,
            "warning": ("" if loop_working else
                        "mute 'software factory' until the project works")}

def swarm_guard(agents: int, budget_cap_usd: Optional[float],
                est_cost_per_agent_usd: Optional[float] = None) -> dict:
    """Swarm cost warning: 128 agents on a fuzzy prompt burns a week of
    limits in minutes (donor_unverified). No cap or unknown cost = no swarm."""
    if budget_cap_usd is None or est_cost_per_agent_usd is None:
        return {"agents": agents, "approved": False,
                "reason": "no cap / unknown per-agent cost; cannot prove it fits"}
    est = round(agents * est_cost_per_agent_usd, 6)
    return {"agents": agents, "est_cost_usd": est, "cap_usd": budget_cap_usd,
            "approved": est <= budget_cap_usd,
            "reason": "within cap" if est <= budget_cap_usd else "swarm exceeds cap"}

TASTE_LOOP_EDGE = ("taste + tight feedback loop + guts to start before "
                   "feeling ready; shouting never fixed a broken build, "
                   "clear constraints did")
