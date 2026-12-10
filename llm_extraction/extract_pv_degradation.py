"""Extract PV field-degradation records from a publication PDF with Claude.

Standalone version of the extraction step used to build the Global PV Field
Degradation Database (Li et al.). The model reads the full PDF (text layer and page
images) together with the page-tagged text, follows the prompt in
extraction_prompt.txt (Table S2 of the paper's Supplementary Information) and
returns one record per distinct data point, each value with a verbatim quote,
page, confidence and reason. Every quote is then checked against the PDF text.

LLM output can contain errors: check the records against the source PDF before
using them. The database itself was validated manually against every PDF.

Usage
    export ANTHROPIC_API_KEY="sk-ant-..."
    python extract_pv_degradation.py paper1.pdf paper2.pdf --out results/
    python extract_pv_degradation.py papers/*.pdf --dry-run      # build the requests only

Outputs (in --out)
    <pdf name>.json     parsed model output, with a quote check on every value
    <pdf name>_raw.txt  the model's raw answer (kept when the JSON cannot be parsed)
    records.csv         one row per data point with the main fields
"""
import argparse
import base64
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROMPT_FILE = HERE / "extraction_prompt.txt"
DEFAULT_MODEL = "claude-opus-5-5"
MAX_PDF_B64_MB = 30          # the API accepts requests up to 32 MB

# Keys of each data point's "fields" object (Table S3 of the Supplementary Information).
FIELD_KEYS = [
    # field performance
    "annual_power_deg_rate_in_percent", "annual_power_deg_rate_raw_text", "rate_provenance",
    "rate_stated_by_author", "rate_is_range", "rate_range_low", "rate_range_high",
    "rate_comparability_flag", "annual_power_deg_location_of_info", "annual_power_deg_confidence_level",
    "annual_power_deg_explanation", "total_power_loss_loss_raw_text", "total_power_loss_loss_in_percent",
    "total_power_loss_type_of_power_loss", "total_power_loss_explanation", "degradation_metric",
    "analysis_method", "annual_degradation_rate_of_other_params", "voltage_decrease_reported",
    "current_decrease_reported", "vi_decrease_raw_text", "vi_decrease_summary",
    "source_of_initial_power_value", "number_of_measurements_for_degradation_analysis",
    # installation metadata
    "country", "location_raw_text", "location_provenance", "location_provenance_raw_text",
    "location_latitude", "location_longitude", "location_site_count", "start_year", "end_year",
    "duration_raw_text", "duration_in_years", "scope_of_study", "nature_of_study",
    # PV module information
    "pv_tech_raw_text", "pv_tech", "pv_tech_detail", "pv_tech_mix", "pv_tech_mix_known",
    "pv_module_name", "pv_module_nominal_power_raw_text", "pv_module_nominal_power_watts",
    "bifacial", "materials_and_construction",
    # PV system information
    "system_capacity_raw_text", "system_capacity_watts", "capacity_basis", "capacity_other_basis_watts",
    "number_of_pv_modules", "mounting", "mounting_detail", "mounting_raw_text", "tilt_degrees",
    "grid_connected",
    # measurement and data quality
    "measurement_approach", "measurement_correction", "correction_raw_text", "calibration_reported",
    "uncertainty_reported", "uncertainty_raw_text", "goodness_of_fit_reported", "goodness_of_fit_raw_text",
    "sample_size_for_rate", "measurement_count", "measurement_span_raw_text", "study_limitations_stated",
    "data_preprocessing_reported", "preprocessing_steps", "preprocessing_raw_text",
    # faults and stressors
    "other_examination_techs", "faults_raw_text", "faults", "faults_major", "faults_major_raw_text",
    "fault_causality_stated", "climate_stressors", "climate_stressors_raw_text",
    "extreme_weather_events", "extreme_weather_impact", "extreme_weather_raw_text",
    # reversible losses
    "reversible_losses", "reversible_losses_raw_text", "soiling_handling",
    # notes
    "note", "fields_confirmed_absent",
]

CSV_COLUMNS = {
    "rate_pct_per_year": "annual_power_deg_rate_in_percent", "rate_raw_text": "annual_power_deg_rate_raw_text",
    "rate_provenance": "rate_provenance", "duration_years": "duration_in_years", "start_year": "start_year",
    "end_year": "end_year", "pv_technology": "pv_tech", "scope_of_study": "scope_of_study",
    "country": "country", "location_raw_text": "location_raw_text", "location_provenance": "location_provenance",
    "latitude": "location_latitude", "longitude": "location_longitude", "mounting": "mounting_detail",
    "degradation_metric": "degradation_metric", "analysis_method": "analysis_method",
}


# ------------------------------------------------------------------ PDF text
def page_texts(pdf_path):
    """Text layer of each page (pypdf)."""
    from pypdf import PdfReader
    return [(p.extract_text() or "") for p in PdfReader(str(pdf_path)).pages]


_REF_HEAD = re.compile(r"^\s*(?:\d+\.?\s*)?(references|bibliography|literature cited)\s*:?\s*$", re.I | re.M)


def tagged_text(pages):
    """Page-tagged text with the reference list removed (from the last 'References' heading
    in the second half of the document)."""
    parts = [f"[page {i}]\n{t.strip()}" for i, t in enumerate(pages, 1)]
    full = "\n\n".join(parts)
    heads = [m for m in _REF_HEAD.finditer(full) if m.start() > len(full) * 0.5]
    return full[:heads[-1].start()].rstrip() if heads else full


_DASH = dict.fromkeys(map(ord, "‐‑‒–—―−"), "-")
_QUOT = {ord("‘"): "'", ord("’"): "'", ord("“"): '"', ord("”"): '"'}


