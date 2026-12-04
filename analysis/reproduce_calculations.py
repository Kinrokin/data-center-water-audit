"""Check the issued historical source readings, unit conversion and public CSV."""
import argparse
import csv
from decimal import Decimal as D, InvalidOperation, ROUND_HALF_UP
from datetime import date
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
L_PER_US_GAL = D("3.785411784")
PRIMARY = "https://eta-publications.lbl.gov/sites/default/files/2024-12/lbnl-2024-united-states-data-center-energy-usage-report_1.pdf"
# Independent transcription of the printed 2024 report. Changing the edition requires a source review.
SOURCE_PAGES = {
    "electricity": ("176", "TWh", "52"),
    "direct": ("66", "billion liters", "55"),
    "grid_intensity": ("4.52", "L/kWh", "57"),
}
US_2023 = "United States 2023"

VOLUME = {"US gal", "US gallons", "gallons", "L", "m3", "m³"}
FLOW = {unit + "/day" for unit in VOLUME} | {"US gal/min", "L/s", "m3/s", "m³/s"}
POWER = {"kW", "MW", "GW"}
UNITS = {
    "water volume": VOLUME,
    "water flow": FLOW,
    "power": POWER,
    "energy": {"kWh", "MWh", "GWh", "TWh"},
    "utility capacity": POWER | FLOW,
    "currency": {"USD"},
}
QUANTIFIED_STATUS = {"measured", "contract limit", "estimated", "forecast", "illustration"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def keyed_csv(path, key):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        result = {}
        reader = csv.DictReader(handle)
        headers = reader.fieldnames or []
        require(key in headers and len(headers) == len(set(headers)), f"{path.name}: missing key or repeated column name")
        for row in reader:
            require(None not in row and all(value is not None for value in row.values()), f"{path.name}: inconsistent column count")
            name = row[key]
            require(name and name not in result, f"{path.name}: repeated or absent {key} {name!r}")
            result[name] = row
    return result


def source_inputs(root):
    rows = keyed_csv(root / "data/national_inputs.csv", "input")
    require(set(rows) == set(SOURCE_PAGES), "Source inventory differs from the reviewed edition")
    for key, (number, unit, page) in SOURCE_PAGES.items():
        row = rows[key]
        observed = tuple(row[x] for x in ("value", "unit", "printed_page", "geography", "model_year", "edition", "source_url"))
        expected = number, unit, page, "United States", "2023", "LBNL December 2024", PRIMARY+"#page="+page
        require(observed == expected, f"{key}: source value, units, boundary or locator differs on page {page}")
    return {key: D(row["value"]) for key, row in rows.items()}


def calculate(inputs):
    # An inch is 0.0254 m, a US gallon is 231 cubic inches and a cubic metre is 1,000 L.
    dimensional_gallon = D(231) * D("0.0254")**3 * 1000
    require(dimensional_gallon == L_PER_US_GAL, "US gallon conversion disagrees with the inch-based definition")
    direct = inputs["direct"] / L_PER_US_GAL
    indirect = inputs["electricity"] * inputs["grid_intensity"] / L_PER_US_GAL
    total = direct + indirect
    require(total.quantize(D("0.01")) == D("227.59"), "Independent historical total differs")
    return direct, indirect, total


def verify_observations(root, file):
    fields = keyed_csv(root / "data/facility_audit_schema.csv", "field")
    observations = keyed_csv(file, "observation_id")
    required = {"facility_id", "metric", "value", "unit", "period_start", "period_end",
                "status", "boundary", "source_id", "source_date", "source_locator", "method"}
    require(bool(observations), "No facility observations supplied")
    for key, row in observations.items():
        require(required <= row.keys(), f"{key}: missing observation column(s): {sorted(required - row.keys())}")
        require(all(row[name].strip() for name in ("facility_id", "metric", "boundary", "method")),
                f"{key}: incomplete observation")
        metric, unit, status = row["metric"], row["unit"], row["status"]
        require(metric in fields, f"{key}: unknown metric {metric!r}")
        quantity = fields[metric]["observation_quantity"]
        require(quantity in UNITS, f"{key}: {metric} has no quantitative observation definition")
        require(unit in UNITS[quantity],
                f"{key}: {metric} requires {quantity} units ({', '.join(sorted(UNITS[quantity]))}), received {unit!r}")
        try:
            start, end = date.fromisoformat(row["period_start"]), date.fromisoformat(row["period_end"])
            if row["source_date"]:
                date.fromisoformat(row["source_date"])
        except ValueError as exc:
            raise ValueError(f"{key}: invalid observation or source date: {exc}") from exc
        require(start <= end, f"{key}: reversed observation period")
        if status == "unknown":
            require(row["value"] == "", f"{key}: unknown observation carries a value")
            continue
        require(status in QUANTIFIED_STATUS, f"{key}: unsupported status {status!r}")
        if metric.startswith("measured_"):
            require(status in {"measured", "illustration"},
                    f"{key}: {status} does not establish a measured observation")
        require(all(row[f].strip() for f in ("source_id", "source_date", "source_locator")),
                f"{key}: missing measurement source")
        try:
            amount = D(row["value"])
        except InvalidOperation as exc:
            raise ValueError(f"{key}: {metric} requires a numeric value") from exc
        require(amount.is_finite() and amount >= 0,
                f"{key}: {metric} requires a finite, nonnegative value")
    return len(observations)


def national_report(root):
    inp = source_inputs(root)
    direct, indirect, total = calculate(inp)
    values = {
        "US_data_center_electricity_2023": (inp["electricity"], "TWh", US_2023),
        "US_data_center_direct_water_2023": (inp["direct"], "billion liters", US_2023),
        "electricity_source_water_intensity": (inp["grid_intensity"], "L/kWh", "model factor"),
        "reconstructed_direct_water": (direct, "billion US gallons", US_2023),
        "reconstructed_electricity_related_water": (indirect, "billion US gallons", US_2023),
        "reconstructed_total_water": (total, "billion US gallons", US_2023),
        "reconstructed_direct_share": (100*direct/total, "percent", US_2023),
        "reconstructed_electricity_related_share": (100*indirect/total, "percent", US_2023),
        "continuous_500MW_annual_energy": (D(500)*24*365/1_000_000, "TWh", "365-day illustration")
    }
    rows = keyed_csv(root/"data/derived_metrics.csv", "metric")
    require(set(rows) == set(values), "derived_metrics.csv has a missing or unrecognized measure")
    for key, (value, unit, scope) in values.items():
        row = rows[key]
        expected = value.quantize(D("0.01"), rounding=ROUND_HALF_UP)
        require(D(row["value"]) == expected and row["unit"] == unit and row["period_or_scope"] == scope,
                f"derived_metrics.csv {key}: expected {expected} {unit} ({scope}), observed {row['value']} {row['unit']} ({row['period_or_scope']})")
    illustrations = [
        D(500)*24*365/1_000_000 == D("4.38"), D(".36")*60 == D("21.6"),
        D(".36")*20 == D("7.2"), D(".8")+D(".2")/2+D(".03") == D(".93"),
        D(".8")+D(".2")/2+D(".12") == D("1.02"), D(".5")*3 == D("1.5"), 50+150 == 200,
    ]
    require(all(illustrations), "An illustrative calculation differs")
    daily = total * 1000 / 365
    return (f"3 primary readings matched their printed pages. US gallon definition independently verified.\n"
            f"{len(rows)} published CSV rows matched in value, units and scope. 7 separate illustrative checks passed.\n"
            f"Direct / electricity-attributed / total, billion US gallons: {direct:.9f} / {indirect:.9f} / {total:.9f}\n"
            f"Annualized million US gallons/day: {daily:.9f}. Comparison with the 2010–20 CONUS irrigation consumptive-use benchmark: {100*daily/D(75698):.9f}%.\n")


def verify(root=ROOT, observations_file=None):
    local_file = observations_file if observations_file is not None else root / "data/facility_observations.example.csv"
    failed = False
    try:
        national = "National reconstruction and illustrations: PASS\n" + national_report(root)
    except (ValueError, KeyError, InvalidOperation, OSError) as exc:
        national = f"National reconstruction and illustrations: FAILED — {exc}\n"
        failed = True
    try:
        count = verify_observations(root, local_file)
        local = f"Facility observation validation: PASS — {count} rows in {local_file.name} conform to the quantitative schema.\n"
    except (ValueError, KeyError, OSError) as exc:
        local = f"Facility observation validation: FAILED — {exc}\n"
        failed = True
    report = national + local
    if failed:
        raise ValueError(report.rstrip())
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observations", type=Path, help="Local observation CSV. Defaults to the fictional example.")
    args = parser.parse_args()
    try:
        sys.stdout.write(verify(observations_file=args.observations))
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
