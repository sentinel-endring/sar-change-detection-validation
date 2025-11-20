"""
Centralized Configuration for SAR Change Detection Validation
"""

from pathlib import Path

# ============================================================================
# OPENEO CONNECTION SETTINGS
# ============================================================================

OPENEO_BACKEND = "openeo.dataspace.copernicus.eu"
BACKSCATTER_COEFFICIENT = "sigma0-ellipsoid"
ELEVATION_MODEL = "COPERNICUS_30"

# ============================================================================
# VALIDATION AOI (Area of Interest)
# ============================================================================

# Example AOI for validation
# Replace with your actual area coordinates
VALIDATION_AOI = {
    "type": "FeatureCollection",
    "features": [{
        "type": "Feature",
        "properties": {},
        "geometry": {
            "coordinates": [
                [
                    [6.970268014723445, 61.29294848336929],
                    [6.970268014723445, 61.290478771576375],
                    [6.976558176802712, 61.290478771576375],
                    [6.976558176802712, 61.29294848336929],
                    [6.970268014723445, 61.29294848336929]
                ]
            ],
            "type": "Polygon"
        }
    }]
}

# ============================================================================
# SPATIAL SETTINGS
# ============================================================================

TARGET_CRS = "EPSG:32632"  # UTM zone 32N - adjust for your area
BUFFER_DISTANCES = [10, 15, 20, 25, 30]  # meters

# ============================================================================
# TEMPORAL SETTINGS
# ============================================================================

DETECTION_LAG_DAYS = 21  # Days to wait after construction start

# Temporal strategies to test
TEMPORAL_STRATEGIES = [
    {"id": "1m-within", "window_months": 1, "is_yoy": False},
    {"id": "1m-yoy", "window_months": 1, "is_yoy": True},
    {"id": "2m-within", "window_months": 2, "is_yoy": False},
    {"id": "2m-yoy", "window_months": 2, "is_yoy": True},
    {"id": "3m-yoy", "window_months": 3, "is_yoy": True},
    {"id": "6m-yoy", "window_months": 6, "is_yoy": True},
    {"id": "12m-yoy", "window_months": 12, "is_yoy": True},
]

# ============================================================================
# DETECTION PARAMETERS
# ============================================================================

VOTE_THRESHOLDS = [1, 2, 3, 4]  # Number of polarizations that must agree
MAGNITUDE_THRESHOLDS = [2.0, 2.5, 3.0, 3.5]  # Minimum change in dB

# ============================================================================
# DIRECTORY STRUCTURE
# ============================================================================

BASE_DIR = Path(".")
DATA_DIR = BASE_DIR / "data"
OUTPUTS_DIR = BASE_DIR / "outputs"

# Input directories
GROUND_TRUTH_DIR = DATA_DIR / "ground_truth"

# Output directories
PREPROCESSED_DIR = OUTPUTS_DIR / "preprocessed_data"
MEDIANS_DIR = PREPROCESSED_DIR / "medians"

VALIDATION_DIR = OUTPUTS_DIR / "validation_results"
METRICS_DIR = VALIDATION_DIR / "metrics"
PLOTS_DIR = VALIDATION_DIR / "plots"
RASTERS_DIR = VALIDATION_DIR / "rasters"
REPORT_DIR = VALIDATION_DIR / "report"

# ============================================================================
# VISUALIZATION SETTINGS
# ============================================================================

# Colors for plots
COLOR_PALETTE = {
    'lenient': '#e74c3c',      # Red - high sensitivity
    'moderate': '#f39c12',     # Orange - balanced
    'conservative': '#27ae60', # Green - low false positives
    'very_conservative': '#3498db'  # Blue - very strict
}

# Figure sizes
FIGURE_SIZE_LARGE = (16, 12)
FIGURE_SIZE_MEDIUM = (14, 10)
FIGURE_SIZE_SMALL = (10, 6)

# DPI for saved figures
FIGURE_DPI = 300

# ============================================================================
# REPORTING SETTINGS
# ============================================================================

# Top N combinations to report
TOP_N_REPORT = 10

# Detection strategy categories
DETECTION_CATEGORIES = {
    'lenient': {'vote': 1, 'magnitude': 2.0},
    'moderate': {'vote': 2, 'magnitude': 2.5},
    'conservative': {'vote': 3, 'magnitude': 3.0},
    'very_conservative': {'vote': 4, 'magnitude': 3.5}
}
