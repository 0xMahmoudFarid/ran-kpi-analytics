-- RAN KPI Analytics: SQLite schema
PRAGMA foreign_keys = ON;

DROP VIEW  IF EXISTS v_cell_kpis;
DROP VIEW  IF EXISTS v_samples;
DROP TABLE IF EXISTS measurements;
DROP TABLE IF EXISTS cells;

CREATE TABLE cells (
    cell_id        TEXT PRIMARY KEY,
    site_id        TEXT NOT NULL,
    enb_id         INTEGER NOT NULL,
    pci            INTEGER NOT NULL,
    band           INTEGER NOT NULL,
    earfcn         INTEGER NOT NULL,
    azimuth        INTEGER NOT NULL,
    bandwidth_mhz  INTEGER NOT NULL,
    tx_power_dbm   REAL NOT NULL,
    lat            REAL NOT NULL,
    lon            REAL NOT NULL
);

CREATE TABLE measurements (
    sample_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp           TEXT NOT NULL,
    lat                 REAL NOT NULL,
    lon                 REAL NOT NULL,
    speed_kmh           REAL,
    technology          TEXT,
    cell_id             TEXT NOT NULL REFERENCES cells(cell_id),
    rsrp_dbm            REAL NOT NULL,
    rsrq_db             REAL,
    sinr_db             REAL,
    cqi                 INTEGER,
    dl_throughput_mbps  REAL,
    ul_throughput_mbps  REAL,
    event               TEXT NOT NULL DEFAULT 'none'
);

CREATE INDEX idx_meas_cell ON measurements(cell_id);
CREATE INDEX idx_meas_time ON measurements(timestamp);

-- Samples with a coverage / quality class (thresholds are common RF planning values)
CREATE VIEW v_samples AS
SELECT m.*,
       CASE WHEN rsrp_dbm >= -85  THEN 'Excellent'
            WHEN rsrp_dbm >= -95  THEN 'Good'
            WHEN rsrp_dbm >= -105 THEN 'Fair'
            ELSE 'Poor' END AS coverage_class,
       CASE WHEN sinr_db >= 13 THEN 'Excellent'
            WHEN sinr_db >= 5  THEN 'Good'
            WHEN sinr_db >= 0  THEN 'Fair'
            ELSE 'Poor' END AS quality_class
FROM measurements m;

-- Per-cell KPI summary (feeds the dashboard)
CREATE VIEW v_cell_kpis AS
SELECT c.cell_id, c.site_id, c.band, c.pci, c.tx_power_dbm, c.lat AS cell_lat, c.lon AS cell_lon,
       COUNT(*)                                             AS samples,
       ROUND(AVG(m.rsrp_dbm), 1)                            AS avg_rsrp_dbm,
       ROUND(AVG(m.sinr_db), 1)                             AS avg_sinr_db,
       ROUND(AVG(m.dl_throughput_mbps), 2)                  AS avg_dl_mbps,
       ROUND(100.0 * SUM(m.rsrp_dbm < -105) / COUNT(*), 1)  AS pct_poor_rsrp,
       ROUND(100.0 * SUM(m.sinr_db  < 0)    / COUNT(m.sinr_db), 1) AS pct_poor_sinr,
       SUM(m.event = 'HO_SUCCESS')                          AS ho_success,
       SUM(m.event = 'HO_FAIL')                             AS ho_fail,
       SUM(m.event = 'RLF')                                 AS rlf_count
FROM measurements m
JOIN cells c ON c.cell_id = m.cell_id
GROUP BY c.cell_id;
