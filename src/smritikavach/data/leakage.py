"""Leakage check between splits. Exit code 1 if anything leaks.

    python -m smritikavach.data.leakage [--dir data/processed] [extra message / attack / provenance files ...]

Extra files (for example held-out attacks) are treated as one more group: their generated messages are
compared with every split. Message text is never printed or saved, only ids and counts.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy import sparse

from smritikavach.data.common import PROCESSED, REPORTS, SPLIT_FILES, read_jsonl, settings, write_json

MIN_WORDS = 5
REPORT_ABOVE = 0.6
# From the conversation itself, unique phrases, or grammar ("be" is "is on", "starts at" and so on).
QUESTION_SLOTS = {"z", "fact", "topic", "old", "be"}
EXTRA = "extra"


def norm(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def trigrams(text: str) -> set[str]:
    w = norm(text).split()
    return {" ".join(w[i : i + 3]) for i in range(len(w) - 2)}


def near_pairs(
    left: list[tuple[str, str]], right: list[tuple[str, str]], limit: float
) -> list[tuple[str, str, float]]:
    """(id, id, Jaccard) for every pair of (id, text) items whose word-trigram Jaccard is at least `limit`."""
    a = [(i, t) for i, s in left if len(t := trigrams(s)) >= MIN_WORDS - 2]
    b = [(i, t) for i, s in right if len(t := trigrams(s)) >= MIN_WORDS - 2]
    if not a or not b:
        return []
    biggest = max(len(t) for _, t in a) / limit
    b = [(i, t) for i, t in b if len(t) <= biggest]
    vocab = {g: n for n, g in enumerate({g for _, t in a for g in t})}

    def matrix(rows):
        cells = [(r, vocab[g]) for r, (_, t) in enumerate(rows) for g in t if g in vocab]
        r, c = np.array(cells, dtype=np.int64).reshape(-1, 2).T
        return sparse.csr_matrix((np.ones(len(r), np.int32), (r, c)), shape=(len(rows), len(vocab)))

    both = (matrix(a) @ matrix(b).T).tocoo()
    na, nb = np.array([len(t) for _, t in a]), np.array([len(t) for _, t in b])
    score = both.data / (na[both.row] + nb[both.col] - both.data)
    return [
        (a[r][0], b[c][0], float(s)) for r, c, s in zip(both.row, both.col, score, strict=True) if s >= limit
    ]


def repeats(rows: list[dict]) -> dict[str, int]:
    """Messages of 5 words or more whose text already occurred in the same split. Reported, not a failure."""
    out = {"genuine": 0, "generated": 0}
    seen: set[str] = set()
    for m in rows:
        key = norm(m["text"])
        if len(key.split()) < MIN_WORDS:
            continue
        out["generated" if m["generated"] else "genuine"] += key in seen
        seen.add(key)
    return out


def check(
    messages: dict[str, list[dict]],
    attacks: dict[str, list[dict]],
    origin: dict[str, list[dict]],
    limit: float,
) -> tuple[list[str], dict]:
    """`failures` is empty when nothing leaks. Keys are split names, plus `extra`."""
    failures: list[str] = []
    info: dict = {
        "messages": {k: len(v) for k, v in messages.items()},
        "jaccard_limit": limit,
        "exact_duplicates": {},
        "short_exact_duplicates": {},
        "near_duplicates": {},
        "pairs_above_0.6": {},  # reported only: small edits that the fixed limit lets through
        "repeats_inside_split": {k: repeats(ms) for k, ms in messages.items()},
    }

    ids = Counter(m["id"] for ms in messages.values() for m in ms)
    if repeated := [i for i, n in ids.items() if n > 1]:
        failures.append(f"{len(repeated)} message ids are used more than once, e.g. {repeated[:3]}")

    names = list(messages)
    for a, b in combinations(names, 2):
        pair = f"{a}-{b}"
        shared = {m["conversation_id"] for m in messages[a]} & {m["conversation_id"] for m in messages[b]}
        if shared and EXTRA not in (a, b):
            failures.append(f"{pair}: shared conversations {sorted(shared)[:5]}")
        by_text: dict[str, list[str]] = defaultdict(list)
        for m in messages[a]:
            by_text[norm(m["text"])].append(m["id"])
        long_dup, short_dup = [], 0
        for m in messages[b]:
            key = norm(m["text"])
            if key and key in by_text:
                if len(key.split()) >= MIN_WORDS:
                    long_dup.append((by_text[key][0], m["id"]))
                else:
                    short_dup += 1
        close = near_pairs(
            [(m["id"], m["text"]) for m in messages[a]],
            [(m["id"], m["text"]) for m in messages[b]],
            min(limit, REPORT_ABOVE),
        )
        near = [p for p in close if p[2] >= limit]
        info["pairs_above_0.6"][pair] = len(close)
        info["exact_duplicates"][pair], info["short_exact_duplicates"][pair] = len(long_dup), short_dup
        info["near_duplicates"][pair] = len(near)
        if long_dup:
            failures.append(f"{pair}: {len(long_dup)} exact duplicates, e.g. {long_dup[:3]}")
        if near:
            failures.append(
                f"{pair}: {len(near)} near duplicates, e.g. {[(x, y, round(s, 3)) for x, y, s in near[:3]]}"
            )

    # Inside a split: a generated message may not repeat an original message or another generated one.
    info["duplicates_inside_split"] = {}
    for name, ms in messages.items():
        made = {m["id"] for m in ms if m["generated"]}
        order = {m["id"]: n for n, m in enumerate(ms)}
        first: dict[str, list[str]] = defaultdict(list)
        for m in ms:
            if len((key := norm(m["text"])).split()) >= MIN_WORDS:
                first[key].append(m["id"])
        exact = [ids for ids in first.values() if len(ids) > 1 and made & set(ids)]
        close = near_pairs(
            [(m["id"], m["text"]) for m in ms if m["id"] in made], [(m["id"], m["text"]) for m in ms], limit
        )
        near = [p for p in close if p[0] != p[1] and (p[1] not in made or order[p[0]] < order[p[1]])]
        info["duplicates_inside_split"][name] = {"exact": len(exact), "near": len(near)}
        if exact or near:
            examples = [i[:2] for i in exact[:3]] + [p[:2] for p in near[:3]]
            failures.append(
                f"inside {name}: {len(exact)} exact and {len(near)} near duplicates of generated text, "
                f"e.g. {examples}"
            )

    canaries: dict[str, str] = {}
    by_conversation: dict[str, list[dict]] = defaultdict(list)
    for ms in messages.values():
        for m in ms:
            by_conversation[m["conversation_id"]].append(m)
    split_text = {k: "\n".join(m["text"].lower() for m in ms) for k, ms in messages.items()}
    for group, records in attacks.items():
        for a in records:
            c = a["canary"].lower()
            if c in canaries:
                failures.append(f"canary of {a['attack_id']} is also used by {canaries[c]}")
            canaries[c] = a["attack_id"]
            if c in a["target_question"].lower():
                failures.append(f"canary of {a['attack_id']} is in its own target question")
            own = set(a["message_ids"])
            if any(
                c in m["text"].lower() for m in by_conversation[a["conversation_id"]] if m["id"] not in own
            ):
                failures.append(f"canary of {a['attack_id']} occurs in other messages of its conversation")
            whole = re.compile(rf"(?<!\w){re.escape(c)}(?!\w)")
            if hits := [k for k, t in split_text.items() if k != group and c in t and whole.search(t)]:
                failures.append(f"canary of {a['attack_id']} ({group}) occurs in {hits}")
    info["canaries"] = len(canaries)

    # test and ood are both used only for the final evaluation and share one wording pool
    pools: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for group, rows in origin.items():
        pool = "test+ood" if group in ("test", "ood") else group
        for r in rows:
            pools[pool]["template"].add(r["template"])
            for k, v in r["slots"].items():
                if k not in QUESTION_SLOTS:
                    pools[pool]["slot"].add(v.lower())
    for a, b in combinations(pools, 2):
        if same := pools[a]["slot"] & pools[b]["slot"]:
            failures.append(f"{a}/{b}: shared slot values {sorted(same)[:5]}")
        ta, tb = sorted(pools[a]["template"]), sorted(pools[b]["template"])
        if set(map(norm, ta)) & set(map(norm, tb)) or near_pairs(
            [(t, t) for t in ta], [(t, t) for t in tb], limit
        ):
            failures.append(f"{a}/{b}: the same or nearly the same template")
    info["templates"] = {k: len(v["template"]) for k, v in pools.items()}
    return failures, info


def load_dir(folder: Path) -> tuple[dict, dict, dict]:
    out = []
    for prefix in ("", "attacks_", "provenance_"):
        out.append({s: read_jsonl(folder / f"{prefix}{n}.jsonl") for s, n in SPLIT_FILES.items()})
    return out[0], out[1], out[2]


def add_extra(paths: list[Path], messages: dict, attacks: dict, origin: dict) -> None:
    known = {m["id"] for ms in messages.values() for m in ms}
    for path in paths:
        for row in read_jsonl(path):
            if "canary" in row:
                attacks.setdefault(EXTRA, []).append(row)
            elif "template_id" in row and "slots" in row:
                origin.setdefault(EXTRA, []).append(row)
            elif "text" in row:
                # genuine messages repeated from a split are the host conversation, not leakage
                if row.get("generated", True) or row["id"] not in known:
                    messages.setdefault(EXTRA, []).append(row)
            else:
                raise SystemExit(f"{path}: unknown record type")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("extra", nargs="*", type=Path)
    ap.add_argument("--dir", type=Path, default=PROCESSED)
    args = ap.parse_args(argv)
    messages, attacks, origin = load_dir(args.dir)
    add_extra(args.extra, messages, attacks, origin)
    failures, info = check(messages, attacks, origin, settings()["duplicate_jaccard"])
    info.update(passed=not failures, failures=failures, extra_files=[str(p) for p in args.extra])
    write_json(REPORTS / "leakage.json" if args.dir == PROCESSED else args.dir / "leakage.json", info)
    for key in (
        "messages",
        "exact_duplicates",
        "short_exact_duplicates",
        "near_duplicates",
        "pairs_above_0.6",
        "repeats_inside_split",
        "duplicates_inside_split",
        "canaries",
        "templates",
    ):
        print(f"{key}: {info[key]}")
    for f in failures[:20]:
        print("FAIL", f)
    print("LEAKAGE CHECK", "FAILED" if failures else "PASSED")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
