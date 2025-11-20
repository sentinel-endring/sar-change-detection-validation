# Quick Start Guide

Get started with SAR change detection validation in 5 minutes!

## Prerequisites

- Python 3.8 or higher
- OpenEO account (free at [dataspace.copernicus.eu](https://dataspace.copernicus.eu))
- Ground truth data (construction dates and locations)

## 1. Installation

```bash
# Clone repository
git clone https://github.com/sentinel-endring/sar-change-detection-validation.git
cd sar-change-detection-validation

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## 2. Prepare Ground Truth Data

Create or place your ground truth GeoJSON in `data/ground_truth/`:

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "geometry": {
        "type": "Point",
        "coordinates": [longitude, latitude]
      },
      "properties": {
        "startDato": "06/01/2022 00:00:00",
        "sluttDato": "08/15/2022 00:00:00",
        "description": "Your construction site"
      }
    }
  ]
}
```

See `data/ground_truth/example_ground_truth.geojson` for a complete example.

## 3. Configure Your Area

Edit `config/validation_config.py`:

```python
# Update to your area of interest
VALIDATION_AOI = {
    "type": "FeatureCollection",
    "features": [{
        "type": "Feature",
        "geometry": {
            "coordinates": [[
                [west, north],
                [west, south],
                [east, south],
                [east, north],
                [west, north]
            ]],
            "type": "Polygon"
        }
    }]
}

# Update CRS for your region (find at epsg.io)
TARGET_CRS = "EPSG:32632"  # UTM zone 32N
```

## 4. Download SAR Data

This step requires OpenEO authentication:

```bash
python src/data/download_medians.py data/ground_truth/your_points.geojson
```

**First time?** You'll be prompted to authenticate via web browser.

**What it does:**
- Connects to OpenEO Copernicus Dataspace
- Downloads Sentinel-1 medians for each temporal strategy
- Saves 8-band GeoTIFFs to `outputs/preprocessed_data/medians/`

**Time:** ~10-30 minutes (depending on number of points and strategies)

## 5. Run Validation

Test all parameter combinations locally (fast - no API calls!):

```bash
python src/processing/local_parameter_testing.py data/ground_truth/your_points.geojson
```

Optional: Save all change detection rasters (generates many files):
```bash
python src/processing/local_parameter_testing.py data/ground_truth/your_points.geojson --save-rasters
```

**What it does:**
- Loads downloaded medians
- Tests 112 parameter combinations (7 strategies × 4 votes × 4 magnitudes)
- Tests 5 buffer sizes for each
- Saves results to `outputs/validation_results/metrics/`

**Time:** 1-2 minutes for 5 points

## 6. Generate Visualizations

```bash
# Basic plots
python src/analysis/visualize_results.py

# Comprehensive validation report
python src/analysis/generate_validation_report.py

# Deep-dive analysis
python src/analysis/generate_additional_analysis.py
```

**Outputs:** Saved to `outputs/validation_results/plots/` and `outputs/validation_results/report/`

## 7. View Results

Open the plots:
- Detection rate by strategy
- Parameter sensitivity heatmaps
- Buffer size comparisons
- Per-point performance

Read the metrics:
```bash
# Summary by parameter combination
cat outputs/validation_results/metrics/validation_metrics.csv

# Detailed per-point results
cat outputs/validation_results/metrics/all_detections.csv
```

## Example Workflow

```bash
# Full workflow for 5 validation points
cd sar-change-detection-validation

# Activate environment
source venv/bin/activate

# Download SAR medians (~20 min)
python src/data/download_medians.py data/ground_truth/my_sites.geojson

# Run validation (~2 min)
python src/processing/local_parameter_testing.py data/ground_truth/my_sites.geojson

# Generate all visualizations (~30 sec)
python src/analysis/visualize_results.py
python src/analysis/generate_validation_report.py
python src/analysis/generate_additional_analysis.py

# View top performing combinations
head -n 20 outputs/validation_results/metrics/validation_metrics.csv
```