"""Local passage verifier shared by the benchmark and Streamlit."""

import json
import re
from collections import OrderedDict
from functools import cached_property
from pathlib import Path
from threading import Lock

import numpy as np

from src.utils.language import detect_language


PASSAGE_LIMIT = 10
MAX_TOKENS = 64
MAX_ANSWER_CHARS = 160
# Sentence similarity supplements the passage-level cutoff for short PDF facts.
MIN_ANSWER_SIMILARITY = 0.50
MIN_PART_SIMILARITY = 0.42
MIN_EQUIVALENT_SIMILARITY = 0.70
MIN_ANCHORED_PART_SIMILARITY = 0.28
MIN_ANCHORED_EQUIVALENT_SIMILARITY = 0.60
SAME_LANGUAGE_BONUS = 0.08
FOCUS_MATCH_BONUS = 0.12
ARTIFACT_PATH = Path(__file__).with_name("nomiracl_verifier.json")
BLOCK_BOUNDARY = re.compile(r"\n[ \t]*\n|\n(?=[^:\n]{1,40}:[ \t]+\S)")
SENTENCE_BOUNDARY = re.compile(r"(?<=[!?।॥])\s+|(?<=\.)\s+(?=[A-Z\u0900-\u097f])")
QUESTION_BOUNDARY = re.compile(
    r",?\s+and\s+(?=(?:what|how|where|when|which|who)\b)"
    r"|\s+और\s+(?=[^?।]{0,32}\s(?:क्या|किस|कितना|कितनी|कहाँ|कब)\s)", re.IGNORECASE,
)
TOPIC_PREFIX = re.compile(r"^(?:\S+\s+){1,5}के लिए\s+(?P<focus>\S.+)$")
TERM = re.compile(r"[a-z0-9]+|[\u0900-\u0963\u0966-\u097f]+")
NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
QUESTION_TERMS = {
    "what", "where", "when", "which", "does", "have", "need", "long", "many", "much", "with", "from", "will",
    "क्या", "कौन", "किस", "कितना", "कितनी", "कितने", "कहाँ", "होता", "होने", "चाहिए", "लिए",
}


