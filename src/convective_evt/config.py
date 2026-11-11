"""Stage 0 analysis window and grid (Gensini and Brooks 2018)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
OUTPUTS = ROOT / "outputs" / "stage0"

SPC_URL = "https://www.spc.noaa.gov/wcm/data/1950-2025_actual_tornadoes.csv"
SPC_CSV = DATA_RAW / "1950-2025_actual_tornadoes.csv"

YEAR_START = 1979
YEAR_END = 2017
# Gensini-Brooks CONUS window used for the 95th-meridian split.
LAT_MIN, LAT_MAX = 28.0, 48.0
LON_MIN, LON_MAX = -110.0, -80.0
MERIDIAN = -95.0
GRID_STEP = 1.0
GAUSS_SIGMA_DEG = 1.0

# NARR 3-hourly at NOAA PSL (OpenDAP). Derived annual fields are tiny.
NARR_MONO_OPENDAP = "https://psl.noaa.gov/thredds/dodsC/Datasets/NARR/monolevel"
NARR_PRES_OPENDAP = "https://psl.noaa.gov/thredds/dodsC/Datasets/NARR/pressure"
NARR_FIXED_OPENDAP = "https://psl.noaa.gov/thredds/dodsC/Datasets/NARR/time_invariant"
NARR_PRES_HTTP = "https://downloads.psl.noaa.gov/Datasets/NARR/pressure"
NARR_MONO_HTTP = "https://downloads.psl.noaa.gov/Datasets/NARR/monolevel"
NARR_FIXED_HTTP = "https://downloads.psl.noaa.gov/Datasets/NARR/time_invariant"
NARR_CACHE = ROOT / "data" / "interim" / "narr"
STP_ANNUAL_DIR = OUTPUTS / "stp_annual"
NARR_LEVEL_500_HPA = 500.0
# Convective day starts at 12 UTC (Gensini and Brooks 2018).
STP_DAY_START_HOUR = 12

# Outbreak GPD: exceedances of daily CONUS count.
OUTBREAK_Q = 0.90
EARLY = (1979, 1997)
LATE = (1998, 2017)
