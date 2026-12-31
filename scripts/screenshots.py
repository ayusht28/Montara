#!/usr/bin/env python3
"""Screenshots of the real app with the real model, for the report and slides: python scripts/screenshots.py

It uses a temporary memory file, made-up messages, and never the user's own memories.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright  # noqa: E402
from verify_all import ROOT, Server  # noqa: E402

MESSAGES = (
    ("I started a new job as a pharmacist at the city hospital in Pune.", "2026-03-02T09:00:00"),
    ("My sister Meena is getting married in Jaipur next February.", "2026-04-11T18:30:00"),
    ("Haha okay, talk to you later!", "2026-04-11T18:32:00"),
    ("I adopted a grey kitten called Bruno last Saturday.", "2026-06-20T10:15:00"),
    ("I am allergic to peanuts, so I always check the label.", "2026-08-05T13:00:00"),
)
PAGES = ("chat", "timeline", "vault", "distillation", "safety")


def main() -> int:
    folder = ROOT / "docs/screenshots"
    folder.mkdir(parents=True, exist_ok=True)
    with Server() as api, sync_playwright() as play:
        for text, when in MESSAGES:
            reply = api.call("POST", "/api/messages", {"text": text, "source": "user", "timestamp": when})
            print(f"{reply['decision']:10} {reply['keep']:.3f} (limit {reply['keep_threshold']:.3f}) {text}")
        browser = play.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2)
        for name in PAGES:
            page.goto("about:blank")
            page.goto(f"{api.url}/#/{name}")
            page.wait_for_selector("h1")
            page.wait_for_load_state("networkidle")
            if name == "chat":
                box = page.locator("textarea").first
                for text in ("My new flat is near the river and has a small balcony.", "Where do I work?"):
                    box.fill(text)
                    box.press("Enter")
                    page.wait_for_function(
                        "text => document.body.innerText.includes(text)"
                        " && !document.querySelector('[aria-busy=true]')",
                        arg=text,
                        timeout=120_000,
                    )
                    page.wait_for_timeout(8000)
            page.wait_for_timeout(500)
            page.screenshot(path=folder / f"{name}.png")
            if name == "distillation":  # the page is long: a second picture shows the results
                page.locator("#quality").evaluate("node => node.scrollIntoView()")
                page.wait_for_timeout(300)
                page.screenshot(path=folder / "distillation_results.png")
        browser.close()
    print(f"saved {len(PAGES) + 1} screenshots in {folder.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
