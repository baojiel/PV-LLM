# Global PV field degradation database (release v3.0)

Field-measured annual degradation rates of PV modules and systems, extracted from 655 peer-reviewed papers and conference proceedings (1980-2026, 77 countries and regions) with a large language model and validated against each source PDF. This is the dataset analysed in:

> B. Li, D. Jordan, M. Springer, R. Daxini, D. Chin, M. H. Rahman, A. Jain, "Global Photovoltaic Field Degradation Analysis from an Open Dataset Built by Large Language Model Literature Mining", under review.

## Download

The data file `pv_field_degradation_records_v3.csv` (2,113 records, one per reported degradation rate, sorted by publication year and paper) is available on [DuraMAT DataHub](https://datahub-duramat.nlr.gov/data-repo/projects/8c329288-3b34-46ad-9ec5-d62bb06dd664/datasets/9d8e61a8-652b-4de0-949c-dd83010f516d). This page describes its columns.

The LLM extraction code and prompt are in `../llm_extraction/`.

## Analysis sets

Four columns flag the record sets used in the paper (Table 2 of the paper and Table S4 of its Supplementary Information):

| Column | Records (papers) | Definition | Used for |
|---|---|---|---|
| in_complete_info_set | 1,607 (498) | rate, PV technology, duration and coordinates available | global map, data characterization |
| in_rate_distribution_set | 1,401 (466) | duration > 1 yr, rate >= -10 %/yr, no reversible loss in the rate | rate distribution, duration and scope comparisons |
| in_fault_description_set | 1,343 (423) | duration > 1 yr, rate >= -10 %/yr, PV technology and coordinates available; reversible losses and LID retained | fault frequency and co-occurrence |
| in_factor_comparison_set | 970 (333) | duration > 1 yr, rate >= -10 %/yr, no reversible losses, PV technology assignable to one class (c-Si kept as a class), climate zone available; LID-attributed records excluded | technology, climate and fault comparisons, mixed-effects model |

## pv_field_degradation_records_v3.csv

| Column | Content |
|---|---|
| paper_id | source paper (Scopus EID, EU PVSEC paper number, or `ext-` ID for papers taken from earlier reviews) |
| paper_authors, paper_title, publication_year, publication_source, paper_doi | source paper |
| found_via | Scopus, EU PVSEC proceedings, or reference list of an earlier review |
| degradation_rate_pct_per_year | annual degradation rate, %/year; negative = loss |
| duration_years | field exposure covered by the rate, years |
| start_year, end_year | first and last year of the data behind the rate |
| rate_metric | performance metric behind the rate: Power, Performance Ratio, Outdoor I-V, Indoor I-V, Efficiency, PVUSA (`; `-separated if several) |
| rate_stated_by_author | true if the paper states the annual rate itself |
| number_of_measurements | number of measurements behind the rate |
| initial_power_source | reference for the initial power: nameplate or field measurement |
| total_power_loss_pct | total power loss reported by the paper, % (may cover a different window or population than the rate) |
| pv_technology | mono-c-Si, multi-c-Si, c-Si (type not stated), HJT, a-Si, CdTe, CIGS, thin film (type not stated), mixed, other; blank if not stated |
| pv_module_name | module make and model |
| module_nominal_power_w | module nameplate power, W |
| number_of_modules | number of modules behind the rate |
| system_capacity_w | system capacity, W |
| study_scope | module or system |
| mounting | ground-rack, roof-rack, roof-flush, roof-unspecified, rack-unspecified, tracker, facade, other, not_reported |
| tilt_deg | module tilt, degrees |
| location_name | site name (test facility, plant or city with region), written from the paper's location statement; `multiple sites` for multi-site records; blank if the paper names no site |
| country, continent | exposure site (`multiple (...)` for multi-country records; continent blank if the countries span several continents) |
| latitude, longitude | exposure site, decimal degrees; blank if the paper does not name the site |
| pvcz_temperature_zone, pvcz_humidity_zone | PV climate zone (Karin et al., 2019) from the coordinates: T1-T8, H1-H5; blank without coordinates |
| faults_observed | faults reported for the modules or system (`; `-separated) |
| faults_attributed | faults the authors link to the degradation |
| reversible_losses | soiling, shading, snow or ice cover |
| reversible_loss_in_rate | whether a reversible loss is included in the rate: yes, possibly, no, none reported |
| note | caveat of a kept value (bound, qualitative zero, one-off failure, internal inconsistency of the paper, shading loss instead of degradation) |
| in_complete_info_set, in_rate_distribution_set, in_fault_description_set, in_factor_comparison_set | analysis sets, see above |

## Version history

- v3.0 (2026-12-08): aligned with the paper. Removed 97 records: 25 records that are subsets of another record of the same paper or author-stated averages of other records, and 72 records from 5 duplicate publications (one paper indexed twice in Scopus and four papers that report the same data as another publication). Analysis-set flags recomputed on the 2,113 records; `in_model_set` replaced by `in_factor_comparison_set`; `in_fault_description_set` added. One country name harmonised ("USA" -> "United States"). No values changed.
- v2.0 (2026-11-19): metadata cleaned (authors, titles, continent), PV climate zone removed for records without coordinates, notes added for records excluded from the analysis sets, 9 values corrected after a PDF check.
- v1.0 (2026-11-18): first release.

## Scope

Included: field-measured power, energy or performance-ratio degradation of PV modules or systems, including rates affected by reversible losses (flagged). Not included: values cited from other studies, model inputs or simulations, laboratory or accelerated tests, Isc-only or optical losses, rates relative to another technology or string, non-power metrics.

Extraction accuracy (independent re-extraction of 303 randomly selected papers with every disagreement resolved against the PDF): degradation rate 95.9%, PV technology 97.5%, study scope 97.5%, country 99.3%.

## Citation

Please cite the paper above. An interactive view of the data is at https://pvtools.lbl.gov/field-degradation.
