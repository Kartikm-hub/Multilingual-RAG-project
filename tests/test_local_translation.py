from src import local_translation


def test_translation_preserves_numeric_facts_and_answer_lines(tmp_path, monkeypatch):
    monkeypatch.setattr(local_translation, "MODEL_DIR", tmp_path)
    (tmp_path / "pytorch_model.bin").touch()
    original = "The shuttle leaves at 8:15 a.m.\nTickets cost ₹1,200."
    translated = ["शटल सुबह ८:१५ बजे चलती है।", "टिकट की कीमत ₹१,२०० है।"]

    def translate(lines, source_language, target_language):
        assert lines == original.splitlines()
        assert (source_language, target_language) == ("en", "hi")
        return translated

    monkeypatch.setattr(local_translation, "_translate", translate)
    assert local_translation.answer_in_language(original, "hi") == "\n".join(translated)
    translated[1] = "टिकट की कीमत ₹१,३०० है।"
    assert local_translation.answer_in_language(original, "hi") == original
    assert local_translation.answer_in_language(original, "en") == original
