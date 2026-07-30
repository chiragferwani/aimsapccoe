"""
core/tokenizer.py — 5-Level NLP Scoring Engine
===============================================
Purpose:
    The TokenizerEngine class implements the core NLP logic that powers
    aimsapccoe's matching system. It takes raw candidate text and reference
    text (e.g. a position description or club description) and scores the
    candidate across 5 independent linguistic levels.

    The same engine is reused by both the `secretary` and `student` modules —
    the only difference is what text is used as the "reference" (position
    description vs. club description).

Scoring levels:
    Level 1 — Language & Word Count    (10 pts)
    Level 2 — Vocabulary Richness      (20 pts)
    Level 3 — Keyword Match / TF-IDF   (30 pts)  ← highest weight
    Level 4 — Readability              (15 pts)
    Level 5 — Parts of Speech Analysis (25 pts)
    ─────────────────────────────────────────────
    Total                              (100 pts)

Dependencies:
    nltk        — tokenization, POS tagging, stopwords
    scikit-learn — TF-IDF vectorization for keyword matching
    textstat    — readability scores
    langdetect  — language detection

NLTK data required (run once after install):
    import nltk
    nltk.download('punkt')
    nltk.download('punkt_tab')
    nltk.download('averaged_perceptron_tagger')
    nltk.download('averaged_perceptron_tagger_eng')
    nltk.download('stopwords')
"""

import math
import warnings
from typing import Optional

import nltk
import textstat
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# ── Auto-download NLTK data if missing ────────────────────────────────────────
# This runs at import time so users don't need to run nltk.download() manually.
# We suppress the NLTK download banner to keep output clean.
def _ensure_nltk_data():
    """Download required NLTK datasets if they are not already present."""
    required = [
        ("tokenizers/punkt", "punkt"),
        ("tokenizers/punkt_tab", "punkt_tab"),
        ("taggers/averaged_perceptron_tagger", "averaged_perceptron_tagger"),
        ("taggers/averaged_perceptron_tagger_eng", "averaged_perceptron_tagger_eng"),
        ("corpora/stopwords", "stopwords"),
    ]
    for path, name in required:
        try:
            nltk.data.find(path)
        except LookupError:
            nltk.download(name, quiet=True)

_ensure_nltk_data()

# ── Try langdetect (optional, graceful fallback) ───────────────────────────────
try:
    from langdetect import detect as _langdetect_detect, LangDetectException
    _LANGDETECT_AVAILABLE = True
except ImportError:
    _LANGDETECT_AVAILABLE = False


# ── Constants ──────────────────────────────────────────────────────────────────

STOPWORDS_EN = set(stopwords.words("english"))

# Word count range considered "healthy" (used in Level 1 scoring)
WORD_COUNT_MIN = 30    # fewer than this is very thin content
WORD_COUNT_IDEAL = 200  # scores perfectly at or above this
WORD_COUNT_MAX = 1500   # above this, diminishing returns but no penalty

# POS tags that count as "action verbs" (VB = verb base, VBD = past tense, etc.)
# We look for these because "built", "led", "designed" signal concrete achievements.
ACTION_VERB_TAGS = {"VB", "VBD", "VBG", "VBN", "VBP", "VBZ"}


