"""Supplementary Code 1. Reproduce the TDE rule checks and case calculations.

Run "python TDE_validation.py" with Python 3.9 or later. No packages or
private files are needed. The script writes UTF-8 CSV files to TDE_results
in the working directory. Run it in a fresh directory to retain earlier runs.
Inputs come from Section 4 and Tables 3–6 of the manuscript.
Costs are in RMB. Masses are metric tonnes unless a column specifies kg.
"""

import csv
from collections import Counter
from itertools import permutations, product
from math import isclose
from pathlib import Path


OUT = Path("TDE_results")
STATES = {"S": "satisfied", "U": "unresolved", "X": "unmet"}
STATUS = ("eligible", "unresolved", "excluded")


def check(test, description):
    if not test:
        raise ValueError(description)


def write_csv(name, columns, rows):
    with (OUT / (name + ".csv")).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        for row in rows:
            check(len(row) == len(columns), name)
            writer.writerow(row)


def classify(states):
    """Apply Eq. (6) sequentially, giving precedence to any unmet condition."""
    result = "eligible"
    for state in states:
        if state == "X":
            return "excluded"
        if state == "U":
            result = "unresolved"
    return result


def binary(states, replacement):
    """Use the same all-conditions rule after recoding every unresolved entry."""
    return "eligible" if states.replace("U", replacement) == "SSS" else "excluded"


def check_rule():
    # A logical enumeration, with no probabilities assigned to combinations.
    orders = list(permutations(range(3)))
    rows = []
    counts = Counter()
    for triple in product(STATES, repeat=3):
        code = "".join(triple)
        # Check against the three predicates independently of the sequential rule.
        predicates = {
            "eligible": code == "SSS",
            "unresolved": "U" in code and "X" not in code,
            "excluded": "X" in code,
        }
        check(sum(predicates.values()) == 1, code)
        expected = next(key for key, value in predicates.items() if value)
        decisions = [classify(code[j] for j in order) for order in orders]
        check(decisions == [expected] * len(orders), code)
        counts[expected] += 1
        rows.append([*(STATES[s] for s in code), *decisions,
                     binary(code, "S"), binary(code, "X")])
    check(counts == dict(zip(STATUS, (1, 7, 19))), "Combination counts")
    headers = ["order_" + "".join("FID"[j] for j in order) for order in orders]
    write_csv("rule_check", ["F", "I", "D", *headers,
                             "binary_U_as_satisfied", "binary_U_as_unmet"], rows)
    print(len(rows) * len(orders), "order evaluations passed.", dict(counts))


def case_study():
    # Table 4. Columns in each string represent feedstock suitability (F),
    # infrastructure accessibility (I) and product destination (D).
    baseline = {"Anaerobic digestion": "XXU", "Aerobic composting": "SSU",
                "Co-incineration": "UXU", "Lime stabilisation": "UUX"}
    check(Counter("".join(baseline.values())) == {"X": 4, "S": 2, "U": 6},
          "Baseline condition totals")
    # Table 5. Apply each update independently to the baseline.
    cases = [
        ("Baseline", {}, (0, 1, 3)),
        ("Confirmed compost utilisation", {"Aerobic composting": "SSS"}, (1, 0, 3)),
        ("Additional receiving facility only", {"Co-incineration": "USU"}, (0, 2, 2)),
        ("All conditions met for two routes",
         {"Aerobic composting": "SSS", "Co-incineration": "SSS"}, (2, 0, 2)),
        ("Compost outlet unavailable", {"Aerobic composting": "SSX"}, (0, 0, 4)),
        ("Improved operation and maintenance for anaerobic digestion",
         {"Anaerobic digestion": "XSU"}, (0, 1, 3)),
    ]
    details, summary = [], []
    for name, updates, expected in cases:
        totals = Counter()
        for route, code in (baseline | updates).items():
            status = classify(code)
            totals[status] += 1
            details.append([name, route, *(STATES[s] for s in code), status])
        result = tuple(totals[key] for key in STATUS)
        check(result == expected, name)
        summary.append([name, *result])
    write_csv("route_decisions", ["scenario", "route", "F", "I", "D", "TDE"], details)
    write_csv("scenario_counts", ["scenario", *STATUS], summary)

    comparisons = []
    for label, replacement, expected in [
        ("TDE", None, (0, 1, 3)),
        ("Binary U as satisfied", "S", (1, 0, 3)),
        ("Binary U as unmet", "X", (0, 0, 4)),
    ]:
        results = [classify(s) if replacement is None else binary(s, replacement)
                   for s in baseline.values()]
        counts = tuple(results.count(k) for k in STATUS)
        check(counts == expected, label)
        comparisons.append([label, *results, *counts])
        print(label, counts)
    write_csv("baseline_comparison", ["rule", *baseline, *STATUS], comparisons)


