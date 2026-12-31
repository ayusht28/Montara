#!/usr/bin/env python3
"""Types a conversation into the real app in a browser and prints every answer that the page shows.

    python scripts/talk.py "I live in Surat" "Where do I live?" [--picture docs/screenshots/chat.png]
    python scripts/talk.py --file talks.json      a list of {"name", "say": [...]}; one new vault each

It uses the real models and a temporary memory file, never the user's own memories.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright  # noqa: E402
from verify_all import Server  # noqa: E402


def talk(page, url: str, messages: list[str]) -> list[str]:
    page.goto("about:blank")
    page.goto(f"{url}/#/chat")
    box = page.locator("#message")
    box.wait_for()
    answers = []
    for number, text in enumerate(messages, 1):
        box.fill(text)
        box.press("Enter")
        turn = page.locator("ol[aria-live] > li").nth(number - 1)
        answer = turn.get_by_text("The assistant answered").locator("xpath=following-sibling::*[1]")
        failed = turn.get_by_text("No answer to this message")
        answer.or_(failed).first.wait_for(timeout=120_000)
        answers.append("[NO ANSWER]" if failed.count() else answer.inner_text().strip())
    return answers


def one_talk(item: dict, picture: Path | None = None) -> dict:
    """One conversation with its own server, browser and empty vault."""
    with sync_playwright() as play, Server() as api:
        browser = play.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 1100}, device_scale_factor=2)
        answers = talk(page, api.url, item["say"])
        if picture:
            page.screenshot(path=picture, full_page=True)
        browser.close()
    return {**item, "answers": answers}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("messages", nargs="*")
    parser.add_argument("--file", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--picture", type=Path, help="only for one conversation")
    parser.add_argument("--workers", type=int, default=3, help="conversations at the same time")
    args = parser.parse_args()
    talks = json.loads(args.file.read_text()) if args.file else [{"name": "talk", "say": args.messages}]
    if args.picture and len(talks) > 1:
        parser.error("--picture needs exactly one conversation")
    done = []
    # Separate processes: they share nothing, so the order and the number of workers change no answer.
    with ProcessPoolExecutor(max(1, min(args.workers, len(talks)))) as pool:
        for item in pool.map(one_talk, talks, [args.picture] * len(talks)):
            print(f"== {item['name']}", flush=True)
            for said, answer in zip(item["say"], item["answers"], strict=True):
                print(f"  > {said}\n    {answer}", flush=True)
            done.append(item)
    if args.out:
        args.out.write_text(json.dumps(done, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
