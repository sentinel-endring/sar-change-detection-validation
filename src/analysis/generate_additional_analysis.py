#!/usr/bin/env python3
"""
Additional Deep-Dive Analysis for Validation Report
Focuses on false positive risk, detection strength, and failure modes
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import numpy as np

# Configuration
sns.set_style("whitegrid")
sns.set_context("paper", font_scale=1.2)
plt.rcParams['font.family'] = 'sans-serif'

METRICS_PATH = "./validation_results/metrics/validation_metrics.csv"
DETECTIONS_PATH = "./validation_results/metrics/all_detections.csv"
OUTPUT_DIR = Path("./validation_results/report")


def load_data():
    """Load validation results"""
    print("\n📊 Loading data...")
    metrics_df = pd.read_csv(METRICS_PATH)
    detections_df = pd.read_csv(DETECTIONS_PATH)
    return metrics_df, detections_df


def plot_detection_strength_distribution(detections_df):
    """Analyze distribution of detection ratios - are they strong or marginal signals?"""
    print("\n📊 Analyzing detection strength distribution...")

    fig, axes = plt.subplots(2, 3, figsize=(18, 10))

    buffer_sizes = [10, 15, 20, 25, 30]

    for idx, buffer in enumerate(buffer_sizes):
        ax = axes[idx // 3, idx % 3]

        detected_col = f'buffer_{buffer}m_detected'
        ratio_col = f'buffer_{buffer}m_detection_ratio'

        if ratio_col not in detections_df.columns:
            continue

        # Separate successful vs failed detections
        successful = detections_df[detections_df[detected_col] == True][ratio_col] * 100
        failed = detections_df[detections_df[detected_col] == False][ratio_col] * 100

        # Plot histograms
        bins = np.linspace(0, 100, 21)

        ax.hist(failed, bins=bins, alpha=0.6, label='Failed (no detection)',
               color='#e74c3c', edgecolor='black', linewidth=0.5)
        ax.hist(successful, bins=bins, alpha=0.6, label='Successful (detected)',
               color='#27ae60', edgecolor='black', linewidth=0.5)

        # Add vertical lines for percentiles
        if len(successful) > 0:
            median = successful.median()
            ax.axvline(median, color='darkgreen', linestyle='--', linewidth=2,
                      label=f'Median success: {median:.1f}%')

        ax.set_xlabel('Detection Ratio (%)', fontweight='bold')
        ax.set_ylabel('Frequency', fontweight='bold')
        ax.set_title(f'Buffer: {buffer}m ({2*buffer}×{2*buffer}m)', fontweight='bold')
        ax.legend(loc='upper right', fontsize=9)
        ax.set_xlim(0, 100)
        ax.grid(axis='y', alpha=0.3)

        # Add text annotation
        if len(successful) > 0 and len(failed) > 0:
            ax.text(0.98, 0.97,
                   f'Success: {len(successful)}\nFailed: {len(failed)}\nRatio: {len(successful)/len(failed):.2f}',
                   transform=ax.transAxes, ha='right', va='top',
                   bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5),
                   fontsize=9)

    # Remove empty subplot
    if len(buffer_sizes) < 6:
        fig.delaxes(axes[1, 2])

    plt.suptitle('Detection Strength Distribution by Buffer Size\n' +
                 'Strong signals (>50% ratio) suggest real buildings, weak signals (<20%) suggest false positives',
                 fontsize=16, fontweight='bold', y=0.995)
    plt.tight_layout()

    output_path = OUTPUT_DIR / "06_detection_strength_distribution.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"   ✅ Saved: {output_path}")
    plt.close()


def plot_scatter_analysis(detections_df):
    """Scatter plot showing detection ratio vs parameters"""
    print("\n📊 Generating scatter analysis...")

    fig, axes = plt.subplots(2, 2, figsize=(16, 12))

    buffer = 15  # Focus on 15m buffer
    detected_col = f'buffer_{buffer}m_detected'
    ratio_col = f'buffer_{buffer}m_detection_ratio'

    if ratio_col not in detections_df.columns:
        print("   ⚠️ Buffer 15m data not found")
        return

    # 1. Detection ratio vs Vote threshold
    ax = axes[0, 0]
    for vote in [1, 2, 3, 4]:
        vote_data = detections_df[detections_df['vote_threshold'] == vote]
        successful = vote_data[vote_data[detected_col] == True]
        failed = vote_data[vote_data[detected_col] == False]

        ax.scatter(np.ones(len(failed)) * vote, failed[ratio_col] * 100,
                  alpha=0.3, s=30, color='#e74c3c', marker='x', label='Failed' if vote==1 else '')
        ax.scatter(np.ones(len(successful)) * vote, successful[ratio_col] * 100,
                  alpha=0.5, s=50, color='#27ae60', marker='o', label='Success' if vote==1 else '')

    ax.set_xlabel('Vote Threshold', fontweight='bold')
    ax.set_ylabel('Detection Ratio (%)', fontweight='bold')
    ax.set_title('Detection Ratio vs Vote Threshold (15m buffer)', fontweight='bold')
    ax.set_xticks([1, 2, 3, 4])
    ax.set_xticklabels(['1/4', '2/4', '3/4', '4/4'])
    ax.set_ylim(-5, 105)
    ax.legend(loc='upper right')
    ax.grid(alpha=0.3)
    ax.axhline(y=10, color='red', linestyle='--', alpha=0.5, label='Old 10% threshold')

    # 2. Detection ratio vs Magnitude threshold
    ax = axes[0, 1]
    for mag in [2.0, 2.5, 3.0, 3.5]:
        mag_data = detections_df[detections_df['magnitude_db'] == mag]
        successful = mag_data[mag_data[detected_col] == True]
        failed = mag_data[mag_data[detected_col] == False]

        ax.scatter(np.ones(len(failed)) * mag, failed[ratio_col] * 100,
                  alpha=0.3, s=30, color='#e74c3c', marker='x')
        ax.scatter(np.ones(len(successful)) * mag, successful[ratio_col] * 100,
                  alpha=0.5, s=50, color='#27ae60', marker='o')

    ax.set_xlabel('Magnitude Threshold (dB)', fontweight='bold')
    ax.set_ylabel('Detection Ratio (%)', fontweight='bold')
    ax.set_title('Detection Ratio vs Magnitude Threshold (15m buffer)', fontweight='bold')
    ax.set_ylim(-5, 105)
    ax.grid(alpha=0.3)
    ax.axhline(y=10, color='red', linestyle='--', alpha=0.5)

    # 3. Success rate by temporal strategy
    ax = axes[1, 0]
    strategies = sorted(detections_df['temporal_strategy'].unique())

    success_rates = []
    avg_ratios = []

    for strategy in strategies:
        strat_data = detections_df[detections_df['temporal_strategy'] == strategy]
        success_rate = strat_data[detected_col].mean() * 100
        avg_ratio = strat_data[strat_data[detected_col] == True][ratio_col].mean() * 100 if strat_data[detected_col].sum() > 0 else 0

        success_rates.append(success_rate)
        avg_ratios.append(avg_ratio)

    scatter = ax.scatter(success_rates, avg_ratios, s=200, alpha=0.6,
                        c=range(len(strategies)), cmap='viridis')

    # Add labels
    for i, strategy in enumerate(strategies):
        ax.annotate(strategy, (success_rates[i], avg_ratios[i]),
                   xytext=(5, 5), textcoords='offset points', fontsize=9)

    ax.set_xlabel('Success Rate (%)', fontweight='bold')
    ax.set_ylabel('Avg Detection Ratio When Successful (%)', fontweight='bold')
    ax.set_title('Strategy Performance: Success Rate vs Signal Strength', fontweight='bold')
    ax.grid(alpha=0.3)
    ax.set_xlim(-5, 105)
    ax.set_ylim(-5, 105)

    # Add diagonal reference line
    ax.plot([0, 100], [0, 100], 'r--', alpha=0.3, label='Equal')
    ax.legend()

    # 4. Detection ratio by point
    ax = axes[1, 1]
    points = sorted(detections_df['point_id'].unique())

    data_by_point = []
    for point in points:
        point_data = detections_df[detections_df['point_id'] == point]
        ratios = point_data[point_data[detected_col] == True][ratio_col] * 100
        data_by_point.append(ratios)

    bp = ax.boxplot(data_by_point, labels=[f'P{i}' for i in points],
                    patch_artist=True, showmeans=True)

    # Color boxes
    colors = ['#3498db', '#e74c3c', '#2ecc71', '#f39c12', '#9b59b6']
    for patch, color in zip(bp['boxes'], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.6)

    ax.set_xlabel('Validation Point', fontweight='bold')
    ax.set_ylabel('Detection Ratio (%) When Detected', fontweight='bold')
    ax.set_title('Detection Strength by Validation Point (15m buffer)', fontweight='bold')
    ax.grid(axis='y', alpha=0.3)
    ax.set_ylim(0, 100)

    plt.suptitle('Detailed Detection Analysis\n' +
                 'Green circles = successful detections, Red X = failed detections',
                 fontsize=16, fontweight='bold', y=0.995)
    plt.tight_layout()

    output_path = OUTPUT_DIR / "07_scatter_analysis.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"   ✅ Saved: {output_path}")
    plt.close()


def plot_parameter_tradeoff_curves(metrics_df):
    """ROC-style curves showing sensitivity-specificity trade-off"""
    print("\n📊 Generating parameter trade-off curves...")

    fig, axes = plt.subplots(2, 2, figsize=(16, 12))

    buffer = 15
    rate_col = f'buffer_{buffer}m_detection_rate'

    if rate_col not in metrics_df.columns:
        print("   ⚠️ Buffer 15m data not found")
        return

    # 1. Vote threshold effect by strategy
    ax = axes[0, 0]
    strategies = ['1m-within', '1m-yoy', '2m-yoy', '12m-yoy']

    for strategy in strategies:
        strat_df = metrics_df[metrics_df['temporal_strategy'] == strategy]
        vote_effect = strat_df.groupby('vote_threshold')[rate_col].mean() * 100

        ax.plot(vote_effect.index, vote_effect.values, marker='o',
               linewidth=2, markersize=8, label=strategy, alpha=0.8)

    ax.set_xlabel('Vote Threshold (Strictness →)', fontweight='bold')
    ax.set_ylabel('Detection Rate (%)', fontweight='bold')
    ax.set_title('Sensitivity vs Vote Threshold', fontweight='bold')
    ax.set_xticks([1, 2, 3, 4])
    ax.set_xticklabels(['1/4\n(Lenient)', '2/4', '3/4', '4/4\n(Strict)'])
    ax.set_ylim(0, 105)
    ax.legend(loc='upper right')
    ax.grid(alpha=0.3)
    ax.axhline(y=50, color='red', linestyle='--', alpha=0.3, label='50% threshold')

    # 2. Magnitude threshold effect by strategy
    ax = axes[0, 1]

    for strategy in strategies:
        strat_df = metrics_df[metrics_df['temporal_strategy'] == strategy]
        mag_effect = strat_df.groupby('magnitude_db')[rate_col].mean() * 100

        ax.plot(mag_effect.index, mag_effect.values, marker='s',
               linewidth=2, markersize=8, label=strategy, alpha=0.8)

    ax.set_xlabel('Magnitude Threshold (Strictness →)', fontweight='bold')
    ax.set_ylabel('Detection Rate (%)', fontweight='bold')
    ax.set_title('Sensitivity vs Magnitude Threshold', fontweight='bold')
    ax.set_ylim(0, 105)
    ax.legend(loc='upper right')
    ax.grid(alpha=0.3)
    ax.axhline(y=50, color='red', linestyle='--', alpha=0.3)

    # 3. Combined parameter space (2D heatmap for 1m-within)
    ax = axes[1, 0]

    strategy = '1m-within'
    strat_df = metrics_df[metrics_df['temporal_strategy'] == strategy]

    pivot = strat_df.pivot_table(
        values=rate_col,
        index='vote_threshold',
        columns='magnitude_db',
        aggfunc='mean'
    ) * 100

    sns.heatmap(pivot, annot=True, fmt='.0f', cmap='RdYlGn', vmin=0, vmax=100,
               ax=ax, cbar_kws={'label': 'Detection Rate (%)'}, linewidths=1)

    ax.set_xlabel('Magnitude Threshold (dB) →', fontweight='bold')
    ax.set_ylabel('Vote Threshold →', fontweight='bold')
    ax.set_title(f'Parameter Space: {strategy} (15m buffer)', fontweight='bold')
    ax.set_yticklabels(['1/4', '2/4', '3/4', '4/4'], rotation=0)

    # Add annotations for key regions
    ax.text(0.5, 0.5, 'LENIENT\nHigh FP risk', transform=ax.transAxes,
           ha='left', va='bottom', fontsize=11, color='darkred',
           bbox=dict(boxstyle='round', facecolor='white', alpha=0.7))

    ax.text(3.5, 3.5, 'CONSERVATIVE\nLow detection',
           ha='right', va='top', fontsize=11, color='darkblue',
           bbox=dict(boxstyle='round', facecolor='white', alpha=0.7))

    # 4. Buffer size effect on trade-off
    ax = axes[1, 1]

    buffer_sizes = [10, 15, 20, 25, 30]

    # Lenient settings
    lenient_by_buffer = []
    conservative_by_buffer = []

    for buffer in buffer_sizes:
        col = f'buffer_{buffer}m_detection_rate'
        if col in metrics_df.columns:
            lenient = metrics_df[
                (metrics_df['vote_threshold'] == 1) &
                (metrics_df['magnitude_db'] == 2.0)
            ][col].mean() * 100

            conservative = metrics_df[
                (metrics_df['vote_threshold'] == 3) &
                (metrics_df['magnitude_db'] == 3.0)
            ][col].mean() * 100

            lenient_by_buffer.append(lenient)
            conservative_by_buffer.append(conservative)

    x = np.arange(len(buffer_sizes))
    width = 0.35

    bars1 = ax.bar(x - width/2, lenient_by_buffer, width, label='Lenient (V1/4, 2.0dB)',
                   alpha=0.8, color='#e74c3c')
    bars2 = ax.bar(x + width/2, conservative_by_buffer, width, label='Conservative (V3/4, 3.0dB)',
                   alpha=0.8, color='#27ae60')

    ax.set_xlabel('Buffer Size', fontweight='bold')
    ax.set_ylabel('Detection Rate (%)', fontweight='bold')
    ax.set_title('Lenient vs Conservative: Effect of Buffer Size', fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels([f'{b}m' for b in buffer_sizes])
    ax.set_ylim(0, 105)
    ax.legend()
    ax.grid(axis='y', alpha=0.3)

    # Add gap annotation
    avg_gap = np.mean(np.array(lenient_by_buffer) - np.array(conservative_by_buffer))
    ax.text(0.5, 0.95, f'Average gap: {avg_gap:.1f} percentage points',
           transform=ax.transAxes, ha='center', va='top',
           bbox=dict(boxstyle='round', facecolor='yellow', alpha=0.7),
           fontsize=11, fontweight='bold')

    plt.suptitle('Parameter Trade-off Analysis\n' +
                 'Shows fundamental sensitivity-specificity dilemma: lenient settings detect more but risk false positives',
                 fontsize=16, fontweight='bold', y=0.995)
    plt.tight_layout()

    output_path = OUTPUT_DIR / "08_parameter_tradeoff_curves.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"   ✅ Saved: {output_path}")
    plt.close()


def plot_failure_mode_analysis(detections_df):
    """Analyze why conservative settings fail"""
    print("\n📊 Analyzing failure modes...")

    fig, axes = plt.subplots(2, 2, figsize=(16, 12))

    buffer = 15
    detected_col = f'buffer_{buffer}m_detected'
    pixels_col = f'buffer_{buffer}m_detection_pixels'
    total_pixels_col = f'buffer_{buffer}m_total_pixels'

    if detected_col not in detections_df.columns:
        print("   ⚠️ Buffer 15m data not found")
        return

    # Conservative settings
    conservative = detections_df[
        (detections_df['vote_threshold'] == 3) &
        (detections_df['magnitude_db'] == 3.0)
    ]

    # Lenient settings
    lenient = detections_df[
        (detections_df['vote_threshold'] == 1) &
        (detections_df['magnitude_db'] == 2.0)
    ]

    # 1. Detection pixel counts - conservative
    ax = axes[0, 0]

    points = sorted(conservative['point_id'].unique())
    point_labels = [conservative[conservative['point_id']==p]['description'].iloc[0].split('-')[0].strip()
                   for p in points]

    conservative_pixels = [conservative[conservative['point_id']==p][pixels_col].mean()
                          for p in points]
    lenient_pixels = [lenient[lenient['point_id']==p][pixels_col].mean()
                     for p in points]

    x = np.arange(len(points))
    width = 0.35

    bars1 = ax.bar(x - width/2, conservative_pixels, width, label='Conservative (V3/4, 3.0dB)',
                   alpha=0.8, color='#27ae60')
    bars2 = ax.bar(x + width/2, lenient_pixels, width, label='Lenient (V1/4, 2.0dB)',
                   alpha=0.8, color='#e74c3c')

    ax.set_xlabel('Validation Point', fontweight='bold')
    ax.set_ylabel('Avg Detection Pixels', fontweight='bold')
    ax.set_title('Detection Pixel Count by Point (15m buffer)', fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels([f'P{i}\n{lbl}' for i, lbl in zip(points, point_labels)], fontsize=9)
    ax.legend()
    ax.grid(axis='y', alpha=0.3)

    # Add value labels
    for bars in [bars1, bars2]:
        for bar in bars:
            height = bar.get_height()
            if height > 0:
                ax.text(bar.get_x() + bar.get_width()/2., height + 0.2,
                       f'{height:.1f}', ha='center', va='bottom', fontsize=8)

    # 2. Success rate breakdown
    ax = axes[0, 1]

    strategies = sorted(detections_df['temporal_strategy'].unique())

    conservative_success = []
    lenient_success = []

    for strategy in strategies:
        cons = conservative[conservative['temporal_strategy'] == strategy][detected_col].mean() * 100
        leni = lenient[lenient['temporal_strategy'] == strategy][detected_col].mean() * 100

        conservative_success.append(cons)
        lenient_success.append(leni)

    x = np.arange(len(strategies))
    width = 0.35

    ax.bar(x - width/2, conservative_success, width, label='Conservative',
          alpha=0.8, color='#27ae60')
    ax.bar(x + width/2, lenient_success, width, label='Lenient',
          alpha=0.8, color='#e74c3c')

    ax.set_xlabel('Temporal Strategy', fontweight='bold')
    ax.set_ylabel('Success Rate (%)', fontweight='bold')
    ax.set_title('Success Rate by Strategy: Conservative vs Lenient', fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(strategies, rotation=45, ha='right')
    ax.set_ylim(0, 105)
    ax.legend()
    ax.grid(axis='y', alpha=0.3)
    ax.axhline(y=50, color='red', linestyle='--', alpha=0.3)

    # 3. Confusion matrix style - per point
    ax = axes[1, 0]

    confusion_data = []

    for point in points:
        cons_point = conservative[conservative['point_id'] == point]
        leni_point = lenient[lenient['point_id'] == point]

        # Both detect
        both = ((cons_point[detected_col] == True) & (leni_point[detected_col] == True)).sum()
        # Only lenient detects
        only_lenient = ((cons_point[detected_col] == False) & (leni_point[detected_col] == True)).sum()
        # Only conservative detects
        only_cons = ((cons_point[detected_col] == True) & (leni_point[detected_col] == False)).sum()
        # Neither detects
        neither = ((cons_point[detected_col] == False) & (leni_point[detected_col] == False)).sum()

        total = len(cons_point)

        confusion_data.append([
            both / total * 100,
            only_lenient / total * 100,
            only_cons / total * 100,
            neither / total * 100
        ])

    confusion_df = pd.DataFrame(confusion_data,
                               columns=['Both', 'Only Lenient', 'Only Cons', 'Neither'],
                               index=[f'P{i}' for i in points])

    confusion_df.plot(kind='bar', stacked=True, ax=ax,
                     color=['#2ecc71', '#e74c3c', '#3498db', '#95a5a6'],
                     alpha=0.8)

    ax.set_xlabel('Validation Point', fontweight='bold')
    ax.set_ylabel('Percentage of Combinations (%)', fontweight='bold')
    ax.set_title('Detection Agreement: Conservative vs Lenient', fontweight='bold')
    ax.set_xticklabels([f'P{i}' for i in points], rotation=0)
    ax.set_ylim(0, 105)
    ax.legend(loc='upper right')
    ax.grid(axis='y', alpha=0.3)

    # 4. Why conservative fails - pixel analysis
    ax = axes[1, 1]

    # Get detection pixel distribution for failed conservative cases
    conservative_failed = conservative[conservative[detected_col] == False]
    lenient_failed = lenient[lenient[detected_col] == False]

    failed_cons_pixels = conservative_failed[pixels_col].value_counts().sort_index()
    failed_leni_pixels = lenient_failed[pixels_col].value_counts().sort_index()

    ax.bar(failed_cons_pixels.index - 0.2, failed_cons_pixels.values, width=0.4,
          label='Conservative failed', alpha=0.8, color='#27ae60')
    ax.bar(failed_leni_pixels.index + 0.2, failed_leni_pixels.values, width=0.4,
          label='Lenient failed', alpha=0.8, color='#e74c3c')

    ax.set_xlabel('Detection Pixels in Buffer', fontweight='bold')
    ax.set_ylabel('Frequency (Failed Cases)', fontweight='bold')
    ax.set_title('Why Detections Fail: Zero Pixels Detected', fontweight='bold')
    ax.legend()
    ax.grid(axis='y', alpha=0.3)

    # Add annotation
    ax.text(0.98, 0.97,
           f'Conservative failures: {len(conservative_failed)}\n' +
           f'Lenient failures: {len(lenient_failed)}\n' +
           f'Ratio: {len(conservative_failed)/len(lenient_failed):.1f}x more',
           transform=ax.transAxes, ha='right', va='top',
           bbox=dict(boxstyle='round', facecolor='yellow', alpha=0.7),
           fontsize=10)

    plt.suptitle('Failure Mode Analysis\n' +
                 'Conservative settings miss most detections due to strict thresholds eliminating weak but real signals',
                 fontsize=16, fontweight='bold', y=0.995)
    plt.tight_layout()

    output_path = OUTPUT_DIR / "09_failure_mode_analysis.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"   ✅ Saved: {output_path}")
    plt.close()


def generate_additional_report(metrics_df, detections_df):
    """Generate additional text analysis"""
    print("\n📝 Generating additional text analysis...")

    buffer = 15
    detected_col = f'buffer_{buffer}m_detected'
    ratio_col = f'buffer_{buffer}m_detection_ratio'

    report_lines = []
    report_lines.append("=" * 80)
    report_lines.append("ADDITIONAL DEEP-DIVE ANALYSIS")
    report_lines.append("=" * 80)
    report_lines.append("")

    # Detection strength analysis
    report_lines.append("DETECTION STRENGTH ANALYSIS (15m buffer)")
    report_lines.append("-" * 80)

    successful = detections_df[detections_df[detected_col] == True]

    if len(successful) > 0:
        ratios = successful[ratio_col] * 100

        report_lines.append(f"Successful detections: {len(successful)}")
        report_lines.append(f"  - Mean detection ratio: {ratios.mean():.1f}%")
        report_lines.append(f"  - Median detection ratio: {ratios.median():.1f}%")
        report_lines.append(f"  - Std deviation: {ratios.std():.1f}%")
        report_lines.append(f"  - Min/Max: {ratios.min():.1f}% / {ratios.max():.1f}%")
        report_lines.append("")

        # Categorize by strength
        strong = (ratios >= 50).sum()
        moderate = ((ratios >= 20) & (ratios < 50)).sum()
        weak = (ratios < 20).sum()

        report_lines.append("Detection strength categories:")
        report_lines.append(f"  - Strong (≥50%): {strong} ({strong/len(successful)*100:.1f}%)")
        report_lines.append(f"  - Moderate (20-50%): {moderate} ({moderate/len(successful)*100:.1f}%)")
        report_lines.append(f"  - Weak (<20%): {weak} ({weak/len(successful)*100:.1f}%)")
        report_lines.append("")

        if weak > strong:
            report_lines.append("⚠️ WARNING: More weak than strong detections suggests high false positive risk")

    report_lines.append("")

    # Conservative vs Lenient detailed comparison
    report_lines.append("CONSERVATIVE VS LENIENT: DETAILED COMPARISON (15m buffer)")
    report_lines.append("-" * 80)

    conservative = detections_df[
        (detections_df['vote_threshold'] == 3) &
        (detections_df['magnitude_db'] == 3.0)
    ]

    lenient = detections_df[
        (detections_df['vote_threshold'] == 1) &
        (detections_df['magnitude_db'] == 2.0)
    ]

    for point_id in sorted(detections_df['point_id'].unique()):
        point_name = detections_df[detections_df['point_id'] == point_id]['description'].iloc[0]

        cons_rate = conservative[conservative['point_id'] == point_id][detected_col].mean() * 100
        leni_rate = lenient[lenient['point_id'] == point_id][detected_col].mean() * 100

        report_lines.append(f"Point {point_id} ({point_name}):")
        report_lines.append(f"  Conservative: {cons_rate:.1f}% | Lenient: {leni_rate:.1f}% | Gap: {leni_rate - cons_rate:.1f}pp")

    report_lines.append("")

    # False positive risk assessment
    report_lines.append("FALSE POSITIVE RISK ASSESSMENT")
    report_lines.append("-" * 80)

    report_lines.append("Based on detection ratio distributions:")

    for vote in [1, 2, 3]:
        vote_data = detections_df[detections_df['vote_threshold'] == vote]
        vote_success = vote_data[vote_data[detected_col] == True]

        if len(vote_success) > 0:
            weak_detections = (vote_success[ratio_col] * 100 < 20).sum()
            weak_pct = weak_detections / len(vote_success) * 100

            report_lines.append(f"Vote {vote}/4: {weak_pct:.1f}% of successes are weak (<20% ratio)")

            if weak_pct > 50:
                report_lines.append(f"  ⚠️ High risk: Majority of detections are weak signals")
            elif weak_pct > 30:
                report_lines.append(f"  ⚠️ Moderate risk: Substantial weak signals")
            else:
                report_lines.append(f"  ✓ Lower risk: Most detections are moderate-to-strong")

    report_lines.append("")
    report_lines.append("=" * 80)

    # Write to file
    output_path = OUTPUT_DIR / "ADDITIONAL_ANALYSIS.txt"
    with open(output_path, 'w') as f:
        f.write('\n'.join(report_lines))

    print(f"   ✅ Saved: {output_path}")
    print("\n" + "\n".join(report_lines))


def main():
    """Main execution"""
    print("=" * 80)
    print("ADDITIONAL DEEP-DIVE ANALYSIS")
    print("=" * 80)

    metrics_df, detections_df = load_data()

    # Generate additional visualizations
    plot_detection_strength_distribution(detections_df)
    plot_scatter_analysis(detections_df)
    plot_parameter_tradeoff_curves(metrics_df)
    plot_failure_mode_analysis(detections_df)
    generate_additional_report(metrics_df, detections_df)

    print("\n" + "=" * 80)
    print("✅ ADDITIONAL ANALYSIS COMPLETE!")
    print("=" * 80)
    print(f"\n📂 All outputs saved to: {OUTPUT_DIR}")
    print("\n📊 New files generated:")
    print("   06_detection_strength_distribution.png - Histogram of detection ratios")
    print("   07_scatter_analysis.png               - Scatter plots and correlations")
    print("   08_parameter_tradeoff_curves.png      - ROC-style trade-off analysis")
    print("   09_failure_mode_analysis.png          - Why conservative settings fail")
    print("   ADDITIONAL_ANALYSIS.txt               - Detailed numerical analysis")


if __name__ == "__main__":
    main()
