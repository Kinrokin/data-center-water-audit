"""Check the issued historical source readings, unit conversion and public CSV."""
import csv
from decimal import Decimal as D, ROUND_HALF_UP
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


def require(condition, message):
    if not condition:
        raise ValueError(message)


def keyed_csv(path, key):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        result = {}
        for row in csv.DictReader(handle):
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
    allowed_metrics = keyed_csv(root / "data/facility_audit_schema.csv", "field")
    observations = keyed_csv(file, "observation_id")
    required = ("facility_id", "metric", "unit", "period_start", "period_end", "status", "boundary", "method")
    require(bool(observations), "No facility observations supplied")
    for key, row in observations.items():
        require(all(row.get(field, "").strip() for field in required), f"{key}: incomplete observation")
        require(row["metric"] in allowed_metrics, f"{key}: unknown metric")
        require(date.fromisoformat(row["period_start"]) <= date.fromisoformat(row["period_end"]), f"{key}: reversed observation period")
        if row["status"] == "unknown":
            require(row["value"] == "", f"{key}: unknown observation carries a value")
        else:
            require(row["status"] in {"measured", "contract limit", "estimated", "forecast", "illustration"}, f"{key}: unsupported status")
            require(all(row.get(f, "").strip() for f in ("source_id","source_date","source_locator")), f"{key}: missing measurement source")
            date.fromisoformat(row["source_date"])
            require(bool(row["value"].strip()) and D(row["value"]).is_finite(), f"{key}: value must be finite")
    return len(observations)


def verify(root=ROOT):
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
    verify_observations(root, root / "data/facility_observations.example.csv")
    daily = total * 1000 / 365
    return (f"3 primary readings matched their printed pages. US gallon definition independently verified.\n"
            f"{len(rows)} published CSV rows matched in value, units and scope. 7 separate illustrative checks passed.\n"
            f"Direct / electricity-attributed / total, billion US gallons: {direct:.9f} / {indirect:.9f} / {total:.9f}\n"
            f"Annualized million US gallons/day: {daily:.9f}. Comparison with the 2010–20 CONUS irrigation consumptive-use benchmark: {100*daily/D(75698):.9f}%.\n")


if __name__ == "__main__":
    try:
        sys.stdout.write(verify())
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
