# Changelog

## 1.0.0 - 2026-11-24

Initial release.

* Detention billing audit over a carrier's detention
  billing CSV export: detention billed below the
  contracted rate, detention never billed at all (a wait
  past free time with no claim filed), claims filed past
  the broker deadline, detention paid below the billed
  amount, duplicate claims for one load, and billed hours
  that do not match check-in to check-out minus free time.
* Totals for billable, billed, collected, and left on the
  table, with Decimal cents math, plus a per-broker
  summary table with load count, billable, billed,
  collected, and left on the table amounts.
* Billable hours are check-out minus check-in minus free
  hours, floored at zero and rounded to two decimals; a
  row with no free hours uses the --free-hours default
  (2 hours, the industry standard).
* Data quality checks: duplicate load ids, malformed
  rows, invalid or future timestamps, invalid amounts and
  free hours, missing check-in or check-out times, and
  impossible date orderings (check-out before check-in,
  claim filed before check-out).
* A one cent difference between billed and expected is
  ignored as rounding, and a billed-hours difference of
  15 minutes or less is ignored, so normal rounding does
  not flag a load.
* Defensive timestamp parsing (ISO 8601 with or without a
  timezone, plus common day/month/year forms); a bad row
  is reported as a finding and never crashes the run.
  UTF-8 BOM headers and extra columns handled.
* Findings carry a load id or broker name, a rule name, a
  severity (error or warning), and a message; errors and
  warnings are counted in the summary.
* Text and --json output, --out file output, --free-hours,
  --min-rate, --claim-days, and --as-of thresholds, and a
  --check CI gate that exits 1 on errors (and on warnings
  with --strict).
* Zero dependencies, Python 3.9 or newer.
