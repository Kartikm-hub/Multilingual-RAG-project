import json
from pathlib import Path
from src.retriever import Retriever
from src.generator import (
    generate_answer,
    groq_client,
    gemini_client,
    generate_with_groq,
    generate_with_gemini,
)


def call_llm(prompt: str) -> str:
    """Call Groq first, then automatically fall back to Gemini."""
    providers = [
        ("Groq", groq_client, generate_with_groq),
        ("Gemini", gemini_client, generate_with_gemini),
    ]

    last_error = None
    for provider_name, client, generate_fn in providers:
        if client is None:
            continue
        try:
            return generate_fn(prompt)
        except Exception as err:
            last_error = err
            print(f"{provider_name} generation failed: {err}")
            continue

    if last_error:
        raise RuntimeError(f"All AI generation providers failed: {last_error}")
    raise RuntimeError("No generation providers are configured with active API keys.")


class RAGService:

    def __init__(self):
        self.retriever = None

    def initialize(self):
        print("\nInitializing Multilingual RAG System...")
        self.retriever = Retriever()
        print("Multilingual RAG System is ready!")

    def ask(self, question, top_k=3, response_language="auto", document_filter=None):

        if self.retriever is None:
            raise RuntimeError("RAG system is not initialized.")

        # Step 1: Retrieve relevant document chunks
        # If document_filter is provided, retrieve wider candidate pool and filter
        if document_filter and len(document_filter) > 0:
            candidate_pool = self.retriever.search(
                question,
                top_k=min(self.retriever.index.ntotal, max(top_k * 4, 15))
            )
            retrieved_chunks = [
                c for c in candidate_pool
                if c.get("source") in document_filter
            ][:top_k]

            # If filtered list is empty, fallback to candidates
            if not retrieved_chunks:
                retrieved_chunks = candidate_pool[:top_k]
        else:
            retrieved_chunks = self.retriever.search(
                question,
                top_k=top_k
            )

        # Step 2: Generate answer in the selected language
        answer = generate_answer(
            question,
            retrieved_chunks,
            response_language
        )

        # Step 3: Prepare source citations (including retrieved text passage)
        sources = []

        for chunk in retrieved_chunks:
            sources.append({
                "source": chunk["source"],
                "page": chunk["page"],
                "score": round(chunk["score"], 4),
                "text": chunk.get("text", "")
            })

        return {
            "answer": answer,
            "sources": sources
        }

    def get_document_chunks(self, filename: str) -> list[dict]:
        """Fetch all indexed chunks corresponding to a specific PDF document."""
        chunks = []

        if self.retriever and hasattr(self.retriever, "chunks"):
            for c in self.retriever.chunks:
                if c.get("document_name") == filename:
                    chunks.append(c)

        if not chunks:
            # Fallback to index folder
            project_root = Path(__file__).resolve().parent.parent
            chunks_path = project_root / "data" / "index" / "chunks.json"
            if chunks_path.exists():
                try:
                    with chunks_path.open("r", encoding="utf-8") as f:
                        all_chunks = json.load(f)
                        chunks = [c for c in all_chunks if c.get("document_name") == filename]
                except Exception:
                    pass

        return chunks

    def summarize_document(self, filename: str, summary_type: str = "detailed", language: str = "en"):
        """Generate a structured summary for an uploaded document."""
        chunks = self.get_document_chunks(filename)
        if not chunks:
            raise ValueError(f"No indexed chunks found for document '{filename}'. Ensure it is indexed.")

        # Aggregate representative passages (up to 12 chunks to respect context windows)
        selected_chunks = chunks[:12]
        context_body = "\n\n---\n\n".join([
            f"Passage (Page {c.get('page_number', c.get('page', 'Unknown'))}):\n{c.get('text', '')}"
            for c in selected_chunks
        ])

        summary_instructions = {
            "short": "Provide a concise 2-3 paragraph high-level summary capturing the core premise and conclusion.",
            "detailed": "Provide an in-depth, multi-section research summary detailing background, core methodology, key arguments, and critical implications.",
            "executive": "Format as an Executive Brief with an overview, strategic implications, key takeaways, and action items.",
            "key_findings": "Extract and elaborate on the most critical findings, data points, discoveries, or thesis outcomes as numbered/bulleted points.",
            "terminology": "Extract and explain key technical terminology, conceptual frameworks, and definitions presented in this document.",
            "conclusion": "Synthesize the primary conclusions, deductions, stated limitations, and proposed next steps or recommendations."
        }

        spec_instruction = summary_instructions.get(summary_type, summary_instructions["detailed"])

        lang_instruction = (
            "Write the entire summary in Hindi using Devanagari script. Do not write in English."
            if language == "hi"
            else "Write the entire summary in English. Do not write in Hindi."
            if language == "en"
            else "Write in the primary language of the document."
        )

        prompt = f"""
You are an expert multilingual document research analyst.

TASK: Summarize the following document accurately based ONLY on the provided document text.

DOCUMENT FILENAME: {filename}
SUMMARY TYPE: {summary_type.upper()}
REQUIREMENT: {spec_instruction}

LANGUAGE REQUIREMENT:
{lang_instruction}

RULES:
1. Base all statements strictly on the provided document passages.
2. Structure your response with clean Markdown headers, bullet points, and clear paragraphs.
3. Preserve key technical terms or proper names accurately.
4. Never hallucinate facts or make assumptions not supported by the document.

DOCUMENT CONTENT:
{context_body}

Provide a well-crafted, scholarly summary.
"""
        summary_text = call_llm(prompt)

        return {
            "success": True,
            "filename": filename,
            "summary_type": summary_type,
            "language": language,
            "summary": summary_text,
            "chunks_used": len(selected_chunks)
        }

    def compare_documents(self, filenames: list[str], aspect: str = None, language: str = "en"):
        """Generate a structured comparative analysis across two or more documents."""
        doc_contexts = []
        supporting_sources = []

        for fn in filenames:
            chunks = self.get_document_chunks(fn)
            if not chunks:
                continue
            # Pick representative chunks (up to 5 per document)
            sample = chunks[:6]
            joined_text = "\n\n".join([
                f"[Page {c.get('page_number', '1')}]: {c.get('text', '')[:600]}"
                for c in sample
            ])
            doc_contexts.append(f"### DOCUMENT: {fn}\n{joined_text}")

            for c in sample[:2]:
                supporting_sources.append({
                    "source": fn,
                    "page": c.get("page_number", 1),
                    "score": 1.0,
                    "text": c.get("text", "")[:250]
                })

        if not doc_contexts:
            raise ValueError("None of the selected documents have readable indexed chunks.")

        all_docs_text = "\n\n====================\n\n".join(doc_contexts)

        aspect_note = f"\nFOCUS ASPECT: Pay special attention to: {aspect}\n" if aspect else ""

        lang_instruction = (
            "Write the entire comparison in Hindi using Devanagari script."
            if language == "hi"
            else "Write the entire comparison in English."
        )

        prompt = f"""
You are an expert academic research analyst specializing in cross-document comparative analysis.

TASK: Compare and contrast the following documents based on their actual retrieved content.
{aspect_note}
DOCUMENTS TO COMPARE: {', '.join(filenames)}

LANGUAGE REQUIREMENT:
{lang_instruction}

STRUCTURE YOUR ANALYSIS AS FOLLOWS:
1. **Executive Overview**: High-level comparison of the documents.
2. **Main Objectives & Scope**: What each document aims to achieve.
3. **Core Similarities**: Common themes, shared principles, or mutual findings.
4. **Key Differences & Contrasts**: Divergent methodologies, contrasting outcomes, or unique perspectives.
5. **Methodologies & Evidentiary Approaches**: How each document substantiates its claims.
6. **Synthesized Conclusion**: Final assessment of how these documents complement or contradict each other.

RULES:
- Explicitly attribute statements to specific documents by name (e.g. In `{filenames[0]}`...).
- Only cite facts present in the text below.
- Use clear Markdown formatting.

DOCUMENT EXCERPTS:
{all_docs_text}
"""
        comparison_text = call_llm(prompt)

        return {
            "success": True,
            "filenames": filenames,
            "language": language,
            "comparison": comparison_text,
            "supporting_sources": supporting_sources
        }

    def suggest_questions(self, filename: str, language: str = "auto") -> list[str]:
        """Generate content-grounded research questions for an uploaded document."""
        chunks = self.get_document_chunks(filename)
        if not chunks:
            return [
                f"What is the main objective of {filename}?",
                f"What are the key findings presented in {filename}?",
                f"What methodology is discussed in {filename}?",
                f"What are the practical applications or recommendations in {filename}?"
            ]

        sample_text = "\n\n".join([c.get("text", "")[:500] for c in chunks[:5]])

        lang_instruction = (
            "Generate questions in Hindi (using Devanagari script)."
            if language == "hi"
            else "Generate questions in English."
            if language == "en"
            else "Generate 2 questions in English and 2 questions in Hindi (Devanagari script)."
        )

        prompt = f"""
You are an academic research assistant.
Generate 5 diverse, insightful, and specific questions that a student or researcher would ask about this document.
The questions must be directly answerable from the text.

DOCUMENT: {filename}
LANGUAGE INSTRUCTION: {lang_instruction}

DOCUMENT EXCERPT:
{sample_text}

OUTPUT FORMAT:
Return ONLY the 5 questions, one per line, with no numbering, bullet points, or introductory text.
"""
        try:
            raw_response = call_llm(prompt)
            lines = [line.strip().lstrip("0123456789.-*• ") for line in raw_response.strip().splitlines() if line.strip()]
            valid_questions = [q for q in lines if len(q) > 8 and ("?" in q or "।" in q or len(q) > 15)][:5]
            if valid_questions:
                return valid_questions
        except Exception as e:
            print(f"Failed to generate custom questions: {e}")

        # Sensible defaults
        return [
            f"What is the primary topic and objective of {filename}?",
            f"What specific methodologies or data are analyzed in {filename}?",
            f"What are the major conclusions or results highlighted in {filename}?",
            f"What challenges or limitations are identified in {filename}?"
        ]
