"""
student/__init__.py — Student module for aimsapccoe
====================================================
Exposes StudentEvaluator: the class used by students to check how well their
own GitHub/portfolio aligns with a particular club they want to join.
"""

from aimsapccoe.student.evaluator import StudentEvaluator

__all__ = ["StudentEvaluator"]
