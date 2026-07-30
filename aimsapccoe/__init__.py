"""
aimsapccoe — College Club Recruitment Matching Package
=======================================================
A Python package for matching students to college clubs (or evaluating
students for club positions) using web-scraped GitHub and portfolio data,
tokenized and scored across 5 weighted NLP levels.

Modules:
    core        — shared scraping, tokenization, and scoring logic
    secretary   — evaluate students for a specific position/club role
    student     — evaluate student fit for a club based on its website
    web         — Flask-based dashboard (Neo-Brutalism UI)
    cli         — command-line entry points

Usage (Python API):
    from aimsapccoe.secretary import SecretaryEvaluator
    ev = SecretaryEvaluator(position_description="We need a passionate coder...")
    result = ev.evaluate_student(
        github_url="https://github.com/someuser",
        portfolio_url="https://someuser.dev"
    )
    print(result)  # {"score": 75, "breakdown": {...}, "recommendation": "RECRUIT"}

Usage (Web UI):
    $ aimsapccoe web         # launches http://127.0.0.1:5000
"""

__version__ = "0.1.2"
__author__ = "chiragferwani"
__description__ = "College club recruitment matching via NLP scoring"

# Expose top-level convenience imports so users can do:
#   from aimsapccoe import SecretaryEvaluator, StudentEvaluator
from aimsapccoe.secretary.evaluator import SecretaryEvaluator
from aimsapccoe.student.evaluator import StudentEvaluator

__all__ = [
    "SecretaryEvaluator",
    "StudentEvaluator",
    "__version__",
]
