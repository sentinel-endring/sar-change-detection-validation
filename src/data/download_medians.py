import openeo
import os
import shutil
import glob
import time
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, box
from typing import Dict, Tuple

# ============================================================================
# CONFIGURATION
# ============================================================================

# Updated AOI for validation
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

# OpenEO connection settings
OPENEO_BACKEND = "openeo.dataspace.copernicus.eu"
BACKSCATTER_COEFFICIENT = "sigma0-ellipsoid"
ELEVATION_MODEL = "COPERNICUS_30"

# Spatial settings
TARGET_CRS = "EPSG:32632"
BUFFER_DISTANCE = 30  # meters
DETECTION_LAG_DAYS = 21  # Days to wait after construction start

# Output directories
BASE_OUTPUT_DIR = Path("./preprocessed_data")
MEDIANS_DIR = BASE_OUTPUT_DIR / "medians"

# ============================================================================
# TEMPORAL STRATEGIES (7 strategies × 5 points = 35 jobs)
# ============================================================================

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
# UTILITY FUNCTIONS
# ============================================================================

def setup_directories():
    """Create all necessary output directories"""
    for directory in [BASE_OUTPUT_DIR, MEDIANS_DIR]:
        directory.mkdir(parents=True, exist_ok=True)
    print(f"✅ Created output directories in {BASE_OUTPUT_DIR}")


def load_ground_truth(geojson_path: str) -> gpd.GeoDataFrame:
    """Load ground truth GeoJSON with construction dates"""
    gdf = gpd.read_file(geojson_path)
    
    # Parse dates (format: "06/01/2022 00:00:00")
    gdf['start_date'] = pd.to_datetime(gdf['startDato'], format='%m/%d/%Y %H:%M:%S')
    gdf['end_date'] = pd.to_datetime(gdf['sluttDato'], format='%m/%d/%Y %H:%M:%S')
    
    # Ensure CRS is WGS84
    if gdf.crs is None:
        gdf.set_crs("EPSG:4326", inplace=True)
    
    print(f"✅ Loaded {len(gdf)} ground truth points from {geojson_path}")
    print(f"   Date range: {gdf['start_date'].min()} to {gdf['end_date'].max()}")
    
    return gdf


def calculate_temporal_windows(start_date: datetime, strategy: Dict) -> Tuple[str, str, str, str]:
    """
    Calculate temporal windows based on strategy
    
    Returns:
        (period1_start, period1_end, period2_start, period2_end) as ISO date strings
    """
    window_days = strategy['window_months'] * 30
    
    if not strategy['is_yoy']:
        # Within-year comparison
        period1_start = start_date - timedelta(days=window_days)
        period1_end = start_date
        period2_start = start_date
        period2_end = start_date + timedelta(days=DETECTION_LAG_DAYS)
        
    else:  # Year-over-year
        # Previous year same season
        period1_start = (start_date - timedelta(days=365)) - timedelta(days=window_days)
        period1_end = (start_date - timedelta(days=365)) + timedelta(days=DETECTION_LAG_DAYS)
        
        # Current year
        period2_start = start_date - timedelta(days=window_days)
        period2_end = start_date + timedelta(days=DETECTION_LAG_DAYS)
    
    # Format as ISO strings
    return (
        period1_start.strftime("%Y-%m-%d"),
        period1_end.strftime("%Y-%m-%d"),
        period2_start.strftime("%Y-%m-%d"),
        period2_end.strftime("%Y-%m-%d")
    )


# ============================================================================
# OPENEO DATA DOWNLOAD (8-BAND MEDIANS)
# ============================================================================

