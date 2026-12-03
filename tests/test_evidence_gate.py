import numpy as np

from src.evidence_gate import LocalEvidenceVerifier


def test_verifier_checks_adjacent_lines_after_full_passage_rejection():
    class ControlledEncoder:
        def encode(self, texts, **kwargs):
            return np.array([
                [1, 0] if text.endswith("?") or text == "प्रति पुस्तक प्रति दिन ₹5 विलंब शुल्क लगता है।"
                else [0, 1]
                for text in texts
            ])

    verifier = object.__new__(LocalEvidenceVerifier)
    verifier.encoder = ControlledEncoder()
    verifier.weights = np.array([0, 0, 0, 0, 1])
    verifier.intercept = 0
    verifier.cutoffs = {"hi": 0.5}
    passage = {"page": 1, "text": "पुस्तकालय के नियम\nप्रति पुस्तक\nप्रति दिन ₹5 विलंब शुल्क लगता है।"}
    unrelated = {"page": 2, "text": "समय\nसुबह 9 बजे\nशाम 6 बजे"}

    assert verifier.verify("पुस्तक लौटाने में देरी होने पर कितना शुल्क लगता है?", [unrelated, passage], "hi") == [passage]


def test_short_answer_selects_a_complete_sentence_across_pdf_line_breaks():
    question = "पुस्तक लौटाने में देरी होने पर कितना शुल्क लगता है?"
    answer = "नियत तिथि के बाद प्रति पुस्तक प्रति दिन ₹5 विलंब शुल्क लगता है।"

    class ControlledEncoder:
        def encode(self, texts, **kwargs):
            return np.array([[1, 0] if text in (question, answer) else [0, 1] for text in texts])

    verifier = object.__new__(LocalEvidenceVerifier)
    verifier.encoder = ControlledEncoder()
    verifier.weights = np.array([0, 0, 0, 0, 1])
    verifier.intercept = 0
    passage = {
        "page": 1,
        "text": "रविवार को पुस्तकालय बंद रहता है। नियत तिथि के बाद प्रति पुस्तक\nप्रति दिन ₹5 विलंब शुल्क लगता है।",
    }

    assert verifier.short_answer(question, [passage], "hi") == (answer, passage)


def test_sentence_fallback_requires_a_close_match():
    question = "How many devices can members borrow?"
    answer = "Members can borrow 3 devices."
    unsupported = {"page": 1, "text": "Members should update their contact details."}
    supported = {"page": 2, "text": answer}

    class ControlledEncoder:
        def encode(self, texts, **kwargs):
            return np.array([[1, 0] if text == question else [0.6, 0.8] if text == answer else [0, 1]
                             for text in texts])

    verifier = object.__new__(LocalEvidenceVerifier)
    verifier.encoder = ControlledEncoder()
    verifier.weights = np.zeros(5)
    verifier.intercept = -1
    verifier.cutoffs = {"en": 0.5}

    assert verifier.short_answer(question, [unsupported, supported], "en", require_support=True) == (answer, supported)
    assert verifier.short_answer(question, [unsupported], "en", require_support=True) is None


def test_scoped_question_prefers_the_fact_over_the_document_topic():
    question = "प्रवेश के लिए न्यूनतम अंक कितने होने चाहिए?"
    focus = "न्यूनतम अंक कितने होने चाहिए?"
    answer = "न्यूनतम 75 अंक आवश्यक हैं।"
    passage = {"page": 1, "text": f"प्रवेश की प्रक्रिया इस महीने शुरू होगी। {answer}"}

    class ControlledEncoder:
        def encode(self, texts, **kwargs):
            vectors = {
                question: [1, 0, 0], focus: [0, 1, 0],
                "प्रवेश की प्रक्रिया इस महीने शुरू होगी।": [0.6, 0, 0.8],
                answer: [0.4, 0.5, np.sqrt(0.59)],
            }
            return np.array([vectors[text] for text in texts])

    verifier = object.__new__(LocalEvidenceVerifier)
    verifier.encoder = ControlledEncoder()
    assert verifier.short_answer(question, [passage], "hi", require_support=True) == (answer, passage)
