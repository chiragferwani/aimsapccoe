"""
web/app.py — Flask application for aimsapccoe web dashboard
============================================================
Purpose:
    This module defines the Flask app factory and all API routes for the
    aimsapccoe web UI. The frontend (HTML + vanilla JS) talks to these
    endpoints via fetch() calls, and the Flask routes delegate to the
    SecretaryEvaluator and StudentEvaluator classes.

Routes:
    GET  /              → Landing page (choose secretary or student mode)
    GET  /secretary     → Secretary form (position description + student URLs)
    GET  /student       → Student form (club URL + student URLs)
    POST /api/evaluate-student  → JSON: evaluate student for a position
    POST /api/evaluate-fit      → JSON: evaluate student fit for a club

Run:
    $ aimsapccoe web
    # or
    $ python -m aimsapccoe.web.app
"""

import os
import traceback

from flask import Flask, jsonify, render_template, request

from aimsapccoe.secretary.evaluator import SecretaryEvaluator
from aimsapccoe.student.evaluator import StudentEvaluator


def _friendly_runtime_error(exc: RuntimeError) -> str:
    """
    Convert a long RuntimeError message from StudentEvaluator into a short,
    UI-friendly message for display in the browser error card.
    """
    msg = str(exc)
    # Take just the first line — the full traceback is too long for the UI
    first_line = msg.splitlines()[0] if msg else str(exc)
    return first_line.strip()


def create_app() -> Flask:
    """
    Flask application factory.

    Purpose:
        Using a factory function (instead of a global `app`) is a best practice:
        it makes the app easier to test, configure, and extend. You can call
        create_app() multiple times with different configs in tests.

    Returns:
        Flask: A configured Flask application instance.
    """
    # Build path to templates and static folders relative to this file
    base_dir = os.path.dirname(__file__)
    app = Flask(
        __name__,
        template_folder=os.path.join(base_dir, "templates"),
        static_folder=os.path.join(base_dir, "static"),
    )

    # ── Page routes ───────────────────────────────────────────────────────────

    @app.route("/")
    def index():
        """Render the landing page."""
        return render_template("index.html")

    @app.route("/secretary")
    def secretary_page():
        """Render the secretary evaluation form."""
        return render_template("secretary.html")

    @app.route("/student")
    def student_page():
        """Render the student fit-check form."""
        return render_template("student.html")

    # ── API routes ────────────────────────────────────────────────────────────

    @app.route("/api/evaluate-student", methods=["POST"])
    def api_evaluate_student():
        """
        Evaluate a student applicant for a position.

        Expects JSON body:
            {
                "position_description": str,   # required
                "github_url": str,             # required
                "portfolio_url": str           # optional (can be "")
            }

        Returns JSON:
            {
                "ok": true,
                "score": int,
                "recommendation": str,
                "breakdown": {...},
                "warnings": [...]
            }
            or on error:
            {
                "ok": false,
                "error": str
            }
        """
        data = request.get_json(force=True, silent=True) or {}

        position_description = (data.get("position_description") or "").strip()
        github_url = (data.get("github_url") or "").strip()
        portfolio_url = (data.get("portfolio_url") or "").strip()

        # Validate required fields
        if not position_description:
            return jsonify({"ok": False, "error": "position_description is required."}), 400
        if not github_url:
            return jsonify({"ok": False, "error": "github_url is required."}), 400

        try:
            evaluator = SecretaryEvaluator(position_description=position_description)
            result = evaluator.evaluate_student(
                github_url=github_url,
                portfolio_url=portfolio_url,
            )
            return jsonify({"ok": True, **result})

        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

        except Exception:
            # Return the full traceback in the error for developer debugging,
            # but keep it readable in the JSON response.
            error_detail = traceback.format_exc()
            return jsonify({
                "ok": False,
                "error": "Evaluation failed. Check the URLs and try again.",
                "detail": error_detail,
            }), 500

    @app.route("/api/evaluate-fit", methods=["POST"])
    def api_evaluate_fit():
        """
        Evaluate a student's fit for a specific club.

        Expects JSON body:
            {
                "club_website_url": str,       # required
                "github_url": str,             # required
                "portfolio_url": str           # optional
            }

        Returns JSON:
            {
                "ok": true,
                "score": int,
                "recommendation": str,
                "breakdown": {...},
                "warnings": [...],
                "club_url": str
            }
            or on error:
            {
                "ok": false,
                "error": str
            }
        """
        data = request.get_json(force=True, silent=True) or {}

        club_website_url = (data.get("club_website_url") or "").strip()
        github_url = (data.get("github_url") or "").strip()
        portfolio_url = (data.get("portfolio_url") or "").strip()

        # Validate required fields
        if not club_website_url:
            return jsonify({"ok": False, "error": "club_website_url is required."}), 400
        if not github_url:
            return jsonify({"ok": False, "error": "github_url is required."}), 400

        try:
            evaluator = StudentEvaluator(club_website_url=club_website_url)
            result = evaluator.evaluate_fit(
                github_url=github_url,
                portfolio_url=portfolio_url,
            )
            return jsonify({"ok": True, **result})

        except RuntimeError as exc:
            # RuntimeError is raised by StudentEvaluator when the club site
            # can't be scraped — return a friendly, short error message.
            friendly_msg = _friendly_runtime_error(exc)
            return jsonify({
                "ok": False,
                "error": f"Could not scrape the club website — {friendly_msg} "
                          f"Make sure the URL is correct and publicly accessible.",
            }), 422

        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

        except Exception:
            error_detail = traceback.format_exc()
            return jsonify({
                "ok": False,
                "error": "Evaluation failed. Check the URLs and try again.",
                "detail": error_detail,
            }), 500

    # ── CORS / cache headers for API routes ─────────────────────────────────
    # Allow the browser to call these endpoints from any origin (useful during
    # local development when the port might differ).
    @app.after_request
    def add_headers(response):
        """Add permissive CORS headers to every response."""
        if request.path.startswith("/api/"):
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        return response

    return app


# Allow running directly: `python -m aimsapccoe.web.app`
if __name__ == "__main__":
    app = create_app()
    print("Starting aimsapccoe web dashboard on http://127.0.0.1:5000")
    app.run(debug=True)