def shares_content_term(question, sentence):
    terms = {term for term in TERM.findall(question.casefold()) if len(term) >= 3} - QUESTION_TERMS
    return bool(terms.intersection(TERM.findall(sentence.casefold())))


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

    @cached_property
    def _embedding_cache(self):
        return OrderedDict()

    @cached_property
    def _embedding_lock(self):
        return Lock()

    def encode(self, texts):
        """Batch only uncached text and bound retained vectors by count."""
        with self._embedding_lock:
            cache = self._embedding_cache
            missing = list(dict.fromkeys(text for text in texts if text not in cache))
            if missing:
                vectors = self.encoder.encode(missing, normalize_embeddings=True, convert_to_numpy=True,
                                              show_progress_bar=False)
                cache.update((text, vector.copy()) for text, vector in zip(missing, vectors, strict=True))
            result = np.stack([cache[text] for text in texts])
            for text in texts:
                cache.move_to_end(text)
            while len(cache) > 2048:
                cache.popitem(last=False)
            return result

    def verify(self, question, sources, language):
        sources = [source for source in sources if (source.get("text") or "").strip()][:PASSAGE_LIMIT]
        if not sources:
            return []
        vectors = self.encode([question, *(source["text"] for source in sources)])
        scores = pair_features(vectors[0], vectors[1:]) @ self.weights + self.intercept
        cutoff = self.cutoffs[language]
        if not np.any(scores >= cutoff):
            windows = []
            for index, source in enumerate(sources):
                # PDF line breaks can split a fact across two lines. Check each
                # pair together so facts later in a chunk survive token truncation.
                lines = [line.strip() for line in source["text"].splitlines() if line.strip()]
                if len(lines) > 2:
                    windows.extend((index, f"{first} {second}") for first, second in zip(lines, lines[1:]))
            if windows:
                window_vectors = self.encode([text for _, text in windows])
                window_scores = pair_features(vectors[0], window_vectors) @ self.weights + self.intercept
                for (index, _), score in zip(windows, window_scores, strict=True):
                    scores[index] = max(scores[index], score)

        accepted = [(float(score), source) for score, source in zip(scores, sources, strict=True) if has_evidence(score, cutoff)]
        accepted.sort(key=lambda pair: pair[0], reverse=True)
        return [source for _, source in accepted]

    def short_answer(self, question, sources, language, *, require_support=False, answer_language=None):
        """Select an answer-sized quote, checking the sentence when passage verification fails."""
        candidates = []
        for source in sources:
            for block in BLOCK_BOUNDARY.split(source["text"]):
                for sentence in SENTENCE_BOUNDARY.split(" ".join(block.split())):
                    if 0 < len(sentence) <= MAX_ANSWER_CHARS:
                        candidates.append((sentence, source))
        if not candidates:
            return None

        parts = QUESTION_BOUNDARY.split(question, maxsplit=1)
        topic_match = TOPIC_PREFIX.match(question) if len(parts) == 1 else None
        focus = topic_match["focus"] if topic_match else None
        questions = [question, *parts] if len(parts) == 2 else [question]
        if focus:
            questions.append(focus)
        vectors = self.encode([*questions, *(text for text, _ in candidates)])
        candidate_vectors = vectors[len(questions):]
        similarities = vectors[:len(questions)] @ candidate_vectors.T
        languages = np.array([detect_language(text) for text, _ in candidates])
        same_language = languages == language
        ranked = similarities + SAME_LANGUAGE_BONUS * same_language
        if focus:
            # Rank the fact separately so a repeated document topic cannot
            # outweigh a direct match for the information being requested.
            focus_matches = np.array([shares_content_term(focus, text) for text, _ in candidates])
            ranked[0] = 0.3 * ranked[0] + 0.7 * ranked[1] + FOCUS_MATCH_BONUS * focus_matches
        primary = int(np.argmax(ranked[0]))

        if len(questions) == 3:
            first = int(np.argmax(ranked[1]))
            same_source = np.array([source is candidates[first][1] for _, source in candidates])
            second = int(np.argmax(np.where(same_source, ranked[2], -np.inf)))
            if first != second:
                part_scores = [similarities[1, first], similarities[2, second]]
                both_anchored = all(
                    similarity >= MIN_ANCHORED_PART_SIMILARITY and shares_content_term(part, candidates[index][0])
                    for part, similarity, index in zip(parts, part_scores, (first, second), strict=True)
                )
                if min(part_scores) >= MIN_PART_SIMILARITY or both_anchored:
                    first_text, source = candidates[first]
                    return f"{first_text}\n{candidates[second][0]}", source

        focused_support = focus and focus_matches[primary] and similarities[1, primary] >= MIN_PART_SIMILARITY
        if require_support and not focused_support and similarities[0, primary] < MIN_ANSWER_SIMILARITY:
            score = (pair_features(vectors[0], candidate_vectors[primary:primary + 1]) @ self.weights
                     + self.intercept)[0]
            if not has_evidence(score, self.cutoffs[language]):
                return None

        if answer_language and languages[primary] != answer_language:
            equivalents = candidate_vectors @ candidate_vectors[primary]
            equivalent = int(np.argmax(np.where(languages == answer_language, equivalents, -np.inf)))
            numbers = NUMBER.findall(candidates[primary][0])
            numeric_match = bool(numbers) and numbers == NUMBER.findall(candidates[equivalent][0])
            minimum = MIN_ANCHORED_EQUIVALENT_SIMILARITY if numeric_match else MIN_EQUIVALENT_SIMILARITY
            if languages[equivalent] == answer_language and equivalents[equivalent] >= minimum:
                primary = equivalent
        return candidates[primary]
