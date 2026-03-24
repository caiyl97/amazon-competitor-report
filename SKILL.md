---
name: amazon-competitor-report
description: Generate Amazon competitor analysis reports from one or more ASINs or provided competitor data. Use when users ask for Amazon competitor reports, ASIN-based benchmarking, listing analysis, pricing/review comparisons, or when building an agent that must support both online data fetching and offline data-provided analysis.
---

# Amazon Competitor Report

## Overview
Build a structured Amazon competitor report from ASINs and/or provided data. Support dual modes: online fetch (if available) and offline analysis (data provided).

## Workflow Decision Tree
1. Read input payload and determine `mode` (`auto`, `online`, `offline`).
2. If `mode` is `online` or `auto` and `asins` exist, attempt online fetch.
3. If online fetch fails or is unavailable, fall back to `data` when present.
4. Normalize fields, note missing data, then generate the report.
5. If no data is available, return a clear error requesting `data` or enabling online fetch.

## Input Contract
- Use the JSON schema in `references/input_schema.json` as the canonical input format.
- Support `asins` only (online), `data` only (offline), or both (auto fallback).

## Output Structure
- Use the structure in `references/report_template.md` as the default report layout.
- The report is Markdown or plain text; keep section headings and table layout consistent.

## Scripts
- `scripts/amazon_competitor_report.py` is the main generator.
  - Reads JSON from `--input` or stdin.
  - Writes report to `--output` or stdout.
- `scripts/online_fetcher.py` provides online fetch backends.
  - Playwright (browser automation) or Crawlbase (HTML fetch API).

### Example (offline)
```bash
python scripts/amazon_competitor_report.py --input input.json --output report.md
```

### Example (auto)
```bash
python scripts/amazon_competitor_report.py --input input.json
```

## Online Integration Notes
- Implemented backends: Playwright and Crawlbase.
- Set `requirements.fetcher` or env `AMZ_FETCHER` to `playwright` or `crawlbase`.
- For Crawlbase, set `CRAWLBASE_TOKEN` or `CRAWLBASE_JS_TOKEN`.
- If online access is not available, ensure callers pass `data` per `input_schema.json`.

## Error Handling
- If `online` mode is selected but fetching is not wired, return a clear message to provide `data`.
- If fields are missing, keep the report sections and add "data missing" hints.
