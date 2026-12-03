from backend.calculations import calculate_answer


def test_compares_opening_hours_with_two_citations_and_requires_both():
    question = "Which closes later, the library or the computer lab, and by how many minutes?"
    library = {"source": "library-rules.pdf", "text": "The library closes at 6:00 p.m."}
    lab = {"source": "computer-lab.pdf", "text": "The lab closes at 5:30 p.m."}
    answer, refs = calculate_answer(question, [library, lab], "en")
    assert answer == "The library closes 30 minutes later."
    assert [source for source, _ in refs] == [library, lab]
    assert calculate_answer(question, [lab], "en") == (None, [])
    assert calculate_answer(question, [library, lab], "hi")[1] == refs


def test_calculates_hindi_question_from_english_fee_and_rejects_conflicting_rates():
    question = "अगर मैं दो पुस्तकें दो दिन देर से लौटाऊँ, तो कुल विलंब शुल्क कितना होगा?"
    source = {"source": "library-rules.pdf", "text": "A late fee of ₹5 per book per day applies."}
    answer, refs = calculate_answer(question, [source], "hi")
    assert answer == "कुल विलंब शुल्क ₹20 है (2 × 2 × ₹5)।"
    assert refs[0][0] == source
    conflict = {"source": "other-library.pdf", "text": "A late fee of ₹7 per book per day applies."}
    assert calculate_answer(question, [source, conflict], "hi") == (None, [])
