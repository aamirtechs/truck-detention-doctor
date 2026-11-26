# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a worst-offenders table

Title: Show the loads with the most money left on the table

Description: After the per-broker summary, print a short table
of the five loads with the largest left on the table amount
(load id, broker, billable, billed, collected, left), so a
dispatcher can see at a glance which loads to chase first.
Loads with no billable amount are excluded. Ties should
break by load id.

Difficulty: Easy

Acceptance criteria: the table appears in text output with the
correct top five for the sample file (L-103 at $260.00 left
first, then L-113 at $210.00, L-111 at $165.00, L-102 at
$150.00, and L-116 at $50.00, winning the tie with L-117 on
load id); JSON output is unchanged; a test checks the table
rows.

## 2. Add a monthly detention trend

Title: Show billable and collected amounts per month

Description: Add a --monthly flag that prints, after the
per-broker summary, one line per check-out month (month,
loads, billable amount, collected amount, left on the
table), so a carrier can see whether detention billing
keeps up month to month. Months are counted from the
check_out date. Loads with no readable check-out date are
left out of the table.

Difficulty: Easy

Acceptance criteria: the monthly table appears with the
correct amounts for the sample file (2026-10: 14 loads,
$2,165.00 billable, $1,485.00 collected; 2026-11: 8 loads,
$687.50 billable, $737.50 collected; 2026-12: 1 load, $0.00
billable, $300.00 collected, the load whose check-out is in
the future; the malformed row is skipped and never appears);
JSON output is unchanged; a test checks the monthly rows.

## 3. Support a custom billed-hours tolerance

Title: Let teams set the billed-hours mismatch tolerance

Description: The billed-hours mismatch rule allows a
difference of 15 minutes between the implied billed hours
and the computed billable hours, so normal rounding does
not flag a load. Add a --mismatch-minutes flag that sets
that tolerance in minutes. When the flag is absent, the
tolerance stays 15 minutes.

Difficulty: Easy

Acceptance criteria: with --mismatch-minutes 0 a new
billed-hours-mismatch warning appears for L-110 (billed
$75.00 at $80.00 per hour implies 0.94 billed hours against
1 billable hour), and with --mismatch-minutes 60 the
billed-hours-mismatch warning for L-117 disappears from the
sample report while L-102 stays (its implied hours are 2
hours short, over the 60 minute tolerance); a test covers
both cases; README documents the flag.

## 4. Report the single largest unbilled load in the summary

Title: Print the largest unbilled detention load

Description: Add one line to the text summary naming the
largest unbilled detention load (load id, broker, billable
hours, billable amount), so a carrier can act on the worst
case without reading every finding. When nothing is
unbilled, the line is omitted.

Difficulty: Easy

Acceptance criteria: the line appears for the sample file
naming L-103, Beta Freight, 4 billable hours, $260.00; it
is absent for the clean file; JSON output is unchanged; a
test checks both cases.
