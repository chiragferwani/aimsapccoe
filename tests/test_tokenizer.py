"""
tests/test_tokenizer.py — Unit tests for TokenizerEngine
=============================================================================
Tests each of the 5 weighted NLP scoring levels within the TokenizerEngine class
using mock candidate/reference texts.
"""

import unittest
from aimsapccoe.core.tokenizer import TokenizerEngine


class TestTokenizerEngine(unittest.TestCase):

    def setUp(self):
        # Initialize engine before each test with language override
        # to ensure deterministic behavior on short mock texts.
        self.engine = TokenizerEngine(language_override="en")

    def test_level1_language_wordcount(self):
        # Test empty text
        res = self.engine._level1_language_wordcount("")
        self.assertEqual(res["score"], 0)
        self.assertEqual(res["word_count"], 0)

        # Test short english text (below WORD_COUNT_MIN of 30)
        short_text = "Hello world. I am a backend software developer."
        res = self.engine._level1_language_wordcount(short_text)
        self.assertGreater(res["score"], 0)
        self.assertLess(res["score"], 10)  # should not get full marks since it is thin

        # Test rich english text (above WORD_COUNT_IDEAL of 200)
        rich_text = " ".join(["python coding developer"] * 600)
        res = self.engine._level1_language_wordcount(rich_text)
        self.assertEqual(res["score"], 10)  # full marks for content volume



    def test_level2_vocabulary_richness(self):
        # Empty text
        res = self.engine._level2_vocabulary_richness("")
        self.assertEqual(res["score"], 0)

        # Repetitive text (low TTR)
        rep_text = "code code code code code code code code code code"
        res = self.engine._level2_vocabulary_richness(rep_text)
        # Should get low score due to TTR = 0.1
        self.assertLess(res["score"], 12)

        # Rich text (variety of vocabulary)
        rich_text = "Python is a versatile programming language used for web development, automation, and machine learning."
        res = self.engine._level2_vocabulary_richness(rich_text)
        self.assertGreater(res["score"], 5)
        self.assertGreater(res["ttr"], 0.5)

    def test_level3_keyword_match(self):
        ref_text = "We are seeking a developer skilled in React, Javascript, HTML, and CSS."
        
        # High match
        cand_match = "I am a frontend developer coding with React, HTML, CSS, and Javascript."
        res = self.engine._level3_keyword_match(cand_match, ref_text)
        score_high = res["score"]

        # Low match
        cand_nomatch = "I do wood carving, pottery, cooking, and hiking on weekends."
        res_no = self.engine._level3_keyword_match(cand_nomatch, ref_text)
        score_low = res_no["score"]

        self.assertGreater(score_high, score_low)

    def test_level4_readability(self):
        # Simple plain English (good Flesch reading ease)
        simple_text = "This is a simple sentence. We build nice things. We write clear code every single day."
        res = self.engine._level4_readability(simple_text)
        self.assertGreater(res["score"], 5)

    def test_level5_pos_analysis(self):
        # Text with high action verb and noun ratios
        action_text = "I designed, implemented, and built a custom backend system using Flask and Python."
        res = self.engine._level5_pos_analysis(action_text)
        
        self.assertGreater(res["score"], 5)
        self.assertIn("designed", res["action_verbs_found"])
        self.assertIn("implemented", res["action_verbs_found"])


if __name__ == "__main__":
    unittest.main()
