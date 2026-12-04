# About That 228 Billion Gallons

Robert Thomas King traced a widely shared number to Berkeley Lab’s 2024 model of U.S. data centers in 2023. About **17.44 billion US gallons** were consumed at facilities and **210.15 billion US gallons** were attributed to electricity generation. Their sum is **227.59 billion US gallons** at the precision used in the data table.

[Read the article and sources](https://kinrokin.github.io/data-center-water-audit/) · [Read the article PDF](article/About_That_228_Billion_Gallons.pdf) · [Open the evidence PDF](evidence/Sources_and_Calculations.pdf) · [Copy the original article](article/ARTICLE_FOR_COPYING.txt)

## Check the calculation

Start with the [three observations and original page links](data/national_inputs.csv). Divide 66 billion liters by 3.785411784 liters per US gallon. For the electricity component multiply 176 billion kWh by 4.52 liters/kWh, then use the same conversion. The source reports estimates. The conversion is exact. The [published metric table](data/derived_metrics.csv) keeps values and units together.

Run these commands in a downloaded checkout using Python 3.10 or later. Both are offline and use the standard library.

```sh
python analysis/reproduce_calculations.py
python tools/build_publication.py --check
```

The verifier checks every published metric against its source and units, independently derives a US gallon from the cubic inch, and checks the shipped articles, sources and figures against the edition inventory. The [publication instructions](DEPLOYMENT.md) cover the Word and PDF artifacts and their regression tests.

## Use the estimate in a town

Run `python analysis/reproduce_calculations.py --observations path/to/observations.csv` to check your facility records. The checker reports the national calculation and local observations separately.

Request the utility’s seasonal firm-capacity study and existing commitments, the proposed facility’s permit or service agreement, and evidence about peak and backup demand. The [fictional local example](data/LOCAL_OBSERVATIONS.md) shows how an annual meter balance and a peak-day contract can belong to the same site yet answer different questions. [Records request templates](records-requests/) · [Decision framework](methods/DECISION_FRAMEWORK.md)

## Publication history

The historical essay is dated September 25, 2026. The December reader edition adds direct page links, independent unit checks, local measurement provenance and a dated note on Berkeley Lab’s June 2026 electricity outlook. [Source register](evidence/SOURCE_REGISTER.json) · [Original publication manifest](evidence/original_release_manifest.json) · [Change history](CHANGELOG.md)
