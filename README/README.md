[README (1).md](https://github.com/user-attachments/files/36550193/README.1.md)
# Enterprise RAN Performance Analytics & Automation Platform

An end-to-end pipeline that turns raw LTE drive test measurements into KPI reports and an interactive dashboard. It cleans the data with Python, stores it in a SQL database, flags problem cells automatically, and visualizes the results in Power BI.

> **Note on the data:** the dataset in this repository is **simulated**. It follows the structure of a real LTE drive test log (1 sample per second along a route, 3-sector sites, handover and radio link failure events) and includes realistic data quality problems. The pipeline is built to work on real drive test exports with the same columns.

## What it does

1. **Ingests** a drive test log and a cell site reference table.
2. **Cleans** the data: removes duplicate rows, detects and repairs GPS outliers, fills short gaps in radio measurements, and validates RSRP ranges.
3. **Stores** everything in a SQLite database with a proper schema, indexes and views.
4. **Analyzes** the network with SQL (JOINs, aggregations, window functions).
5. **Automates reporting**: flags problem cells using configurable thresholds and generates an Excel and a text report.
6. **Visualizes** coverage, quality, throughput and handover performance in a 4-page Power BI dashboard.

## Pipeline

```
drive_test_log.csv ─┐
                    ├─> load_data.py ─> ran_kpi.db (SQLite) ─┬─> daily_report.py ─> reports/ (Excel + TXT)
cell_sites.csv ─────┘   (clean + load)                       │
                                                             └─> powerbi_data/ ─> Power BI dashboard
```

## KPIs

| KPI | Description |
|---|---|
| RSRP (dBm) | Signal strength. Below -105 dBm is counted as poor coverage |
| RSRQ (dB) | Signal quality |
| SINR (dB) | Signal to interference plus noise ratio. Below 0 dB is counted as poor quality |
| CQI | Channel quality indicator |
| DL / UL throughput (Mbps) | Downlink and uplink speed |
| Handover success rate | HO success / (HO success + HO failure) |
| RLF events | Radio link failures |

## Problem cell detection

A cell is flagged when it has at least 20 samples and meets any of these conditions. All thresholds are configurable at the top of `daily_report.py`.

| Condition | Default |
|---|---|
| Average SINR | below 0 dB |
| Poor RSRP samples | more than 5% |
| Poor SINR samples | more than 40% |
| Handover failures | more than 0 |
| RLF events | more than 0 |

## Project structure

```
ran_kpi_project/
├── drive_test_log.csv        # simulated LTE drive test log (1 Hz)
├── cell_sites.csv            # cell reference table (site, PCI, band, azimuth, power)
├── schema.sql                # tables, indexes and views
├── load_data.py              # cleaning + loading into SQLite + Power BI export
├── queries.sql               # 8 analysis queries
├── daily_report.py           # problem cell detection + Excel/TXT report
├── run_pipeline.py           # runs the full pipeline with one command
├── requirements.txt
├── powerbi_data/             # CSVs used by the dashboard
├── reports/                  # generated reports
└── screenshots/              # dashboard pages
```

## How to run

Requirements: Python 3.9 or newer.

```bash
pip install -r requirements.txt
python run_pipeline.py
```

This creates `ran_kpi.db`, the Power BI input files in `powerbi_data/`, a report in `reports/`, and a run log in `pipeline.log`. To run it daily, schedule `run_pipeline.py` with Windows Task Scheduler or cron:

```
0 7 * * * python /path/to/run_pipeline.py
```

To explore the database, open `ran_kpi.db` in DB Browser for SQLite and run the queries from `queries.sql`.

## SQL analysis

`queries.sql` covers:

- Overall network KPIs
- Worst cells by average SINR (JOIN + GROUP BY + HAVING)
- Handover success and failure per cell
- Rolling 60-second average SINR (window function)
- Cell ranking by throughput within each band (RANK + PARTITION BY)
- Poor coverage hotspots on a location grid
- Coverage class distribution
- Throughput versus SINR buckets

## Power BI dashboard

The dashboard connects to `powerbi_data/samples.csv` and `powerbi_data/cell_kpis.csv`, with one relationship on `cell_id`. It uses DAX measures such as `Avg SINR`, `Poor Coverage %`, `HO Success Rate` and `Problem Cell`.

| Page | Content |
|---|---|
| Network Overview | KPI cards, SINR over time, coverage class distribution, throughput by band |
| Coverage Map | Drive route colored by RSRP, cell selector |
| Cell Drill-down | Per-cell KPIs, SINR vs throughput scatter, raw measurements |
| Problem Cells | Flagged cells only, ranked by average SINR |

### Screenshots

<img width="1410" height="588" alt="overview" src="https://github.com/user-attachments/assets/a113a734-2e52-4424-85ed-5771ab584dc7" />


<img width="1200" height="665" alt="map" src="https://github.com/user-attachments/assets/c7559f59-80a6-4ed3-8419-1c92c90dd539" />


<img width="1139" height="665" alt="drilldown" src="https://github.com/user-attachments/assets/7ca0bba4-ae94-4045-b748-2b270a95cdb0" />


<img width="1120" height="400" alt="problem_cells" src="https://github.com/user-attachments/assets/6334d14d-e8a7-42a7-a187-35ca135e6361" />


## Example results

On the included dataset (1,500 samples, 24 serving cells), the pipeline reports an average RSRP of -89.6 dBm, an average SINR of 4.6 dB, and an average downlink throughput of 14 Mbps. It flags 7 problem cells, with causes such as low SINR, poor coverage and handover failures. It also shows the expected relationship between radio quality and speed: throughput is about 4 Mbps when SINR is below 0 dB and about 27 Mbps above 10 dB.

## Tech stack

Python (pandas, openpyxl), SQL (SQLite), Power BI (DAX), Excel reporting

## Possible improvements

- Replace the simulated dataset with real drive test logs (for example from G-NetTrack) and compare the results
- Add 5G NR measurements and KPIs
- Add trend tracking across multiple days
- Send the daily report by email automatically
