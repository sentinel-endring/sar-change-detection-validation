# Methodology: SAR Change Detection Validation

## Overview

This validation framework evaluates SAR-based change detection algorithms for identifying building construction using Sentinel-1 data. The approach combines multiple temporal strategies, polarization bands, and detection thresholds to optimize detection accuracy.

## Data Sources

### Sentinel-1 SAR Data
- **Collection**: SENTINEL1_GRD (Ground Range Detected)
- **Polarizations**: VH and VV (dual-pol)
- **Orbit passes**: Both Ascending and Descending
- **Resolution**: ~10m spatial resolution
- **Preprocessing**: 
  - Radiometric calibration (sigma0-ellipsoid)
  - Terrain correction (COPERNICUS_30 DEM)
  - Speckle noise removal
  - Conversion to dB scale

### Ground Truth Data
- Point locations of confirmed construction sites
- Construction start and end dates
- Coordinates in WGS84 (EPSG:4326)
- Reprojected to local UTM for analysis

## Detection Algorithm

### 1. Temporal Window Selection

Seven temporal strategies are tested:

| Strategy | Description | Window Size | Comparison |
|----------|-------------|-------------|------------|
| 1m-within | Short-term, same season | 30 days | Before vs. after construction start |
| 1m-yoy | Short-term, year-over-year | 30 days | Same season last year vs. this year |
| 2m-within | Medium-term, same season | 60 days | Before vs. after |
| 2m-yoy | Medium-term, year-over-year | 60 days | Last year vs. this year |
| 3m-yoy | Long-term, year-over-year | 90 days | Last year vs. this year |
| 6m-yoy | Seasonal, year-over-year | 180 days | Last year vs. this year |
| 12m-yoy | Annual, year-over-year | 365 days | Last year vs. this year |

**Within-year strategies** compare imagery immediately before and after construction start:
- Period 1: [start_date - window] to [start_date]
- Period 2: [start_date] to [start_date + 21 days]

**Year-over-year strategies** compare same seasons across years:
- Period 1: [start_date - 365 days - window] to [start_date - 365 days + 21 days]
- Period 2: [start_date - window] to [start_date + 21 days]

### 2. Median Composite Generation

For each temporal window:
1. Load all available Sentinel-1 images
2. Apply radiometric calibration and terrain correction
3. Convert to dB scale: 10 × log10(backscatter)
4. Separate by orbit direction (ASC/DESC) and polarization (VH/VV)
5. Calculate temporal median for each:
   - Ascending VH
   - Ascending VV
   - Descending VH
   - Descending VV

**Result**: 8-band raster (4 bands × 2 periods)

### 3. Change Detection (4-Vote System)

For each pixel, calculate absolute backscatter difference between periods:

```
diff_ASC_VH = |Period2_ASC_VH - Period1_ASC_VH|
diff_ASC_VV = |Period2_ASC_VV - Period1_ASC_VV|
diff_DESC_VH = |Period2_DESC_VH - Period1_DESC_VH|
diff_DESC_VV = |Period2_DESC_VV - Period1_DESC_VV|
```

Each band "votes" for change if difference exceeds magnitude threshold:

```
vote_ASC_VH = 1 if diff_ASC_VH ≥ magnitude_threshold else 0
vote_ASC_VV = 1 if diff_ASC_VV ≥ magnitude_threshold else 0
vote_DESC_VH = 1 if diff_DESC_VH ≥ magnitude_threshold else 0
vote_DESC_VV = 1 if diff_DESC_VV ≥ magnitude_threshold else 0

total_votes = sum(all votes)  # Range: 0-4
```

Declare change if: `total_votes ≥ vote_threshold`

**Vote threshold interpretation:**
- **1/4**: Any single band shows change → High sensitivity, high false positives
- **2/4**: At least two bands agree → Balanced approach
- **3/4**: Majority agreement → Conservative, fewer false positives
- **4/4**: Unanimous agreement → Very conservative, may miss weak signals

### 4. Spatial Validation

For each ground truth point:
1. Create square buffer of specified size (10m, 15m, 20m, 25m, or 30m)
2. Extract all pixels within buffer
3. Count pixels showing change
4. Calculate detection ratio: `changed_pixels / total_pixels`
5. **Detection = success** if ANY pixel shows change (ratio > 0)

**Buffer size rationale:**
- Typical building footprint: ~10m × 10m = 1-2 SAR pixels
- Smaller buffers (10-15m): Reduce false positives from nearby changes
- Larger buffers (25-30m): Increase sensitivity but risk including nearby features

## Parameter Space

### Total Combinations Tested

Per ground truth point:
- 7 temporal strategies
- 4 vote thresholds (1/4, 2/4, 3/4, 4/4)
- 4 magnitude thresholds (2.0, 2.5, 3.0, 3.5 dB)
- 5 buffer sizes (10, 15, 20, 25, 30m)

**Total**: 7 × 4 × 4 × 5 = 560 tests per point

For N ground truth points:
- Unique parameter combinations: 7 × 4 × 4 = 112
- Total individual tests: 112 × N × 5 buffers = 560N

## Metrics

### Per Combination Metrics

1. **Detection Rate**: Percentage of ground truth points successfully detected
   ```
   detection_rate = detected_points / total_points
   ```

2. **Average Detection Ratio**: Mean percentage of pixels showing change within buffers (for detected points only)
   ```
   avg_detection_ratio = mean(detection_ratio for detected points)
   ```

3. **Per-Buffer Performance**: Above metrics calculated separately for each buffer size

### Aggregate Metrics

- **Best performer**: Highest detection rate across all points
- **Strategy comparison**: Average detection rate by temporal strategy
- **Parameter sensitivity**: Detection rate vs. vote/magnitude thresholds
- **Buffer analysis**: Optimal buffer size for discrimination

## Validation Workflow

```mermaid
graph TD
    A[Ground Truth GeoJSON] --> B[Download SAR Medians]
    B --> C[8-band Median Rasters]
    C --> D[Local Parameter Testing]
    D --> E[Detection Results CSV]
    E --> F[Aggregate Metrics CSV]
    E --> G[Visualizations]
    F --> G
    G --> H[Validation Report]
```

## Statistical Considerations

### Challenges

1. **Small sample size**: Validation limited by number of ground truth points
2. **Spatial autocorrelation**: Nearby points not independent
3. **Temporal variability**: Seasonal effects, weather conditions
4. **Class imbalance**: Typically more negative (no change) pixels than positive

### Mitigation Strategies

1. **Multiple temporal strategies**: Test various window sizes and comparison types
2. **Buffer size analysis**: Assess sensitivity to spatial extent
3. **Cross-validation**: Compare year-over-year vs. within-year approaches
4. **Threshold tuning**: Test range of vote and magnitude thresholds
