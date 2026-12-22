"""Optional, strictly offline MiniLM ranking with a bounded in-memory cache."""
from functools import lru_cache
from importlib.util import find_spec
import logging
import os
from pathlib import Path
import threading

_ROOT = Path.home()/".cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L12-v2/snapshots"
MODEL = next(_ROOT.glob("*/model.safetensors"), None)
_lock = threading.Lock()
_failed = False


def available():
    return (MODEL is not None and not _failed and os.getenv("BLUEPRINT_SEMANTIC", "1") != "0"
            and all(find_spec(m) is not None for m in ("transformers", "torch", "safetensors")))


@lru_cache(maxsize=1)
def model():
    import torch
    from transformers import AutoModel, AutoTokenizer
    torch.set_num_threads(min(3, torch.get_num_threads()))
    tokenizer = AutoTokenizer.from_pretrained(MODEL.parent, local_files_only=True)
    encoder = AutoModel.from_pretrained(MODEL.parent, local_files_only=True, use_safetensors=True)
    return torch, tokenizer, encoder.eval()


@lru_cache(maxsize=256)
def vector(text):
    torch, tokenizer, encoder = model()
    inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=160)
    with torch.inference_mode():
        pooled = encoder(**inputs).last_hidden_state.mean(1)
        return torch.nn.functional.normalize(pooled)[0]


def rerank(terms, hits, candidates):
    global _failed
    if not available() or not terms or not candidates:
        return hits, False
    try:
        with _lock:
            query = vector(" ".join(terms))
            lexical = {row["rowid"]: i for i, row in enumerate(hits)}
            ranked = []
            for row in candidates:
                score = float(query @ vector(row["body"]))
                position = lexical.get(row["rowid"])
                if position is None and score < .53:
                    continue
                if position is not None:
                    score += .28/(1+position*.1)
                ranked.append((score, row))
            return [row for _, row in sorted(ranked, key=lambda x: -x[0])], True
    except Exception:
        logging.warning("Local encoder unavailable, using keyword retrieval", exc_info=True)
        _failed = True
        return hits, False