def norm(s):
    s = str(s).translate(_DASH).translate(_QUOT).replace("­", "").lower()
    s = re.sub(r"-\s*\n\s*", "", s)                 # words hyphenated across lines
    return re.sub(r"\s+", " ", s).strip()


# ------------------------------------------------------------------ model call
def load_prompt():
    p = PROMPT_FILE.read_text(encoding="utf-8").strip()
    return p.strip('"').strip()


def build_user_content(pdf_path, pages, title=None):
    b64 = base64.standard_b64encode(Path(pdf_path).read_bytes()).decode()
    mb = len(b64) / 1e6
    if mb > MAX_PDF_B64_MB:
        raise ValueError(f"{pdf_path.name}: PDF is {mb:.0f} MB base64, over the request limit; "
                         "compress or split it first")
    text = tagged_text(pages)
    head = (f"Paper file: {pdf_path.name}" + (f"\nTitle: {title}" if title else "") +
            "\n\nUse these keys in each data point's \"fields\" object (one entry per key, value null "
            "where the paper is silent):\n" + ", ".join(FIELD_KEYS) +
            "\n\nThe paper is attached above as a PDF (text and page images). Its extracted text, "
            "page-tagged with the reference list removed, follows; copy evidence quotes from it.\n\n")
    content = [
        {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": b64},
         "title": (title or pdf_path.stem)[:200]},
        {"type": "text", "text": head + text},
    ]
    return content, mb, len(text)


def call_claude(client, model, system, content, max_tokens):
    import anthropic
    kw = dict(model=model, max_tokens=max_tokens, system=system,
              messages=[{"role": "user", "content": content}])
    try:
        with client.messages.stream(thinking={"type": "adaptive"}, **kw) as s:
            msg = s.get_final_message()
    except anthropic.BadRequestError as e:          # model without adaptive thinking
        if "thinking" not in str(e).lower():
            raise
        with client.messages.stream(**kw) as s:
            msg = s.get_final_message()
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    return text, msg.usage, msg.stop_reason


def parse_json(text):
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        raise ValueError("no JSON object in the answer")
    return json.loads(t[i:j + 1])


# ------------------------------------------------------------------ quote check
def check_quotes(out, pages):
    """Mark every evidence quote as found / not found in the PDF text."""
    hay = norm("\n".join(pages))
    n = found = 0
    for dp in out.get("data_points") or []:
        for key, f in (dp.get("fields") or {}).items():
            if not isinstance(f, dict) or f.get("value") in (None, "", []):
                continue
            quotes = [f.get("evidence_quote")]
            if isinstance(f.get("value"), list):
                quotes += [x.get("quote") for x in f["value"] if isinstance(x, dict)]
            quotes = [q for q in quotes if isinstance(q, str) and q.strip() and q.strip() != "..."]
            if not quotes:
                continue
            ok = all(norm(q) in hay for q in quotes)
            f["_quote_found"] = ok
            n += 1
            found += ok
    out["_quote_check"] = {"values_with_quotes": n, "quotes_found": found}
    return n, found


def value(fields, key):
    f = (fields or {}).get(key)
    v = f.get("value") if isinstance(f, dict) else f
    if isinstance(v, list):
        v = "; ".join(x.get("term", json.dumps(x)) if isinstance(x, dict) else str(x) for x in v)
    return v


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("pdfs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=Path("extraction_output"))
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--max-tokens", type=int, default=64000)
    ap.add_argument("--dry-run", action="store_true", help="build the requests without calling the API")
    a = ap.parse_args()

    system = load_prompt()
    a.out.mkdir(parents=True, exist_ok=True)
    client = None
    if not a.dry_run:
        import anthropic
        client = anthropic.Anthropic()               # reads ANTHROPIC_API_KEY
    rows = []
    for pdf in a.pdfs:
        try:
            pages = page_texts(pdf)
            content, mb, nchar = build_user_content(pdf, pages)
        except Exception as e:
            print(f"{pdf.name}: skipped ({e})", file=sys.stderr)
            continue
        print(f"{pdf.name}: {len(pages)} pages, PDF {mb:.1f} MB base64, text {nchar:,} characters")
        if a.dry_run:
            continue
        text, usage, stop = call_claude(client, a.model, system, content, a.max_tokens)
        print(f"  {a.model}: {usage.input_tokens:,} input / {usage.output_tokens:,} output tokens, stop: {stop}")
        try:
            out = parse_json(text)
        except Exception as e:
            (a.out / f"{pdf.stem}_raw.txt").write_text(text, encoding="utf-8")
            print(f"  could not parse the answer ({e}); raw text saved", file=sys.stderr)
            continue
        n, found = check_quotes(out, pages)
        print(f"  {len(out.get('data_points') or [])} data point(s); quotes found in the PDF text: {found}/{n}")
        (a.out / f"{pdf.stem}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
        for k, dp in enumerate(out.get("data_points") or [], 1):
            fl = dp.get("fields") or {}
            qn = sum(isinstance(f, dict) and "_quote_found" in f for f in fl.values())
            qf = sum(isinstance(f, dict) and f.get("_quote_found") is True for f in fl.values())
            rows.append({"pdf": pdf.name, "data_point": k, "label": dp.get("data_point_label"),
                         **{c: value(fl, key) for c, key in CSV_COLUMNS.items()},
                         "faults_observed": value(fl, "faults"), "rate_explanation": dp.get("rate_explanation"),
                         "quotes_found": f"{qf}/{qn}", "notes": out.get("notes")})
    if rows:
        with open(a.out / "records.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {len(rows)} record(s) to {a.out / 'records.csv'}")


if __name__ == "__main__":
    main()
