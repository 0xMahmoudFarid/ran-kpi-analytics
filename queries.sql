-- RAN KPI analysis queries (SQLite). Run in DB Browser for SQLite or: sqlite3 ran_kpi.db < queries.sql

-- 1) Overall network KPIs
SELECT COUNT(*) AS samples,
       ROUND(AVG(rsrp_dbm),1) AS avg_rsrp,
       ROUND(AVG(sinr_db),1)  AS avg_sinr,
       ROUND(AVG(dl_throughput_mbps),2) AS avg_dl_mbps,
       ROUND(100.0*SUM(rsrp_dbm < -105)/COUNT(*),1) AS pct_poor_coverage
FROM measurements;

-- 2) Worst 5 cells by average SINR (JOIN + GROUP BY)
SELECT c.cell_id, c.band, c.tx_power_dbm, COUNT(*) AS samples,
       ROUND(AVG(m.sinr_db),1) AS avg_sinr, ROUND(AVG(m.rsrp_dbm),1) AS avg_rsrp
FROM measurements m JOIN cells c USING (cell_id)
GROUP BY c.cell_id
HAVING samples >= 20
ORDER BY avg_sinr ASC
LIMIT 5;

-- 3) Handover success rate per cell (source cell = where the HO started)
SELECT cell_id,
       SUM(event IN ('HO_SUCCESS','HO_FAIL')) AS ho_attempts_seen,
       SUM(event = 'HO_SUCCESS') AS ho_success,
       SUM(event = 'HO_FAIL')    AS ho_fail,
       SUM(event = 'RLF')        AS rlf
FROM measurements
GROUP BY cell_id
HAVING ho_attempts_seen > 0 OR rlf > 0
ORDER BY ho_fail DESC, rlf DESC;

-- 4) Rolling 60-second average SINR (window function)
SELECT timestamp, cell_id, sinr_db,
       ROUND(AVG(sinr_db) OVER (ORDER BY timestamp ROWS BETWEEN 59 PRECEDING AND CURRENT ROW),1) AS sinr_60s_avg
FROM measurements
ORDER BY timestamp
LIMIT 20;

-- 5) Rank cells by average throughput within each band (RANK + PARTITION)
SELECT band, cell_id, avg_dl_mbps,
       RANK() OVER (PARTITION BY band ORDER BY avg_dl_mbps DESC) AS rank_in_band
FROM v_cell_kpis;

-- 6) Poor coverage hotspots: 100 m grid cells with the most poor-RSRP samples
SELECT ROUND(lat,3) AS lat_bin, ROUND(lon,3) AS lon_bin, COUNT(*) AS poor_samples,
       ROUND(AVG(rsrp_dbm),1) AS avg_rsrp
FROM measurements
WHERE rsrp_dbm < -105
GROUP BY lat_bin, lon_bin
ORDER BY poor_samples DESC
LIMIT 10;

-- 7) Coverage class distribution (uses the view)
SELECT coverage_class, COUNT(*) AS samples,
       ROUND(100.0*COUNT(*)/(SELECT COUNT(*) FROM measurements),1) AS pct
FROM v_samples GROUP BY coverage_class ORDER BY MIN(rsrp_dbm) DESC;

-- 8) Throughput vs SINR bucket (shows the link between radio quality and speed)
SELECT CASE WHEN sinr_db < 0 THEN '< 0 dB'
            WHEN sinr_db < 10 THEN '0-10 dB'
            WHEN sinr_db < 20 THEN '10-20 dB'
            ELSE '>= 20 dB' END AS sinr_bucket,
       COUNT(*) AS samples, ROUND(AVG(dl_throughput_mbps),1) AS avg_dl_mbps
FROM measurements WHERE sinr_db IS NOT NULL
GROUP BY sinr_bucket ORDER BY MIN(sinr_db);
