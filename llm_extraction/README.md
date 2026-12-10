# LLM extraction of PV field-degradation data

Code and prompt for the extraction step of the Global PV Field Degradation Database (see `../field_degradation_dataset/`).

| File | Content |
|---|---|
| `extraction_prompt.txt` | the extraction prompt (Table S2 of the paper's Supplementary Information) |
| `extract_pv_degradation.py` | sends a publication PDF to Claude with the prompt and saves the extracted records |
| `requirements.txt` | Python packages |

## How it works

1. The PDF is attached to the request (Claude reads its text layer and a rendered image of every page). The text layer is also extracted locally, tagged by page, with the reference list removed, and sent with the request so that evidence quotes can be copied from it.
2. The model (default `claude-opus-5-5`) follows the prompt and returns one JSON object per paper, with one element per distinct data point (population and exposure). Every filled value carries a verbatim evidence quote, the page, a confidence level and a short reason.
3. Every evidence quote is checked against the PDF text (`_quote_found` on each value). Values whose quote is not found need a manual check.

## Usage

```
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-ant-..."
python extract_pv_degradation.py paper.pdf --out results/
python extract_pv_degradation.py papers/*.pdf --out results/
python extract_pv_degradation.py papers/*.pdf --dry-run        # check the PDFs and request sizes, no API call
```

Outputs in `--out`: `<pdf name>.json` (full answer with the quote check), `records.csv` (one row per data point: rate, duration, PV technology, scope, location, mounting, metric, method, faults, quote-check result), and `<pdf name>_raw.txt` when an answer cannot be parsed.

PDFs above about 30 MB (base64) exceed the API request limit and must be compressed or split first.

## Notes

- LLM extraction is not error-free. The most common errors in our validation were module-level rates recorded as system-level rates, the worst-performing module or the midpoint of a range taken instead of the group mean, the authors' affiliation taken as the test site, and sign errors. In building the database, every extracted record was checked manually against its source PDF; manual review remains necessary for a high-quality dataset.
- The prompt was refined over ten rounds of testing on five papers each.
- Paper metadata (DOI, title, year, authors) were taken from the bibliographic record, not from the model.
