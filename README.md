# SAR Change Detection Validation Framework

A comprehensive validation framework for SAR-based building construction detection using Sentinel-1 data and OpenEO.

Portions of this software are adapted from SENBYGG:

Copyright (c) 2025 NORCE Norwegian Research Centre AS, Norwegian Mapping Authority (NMA), Norwegian Space Agency (NOSA), and contributors.

Licensed under the MIT License
https://gitlab.norceresearch.no/earth-observation-public/senbygg


## Overview

This repository contains tools for validating SAR change detection algorithms against ground truth construction data. It supports:

- Multiple temporal strategies (1-month to 12-month windows)
- Year-over-year and within-year comparisons
- 4-vote change detection (ASC/DESC VH/VV polarizations)
- Configurable detection parameters
- Comprehensive validation metrics and visualizations

## Project Structure

```
sar-change-detection-validation/
├── src/
│   ├── data/
│   │   └── download_medians.py          # Download SAR medians from OpenEO
│   ├── processing/
│   │   └── local_parameter_testing.py   # Test parameter combinations locally
│   └── analysis/
│       ├── visualize_results.py         # Generate visualizations
│       ├── generate_validation_report.py # Comprehensive validation report
│       └── generate_additional_analysis.py # Deep-dive analysis
├── config/
│   └── validation_config.py             # Centralized configuration
├── data/
│   └── ground_truth/                    # Ground truth GeoJSON files
├── outputs/
│   ├── preprocessed_data/
│   │   └── medians/                     # Downloaded SAR medians
│   └── validation_results/
│       ├── metrics/                     # CSV files with results
│       ├── plots/                       # Visualization outputs
│       └── rasters/                     # Generated change maps (optional)
├── docs/
│   └── methodology.md                   # Detailed methodology
├── requirements.txt
├── .gitignore
└── README.md
```

## Installation

### Requirements

- Python 3.8+
- OpenEO credentials (for data download)

### Setup

```bash
# Clone the repository
git clone https://github.com/sentinel-endring/sar-change-detection-validation.git
cd sar-change-detection-validation

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Quick Start

### 1. Prepare Ground Truth Data

Place your ground truth GeoJSON file in `data/ground_truth/`:

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "geometry": {"type": "Point", "coordinates": [lon, lat]},
      "properties": {
        "startDato": "06/01/2022 00:00:00",
        "sluttDato": "08/15/2022 00:00:00",
        "description": "Building site description"
      }
    }
  ]
}
```

### 2. Download SAR Medians

Download preprocessed SAR medians from OpenEO:

```bash
python src/data/download_medians.py data/ground_truth/your_points.geojson
```

This downloads 8-band median rasters (P1 & P2 medians for ASC/DESC VH/VV) for each temporal strategy and ground truth point.

**Output:** `outputs/preprocessed_data/medians/*.tif`

### 3. Run Parameter Testing

Test all parameter combinations locally:

```bash
python src/processing/local_parameter_testing.py data/ground_truth/your_points.geojson
```

Optional: Save all change map rasters (warning: generates many files):
```bash
python src/processing/local_parameter_testing.py data/ground_truth/your_points.geojson --save-rasters
```

**Output:** 
- `outputs/validation_results/metrics/all_detections.csv` - Detailed detection results
- `outputs/validation_results/metrics/validation_metrics.csv` - Summary metrics by parameter combination

### 4. Generate Visualizations

Create comprehensive validation plots:

```bash
python src/analysis/visualize_results.py
python src/analysis/generate_validation_report.py
python src/analysis/generate_additional_analysis.py
```

**Output:** Plots in `outputs/validation_results/plots/` and `outputs/validation_results/report/`

## Workflow Details

### Temporal Strategies

The framework tests 7 temporal strategies:

