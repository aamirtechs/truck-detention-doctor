# truck-detention-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/truck-detention-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/truck-detention-doctor/issues)

A zero-dependency Python CLI that audits a carrier's
detention billing CSV export for the detention money that
small carriers leave on the table: detention billed below
the contracted rate, detention never billed at all (a wait
past free time with no claim filed), claims filed past the
broker deadline, detention paid below the billed amount,
duplicate claims for one load, billed hours that do not
match check-in to check-out minus free time, and bad data
such as malformed rows, invalid amounts and timestamps,
and missing dates. It also totals what was billable, what
was billed, what was collected, and what was left on the
table, with a per-broker summary, so a dispatcher can see
which brokers to chase and which to stop booking.

Detention is the time a driver waits at a shipper or
receiver past the free time in the rate confirmation,
usually two hours. ATRI puts the average wait at about
3.5 hours, FMCSA estimates detention costs drivers 1.1 to
1.3 billion dollars a year in lost wages, and ATRI 2024
research puts the industry loss at 15.1 billion dollars a
year, with fewer than half of detention invoices actually
paid. The calculators that exist work out what one stop is
worth. This tool audits the carrier's own billing export,
offline, and adds up what should have been collected.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install truck-detention-doctor
```

Or run it straight from the source checkout:

```bash
python3 truck_detention_doctor.py examples/detention.csv
```

## Input format

A CSV export with a header row, one row per load.
Columns used: `load_id` (or `load`, `id`), `broker`,
`shipper`, `appointment_at`, `check_in`, `check_out`,
`free_hours`, `detention_rate`, `billed_amount`,
`paid_amount`, and `claim_filed_at`. Extra columns are
ignored, so a full detention billing export works as-is.
A UTF-8 BOM header is handled. Only `load_id` is
required; the other columns are optional, and the checks
that need a missing column are skipped.

`shipper` also accepts `shipper_receiver`, `receiver`,
`facility`, or `location`; `appointment_at` also accepts
`appointment` or `appointment_time`; `check_in` also
accepts `check_in_at` or `checkin`; `check_out` also
accepts `check_out_at` or `checkout`; `free_hours` also
accepts `free_time_hours` or `free_time`;
`detention_rate` also accepts `rate`, `rate_per_hour`, or
`hourly_rate`; `billed_amount` also accepts `billed` or
`billed_detention`; `paid_amount` also accepts `paid` or
`paid_detention`; `claim_filed_at` also accepts
`claim_filed`, `claim_date`, or `claim_filed_date`.

Billable hours are check-out minus check-in minus free
hours, floored at zero and rounded to two decimals. The
billable amount is billable hours times the detention
rate, in Decimal cents math. A row with no `free_hours`
uses `--free-hours` (default 2). Dates accept ISO 8601
with or without a timezone (`2026-10-01 09:00`,
`2026-10-01T09:30:00Z`, `2026-10-01`), plus
day/month/year and month/day/year forms. A date with no
timezone is read as UTC. Amounts accept a plain number,
with an optional dollar sign and thousands commas
(`$2,500.00`).

```csv
load_id,broker,shipper,appointment_at,check_in,check_out,free_hours,detention_rate,billed_amount,paid_amount,claim_filed_at
L-101,Acme Logistics,Walmart DC 6012,2026-10-01 08:00,2026-10-01 08:00,2026-10-01 12:30,2,75.00,187.50,187.50,2026-10-02
L-102,Acme Logistics,Target DC 554,2026-10-05 09:00,2026-10-05 09:15,2026-10-05 15:15,2,75.00,150.00,150.00,2026-10-06
L-103,Beta Freight,Kroger DC 88,2026-10-07 07:00,2026-10-07 07:00,2026-10-07 13:00,2,65.00,,,
L-104,Beta Freight,Sysco Atlanta,2026-10-09 10:00,2026-10-09 10:00,2026-10-09 14:00,2,65.00,130.00,130.00,2026-10-20
L-105,Gamma Transport,US Foods Dallas,2026-10-12 06:00,2026-10-12 06:30,2026-10-12 10:30,2,70.00,140.00,100.00,2026-10-13
```

An empty `billed_amount` means nothing was billed, and an
empty `paid_amount` means nothing has been collected yet.
A load with no claim filed and nothing billed is an
unbilled detention error; a billed load with no payment
recorded is simply outstanding, not underpaid.

## What it checks

Errors, the ones that mean unbilled, underbilled,
underpaid, or badly recorded money:

* `underbilled-rate`: the billed amount is below the
  contracted rate for the billable hours, with the
  shortfall. A difference of one cent or less is ignored
  as rounding.
* `unbilled-detention`: the load waited past free time
  but no claim was filed and nothing was billed.
* `late-claim`: the claim was filed more than
  `--claim-days` (default 7) after check-out, with the
  days late.
* `underpaid-detention`: the paid amount is below the
  billed amount, with the shortfall.
* `duplicate-claim`: the same load id twice in the
  export, so the detention was claimed twice.
* `malformed-row`: a row with the wrong number of fields.
  The row is skipped and reported, never a crash.
* `invalid-timestamp`: a date field that matches no known
  format. The row is still audited on the fields that did
  parse.
* `future-timestamp`: a check-in, check-out, or claim
  filed date after `--as-of` (default now). An
  appointment time in the future is normal and is never
  flagged here.
* `invalid-amount`: a detention rate, billed amount, or
  paid amount that is not a valid non-negative number.
  It is left out of the money totals.
* `missing-times`: a check-in or check-out left empty, so
  the wait time cannot be computed.
* `checkout-before-checkin`: check-out earlier than
  check-in.
* `claim-before-checkout`: the claim filed date is before
  check-out, so the claim was filed before the wait
  ended.

Warnings, patterns worth investigating:

* `billed-hours-mismatch`: the billed amount at the
  contracted rate implies a different number of billed
  hours than check-in to check-out minus free time, by
  more than 15 minutes.
* `overbilled-rate`: the billed amount is above the
  contracted rate for the billable hours.
* `billed-no-detention`: the load waited inside the free
  time but money was billed anyway.
* `billed-no-claim`: money was billed but no claim filed
  date was recorded, so the claim cannot be chased.
* `low-detention-rate`: the detention rate is below
  `--min-rate` (default $50) per hour.
* `missing-rate`: the load waited past free time but no
  detention rate was recorded, so the billable amount
  could not be computed.
* `invalid-free-hours`: a `free_hours` that is not a
  number of hours. The `--free-hours` default is used
  instead.
* `missing-broker`: a load with no broker name, so it
  cannot be counted in the per-broker summary.

The summary reports the total billable, total billed,
total collected, and left on the table amounts with
Decimal cents math, the counts of loads with detention,
unbilled detention loads, and underpaid loads, and a
per-broker table with load count, billable, billed,
collected, and left on the table amounts.

## Usage

```bash
python3 truck_detention_doctor.py examples/detention.csv --as-of 2026-11-18
```

Captured output:

```
ERROR [invalid-amount] L-112: detention_rate 'abc' is not a valid non-negative amount, so the billable amount could not be computed
ERROR [invalid-amount] L-113: billed_amount 'lots' is not a valid non-negative amount, so it was left out of the money totals
ERROR [invalid-timestamp] L-114: check_in 'not-a-time' is not a readable date
ERROR [future-timestamp] L-115: check_out 2026-12-05 12:00 is after the as-of date 2026-11-18 00:00
ERROR [duplicate-claim] L-101: load id appears more than once in the export, so the detention was claimed twice
ERROR [malformed-row] row 18: row has 12 fields but the header has 11, so the row was skipped
ERROR [missing-times] L-120: check_in is empty, so the wait time cannot be computed
WARNING [invalid-free-hours] L-121: free_hours 'two' is not a valid number of hours, so the default of 2 hours was used
ERROR [underbilled-rate] L-102: billed $150.00 but the contracted rate gives $300.00 for 4 billable hours, $150.00 short
WARNING [billed-hours-mismatch] L-102: billed $150.00 at $75.00 per hour implies 2 billed hours, but check-in to check-out minus free time gives 4 billable hours
ERROR [unbilled-detention] L-103: load waited 4 billable hours worth $260.00 but no claim was filed and nothing was billed
ERROR [late-claim] L-104: claim filed 2026-10-20, 3 days after the 7-day deadline (2026-10-16)
ERROR [underpaid-detention] L-105: paid $100.00 against a billed $140.00, $40.00 short
WARNING [billed-no-detention] L-106: load waited inside the free time but $50.00 was billed anyway
WARNING [low-detention-rate] L-108: detention_rate $45.00 is below the minimum of $50.00 per hour
ERROR [underbilled-rate] L-110: billed $75.00 but the contracted rate gives $80.00 for 1 billable hour, $5.00 short
WARNING [billed-no-claim] L-111: billed $165.00 but no claim_filed_at was recorded, so the claim cannot be chased
WARNING [missing-rate] L-112: load waited 3 billable hours but no detention_rate was recorded, so the billable amount could not be computed
ERROR [underpaid-detention] L-116: paid $150.00 against a billed $200.00, $50.00 short
ERROR [underbilled-rate] L-117: billed $100.00 but the contracted rate gives $150.00 for 3 billable hours, $50.00 short
WARNING [billed-hours-mismatch] L-117: billed $100.00 at $50.00 per hour implies 2 billed hours, but check-in to check-out minus free time gives 3 billable hours
ERROR [checkout-before-checkin] L-119: check_out 2026-11-12 08:00 is before check_in 2026-11-12 09:00
ERROR [claim-before-checkout] L-122: claim_filed_at 2026-11-15 is before check_out 2026-11-16, so the claim was filed before the wait ended

