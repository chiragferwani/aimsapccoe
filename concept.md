Build a Python package named `clubmatch` for college club recruitment matching. 
It has two modules — `secretary` and `student` — that score candidates/clubs 
using web-scraped GitHub and portfolio data, tokenized across 5 weighted levels.

════════════════════════════════════════
1. DEPENDENCY: morphscrapper
════════════════════════════════════════
Use the existing PyPI package `morphscrapper` (pip install morphscrapper) for 
all web scraping. Do NOT write custom scraping logic — wrap its functions:

    from morphscrapper import scrape_text, scrape_images, image_to_text

- Use `scrape_text(url)` to pull raw text/title from GitHub profiles, portfolio 
  sites, and club websites. It returns {"success": bool, "title": str, "text": str}.
- Handle scrape_text failures gracefully (site down, blocked, invalid URL) — 
  return a partial score with a warning, never crash.
- GitHub profile scraping should target both the profile page text AND repo 
  list/README text if reachable (loop over repo links found in the scraped text).

════════════════════════════════════════
2. PACKAGE STRUCTURE
════════════════════════════════════════
clubmatch/
├── clubmatch/
│   ├── __init__.py
│   ├── core/
│   │   ├── scraper.py         # thin wrapper functions around morphscrapper
│   │   ├── tokenizer.py       # the 5-level scoring engine (shared logic)
│   │   └── scoring.py         # combines level scores into final /100
│   ├── secretary/
│   │   ├── __init__.py
│   │   └── evaluator.py       # SecretaryEvaluator class
│   ├── student/
│   │   ├── __init__.py
│   │   └── evaluator.py       # StudentEvaluator class
│   ├── web/
│   │   ├── app.py             # Flask app, runs on localhost
│   │   ├── templates/
│   │   │   ├── index.html
│   │   │   ├── secretary.html
│   │   │   └── student.html
│   │   └── static/
│   │       ├── style.css      # Neo-Brutalism theme
│   │       └── script.js
│   └── cli.py                 # `clubmatch web` entry point
├── tests/
├── examples/
├── pyproject.toml
├── setup.py
└── README.md

Every function/class must have a clear docstring explaining WHAT it does, 
WHY (in plain English), its inputs, and its return value. Keep functions short 
(under ~40 lines) and avoid clever one-liners — prioritize readability over 
cleverness, since this is a learning-friendly educational-style codebase.

════════════════════════════════════════
3. TOKENIZATION ENGINE (core/tokenizer.py)
════════════════════════════════════════
Build a single reusable `TokenizerEngine` class used by BOTH secretary and 
student modules (same math, different reference text — position description 
vs. club description). Use `nltk` (or `spacy` if simpler) for NLP primitives.

Implement 5 scoring levels, each returning a sub-score AND a breakdown dict 
for transparency in the UI:

  LEVEL 1 — Language & Word Count (10 pts)
    - Detect language (langdetect or nltk); non-English content scores lower 
      unless a language override is passed.
    - Score based on total word count vs. an expected healthy range 
      (e.g. too little content = low score, very thin GitHub bios shouldn't 
      auto-fail — use a saturating curve, not a hard cutoff).

  LEVEL 2 — Vocabulary Richness (20 pts)
    - Type-token ratio (unique words / total words) for vocabulary diversity.
    - Average word length.
    - Most frequent words (excluding stopwords) — used for display, not scoring.
    - Combine into a sub-score out of 20.

  LEVEL 3 — Keyword Match (30 pts) — HIGHEST WEIGHT
    - Compare tokenized candidate text against tokenized reference text 
      (position description for secretary mode / club description for 
      student mode).
    - Use TF-IDF or simple cosine similarity (scikit-learn) between the two 
      token sets, OR keyword-overlap percentage — pick ONE method and 
      document why in the docstring.
    - This is the core "fit" signal, so weight it the most (30/100).

  LEVEL 4 — Readability (15 pts)
    - Use the `textstat` library (Flesch Reading Ease or similar).
    - Score based on how clear/well-written the content is — no jargon-soup, 
      no unreadable walls of text.

  LEVEL 5 — Parts of Speech Analysis (25 pts)
    - POS tag the text (nltk.pos_tag or spacy).
    - Score based on a healthy ratio of action verbs / nouns (signals 
      concrete achievements: "built", "led", "designed" vs vague filler).
    - Explain the POS scoring rubric explicitly in comments since this is 
      the most subjective level.

Total = sum of all 5 sub-scores = /100. 
`scoring.py` should expose one function: 
    calculate_score(candidate_text, reference_text, language_override=None) 
    -> {"total": int, "breakdown": {level1: {...}, level2: {...}, ...}}

