"""Static HTML loader for the ai-orchestrator v0.3.0 local web dashboard (zero dependencies)."""

from __future__ import annotations

import html as html_lib
from importlib import resources


def load_static_asset(filename: str) -> bytes:
    """Load a bundled static frontend asset from ai_orchestrator.static."""
    asset = resources.files("ai_orchestrator.static").joinpath(filename)
    return asset.read_bytes()


def render_dashboard_html(session_token: str) -> str:
    """Render index.html with the per-session CSRF token injected safely into a meta tag."""
    template = load_static_asset("index.html").decode("utf-8")
    return template.replace("__SESSION_TOKEN__", html_lib.escape(session_token, quote=True))