Loads: 23, findings: 23, errors: 16, warnings: 7
Total billable: $2,852.50, total billed: $2,777.50, total collected: $2,522.50, left on the table: $330.00
Loads with detention: 18, unbilled detention loads: 1, underpaid loads: 2

Per-broker summary:
broker            loads     billable       billed    collected         left
Acme Logistics        4      $675.00      $575.00      $575.00      $100.00
Beta Freight          2      $390.00      $130.00      $130.00      $260.00
Delta Carriers        2      $225.00      $225.00      $225.00        $0.00
Echo Freight          2      $360.00      $355.00      $355.00        $5.00
Foxtrot Lines         2      $165.00      $265.00      $100.00       $65.00
Gamma Transport       1      $140.00      $140.00      $100.00       $40.00
Golf Logistics        1      $210.00        $0.00        $0.00      $210.00
Hotel Freight         2        $0.00      $450.00      $450.00     $-450.00
Iron Horse Logistics      2      $350.00      $300.00      $250.00      $100.00
Juliet Freight        2       $37.50       $37.50       $37.50        $0.00
Kilo Transport        2      $150.00      $150.00      $150.00        $0.00
Lima Logistics        1      $150.00      $150.00      $150.00        $0.00
```

The sample has 24 rows; the malformed row 18 is skipped, so
23 loads are audited. The headline numbers are $2,852.50
billable, $2,777.50 billed, $2,522.50 collected, and
$330.00 left on the table. Beta Freight holds the whole
unbilled load (L-103, $260.00 never claimed), L-102 was
billed $150.00 short, and L-105 and L-116 were paid
$40.00 and $50.00 short. Hotel Freight shows a negative
left amount because its two loads billed $450.00 while
their billable amounts could not be computed (L-114 has
an unreadable check-in, L-115 has a check-out in the
future), so the billed money is counted but no billable
amount is.

Use it as a CI gate: `--check` exits 1 when any error is
found, and 0 otherwise. On the sample above it exits 1:

```bash
python3 truck_detention_doctor.py examples/detention.csv --as-of 2026-11-18 --check
```

On `examples/clean.csv`, four clean loads, it exits 0:

```
Loads: 4, findings: 0, errors: 0, warnings: 0
Total billable: $450.00, total billed: $450.00, total collected: $450.00, left on the table: $0.00
Loads with detention: 3, unbilled detention loads: 0, underpaid loads: 0

