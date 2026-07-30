"""
secretary/__init__.py — Secretary module for aimsapccoe
=======================================================
Exposes SecretaryEvaluator: the class used by club secretaries / recruiters
to evaluate student applicants against a specific position description.
"""

from aimsapccoe.secretary.evaluator import SecretaryEvaluator

__all__ = ["SecretaryEvaluator"]
