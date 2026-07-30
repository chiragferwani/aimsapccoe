"""
examples/secretary_demo.py — Python API demo for SecretaryEvaluator
=============================================================================
This script demonstrates how a college club secretary can programmatically
evaluate candidate profiles against a target job/position description.

Note:
    To run this example, ensure the package is installed:
    $ pip install -e .
"""

import sys
import unittest.mock
from aimsapccoe import SecretaryEvaluator

# Mocking morphscrapper's scrape_text so this example can run offline/instantly.
# Remove these mocks if you want to perform real scraping of live URLs.
def dummy_scrape_text(url):
    print(f"[MOCK SCRAPE] Fetching text from URL: {url}")
    if "github.com" in url:
        return {
            "success": True,
            "title": "GitHub Profile - Chirag",
            "text": (
                "Chirag is a backend engineer who built web services. "
                "Worked extensively with Python, Flask, and PostgreSQL. "
                "Familiar with git workflow. Experienced in NLP systems."
            )
        }
    else:
        return {
            "success": True,
            "title": "My Personal Portfolio",
            "text": (
                "Welcome to my site. I design clean REST APIs. "
                "I am a student at PCCOE. My tech stack includes: "
                "Python, Flask, Docker, and NLTK text processing."
            )
        }

def run_demo():
    print("=== aimsapccoe SecretaryEvaluator Demo ===")
    
    # 1. Define target position description
    position_req = (
        "We are looking for a Web Developer for our club. "
        "Must be proficient in Python, Flask, and REST API development. "
        "Familiarity with git version control is required."
    )
    
    print("\nPosition Requirements:")
    print("-" * 50)
    print(position_req)
    print("-" * 50)
    
    # 2. Instantiate Evaluator
    evaluator = SecretaryEvaluator(position_description=position_req)
    
    # 3. Run evaluation (with mocked morphscrapper to allow instant running)
    mock_scrapper = {"scrape_text": dummy_scrape_text}
    with unittest.mock.patch("aimsapccoe.core.scraper.scrape_text", side_effect=dummy_scrape_text):
        result = evaluator.evaluate_student(
            github_url="https://github.com/chirag-mock",
            portfolio_url="https://chirag-portfolio.mock"
        )
    
    # 4. Display Results
    print("\nEvaluation Results:")
    print(f"Total Match Score: {result['score']}/100")
    print(f"Verdict:           {result['recommendation']}")
    print(f"Scraped length:    {result['candidate_text_length']} chars")
    
    print("\nLevel Breakdown:")
    for level, details in result["breakdown"].items():
        print(f"  [{level.upper()}] {details['label']}: {details['score']}/{details['max']} pts")
        print(f"     Details: {details['details']}")


if __name__ == "__main__":
    run_demo()