def download_sar_medians(
    connection: openeo.Connection,
    aoi: Dict,
    period1_start: str,
    period1_end: str,
    period2_start: str,
    period2_end: str,
    strategy_id: str,
    point_id: int
) -> openeo.DataCube:
    """
    Download 8-band preprocessed SAR medians:
    - Period 1: ASC_VH, ASC_VV, DESC_VH, DESC_VV (4 bands)
    - Period 2: ASC_VH, ASC_VV, DESC_VH, DESC_VV (4 bands)
    
    Returns DataCube with 8 bands for local processing
    """
    
    print(f"  📊 Downloading SAR medians for {strategy_id}, point {point_id}")
    print(f"     Period 1: {period1_start} to {period1_end}")
    print(f"     Period 2: {period2_start} to {period2_end}")
    
    # === PERIOD 1 - ASCENDING ===
    asc_data1 = connection.load_collection(
        "SENTINEL1_GRD",
        temporal_extent=[period1_start, period1_end],
        bands=["VH", "VV"],
        spatial_extent=aoi,
        properties={"sat:orbit_state": lambda od: od == "ASCENDING"}
    )
    
    asc_db1 = asc_data1.sar_backscatter(
        coefficient=BACKSCATTER_COEFFICIENT,
        elevation_model=ELEVATION_MODEL,
        noise_removal=True
    ).apply(lambda x: 10.0 * openeo.processes.ln(x) / openeo.processes.ln(10.0))
    
    # Reduce temporal dimension FIRST (keeping both VH and VV bands together)
    asc_median1 = asc_db1.reduce_dimension("t", "median")
    # THEN rename the bands
    asc_median1 = asc_median1.rename_labels('bands', ['P1_ASC_VH', 'P1_ASC_VV'])
    
    # === PERIOD 1 - DESCENDING ===
    desc_data1 = connection.load_collection(
        "SENTINEL1_GRD",
        temporal_extent=[period1_start, period1_end],
        bands=["VH", "VV"],
        spatial_extent=aoi,
        properties={"sat:orbit_state": lambda od: od == "DESCENDING"}
    )
    
    desc_db1 = desc_data1.sar_backscatter(
        coefficient=BACKSCATTER_COEFFICIENT,
        elevation_model=ELEVATION_MODEL,
        noise_removal=True
    ).apply(lambda x: 10.0 * openeo.processes.ln(x) / openeo.processes.ln(10.0))
    
    # Reduce temporal dimension FIRST (keeping both VH and VV bands together)
    desc_median1 = desc_db1.reduce_dimension("t", "median")
    # THEN rename the bands
    desc_median1 = desc_median1.rename_labels('bands', ['P1_DESC_VH', 'P1_DESC_VV'])
    
    # === PERIOD 2 - ASCENDING ===
    asc_data2 = connection.load_collection(
        "SENTINEL1_GRD",
        temporal_extent=[period2_start, period2_end],
        bands=["VH", "VV"],
        spatial_extent=aoi,
        properties={"sat:orbit_state": lambda od: od == "ASCENDING"}
    )
    
    asc_db2 = asc_data2.sar_backscatter(
        coefficient=BACKSCATTER_COEFFICIENT,
        elevation_model=ELEVATION_MODEL,
        noise_removal=True
    ).apply(lambda x: 10.0 * openeo.processes.ln(x) / openeo.processes.ln(10.0))
    
    # Reduce temporal dimension FIRST (keeping both VH and VV bands together)
    asc_median2 = asc_db2.reduce_dimension("t", "median")
    # THEN rename the bands
    asc_median2 = asc_median2.rename_labels('bands', ['P2_ASC_VH', 'P2_ASC_VV'])
    
    # === PERIOD 2 - DESCENDING ===
    desc_data2 = connection.load_collection(
        "SENTINEL1_GRD",
        temporal_extent=[period2_start, period2_end],
        bands=["VH", "VV"],
        spatial_extent=aoi,
        properties={"sat:orbit_state": lambda od: od == "DESCENDING"}
    )
    
    desc_db2 = desc_data2.sar_backscatter(
        coefficient=BACKSCATTER_COEFFICIENT,
        elevation_model=ELEVATION_MODEL,
        noise_removal=True
    ).apply(lambda x: 10.0 * openeo.processes.ln(x) / openeo.processes.ln(10.0))
    
    # Reduce temporal dimension FIRST (keeping both VH and VV bands together)
    desc_median2 = desc_db2.reduce_dimension("t", "median")
    # THEN rename the bands
    desc_median2 = desc_median2.rename_labels('bands', ['P2_DESC_VH', 'P2_DESC_VV'])
    
    # === MERGE INTO 8-BAND DATACUBE ===
    # Merge the 2-band datacubes (not individual bands)
    merged = asc_median1.merge_cubes(desc_median1)
    merged = merged.merge_cubes(asc_median2)
    merged = merged.merge_cubes(desc_median2)
    
    return merged


def submit_and_download_medians(
    datacube: openeo.DataCube,
    job_title: str,
    output_path: Path,
    max_retries: int = 2
) -> bool:
    """Submit OpenEO batch job and download 8-band median raster"""
    
    for attempt in range(max_retries + 1):
        try:
            if attempt > 0:
                print(f"    🔄 Retry {attempt}/{max_retries}...")
                time.sleep(10)
            
            # Submit job
            job = datacube.execute_batch(
                title=job_title,
                out_format="GTiff"
            )
            
            print(f"    ⏳ Job submitted: {job.job_id}")
            
            # Wait for completion
            results = job.get_results()
            
            # Download
            temp_dir = output_path.parent / f"temp_{output_path.stem}"
            temp_dir.mkdir(exist_ok=True)
            
            results.download_files(str(temp_dir))
            
            # Find and move GeoTIFF
            tif_files = list(temp_dir.glob("*.tif"))
            if tif_files:
                final_path = output_path.parent / f"{output_path.stem}.tif"
                shutil.move(str(tif_files[0]), str(final_path))
                shutil.rmtree(temp_dir)
                print(f"    ✅ Downloaded: {final_path}")
                return True
            else:
                raise Exception("No GeoTIFF found in results")
                
        except Exception as e:
            if attempt == max_retries:
                print(f"    ❌ Failed after {max_retries + 1} attempts: {str(e)[:200]}")
                if temp_dir.exists():
                    shutil.rmtree(temp_dir)
                return False
            else:
                print(f"    ⚠️ Attempt {attempt + 1} failed: {str(e)[:100]}")
    
    return False


