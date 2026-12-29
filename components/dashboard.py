"""Backwards-compatible Dashboard module delegating to the redesigned Home page."""

from components.home import render_home


def render_dashboard() -> None:
    render_home()
