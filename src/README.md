# Source Code

This directory contains all the Python scripts for the SAR change detection validation framework.

## Directory Structure

```
src/
├── data/           # Data acquisition and preprocessing
├── processing/     # Core validation processing
└── analysis/       # Results analysis and visualization
```

## Scripts Overview

### data/
- **download_medians.py**: Downloads SAR median composites from OpenEO
  - Connects to OpenEO Copernicus Dataspace
  - Generates 8-band median rasters (P1 & P2, ASC/DESC, VH/VV)
  - One raster per temporal strategy × point combination
  - Runtime: ~10-30 minutes depending on number of points

### processing/
- **local_parameter_testing.py**: Tests all parameter combinations locally
  - Applies 4-vote change detection algorithm
  - Tests multiple buffer sizes simultaneously
  - Generates detection metrics and optional change maps
  - Runtime: ~1-2 minutes for typical validation set
  - **FIXED**: Now assigns combo_ids correctly based on parameters

### analysis/
- **visualize_results.py**: Creates standard validation plots
  - Detection rate by temporal strategy
  - Parameter sensitivity heatmaps
  - Buffer size comparisons
  - Per-point performance analysis

- **generate_validation_report.py**: Comprehensive validation report
  - Professional plots for scientific reporting
  - Buffer size comparison across strategies
  - Conservative vs. lenient parameter analysis
  - Temporal window effectiveness
  - Saves to `outputs/validation_results/report/`

- **generate_additional_analysis.py**: Deep-dive analysis
  - Detection strength distribution
  - Parameter trade-off curves
  - Failure mode analysis
  - Scatter plots showing detection characteristics

## Running the Scripts

All scripts should be run from the **project root directory**:

```bash
# From: /path/to/sar-change-detection-validation/

# 1. Download SAR medians
python src/data/download_medians.py data/ground_truth/your_points.geojson

# 2. Run validation
python src/processing/local_parameter_testing.py data/ground_truth/your_points.geojson

# 3. Generate visualizations
python src/analysis/visualize_results.py
python src/analysis/generate_validation_report.py
python src/analysis/generate_additional_analysis.py
```

## Path Configuration

All scripts use relative paths from the project root:
- Input: `data/ground_truth/`
- Medians: `outputs/preprocessed_data/medians/`
- Results: `outputs/validation_results/metrics/`
- Plots: `outputs/validation_results/plots/` and `.../report/`

If you need to customize paths, edit `config/validation_config.py`.

## Dependencies

See `requirements.txt` in the project root.

Key dependencies:
- `openeo` - OpenEO API client
- `rasterio` - Raster I/O
- `geopandas` - Vector data handling
- `matplotlib`, `seaborn` - Visualization

## Development

When adding new scripts:
1. Place in appropriate subdirectory (data/processing/analysis)
2. Use relative paths from project root
3. Add docstrings explaining purpose and usage
4. Update this README
5. Add any new dependencies to requirements.txt

## Testing

No formal test suite yet, but you can verify installation:

```bash
# Test imports
python -c "import openeo, rasterio, geopandas; print('All imports successful!')"

# Test OpenEO connection
python -c "import openeo; openeo.connect('openeo.dataspace.copernicus.eu').authenticate_oidc()"
```

## Common Issues

**Import errors**: Make sure you've activated the virtual environment and installed requirements
**Path errors**: Always run scripts from project root, not from src/ subdirectories
**OpenEO authentication**: First-time users need to authenticate via web browser

## See Also

- Main README: `../README.md`
- Configuration: `../config/validation_config.py`
- Methodology: `../docs/methodology.md`
- Quick start: `../QUICKSTART.md`