Per-broker summary:
broker            loads     billable       billed    collected         left
Acme Logistics        1      $150.00      $150.00      $150.00        $0.00
Beta Freight          1        $0.00        $0.00        $0.00        $0.00
Delta Carriers        1      $240.00      $240.00      $240.00        $0.00
Gamma Transport       1       $60.00       $60.00       $60.00        $0.00

All loads clean.
```

With `--strict`, `--check` also fails on warnings.
`examples/warnings-only.csv` has one load at a $40.00 rate
and one billed load with no claim filed date, so it passes
`--check` (exit 0) and fails `--check --strict` (exit 1).
With a longer claim deadline the late claim drops out of
the sample report:

```bash
python3 truck_detention_doctor.py examples/detention.csv --as-of 2026-11-18 --claim-days 30 --check
```

That run still exits 1 on the sample's errors, but the
`late-claim` error for L-104 is gone, leaving 22 findings
and 15 errors. With a lower minimum rate the low-rate
warning drops out instead:

```bash
python3 truck_detention_doctor.py examples/detention.csv --as-of 2026-11-18 --min-rate 40 --check
```

That run leaves 22 findings and 6 warnings, with the
`low-detention-rate` warning for L-108 gone.

`--json` emits the summary, the per-broker table, and the
findings as JSON (money amounts as strings, to keep the
cents exact), and `--out` writes the report to a file.

## Options

| Flag | Meaning |
| --- | --- |
| `--free-hours` | Free hours before detention starts when a row leaves free_hours blank (default: 2) |
| `--min-rate` | A detention rate below this many dollars per hour is flagged as low (default: 50) |
| `--claim-days` | A claim filed more than this many days after check-out is late (default: 7) |
| `--as-of` | Date to compare timestamps against, for example 2026-11-18 (default: now) |
| `--json` | Emit JSON instead of text |
| `--check` | Exit 1 if any error is found |
| `--strict` | With --check, also exit 1 on warnings |
| `--out` | Write the report to a file |

## Edge cases

* A row with too many or too few fields is a malformed-row
  error and is skipped; the rest of the file is still
  audited.
* A bad date is an invalid-timestamp error, and the row is
  still audited on the fields that did parse, so one bad
  date never hides the other problems on the load.
* Money totals use the recorded amounts: a load marked
  with a billed amount counts as billed even when its
  check-in is bad, and the bad date is itself an error.
  A load whose billable amount cannot be computed (bad
  rate, missing times, or a future check-out) is left out
  of the billable total, so the totals only ever add up
  real numbers.
* The billable amount is skipped entirely when check-out
  is in the future or before check-in, so a misdated row
  cannot invent detention money.
* A one cent difference between billed and expected is
  ignored as rounding, and a billed-hours difference of
  15 minutes or less is ignored, so normal rounding does
  not flag a load.
* A blank line in the file is skipped silently. A load
  with no broker is grouped under `(no broker)` in the
  per-broker table.
* `--as-of` makes runs reproducible: without it, the
  future-timestamp check compares against the current time.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

75 tests, all passing: timestamp, money, and hours
parsing, header aliases and BOM handling, billable hours
and amount math, free hours defaults and invalid values,
malformed rows, duplicate load ids, invalid and future
timestamps, missing times, underbilled, unbilled, late
claim, underpaid, billed-hours mismatch, low rate,
billed-no-claim, billed-no-detention, overbilled,
impossible date orderings, summary counts and money
totals, per-broker tables, text and JSON output, and
`--check` and `--strict` exit codes. The same 75 tests
pass under pytest.

## License

MIT. See [LICENSE](LICENSE).
