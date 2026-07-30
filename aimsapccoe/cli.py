"""
cli.py — Command-line entry point for aimsapccoe
=================================================
Purpose:
    Provides the `aimsapccoe` command-line interface. Currently supports:

        aimsapccoe web          — launch the web dashboard on localhost:5000

    Future commands could include:
        aimsapccoe score        — score from command line arguments
        aimsapccoe batch        — score a CSV of applicants

Usage:
    $ aimsapccoe web
    $ aimsapccoe web --port 8080
    $ aimsapccoe web --host 0.0.0.0
"""

import argparse
import sys


def _cmd_web(args):
    """
    Launch the aimsapccoe web dashboard.

    Args:
        args: Parsed argparse namespace with .host and .port attributes.
    """
    # Import Flask app here (not at module level) so `aimsapccoe` CLI commands
    # that don't use the web UI don't pay the Flask import cost.
    from aimsapccoe.web.app import create_app

    app = create_app()
    print(f"\n🚀  aimsapccoe web dashboard starting...")
    print(f"    URL: http://{args.host}:{args.port}")
    print(f"    Press Ctrl+C to stop.\n")

    app.run(host=args.host, port=args.port, debug=args.debug)


def main():
    """
    Main entry point for the `aimsapccoe` CLI command.

    Parses arguments and dispatches to the appropriate sub-command handler.
    Registered in pyproject.toml under [project.scripts].
    """
    parser = argparse.ArgumentParser(
        prog="aimsapccoe",
        description="aimsapccoe — College Club Recruitment Matching via NLP",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  aimsapccoe web                  # launch on http://127.0.0.1:5000\n"
            "  aimsapccoe web --port 8080      # use a different port\n"
            "  aimsapccoe web --host 0.0.0.0   # expose on all interfaces\n"
        ),
    )

    subparsers = parser.add_subparsers(dest="command", metavar="<command>")
    subparsers.required = True

    # ── `aimsapccoe web` sub-command ──────────────────────────────────────────
    web_parser = subparsers.add_parser(
        "web",
        help="Launch the aimsapccoe web dashboard (Neo-Brutalism UI)",
        description=(
            "Start the local Flask web server. Open http://127.0.0.1:5000 in "
            "your browser to use the dashboard."
        ),
    )
    web_parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host to bind the server to. Default: 127.0.0.1",
    )
    web_parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="Port to run the server on. Default: 5000",
    )
    web_parser.add_argument(
        "--debug",
        action="store_true",
        default=False,
        help="Enable Flask debug mode (auto-reloads on code changes).",
    )
    web_parser.set_defaults(func=_cmd_web)

    # Parse and dispatch
    args = parser.parse_args()
    try:
        args.func(args)
    except KeyboardInterrupt:
        print("\n\nStopped.")
        sys.exit(0)


if __name__ == "__main__":
    main()
