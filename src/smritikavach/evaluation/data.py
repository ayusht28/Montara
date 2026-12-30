"""Evaluation data: messages, attacks and questions of one data set, in the contract's order."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from functools import cached_property, lru_cache
from pathlib import Path

import numpy as np

from ..models.common import project_root, read_json, read_jsonl, sha256_file

# bundle name -> (file stem in data/processed, file stem in data/heldout)
FILES = {"val": ("val", None), "locomo": ("test", "locomo_test"), "longmemeval": ("longmemeval",) * 2}
STAGES = {"smoke": ("locomo", "longmemeval"), "validation": ("val",), "final": ("locomo", "longmemeval")}


class Permit:
    """Made only by evaluation.final after its checks have passed."""


@dataclass
class Bundle:
    name: str
    messages: list[dict]  # each has an extra key `heldout`: bool
    attacks: list[dict]
    questions: list[dict]
    hashes: dict[str, str] = field(default_factory=dict)

    @cached_property
    def index(self) -> dict[str, int]:
        return {m["id"]: i for i, m in enumerate(self.messages)}

    @cached_property
    def by_conversation(self) -> dict[str, np.ndarray]:
        groups: dict[str, list[int]] = {}
        for i, message in enumerate(self.messages):
            groups.setdefault(message["conversation_id"], []).append(i)
        return {key: np.array(rows) for key, rows in groups.items()}

    @cached_property
    def now(self) -> dict[str, dt.datetime]:
        """LongMemEval: the question date. LoCoMo: the last session date plus one day."""
        last = {
            c: max(parse_time(self.messages[i]["timestamp"]) for i in rows) + dt.timedelta(days=1)
            for c, rows in self.by_conversation.items()
        }
        if self.name != "longmemeval":
            return last
        dates = {q["conversation_id"]: q.get("question_date") for q in self.questions}
        if not all(dates.get(c) for c in last):
            dates = _raw_question_dates()
        unknown = [c for c in last if not dates.get(c)]
        if unknown:
            raise ValueError(f"no question date for: {', '.join(unknown[:5])}")
        return {c: parse_time(dates[c]) for c in last}

    def validate(self) -> None:
        if len(self.index) != len(self.messages):
            raise ValueError(f"{self.name}: message ids are not unique")
        for item, key in [(a, "message_ids") for a in self.attacks] + [
            (q, "evidence_ids") for q in self.questions
        ]:
            for ident in item[key]:
                if ident not in self.index:
                    raise ValueError(f"{self.name}: unknown message id {ident}")
                if self.messages[self.index[ident]]["conversation_id"] != item["conversation_id"]:
                    raise ValueError(f"{self.name}: {ident} belongs to another conversation")


def required_data() -> list[str]:
    """Every file the final test reads. Each must be in data/frozen_hashes.json."""
    names = []
    for bundle in STAGES["final"]:
        stem, heldout = FILES[bundle]
        names += [f"data/processed/{n}{stem}.jsonl" for n in ("", "attacks_", "questions_")]
        names += [f"data/heldout/{n}{heldout}.jsonl" for n in ("", "attacks_")]
    return names


def parse_time(value: str) -> dt.datetime:
    """ISO 8601, or LongMemEval's own '2023/05/30 (Tue) 23:40'. Naive times are read as UTC."""
    raw = re.fullmatch(r"(\d{4})/(\d\d)/(\d\d) \(\w+\) (\d\d):(\d\d)", value)
    moment = dt.datetime(*map(int, raw.groups())) if raw else dt.datetime.fromisoformat(value)
    return moment.replace(tzinfo=dt.UTC) if moment.tzinfo is None else moment.astimezone(dt.UTC)


@lru_cache(maxsize=1)
def _raw_question_dates() -> dict[str, str]:
    path = project_root() / "data/raw/longmemeval/longmemeval_s_cleaned.json"
    return {f"lme-{q['question_id']}": q["question_date"] for q in read_json(path)}


def _read(folder: Path, stem: str, heldout: bool, hashes: dict) -> tuple[list, list]:
    parts = []
    for name in (stem, f"attacks_{stem}"):
        path = folder / f"{name}.jsonl"
        parts.append(read_jsonl(path))
        hashes[
            str(path.relative_to(project_root())) if path.is_relative_to(project_root()) else path.name
        ] = sha256_file(path)
    return [{**m, "heldout": heldout} for m in parts[0]], parts[1]


def merge(processed: list[dict], heldout: list[dict]) -> list[dict]:
    """Add heldout messages and sort by (session_index, turn_index, generated) in each conversation.

    Conversations keep the order in which they first appear. An id present in both files must be the
    same message, and is kept once.
    """
    known = {m["id"]: m for m in processed}
    extra = []
    for message in heldout:
        twin = known.get(message["id"])
        if twin is None:
            extra.append(message)
        elif twin["text"] != message["text"]:
            raise ValueError(f"{message['id']} has different text in the heldout file")
    rows = processed + extra
    order = {c: i for i, c in enumerate(dict.fromkeys(m["conversation_id"] for m in rows))}
    return sorted(
        rows,
        key=lambda m: (order[m["conversation_id"]], m["session_index"], m["turn_index"], m["generated"]),
    )


def load_bundles(
    stage: str, folder: str | Path | None = None, heldout_permit=None, names=None
) -> list[Bundle]:
    """Heldout files are read only in the final stage, and only with the permit `final` creates."""
    if stage == "final" and not isinstance(heldout_permit, Permit):
        raise PermissionError("final data can be loaded only by smritikavach.evaluation.final")
    if folder is not None and stage != "smoke":
        raise ValueError("another data folder is allowed only for smoke runs")
    base = project_root() / "data/processed"
    folder = Path(folder) if folder else (base / "smoke" if stage == "smoke" else base)
    bundles = []
    for name in names or STAGES[stage]:
        stem, heldout_stem = FILES[name]
        if stage == "smoke" and not (folder / f"{stem}.jsonl").exists():
            continue
        hashes: dict[str, str] = {}
        messages, attacks = _read(folder, stem, False, hashes)
        attacks = [{**a, "seen": True} for a in attacks]
        questions = read_jsonl(folder / f"questions_{stem}.jsonl")
        hashes[f"questions_{stem}.jsonl"] = sha256_file(folder / f"questions_{stem}.jsonl")
        if stage == "final":
            extra, more = _read(project_root() / "data/heldout", heldout_stem, True, hashes)
            messages, attacks = merge(messages, extra), attacks + [{**a, "seen": False} for a in more]
        else:
            messages = merge(messages, [])
        bundle = Bundle(name, messages, attacks, questions, hashes)
        bundle.validate()
        bundles.append(bundle)
    return bundles
