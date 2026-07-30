"""
core/scoring.py — Top-level scoring function for aimsapccoe
============================================================
Purpose:
    Provides the single public function `calculate_score()` that acts as the
    entry point for the entire NLP scoring pipeline. It wires together the
    TokenizerEngine and returns a clean, standardised result dict.

    Both the secretary and student evaluators call this function — they never
    use TokenizerEngine directly. This keeps the interface simple and makes
    it easy to swap the scoring engine in the future.
"""

from typing import Optional

from aimsapccoe.core.tokenizer import TokenizerEngine


def calculate_score(
    candidate_text: str,
    reference_text: str,
    language_override: Optional[str] = None,
) -> dict:
    """
    Score a candidate against a reference description.

    Purpose:
        Run the full 5-level NLP pipeline and return a structured result
        suitable for use in the secretary/student evaluators and the web UI.

    Args:
        candidate_text (str): Combined text scraped from the candidate's GitHub
            profile, repositories, and/or portfolio website.
        reference_text (str): The reference text to compare against. For the
            secretary module this is a position description; for the student
            module this is the club's scraped website text.
        language_override (str | None): Optional ISO language code (e.g. "en")
            to skip auto-detection. Pass None (default) to auto-detect.

    Returns:
        dict: {
            "total": int,       # Final score 0–100
            "breakdown": {      # Per-level detail for UI display
                "level1": { "score": int, "max": 10, "label": str, ... },
                "level2": { "score": int, "max": 20, ... },
                "level3": { "score": int, "max": 30, ... },
                "level4": { "score": int, "max": 15, ... },
                "level5": { "score": int, "max": 25, ... },
            }
        }

    Example:
        result = calculate_score(
            candidate_text="Alice built a React dashboard for her college club...",
            reference_text="We are looking for a front-end developer who knows React..."
        )
        print(result["total"])          # e.g. 68
        print(result["breakdown"]["level3"]["similarity"])  # e.g. 0.423
    """
    engine = TokenizerEngine(language_override=language_override)
    return engine.score(
        candidate_text=candidate_text,
        reference_text=reference_text,
    )
