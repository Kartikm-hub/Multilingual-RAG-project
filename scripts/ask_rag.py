from pathlib import Path
import sys

# Find the project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Allow Python to import modules from the project root
sys.path.insert(0, str(PROJECT_ROOT))

# Import our existing retriever and new generator
from src.retriever import Retriever
from src.generator import generate_answer


def main():
    print("=" * 60)
    print("MULTILINGUAL RAG SYSTEM")
    print("=" * 60)

    # Initialize the retriever
    retriever = Retriever()

    while True:
        # Accept a question from the user
        question = input(
            "\nEnter your question in Hindi or English "
            "(or type 'exit'): "
        ).strip()

        # Exit the program when requested
        if question.lower() == "exit":
            print("Thank you for using Multilingual RAG!")
            break

        # Reject empty questions
        if not question:
            print("Please enter a question.")
            continue

        try:
            # STEP 1: Retrieve relevant document chunks
            print("\nSearching your documents...")

            results = retriever.search(question, top_k=3)

            if not results:
                print("No document chunks were retrieved.")
                continue

            # STEP 2: Generate an answer using Gemini
            print("Generating an answer...")

            answer = generate_answer(question, results)

            # STEP 3: Display the answer
            print("\n" + "=" * 60)
            print("GENERATED ANSWER")
            print("=" * 60)
            print(answer)

            # STEP 4: Display source documents
            print("\n" + "=" * 60)
            print("RETRIEVED SOURCES")
            print("=" * 60)

            displayed_sources = set()

            for result in results:
                source = result["source"]
                page = result["page"]

                source_key = (source, page)

                if source_key not in displayed_sources:
                    displayed_sources.add(source_key)

                    print(f"- {source}, Page {page}")

        except Exception as error:
            print(f"\nAn error occurred: {error}")


if __name__ == "__main__":
    main()