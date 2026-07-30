"""
examples/student_demo.py — Python API demo for StudentEvaluator
=============================================================================
This script demonstrates how a student can evaluate their own profile's
compatibility or fit against a specific college club's public homepage.

Note:
    To run this example, ensure the package is installed:
    $ pip install -e .
"""

import sys
import unittest.mock
from aimsapccoe import StudentEvaluator

# Mocking morphscrapper's scrape_text to allow offline operation
def dummy_scrape_text(url):
    print(f"[MOCK SCRAPE] Fetching text from: {url}")
    if "club" in url:
        return {
            "success": True,
            "title": "PCCOE ACM Student Chapter",
            "text": (
                "The ACM Student Chapter at PCCOE organizes hackathons, coding contests, "
                "and technical workshops on algorithms, competitive coding, and web development. "
                "We focus on data structures, computer science fundamentals, and teamwork."
            )
        }
    elif "github.com" in url:
        return {
            "success": True,
            "title": "Student GitHub Profile",
            "text": (
                "Passionate about solving algorithmic challenges. "
                "Active participant in competitive programming. "
                "Built several data structure visualization tools in Javascript and Python."
            )
        }
    else:
        return {
            "success": True,
            "title": "Student Portfolio website",
            "text": "My personal webpage showing computer science projects and hackathon wins."
        }


def run_demo():
    print("=== aimsapccoe StudentEvaluator Demo ===")
    
    # Run evaluation with mocked scraper
    with unittest.mock.patch("aimsapccoe.core.scraper.scrape_text", side_effect=dummy_scrape_text):
        # 1. Initialize Evaluator (scrapes club website once)
        evaluator = StudentEvaluator(club_website_url="https://acm.pccoe.mock")
        
        # 2. Evaluate fit
        result = evaluator.evaluate_fit(
            github_url="https://github.com/student-username.mock",
            portfolio_url="https://student-portfolio.mock"
        )
    
    # 3. Print Output
    print("\nFit Evaluation Results:")
    print(f"Club URL:          {result['club_url']}")
    print(f"Total Fit Score:   {result['score']}/100")
    print(f"Verdict/Decision:  {result['recommendation']}")
    
    print("\nLevel Breakdown:")
    for level, details in result["breakdown"].items():
        print(f"  [{level.upper()}] {details['label']}: {details['score']}/{details['max']} pts")
        print(f"     Details: {details['details']}")


if __name__ == "__main__":
    run_demo()
