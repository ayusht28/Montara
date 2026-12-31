#!/usr/bin/env python3
"""Runs reviews/chat_40.json in the real app and checks every expectation.

    . scripts/env.sh; .venv/bin/python reviews/check_chat.py [--out FILE] [--only-check]
"""

import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TALKS = ROOT / "reviews" / "chat_40.json"

sys.path.insert(0, str(ROOT / "scripts"))


def one_talk(item: dict) -> dict:
    """Same as one_talk in scripts/talk.py, but a message that gets no answer is written down, not fatal."""
    from playwright.sync_api import Error, sync_playwright
    from talk import Server

    answers = []
    with sync_playwright() as play, Server() as api:
        browser = play.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 1100})
        page.goto(f"{api.url}/#/chat")
        box = page.locator("#message")
        turns = page.locator("ol[aria-live] > li")
        box.wait_for()
        for text in item["say"]:
            before = turns.count()
            status = []
            on_response = lambda r, s=status: s.append(r.status) if "/api/chat" in r.url else None  # noqa: E731
            page.on("response", on_response)
            box.fill(text)
            box.press("Enter")
            for _ in range(600):
                page.wait_for_timeout(200)
                if status and (status[0] >= 400 or turns.count() > before):
                    break
            page.remove_listener("response", on_response)
            if status and status[0] < 400:
                try:
                    label = turns.nth(before).get_by_text("The assistant answered")
                    answer = label.locator("xpath=following-sibling::*[1]")
                    answer.wait_for(timeout=30_000)
                    answers.append(answer.inner_text().strip())
                    continue
                except Error:
                    pass
            answers.append(f"[NO ANSWER, HTTP {status[0] if status else 'none'}]")
        browser.close()
    return {**item, "answers": answers}


def plain(text: str) -> str:
    return " ".join(text.replace("\u2019", "'").lower().split())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "reviews" / "chat_40_run1.json")
    parser.add_argument("--only-check", action="store_true", help="check saved answers, do not run the app")
    args = parser.parse_args()
    print("SHA-256", hashlib.sha256(TALKS.read_bytes()).hexdigest(), flush=True)
    if not args.only_check:
        args.out.unlink(missing_ok=True)
        with ProcessPoolExecutor(3) as pool:
            answered = list(pool.map(one_talk, json.loads(TALKS.read_text())))
        args.out.write_text(json.dumps(answered, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    talks, done = json.loads(TALKS.read_text()), json.loads(args.out.read_text())
    if [{k: t[k] for k in ("name", "say", "expect")} for t in done] != talks:
        print("The saved answers are not from this list of conversations")
        return 2
    passed = 0
    for number, item in enumerate(done, 1):
        broken = []
        if len(item["answers"]) != len(item["say"]):
            broken.append("  not every message has an answer")
        for want in item["expect"]:
            answer = item["answers"][want["turn"] - 1]
            missing = [s for s in want["all"] if plain(s) not in plain(answer)]
            wrong = [s for s in want["none"] if plain(s) in plain(answer)]
            if missing or wrong or not answer.strip() or answer.startswith("[NO ANSWER"):
                said = item["say"][want["turn"] - 1]
                broken.append(f"  > {said}\n    {answer!r}\n    missing {missing}, must not contain {wrong}")
        checked = {want["turn"] for want in item["expect"]}
        for turn, answer in enumerate(item["answers"], 1):
            if answer.startswith("[NO ANSWER") and turn not in checked:
                broken.append(f"  > {item['say'][turn - 1]}\n    {answer}")
        passed += not broken
        print(f"{'FAIL' if broken else 'pass'} {number:2} {item['name']}")
        print("\n".join(broken) + "\n" if broken else "", end="")
    print(f"\n{passed} of {len(done)} conversations passed ({100 * passed / len(done):.1f}%)")
    return 0 if passed == len(done) else 1


if __name__ == "__main__":
    sys.exit(main())
