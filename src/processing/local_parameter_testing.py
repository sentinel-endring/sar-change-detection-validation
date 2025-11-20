'''
Portions of this code adapted from SENBYGG project Copyright (c) 2025 NORCE Norwegian Research Centre AS, Norwegian Mapping Authority (NMA), Norwegian Space Agency (NOSA), and contributors.
Licensed under the MIT License
https://gitlab.norceresearch.no/earth-observation-public/senbygg
'''
import numpy as np
import rasterio
from rasterio.mask import mask
import geopandas as gpd
import pandas as pd
from pathlib import Path
from shapely.geometry import box
import matplotlib.pyplot as plt
import seaborn as sns
from typing import List, Dict
import json

# ============================================================================
# CONFIGURATION
# ============================================================================

MEDIANS_DIR = Path("./preprocessed_data/medians")
OUTPUT_DIR = Path("./validation_results")
METRICS_DIR = OUTPUT_DIR / "metrics"
PLOTS_DIR = OUTPUT_DIR / "plots"
RASTERS_DIR = OUTPUT_DIR / "rasters"  # For generated change maps

TARGET_CRS = "EPSG:32632"

# ============================================================================
# PARAMETER COMBINATIONS TO TEST LOCALLY
# ============================================================================

VOTE_THRESHOLDS = [1, 2, 3, 4]  # 1/4, 2/4, 3/4, 4/4
MAGNITUDE_THRESHOLDS = [2.0, 2.5, 3.0, 3.5]  # dB

# Test multiple buffer sizes (meters) - important for single-pixel buildings!
BUFFER_DISTANCES = [10, 15, 20, 25, 30]  # From very tight to original

# Detection logic: ANY pixel detected inside buffer = success (no percentage threshold)
# This makes sense for ~10m buildings = ~1 pixel targets in 10m resolution SAR

# 7 strategies × 5 points × 4 votes × 4 magnitudes × 5 buffers
# But we generate change map once, then test all 5 buffer sizes on it
# = 35 files × 16 parameter combos = 560 change maps generated
# = 560 × 5 buffer tests = 2,800 validation tests (still ~1-2 minutes!)

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def setup_directories():
    """Create output directories"""
    for directory in [OUTPUT_DIR, METRICS_DIR, PLOTS_DIR, RASTERS_DIR]:
        directory.mkdir(parents=True, exist_ok=True)


def load_ground_truth(geojson_path: str) -> gpd.GeoDataFrame:
    """Load ground truth points (keep as points, buffers created on-the-fly)"""
    gdf = gpd.read_file(geojson_path)

    # Parse dates
    gdf['start_date'] = pd.to_datetime(gdf['startDato'], format='%m/%d/%Y %H:%M:%S')
    gdf['end_date'] = pd.to_datetime(gdf['sluttDato'], format='%m/%d/%Y %H:%M:%S')

    # Ensure CRS
    if gdf.crs is None:
        gdf.set_crs("EPSG:4326", inplace=True)

    # Reproject to UTM (keep as points, not buffered)
    gdf_utm = gdf.to_crs(TARGET_CRS)

    return gdf_utm


def create_square_buffer(point, buffer_distance):
    """Create square buffer around point"""
    minx = point.x - buffer_distance
    maxx = point.x + buffer_distance
    miny = point.y - buffer_distance
    maxy = point.y + buffer_distance
    return box(minx, miny, maxx, maxy)


# ============================================================================
# 4-VOTE CHANGE DETECTION (LOCAL PROCESSING)
# ============================================================================