class TokenizerEngine:
    """
    The core NLP engine for aimsapccoe. Scores candidate text vs. reference text.

    Purpose:
        Given a block of "candidate text" (e.g. scraped GitHub + portfolio) and
        a "reference text" (e.g. position description or club description), this
        class computes a 100-point score broken down into 5 interpretable levels.

    Args:
        language_override (str | None): If set (e.g. "en", "hi"), skip language
            detection and assume this language. Useful when the user knows the
            content language. Defaults to None (auto-detect).

    Example:
        engine = TokenizerEngine()
        result = engine.score(candidate_text="Alice built a web app...",
                              reference_text="We need a web developer who...")
        print(result["total"])       # e.g. 72
        print(result["breakdown"])   # dict with level1..level5 details
    """

    def __init__(self, language_override: Optional[str] = None):
        """
        Initialise the engine with an optional language override.

        Args:
            language_override (str | None): Force a language code (e.g. "en")
                instead of auto-detecting. Pass None (default) to auto-detect.
        """
        self.language_override = language_override

    # ──────────────────────────────────────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────────────────────────────────────

    def score(self, candidate_text: str, reference_text: str) -> dict:
        """
        Run all 5 scoring levels and return the total and full breakdown.

        Args:
            candidate_text (str): The text to evaluate (student's GitHub + portfolio).
            reference_text (str): The benchmark text (position or club description).

        Returns:
            dict: {
                "total": int,           # 0–100
                "breakdown": {
                    "level1": { "score": int, "max": 10, "label": str, ... },
                    "level2": { "score": int, "max": 20, ... },
                    "level3": { "score": int, "max": 30, ... },
                    "level4": { "score": int, "max": 15, ... },
                    "level5": { "score": int, "max": 25, ... },
                }
            }

        Why return a breakdown dict?
            Transparency. Users should be able to see WHY a score is what it is,
            not just get a black-box number.
        """
        candidate_text = candidate_text or ""
        reference_text = reference_text or ""

        # Run each level independently; a failure in one level does not crash others
        level1 = self._level1_language_wordcount(candidate_text)
        level2 = self._level2_vocabulary_richness(candidate_text)
        level3 = self._level3_keyword_match(candidate_text, reference_text)
        level4 = self._level4_readability(candidate_text)
        level5 = self._level5_pos_analysis(candidate_text)

        total = (
            level1["score"]
            + level2["score"]
            + level3["score"]
            + level4["score"]
            + level5["score"]
        )

        return {
            "total": total,
            "breakdown": {
                "level1": level1,
                "level2": level2,
                "level3": level3,
                "level4": level4,
                "level5": level5,
            },
        }

    # ──────────────────────────────────────────────────────────────────────────
    # Level 1 — Language & Word Count (10 pts)
    # ──────────────────────────────────────────────────────────────────────────

    def _level1_language_wordcount(self, text: str) -> dict:
        """
        Score based on detected language and total word count. (Max: 10 pts)

        Scoring formula:
            - Language check: if text is detected as English (or matches the
              language_override), full credit. Non-English gets a 0.5× penalty
              on the final level score (we don't fail it outright — international
              profiles are still valid, just harder to analyse accurately).
            - Word count uses a saturating curve:
                < 30 words  → 0–3 pts (very thin, almost no content)
                30–200 words → scales linearly from 3 to 7 pts
                ≥ 200 words → 7–10 pts (saturation zone, capped at 10)
              We don't hard-fail sparse content — a one-line GitHub bio
              shouldn't auto-disqualify a candidate.

        Args:
            text (str): Candidate text.

        Returns:
            dict with keys: score, max, label, language, word_count, details
        """
        words = word_tokenize(text) if text.strip() else []
        word_count = len([w for w in words if w.isalpha()])

        # ── Detect language ────────────────────────────────────────────────────
        detected_lang = "unknown"
        if self.language_override:
            detected_lang = self.language_override
        elif _LANGDETECT_AVAILABLE and text.strip():
            try:
                detected_lang = _langdetect_detect(text[:500])  # use first 500 chars
            except LangDetectException:
                detected_lang = "unknown"

        is_english = detected_lang in ("en", "unknown")  # unknown → give benefit of doubt

        # ── Word count saturating curve ────────────────────────────────────────
        # Think of this as a "content volume" score.
        # Thin profiles get some credit; rich profiles get full credit.
        if word_count == 0:
            count_score = 0.0
        elif word_count < WORD_COUNT_MIN:
            # Very sparse: linear ramp from 0 to 3 pts
            count_score = 3.0 * (word_count / WORD_COUNT_MIN)
        elif word_count < WORD_COUNT_IDEAL:
            # Growing: linear ramp from 3 to 7 pts
            fraction = (word_count - WORD_COUNT_MIN) / (WORD_COUNT_IDEAL - WORD_COUNT_MIN)
            count_score = 3.0 + 4.0 * fraction
        else:
            # Saturation: anything above IDEAL gets a gentle log bonus up to 10
            extra = math.log1p(word_count - WORD_COUNT_IDEAL) / math.log1p(WORD_COUNT_MAX)
            count_score = 7.0 + 3.0 * min(extra, 1.0)

        # Apply language penalty (non-English → 50% of what count_score would be)
        raw_score = count_score if is_english else count_score * 0.5
        final_score = int(round(min(raw_score, 10.0)))

        return {
            "score": final_score,
            "max": 10,
            "label": "Language & Word Count",
            "language": detected_lang,
            "word_count": word_count,
            "is_english": is_english,
            "details": (
                f"Detected language: {detected_lang}. "
                f"Word count: {word_count}. "
                f"{'Language penalty applied.' if not is_english else ''}"
            ),
        }

    # ──────────────────────────────────────────────────────────────────────────
    # Level 2 — Vocabulary Richness (20 pts)
    # ──────────────────────────────────────────────────────────────────────────

    def _level2_vocabulary_richness(self, text: str) -> dict:
        """
        Score vocabulary diversity and average word length. (Max: 20 pts)

        Scoring formula:
            - Type-Token Ratio (TTR): unique_words / total_words.
              Range 0.0–1.0. We scale this to 0–12 pts.
              TTR ≥ 0.5 is considered rich vocabulary. Below 0.3 is repetitive.
            - Average word length: words between 4–10 chars are "quality" words.
              Very short or very long avg → lower score (0–8 pts).

        Why TTR and avg word length?
            TTR measures variety — a coder who uses many domain-specific terms
            scores higher than one who repeats the same 5 words. Average word
            length is a rough proxy for technical depth (longer words ≈ more
            specific concepts).

        Args:
            text (str): Candidate text.

        Returns:
            dict with score, max, label, ttr, avg_word_length, top_words, details
        """
        # Tokenize and filter to alphabetic words only (skip punctuation)
        words = [w.lower() for w in word_tokenize(text) if w.isalpha()]

        if not words:
            return {
                "score": 0, "max": 20, "label": "Vocabulary Richness",
                "ttr": 0.0, "avg_word_length": 0.0, "top_words": [],
                "details": "No words found in text.",
            }

        # ── Type-Token Ratio ───────────────────────────────────────────────────
        unique_words = set(words)
        ttr = len(unique_words) / len(words)

        # Scale TTR to 0–12 pts using a linear ramp capped at 0.6
        # (most texts plateau around 0.5–0.7 TTR, so 0.6 = excellent)
        ttr_score = 12.0 * min(ttr / 0.6, 1.0)

        # ── Average word length ────────────────────────────────────────────────
        avg_len = sum(len(w) for w in words) / len(words)
        # Optimal range: 4–8 chars. We model this as a tent function:
        #   < 4 → linearly scales up from 0 to 8 pts
        #   4–8 → full 8 pts
        #   > 8 → slowly reduces (very long avg = jargon-heavy or foreign text)
        if avg_len < 4:
            len_score = 8.0 * (avg_len / 4.0)
        elif avg_len <= 8:
            len_score = 8.0
        else:
            len_score = max(0.0, 8.0 - (avg_len - 8.0) * 1.5)

        raw_score = ttr_score + len_score
        final_score = int(round(min(raw_score, 20.0)))

        # ── Top words for display (excluding stopwords) ────────────────────────
        from collections import Counter
        content_words = [w for w in words if w not in STOPWORDS_EN and len(w) > 2]
        top_words = [word for word, _ in Counter(content_words).most_common(10)]

        return {
            "score": final_score,
            "max": 20,
            "label": "Vocabulary Richness",
            "ttr": round(ttr, 3),
            "avg_word_length": round(avg_len, 2),
            "top_words": top_words,
            "details": (
                f"TTR: {ttr:.2f} ({len(unique_words)} unique / {len(words)} total words). "
                f"Avg word length: {avg_len:.1f} chars."
            ),
        }

    # ──────────────────────────────────────────────────────────────────────────
    # Level 3 — Keyword Match via TF-IDF Cosine Similarity (30 pts)
    # ──────────────────────────────────────────────────────────────────────────

    def _level3_keyword_match(self, candidate_text: str, reference_text: str) -> dict:
        """
        Score the semantic alignment between candidate and reference text. (Max: 30 pts)

        Method chosen: TF-IDF cosine similarity.

        Why TF-IDF cosine similarity?
            We chose TF-IDF over simple keyword overlap because overlap counting
            would over-reward texts that just repeat common words. TF-IDF weights
            rare (but important) domain words more heavily, and cosine similarity
            measures the angle between two documents in vocabulary space — so
            document length doesn't inflate the score. This is the industry-standard
            approach for document similarity in recruitment pipelines.

        Scoring formula:
            cosine_similarity returns a value 0.0–1.0.
            We scale linearly to 0–30 pts.

        Args:
            candidate_text (str): The candidate's combined scraped text.
            reference_text (str): The position or club description.

        Returns:
            dict with score, max, label, similarity, matched_keywords, details
        """
        if not candidate_text.strip() or not reference_text.strip():
            return {
                "score": 0, "max": 30, "label": "Keyword Match",
                "similarity": 0.0, "matched_keywords": [],
                "details": "Insufficient text for similarity comparison.",
            }

        try:
            # Build TF-IDF vectors for both documents together
            # stop_words="english" removes filler words from the comparison
            vectorizer = TfidfVectorizer(
                stop_words="english",
                min_df=1,           # include all terms (only 2 documents)
                ngram_range=(1, 2), # consider both single words and bigrams
            )
            tfidf_matrix = vectorizer.fit_transform([candidate_text, reference_text])

            # Cosine similarity between the two document vectors
            similarity = float(cosine_similarity(tfidf_matrix[0], tfidf_matrix[1])[0][0])
        except Exception as exc:
            warnings.warn(f"TF-IDF similarity failed: {exc}")
            similarity = 0.0

        # Find which high-weight terms appear in both texts (for display)
        matched_keywords = _find_shared_keywords(candidate_text, reference_text)

        final_score = int(round(similarity * 30.0))

        return {
            "score": final_score,
            "max": 30,
            "label": "Keyword Match",
            "similarity": round(similarity, 4),
            "matched_keywords": matched_keywords[:15],  # cap list for UI
            "details": (
                f"TF-IDF cosine similarity: {similarity:.3f}. "
                f"Shared keywords: {', '.join(matched_keywords[:8]) or 'none'}."
            ),
        }

    # ──────────────────────────────────────────────────────────────────────────
    # Level 4 — Readability (15 pts)
    # ──────────────────────────────────────────────────────────────────────────

    def _level4_readability(self, text: str) -> dict:
        """
        Score how clear and readable the candidate's text is. (Max: 15 pts)

        Method: Flesch Reading Ease score (via textstat library).

        Flesch Reading Ease scale:
            90–100 → Very easy (5th grade)
            60–70  → Standard / plain English (target zone)
            30–50  → Difficult
            0–30   → Very confusing / academic jargon soup

        Scoring formula:
            We map the Flesch score to 0–15 pts. The sweet spot is 40–80
            (professional but readable). Extremely high ease (e.g. 95) can
            indicate childishly simple text, so we penalise both extremes.

        Why Flesch Reading Ease?
            It's the most widely validated automated readability metric,
            combining sentence length and syllable count. It's fast, well-
            understood, and implemented in textstat without extra models.

        Args:
            text (str): Candidate text.

        Returns:
            dict with score, max, label, flesch_score, details
        """
        if not text.strip() or len(text.split()) < 5:
            return {
                "score": 0, "max": 15, "label": "Readability",
                "flesch_score": 0,
                "details": "Text is too short for readability analysis.",
            }

        try:
            flesch = textstat.flesch_reading_ease(text)
        except Exception as exc:
            warnings.warn(f"textstat failed: {exc}")
            flesch = 0.0

        # Map Flesch score to 0–15 pts.
        # We use a tent-function: peak at 50–70 (professional, readable).
        #   < 0  → 0 pts (unreadable)
        #   0–40 → ramp up from 0 to 9 pts
        #   40–70 → peak zone: 9–15 pts
        #   70–100 → slight dropoff: 15 down to 10 pts (very easy = too simple)
        #   > 100 → capped at 10 pts
        flesch_clamped = max(0.0, min(flesch, 120.0))

        if flesch_clamped < 40:
            pts = 9.0 * (flesch_clamped / 40.0)
        elif flesch_clamped <= 70:
            pts = 9.0 + 6.0 * ((flesch_clamped - 40.0) / 30.0)
        elif flesch_clamped <= 100:
            pts = 15.0 - 5.0 * ((flesch_clamped - 70.0) / 30.0)
        else:
            pts = 10.0

        final_score = int(round(min(pts, 15.0)))

        return {
            "score": final_score,
            "max": 15,
            "label": "Readability",
            "flesch_score": round(flesch, 1),
            "details": (
                f"Flesch Reading Ease: {flesch:.1f}. "
                f"{'Too difficult/jargon-heavy.' if flesch < 30 else ''}"
                f"{'Well-balanced readability.' if 40 <= flesch <= 70 else ''}"
                f"{'Very easy / possibly too simple.' if flesch > 80 else ''}"
            ).strip(),
        }

    # ──────────────────────────────────────────────────────────────────────────
    # Level 5 — Parts of Speech Analysis (25 pts)
    # ──────────────────────────────────────────────────────────────────────────

    def _level5_pos_analysis(self, text: str) -> dict:
        """
        Score based on parts-of-speech ratios in the candidate's text. (Max: 25 pts)

        POS Scoring Rubric (explained):
            Concrete achievers use action verbs: "built", "designed", "led",
            "implemented". We measure the ratio of action verbs to total
            content words. A portfolio full of action verbs signals hands-on
            experience rather than vague descriptions.

            We also reward a healthy noun ratio — nouns indicate subject matter
            depth (specific technologies, organisations, concepts).

            Scoring breakdown:
                Action verb ratio (0–1.0 scale) → 0–15 pts
                    Ideal ratio: 0.08–0.20 of content words are action verbs.
                    < 0.03 → low (0–5 pts): text lacks concrete actions
                    0.03–0.15 → good (5–13 pts): good mix of action words
                    0.15–0.25 → great (13–15 pts): strong action-oriented language
                    > 0.25 → slight penalty (might be verb-heavy / listy)

                Noun ratio (0–1.0 scale) → 0–10 pts
                    Ideal: 0.25–0.45 of content words are nouns.
                    We reward being in this range; too few nouns = vague text.

        Args:
            text (str): Candidate text.

        Returns:
            dict with score, max, label, action_verb_ratio, noun_ratio,
                  action_verbs_found, details
        """
        if not text.strip():
            return {
                "score": 0, "max": 25, "label": "Parts of Speech",
                "action_verb_ratio": 0.0, "noun_ratio": 0.0,
                "action_verbs_found": [],
                "details": "No text to analyse.",
            }

        try:
            words = word_tokenize(text)
            # POS tag the words; this is the slow part (~0.1s for short texts)
            tagged = nltk.pos_tag(words)
        except Exception as exc:
            warnings.warn(f"POS tagging failed: {exc}")
            return {
                "score": 0, "max": 25, "label": "Parts of Speech",
                "action_verb_ratio": 0.0, "noun_ratio": 0.0,
                "action_verbs_found": [],
                "details": f"POS tagging failed: {exc}",
            }

        # Only count alphabetic tokens for ratio calculations
        alpha_tagged = [(w, t) for w, t in tagged if w.isalpha()]
        total = len(alpha_tagged)

        if total == 0:
            return {
                "score": 0, "max": 25, "label": "Parts of Speech",
                "action_verb_ratio": 0.0, "noun_ratio": 0.0,
                "action_verbs_found": [],
                "details": "No alphabetic tokens found.",
            }

        # Count action verbs (VB, VBD, VBG, VBN, VBP, VBZ tags)
        action_verbs = [w.lower() for w, t in alpha_tagged if t in ACTION_VERB_TAGS]
        verb_ratio = len(action_verbs) / total

        # Count nouns (NN = common noun, NNS = plural, NNP = proper noun, etc.)
        noun_tags = {"NN", "NNS", "NNP", "NNPS"}
        noun_count = sum(1 for _, t in alpha_tagged if t in noun_tags)
        noun_ratio = noun_count / total

        # ── Score action verb ratio (0–15 pts) ────────────────────────────────
        # Action verb ratio rubric:
        #   < 0.03  → ramp 0–5 pts (barely any action words)
        #   0.03–0.15 → ramp 5–13 pts (growing concrete language)
        #   0.15–0.25 → ramp 13–15 pts (excellent action orientation)
        #   > 0.25  → slight decrease back to 12 pts (too listy / not prose)
        if verb_ratio < 0.03:
            verb_pts = 5.0 * (verb_ratio / 0.03)
        elif verb_ratio < 0.15:
            verb_pts = 5.0 + 8.0 * ((verb_ratio - 0.03) / 0.12)
        elif verb_ratio < 0.25:
            verb_pts = 13.0 + 2.0 * ((verb_ratio - 0.15) / 0.10)
        else:
            verb_pts = max(12.0, 15.0 - (verb_ratio - 0.25) * 10.0)

        # ── Score noun ratio (0–10 pts) ────────────────────────────────────────
        # Ideal noun ratio is 0.25–0.40 of all words.
        # Outside this range → proportionally lower score.
        ideal_noun_center = 0.32
        noun_distance = abs(noun_ratio - ideal_noun_center)
        noun_pts = max(0.0, 10.0 - noun_distance * 30.0)  # 30 = sensitivity constant

        raw_score = verb_pts + noun_pts
        final_score = int(round(min(raw_score, 25.0)))

        # Deduplicate action verbs for display
        unique_verbs = list(dict.fromkeys(action_verbs))[:10]

        return {
            "score": final_score,
            "max": 25,
            "label": "Parts of Speech",
            "action_verb_ratio": round(verb_ratio, 3),
            "noun_ratio": round(noun_ratio, 3),
            "action_verbs_found": unique_verbs,
            "details": (
                f"Action verbs: {len(action_verbs)} ({verb_ratio:.1%} of words). "
                f"Nouns: {noun_count} ({noun_ratio:.1%} of words). "
                f"Top verbs: {', '.join(unique_verbs[:5]) or 'none'}."
            ),
        }


# ── Module-level helper (not part of the class) ───────────────────────────────

def _find_shared_keywords(text_a: str, text_b: str) -> list[str]:
    """
    Find words that appear in both texts (excluding stopwords).

    Purpose:
        This is purely for display — showing the user which keywords from the
        reference text also appear in the candidate's profile. It's not used
        for scoring.

    Args:
        text_a (str): First text (candidate).
        text_b (str): Second text (reference).

    Returns:
        list[str]: Sorted list of shared content words.
    """
    def content_words(text):
        tokens = [w.lower() for w in word_tokenize(text) if w.isalpha()]
        return {w for w in tokens if w not in STOPWORDS_EN and len(w) > 2}

    shared = content_words(text_a) & content_words(text_b)
    return sorted(shared)
