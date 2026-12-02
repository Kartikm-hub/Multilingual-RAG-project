from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.rag_service import RAGService


def main():
    service = RAGService()
    service.initialize()
    if service.retriever is None:
        print("Index a PDF before asking a question.")
        return

    while True:
        try:
            question = input("\nEnter a question in English or Hindi, or type 'exit': ").strip()
        except EOFError:
            return
        if question.lower() == "exit":
            return
        if not question:
            continue

        try:
            reply = service.ask(question)
        except (ImportError, MemoryError, OSError, ValueError, RuntimeError) as error:
            print(f"Local answer error: {error}")
            continue

        print(f"\n{reply['answer']}")
        if reply["sources"]:
            print("Cited source" if reply["answered"] else "Retrieved sources for review")
            for source, page in dict.fromkeys((item["source"], item["page"]) for item in reply["sources"]):
                print(f"- {source}, page {page}")


if __name__ == "__main__":
    main()
