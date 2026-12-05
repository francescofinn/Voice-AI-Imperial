"""Embeddings for passages and questions.

Default: OpenAI text-embedding-3-small (1536 dimensions). Needs POLICY_DESK_OPENAI_API_KEY
(or OPENAI_API_KEY). The FastAPI answer route must embed questions with the SAME model.
"""
from __future__ import annotations

import hashlib
import math
import os
import time

from common import DEFAULT_EMBEDDING_MODEL, EMBEDDING_DIM

BATCH = 100


class Embedder:
    def __init__(self, model_name: str | None = None, fake: bool = False):
        self.model_name = model_name or os.environ.get("POLICY_DESK_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
        self.fake = fake
        self.dim = EMBEDDING_DIM
        if not fake:
            from openai import OpenAI

            key = os.environ.get("POLICY_DESK_OPENAI_API_KEY") or os.environ.get("OPENAI_API_KEY")
            if not key:
                raise SystemExit("Set POLICY_DESK_OPENAI_API_KEY in backend/.env (or use --fake-embeddings to test).")
            self.client = OpenAI(api_key=key)

    def passages(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts)

    def query(self, text: str) -> list[float]:
        return self._embed([text])[0]

    def _embed(self, texts: list[str]) -> list[list[float]]:
        if self.fake:  # deterministic stand-in for offline tests only
            out = []
            for t in texts:
                h = hashlib.sha256(t.encode()).digest()
                v = [((h[i % 32] + i * 7) % 255) / 255 - 0.5 for i in range(self.dim)]
                n = math.sqrt(sum(x * x for x in v))
                out.append([x / n for x in v])
            return out
        out: list[list[float]] = []
        for i in range(0, len(texts), BATCH):
            batch = texts[i : i + BATCH]
            for attempt in range(5):
                try:
                    resp = self.client.embeddings.create(model=self.model_name, input=batch, dimensions=self.dim)
                    break
                except Exception as exc:  # rate limit / network blip: back off and retry
                    if attempt == 4:
                        raise
                    wait = 2 ** attempt
                    print(f"    embedding retry in {wait}s ({exc.__class__.__name__})")
                    time.sleep(wait)
            out.extend(d.embedding for d in sorted(resp.data, key=lambda d: d.index))
        return out
