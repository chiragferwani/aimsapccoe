"""
core/scraper.py — Thin wrapper around morphscrapper
====================================================
Purpose:
    This module wraps the `morphscrapper` PyPI package so the rest of
    aimsapccoe never imports morphscrapper directly. If morphscrapper's
    API ever changes, only this file needs to be updated.

    We also add GitHub-specific logic: given a GitHub profile URL, we try
    to find repository links in the scraped text and scrape each repo page
    for extra context (README content, description, etc.).

Why wrap morphscrapper?
    morphscrapper handles the heavy lifting (HTTP requests, HTML parsing,
    blocked-site handling). We just translate its output into a clean
    string that the rest of the package can use without worrying about
    whether scraping succeeded or failed.
"""

import re
import warnings
from typing import Optional

# morphscrapper (imported as morph) is a required dependency.
# It exposes scrape_text(url) -> {"success": bool, "title": str, "text": str}
try:
    from morph import scrape_text
except ImportError as exc:
    raise ImportError(
        "morphscrapper is required by aimsapccoe. Install it with:\n"
        "    pip install morphscrapper"
    ) from exc



def scrape_profile(url: str) -> dict:
    """
    Scrape a URL and return a clean text result dict.

    Purpose:
        Wrap morphscrapper.scrape_text so callers get a consistent dict
        structure and never have to handle morphscrapper failures directly.

    Args:
        url (str): Any public URL — GitHub profile, portfolio site, etc.

    Returns:
        dict: {
            "success": bool,      # True if scraping succeeded
            "text": str,          # Combined title + body text (may be empty)
            "warning": str | None # Human-readable warning if success=False
        }

    Why:
        morphscrapper can fail silently or raise on blocked sites. We catch
        everything here and always return a dict so callers can check
        success=False and degrade gracefully.
    """
    if not url or not url.strip():
        return {
            "success": False,
            "text": "",
            "warning": "No URL was provided.",
        }

    try:
        result = scrape_text(url.strip())
    except Exception as exc:
        # Any unexpected error (network timeout, SSL error, etc.) becomes a warning
        warning_msg = f"Scraping failed for '{url}': {exc}"
        warnings.warn(warning_msg)
        return {
            "success": False,
            "text": "",
            "warning": warning_msg,
        }

    if not result.get("success", False):
        warning_msg = f"morphscrapper could not retrieve content from '{url}'."
        warnings.warn(warning_msg)
        return {
            "success": False,
            "text": "",
            "warning": warning_msg,
        }

    # Combine title and body text into one string for downstream NLP
    title = result.get("title", "") or ""
    body = result.get("text", "") or ""
    combined = f"{title}\n\n{body}".strip()

    return {
        "success": True,
        "text": combined,
        "warning": None,
    }


def _extract_github_repo_links(github_url: str, page_text: str) -> list[str]:
    """
    Extract GitHub repository URLs from a scraped GitHub profile page.

    Purpose:
        When we scrape a GitHub profile page, the text often contains
        repo names or partial links. This function finds them and builds
        full repo URLs so we can scrape each repo's page for extra detail.

    Args:
        github_url (str): The original GitHub profile URL (e.g. https://github.com/alice)
        page_text (str): The raw text scraped from the profile page.

    Returns:
        list[str]: Up to 5 repo URLs (we cap at 5 to avoid very long scrape times).

    Why cap at 5?
        A user might have 100+ repos. Scraping all of them would be slow and
        mostly redundant — the first few repos give us enough signal.
    """
    MAX_REPOS = 5

    # Extract the GitHub username from the profile URL
    # e.g. "https://github.com/alice" -> "alice"
    match = re.search(r"github\.com/([^/\s?#]+)", github_url)
    if not match:
        return []

    username = match.group(1)

    # Look for repo names mentioned in the text: "username/reponame" pattern
    # GitHub profile pages often list repos as "username/reponame"
    repo_pattern = re.compile(
        rf"{re.escape(username)}/([a-zA-Z0-9_\-\.]+)", re.IGNORECASE
    )
    found_repos = repo_pattern.findall(page_text)

    # Build full URLs and deduplicate, preserving order
    seen = set()
    repo_urls = []
    for repo_name in found_repos:
        url = f"https://github.com/{username}/{repo_name}"
        if url not in seen:
            seen.add(url)
            repo_urls.append(url)
        if len(repo_urls) >= MAX_REPOS:
            break

    return repo_urls


def scrape_github_repos(github_url: str) -> dict:
    """
    Scrape a GitHub profile AND its top repositories for combined text.

    Purpose:
        A GitHub profile page alone often has sparse text (just a bio and
        pinned repo names). Scraping individual repo pages gives us README
        content, descriptions, and topics — much richer NLP material.

    Args:
        github_url (str): A GitHub profile URL (e.g. https://github.com/alice).

    Returns:
        dict: {
            "success": bool,       # True if at least the profile was scraped
            "text": str,           # All scraped text combined (profile + repos)
            "warning": str | None  # Any warning message
        }

    Why:
        Combining profile + repo text makes the NLP scoring far more accurate
        than just reading the brief bio on the profile page.
    """
    # Step 1: Scrape the main profile page
    profile_result = scrape_profile(github_url)

    if not profile_result["success"]:
        return profile_result  # Return early if even the profile failed

    profile_text = profile_result["text"]
    all_text_parts = [profile_text]

    # Step 2: Find and scrape individual repo pages
    repo_urls = _extract_github_repo_links(github_url, profile_text)

    warnings_collected = []
    for repo_url in repo_urls:
        repo_result = scrape_profile(repo_url)
        if repo_result["success"]:
            all_text_parts.append(repo_result["text"])
        else:
            # A single repo failing is not fatal — just log a warning
            if repo_result.get("warning"):
                warnings_collected.append(repo_result["warning"])

    combined_text = "\n\n".join(part for part in all_text_parts if part)

    # Build a summary warning if some repos failed
    combined_warning = None
    if warnings_collected:
        combined_warning = (
            f"Some repo pages could not be scraped: "
            f"{'; '.join(warnings_collected[:3])}"  # cap warning length
        )

    return {
        "success": True,
        "text": combined_text,
        "warning": combined_warning,
    }
