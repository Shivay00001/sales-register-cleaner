#!/usr/bin/env python3
"""Sales Register Cleaner — free-ai-apps #52.

Same cleaning pass as the Purchase Register Cleaner (#51), for a
sales register (invoice no, date, party/customer, taxable value, GST):
  - normalises: trims whitespace, collapses internal spaces, party name
    to title case, invoice no. to upper case;
  - parses dates in common Indian formats to ISO and flags unparseable
    or non-ISO dates as inconsistent;
  - finds exact duplicate rows (after normalisation);
  - flags missing invoice no. / missing taxable value / missing GST;
  - checks the arithmetic where all three figures are present:
    |taxable + GST - total| > Rs 1.00 is flagged as a total mismatch
    (tolerance is a rounding allowance, stated here, not a tax rule).
Output: cleaned CSV + per-row issues report. Nothing is deleted —
every input row appears in the cleaned CSV.
"""
import csv
import datetime
import io
import re

MAX_ROWS = 2000
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y",
                "%d/%m/%y", "%d-%b-%Y", "%d %b %Y", "%d %B %Y")
MISMATCH_TOLERANCE = 1.00

ALIASES = {
    "date": ("date", "invoice_date", "bill_date", "sale_date"),
    "invoice_no": ("invoice_no", "invoice_number", "invoice no",
                   "inv_no", "bill_no", "number"),
    "party": ("party", "customer", "client", "customer_name", "party_name",
              "buyer"),
    "taxable": ("taxable_value", "taxable", "taxable_amount", "taxable value"),
    "gst": ("gst_amount", "gst", "tax_amount", "total_gst", "cgst_sgst",
            "igst"),
    "total": ("total", "amount", "total_amount", "invoice_amount",
              "grand_total", "invoice_value"),
}


def _norm_header(h):
    return re.sub(r"\s+", " ", str(h or "").strip().lower())


def _pick(row, key):
    for alias in ALIASES[key]:
        if alias in row:
            return row[alias]
    return ""


def _clean_text(v):
    return re.sub(r"\s+", " ", str(v or "").strip())


def _parse_amount(v):
    s = _clean_text(v).replace(",", "").replace("\u20b9", "")
    if s == "":
        return None, False
    try:
        return round(float(s), 2), True
    except ValueError:
        return None, False


def _norm_date(v):
    s = _clean_text(v)
    if not s:
        return "", "missing"
    for fmt in DATE_FORMATS:
        try:
            d = datetime.datetime.strptime(s, fmt).date()
            return d.isoformat(), ("ok" if fmt == "%Y-%m-%d" else "inconsistent")
        except ValueError:
            continue
    return s, "bad"


def parse_inputs(payload):
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    csv_text = payload.get("csv_text")
    if not isinstance(csv_text, str) or not csv_text.strip():
        raise ValueError("csv_text must be non-empty CSV text")
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if reader.fieldnames is None:
        raise ValueError("csv_text has no header row")
    headers = [_norm_header(h) for h in reader.fieldnames]
    known = set()
    for aliases in ALIASES.values():
        known.update(aliases)
    if not any(h in known for h in headers):
        raise ValueError("CSV header must include invoice no, date, party, taxable value or GST columns")
    raw_rows = []
    for raw in reader:
        if raw is None:
            continue
        row = {}
        for h, v in raw.items():
            row[_norm_header(h)] = v if v is not None else ""
        if all(_clean_text(v) == "" for v in row.values()):
            continue
        raw_rows.append(row)
    if not raw_rows:
        raise ValueError("CSV has a header but no data rows")
    if len(raw_rows) > MAX_ROWS:
        raise ValueError("limited to %d rows" % MAX_ROWS)
    return {"raw_rows": raw_rows, "headers": headers}


