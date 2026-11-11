#!/usr/bin/env python3
"""Sim tests for sales-register-cleaner (no server). Run: python3 test_sim.py"""
import sys

import sales_engine

PASSED = 0
FAILED = []


def check(name, cond, extra=""):
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILED.append("%s %s" % (name, extra))


CSV = """date,invoice_no,party,taxable_value,gst_amount,total
2026-11-01,INV-1, acme traders ,10000,1800,11800
2026-11-01,INV-1,Acme Traders,10000,1800,11800
2026-11-02,INV-2,Beta Stores,5000,900,6000
2026-11-03,,Gamma Mart,2000,360,2360
05/11/2026,INV-4,Delta Co,,360,2360
2026-11-05,INV-5,Epsilon Ltd,1000,180,1180
"""


def main():
    r = sales_engine.build(sales_engine.parse_inputs({"csv_text": CSV}))
    check("total 6", r["total_rows"] == 6)
    check("duplicate rows [2]", r["duplicate_rows"] == [2], str(r["duplicate_rows"]))
    check("mismatch count 1", r["total_mismatch_count"] == 1, str(r["total_mismatch_count"]))
    check("missing invoice 1", r["missing_invoice_count"] == 1)
    check("missing taxable 1", r["missing_taxable_count"] == 1)
    check("inconsistent date 1", r["inconsistent_date_count"] == 1)
    check("rows with issues 4", r["rows_with_issues"] == 4, str(r["rows_with_issues"]))
    check("cleaned keeps all rows", len(r["cleaned_rows"]) == 6)
    check("party title-cased", r["cleaned_rows"][0]["party"] == "Acme Traders")
    check("date normalised", r["cleaned_rows"][4]["date"] == "2026-11-05")
    check("cleaned csv header", r["cleaned_csv"].startswith("date,invoice_no,party,taxable_value,gst_amount,total"))
    # within Rs 1.00 tolerance is NOT a mismatch (rounding allowance)
    r2 = sales_engine.build(sales_engine.parse_inputs({"csv_text":
        "date,invoice_no,party,taxable_value,gst_amount,total\n"
        "2026-11-01,INV-1,Acme,10000,1800,11800.50\n"}))
    check("0.50 diff tolerated", r2["total_mismatch_count"] == 0)
    # 1.01 diff IS a mismatch
    r3 = sales_engine.build(sales_engine.parse_inputs({"csv_text":
        "date,invoice_no,party,taxable_value,gst_amount,total\n"
        "2026-11-01,INV-1,Acme,10000,1800,11801.01\n"}))
    check("1.01 diff flagged", r3["total_mismatch_count"] == 1)
    # clean register: zero issues
    r4 = sales_engine.build(sales_engine.parse_inputs({"csv_text":
        "date,invoice_no,party,taxable_value,gst_amount,total\n"
        "2026-11-01,INV-1,Acme,10000,1800,11800\n"}))
    check("clean register zero issues", r4["rows_with_issues"] == 0)
    # validation
    for bad, why in [
        ({"csv_text": ""}, "empty csv"),
        ({"csv_text": "foo,bar\n1,2\n"}, "no known columns"),
        ({"csv_text": "date,invoice_no\n"}, "header only"),
        ({}, "no csv"),
        ("not a dict", "non-dict payload"),
    ]:
        try:
            sales_engine.parse_inputs(bad)
            check("reject: " + why, False, "no ValueError")
        except ValueError:
            check("reject: " + why, True)
    md = sales_engine.export_text(r, "md")
    check("export md has mismatch note", "mismatch" in md.lower())
    check("export txt lists issues", "Row 3" in sales_engine.export_text(r, "txt"))
    print("%d passed, %d failed" % (PASSED, len(FAILED)))
    for f in FAILED:
        print("FAIL:", f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
