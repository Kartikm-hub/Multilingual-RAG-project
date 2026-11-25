"""
Create tiny SYNTHETIC sample PDFs so you can try the Day 1 pipeline
before collecting real government/university documents.

These are NOT research sources. Replace them with real PDFs for your project.

Usage (from project root):
    python scripts/create_sample_pdfs.py
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests.pdf_fixtures import make_text_pdf

ENGLISH_DIR = PROJECT_ROOT / "data" / "raw" / "english"
HINDI_DIR = PROJECT_ROOT / "data" / "raw" / "hindi"


def main() -> None:
    english_path = ENGLISH_DIR / "sample_renewable_energy_en.pdf"
    hindi_path = HINDI_DIR / "sample_jalvayu_hi.pdf"

    make_text_pdf(
        english_path,
        [
            "Renewable energy includes solar, wind, and hydropower. "
            "India has expanded solar capacity through national programmes. "
            "Clean energy reduces greenhouse gas emissions and air pollution.",
            "Wind power is growing in coastal and high-wind regions. "
            "Energy storage and grid upgrades help integrate variable renewables. "
            "Cross-lingual access to these reports helps students and citizens.",
        ],
    )

    make_text_pdf(
        hindi_path,
        [
            "नवीकरणीय ऊर्जा में सौर ऊर्जा, पवन ऊर्जा और जलविद्युत शामिल हैं। "
            "भारत में सौर ऊर्जा क्षमता बढ़ाने के कई सरकारी कार्यक्रम चल रहे हैं। "
            "स्वच्छ ऊर्जा ग्रीनहाउस गैसों को कम करने में मदद करती है।",
            "जलवायु परिवर्तन एक गंभीर वैश्विक चुनौती है। "
            "हिंदी और अंग्रेजी दस्तावेजों से जानकारी प्राप्त करना शिक्षा और नीति दोनों के लिए उपयोगी है।",
        ],
    )

    print(f"Created: {english_path}")
    print(f"Created: {hindi_path}")
    print("Next: python scripts/process_documents.py")


if __name__ == "__main__":
    main()
