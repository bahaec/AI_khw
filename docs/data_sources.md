# Data sources

This document is the source of truth for `Provenance.source_id`. A provenance record must
reference one of the identifiers below. M1 ships identity metadata only; ingestion begins in M2.

## ISO 3166-1 identity registry

source_id: iso3166
URL: https://www.iso.org/iso-3166-country-codes.html
Licence: ISO country-code standard; the committed registry records identifiers and attribution.
Cadence: update when the standard changes.
Fields used: alpha-3 code, numeric M49-compatible code, country/territory name.
Quirks: ISO includes dependencies and disputed territories; KHW retains their distinct identity.

## OCHA Common Operational Datasets

source_id: ocha_cod
URL: https://data.humdata.org/
Licence: varies by dataset; check the dataset landing page.
Cadence: dataset-dependent.
Fields used: administrative-area names and OCHA p-codes.
Quirks: names and p-codes can change between releases; each release must be dated.

## ISO 3166-2 subdivision registry

source_id: iso3166_2
URL: https://www.iso.org/obp/ui/#iso:code:3166:TR
Licence: ISO subdivision-code standard; cite the code record used.
Cadence: update when the standard changes.
Fields used: subdivision code and subdivision name.
Quirks: these are ISO 3166-2 codes, not OCHA COD p-codes. They are temporary identity inputs
until the OCHA COD mappings are added with the M2 ingestion work.

## IPC

source_id: ipc
URL: https://www.ipcinfo.org/
Licence: source-dependent; cite the publication used.
Cadence: publication-dependent.
Fields used: area, resource, phase, period, and published quantities.
Quirks: coverage is uneven and sub-national; absence is a coverage gap.

## FAOSTAT

source_id: faostat
URL: https://www.fao.org/faostat/
Licence: FAO data terms.
Cadence: annual and dataset-dependent.
Fields used: production, imports, exports, domestic supply, commodity, country, and year.
Quirks: supply balances lag the current crisis and are not a real-time surplus claim.

## OCHA Financial Tracking Service

source_id: fts
URL: https://fts.unocha.org/
Licence: open public records; cite the record URL.
Cadence: ongoing reporting.
Fields used: donor, recipient, amount, sector, appeal, and date.
Quirks: reported contributions are not a complete record of all transfers.