def engineering_calculations():
    # Table 3 and Eqs. (1)–(2). Conditioning at constant dry mass.
    wet, moisture, days = 20, 0.70, 365
    dry = wet * (1 - moisture)
    Q = wet * days
    balances = []
    for target in (moisture, 0.60, 0.50, 0.40):
        retained = dry / (1 - target)
        balances.append([target, round(dry, 3), round(retained - dry, 3),
                         round(retained, 3), round(wet - retained, 3)])
    write_csv("moisture", ["wet_basis_fraction", "dry_solids_t_day", "water_t_day",
                           "retained_t_day", "removed_t_day"], balances)

    # Direct emissions only. Wet-weight factors and 100-year GWPs.
    emissions = []
    for route, methane, nitrous in [("Composting", 4, 0.3), ("Digestion", 1, 0)]:
        ch4, n2o = methane * 27, nitrous * 273
        emissions.append([route, ch4, round(n2o, 1), round(ch4 + n2o, 1)])
    difference = emissions[0][-1] - emissions[1][-1]
    check(isclose(difference, 162.9), "Direct emissions difference")
    write_csv("direct_emissions", ["route", "CH4_as_kgCO2e_per_wet_t",
              "N2O_as_kgCO2e_per_wet_t", "total_kgCO2e_per_wet_t"], emissions)

    # Eqs. (7)–(9). A formal break-even fraction above one is unattainable.
    budget, y, d = 1142000, 0.30, 100
    output = y * Q
    thresholds = []
    for p in (-40, 0, 50, 100):
        u_star = d / (d + p)
        thresholds.append([p, d + p, round(u_star, 6), round(u_star * output, 2),
                           u_star <= 1])
    write_csv("break_even", ["p_RMB_per_product_t", "d_plus_p_RMB_per_product_t",
              "u_star", "L_star_t_year", "attainable"], thresholds)

    # Fully used outlet capacity up to annual production. Both scenarios
    # match land area to available phosphate for one crop (Eq. 11).
    p = 50
    n = 10 * 0.50  # RB209, Table 2.16, available kg P2O5 per fresh tonne.
    R = 80         # RB209, Table 4.13, kg P2O5 per hectare of winter wheat.
    check(isclose(d * output / (d + p), 1460), "Break-even capacity")
    rows = []
    for L in (1000, 1600):
        receipts = min(L, output)
        u = receipts / output
        downstream = (output - receipts) * d - receipts * p
        unit_cost = (budget + downstream) / Q
        supply = receipts * n
        area = supply / R
        eta = min(1, area * R / supply) if supply else 0
        ceiling = Q * u * y * n * eta
        rows.append([L, receipts, round(u, 6), round(downstream, 2),
                     round(unit_cost, 2), area, eta, round(ceiling, 2)])
    check([r[5] for r in rows] == [62.5, 100], "Matched land areas")
    check(isclose(rows[1][-1] - rows[0][-1], 3000), "Phosphate increment")
    write_csv("matched_outlets", ["L_t_year", "receipts_t_year", "u",
              "downstream_RMB_year", "net_RMB_per_feed_t", "matched_area_ha",
              "eta_ceiling", "replacement_ceiling_kg_P2O5_year"], rows)
    write_csv("summary", ["quantity", "value", "unit"], [
        ["Nominal operating days", days, "days/year"],
        ["Nominal annual throughput", Q, "t/year"],
        ["Annual incoming dry solids", round(dry * days, 2), "t/year"],
        ["Annual incoming water", wet * moisture * days, "t/year"],
        ["Direct emissions difference", round(difference, 1), "kg CO2e/wet t"],
        ["Annual product output", output, "t/year"],
        ["Direct operating cost", round(budget / Q, 2), "RMB/feed t"],
        ["Annual savings for 0.10 increase in utilisation",
         0.10 * output * (d + p), "RMB/year"],
        ["Unit savings for 0.10 increase in utilisation",
         round(0.10 * y * (d + p), 2), "RMB/feed t"],
        ["Unit savings between matched outlets",
         round((rows[0][3] - rows[1][3]) / Q, 2), "RMB/feed t"],
        ["Savings relative to direct operating cost",
         round(100 * (rows[0][3] - rows[1][3]) / budget, 1), "%"],
        ["Phosphate demand-matched rate", R / n, "fresh t/ha"],
        ["Increase in replacement ceiling", rows[1][-1] - rows[0][-1], "kg P2O5/year"],
    ])


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    check_rule()
    case_study()
    engineering_calculations()
    print("All checks passed. CSV files are in", OUT.resolve())