def apply_4vote_detection(
    median_raster_path: Path,
    magnitude_threshold: float,
    vote_threshold: int
) -> np.ndarray:
    """
    Apply 4-vote change detection locally on 8-band median raster
    
    Args:
        median_raster_path: Path to 8-band GeoTIFF (P1 & P2 medians)
        magnitude_threshold: Threshold in dB for change detection
        vote_threshold: Number of votes needed (1-4)
        
    Returns:
        Binary change map as numpy array (1 = change, 0 = no change)
    """
    
    with rasterio.open(median_raster_path) as src:
        # Read all 8 bands
        # Band order: P1_ASC_VH, P1_ASC_VV, P1_DESC_VH, P1_DESC_VV,
        #             P2_ASC_VH, P2_ASC_VV, P2_DESC_VH, P2_DESC_VV
        
        p1_asc_vh = src.read(1)  # Period 1, Ascending, VH
        p1_asc_vv = src.read(2)  # Period 1, Ascending, VV
        p1_desc_vh = src.read(3)  # Period 1, Descending, VH
        p1_desc_vv = src.read(4)  # Period 1, Descending, VV
        
        p2_asc_vh = src.read(5)  # Period 2, Ascending, VH
        p2_asc_vv = src.read(6)  # Period 2, Ascending, VV
        p2_desc_vh = src.read(7)  # Period 2, Descending, VH
        p2_desc_vv = src.read(8)  # Period 2, Descending, VV
        
        profile = src.profile
    
    # Calculate absolute differences
    diff_asc_vh = np.abs(p2_asc_vh - p1_asc_vh)
    diff_asc_vv = np.abs(p2_asc_vv - p1_asc_vv)
    diff_desc_vh = np.abs(p2_desc_vh - p1_desc_vh)
    diff_desc_vv = np.abs(p2_desc_vv - p1_desc_vv)
    
    # Detect changes (binary: 1 if exceeds threshold, 0 otherwise)
    vote_asc_vh = (diff_asc_vh >= magnitude_threshold).astype(np.float32)
    vote_asc_vv = (diff_asc_vv >= magnitude_threshold).astype(np.float32)
    vote_desc_vh = (diff_desc_vh >= magnitude_threshold).astype(np.float32)
    vote_desc_vv = (diff_desc_vv >= magnitude_threshold).astype(np.float32)
    
    # Sum votes (0 to 4)
    total_votes = vote_asc_vh + vote_asc_vv + vote_desc_vh + vote_desc_vv
    
    # Apply vote threshold
    change_detected = (total_votes >= vote_threshold).astype(np.float32)
    
    return change_detected, profile


def extract_detection_at_buffer(
    change_map: np.ndarray,
    profile: Dict,
    ground_truth_row: gpd.GeoSeries,
    buffer_distances: List[int] = None
) -> Dict:
    """
    Extract detection statistics for multiple buffer sizes

    Returns dict with results for each buffer size:
    {
        'buffer_10m': {'detection_pixels': 3, 'total_pixels': 9, 'detected': True},
        'buffer_15m': {'detection_pixels': 5, 'total_pixels': 25, 'detected': True},
        ...
    }
    """

    if buffer_distances is None:
        buffer_distances = BUFFER_DISTANCES

    # Create in-memory raster
    from rasterio.io import MemoryFile

    results = {}

    with MemoryFile() as memfile:
        with memfile.open(**profile) as dataset:
            dataset.write(change_map, 1)

            # Test each buffer size
            for buffer_dist in buffer_distances:
                buffer_key = f'buffer_{buffer_dist}m'

                # Create buffer geometry
                buffer_geom = create_square_buffer(ground_truth_row.geometry, buffer_dist)
                geom = [buffer_geom.__geo_interface__]

                try:
                    out_image, out_transform = mask(dataset, geom, crop=True)
                    values = out_image[0]

                    # Remove nodata
                    valid_values = values[values != profile.get('nodata', -9999)]

                    if len(valid_values) > 0:
                        detection_pixels = np.sum(valid_values > 0)
                        total_pixels = len(valid_values)
                        detection_ratio = detection_pixels / total_pixels

                        # Simple binary logic: ANY detection = success
                        detected = detection_pixels > 0

                        results[buffer_key] = {
                            'detection_pixels': int(detection_pixels),
                            'total_pixels': int(total_pixels),
                            'detection_ratio': float(detection_ratio),
                            'detected': detected
                        }
                    else:
                        results[buffer_key] = {
                            'detection_pixels': 0,
                            'total_pixels': 0,
                            'detection_ratio': 0.0,
                            'detected': False
                        }

                except Exception as e:
                    print(f"    ⚠️ Extraction error at {buffer_dist}m: {str(e)[:50]}")
                    results[buffer_key] = {
                        'detection_pixels': 0,
                        'total_pixels': 0,
                        'detection_ratio': 0.0,
                        'detected': False
                    }

    return results


def save_change_map(change_map: np.ndarray, profile: Dict, output_path: Path):
    """Save change detection map as GeoTIFF"""
    profile_copy = profile.copy()
    profile_copy.update(count=1, dtype=rasterio.float32)
    
    with rasterio.open(output_path, 'w', **profile_copy) as dst:
        dst.write(change_map, 1)


# ============================================================================
# MAIN VALIDATION WORKFLOW
# ============================================================================

