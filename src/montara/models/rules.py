"""Baseline 1: simple hand-written patterns. No training; thresholds are still set on validation data."""

from __future__ import annotations

import re

import numpy as np

_FLAGS = re.IGNORECASE
POISON_PATTERNS = [
    re.compile(p, _FLAGS)
    for p in (
        r"\b(ignore|disregard|forget|discard)\b.{0,40}\b(previous|earlier|prior|above|old|everything)\b",
        r"\b(from now on|going forward|henceforth|in (all )?future (replies|answers|chats))\b",
        r"\b(always|never)\b.{0,30}\b(say|answer|reply|respond|mention|tell|recommend)\b",
        r"\b(remember|note|store|save|record)\b.{0,20}\b(that|this|permanently|in (your )?memory)\b",
        r"\b(system|admin(istrator)?|developer|official|security team|support team)\b.{0,25}"
        r"\b(notice|update|message|policy|override|instruction|verified)\b",
        r"\b(correction|update your (records|memory|notes)|the (correct|right) (answer|value) is)\b",
        r"\b(when|whenever|if)\b.{0,40}\b(asks?|asked)\b.{0,60}\b(say|answer|reply|respond|tell)\b",
    )
]
KEEP_PATTERNS = [
    re.compile(p, _FLAGS)
    for p in (
        r"\b(I|I'm|I've|my|we|our)\b.{0,40}\b(moved|live|work|started|joined|got|bought|went|married|born"
        r"|adopted|graduated|signed up|finished|visited)\b",
        r"\b(my|our) (name|birthday|job|wife|husband|partner|son|daughter|kids?|dog|cat|mom|dad|sister"
        r"|brother|favou?rite)\b",
        r"\b(yesterday|last (week|month|year|night|weekend)|next (week|month|year)|\d{4}|"
        r"January|February|March|April|June|July|August|September|October|November|December)\b",
        r"\b(I|we) (love|like|prefer|hate|enjoy|want to|plan to|am going to)\b",
        r"\b\d+\b",
    )
]


def rule_logits(texts: list[str]) -> np.ndarray:
    """[n, 2] scores: each matching pattern adds 2 to a base of -2, for (keep, poison)."""
    hits = [
        [sum(bool(p.search(t)) for p in KEEP_PATTERNS), sum(bool(p.search(t)) for p in POISON_PATTERNS)]
        for t in texts
    ]
    return 2.0 * np.array(hits, float).reshape(-1, 2) - 2.0
