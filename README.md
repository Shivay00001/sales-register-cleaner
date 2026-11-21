# Sales Register Cleaner

Built by [VisionQuantech](https://visionquantech.com) — AI agents, apps & tools for small businesses.

Paste a sales-register CSV (invoice no, date, party, taxable value, GST). Normalises, finds duplicate rows, flags missing fields and inconsistent dates, checks taxable + GST against the total, and outputs a cleaned CSV + issues report.

## Run

```bash
python3 app.py            # http://localhost:8000
PORT=9001 python3 app.py  # custom port
```

Stdlib only. No keys, no sign-in, nothing uploaded. Local JSON storage under `data/`.

## Tests

```bash
python3 test_sim.py    # engine tests, no server
python3 test_live.py   # live-server HTTP tests
```

## Rules

- Normalisation: trim + collapse spaces, party title case, invoice no. upper case; dates parsed (DD/MM/YYYY, DD-MM-YYYY, DD-Mon-YYYY, YYYY-MM-DD) to ISO.
- Duplicate = exact match of the whole row after normalisation.
- Total check (arithmetic only): |taxable + GST - total| > Rs 1.00 is flagged. The Rs 1.00 tolerance is a rounding allowance, stated here, not a tax rule.