def build(inp):
    cleaned_rows = []
    issues = []
    seen = {}
    dup_rows = []
    n_missing_inv = 0
    n_missing_taxable = 0
    n_missing_gst = 0
    n_bad_date = 0
    n_inconsistent_date = 0
    n_mismatch = 0
    for i, raw in enumerate(inp["raw_rows"]):
        row_no = i + 1
        row_issues = []
        date_raw = _pick(raw, "date")
        date_norm, date_status = _norm_date(date_raw)
        if date_status == "missing":
            row_issues.append("missing date")
            n_bad_date += 1
        elif date_status == "bad":
            row_issues.append("unparseable date: '%s'" % _clean_text(date_raw))
            n_bad_date += 1
        elif date_status == "inconsistent":
            row_issues.append("date format inconsistent (normalised to %s)" % date_norm)
            n_inconsistent_date += 1
        inv = _clean_text(_pick(raw, "invoice_no")).upper()
        if not inv:
            row_issues.append("missing invoice no.")
            n_missing_inv += 1
        party = _clean_text(_pick(raw, "party")).title()
        if not party:
            row_issues.append("missing party/customer")
        taxable, taxable_ok = _parse_amount(_pick(raw, "taxable"))
        gst_amt, gst_ok = _parse_amount(_pick(raw, "gst"))
        total, total_ok = _parse_amount(_pick(raw, "total"))
        if taxable is None:
            row_issues.append("missing taxable value")
            n_missing_taxable += 1
        elif not taxable_ok:
            row_issues.append("unparseable taxable value")
        if gst_amt is None:
            row_issues.append("missing GST amount")
            n_missing_gst += 1
        elif not gst_ok:
            row_issues.append("unparseable GST amount")
        if _clean_text(_pick(raw, "total")) and not total_ok:
            row_issues.append("unparseable total amount")
        if taxable is not None and gst_amt is not None and total is not None:
            diff = round((taxable + gst_amt) - total, 2)
            if abs(diff) > MISMATCH_TOLERANCE:
                row_issues.append(
                    "total mismatch: taxable Rs %.2f + GST Rs %.2f = Rs %.2f, but total is Rs %.2f (diff Rs %.2f)"
                    % (taxable, gst_amt, taxable + gst_amt, total, diff))
                n_mismatch += 1
        cleaned = {"date": date_norm, "invoice_no": inv, "party": party,
                   "taxable_value": "" if taxable is None else "%.2f" % taxable,
                   "gst_amount": "" if gst_amt is None else "%.2f" % gst_amt,
                   "total": "" if total is None else "%.2f" % total}
        key = tuple(cleaned.values())
        if key in seen:
            row_issues.append("duplicate of row %d" % seen[key])
            dup_rows.append(row_no)
        else:
            seen[key] = row_no
        cleaned_rows.append(cleaned)
        if row_issues:
            issues.append({"row": row_no, "issues": row_issues})
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=["date", "invoice_no", "party",
                                        "taxable_value", "gst_amount", "total"])
    w.writeheader()
    for r in cleaned_rows:
        w.writerow(r)
    total_rows = len(cleaned_rows)
    return {
        "title": "Sales register cleaned: %d rows, %d with issues, %d duplicate(s)"
                 % (total_rows, len(issues), len(dup_rows)),
        "inputs": {"total_rows": total_rows},
        "total_rows": total_rows,
        "rows_with_issues": len(issues),
        "duplicate_rows": dup_rows,
        "duplicate_count": len(dup_rows),
        "missing_invoice_count": n_missing_inv,
        "missing_taxable_count": n_missing_taxable,
        "missing_gst_count": n_missing_gst,
        "unparseable_date_count": n_bad_date,
        "inconsistent_date_count": n_inconsistent_date,
        "total_mismatch_count": n_mismatch,
        "cleaned_rows": cleaned_rows,
        "cleaned_csv": out.getvalue(),
        "issues": issues,
        "breakdown": [
            "Rows processed: %d (every row kept in the cleaned CSV)" % total_rows,
            "Exact duplicate rows (after normalisation): %d — rows %s"
            % (len(dup_rows), ", ".join(map(str, dup_rows)) or "none"),
            "Missing invoice no.: %d; missing taxable value: %d; missing GST: %d"
            % (n_missing_inv, n_missing_taxable, n_missing_gst),
            "Unparseable dates: %d; non-ISO dates normalised: %d"
            % (n_bad_date, n_inconsistent_date),
            "Total mismatches (taxable + GST vs total, tolerance Rs 1.00): %d" % n_mismatch,
            "Rows with at least one issue: %d" % len(issues),
        ],
        "footnotes": [
            "Total check is arithmetic only: taxable + GST should equal the invoice total. The Rs 1.00 tolerance is a rounding allowance, not a tax rule.",
            "Dates are normalised to YYYY-MM-DD where they parse; unparseable dates are left as typed and flagged.",
            "Duplicates are exact matches after normalisation (trim, case, spacing, date format). Near-duplicates with different amounts are NOT flagged here — use the Duplicate Invoice Detector.",
        ],
    }


def export_text(result, fmt):
    lines = [("# " if fmt == "md" else "") + result["title"], ""]
    for b in result["breakdown"]:
        lines.append(("- " if fmt == "md" else "") + b)
    lines.append("")
    lines.append("Issues by row:")
    if not result["issues"]:
        lines.append("(no issues found)")
    for item in result["issues"]:
        lines.append("Row %d: %s" % (item["row"], "; ".join(item["issues"])))
    lines.append("")
    lines.append("Cleaned CSV:")
    lines.append(result["cleaned_csv"].rstrip("\n"))
    lines.append("")
    for f in result["footnotes"]:
        lines.append(("- " if fmt == "md" else "") + f)
    return "\n".join(lines) + "\n"
