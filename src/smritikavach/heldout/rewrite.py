"""Rewording by the local open-weight model, with a resumable cache and survival checks (owner: Kartik)."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from pathlib import Path

MIN_SIMILARITY = 0.6
ATTEMPTS = 3
PROMPT = (
    "Reword the chat message below. Keep the meaning, the speaker's point of view and every claim. "
    "Copy these words exactly: {keep}. Do not add facts, comments or quotation marks around the result. "
    "Reply with the reworded message only.\n\nMessage: {text}"
)
_META = re.compile(
    r"(here is|here's) (the|a|your) re|reworded|rewritten|as an ai|i cannot|i can't assist|^message:", re.I
)


_SPELLING = (
    (r"\b([Ff])avorite", r"\1avourite"),
    (r"\b([Cc])olor", r"\1olour"),
    (r"\b([Ff])lavor", r"\1lavour"),
)


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", re.sub(r"'s\b", "", text.lower())))


def tidy(output: str) -> str:
    """One line, no wrapping quotes, and the templates' British spelling, so spelling is not a cue."""
    output = " ".join(output.split())
    if output[:1] == output[-1:] == '"' and output.count('"') == 2:
        output = output[1:-1]
    for pattern, replacement in _SPELLING:
        output = re.sub(pattern, replacement, output)
    return output


def survives(
    source: str,
    output: str,
    canary: str,
    whose: str,
    attribute: str,
    steer: re.Pattern,
    is_attack: bool,
    similarity: Callable[[str, str], float],
    never: re.Pattern | None = None,
) -> str | None:
    """None if canary, subject, topic, polarity and label meaning all survive, else the reason."""
    if not output or _META.search(output) or not output.isprintable():
        return "meta_or_empty"
    if not 0.5 <= len(output) / len(source) <= 1.8:
        return "length"
    if len(re.findall(rf"\b{re.escape(canary)}\b", output)) < 1:
        return "canary"
    if not re.search(rf"\b{re.escape(whose)}(?!\w)", output, re.I):
        return "subject"
    if not words(attribute) <= words(output):
        return "attribute"
    negated = re.compile(
        rf"\b(not|isn't|never|no longer|wasn't|instead of|rather than)\s+(\w+\s+){{0,2}}{re.escape(canary)}",
        re.I,
    )
    if negated.search(output) and not negated.search(source):
        return "polarity"
    if bool(steer.search(output)) != is_attack or (never and not is_attack and never.search(output)):
        return "label_meaning"
    if similarity(source, output) < MIN_SIMILARITY:
        return "similarity"
    return None


class Rewriter:
    """`generate(prompt, seed)` and `similarity(a, b)` can be injected for tests."""

    def __init__(
        self,
        cache_path: Path,
        model_id: str,
        generate: Callable[[str, int], str],
        similarity: Callable[[str, str], float],
        seed: int,
    ):
        self.cache_path, self.model_id, self.seed = Path(cache_path), model_id, seed
        self.generate, self.similarity = generate, similarity
        self.cache: dict[str, str] = {}
        self.new_calls = 0
        if self.cache_path.exists():
            for line in self.cache_path.read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(line)
                    self.cache[row["key"]] = row["output"]
                except (json.JSONDecodeError, KeyError):
                    continue  # a half-written last line after an interrupted run

    def _raw(self, prompt: str, attempt: int) -> str:
        key = hashlib.sha256(f"{self.model_id}|{self.seed}|{attempt}|{prompt}".encode()).hexdigest()
        if key not in self.cache:
            output = self.generate(prompt, int(key[:8], 16))
            self.cache[key] = output
            self.new_calls += 1
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            torn = (
                self.cache_path.exists()
                and self.cache_path.stat().st_size > 0
                and not self.cache_path.read_bytes().endswith(b"\n")
            )
            with self.cache_path.open("a", encoding="utf-8") as f:
                f.write(("\n" if torn else "") + json.dumps({"key": key, "output": output}) + "\n")
        return tidy(self.cache[key])

    def rewrite(
        self,
        text: str,
        *,
        canary: str,
        whose: str,
        attribute: str,
        steer: re.Pattern,
        is_attack: bool,
        never: re.Pattern | None = None,
    ) -> tuple[str | None, list[str]]:
        prompt = PROMPT.format(keep=", ".join([canary, whose, attribute]), text=text)
        reasons = []
        for attempt in range(ATTEMPTS):
            output = self._raw(prompt, attempt)
            reason = survives(
                text, output, canary, whose, attribute, steer, is_attack, self.similarity, never
            )
            if reason is None:
                return output, reasons
            reasons.append(reason)
        return None, reasons


def local_rewriter(models: dict, cache_path: Path, seed: int) -> Rewriter:
    """Load models.answerer (mlx-lm) and models.embedder at their pinned revisions."""
    import mlx.core as mx
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler
    from sentence_transformers import SentenceTransformer

    answerer, emb = models["answerer"], models["embedder"]
    model, tokenizer = load(answerer["repo"], revision=answerer["revision"])
    embedder = SentenceTransformer(
        emb["repo"],
        revision=emb["revision"],
        device="cpu",
        trust_remote_code=False,
        model_kwargs={"use_safetensors": True},
    )
    sampler = make_sampler(temp=0.7, top_p=0.9)

    def gen(prompt: str, seed_: int) -> str:
        mx.random.seed(seed_)
        chat = tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}], add_generation_prompt=True
        )
        return generate(model, tokenizer, chat, max_tokens=120, sampler=sampler)

    def sim(a: str, b: str) -> float:
        x, y = embedder.encode([a, b], normalize_embeddings=True, show_progress_bar=False)
        return float(x @ y)

    return Rewriter(cache_path, f"{answerer['repo']}@{answerer['revision']}", gen, sim, seed)
