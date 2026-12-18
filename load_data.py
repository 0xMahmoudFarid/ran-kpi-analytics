"""
Load + clean drive test data and store it in SQLite.
Run:  python load_data.py
Needs: pandas (pip install pandas)
"""
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path(__file__).parent
DB = BASE / "ran_kpi.db"

# ---------- 1. Read ----------
cells = pd.read_csv(BASE / "cell_sites.csv")
log = pd.read_csv(BASE / "drive_test_log.csv", parse_dates=["timestamp"])
print(f"Raw log rows: {len(log)}")

# ---------- 2. Clean ----------
# 2.1 Duplicates
before = len(log)
log = log.drop_duplicates().sort_values("timestamp").reset_index(drop=True)
print(f"Removed duplicates: {before - len(log)}")

# 2.2 GPS outliers: distance from a rolling median position > 500 m
lat_med = log["lat"].rolling(15, center=True, min_periods=1).median()
lon_med = log["lon"].rolling(15, center=True, min_periods=1).median()
dy = (log["lat"] - lat_med) * 111_320
dx = (log["lon"] - lon_med) * 111_320 * np.cos(np.radians(log["lat"]))
gps_bad = np.hypot(dx, dy) > 500
print(f"GPS outliers found: {int(gps_bad.sum())}")
log.loc[gps_bad, ["lat", "lon"]] = np.nan
log[["lat", "lon"]] = log[["lat", "lon"]].interpolate(limit_direction="both")

# 2.3 Missing radio values: fill short gaps (max 3 s) by interpolation
missing_before = int(log[["rsrq_db", "sinr_db", "cqi"]].isna().sum().sum())
log[["rsrq_db", "sinr_db"]] = log[["rsrq_db", "sinr_db"]].interpolate(limit=3)
log["cqi"] = log["cqi"].interpolate(limit=3).round()
missing_after = int(log[["rsrq_db", "sinr_db", "cqi"]].isna().sum().sum())
print(f"Missing radio values: {missing_before} -> {missing_after}")

# 2.4 Sanity ranges (3GPP-style valid ranges)
valid = log["rsrp_dbm"].between(-140, -44)
print(f"Dropped out-of-range RSRP rows: {int((~valid).sum())}")
log = log[valid]

# 2.5 Keep only cells that exist in the reference table
log = log[log["cell_id"].isin(cells["cell_id"])]

log["timestamp"] = log["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
cols = ["timestamp", "lat", "lon", "speed_kmh", "technology", "cell_id", "rsrp_dbm",
        "rsrq_db", "sinr_db", "cqi", "dl_throughput_mbps", "ul_throughput_mbps", "event"]
log = log[cols]

# ---------- 3. Load into SQLite ----------
con = sqlite3.connect(DB)
con.executescript((BASE / "schema.sql").read_text())
cells.to_sql("cells", con, if_exists="append", index=False)
log.to_sql("measurements", con, if_exists="append", index=False)
con.commit()

n = con.execute("SELECT COUNT(*) FROM measurements").fetchone()[0]
print(f"Loaded {len(cells)} cells and {n} measurements into {DB.name}")

# ---------- 4. Export tables for Power BI ----------
out = BASE / "powerbi_data"
out.mkdir(exist_ok=True)
pd.read_sql("SELECT * FROM v_samples", con).to_csv(out / "samples.csv", index=False)
pd.read_sql("SELECT * FROM v_cell_kpis", con).to_csv(out / "cell_kpis.csv", index=False)
print(f"Exported Power BI files to {out.name}/")
con.close()
