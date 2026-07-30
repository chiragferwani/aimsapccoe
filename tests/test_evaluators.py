"""
tests/test_evaluators.py — Unit tests for Secretary & Student Evaluators
=============================================================================
Verifies the SecretaryEvaluator and StudentEvaluator classes by mocking the
morphscrapper web scraping layers.
"""

import unittest
from unittest.mock import patch
from aimsapccoe import SecretaryEvaluator, StudentEvaluator


class TestEvaluators(unittest.TestCase):

    @patch("aimsapccoe.core.scraper.scrape_text")
    def test_secretary_evaluator(self, mock_scrape_text):
        # Configure mock responses for profile and repo checks
        mock_scrape_text.return_value = {
            "success": True,
            "title": "Alice Developer",
            "text": "Alice is a web developer specializing in Python, Flask, and React."
        }

        # Setup position description with custom thresholds and language override
        evaluator = SecretaryEvaluator(
            position_description="We need a developer who knows Python, Flask, and React.",
            recruit_threshold=10,
            review_threshold=5,
            language_override="en"
        )

        # Run evaluation
        result = evaluator.evaluate_student(
            github_url="https://github.com/alice",
            portfolio_url="https://alice.github.io"
        )

        # Assertions
        self.assertIn("score", result)
        self.assertIn("recommendation", result)
        self.assertEqual(result["recommendation"], "RECRUIT")  # Will exceed low threshold
        self.assertEqual(len(result["warnings"]), 0)

    @patch("aimsapccoe.core.scraper.scrape_text")
    def test_student_evaluator(self, mock_scrape_text):
        # Configure mock response.
        # First call is during __init__ (club site)
        # Second call is github profile, third is portfolio (in evaluate_fit)
        mock_scrape_text.side_effect = [
            # Club site response
            {"success": True, "title": "PCCOE ACM Club", "text": "We organize competitive coding and hackathons."},
            # Student GitHub response
            {"success": True, "title": "My Github", "text": "I solve data structures, algorithms and do competitive coding."},
            # Student Portfolio response
            {"success": True, "title": "My Portfolio", "text": "My hackathon participation and trophies."}
        ]

        # Init student evaluator with custom thresholds and language override
        evaluator = StudentEvaluator(
            club_website_url="https://acm.pccoe.org",
            apply_threshold=10,
            language_override="en"
        )

        # Run fit evaluation
        result = evaluator.evaluate_fit(
            github_url="https://github.com/student",
            portfolio_url="https://student.portfolio"
        )

        # Assertions
        self.assertIn("score", result)
        self.assertEqual(result["recommendation"], "APPLY")  # Will exceed low threshold

