# Recording a site's water evidence

Use the [facility field dictionary](facility_audit_schema.csv) to identify the question. Use one row per observation in the [fictional example](facility_observations.example.csv). Working from a spreadsheet or CSV follows the same convention. Record a new row when the metric, period, supply boundary, source or evidence status changes. A blank value marked unknown means the information is missing. An observed zero requires its own source.

**Worked example.** The fictional annual meter balance records 840,000 US gallons consumed in 2025. A separate executed contract limits deliveries to 9,000 US gallons per day during 2026. Neither record establishes utility supply on a dry August day. Request the utility's seasonal firm-capacity analysis, existing commitments, point of connection and operating conditions. Dividing the annual total by 365 produces an average and cannot supply the missing peak observation.

Retain the source identifier, exact page or clause, issue date, start and end of the observation period, original unit, spatial boundary, method and evidence status with every value. Indicate the measurement uncertainty or relevant assumptions in the method field when known. The inputs above are invented for instruction.

## Checking a CSV

From the repository root run `python analysis/reproduce_calculations.py --observations path/to/observations.csv`. With no argument the checker uses the fictional example. It reports national reconstruction and local observation validation separately and exits unsuccessfully when either fails. A local pass verifies row structure, quantitative units, finite nonnegative values and provenance fields. Confirming a meter reading or contract clause still requires reading its source.

Each observation uses a numeric field with an `observation_quantity` in the field dictionary. Qualitative fields such as the water supplier belong in the companion site record. Keep dates, unit spelling, boundary and source with each original value. This checker validates units and leaves the submitted value in those units. Convert explicitly to a common basis before comparing records.

| Quantity | Accepted units |
|---|---|
| Water volume | `US gal`, `US gallons`, `gallons` (the original dictionary's US gallon label), `L`, `m3`, `m³` |
| Water flow | Any listed volume per `/day`, or `US gal/min`, `L/s`, `m3/s`, `m³/s` |
| Electric demand | `kW`, `MW`, `GW` |
| Electric energy | `kWh`, `MWh`, `GWh`, `TWh` |
| Utility capacity | Flow for a water connection, power for an electric connection. Identify the supplied service and planning conditions in the boundary and method. |
| Cost or posted security | `USD` |

A source in other units needs a documented conversion or a reviewed addition to the dictionary. Resolve the gallon definition from the source. SI case matters: `mW` and `MW` represent different magnitudes.

Use `contract limit` on a delivery row for a ceiling in the signed contract. A field named `measured_…` accepts a sourced measurement, a labeled illustration, or an unknown. For a measured zero, enter 0 and its source. An unknown carries a blank value and the expected unit. A negative meter difference may indicate a correction, a timing mismatch or an accounting-boundary issue. Retain the signed original in the source record, investigate it and mark consumption unknown until the balance is resolved.
