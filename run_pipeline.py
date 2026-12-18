"""
Full pipeline in one command: load + clean data, then build the daily report.
Run:  python run_pipeline.py
Schedule it: Windows Task Scheduler (daily) or cron:  0 7 * * *  python /path/run_pipeline.py
"""
import logging
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).parent
logging.basicConfig(filename=BASE / "pipeline.log", level=logging.INFO,
                    format="%(asctime)s | %(levelname)s | %(message)s")

for step in ("load_data.py", "daily_report.py"):
    logging.info("Starting %s", step)
    result = subprocess.run([sys.executable, str(BASE / step)], cwd=BASE)
    if result.returncode != 0:
        logging.error("%s failed (exit code %s). Pipeline stopped.", step, result.returncode)
        sys.exit(result.returncode)
    logging.info("%s finished OK", step)
print("Pipeline finished OK")
