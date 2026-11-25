import json
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_FOLDER = PROJECT_ROOT / "data" / "processed"
INDEX_FOLDER = PROJECT_ROOT / "data" / "index"

INDEX_FOLDER.mkdir(parents=True, exist_ok=True)

# Multilingual embedding model
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def load_chunks():
    """Load all processed document chunks."""

    all_chunks = []

    for file_path in sorted(DATA_FOLDER.glob("*.json")):
        with file_path.open("r", encoding="utf-8") as file:
            chunks = json.load(file)

        all_chunks.extend(chunks)

    return all_chunks


def main():
    print("=" * 60)
    print("MULTILINGUAL RAG - VECTOR INDEX BUILDER")
    print("=" * 60)

    # Step 1: Load document chunks
    chunks = load_chunks()

    if not chunks:
        print("No document chunks found!")
        return

    # Ignore chunks without meaningful text
    chunks = [
        chunk for chunk in chunks
        if chunk.get("text", "").strip()
    ]

    print(f"\nTotal chunks loaded: {len(chunks)}")

    # Step 2: Load embedding model
    print("\nLoading multilingual embedding model...")

    model = SentenceTransformer(MODEL_NAME)

    # Step 3: Extract text
    texts = [chunk["text"] for chunk in chunks]

    # Step 4: Generate embeddings
    print("Generating embeddings...")

    embeddings = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=True
    )

    embeddings = np.asarray(embeddings, dtype=np.float32)

    # Step 5: Create FAISS index
    dimension = embeddings.shape[1]

    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)

    # Step 6: Save index
    index_path = INDEX_FOLDER / "faiss.index"

    faiss.write_index(index, str(index_path))

    # Save matching chunk metadata
    metadata_path = INDEX_FOLDER / "chunks.json"

    with metadata_path.open("w", encoding="utf-8") as file:
        json.dump(
            chunks,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("\nIndex created successfully!")
    print(f"Indexed chunks: {index.ntotal}")
    print(f"Embedding dimensions: {dimension}")
    print(f"FAISS index: {index_path}")
    print(f"Chunk metadata: {metadata_path}")


if __name__ == "__main__":
    main()