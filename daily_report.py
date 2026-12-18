"""
Daily RAN KPI report.
Reads ran_kpi.db with SQL, flags problem cells, writes an Excel + TXT report.
Run:  python daily_report.py
Needs: pandas, openpyxl
"""
import logging
import sqlite3
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# ================= CONFIG (change per operator) =================
MIN_SAMPLES        = 20     # ignore cells with fewer samples (not enough data)
MAX_AVG_SINR_DB    = 0.0    # problem if avg SINR is below this
MAX_POOR_RSRP_PCT  = 5.0    # problem if % of samples with RSRP < -105 dBm is above this
MAX_POOR_SINR_PCT  = 40.0   # problem if % of samples with SINR < 0 dB is above this
MAX_HO_FAIL        = 0      # problem if HO failures are above this
MAX_RLF            = 0      # problem if radio link failures are above this
# =================================================================

BASE = Path(__file__).parent
DB = BASE / "ran_kpi.db"
OUT = BASE / "reports"
OUT.mkdir(exist_ok=True)

logging.basicConfig(
    filename=BASE / "pipeline.log", level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

OVERALL_SQL = """
SELECT COUNT(*)                                        AS samples,
       COUNT(DISTINCT cell_id)                         AS cells_seen,
       ROUND(AVG(rsrp_dbm), 1)                         AS avg_rsrp_dbm,
       ROUND(AVG(sinr_db), 1)                          AS avg_sinr_db,
       ROUND(AVG(dl_throughput_mbps), 2)               AS avg_dl_mbps,
       ROUND(100.0 * SUM(rsrp_dbm < -105) / COUNT(*), 1) AS pct_poor_rsrp,
       SUM(event = 'HO_SUCCESS')                       AS ho_success,
       SUM(event = 'HO_FAIL')                          AS ho_fail,
       SUM(event = 'RLF')                              AS rlf_events
FROM measurements;
"""

def main():
    con = sqlite3.connect(DB)
    overall = SimpleNamespace(**pd.read_sql(OVERALL_SQL, con).to_dict("records")[0])
    cells = pd.read_sql("SELECT * FROM v_cell_kpis WHERE samples >= ?", con, params=(MIN_SAMPLES,))
    con.close()

    # ---- Detect problem cells and say WHY ----
    def reasons(r):
        out = []
        if r.avg_sinr_db < MAX_AVG_SINR_DB:      out.append(f"Low avg SINR ({r.avg_sinr_db} dB)")
        if r.pct_poor_rsrp > MAX_POOR_RSRP_PCT:  out.append(f"Poor RSRP {r.pct_poor_rsrp}% of samples")
        if r.pct_poor_sinr > MAX_POOR_SINR_PCT:  out.append(f"Poor SINR {r.pct_poor_sinr}% of samples")
        if r.ho_fail > MAX_HO_FAIL:              out.append(f"{int(r.ho_fail)} HO failure(s)")
        if r.rlf_count > MAX_RLF:                out.append(f"{int(r.rlf_count)} RLF event(s)")
        return "; ".join(out)

    cells["issues"] = cells.apply(reasons, axis=1)
    cells["issue_count"] = cells["issues"].apply(lambda s: len(s.split("; ")) if s else 0)
    problems = (cells[cells.issue_count > 0]
                .sort_values(["issue_count", "avg_sinr_db"], ascending=[False, True])
                .drop(columns=["cell_lat", "cell_lon"]))

    today = date.today().isoformat()
    xlsx = OUT / f"ran_report_{today}.xlsx"
    txt = OUT / f"ran_report_{today}.txt"

    # ---- Excel report ----
    summary = pd.DataFrame({
        "KPI": ["Samples", "Cells seen", "Avg RSRP (dBm)", "Avg SINR (dB)", "Avg DL throughput (Mbps)",
                "Poor RSRP samples (%)", "Handover success", "Handover failure", "RLF events",
                "Problem cells flagged"],
        "Value": [overall.samples, overall.cells_seen, overall.avg_rsrp_dbm, overall.avg_sinr_db,
                  overall.avg_dl_mbps, overall.pct_poor_rsrp, overall.ho_success, overall.ho_fail,
                  overall.rlf_events, len(problems)],
    })
    thresholds = pd.DataFrame({
        "Threshold": ["Min samples per cell", "Max avg SINR (dB)", "Max poor RSRP (%)",
                      "Max poor SINR (%)", "Max HO failures", "Max RLF events"],
        "Value": [MIN_SAMPLES, MAX_AVG_SINR_DB, MAX_POOR_RSRP_PCT, MAX_POOR_SINR_PCT, MAX_HO_FAIL, MAX_RLF],
        "Note": ["Cells below this are skipped", "Flag if avg SINR is below", "Poor RSRP means below -105 dBm",
                 "Poor SINR means below 0 dB", "Flag if above", "Flag if above"],
    })
    with pd.ExcelWriter(xlsx, engine="openpyxl") as w:
        summary.to_excel(w, sheet_name="Summary", index=False)
        problems.to_excel(w, sheet_name="Problem Cells", index=False)
        cells.drop(columns=["cell_lat", "cell_lon"]).sort_values("avg_sinr_db").to_excel(w, sheet_name="All Cells", index=False)
        thresholds.to_excel(w, sheet_name="Thresholds", index=False)
        for ws in w.book.worksheets:
            for c in ws[1]:
                c.font = Font(name="Arial", bold=True, color="FFFFFF")
                c.fill = PatternFill("solid", fgColor="1F3864")
                c.alignment = Alignment(horizontal="center", vertical="center")
            for row in ws.iter_rows(min_row=2):
                for c in row:
                    c.font = Font(name="Arial", size=10)
            for i, col in enumerate(ws.columns, 1):
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
                ws.column_dimensions[get_column_letter(i)].width = min(max(width + 3, 12), 70)
            ws.freeze_panes = "A2"

    # ---- Short TXT report ----
    lines = [f"RAN Daily KPI Report - {today}", "=" * 40,
             f"Samples: {overall.samples} | Cells: {overall.cells_seen}",
             f"Avg RSRP: {overall.avg_rsrp_dbm} dBm | Avg SINR: {overall.avg_sinr_db} dB | "
             f"Avg DL: {overall.avg_dl_mbps} Mbps",
             f"HO success: {overall.ho_success} | HO fail: {overall.ho_fail} | RLF: {overall.rlf_events}",
             "", f"Problem cells: {len(problems)}"]
    for r in problems.itertuples():
        lines.append(f" - {r.cell_id} (band {r.band}): {r.issues}")
    txt.write_text("\n".join(lines), encoding="utf-8")

    logging.info("Report created: %s | samples=%s | problem_cells=%s", xlsx.name, overall.samples, len(problems))
    print("\n".join(lines))
    print(f"\nSaved: {xlsx.name} and {txt.name}")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        logging.exception("daily_report failed")
        raise
