"""Compares every coverage rule with the answers stored in coverage_rules.csv.

Each cell is the primary defender for a route, plus the double after a "+"; "-" is nobody.
After changing a rule on purpose, run `python tests/test_coverage_rules.py` to rewrite the
file, and check in its diff that only the rules you meant to change did.
"""
import csv
import io
import sys
from pathlib import Path

RULES_FILE = Path(__file__).with_name("coverage_rules.csv")
if __name__ == "__main__":
    sys.path[:0] = [str(RULES_FILE.parents[1])]

import coverage_assignments as ca

COVERAGES = [
    ca.ManCoverageAssignment, ca.Tampa2CoverageAssignment, ca.Cover1Assignment, ca.Cover2Assignment,
    ca.Cover3CloudAssignment, ca.Cover3SkyAssignment, ca.Cover4Assignment, ca.Press1Assignment,
    ca.Press2Assignment,
]
ROUTES = (ca.CoverageAssignments.SHORT_ROUTES + ca.CoverageAssignments.DEEP_INSIDE_ROUTES
          + ca.CoverageAssignments.DEEP_OUTSIDE_ROUTES)
POSITIONS = ["X(SE)", "Z(FL)", "R", "S", "V", "Y", "T", "U", "RB", "FB"]
GROUPS = ["005", "014", "014t", "023", "104", "113", "113t", "122", "131", "203", "212", "221", "230"]
ALIGNMENTS = ["I", "Weak", "Pro"]


def current_rules():
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["Coverage", "Defense", "Receiver", "Offense", *ROUTES])
    for coverage in COVERAGES:
        for front, personnel in ca.CoverageAssignments.ON_FIELD:
            for position in POSITIONS:
                formations = {}  # formations with the same answers share a row
                for alignment in ALIGNMENTS:
                    for group in GROUPS:
                        answers = tuple(
                            "+".join(filter(None, coverage(
                                route, position, f"{group} Personnel, {alignment} formation",
                                f"{front} Under, {personnel} Personnel").assign())) or "-"
                            for route in ROUTES)
                        formations.setdefault(answers, []).append(f"{group} {alignment}")
                for answers, names in formations.items():
                    every = len(formations) == 1
                    writer.writerow([coverage.__name__.replace("Assignment", ""), f"{front} {personnel}",
                                     position, "any" if every else " / ".join(names), *answers])
    return out.getvalue()


def test_coverage_rules_are_unchanged():
    assert current_rules().splitlines() == RULES_FILE.read_text(encoding="utf-8").splitlines()


if __name__ == "__main__":
    RULES_FILE.write_text(current_rules(), encoding="utf-8", newline="\n")