# ============================================================================
# MAIN WORKFLOW
# ============================================================================

def download_all_medians(ground_truth_path: str):
    """
    Download preprocessed SAR medians for all temporal strategies and points
    Total jobs: 7 strategies × 5 points = 35 jobs
    """
    
    print("=" * 80)
    print("🛰️ === DOWNLOAD PREPROCESSED SAR MEDIANS ===")
    print("=" * 80)
    
    # Setup
    setup_directories()
    
    # Load ground truth
    ground_truth = load_ground_truth(ground_truth_path)
    
    # Connect to OpenEO
    print(f"\n🔌 Connecting to OpenEO: {OPENEO_BACKEND}")
    connection = openeo.connect(OPENEO_BACKEND).authenticate_oidc()
    print("✅ Connected and authenticated")
    
    total_jobs = len(TEMPORAL_STRATEGIES) * len(ground_truth)
    print(f"\n📊 Will download {total_jobs} median rasters")
    print(f"   {len(TEMPORAL_STRATEGIES)} temporal strategies × {len(ground_truth)} points")
    print(f"   Each raster: 8 bands (P1 & P2 medians for ASC/DESC VH/VV)\n")
    
    # Track progress
    completed = 0
    failed = 0
    
    # Process each strategy × point
    for strat_idx, strategy in enumerate(TEMPORAL_STRATEGIES, 1):
        for pt_idx, point in ground_truth.iterrows():
            print(f"\n{'='*80}")
            print(f"📥 Job {completed + failed + 1}/{total_jobs}")
            print(f"   Strategy: {strategy['id']} ({strat_idx}/{len(TEMPORAL_STRATEGIES)})")
            print(f"   Point {pt_idx}: {point.get('description', f'Point_{pt_idx}')}")
            print(f"   Construction start: {point['start_date'].strftime('%Y-%m-%d')}")
            print(f"{'='*80}")
            
            # Calculate temporal windows
            p1_start, p1_end, p2_start, p2_end = calculate_temporal_windows(
                point['start_date'],
                strategy
            )
            
            # Output filename
            output_name = f"{strategy['id']}_point{pt_idx}_medians"
            output_path = MEDIANS_DIR / output_name
            
            # Check if already exists
            if (output_path.parent / f"{output_path.stem}.tif").exists():
                print(f"  ✓ Already exists, skipping...")
                completed += 1
                continue
            
            # Download medians
            try:
                datacube = download_sar_medians(
                    connection=connection,
                    aoi=VALIDATION_AOI,
                    period1_start=p1_start,
                    period1_end=p1_end,
                    period2_start=p2_start,
                    period2_end=p2_end,
                    strategy_id=strategy['id'],
                    point_id=pt_idx
                )
                
                job_title = f"Medians_{strategy['id']}_P{pt_idx}"
                success = submit_and_download_medians(datacube, job_title, output_path)
                
                if success:
                    completed += 1
                else:
                    failed += 1
                    
            except Exception as e:
                print(f"  ❌ Error: {str(e)[:200]}")
                failed += 1
    
    # Final summary
    print(f"\n{'='*80}")
    print("📊 === DOWNLOAD SUMMARY ===")
    print(f"✅ Successfully downloaded: {completed}/{total_jobs}")
    print(f"❌ Failed: {failed}/{total_jobs}")
    
    if completed > 0:
        print(f"\n📂 Median rasters saved to: {MEDIANS_DIR}")
        print(f"\n🎯 Next step: Run local processing script to test parameters")
        print(f"   python local_parameter_testing.py")
    
    print(f"\n🎉 Download phase complete!")


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python download_medians.py <ground_truth.geojson>")
        sys.exit(1)
    
    ground_truth_file = sys.argv[1]
    
    if not os.path.exists(ground_truth_file):
        print(f"❌ Error: Ground truth file not found: {ground_truth_file}")
        sys.exit(1)
    
    download_all_medians(ground_truth_file)