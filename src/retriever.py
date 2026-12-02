import json
import time
from pathlib import Path

import faiss
from sentence_transformers import SentenceTransformer


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent

INDEX_FOLDER = PROJECT_ROOT / "data" / "index"
INDEX_PATH = INDEX_FOLDER / "faiss.index"
METADATA_PATH = INDEX_FOLDER / "chunks.json"

# Must match the model used to build the index
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class Retriever:

    def __init__(self, model=None):
        total_start = time.perf_counter()

        # Check whether required files exist
        if not INDEX_PATH.exists():
            raise FileNotFoundError(
                f"FAISS index not found: {INDEX_PATH}"
            )

        if not METADATA_PATH.exists():
            raise FileNotFoundError(
                f"Chunk metadata not found: {METADATA_PATH}"
            )

        # Step 1: Load FAISS index
        start = time.perf_counter()

        print("\nLoading FAISS index...")
        self.index = faiss.read_index(str(INDEX_PATH))

        print(
            f"FAISS index loaded in "
            f"{time.perf_counter() - start:.2f} seconds"
        )

        # Step 2: Load document chunks
        start = time.perf_counter()

        print("Loading chunk metadata...")

        with METADATA_PATH.open("r", encoding="utf-8") as file:
            self.chunks = json.load(file)

        print(
            f"Metadata loaded in "
            f"{time.perf_counter() - start:.2f} seconds"
        )

        # Verify that index and metadata match
        if self.index.ntotal != len(self.chunks):
            raise ValueError(
                "Index and metadata counts do not match."
            )

        if self.index.ntotal == 0:
            raise ValueError("The FAISS index is empty.")

        # Step 3: Load the embedding model
        start = time.perf_counter()

        print("Loading embedding model...")

        self.model = model if model is not None else SentenceTransformer(MODEL_NAME)

        print(
            f"Embedding model loaded in "
            f"{time.perf_counter() - start:.2f} seconds"
        )

        # Display initialization information
        total_time = time.perf_counter() - total_start

        print("\n" + "=" * 50)
        print("RETRIEVER IS READY!")
        print(f"Indexed chunks: {self.index.ntotal}")
        print(f"Total initialization time: {total_time:.2f} seconds")
        print("=" * 50)

    def search(
        self, question, top_k=3, *, distinct_pages=False, exclude_source=None,
        exclude_pages=(), prefer_chunk=None, include_sources=None,
    ):

        # Validate the question
        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question cannot be empty.")

        # Page searches may return more than one page from a multi-page chunk.
        top_k = max(1, top_k if distinct_pages else min(top_k, self.index.ntotal))

        # Convert the question into an embedding
        query_embedding = self.model.encode(
            [question],
            convert_to_numpy=True,
            normalize_embeddings=True
        )

        # Search FAISS for the closest vectors
        scores, indices = self.index.search(
            query_embedding,
            self.index.ntotal if distinct_pages or include_sources is not None else top_k
        )

        results = []
        seen_pages = set(exclude_pages)
        ranked_hits = [
            (score, int(index))
            for score, index in zip(scores[0], indices[0])
            if index != -1
        ]
        if distinct_pages and prefer_chunk is not None:
            # Keep the semantic ordering within the preferred and remaining hits.
            ranked_hits.sort(key=lambda hit: not prefer_chunk(self.chunks[hit[1]]["text"]))

        for score, index in ranked_hits:
            chunk = self.chunks[index]
            source = chunk.get("document_name", "Unknown document")
            if include_sources is not None and source not in include_sources:
                continue
            page = chunk.get("page_number", "Unknown")
            if distinct_pages and source == exclude_source:
                continue
            pages = (chunk.get("page_numbers") or [page]) if distinct_pages else [page]
            for page in pages:
                if distinct_pages:
                    if (source, page) in seen_pages:
                        continue
                    seen_pages.add((source, page))

                result = {
                    "text": chunk["text"],
                    "source": source,
                    "page": page,
                    "score": float(score)
                }
                if len(chunk.get("page_numbers") or []) > 1:
                    result["page_numbers"] = chunk["page_numbers"]
                results.append(result)
                if len(results) == top_k:
                    return results

        return results


# Run this file directly to test retrieval
if __name__ == "__main__":

    retriever = Retriever()

    while True:

        question = input(
            "\nEnter your question (or type 'exit'): "
        ).strip()

        if question.lower() == "exit":
            break

        try:
            start = time.perf_counter()

            results = retriever.search(
                question,
                top_k=3
            )

            search_time = time.perf_counter() - start

            print("\n" + "=" * 60)
            print("RETRIEVED DOCUMENT CHUNKS")
            print("=" * 60)

            for i, result in enumerate(results, start=1):

                print(f"\nResult {i}")
                print(f"Source: {result['source']}")
                print(f"Page: {result['page']}")
                print(
                    f"Similarity score: "
                    f"{result['score']:.4f}"
                )
                print(f"Text: {result['text']}")

            print(
                f"\nSearch time: {search_time:.3f} seconds"
            )

        except ValueError as error:
            print(f"Error: {error}")