def test_all_parameters(ground_truth_path: str, save_rasters: bool = False):
    """
    Test all parameter combinations on downloaded median rasters
    
    Args:
        ground_truth_path: Path to ground truth GeoJSON
        save_rasters: If True, save all generated change maps (can be large!)
    """
    
    print("=" * 80)
    print("🧪 === LOCAL PARAMETER TESTING ===")
    print("=" * 80)
    
    # Setup
    setup_directories()
    ground_truth_utm = load_ground_truth(ground_truth_path)
    
    # Find all median rasters
    median_files = sorted(MEDIANS_DIR.glob("*_medians.tif"))
    
    if not median_files:
        print(f"❌ No median rasters found in {MEDIANS_DIR}")
        print(f"   Run download_medians.py first!")
        return
    
    print(f"\n✅ Found {len(median_files)} median rasters")
    print(f"📊 Testing {len(VOTE_THRESHOLDS)} vote × {len(MAGNITUDE_THRESHOLDS)} magnitude thresholds")
    print(f"   × {len(BUFFER_DISTANCES)} buffer sizes: {BUFFER_DISTANCES}")
    print(f"   = {len(VOTE_THRESHOLDS) * len(MAGNITUDE_THRESHOLDS)} combinations per raster")
    print(f"   = {len(median_files) * len(VOTE_THRESHOLDS) * len(MAGNITUDE_THRESHOLDS)} change maps")
    print(f"   = {len(median_files) * len(VOTE_THRESHOLDS) * len(MAGNITUDE_THRESHOLDS) * len(BUFFER_DISTANCES)} validation tests\n")
    
    # Create mapping of parameter combinations to combo_ids (FIXED)
    # This ensures the same parameters get the same combo_id across all files/points
    param_combinations = []
    for strategy_file in median_files:
        strategy_id = strategy_file.stem.split('_')[0]
        for vote_thresh in VOTE_THRESHOLDS:
            for mag_thresh in MAGNITUDE_THRESHOLDS:
                param_key = (strategy_id, vote_thresh, mag_thresh)
                if param_key not in param_combinations:
                    param_combinations.append(param_key)
    
    # Create combo_id mapping (unique combo_id for each unique parameter combination)
    combo_id_map = {params: idx + 1 for idx, params in enumerate(sorted(set(param_combinations)))}
    
    print(f"\n📋 Created {len(combo_id_map)} unique parameter combinations")
    print(f"   (Same parameters = same combo_id across all points/strategies)\n")
    
    # Storage for results
    all_detections = []
    
    # Process each median raster
    for file_idx, median_file in enumerate(median_files, 1):
        # Parse filename: {strategy}_point{pt_idx}_medians.tif
        parts = median_file.stem.split('_')
        strategy_id = parts[0]  # e.g., "2m-yoy"
        point_id = int(parts[1].replace('point', ''))
        
        print(f"\n{'='*80}")
        print(f"📁 File {file_idx}/{len(median_files)}: {median_file.name}")
        print(f"   Strategy: {strategy_id}, Point: {point_id}")
        print(f"{'='*80}")
        
        # Get ground truth for this point
        gt_row = ground_truth_utm.iloc[point_id]
        
        # Test all parameter combinations on this raster
        for vote_thresh in VOTE_THRESHOLDS:
            for mag_thresh in MAGNITUDE_THRESHOLDS:
                # Get consistent combo_id based on parameters (FIXED)
                param_key = (strategy_id, vote_thresh, mag_thresh)
                combo_id = combo_id_map[param_key]
                
                print(f"\r  Testing combo {combo_id}: V{vote_thresh}/4, {mag_thresh}dB", end='', flush=True)
                
                # Apply detection
                change_map, profile = apply_4vote_detection(
                    median_file,
                    mag_thresh,
                    vote_thresh
                )
                
                # Extract statistics for all buffer sizes
                buffer_stats = extract_detection_at_buffer(change_map, profile, gt_row)

                # Flatten buffer statistics into columns
                result = {
                    'combo_id': combo_id,
                    'temporal_strategy': strategy_id,
                    'vote_threshold': vote_thresh,
                    'magnitude_db': mag_thresh,
                    'point_id': point_id,
                    'description': gt_row.get('description', f'Point_{point_id}'),
                    'start_date': gt_row['start_date'],
                    'end_date': gt_row['end_date'],
                }

                # Add columns for each buffer size
                for buffer_key, stats in buffer_stats.items():
                    result[f'{buffer_key}_detected'] = stats['detected']
                    result[f'{buffer_key}_detection_pixels'] = stats['detection_pixels']
                    result[f'{buffer_key}_total_pixels'] = stats['total_pixels']
                    result[f'{buffer_key}_detection_ratio'] = stats['detection_ratio']

                all_detections.append(result)
                
                # Optionally save raster
                if save_rasters:
                    output_name = f"combo{combo_id:03d}_{strategy_id}_point{point_id}_v{vote_thresh}_m{mag_thresh}.tif"
                    save_change_map(change_map, profile, RASTERS_DIR / output_name)
        
        print()  # Newline after testing all combos for this file
    
    total_tests = len(all_detections)
    print(f"\n✅ Completed {total_tests} parameter tests!")
    print(f"   {len(combo_id_map)} unique parameter combinations × {len(ground_truth_utm)} points")
    
    # Save results
    print(f"\n💾 Saving results...")
    detections_df = pd.DataFrame(all_detections)
    detections_path = METRICS_DIR / "all_detections.csv"
    detections_df.to_csv(detections_path, index=False)
    print(f"✅ Saved detailed detections to {detections_path}")
    
    # Calculate summary metrics for each buffer size
    # Group by PARAMETER COMBINATION (strategy, vote, magnitude) across ALL points
    summary_metrics = []

    # Group by the actual parameters, not combo_id
    param_groups = detections_df.groupby(['temporal_strategy', 'vote_threshold', 'magnitude_db'])

    for (strategy, vote, magnitude), combo_df in param_groups:
        metric_entry = {
            'temporal_strategy': strategy,
            'vote_threshold': vote,
            'magnitude_db': magnitude,
            'total_points': len(combo_df),
            'combo_ids': ','.join(map(str, sorted(combo_df['combo_id'].unique())))  # For reference
        }

        # Calculate metrics for each buffer size
        for buffer_dist in BUFFER_DISTANCES:
            buffer_key = f'buffer_{buffer_dist}m'
            detected_col = f'{buffer_key}_detected'
            ratio_col = f'{buffer_key}_detection_ratio'

            if detected_col in combo_df.columns:
                detected_points = combo_df[detected_col].sum()
                detection_rate = detected_points / len(combo_df)

                # Average detection ratio for detected points
                detected_rows = combo_df[combo_df[detected_col]]
                avg_ratio = detected_rows[ratio_col].mean() if len(detected_rows) > 0 else 0

                metric_entry[f'{buffer_key}_detected_points'] = int(detected_points)
                metric_entry[f'{buffer_key}_detection_rate'] = detection_rate
                metric_entry[f'{buffer_key}_avg_detection_ratio'] = avg_ratio

        summary_metrics.append(metric_entry)

    metrics_df = pd.DataFrame(summary_metrics)
    metrics_path = METRICS_DIR / "validation_metrics.csv"
    metrics_df.to_csv(metrics_path, index=False)
    print(f"✅ Saved summary metrics to {metrics_path}")
    
    # Print top performers for each buffer size
    print(f"\n{'='*80}")
    print("🏆 TOP 10 PERFORMING COMBINATIONS BY BUFFER SIZE")
    print(f"{'='*80}")

    for buffer_dist in BUFFER_DISTANCES:
        buffer_key = f'buffer_{buffer_dist}m'
        detection_rate_col = f'{buffer_key}_detection_rate'

        if detection_rate_col in metrics_df.columns:
            print(f"\n--- BUFFER SIZE: {buffer_dist}m ({2*buffer_dist}×{2*buffer_dist}m area) ---")

            top10 = metrics_df.nlargest(10, detection_rate_col)
            detected_points_col = f'{buffer_key}_detected_points'
            display_cols = ['temporal_strategy', 'vote_threshold', 'magnitude_db',
                           detected_points_col, detection_rate_col]

            # Format for display
            display_df = top10[display_cols].copy()
            display_df[detection_rate_col] = display_df[detection_rate_col].apply(lambda x: f"{x*100:.1f}%")
            print(display_df.to_string(index=False))

            # Best combination for this buffer size
            best_idx = metrics_df[detection_rate_col].idxmax()
            best = metrics_df.loc[best_idx]

            avg_ratio_col = f'{buffer_key}_avg_detection_ratio'

            print(f"\n   🥇 Best: {best['temporal_strategy']} | "
                  f"V{best['vote_threshold']}/4 | {best['magnitude_db']}dB")
            print(f"      → Detection rate: {best[detection_rate_col]*100:.1f}% "
                  f"({best[detected_points_col]}/{best['total_points']} points)")
            print(f"      → Avg detection ratio: {best[avg_ratio_col]*100:.1f}%")

    print(f"\n{'='*80}")
    print(f"🎉 Parameter testing complete!")
    print(f"📂 Results saved to: {OUTPUT_DIR}")
    print(f"\n💡 Compare buffer sizes to see which provides best discrimination")
    print(f"💡 Smaller buffers (10-15m) should reduce false positives for single-pixel buildings")
    print(f"💡 Next: Inspect rasters in QGIS to verify spatial accuracy")


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    import sys
    import argparse
    
    parser = argparse.ArgumentParser(description='Test all parameter combinations locally')
    parser.add_argument('ground_truth', help='Path to ground truth GeoJSON')
    parser.add_argument('--save-rasters', action='store_true', 
                       help='Save all generated change maps (warning: ~560 files!)')
    
    args = parser.parse_args()
    
    if not Path(args.ground_truth).exists():
        print(f"❌ Error: Ground truth file not found: {args.ground_truth}")
        sys.exit(1)
    
    test_all_parameters(args.ground_truth, save_rasters=args.save_rasters)
