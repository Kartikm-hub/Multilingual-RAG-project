# Document Collection Guide (Day 1)

**Subject for the prototype:** Climate Change & Renewable Energy

Place PDFs here before Day 2:

| Folder | Language code | What to put |
|--------|---------------|-------------|
| `hindi/` | `hi` | Hindi PDFs (selectable text) |
| `english/` | `en` | English PDFs (selectable text) |

Target size: about **10–20 PDFs total**, split across both languages (for example 6–10 English + 4–10 Hindi).

## Important rules

- Prefer **government, university, or reputable research** PDFs.
- Prefer PDFs with **selectable text** (you can highlight words). Avoid scanned image-only PDFs for now — OCR is not implemented on Day 1.
- Do **not** download random files from unknown websites.
- Keep filenames simple, for example: `mnre_solar_overview.pdf`, `jalvayu_parivartan.pdf`.

## Suggested English sources (manual download)

Open these official sites, search for short reports/factsheets on climate or renewable energy, and save PDFs into `english/`:

1. **India – Ministry of New and Renewable Energy (MNRE)**  
   https://mnre.gov.in/  
   Look for annual reports, solar/wind factsheets, or scheme documents.

2. **India – Ministry of Environment, Forest and Climate Change**  
   https://moef.gov.in/  
   Look for climate action / NAPCC-related publications.

3. **IRENA (International Renewable Energy Agency)** publications  
   https://www.irena.org/Publications  
   Short country or technology briefs work well.

4. **UN / IPCC summaries for policymakers** (official portals only)  
   https://www.ipcc.ch/  
   Prefer short Summary for Policymakers PDFs, not huge full reports.

## Suggested Hindi sources (manual download)

1. Search MNRE / MoEFCC / state renewable-energy department sites for **Hindi** versions of brochures and citizen guides.
2. University extension materials or government “आम नागरिक” guides on ऊर्जा / जलवायु.
3. If a Hindi PDF is hard to find, start with fewer Hindi files (even 3–5) and add more later — note this honestly in your presentation.

## How to add files (Windows)

1. Download a PDF from an official site.
2. Copy it into:
   - `data\raw\english\` for English, or
   - `data\raw\hindi\` for Hindi
3. From the project root run:

```powershell
.\.venv\Scripts\Activate.ps1
python main.py
```

You should see the PDF counts increase.

## Optional preview after adding at least one PDF

```powershell
python main.py --preview
```

## Checklist before Day 2

- [ ] At least a few English PDFs in `data/raw/english/`
- [ ] At least a few Hindi PDFs in `data/raw/hindi/`
- [ ] You can open each PDF and select/copy text
- [ ] `python main.py` reports non-zero counts