| Strategy ID | Description | Window | Comparison Type |
|-------------|-------------|--------|-----------------|
| 1m-within | 1-month within-year | 30 days | Before vs. After |
| 1m-yoy | 1-month year-over-year | 30 days | Last year vs. This year |
| 2m-within | 2-month within-year | 60 days | Before vs. After |
| 2m-yoy | 2-month year-over-year | 60 days | Last year vs. This year |
| 3m-yoy | 3-month year-over-year | 90 days | Last year vs. This year |
| 6m-yoy | 6-month year-over-year | 180 days | Last year vs. This year |
| 12m-yoy | 12-month year-over-year | 365 days | Last year vs. This year |

### Parameter Combinations

The framework tests:
- **Vote thresholds:** 1/4, 2/4, 3/4, 4/4 (number of polarizations agreeing on change)
- **Magnitude thresholds:** 2.0, 2.5, 3.0, 3.5 dB (minimum backscatter change)
- **Buffer sizes:** 10m, 15m, 20m, 25m, 30m (spatial search radius around ground truth points)

**Total tests per point:** 7 strategies × 4 vote thresholds × 4 magnitude thresholds × 5 buffer sizes = 560 tests

### Detection Logic

1. Calculate absolute difference between Period 1 and Period 2 medians
2. For each of 4 polarizations (ASC_VH, ASC_VV, DESC_VH, DESC_VV), vote "change" if difference ≥ magnitude threshold
3. Sum votes (0-4)
4. Declare change if total votes ≥ vote threshold
5. Check if ANY pixel inside buffer shows change → detection success

## Configuration

Edit `config/validation_config.py` to customize:

- Area of Interest (AOI)
- OpenEO backend settings
- Temporal parameters (detection lag, window sizes)
- Output directories
- Spatial resolution and CRS

## Output Files

### Metrics

- `all_detections.csv` - Individual detection results for every parameter combination × point
  - Columns: combo_id, temporal_strategy, vote_threshold, magnitude_db, point_id, buffer_*m_detected, buffer_*m_detection_ratio, etc.

- `validation_metrics.csv` - Aggregated metrics by parameter combination
  - Columns: temporal_strategy, vote_threshold, magnitude_db, buffer_*m_detection_rate, buffer_*m_avg_detection_ratio

### Visualizations

- Detection rate by temporal strategy
- Detection rate heatmaps (vote × magnitude)
- Buffer size comparison
- Per-point performance analysis
- Detection strength distribution
- Confusion matrices (if negative samples available)

## Interpreting Results

### Detection Rate
Percentage of ground truth points successfully detected with the given parameter combination.

### Detection Ratio
Percentage of pixels within the buffer showing change. Higher ratios indicate stronger signals.

### Buffer Size Analysis
- Smaller buffers (10-15m) → Reduce false positives for single-pixel buildings
- Larger buffers (25-30m) → Increase detection sensitivity but risk false positives

### Vote Threshold Effects
- **1/4 votes:** High sensitivity, high false positives
- **2/4 votes:** Balanced approach
- **3/4 votes:** Conservative, low false positives
- **4/4 votes:** Very conservative, may miss weak signals

## Best Practices

1. **Start with median download** to avoid repeated OpenEO API calls
2. **Test locally** using `local_parameter_testing.py` for rapid iteration
3. **Inspect rasters in QGIS** to verify spatial accuracy
4. **Compare buffer sizes** to find optimal trade-off
5. **Consider temporal strategy** based on:
   - Data availability (seasonal gaps)
   - Construction speed (fast vs. slow projects)
   - Seasonal effects (vegetation, snow)


## License

MIT License - see LICENSE file for details

## Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Submit a pull request with clear description

## Contact

For questions or issues, please open a GitHub issue or contact [your email]

## Acknowledgments
Portions of this software are adapted from SENBYGG
Copyright (c) 2025 NORCE Norwegian Research Centre AS, Norwegian Mapping Authority (NMA), Norwegian Space Agency (NOSA), and contributors.

Licensed under the MIT License
https://gitlab.norceresearch.no/earth-observation-public/senbygg

Further, this work has been partly funded by the Norwegian Space Agency, contract number 74CO2504. 
