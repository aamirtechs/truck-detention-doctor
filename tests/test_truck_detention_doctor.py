"""Tests for truck-detention-doctor."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import truck_detention_doctor as tdd

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "examples")

AS_OF = datetime(2026, 11, 18, tzinfo=timezone.utc)

HEADER = ("load_id,broker,shipper,appointment_at,check_in,check_out,"
          "free_hours,detention_rate,billed_amount,paid_amount,"
          "claim_filed_at\n")


def write_csv(content):
    """Write content to a temp CSV file and return its path."""
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".csv", delete=False, encoding="utf-8")
    handle.write(content)
    handle.close()
    return handle.name


def row(load_id="L-1", broker="Acme Logistics", shipper="Walmart DC",
        appointment="2026-10-01 08:00", check_in="2026-10-01 08:00",
        check_out="2026-10-01 12:00", free_hours="2",
        rate="75.00", billed="150.00", paid="150.00",
        claim="2026-10-02"):
    """Build one CSV row with the standard columns."""
    return ",".join([load_id, broker, shipper, appointment, check_in,
                     check_out, free_hours, rate, billed, paid,
                     claim]) + "\n"


def parse(content, as_of=AS_OF, **kwargs):
    """Parse CSV content and return (loads, findings)."""
    return tdd.parse_csv(write_csv(content), as_of, **kwargs)


def audit(content, as_of=AS_OF, **kwargs):
    """Parse CSV content and audit it, returning all findings."""
    loads, findings = parse(content, as_of)
    findings.extend(tdd.audit(loads, as_of, **kwargs))
    return loads, findings


def rules(findings):
    """Return the sorted rule names of a findings list."""
    return sorted(item.rule for item in findings)


def by_rule(findings, rule):
    """Return the findings with one rule name."""
    return [item for item in findings if item.rule == rule]


class TestParsing(unittest.TestCase):
    """Timestamp, money, and hours parsing."""

    def test_parse_timestamp_iso(self):
        parsed = tdd.parse_timestamp("2026-10-01T09:30:00Z")
        self.assertEqual(parsed,
                         datetime(2026, 10, 1, 9, 30,
                                  tzinfo=timezone.utc))

    def test_parse_timestamp_date_only(self):
        parsed = tdd.parse_timestamp("2026-10-02")
        self.assertEqual(parsed,
                         datetime(2026, 10, 2, tzinfo=timezone.utc))

    def test_parse_timestamp_space_form(self):
        parsed = tdd.parse_timestamp("2026-10-01 08:00")
        self.assertEqual(parsed,
                         datetime(2026, 10, 1, 8, 0,
                                  tzinfo=timezone.utc))

    def test_parse_timestamp_invalid(self):
        self.assertIsNone(tdd.parse_timestamp("not-a-date"))
        self.assertIsNone(tdd.parse_timestamp(""))
        self.assertIsNone(tdd.parse_timestamp(None))

    def test_parse_money_plain_and_formatted(self):
        self.assertEqual(tdd.parse_money("150.00"),
                         (Decimal("150.00"), True))
        self.assertEqual(tdd.parse_money("$1,250.50"),
                         (Decimal("1250.50"), True))

    def test_parse_money_empty_is_valid(self):
        self.assertEqual(tdd.parse_money(""), (None, True))
        self.assertEqual(tdd.parse_money(None), (None, True))

    def test_parse_money_invalid(self):
        self.assertEqual(tdd.parse_money("lots")[1], False)
        self.assertEqual(tdd.parse_money("-50.00")[1], False)

    def test_parse_hours(self):
        self.assertEqual(tdd.parse_hours("2"), (Decimal("2"), True))
        self.assertEqual(tdd.parse_hours("1.5"),
                         (Decimal("1.5"), True))
        self.assertEqual(tdd.parse_hours(""), (None, True))
        self.assertEqual(tdd.parse_hours("two")[1], False)
        self.assertEqual(tdd.parse_hours("-1")[1], False)

    def test_header_aliases(self):
        content = ("id,broker,facility,appointment,checkin,checkout,"
                   "free_time,rate,billed,paid,claim_date\n"
                   + row())
        loads, findings = parse(content)
        self.assertEqual(len(loads), 1)
        self.assertEqual(loads[0]["billable_amount"],
                         Decimal("150.00"))
        self.assertEqual(findings, [])

    def test_bom_header(self):
        content = "\ufeff" + HEADER + row()
        loads, findings = parse(content)
        self.assertEqual(len(loads), 1)
        self.assertEqual(findings, [])

    def test_extra_columns_ignored(self):
        content = HEADER.replace(
            "claim_filed_at\n", "claim_filed_at,notes\n") \
            + row().rstrip("\n") + ",extra note\n"
        loads, findings = parse(content)
        self.assertEqual(len(loads), 1)
        self.assertEqual(findings, [])

    def test_missing_id_column(self):
        content = ("broker,check_in,check_out\n"
                   "Acme,2026-10-01 08:00,2026-10-01 12:00\n")
        with self.assertRaises(ValueError):
            parse(content)

    def test_empty_file(self):
        with self.assertRaises(ValueError):
            parse("")

    def test_missing_file(self):
        with self.assertRaises(ValueError):
            tdd.parse_csv("/nonexistent/detention.csv", AS_OF)


class TestBillableMath(unittest.TestCase):
    """Wait time, billable hours, and billable amount math."""

    def test_wait_minus_free_time(self):
        loads, _ = parse(HEADER + row())
        self.assertEqual(loads[0]["wait_hours"], Decimal("4.00"))
        self.assertEqual(loads[0]["billable_hours"], Decimal("2.00"))
        self.assertEqual(loads[0]["billable_amount"],
                         Decimal("150.00"))

    def test_wait_inside_free_time(self):
        loads, _ = parse(HEADER + row(
            check_out="2026-10-01 09:30", billed="", paid="",
            claim=""))
        self.assertEqual(loads[0]["wait_hours"], Decimal("1.50"))
        self.assertEqual(loads[0]["billable_hours"], Decimal("0.00"))
        self.assertEqual(loads[0]["billable_amount"],
                         Decimal("0.00"))

    def test_half_hour_billable(self):
        loads, _ = parse(HEADER + row(
            check_out="2026-10-01 10:30", billed="37.50",
            paid="37.50"))
        self.assertEqual(loads[0]["billable_hours"], Decimal("0.50"))
        self.assertEqual(loads[0]["billable_amount"],
                         Decimal("37.50"))

    def test_free_hours_default_used_when_blank(self):
        loads, _ = parse(HEADER + row(free_hours=""))
        self.assertEqual(loads[0]["free_hours"], Decimal("2"))
        self.assertEqual(loads[0]["billable_hours"], Decimal("2.00"))

    def test_free_hours_flag_overrides_default(self):
        loads, _ = parse(HEADER + row(free_hours=""),
                         free_hours_default=Decimal("3"))
        self.assertEqual(loads[0]["billable_hours"], Decimal("1.00"))

    def test_invalid_free_hours_uses_default(self):
        loads, findings = parse(HEADER + row(free_hours="two"))
        self.assertEqual(rules(findings), ["invalid-free-hours"])
        self.assertEqual(loads[0]["free_hours"], Decimal("2"))
        self.assertEqual(loads[0]["billable_amount"],
                         Decimal("150.00"))

    def test_missing_rate_leaves_billable_unknown(self):
        loads, _ = parse(HEADER + row(rate=""))
        self.assertEqual(loads[0]["billable_hours"], Decimal("2.00"))
        self.assertIsNone(loads[0]["billable_amount"])

    def test_invalid_rate_leaves_billable_unknown(self):
        loads, findings = parse(HEADER + row(rate="abc"))
        self.assertEqual(rules(findings), ["invalid-amount"])
        self.assertIsNone(loads[0]["billable_amount"])

    def test_checkout_before_checkin_skips_math(self):
        loads, _ = parse(HEADER + row(
            check_in="2026-10-01 09:00",
            check_out="2026-10-01 08:00"))
        self.assertIsNone(loads[0]["wait_hours"])
        self.assertIsNone(loads[0]["billable_amount"])

    def test_future_checkout_skips_math(self):
        loads, findings = parse(HEADER + row(
            check_out="2026-12-05 12:00"))
        self.assertEqual(rules(findings), ["future-timestamp"])
        self.assertIsNone(loads[0]["wait_hours"])


class TestBadData(unittest.TestCase):
    """Malformed rows, duplicates, and bad dates."""

    def test_malformed_row_skipped(self):
        content = HEADER + row() + row(load_id="L-2") \
            .rstrip("\n") + ",extra-field\n"
        loads, findings = parse(content)
        self.assertEqual(len(loads), 1)
        self.assertEqual(rules(findings), ["malformed-row"])

    def test_duplicate_load_id(self):
        content = HEADER + row() + row()
        loads, findings = parse(content)
        self.assertEqual(len(loads), 2)
        self.assertEqual(rules(findings), ["duplicate-claim"])

    def test_invalid_timestamp(self):
        loads, findings = parse(HEADER + row(check_in="not-a-time"))
        self.assertEqual(rules(findings), ["invalid-timestamp"])
        self.assertIsNone(loads[0]["check_in"])

    def test_future_claim_filed(self):
        loads, findings = parse(HEADER + row(claim="2026-12-01"))
        self.assertEqual(rules(findings), ["future-timestamp"])

    def test_future_appointment_is_not_flagged(self):
        loads, findings = parse(HEADER + row(
            appointment="2026-12-01 08:00"))
        self.assertEqual(findings, [])

    def test_missing_check_in(self):
        loads, findings = parse(HEADER + row(check_in=""))
        self.assertEqual(rules(findings), ["missing-times"])
        self.assertIsNone(loads[0]["billable_amount"])

    def test_missing_check_out(self):
        loads, findings = parse(HEADER + row(check_out=""))
        self.assertEqual(rules(findings), ["missing-times"])

    def test_invalid_billed_amount(self):
        loads, findings = parse(HEADER + row(billed="lots"))
        self.assertEqual(rules(findings), ["invalid-amount"])
        self.assertIsNone(loads[0]["billed"])

    def test_invalid_paid_amount(self):
        loads, findings = parse(HEADER + row(paid="lots"))
        self.assertEqual(rules(findings), ["invalid-amount"])

    def test_negative_amount_invalid(self):
        loads, findings = parse(HEADER + row(billed="-10.00"))
        self.assertEqual(rules(findings), ["invalid-amount"])

    def test_blank_lines_skipped(self):
        content = HEADER + row() + "\n" + row(load_id="L-2")
        loads, findings = parse(content)
        self.assertEqual(len(loads), 2)
        self.assertEqual(findings, [])


class TestDetentionRules(unittest.TestCase):
    """The detention billing rules."""

    def test_clean_load_has_no_findings(self):
        _, findings = audit(HEADER + row())
        self.assertEqual(findings, [])

    def test_underbilled_rate(self):
        _, findings = audit(HEADER + row(billed="100.00",
                                         paid="100.00"))
        self.assertEqual(rules(findings),
                         ["billed-hours-mismatch", "underbilled-rate"])
        self.assertIn("$50.00 short",
                      by_rule(findings, "underbilled-rate")[0].message)

    def test_one_cent_short_is_not_underbilled(self):
        _, findings = audit(HEADER + row(billed="149.99",
                                         paid="149.99"))
        self.assertEqual(findings, [])

    def test_overbilled_rate_is_a_warning(self):
        _, findings = audit(HEADER + row(billed="200.00",
                                         paid="200.00"))
        self.assertEqual(rules(findings),
                         ["billed-hours-mismatch", "overbilled-rate"])
        self.assertEqual(
            by_rule(findings, "overbilled-rate")[0].severity,
            "warning")

    def test_unbilled_detention(self):
        _, findings = audit(HEADER + row(billed="", paid="",
                                         claim=""))
        self.assertEqual(rules(findings), ["unbilled-detention"])
        self.assertEqual(findings[0].severity, "error")

    def test_no_unbilled_when_claim_filed(self):
        _, findings = audit(HEADER + row(billed="", paid=""))
        self.assertEqual(findings, [])

    def test_no_unbilled_when_wait_inside_free_time(self):
        _, findings = audit(HEADER + row(
            check_out="2026-10-01 09:30", billed="", paid="",
            claim=""))
        self.assertEqual(findings, [])

    def test_late_claim(self):
        _, findings = audit(HEADER + row(claim="2026-10-20"))
        self.assertEqual(rules(findings), ["late-claim"])
        self.assertIn("11 days after the 7-day deadline",
                      by_rule(findings, "late-claim")[0].message)

    def test_claim_on_deadline_day_is_not_late(self):
        _, findings = audit(HEADER + row(claim="2026-10-08"))
        self.assertEqual(findings, [])

    def test_claim_days_flag_extends_deadline(self):
        _, findings = audit(HEADER + row(claim="2026-10-20"),
                            claim_days=30)
        self.assertEqual(findings, [])

    def test_underpaid_detention(self):
        _, findings = audit(HEADER + row(paid="100.00"))
        self.assertEqual(rules(findings), ["underpaid-detention"])
        self.assertIn("$50.00 short",
                      by_rule(findings, "underpaid-detention")[0].message)

    def test_unpaid_billed_claim_is_not_underpaid(self):
        _, findings = audit(HEADER + row(paid=""))
        self.assertEqual(findings, [])

    def test_overpaid_is_not_flagged(self):
        _, findings = audit(HEADER + row(paid="200.00"))
        self.assertEqual(findings, [])

    def test_billed_hours_mismatch(self):
        _, findings = audit(HEADER + row(billed="75.00",
                                         paid="75.00"))
        self.assertEqual(rules(findings),
                         ["billed-hours-mismatch", "underbilled-rate"])

    def test_small_mismatch_within_tolerance(self):
        _, findings = audit(HEADER + row(
            check_out="2026-10-01 13:00", rate="60.00",
            billed="179.00", paid="179.00"))
        self.assertEqual(rules(findings), ["underbilled-rate"])

    def test_low_detention_rate(self):
        _, findings = audit(HEADER + row(
            rate="45.00", billed="90.00", paid="90.00"))
        self.assertEqual(rules(findings), ["low-detention-rate"])

    def test_min_rate_flag_raises_floor(self):
        _, findings = audit(HEADER + row(
            rate="45.00", billed="90.00", paid="90.00"),
            min_rate=Decimal("40"))
        self.assertEqual(findings, [])

    def test_rate_at_minimum_is_not_low(self):
        _, findings = audit(HEADER + row(
            rate="50.00", billed="100.00", paid="100.00"))
        self.assertEqual(findings, [])

    def test_billed_no_claim(self):
        _, findings = audit(HEADER + row(claim=""))
        self.assertEqual(rules(findings), ["billed-no-claim"])
        self.assertEqual(findings[0].severity, "warning")

    def test_billed_no_detention(self):
        _, findings = audit(HEADER + row(
            check_out="2026-10-01 09:30", billed="50.00",
            paid="50.00", claim="2026-10-02"))
        self.assertEqual(rules(findings), ["billed-no-detention"])

    def test_missing_rate_warning(self):
        _, findings = audit(HEADER + row(rate=""))
        self.assertEqual(rules(findings), ["missing-rate"])

    def test_checkout_before_checkin(self):
        _, findings = audit(HEADER + row(
            check_in="2026-10-01 09:00",
            check_out="2026-10-01 08:00", billed="", paid="",
            claim=""))
        self.assertEqual(rules(findings), ["checkout-before-checkin"])

    def test_claim_before_checkout(self):
        _, findings = audit(HEADER + row(claim="2026-09-30"))
        self.assertEqual(rules(findings), ["claim-before-checkout"])

    def test_missing_broker_warning(self):
        _, findings = audit(HEADER + row(broker=""))
        self.assertEqual(rules(findings), ["missing-broker"])


class TestSummary(unittest.TestCase):
    """Summary totals and per-broker tables."""

    def test_summary_totals(self):
        loads, findings = audit(HEADER + row()
                                + row(load_id="L-2", billed="",
                                      paid="", claim=""))
        summary = tdd.summarize(loads, findings)
        self.assertEqual(summary["loads"], 2)
        self.assertEqual(summary["detention_loads"], 2)
        self.assertEqual(summary["unbilled_loads"], 1)
        self.assertEqual(summary["total_billable"],
                         Decimal("300.00"))
        self.assertEqual(summary["total_billed"],
                         Decimal("150.00"))
        self.assertEqual(summary["total_collected"],
                         Decimal("150.00"))
        self.assertEqual(summary["left_on_table"],
                         Decimal("150.00"))

    def test_invalid_amount_left_out_of_totals(self):
        loads, findings = audit(HEADER + row(billed="lots"))
        summary = tdd.summarize(loads, findings)
        self.assertEqual(summary["total_billed"], Decimal("0"))
        self.assertEqual(summary["left_on_table"],
                         Decimal("0.00"))

    def test_per_broker_table(self):
        loads, findings = audit(HEADER + row()
                                + row(load_id="L-2",
                                      broker="Beta Freight"))
        summary = tdd.summarize(loads, findings)
        rows = {item["broker"]: item
                for item in summary["per_broker"]}
        self.assertEqual(rows["Acme Logistics"]["loads"], 1)
        self.assertEqual(rows["Beta Freight"]["billable"],
                         Decimal("150.00"))
        self.assertEqual(rows["Acme Logistics"]["left"],
                         Decimal("0.00"))

    def test_no_broker_grouped(self):
        loads, findings = audit(HEADER + row(broker=""))
        summary = tdd.summarize(loads, findings)
        self.assertEqual(summary["per_broker"][0]["broker"],
                         "(no broker)")


class TestOutput(unittest.TestCase):
    """Text, JSON, file, and exit code output."""

    def test_sample_file_counts(self):
        path = os.path.join(EXAMPLES, "detention.csv")
        loads, findings = tdd.parse_csv(path, AS_OF)
        findings.extend(tdd.audit(loads, AS_OF))
        summary = tdd.summarize(loads, findings)
        self.assertEqual(summary["loads"], 23)
        self.assertEqual(summary["findings"], 23)
        self.assertEqual(summary["errors"], 16)
        self.assertEqual(summary["warnings"], 7)
        self.assertEqual(summary["total_billable"],
                         Decimal("2852.50"))
        self.assertEqual(summary["total_billed"],
                         Decimal("2777.50"))
        self.assertEqual(summary["total_collected"],
                         Decimal("2522.50"))
        self.assertEqual(summary["left_on_table"],
                         Decimal("330.00"))
        self.assertEqual(summary["detention_loads"], 18)
        self.assertEqual(summary["unbilled_loads"], 1)
        self.assertEqual(summary["underpaid_loads"], 2)

    def test_clean_file_counts(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        loads, findings = tdd.parse_csv(path, AS_OF)
        findings.extend(tdd.audit(loads, AS_OF))
        summary = tdd.summarize(loads, findings)
        self.assertEqual(summary["loads"], 4)
        self.assertEqual(summary["findings"], 0)
        self.assertEqual(summary["total_billable"],
                         Decimal("450.00"))
        self.assertEqual(summary["left_on_table"],
                         Decimal("0.00"))

    def test_warnings_only_file_counts(self):
        path = os.path.join(EXAMPLES, "warnings-only.csv")
        loads, findings = tdd.parse_csv(path, AS_OF)
        findings.extend(tdd.audit(loads, AS_OF))
        summary = tdd.summarize(loads, findings)
        self.assertEqual(summary["loads"], 2)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 2)

    def test_text_output_clean(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        with redirect_stdout(io.StringIO()) as out:
            code = tdd.main([path, "--as-of", "2026-11-18"])
        self.assertEqual(code, 0)
        self.assertIn("All loads clean.", out.getvalue())
        self.assertIn("Total billable: $450.00",
                      out.getvalue())

    def test_json_output(self):
        path = os.path.join(EXAMPLES, "detention.csv")
        with redirect_stdout(io.StringIO()) as out:
            code = tdd.main([path, "--as-of", "2026-11-18",
                             "--json"])
        self.assertEqual(code, 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report["loads"], 23)
        self.assertEqual(report["findings"][0]["rule"],
                         "invalid-amount")
        self.assertEqual(report["total_billable"], "2852.50")
        self.assertEqual(report["left_on_table"], "330.00")
        self.assertEqual(len(report["findings"]), 23)
        self.assertEqual(report["per_broker"][0]["billable"],
                         "675.00")

    def test_check_exit_codes(self):
        sample = os.path.join(EXAMPLES, "detention.csv")
        clean = os.path.join(EXAMPLES, "clean.csv")
        warnings = os.path.join(EXAMPLES, "warnings-only.csv")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                tdd.main([sample, "--as-of", "2026-11-18",
                          "--check"]), 1)
            self.assertEqual(
                tdd.main([clean, "--as-of", "2026-11-18",
                          "--check"]), 0)
            self.assertEqual(
                tdd.main([warnings, "--as-of", "2026-11-18",
                          "--check"]), 0)
            self.assertEqual(
                tdd.main([warnings, "--as-of", "2026-11-18",
                          "--check", "--strict"]), 1)
            self.assertEqual(
                tdd.main([clean, "--as-of", "2026-11-18",
                          "--check", "--strict"]), 0)

    def test_out_writes_file(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".txt", delete=False, encoding="utf-8")
        handle.close()
        with redirect_stdout(io.StringIO()):
            code = tdd.main([path, "--as-of", "2026-11-18",
                             "--out", handle.name])
        self.assertEqual(code, 0)
        with open(handle.name, encoding="utf-8") as saved:
            self.assertIn("All loads clean.", saved.read())

    def test_bad_as_of(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code = tdd.main([path, "--as-of", "not-a-date"])
        self.assertEqual(code, 2)

    def test_negative_claim_days(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        with redirect_stdout(io.StringIO()):
            code = tdd.main([path, "--claim-days", "-1"])
        self.assertEqual(code, 2)

    def test_claim_days_flag_drops_late_claim(self):
        path = os.path.join(EXAMPLES, "detention.csv")
        with redirect_stdout(io.StringIO()) as out:
            tdd.main([path, "--as-of", "2026-11-18",
                      "--claim-days", "30"])
        self.assertIn("findings: 22", out.getvalue())

    def test_min_rate_flag_drops_low_rate(self):
        path = os.path.join(EXAMPLES, "detention.csv")
        with redirect_stdout(io.StringIO()) as out:
            tdd.main([path, "--as-of", "2026-11-18",
                      "--min-rate", "40"])
        self.assertIn("warnings: 6", out.getvalue())

    def test_free_hours_flag_changes_fallback(self):
        path = os.path.join(EXAMPLES, "detention.csv")
        with redirect_stdout(io.StringIO()) as out:
            tdd.main([path, "--as-of", "2026-11-18",
                      "--free-hours", "3"])
        self.assertIn("findings: 25", out.getvalue())
        self.assertIn("Total billable: $2,777.50", out.getvalue())


if __name__ == "__main__":
    unittest.main()
