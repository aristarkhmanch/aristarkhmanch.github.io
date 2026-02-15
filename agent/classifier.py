"""
Two-stage intent classifier per Spec v1.4.

Stage 1 (Post-level, fast):
  - domain: support_bot / agentic_workflow / llm_ops / compliance
  - intent: asking_for_help / sharing_experience / news / rant / showcase
  - production_likelihood: low / med / high

Stage 2 (Context confirmation — Strict Dev Filter):
  - Scans for Builder Signals to filter out theoretical AI discussions.

Scoring rubric (0–10):
  +3  Author is building/running AI agent in prod (technical details present)
  +3  Discussion of risk/safety WITH builder signals
  +2  Explicit solution request ("how to monitor…", "best practice for logging")
  -5  Theoretical discussion (AGI, regulation, future) without technical details
"""

import re
import logging
from config import BUILDER_SIGNALS, STOP_TOPICS

logger = logging.getLogger(__name__)


# ── Stage 1: fast post-level classification ───────────────────

DOMAIN_KEYWORDS = {
    "support_bot": ["support bot", "customer service bot", "chatbot", "conversational ai", "helpdesk"],
    "agentic_workflow": ["agent", "agentic", "tool use", "function calling", "multi-agent",
                         "autonomous", "chain of thought", "react agent"],
    "llm_ops": ["llmops", "mlops", "model serving", "prompt management", "evaluation",
                "fine-tuning", "rag", "retrieval", "embedding"],
    "compliance": ["compliance", "audit", "regulation", "gdpr", "hipaa", "sox",
                   "risk management", "governance"],
}

INTENT_PATTERNS = {
    "asking_for_help": [r"how (do|can|should) (i|we)", r"best (practice|way|approach)",
                        r"anyone (know|tried|used)", r"looking for", r"recommend",
                        r"help (me|us)", r"struggling with", r"\?$"],
    "sharing_experience": [r"i (built|made|created|deployed|shipped)", r"sharing (my|our)",
                           r"lessons learned", r"case study", r"post-?mortem"],
    "news": [r"announced", r"released", r"launched", r"new (version|release|feature)",
             r"just (dropped|shipped)"],
    "rant": [r"frustrated", r"terrible", r"broken", r"rant", r"disappointed", r"waste of"],
    "showcase": [r"show(case)?.*hn", r"show.*reddit", r"i made this", r"check out",
                 r"demo", r"open.?source"],
}


def _match_any(text: str, patterns: list[str]) -> bool:
    text_lower = text.lower()
    for p in patterns:
        if re.search(p, text_lower):
            return True
    return False


def classify_stage1(title: str, selftext_head: str) -> dict:
    """
    Quick classification from title + first ~500 chars of body.
    Returns {domain, intent, production_likelihood}.
    """
    combined = f"{title} {selftext_head[:500]}".lower()

    # Domain
    domain = "unknown"
    for d, kw_list in DOMAIN_KEYWORDS.items():
        if any(kw in combined for kw in kw_list):
            domain = d
            break

    # Intent
    intent = "unknown"
    for i, patterns in INTENT_PATTERNS.items():
        if _match_any(combined, patterns):
            intent = i
            break

    # Production likelihood heuristic
    prod_keywords = ["production", "prod", "deployed", "live", "users",
                     "customers", "traffic", "scale", "incident"]
    hits = sum(1 for kw in prod_keywords if kw in combined)
    if hits >= 3:
        prod = "high"
    elif hits >= 1:
        prod = "med"
    else:
        prod = "low"

    return {"domain": domain, "intent": intent, "production_likelihood": prod}


# ── Stage 2: Strict Dev Filter & scoring ──────────────────────

def _has_builder_signals(text: str) -> bool:
    text_lower = text.lower()
    return any(sig in text_lower for sig in BUILDER_SIGNALS)


def _has_stop_topics(text: str) -> bool:
    text_lower = text.lower()
    return any(topic in text_lower for topic in STOP_TOPICS)


def _is_theoretical(text: str) -> bool:
    """Detect AGI / regulation / philosophical discussions without tech details."""
    theoretical_markers = [
        "agi", "artificial general intelligence", "singularity",
        "existential risk", "regulation", "regulatory", "legislation",
        "future of ai", "ai consciousness", "sentient", "will ai replace",
    ]
    text_lower = text.lower()
    return any(m in text_lower for m in theoretical_markers)


def score_post(title: str, selftext: str, comments_text: str = "") -> dict:
    """
    Full two-stage scoring.  Returns:
      {stage1: {...}, score_stage1, score_stage2, final_score, skip_reason}
    """
    full_text = f"{title} {selftext} {comments_text}"

    # Stop words check
    if _has_stop_topics(full_text):
        return {
            "stage1": {},
            "score_stage1": 0,
            "score_stage2": 0,
            "final_score": 0,
            "skip_reason": "stop_topic_detected",
        }

    # Stage 1
    stage1 = classify_stage1(title, selftext)
    s1_score = 0
    if stage1["production_likelihood"] == "high":
        s1_score += 3
    elif stage1["production_likelihood"] == "med":
        s1_score += 1
    if stage1["intent"] == "asking_for_help":
        s1_score += 2
    elif stage1["intent"] == "sharing_experience":
        s1_score += 1

    # Stage 2
    has_builders = _has_builder_signals(full_text)
    is_theory = _is_theoretical(full_text)
    is_risk_safety = any(w in full_text.lower() for w in ["risk", "safety", "hallucin"])

    s2_score = 0
    skip_reason = None

    # +3 — Author is building/running AI agent in prod
    if has_builders and stage1["production_likelihood"] in ("med", "high"):
        s2_score += 3

    # +3 — Risk/safety WITH builder signals
    if is_risk_safety and has_builders:
        s2_score += 3
    elif is_risk_safety and not has_builders:
        # Risk/Safety without builder signals → score zeroed
        s2_score = 0
        s1_score = 0
        skip_reason = "risk_safety_without_builder_signals"

    # +2 — Explicit solution request
    if stage1["intent"] == "asking_for_help":
        s2_score += 2

    # -5 penalty — theoretical without tech
    if is_theory and not has_builders:
        s2_score -= 5
        if not skip_reason:
            skip_reason = "theoretical_without_tech"

    final = max(s1_score + s2_score, 0)

    if final < 6 and not skip_reason:
        skip_reason = f"score_below_threshold ({final})"

    return {
        "stage1": stage1,
        "score_stage1": s1_score,
        "score_stage2": s2_score,
        "final_score": final,
        "skip_reason": skip_reason if final < 6 else None,
    }