════════════════════════════════════════
4. SECRETARY MODULE (secretary/evaluator.py)
════════════════════════════════════════
class SecretaryEvaluator:
    - __init__(self, position_description: str)
    - evaluate_student(self, github_url: str, portfolio_url: str) -> dict
        1. Scrape both URLs via morphscrapper.scrape_text
        2. Concatenate scraped text into one "candidate_text"
        3. Run tokenizer.calculate_score(candidate_text, self.position_description)
        4. Return {"score": int, "breakdown": {...}, "recommendation": 
           "RECRUIT" if score >= threshold else "REVIEW" if score >= lower_threshold 
           else "IGNORE"}
    - Make thresholds configurable (default: >=70 RECRUIT, 40-69 REVIEW, <40 IGNORE)

════════════════════════════════════════
5. STUDENT MODULE (student/evaluator.py)
════════════════════════════════════════
class StudentEvaluator:
    - __init__(self, club_website_url: str)
        - Scrape the club site ONCE on init to get club_description (events, 
          past activities) — cache it, don't rescrape on every evaluate call.
    - evaluate_fit(self, github_url: str, portfolio_url: str) -> dict
        - Same flow as secretary, mirrored: candidate_text vs club_description
        - Returns {"score": int, "breakdown": {...}, "recommendation": 
          "APPLY" if score >= threshold else "SKIP"}

════════════════════════════════════════
6. WEB UI — Neo-Brutalism, Flask, local server
════════════════════════════════════════
- Single Flask app (`clubmatch/web/app.py`), run via `clubmatch web` CLI command 
  or `python -m clubmatch.web.app`. Default: http://127.0.0.1:5000
- Landing page (index.html): two big blocky buttons — "I'm a Secretary" / 
  "I'm a Student" — routing to /secretary and /student.
- Secretary page: form for position description (textarea) + student GitHub 
  URL + portfolio URL → submit → results page showing score gauge, level-by-level 
  breakdown (5 bars/cards), recommendation badge (RECRUIT/REVIEW/IGNORE in 
  color-coded style).
- Student page: mirrors this for club URL + own GitHub/portfolio.
- Neo-Brutalism style guide for style.css:
    - Thick black borders (3-5px solid #000) on every card/button
    - Hard drop shadows (offset, no blur: box-shadow: 6px 6px 0px #000)
    - Bold, high-contrast flat colors (electric yellow #FFE100, hot pink 
      #FF3EA5, lime #C6FF00, bright blue as accents on white/off-white bg)
    - Thick, chunky sans-serif headings (e.g. Space Grotesk / Archivo Black, 
      fallback system-ui)
    - No rounded corners, no gradients, no subtle shadows
    - Buttons have visible :active press-down effect (shadow shrinks, 
      element shifts on click)
    - Raw/unpolished but intentional layout — asymmetry is fine
- Use vanilla JS (script.js) for form submission (fetch to Flask API endpoints 
  like POST /api/evaluate-student, POST /api/evaluate-fit returning JSON), no 
  React/build step needed — keep it simple and dependency-light.
- Show a loading state while scraping (can take a few seconds).
- Handle and display scraping errors clearly in the UI (e.g. "Could not reach 
  that URL — check it's public and try again").

════════════════════════════════════════
7. PACKAGING & DEPENDENCIES
════════════════════════════════════════
- pyproject.toml with dependencies: morphscrapper, flask, nltk (or spacy), 
  scikit-learn, textstat, langdetect
- Include a setup step / note in README to download nltk data 
  (punkt, averaged_perceptron_tagger, stopwords) similar to morphscrapper's 
  own post-install instructions.
- Provide a `clubmatch/cli.py` with at least: `clubmatch web` to launch the 
  dashboard.
- Include 2-3 example scripts in examples/ showing both Python API usage 
  and CLI web usage.
- Write unit tests (tests/) for the tokenizer engine using mock text (no 
  live scraping in tests — mock morphscrapper's scrape_text so tests are 
  fast and don't hit the network).

════════════════════════════════════════
8. CODE STYLE REQUIREMENTS
════════════════════════════════════════
- Every module starts with a short comment block explaining its purpose.
- Every public function/class has a docstring: purpose, args, returns, 
  and a short "why" if the logic isn't obvious (especially scoring formulas).
- Prefer explicit, readable code over compact tricks — this should be easy 
  for a student-level Python reader to follow and extend.
- Add inline comments at each of the 5 tokenization levels explaining the 
  scoring formula in plain English before the code.

Deliver the full package source tree, ready to `pip install -e .` and run 
`clubmatch web` locally.