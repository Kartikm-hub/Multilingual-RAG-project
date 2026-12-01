"""Local passage verifier shared by the benchmark and Streamlit."""

import json
from pathlib import Path

import numpy as np


PASSAGE_LIMIT = 10
MAX_TOKENS = 64
ARTIFACT_PATH = Path(__file__).with_name("nomiracl_verifier.json")


def pair_features(question, passages):
    """Compare normalized embeddings while keeping per-dimension interactions."""
    product = passages * question
    return np.column_stack((np.abs(passages - question), product, product.sum(axis=1)))


def has_evidence(score, cutoff):
    return score is not None and score >= cutoff


class LocalEvidenceVerifier:
    def __init__(self, artifact_path=ARTIFACT_PATH):
        from sentence_transformers import SentenceTransformer

        artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
        self.encoder = SentenceTransformer(artifact["embedding_model"], local_files_only=True)
        self.encoder.max_seq_length = artifact["max_tokens"]
        self.weights = np.asarray(artifact["weights"])
        self.intercept = artifact["intercept"]
        self.cutoffs = artifact["cutoffs"]

    def verify(self, question, sources, language):
        sources = [source for source in sources if (source.get("text") or "").strip()][:PASSAGE_LIMIT]
        if not sources:
            return []
        vectors = self.encoder.encode([question, *(source["text"] for source in sources)],
                                      normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
        scores = pair_features(vectors[0], vectors[1:]) @ self.weights + self.intercept
        cutoff = self.cutoffs[language]
        accepted = [(float(score), source) for score, source in zip(scores, sources, strict=True) if has_evidence(score, cutoff)]
        accepted.sort(key=lambda pair: pair[0], reverse=True)
        return [source for _, source in accepted]
