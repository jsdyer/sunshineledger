# Sunshine Ledger

Search Canadian public salary disclosures by job title or Ontario employer. The browser receives only group names, disclosure counts and median salaries, plus edition metadata. No key or installation is needed to use the [salary explorer](https://coolcode.ca/sunshineledger/).

<!-- coolcode:guide -->
Compare the exact job title across several annual disclosures, or switch to an Ontario employer. The initial example shows Ontario registered nurse titles. British Columbia’s schedule uses the fiscal year ended March 31 and a $75,000 threshold. Ontario uses the calendar year and $100,000. Counts are published rows, and median pay covers only those rows. An absent group may have fewer than five disclosures or a different published label.
<!-- /coolcode:guide -->

## Sources and coverage

- [Ontario Treasury Board Secretariat](https://www.ontario.ca/page/public-sector-salary-disclosure). The 2019, 2020 and 2023–2025 editions use the all-sectors and seconded-employees compendium. Ontario identifies the [Public Sector Salary Disclosure Act](https://www.ontario.ca/laws/statute/96p01a) as the publication terms in its catalogue. Salary paid excludes the separately reported taxable benefits. Separately published supplemental files are outside this series. Where the annual Ontario page cannot supply the CSV, 2023–2025 have pinned [PublicSalaries mirrors](https://github.com/r2barati/publicsalaries-data) checked against their recorded SHA-256. The app labels which copy was processed.
- [British Columbia Ministry of Finance](https://catalogue.data.gov.bc.ca/dataset/crf-detailed-schedules-of-payments-employees-with-a-gross-salary-of-75-000-or-more). The Consolidated Revenue Fund “Other Employees” salary schedules cover selected provincial public servants. Each year's file is for the fiscal year ended March 31. It supplies title and gross salary without an employer or ministry column. Contains information licensed under the [Open Government Licence – British Columbia](https://www2.gov.bc.ca/gov/content?id=A519A56BC2BF44E4A008B33FCF527F61).

Amounts are nominal Canadian dollars. Input rows are grouped independently by exact job title or exact employer after trimming repeated whitespace. Medians use the central row, or the average of the two central rows for an even group, rounded half up to whole dollars. The program discards individual names. Counts are records and the same person may appear in different editions; these are thresholded disclosures, with incomplete occupational coverage. No individual pages are generated.

## Expand or customize

In `config.json`, adjust `bc_first_year` to include earlier CSV editions, or add a four-digit Ontario year with an official annual `page` and direct compendium CSV `url`. For Ontario pages linking a CSV, the collector can discover the resource; an optional pinned, attributed mirror needs both `mirror` and `sha256`. B.C. editions are discovered in the government catalogue. Ontario additions require recording the annual source. Adjust `minimum_group` to set the reporting floor (at least five), or append a saved `results` entry using an exact reported group, province, type and unique URL slug. Years with no qualifying group are omitted. Edits to scope should be reflected in these notes and the hub.

Refresh with `python3 scripts/refresh.py`. The code validates complete editions before replacing the held aggregate data; public JSON contains no raw pay rows. For reproducible processing from the exact downloaded CSVs, run `python3 scripts/refresh.py --cache /path/to/files` with e.g. `bc2026.csv` and `on2025.csv`. Avoid keeping these personal-data files in the repository.

Run `node --test tests/*.test.mjs`, `python3 -m unittest discover -s tests -v`, and `python3 scripts/build.py`. Serve `dist/` with `python3 -m http.server --directory dist`. The build is offline and generates the [saved histories](https://coolcode.ca/sunshineledger/results/) and child sitemap. The Pages workflow tests the interface before deploying main. The monthly `refresh.yml` workflow and its manual dispatch update aggregates and trigger Pages; the separate guard protects the schedule.
