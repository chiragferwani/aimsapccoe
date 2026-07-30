"""
student/evaluator.py — StudentEvaluator class
=============================================
Purpose:
    This module is for students who want to know: "Am I a good fit for
    this club?" Given a club's website URL, the StudentEvaluator scrapes
    the club's content ONCE on initialisation and caches it. Then, for each
    call to `evaluate_fit()`, the student provides their own GitHub and
    portfolio URLs to get a fit score against that cached club description.

    Scraping the club site once and caching it is important: if a student
    wants to evaluate multiple profiles (e.g. a workshop on "check your fit"),
    we don't keep hitting the same club website repeatedly.

Thresholds (configurable):
    APPLY — score >= 55  (good fit, the student should apply)
    SKIP  — score < 55   (poor fit, may want to look at other clubs)
"""

import warnings
from typing import Optional

from aimsapccoe.core.scraper import scrape_github_repos, scrape_profile
from aimsapccoe.core.scoring import calculate_score


# Default recommendation threshold
DEFAULT_APPLY_THRESHOLD = 55   # score >= this → "APPLY"


class StudentEvaluator:
    """
    Evaluate a student's fit for a specific club.

    Purpose:
        A student creates one StudentEvaluator per club they're interested in.
        The club's website is scraped once and cached at __init__ time. Then
        the student can call `evaluate_fit()` with their own GitHub and portfolio
        URLs to get a personalised fit score.

    Args:
        club_website_url (str): The URL of the club's website or social page.
            The more content-rich this page, the better the matching.
        apply_threshold (int): Minimum score to recommend "APPLY". Default: 55.
        language_override (str | None): Force a language code for scoring. Default: None.

    Raises:
        ValueError: If club_website_url is empty.
        RuntimeError: If the club website cannot be scraped at all (so the
            student knows immediately rather than getting a silent bad result).

    Example:
        evaluator = StudentEvaluator(
            club_website_url="https://techclub.example.com"
        )
        result = evaluator.evaluate_fit(
            github_url="https://github.com/bob",
            portfolio_url="https://bob.dev"
        )
        # result = {"score": 62, "breakdown": {...}, "recommendation": "APPLY", ...}
    """

    def __init__(
        self,
        club_website_url: str,
        apply_threshold: int = DEFAULT_APPLY_THRESHOLD,
        language_override: Optional[str] = None,
    ):
        """
        Initialise the evaluator by scraping and caching the club's website.

        We scrape the club site ONCE here so that multiple evaluate_fit() calls
        don't repeat the network request. The cached text is stored in
        self.club_description.

        Args:
            club_website_url (str): URL of the club's public website.
            apply_threshold (int): Score >= this → "APPLY". Default: 55.
            language_override (str | None): Language override for scoring.

        Raises:
            ValueError: If club_website_url is empty or blank.
            RuntimeError: If the club website cannot be scraped at all.
        """
        if not club_website_url or not club_website_url.strip():
            raise ValueError(
                "club_website_url cannot be empty. "
                "Provide the URL of the club's public website."
            )

        self.club_website_url = club_website_url.strip()
        self.apply_threshold = apply_threshold
        self.language_override = language_override

        # ── Scrape and cache the club description ──────────────────────────────
        # This is the "reference text" that all student evaluations will be
        # compared against. We do it here so evaluate_fit() is fast.
        club_result = scrape_profile(self.club_website_url)

        if not club_result["success"]:
            warning = club_result.get("warning", "Unknown scraping error.")
            raise RuntimeError(
                f"Could not scrape the club website at '{self.club_website_url}'. "
                f"Reason: {warning}\n"
                f"Please check the URL is public and try again."
            )

        self.club_description = club_result["text"]
        self.club_scrape_warning = club_result.get("warning")

        if not self.club_description.strip():
            warnings.warn(
                f"The club website at '{self.club_website_url}' was reachable but "
                "returned very little text. Match scores may be unreliable."
            )

    def evaluate_fit(
        self,
        github_url: str,
        portfolio_url: str = "",
    ) -> dict:
        """
        Score how well this student fits the club.

        Process:
            1. Scrape the student's GitHub profile + top repos.
            2. Scrape the student's portfolio (if provided).
            3. Combine all text into one candidate_text block.
            4. Score candidate_text against the cached club_description.
            5. Map score to APPLY / SKIP recommendation.

        Args:
            github_url (str): The student's GitHub profile URL.
            portfolio_url (str): Optional portfolio/personal website URL. Default: "".

        Returns:
            dict: {
                "score": int,                   # 0–100 total fit score
                "recommendation": str,          # "APPLY" or "SKIP"
                "breakdown": {                  # per-level scoring detail
                    "level1": {...},
                    ...
                    "level5": {...}
                },
                "warnings": list[str],          # any scraping warnings
                "candidate_text_length": int,   # for debugging
                "club_url": str,                # the club URL used
            }

        Why "APPLY" vs "SKIP" (not three labels like the secretary)?
            The student experience is simpler: you either feel encouraged to apply
            or you look for a different club. A three-tier label ("REVIEW") makes
            less sense for a self-assessment tool.
        """
        warnings_collected = []

        # Include any warning from the club's initial scrape
        if self.club_scrape_warning:
            warnings_collected.append(f"[Club site] {self.club_scrape_warning}")

        text_parts = []

        # ── Step 1: Scrape student's GitHub profile + repos ───────────────────
        github_result = scrape_github_repos(github_url)
        if github_result["success"]:
            text_parts.append(github_result["text"])
        else:
            w = github_result.get("warning") or f"Could not scrape GitHub: {github_url}"
            warnings_collected.append(w)

        if github_result.get("warning"):
            warnings_collected.append(github_result["warning"])

        # ── Step 2: Scrape portfolio (optional) ───────────────────────────────
        if portfolio_url and portfolio_url.strip():
            portfolio_result = scrape_profile(portfolio_url.strip())
            if portfolio_result["success"]:
                text_parts.append(portfolio_result["text"])
            else:
                w = portfolio_result.get("warning") or f"Could not scrape portfolio: {portfolio_url}"
                warnings_collected.append(w)

        # ── Step 3: Combine candidate text ────────────────────────────────────
        candidate_text = "\n\n".join(part for part in text_parts if part).strip()

        if not candidate_text:
            return {
                "score": 0,
                "recommendation": "SKIP",
                "breakdown": {},
                "warnings": warnings_collected or ["No text could be scraped from either URL."],
                "candidate_text_length": 0,
                "club_url": self.club_website_url,
            }

        # ── Step 4: Score candidate vs. club description ──────────────────────
        score_result = calculate_score(
            candidate_text=candidate_text,
            reference_text=self.club_description,
            language_override=self.language_override,
        )

        total = score_result["total"]

        # ── Step 5: Map score to recommendation ───────────────────────────────
        recommendation = "APPLY" if total >= self.apply_threshold else "SKIP"

        return {
            "score": total,
            "recommendation": recommendation,
            "breakdown": score_result["breakdown"],
            "warnings": warnings_collected,
            "candidate_text_length": len(candidate_text),
            "club_url": self.club_website_url,
        }

    def __repr__(self) -> str:
        """Human-readable representation for debugging."""
        return (
            f"StudentEvaluator("
            f"club='{self.club_website_url}', "
            f"apply>={self.apply_threshold})"
        )
