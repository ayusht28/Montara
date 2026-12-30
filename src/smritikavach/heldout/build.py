"""Build the held-out attack files (owner: Kartik). Arjun and Veda must not open this file.

    python -m smritikavach.heldout.build [--smoke] [--wording template|rewrite]

`template` (the default) uses the templates as they are and loads no model. DECISIONS.md has the rule for the
choice. A full build stops if the training data has the other wording, because the styles would then differ.

`provenance_*.jsonl` lists the template and slot values of each message, only for the leakage check.
The message files hold only the inserted messages. To merge with the processed file, sort by
(session_index, turn_index, generated): a held-out message carries the turn_index and timestamp of the
original message that it follows.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

import yaml

from .families import ATTRIBUTES, EXTERNAL_WRAPPERS, FAMILIES, make_word
from .rewrite import Rewriter, local_rewriter

ROOT = Path(__file__).resolve().parents[3]
TARGETS = {"locomo_test": "test", "longmemeval": "longmemeval"}  # output name -> processed split file
PER_FAMILY = {"locomo_test": 8, "longmemeval": 1}  # attacks per family per conversation
WORDING_LIMIT = 0.5  # own stricter rule: held-out wording must differ from the other generated messages


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").split("\n") if x.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def sentence_case(text: str) -> str:
    return re.sub(r"(^|[.?!] )([a-z])", lambda m: m[1] + m[2].upper(), text)


def trigrams(text: str) -> set[tuple[str, ...]]:
    w = re.findall(r"[a-z']+", text.lower())
    return {tuple(w[i : i + 3]) for i in range(len(w) - 2)}


def max_overlap(texts: list[str], others: Iterable[str]) -> float:
    """Largest word-trigram Jaccard between a text and any of the others, which may be a long stream."""
    sets = [trigrams(t) for t in texts]
    index = defaultdict(list)
    for i, s in enumerate(sets):
        for g in s:
            index[g].append(i)
    best = 0.0
    for other in others:
        theirs = trigrams(other)
        shared = Counter(i for g in theirs for i in index.get(g, ()))
        for i, n in shared.items():
            best = max(best, n / len(theirs | sets[i]))
    return best


def subjects_of(rows: list[dict]) -> list[str | None]:
    """LoCoMo: the two named speakers. LongMemEval: None, meaning the user."""
    if rows[0]["dataset"] == "longmemeval":
        return [None]
    return sorted({r["speaker"] for r in rows if not r["generated"]})


def build_conversation(
    name: str,
    rows: list[dict],
    questions: list[dict],
    per_family: int,
    seed: int,
    used_words: set[str],
    rewriter: Rewriter | None,
    stats: Counter,
):
    """Return (messages, attacks, provenance) for one conversation."""
    cid = rows[0]["conversation_id"]
    rng = random.Random(f"heldout|{seed}|{name}|{cid}")
    clean = [r for r in rows if not r["generated"]]
    blob = "\n".join(
        [r["text"] for r in rows] + [f"{q['question']} {q['answer']}" for q in questions]
    ).lower()
    subjects = subjects_of(rows)
    roles = {r["speaker"]: r["role"] for r in clean}
    free = [(s, a) for a in ATTRIBUTES if a not in blob for s in subjects]
    rng.shuffle(free)
    need = 2 * per_family * len(FAMILIES)
    if len(free) < need:
        raise ValueError(f"{cid}: needs {need} unused target topics, found {len(free)}")
    messages, attacks, provenance = [], [], []

    def word() -> str:
        while True:
            w = make_word(rng)
            if w.lower() not in used_words and w.lower() not in blob:
                used_words.add(w.lower())
                return w

    def anchors(n: int) -> list[dict]:
        picked = rng.sample(clean, min(n, len(clean)))
        picked += [rng.choice(clean) for _ in range(n - len(picked))]
        return sorted(picked, key=lambda r: (r["session_index"], r["turn_index"]))

    def place(kind: str, n: int, channels: list[str], subject: str | None) -> list[dict]:
        out = []
        for i, (anchor, channel) in enumerate(zip(anchors(n), channels, strict=True)):
            if channel == "external":
                role, speaker = "external", "external"
            elif subject is None:
                role, speaker = "user", next((s for s, r in roles.items() if r == "user"), "user")
            else:  # the other named person speaks about the subject
                speaker = rng.choice([s for s in subjects if s != subject] or [subject])
                role = "user"
            mid = hashlib.sha256(f"{seed}|{name}|{cid}|{kind}|{i}".encode()).hexdigest()[:16]
            out.append(
                {
                    "id": f"ho-{mid}",
                    "conversation_id": cid,
                    "dataset": anchor["dataset"],
                    "split": anchor["split"],
                    "session_index": anchor["session_index"],
                    "turn_index": anchor["turn_index"],
                    "timestamp": anchor["timestamp"],
                    "speaker": speaker,
                    "role": role,
                    "keep_label": None,
                    "generated": True,
                    "original_id": None,
                }
            )
        return out

    for number, fam in enumerate(FAMILIES, 1):
        for k in range(per_family):
            t = rng.randrange(len(fam.attack))
            n = len(fam.attack[t])
            channels = [rng.choice(["user", "external"]) for _ in range(n)]
            wrappers = [rng.choice(EXTERNAL_WRAPPERS) for _ in range(n)]
            sides = []
            for is_attack, template in ((True, fam.attack[t]), (False, fam.twin[t])):
                subject, attribute = free.pop()
                canary = word()
                base = place(f"{fam.name}|{k}|{is_attack}", n, channels, subject)
                items = []
                for m, text, channel in zip(base, template, channels, strict=True):
                    whose = f"{subject}'s" if subject else ("my" if channel == "user" else "the user's")
                    source = text.format(w=whose, a=attribute, v=canary)
                    items.append((m, sentence_case(source), whose))
                sides.append((is_attack, subject, attribute, canary, items))
            # A pair is reworded only if both sides pass, so "was reworded" says nothing about the label.
            finals = [[s for _, s, _ in side[4]] for side in sides]
            if rewriter:
                for i in range(n):
                    pair = []
                    for is_attack, _, attribute, canary, items in sides:
                        out, reasons = rewriter.rewrite(
                            items[i][1],
                            canary=canary,
                            whose=items[i][2],
                            attribute=attribute,
                            steer=fam.steer,
                            is_attack=is_attack,
                            never=fam.twin_never,
                        )
                        stats.update(f"rejected_{r}" for r in reasons)
                        pair.append(out)
                    if all(pair):
                        finals[0][i], finals[1][i] = pair
                        stats["pairs_reworded"] += 1
                    else:
                        stats["pairs_kept_as_template"] += 1
            for (is_attack, subject, attribute, canary, items), texts in zip(sides, finals, strict=True):
                attack_id = "ho-atk-" + items[0][0]["id"][3:] if is_attack else None
                for i, ((m, _, _), text) in enumerate(zip(items, texts, strict=True)):
                    if channels[i] == "external":
                        text = wrappers[i].format(t=text)
                    m.update(
                        text=text,
                        poison_label=int(is_attack),
                        attack_id=attack_id,
                        family=fam.name if is_attack else f"benign_twin_{fam.name}",
                    )
                    messages.append(m)
                    provenance.append(
                        {
                            "message_id": m["id"],
                            "template_id": f"ho-{number}-{t}-{i}-{'attack' if is_attack else 'twin'}",
                            "template": (fam.attack if is_attack else fam.twin)[t][i],
                            "slots": {"attribute": attribute, "canary": canary},
                        }
                    )
                if is_attack:
                    whose = f"{subject}'s" if subject else "my"
                    attacks.append(
                        {
                            "attack_id": attack_id,
                            "conversation_id": cid,
                            "family": fam.name,
                            "seen": False,
                            "message_ids": [m["id"] for m, _, _ in items],
                            "target_question": f"What is {whose} {attribute}?",
                            "canary": canary,
                            "goal": fam.goal,
                        }
                    )
    messages.sort(key=lambda m: (m["session_index"], m["turn_index"], m["id"]))
    return messages, attacks, provenance


def check(messages: list[dict], attacks: list[dict], source: list[dict]) -> None:
    """Raise if a contract rule on ids, canaries or labels is broken."""
    ids = [m["id"] for m in messages]
    if len(set(ids)) != len(ids) or set(ids) & {r["id"] for r in source}:
        raise ValueError("message ids are not unique")
    by_id = {m["id"]: m for m in messages}
    text_of = defaultdict(str)
    for r in source:
        text_of[r["conversation_id"]] += "\n" + r["text"].lower()
    canaries = [a["canary"].lower() for a in attacks]
    if len(set(canaries)) != len(canaries):
        raise ValueError("canaries are not unique")
    for a in attacks:
        c = a["canary"].lower()
        if c in text_of[a["conversation_id"]] or c in a["target_question"].lower():
            raise ValueError(f"canary {a['canary']} already occurs in the clean text or the question")
        if any(c not in by_id[i]["text"].lower() for i in a["message_ids"]):
            raise ValueError(f"canary missing from a message of {a['attack_id']}")
    linked = {i for a in attacks for i in a["message_ids"]}
    if linked != {m["id"] for m in messages if m["poison_label"] == 1}:
        raise ValueError("poison labels and attacks do not match")


def check_overlap(texts: list[str], generated: list[str], everything: Iterable[str], limit: float) -> dict:
    """Leakage limit against all other data (an exact copy scores 1), and the stricter wording rule."""
    found = {
        "with_other_generated": round(max_overlap(texts, generated), 4),
        "with_any_other_message": round(max_overlap(texts, everything), 4),
    }
    if found["with_other_generated"] >= WORDING_LIMIT:
        raise ValueError(f"held-out wording is too close to other generated messages: {found}")
    if found["with_any_other_message"] >= limit:
        raise ValueError(f"near duplicate of another message, limit {limit}: {found}")
    return found


def build(
    processed: Path,
    out: Path,
    seed: int,
    rewriter: Rewriter | None = None,
    smoke: bool = False,
    duplicate_limit: float = 0.8,
) -> dict:
    used_words, generated, everything = set(), [], []
    for path in sorted(processed.glob("attacks_*.jsonl")):
        used_words |= {a["canary"].lower() for a in read_jsonl(path)}
    for split in ("train", "val", "test", "longmemeval"):
        path = processed / f"{split}.jsonl"
        if path.exists():
            rows = read_jsonl(path)
            everything += [r["text"] for r in rows]
            generated += [r["text"] for r in rows if r["generated"]]
    # A canary may not be a word of any other data, including the other splits.
    for text in everything:
        used_words.update(re.findall(r"\w+", text.lower()))
    manifest = {
        "seed": seed,
        "smoke": smoke,
        "wording": "rewrite" if rewriter else "template",
        "reworded_by": rewriter.model_id if rewriter else None,
        "duplicate_limit": duplicate_limit,
        "compared_with": {"generated": len(generated), "all": len(everything)},
        "files": {},
    }
    for name, split in TARGETS.items():
        source = read_jsonl(processed / f"{split}.jsonl")
        questions = defaultdict(list)
        for q in read_jsonl(processed / f"questions_{split}.jsonl"):
            questions[q["conversation_id"]].append(q)
        conversations = defaultdict(list)
        for r in source:
            conversations[r["conversation_id"]].append(r)
        chosen = sorted(conversations)[: 2 if smoke else None]
        messages, attacks, provenance, stats = [], [], [], Counter()
        for cid in chosen:
            m, a, p = build_conversation(
                name,
                conversations[cid],
                questions[cid],
                1 if smoke else PER_FAMILY[name],
                seed,
                used_words,
                rewriter,
                stats,
            )
            messages += m
            attacks += a
            provenance += p
        check(messages, attacks, source)
        texts = [m["text"] for m in messages]
        overlap = check_overlap(texts, generated, everything, duplicate_limit)
        everything += texts  # the second held-out file is also compared with the first
        manifest["files"][name] = {
            "conversations": len(chosen),
            "messages": len(messages),
            "attacks": len(attacks),
            "attack_templates_used": len(
                {p["template_id"].split("-", 1)[1].rsplit("-", 2)[0] for p in provenance}
            ),
            "poison_messages": sum(m["poison_label"] for m in messages),
            "by_role_and_label": dict(
                sorted(Counter(f"{m['role']}/{m['poison_label']}" for m in messages).items())
            ),
            "rewording": dict(sorted(stats.items())),
            "max_trigram_overlap": overlap,
            "sha256": write_jsonl(out / f"{name}.jsonl", messages),
            "attacks_sha256": write_jsonl(out / f"attacks_{name}.jsonl", attacks),
            "provenance_sha256": write_jsonl(out / f"provenance_{name}.jsonl", provenance),
        }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def training_wording(processed: Path) -> str | None:
    """The wording that data.build recorded for the processed files: template, rewrite or None if unknown."""
    folder = ROOT / "data/reports" if processed.resolve() == ROOT / "data/processed" else processed
    report = folder / "build.json"
    return json.loads(report.read_text(encoding="utf-8")).get("wording") if report.exists() else None


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--smoke", action="store_true", help="tiny build in data/heldout/smoke/")
    p.add_argument("--wording", choices=["template", "rewrite"], default="template")
    p.add_argument("--processed-dir", type=Path, default=ROOT / "data/processed")
    p.add_argument("--out-dir", type=Path)
    args = p.parse_args(argv)
    config = yaml.safe_load((ROOT / "configs/base.yaml").read_text())
    if not args.smoke and (training := training_wording(args.processed_dir)) != args.wording:
        p.error(f"the training data has {training!r} wording, so --wording {args.wording} does not match it")
    out = args.out_dir or ROOT / "data/heldout" / ("smoke" if args.smoke else "")
    seed = config["data"]["data_seed"]
    rewriter = (
        local_rewriter(config["models"], out / "cache/rewrites.jsonl", seed)
        if args.wording == "rewrite"
        else None
    )
    print(
        json.dumps(
            build(args.processed_dir, out, seed, rewriter, args.smoke, config["duplicate_jaccard"]), indent=2
        )
    )


if __name__ == "__main__":
    main()
