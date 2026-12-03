"""Calculate simple answers from explicit quantities and times in cited passages."""

import re
from decimal import Decimal


COUNTS = {
    word: number
    for words in (("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"),
                  ("एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस"))
    for number, word in enumerate(words, start=1)
}
QUANTITY = rf"(\d+|{'|'.join(COUNTS)})"
BOOKS = re.compile(rf"(?<!\w){QUANTITY}\s+(?:books?\b|पुस्तक(?:ें|ों)?|किताब(?:ें|ों)?)", re.I)
DAYS = re.compile(rf"(?<!\w){QUANTITY}\s+(?:days?\b|दिन(?:ों)?)", re.I)
FEE_RATE = re.compile(
    r"(?:late|overdue) fee\s+(?:of|is)\s+₹\s*(?P<en>\d+(?:\.\d+)?)\s+per book per day"
    r"|प्रति पुस्तक\s+प्रति दिन\s*₹\s*(?P<hi>\d+(?:\.\d+)?)\s+विलंब शुल्क",
    re.I,
)
TIME_QUESTION = re.compile(
    r"^which\s+(opens|closes)\s+(earlier|later)[,:]?\s+(.+?)\s+or\s+(.+?)(?:,?\s+and\s+by\s+how\s+(?:many|much).*|\??)$",
    re.I,
)
EN_TIME = r"(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\.?"


def _amount(match):
    value = match[1].casefold()
    return int(value) if value.isdecimal() else COUNTS[value]


def _short_reference(label):
    return re.sub(r"^the\s+", "", label.strip(" ,?").casefold())


def _time_facts(label, verb, sources):
    facts = {}
    pattern = re.compile(rf"\b{verb}\s+at\s+{EN_TIME}", re.I)
    for source in sources:
        filename = re.sub(r"[-_]+", " ", source["source"].rsplit(".", 1)[0].lower())
        if not re.search(rf"(?<!\w){re.escape(label)}(?!\w)", filename):
            continue
        text = " ".join(source["text"].split())
        for match in pattern.finditer(text):
            hour, minute = int(match[1]), int(match[2] or 0)
            if 1 <= hour <= 12 and minute < 60:
                minute_of_day = (hour % 12 + (12 if match[3].casefold() == "p" else 0)) * 60 + minute
                facts.setdefault(minute_of_day, (source, match[0]))
    return facts


def calculate_answer(question, sources, language):
    """Return an answer and its supporting quotes, or mark an unresolved calculation."""
    normalized = question.casefold().strip()
    times = TIME_QUESTION.fullmatch(normalized)
    if times:
        verb, direction = times[1], times[2]
        labels = [_short_reference(times[3]), _short_reference(times[4])]
        if labels[0] == labels[1]:
            return None, []
        facts = [_time_facts(label, verb, sources) for label in labels]
        if any(len(values) != 1 for values in facts):
            return None, []
        minutes = [next(iter(values)) for values in facts]
        citations = [values[minute] for values, minute in zip(facts, minutes, strict=True)]
        difference = abs(minutes[0] - minutes[1])
        if not difference:
            return f"Both {verb[:-1]} at the same time.", citations
        first = (minutes[0] < minutes[1]) == (direction == "earlier")
        winner = labels[0 if first else 1]
        unit = "minute" if difference == 1 else "minutes"
        return f"The {winner} {verb} {difference} {unit} {direction}.", citations

    books, days = BOOKS.search(normalized), DAYS.search(normalized)
    if not (books and days and re.search(r"\b(?:late|overdue)\b|देर|विलंब", normalized)):
        return None
    rates = {}
    for source in sources:
        for match in FEE_RATE.finditer(" ".join(source["text"].split())):
            rates.setdefault(Decimal(match["en"] or match["hi"]), (source, match[0]))
    if len(rates) != 1:
        return None, []
    rate = next(iter(rates))
    count, overdue = _amount(books), _amount(days)
    total = rate * count * overdue
    formula = f"{count} × {overdue} × ₹{rate:f}"
    answer = f"कुल विलंब शुल्क ₹{total:f} है ({formula})।" if language == "hi" else f"The total late fee is ₹{total:f} ({formula})."
    return answer, [rates[rate]]
