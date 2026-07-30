"""
secretary/evaluator.py — SecretaryEvaluator class
==================================================
Purpose:
    This module is for club secretaries and recruiters. Given a position
    description (e.g. "We need a Web Developer for our Tech Club who knows
    React and REST APIs"), the SecretaryEvaluator can evaluate any number of
    student candidates by scraping their GitHub profile and portfolio URL,
    then scoring them against that position description.

    The score and recommendation help a secretary quickly triage a large pool
    of applicants without reading every GitHub profile manually.

Thresholds (configurable):
    RECRUIT  — score >= 70  (strong match, recommend for interview)
    REVIEW   — score 40–69  (partial match, worth a closer look)
    IGNORE   — score < 40   (poor match, likely not the right fit)
"""

import warnings
from typing import Optional

from aimsapccoe.core.scraper import scrape_github_repos, scrape_profile
from aimsapccoe.core.scoring import calculate_score


# Default recommendation thresholds
DEFAULT_RECRUIT_THRESHOLD = 70   # score >= this → RECRUIT
DEFAULT_REVIEW_THRESHOLD = 40    # score >= this → REVIEW (else IGNORE)


class SecretaryEvaluator:
    """
    Evaluate student applicants against a club position description.

    Purpose:
        A secretary creates one instance of this class per recruitment round,
        passing the position description once. They can then call
        `evaluate_student()` for each applicant — the position description
        is reused each time without needing to be passed again.

    Args:
        position_description (str): A text description of the role being
            recruited for. The richer and more specific this is, the more
            accurate the Level 3 keyword matching will be.
        recruit_threshold (int): Minimum score to recommend "RECRUIT". Default: 70.
        review_threshold (int): Minimum score for "REVIEW" (below recruit).
            Scores below this get "IGNORE". Default: 40.
        language_override (str | None): Force a language for scoring. Default: None.

    Example:
        evaluator = SecretaryEvaluator(
            position_description="We need a passionate web developer who knows "
                                  "React, Python, and REST APIs for our Tech Club."
        )
        result = evaluator.evaluate_student(
            github_url="https://github.com/alice",
            portfolio_url="https://alice.dev"
        )
        # result = {"score": 74, "breakdown": {...}, "recommendation": "RECRUIT", ...}
    """

    def __init__(
        self,
        position_description: str,
        recruit_threshold: int = DEFAULT_RECRUIT_THRESHOLD,
        review_threshold: int = DEFAULT_REVIEW_THRESHOLD,
        language_override: Optional[str] = None,
    ):
        """
        Initialise the evaluator with a position description and thresholds.

        Args:
            position_description (str): The role/position being recruited for.
            recruit_threshold (int): Score >= this → "RECRUIT". Default: 70.
            review_threshold (int): Score >= this → "REVIEW". Default: 40.
            language_override (str | None): Language code override. Default: None.
        """
        if not position_description or not position_description.strip():
            raise ValueError(
                "position_description cannot be empty. "
                "Provide a description of the role you are recruiting for."
            )

        self.position_description = position_description.strip()
        self.recruit_threshold = recruit_threshold
        self.review_threshold = review_threshold
        self.language_override = language_override

    def evaluate_student(
        self,
        github_url: str,
        portfolio_url: str = "",
    ) -> dict:
        """
        Evaluate a single student applicant and return a scored result.

        Process:
            1. Scrape the student's GitHub profile + top repos (via morphscrapper).
            2. Scrape the student's portfolio website (if provided).
            3. Concatenate all scraped text into one candidate text block.
            4. Run the 5-level scoring engine against the position description.
            5. Map the total score to a RECRUIT / REVIEW / IGNORE recommendation.

        Args:
            github_url (str): The student's GitHub profile URL.
                              (e.g. "https://github.com/alice")
            portfolio_url (str): Optional portfolio/personal site URL.
                                 Pass "" or None to skip. Default: "".

        Returns:
            dict: {
                "score": int,                  # 0–100 total score
                "recommendation": str,         # "RECRUIT", "REVIEW", or "IGNORE"
                "breakdown": {                 # level-by-level detail
                    "level1": {...},
                    ...
                    "level5": {...}
                },
                "warnings": list[str],         # any scraping warnings
                "candidate_text_length": int,  # chars of scraped text (for debug)
            }

        Why concatenate GitHub + portfolio?
            GitHub often has code-focused text (commit messages, README files)
            while a portfolio site has prose about projects and skills. Together
            they give a much fuller picture of the candidate than either alone.
        """
        warnings_collected = []
        text_parts = []

        # ── Step 1: Scrape GitHub profile + repos ─────────────────────────────
        github_result = scrape_github_repos(github_url)
        if github_result["success"]:
            text_parts.append(github_result["text"])
        else:
            w = github_result.get("warning") or f"Could not scrape GitHub URL: {github_url}"
            warnings_collected.append(w)

        if github_result.get("warning"):
            warnings_collected.append(github_result["warning"])

        # ── Step 2: Scrape portfolio URL (optional) ────────────────────────────
        if portfolio_url and portfolio_url.strip():
            portfolio_result = scrape_profile(portfolio_url.strip())
            if portfolio_result["success"]:
                text_parts.append(portfolio_result["text"])
            else:
                w = portfolio_result.get("warning") or f"Could not scrape portfolio: {portfolio_url}"
                warnings_collected.append(w)

        # ── Step 3: Combine all scraped text ───────────────────────────────────
        candidate_text = "\n\n".join(part for part in text_parts if part).strip()

        # If we got no text at all, return a partial score with clear warnings
        if not candidate_text:
            return {
                "score": 0,
                "recommendation": "IGNORE",
                "breakdown": {},
                "warnings": warnings_collected or ["No text could be scraped from either URL."],
                "candidate_text_length": 0,
            }

        # ── Step 4: Score the candidate ────────────────────────────────────────
        score_result = calculate_score(
            candidate_text=candidate_text,
            reference_text=self.position_description,
            language_override=self.language_override,
        )

        total = score_result["total"]

        # ── Step 5: Map score to recommendation ───────────────────────────────
        recommendation = self._recommend(total)

        return {
            "score": total,
            "recommendation": recommendation,
            "breakdown": score_result["breakdown"],
            "warnings": warnings_collected,
            "candidate_text_length": len(candidate_text),
        }

    def _recommend(self, score: int) -> str:
        """
        Map a numeric score to a recruitment recommendation label.

        Args:
            score (int): Total score 0–100.

        Returns:
            str: "RECRUIT", "REVIEW", or "IGNORE"
        """
        if score >= self.recruit_threshold:
            return "RECRUIT"
        elif score >= self.review_threshold:
            return "REVIEW"
        else:
            return "IGNORE"

    def __repr__(self) -> str:
        """Human-readable representation for debugging."""
        snippet = self.position_description[:60]
        return (
            f"SecretaryEvaluator("
            f"position='{snippet}...', "
            f"recruit>={self.recruit_threshold}, "
            f"review>={self.review_threshold})"
        )
