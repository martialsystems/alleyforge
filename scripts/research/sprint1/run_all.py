# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Run every sprint1 step into one output folder (default logs/research/sprint1)."""
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for name in ("04_baselines.py", "01_c2_reports.py", "02_c1_break.py", "03_c4_swap.py", "06_c2_posthoc.py", "07_lcl_1994.py"):
    print("==", name, flush=True)
    sys.argv = [name] + sys.argv[1:2]
    try:
        runpy.run_path(str(HERE / name), run_name="__main__")
    except SystemExit as e:
        if e.code not in (0, None):
            raise
