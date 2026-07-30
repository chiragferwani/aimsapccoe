"""
core/__init__.py — Core module for aimsapccoe
=============================================
Exposes the main shared utilities: scraper wrappers, the tokenization
engine, and the scoring function. Both the secretary and student modules
depend on this core.
"""

from aimsapccoe.core.scraper import scrape_profile, scrape_github_repos
from aimsapccoe.core.scoring import calculate_score

__all__ = [
    "scrape_profile",
    "scrape_github_repos",
    "calculate_score",
]
