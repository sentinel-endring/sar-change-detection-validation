#!/usr/bin/env python3
"""
Enhanced Validation Reporting for OpenEO SAR Change Detection
Generates comprehensive visualizations and analysis for scientific reporting
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import numpy as np
from datetime import datetime

# Set professional style
sns.set_style("whitegrid")
sns.set_context("paper", font_scale=1.3)
plt.rcParams['figure.figsize'] = (14, 10)
plt.rcParams['font.family'] = 'sans-serif'

# Configuration
METRICS_PATH = "./validation_results/metrics/validation_metrics.csv"
DETECTIONS_PATH = "./validation_results/metrics/all_detections.csv"
OUTPUT_DIR = Path("./validation_results/report")
BUFFER_SIZES = [10, 15, 20, 25, 30]

# Detection strategy categories
LENIENT = {'vote': 1, 'magnitude': 2.0}  # High sensitivity, high false positives
MODERATE = {'vote': 2, 'magnitude': 2.5}  # Balanced
CONSERVATIVE = {'vote': 3, 'magnitude': 3.0}  # Low false positives, may miss some


def setup_output():
    """Create output directory"""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"📁 Output directory: {OUTPUT_DIR}")


def load_data():
    """Load validation results"""
    print("\n📊 Loading validation results...")
    metrics_df = pd.read_csv(METRICS_PATH)
    detections_df = pd.read_csv(DETECTIONS_PATH)
    print(f"   ✓ Loaded {len(metrics_df)} parameter combinations")
    print(f"   ✓ Loaded {len(detections_df)} individual detections")
    return metrics_df, detections_df


def plot_buffer_size_comparison(metrics_df):
    """Compare detection rates across buffer sizes"""
    print("\n📈 Generating buffer size comparison...")

    fig, axes = plt.subplots(2, 2, figsize=(16, 12))

    # Plot for each strategy type
    strategies = ['1m-within', '2m-yoy', '3m-yoy', '12m-yoy']

    for idx, strategy in enumerate(strategies):
        ax = axes[idx // 2, idx % 2]
        strategy_df = metrics_df[metrics_df['temporal_strategy'] == strategy]

        if len(strategy_df) == 0:
            continue

        # Extract detection rates for each buffer size
        data_by_buffer = []
        for buffer in BUFFER_SIZES:
            col = f'buffer_{buffer}m_detection_rate'
            if col in strategy_df.columns:
                data_by_buffer.append({
                    'buffer': f'{buffer}m',
                    'vote_1': strategy_df[strategy_df['vote_threshold'] == 1][col].mean() * 100,
                    'vote_2': strategy_df[strategy_df['vote_threshold'] == 2][col].mean() * 100,
                    'vote_3': strategy_df[strategy_df['vote_threshold'] == 3][col].mean() * 100,
                })

        if not data_by_buffer:
            continue

        df_plot = pd.DataFrame(data_by_buffer)
        x = np.arange(len(df_plot))
        width = 0.25

        ax.bar(x - width, df_plot['vote_1'], width, label='V1/4 (Lenient)', alpha=0.8, color='#e74c3c')
        ax.bar(x, df_plot['vote_2'], width, label='V2/4 (Moderate)', alpha=0.8, color='#f39c12')
        ax.bar(x + width, df_plot['vote_3'], width, label='V3/4 (Conservative)', alpha=0.8, color='#27ae60')

        ax.set_xlabel('Buffer Size', fontweight='bold')
        ax.set_ylabel('Detection Rate (%)', fontweight='bold')
        ax.set_title(f'Strategy: {strategy}', fontweight='bold', fontsize=14)
        ax.set_xticks(x)
        ax.set_xticklabels(df_plot['buffer'])
        ax.set_ylim(0, 110)
        ax.legend(loc='upper right', framealpha=0.9)
        ax.grid(axis='y', alpha=0.3)

    plt.suptitle('Detection Rate by Buffer Size and Vote Threshold\n' +
                 'Smaller buffers should reduce false positives for single-pixel targets',
                 fontsize=16, fontweight='bold', y=0.995)
    plt.tight_layout()

    output_path = OUTPUT_DIR / "01_buffer_size_comparison.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"   ✅ Saved: {output_path}")
    plt.close()


def plot_conservative_vs_lenient(metrics_df):
    """Compare conservative vs lenient detection strategies"""
    print("\n📊 Generating conservative vs lenient comparison...")

    # Focus on 15m buffer (good balance)
    buffer_key = 'buffer_15m_detection_rate'

    if buffer_key not in metrics_df.columns:
        print("   ⚠️ Buffer 15m data not found, skipping")
        return

    fig, axes = plt.subplots(2, 2, figsize=(16, 10))

    # 1. Detection rate comparison by strategy
    ax = axes[0, 0]
    strategies = sorted(metrics_df['temporal_strategy'].unique())

    lenient_rates = []
    conservative_rates = []

    for strategy in strategies:
        lenient = metrics_df[
            (metrics_df['temporal_strategy'] == strategy) &
            (metrics_df['vote_threshold'] == 1) &
            (metrics_df['magnitude_db'] == 2.0)
        ][buffer_key].values

        conservative = metrics_df[
            (metrics_df['temporal_strategy'] == strategy) &
            (metrics_df['vote_threshold'] == 3) &
            (metrics_df['magnitude_db'] == 3.0)
        ][buffer_key].values

        lenient_rates.append(lenient[0] * 100 if len(lenient) > 0 else 0)
        conservative_rates.append(conservative[0] * 100 if len(conservative) > 0 else 0)

    x = np.arange(len(strategies))
    width = 0.35

    bars1 = ax.bar(x - width/2, lenient_rates, width, label='Lenient (V1/4, 2.0dB)',
                   alpha=0.8, color='#e74c3c')
    bars2 = ax.bar(x + width/2, conservative_rates, width, label='Conservative (V3/4, 3.0dB)',
                   alpha=0.8, color='#27ae60')

    ax.set_xlabel('Temporal Strategy', fontweight='bold')
    ax.set_ylabel('Detection Rate (%)', fontweight='bold')
    ax.set_title('Lenient vs Conservative Settings (15m buffer)', fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(strategies, rotation=45, ha='right')
    ax.set_ylim(0, 110)
    ax.legend(loc='upper right')
    ax.grid(axis='y', alpha=0.3)

    # Add value labels
    for bars in [bars1, bars2]:
        for bar in bars:
            height = bar.get_height()
            if height > 0:
                ax.text(bar.get_x() + bar.get_width()/2., height + 2,
                       f'{height:.0f}%', ha='center', va='bottom', fontsize=9)

    # 2. Vote threshold sensitivity
    ax = axes[0, 1]
    vote_data = metrics_df.groupby('vote_threshold')[buffer_key].mean() * 100

    colors_vote = ['#e74c3c', '#f39c12', '#3498db', '#27ae60']
    bars = ax.bar(vote_data.index, vote_data.values, alpha=0.8, color=colors_vote)
    ax.set_xlabel('Vote Threshold', fontweight='bold')
    ax.set_ylabel('Average Detection Rate (%)', fontweight='bold')
    ax.set_title('Effect of Vote Threshold (15m buffer)', fontweight='bold')
    ax.set_xticks([1, 2, 3, 4])
    ax.set_xticklabels(['1/4\n(Lenient)', '2/4\n(Moderate)', '3/4\n(Conservative)', '4/4\n(Strict)'])
    ax.set_ylim(0, 110)
    ax.grid(axis='y', alpha=0.3)

    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height + 2,
               f'{height:.1f}%', ha='center', va='bottom', fontweight='bold')

    # 3. Magnitude threshold sensitivity
    ax = axes[1, 0]
    mag_data = metrics_df.groupby('magnitude_db')[buffer_key].mean() * 100

    colors_mag = ['#e74c3c', '#f39c12', '#3498db', '#27ae60']
    bars = ax.bar(mag_data.index, mag_data.values, alpha=0.8, color=colors_mag)
    ax.set_xlabel('Magnitude Threshold (dB)', fontweight='bold')
    ax.set_ylabel('Average Detection Rate (%)', fontweight='bold')
    ax.set_title('Effect of Magnitude Threshold (15m buffer)', fontweight='bold')
    ax.set_ylim(0, 110)
    ax.grid(axis='y', alpha=0.3)

    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height + 2,
               f'{height:.1f}%', ha='center', va='bottom', fontweight='bold')

    # 4. Temporal window effect
    ax = axes[1, 1]

    # Extract window sizes
    metrics_df['window_months'] = metrics_df['temporal_strategy'].str.extract(r'(\d+)m')[0].astype(float)

    # Compare lenient vs conservative
    window_comparison = []
    for window in sorted(metrics_df['window_months'].dropna().unique()):
        lenient_data = metrics_df[
            (metrics_df['window_months'] == window) &
            (metrics_df['vote_threshold'] == 1) &
            (metrics_df['magnitude_db'] == 2.0)
        ]

        conservative_data = metrics_df[
            (metrics_df['window_months'] == window) &
            (metrics_df['vote_threshold'] == 3) &
            (metrics_df['magnitude_db'] == 3.0)
        ]

        if len(lenient_data) > 0 and len(conservative_data) > 0:
            window_comparison.append({
                'window': window,
                'lenient': lenient_data[buffer_key].mean() * 100,
                'conservative': conservative_data[buffer_key].mean() * 100
            })

    if window_comparison:
        df_window = pd.DataFrame(window_comparison)
        x = np.arange(len(df_window))
        width = 0.35

        ax.bar(x - width/2, df_window['lenient'], width, label='Lenient',
               alpha=0.8, color='#e74c3c')
        ax.bar(x + width/2, df_window['conservative'], width, label='Conservative',
               alpha=0.8, color='#27ae60')

        ax.set_xlabel('Temporal Window (months)', fontweight='bold')
        ax.set_ylabel('Detection Rate (%)', fontweight='bold')
        ax.set_title('Temporal Window Effect (15m buffer)', fontweight='bold')
        ax.set_xticks(x)
        ax.set_xticklabels([f'{int(w)}m' for w in df_window['window']])
        ax.set_ylim(0, 110)
        ax.legend()
        ax.grid(axis='y', alpha=0.3)

    plt.suptitle('Parameter Sensitivity Analysis\n' +
                 'Conservative settings reduce false positives but may miss some detections',
                 fontsize=16, fontweight='bold', y=0.995)
    plt.tight_layout()

    output_path = OUTPUT_DIR / "02_conservative_vs_lenient.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"   ✅ Saved: {output_path}")
    plt.close()


def plot_per_point_analysis(detections_df):
    """Detailed per-point performance analysis"""
    print("\n🎯 Generating per-point analysis...")

    buffer_key = 'buffer_15m'
    detected_col = f'{buffer_key}_detected'
    ratio_col = f'{buffer_key}_detection_ratio'

    if detected_col not in detections_df.columns:
        print("   ⚠️ Buffer 15m data not found, skipping")
        return

    fig, axes = plt.subplots(2, 3, figsize=(18, 10))

    # Get unique points
    points = sorted(detections_df['point_id'].unique())

    for idx, point_id in enumerate(points):
        if idx >= 6:
            break

        ax = axes[idx // 3, idx % 3]
        point_df = detections_df[detections_df['point_id'] == point_id]

        # Group by parameters
        point_summary = point_df.groupby(['temporal_strategy', 'vote_threshold', 'magnitude_db'])[detected_col].mean() * 100

        # Get best combinations for this point
        best_combos = point_df.groupby(['temporal_strategy', 'vote_threshold', 'magnitude_db']).agg({
            detected_col: 'mean',
            ratio_col: 'mean'
        }).sort_values(detected_col, ascending=False).head(10)

        # Plot detection rate by temporal strategy
        strategy_performance = point_df.groupby('temporal_strategy')[detected_col].mean() * 100

        colors = plt.cm.viridis(np.linspace(0, 1, len(strategy_performance)))
        bars = ax.barh(range(len(strategy_performance)), strategy_performance.values,
                       alpha=0.8, color=colors)

        ax.set_yticks(range(len(strategy_performance)))
        ax.set_yticklabels(strategy_performance.index)
        ax.set_xlabel('Detection Rate (%)', fontweight='bold')
        ax.set_title(f'{point_df["description"].iloc[0]}\n(Point {point_id})',
                    fontweight='bold', fontsize=11)
        ax.set_xlim(0, 110)
        ax.grid(axis='x', alpha=0.3)

        # Add value labels
        for i, (bar, val) in enumerate(zip(bars, strategy_performance.values)):
            ax.text(val + 2, i, f'{val:.0f}%', va='center', fontsize=9)

    # Hide empty subplot if odd number of points
    if len(points) < 6:
        for idx in range(len(points), 6):
            fig.delaxes(axes[idx // 3, idx % 3])

    plt.suptitle('Per-Point Detection Performance (15m buffer)\n' +
                 'Shows detection success rate by temporal strategy for each validation point',
                 fontsize=16, fontweight='bold', y=0.995)
    plt.tight_layout()

    output_path = OUTPUT_DIR / "03_per_point_analysis.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"   ✅ Saved: {output_path}")
    plt.close()


def plot_strategy_heatmaps(metrics_df):
    """Heatmaps showing vote vs magnitude for each strategy"""
    print("\n🔥 Generating strategy heatmaps...")

    buffer_key = 'buffer_15m_detection_rate'

    if buffer_key not in metrics_df.columns:
        print("   ⚠️ Buffer 15m data not found, skipping")
        return

    strategies = sorted(metrics_df['temporal_strategy'].unique())
    n_strategies = len(strategies)

    # Create subplot grid
    n_cols = 3
    n_rows = (n_strategies + n_cols - 1) // n_cols

    fig, axes = plt.subplots(n_rows, n_cols, figsize=(16, n_rows * 4))
    axes = axes.flatten() if n_strategies > 1 else [axes]

    for idx, strategy in enumerate(strategies):
        ax = axes[idx]
        strategy_df = metrics_df[metrics_df['temporal_strategy'] == strategy]

        # Create pivot table
        pivot = strategy_df.pivot_table(
            values=buffer_key,
            index='vote_threshold',
            columns='magnitude_db',
            aggfunc='mean'
        ) * 100  # Convert to percentage

        # Create heatmap
        sns.heatmap(pivot, annot=True, fmt='.0f', cmap='RdYlGn',
                   vmin=0, vmax=100, ax=ax, cbar_kws={'label': 'Detection Rate (%)'},
                   linewidths=0.5, linecolor='gray')

        ax.set_title(f'{strategy}', fontweight='bold', fontsize=13)
        ax.set_xlabel('Magnitude Threshold (dB)', fontweight='bold')
        ax.set_ylabel('Vote Threshold', fontweight='bold')
        ax.set_yticklabels(['1/4', '2/4', '3/4', '4/4'], rotation=0)

    # Remove empty subplots
    for idx in range(n_strategies, len(axes)):
        fig.delaxes(axes[idx])

    plt.suptitle('Detection Rate Heatmaps by Temporal Strategy (15m buffer)\n' +
                 'Green = high detection rate, Red = low detection rate',
                 fontsize=16, fontweight='bold', y=1.00)
    plt.tight_layout()

    output_path = OUTPUT_DIR / "04_strategy_heatmaps.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"   ✅ Saved: {output_path}")
    plt.close()


def generate_summary_table(metrics_df):
    """Generate summary statistics table"""
    print("\n📋 Generating summary table...")

    buffer_key = 'buffer_15m_detection_rate'

    if buffer_key not in metrics_df.columns:
        print("   ⚠️ Buffer 15m data not found, skipping")
        return

    # Best combinations
    best_overall = metrics_df.nlargest(5, buffer_key)

    # Strategy comparison
    strategy_stats = metrics_df.groupby('temporal_strategy').agg({
        buffer_key: ['mean', 'std', 'max']
    }).round(3)

    # Create figure with tables
    fig, axes = plt.subplots(2, 1, figsize=(14, 10))

    # Table 1: Top 5 combinations
    ax = axes[0]
    ax.axis('tight')
    ax.axis('off')

    table_data = []
    for _, row in best_overall.iterrows():
        table_data.append([
            row['temporal_strategy'],
            f"{row['vote_threshold']}/4",
            f"{row['magnitude_db']:.1f}",
            f"{row[buffer_key]*100:.1f}%",
            row['total_points']
        ])

    table = ax.table(cellText=table_data,
                    colLabels=['Strategy', 'Vote', 'Magnitude (dB)', 'Detection Rate', 'Points'],
                    cellLoc='center',
                    loc='center',
                    colWidths=[0.25, 0.15, 0.2, 0.2, 0.2])

    table.auto_set_font_size(False)
    table.set_fontsize(11)
    table.scale(1, 2.5)

    # Style header
    for i in range(5):
        table[(0, i)].set_facecolor('#3498db')
        table[(0, i)].set_text_props(weight='bold', color='white')

    # Alternate row colors
    for i in range(1, len(table_data) + 1):
        for j in range(5):
            if i % 2 == 0:
                table[(i, j)].set_facecolor('#ecf0f1')

    ax.set_title('Top 5 Performing Parameter Combinations (15m buffer)',
                fontweight='bold', fontsize=14, pad=20)

    # Table 2: Strategy statistics
    ax = axes[1]
    ax.axis('tight')
    ax.axis('off')

    table_data2 = []
    for strategy, row in strategy_stats.iterrows():
        table_data2.append([
            strategy,
            f"{row[(buffer_key, 'mean')]*100:.1f}%",
            f"{row[(buffer_key, 'std')]*100:.1f}%",
            f"{row[(buffer_key, 'max')]*100:.1f}%"
        ])

    table2 = ax.table(cellText=table_data2,
                     colLabels=['Strategy', 'Mean Detection', 'Std Dev', 'Max Detection'],
                     cellLoc='center',
                     loc='center',
                     colWidths=[0.25, 0.25, 0.25, 0.25])

    table2.auto_set_font_size(False)
    table2.set_fontsize(11)
    table2.scale(1, 2.5)

    # Style header
    for i in range(4):
        table2[(0, i)].set_facecolor('#27ae60')
        table2[(0, i)].set_text_props(weight='bold', color='white')

    # Alternate row colors
    for i in range(1, len(table_data2) + 1):
        for j in range(4):
            if i % 2 == 0:
                table2[(i, j)].set_facecolor('#ecf0f1')

    ax.set_title('Detection Rate Statistics by Temporal Strategy (15m buffer)',
                fontweight='bold', fontsize=14, pad=20)

    plt.suptitle('Summary Statistics', fontsize=16, fontweight='bold', y=0.98)
    plt.tight_layout()

    output_path = OUTPUT_DIR / "05_summary_tables.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"   ✅ Saved: {output_path}")
    plt.close()


def generate_text_report(metrics_df, detections_df):
    """Generate text summary report"""
    print("\n📝 Generating text report...")

    buffer_key = 'buffer_15m_detection_rate'

    if buffer_key not in metrics_df.columns:
        print("   ⚠️ Buffer 15m data not found, skipping")
        return

    report_lines = []
    report_lines.append("=" * 80)
    report_lines.append("VALIDATION REPORT: OpenEO Sentinel-1 SAR Change Detection")
    report_lines.append("=" * 80)
    report_lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report_lines.append("")

    # Overall statistics
    report_lines.append("OVERALL STATISTICS")
    report_lines.append("-" * 80)
    report_lines.append(f"Total parameter combinations tested: {len(metrics_df)}")
    report_lines.append(f"Total validation points: {detections_df['point_id'].nunique()}")
    report_lines.append(f"Total validation runs: {len(detections_df)}")
    report_lines.append(f"Buffer sizes tested: {', '.join([f'{b}m' for b in BUFFER_SIZES])}")
    report_lines.append("")

    # Best combinations
    report_lines.append("TOP 10 PERFORMING COMBINATIONS (15m buffer)")
    report_lines.append("-" * 80)

    top10 = metrics_df.nlargest(10, buffer_key)
    for idx, (_, row) in enumerate(top10.iterrows(), 1):
        detected_col = 'buffer_15m_detected_points'
        ratio_col = 'buffer_15m_avg_detection_ratio'

        report_lines.append(
            f"{idx:2d}. {row['temporal_strategy']:12s} | "
            f"V{row['vote_threshold']}/4 | "
            f"{row['magnitude_db']:.1f}dB | "
            f"Detection: {row[buffer_key]*100:5.1f}% ({row[detected_col]}/{row['total_points']}) | "
            f"Avg ratio: {row[ratio_col]*100:5.1f}%"
        )

    report_lines.append("")

    # Strategy comparison
    report_lines.append("DETECTION RATE BY TEMPORAL STRATEGY (15m buffer)")
    report_lines.append("-" * 80)

    strategy_stats = metrics_df.groupby('temporal_strategy')[buffer_key].agg(['mean', 'std', 'min', 'max'])
    for strategy, row in strategy_stats.iterrows():
        report_lines.append(
            f"{strategy:12s}: Mean={row['mean']*100:5.1f}% ± {row['std']*100:4.1f}% | "
            f"Range=[{row['min']*100:5.1f}%, {row['max']*100:5.1f}%]"
        )

    report_lines.append("")

    # Parameter effects
    report_lines.append("PARAMETER EFFECTS (15m buffer)")
    report_lines.append("-" * 80)

    report_lines.append("Vote Threshold Effect:")
    vote_stats = metrics_df.groupby('vote_threshold')[buffer_key].mean()
    for vote, rate in vote_stats.items():
        report_lines.append(f"  {vote}/4 votes: {rate*100:5.1f}% average detection rate")

    report_lines.append("")
    report_lines.append("Magnitude Threshold Effect:")
    mag_stats = metrics_df.groupby('magnitude_db')[buffer_key].mean()
    for mag, rate in mag_stats.items():
        report_lines.append(f"  {mag:.1f} dB: {rate*100:5.1f}% average detection rate")

    report_lines.append("")

    # Per-point performance
    report_lines.append("PER-POINT PERFORMANCE (15m buffer)")
    report_lines.append("-" * 80)

    detected_col = 'buffer_15m_detected'
    for point_id in sorted(detections_df['point_id'].unique()):
        point_df = detections_df[detections_df['point_id'] == point_id]
        detection_rate = point_df[detected_col].mean() * 100
        description = point_df['description'].iloc[0]

        report_lines.append(
            f"Point {point_id} ({description}): {detection_rate:5.1f}% "
            f"({point_df[detected_col].sum()}/{len(point_df)} combinations)"
        )

    report_lines.append("")

    # Recommendations
    report_lines.append("KEY FINDINGS & RECOMMENDATIONS")
    report_lines.append("-" * 80)

    # Analyze if conservative settings work
    conservative_combos = metrics_df[
        (metrics_df['vote_threshold'] >= 3) &
        (metrics_df['magnitude_db'] >= 3.0)
    ]

    if len(conservative_combos) > 0:
        conservative_best = conservative_combos[buffer_key].max() * 100
        conservative_mean = conservative_combos[buffer_key].mean() * 100

        report_lines.append(f"Conservative settings (V≥3/4, ≥3.0dB):")
        report_lines.append(f"  - Best detection rate: {conservative_best:.1f}%")
        report_lines.append(f"  - Average detection rate: {conservative_mean:.1f}%")

        if conservative_mean < 40:
            report_lines.append("  ⚠️ Low detection rates suggest high false negative risk")
        else:
            report_lines.append("  ✓ Moderate-to-high rates suggest viable for production")

    report_lines.append("")

    # Lenient vs conservative
    lenient_mean = metrics_df[
        (metrics_df['vote_threshold'] == 1) &
        (metrics_df['magnitude_db'] == 2.0)
    ][buffer_key].mean() * 100

    report_lines.append(f"Lenient settings (V1/4, 2.0dB): {lenient_mean:.1f}% average detection")
    report_lines.append(f"Conservative settings: {conservative_mean:.1f}% average detection")
    report_lines.append(f"Trade-off: {lenient_mean - conservative_mean:.1f} percentage points")

    report_lines.append("")
    report_lines.append("CRITICAL: Visual inspection in QGIS is REQUIRED to verify that")
    report_lines.append("detected pixels are spatially concentrated at building locations,")
    report_lines.append("not randomly scattered across the landscape (false positives).")

    report_lines.append("")
    report_lines.append("=" * 80)

    # Write to file
    output_path = OUTPUT_DIR / "VALIDATION_REPORT.txt"
    with open(output_path, 'w') as f:
        f.write('\n'.join(report_lines))

    print(f"   ✅ Saved: {output_path}")

    # Also print to console
    print("\n" + "\n".join(report_lines))


def main():
    """Main execution"""
    print("=" * 80)
    print("ENHANCED VALIDATION REPORT GENERATION")
    print("=" * 80)

    setup_output()
    metrics_df, detections_df = load_data()

    # Generate all visualizations
    plot_buffer_size_comparison(metrics_df)
    plot_conservative_vs_lenient(metrics_df)
    plot_per_point_analysis(detections_df)
    plot_strategy_heatmaps(metrics_df)
    generate_summary_table(metrics_df)
    generate_text_report(metrics_df, detections_df)

    print("\n" + "=" * 80)
    print("✅ REPORT GENERATION COMPLETE!")
    print("=" * 80)
    print(f"\n📂 All outputs saved to: {OUTPUT_DIR}")
    print("\n📊 Generated files:")
    print("   01_buffer_size_comparison.png   - Detection rates across buffer sizes")
    print("   02_conservative_vs_lenient.png  - Parameter sensitivity analysis")
    print("   03_per_point_analysis.png       - Individual point performance")
    print("   04_strategy_heatmaps.png        - Vote vs magnitude heatmaps")
    print("   05_summary_tables.png           - Statistical summary tables")
    print("   VALIDATION_REPORT.txt           - Comprehensive text report")
    print("\n💡 Use these figures and report for scientific documentation")


if __name__ == "__main__":
    main()
