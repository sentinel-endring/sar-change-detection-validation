import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import numpy as np

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.figsize'] = (14, 10)

def extract_window_months(strategy_str):
    """Extract window size in months from strategy string (e.g., '2m-yoy' -> 2)"""
    try:
        # Strategy format: "Xm-within" or "Xm-yoy" where X is the number of months
        return int(strategy_str.split('m-')[0])
    except:
        return None


def load_validation_results(metrics_path="./validation_results/metrics/validation_metrics.csv",
                            detections_path="./validation_results/metrics/all_detections.csv",
                            buffer_size=30):
    """Load validation results

    Args:
        metrics_path: Path to metrics CSV
        detections_path: Path to detections CSV
        buffer_size: Which buffer size to use for analysis (10, 15, 20, 25, or 30 meters)
    """
    metrics_df = pd.read_csv(metrics_path)
    detections_df = pd.read_csv(detections_path)

    # Map buffer-specific columns to generic names for easier analysis
    buffer_prefix = f'buffer_{buffer_size}m'

    # Map metrics columns
    if f'{buffer_prefix}_detection_rate' in metrics_df.columns:
        metrics_df['detection_rate'] = metrics_df[f'{buffer_prefix}_detection_rate']
        metrics_df['detected_points'] = metrics_df[f'{buffer_prefix}_detected_points']
        metrics_df['avg_detection_ratio'] = metrics_df[f'{buffer_prefix}_avg_detection_ratio']
    else:
        raise ValueError(f"Buffer size {buffer_size}m not found in metrics. Available buffers: 10, 15, 20, 25, 30")

    # Map detections columns
    if f'{buffer_prefix}_detected' in detections_df.columns:
        detections_df['detected'] = detections_df[f'{buffer_prefix}_detected']
        detections_df['detection_ratio'] = detections_df[f'{buffer_prefix}_detection_ratio']
        detections_df['detection_pixels'] = detections_df[f'{buffer_prefix}_detection_pixels']
        detections_df['total_pixels'] = detections_df[f'{buffer_prefix}_total_pixels']
    else:
        raise ValueError(f"Buffer size {buffer_size}m not found in detections. Available buffers: 10, 15, 20, 25, 30")

    # Add combo_id if not present (use combo_ids column or generate from row index)
    if 'combo_id' not in metrics_df.columns:
        if 'combo_ids' in metrics_df.columns:
            metrics_df['combo_id'] = metrics_df['combo_ids']
        else:
            metrics_df['combo_id'] = range(1, len(metrics_df) + 1)

    # Extract window_months from temporal_strategy if not present
    if 'window_months' not in metrics_df.columns:
        metrics_df['window_months'] = metrics_df['temporal_strategy'].apply(extract_window_months)

    return metrics_df, detections_df


def plot_detection_rates_by_strategy(metrics_df, output_path="./validation_results/plots"):
    """Plot detection rates grouped by temporal strategy"""
    Path(output_path).mkdir(parents=True, exist_ok=True)
    
    fig, ax = plt.subplots(figsize=(12, 6))
    
    # Group by temporal strategy
    strategy_groups = metrics_df.groupby('temporal_strategy')['detection_rate'].agg(['mean', 'std', 'count'])
    
    strategies = strategy_groups.index
    means = strategy_groups['mean'] * 100  # Convert to percentage
    stds = strategy_groups['std'] * 100
    
    x_pos = np.arange(len(strategies))
    bars = ax.bar(x_pos, means, yerr=stds, capsize=5, alpha=0.7, 
                   color=['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b'][:len(strategies)])
    
    ax.set_xlabel('Temporal Strategy', fontsize=12, fontweight='bold')
    ax.set_ylabel('Detection Rate (%)', fontsize=12, fontweight='bold')
    ax.set_title('Detection Rate by Temporal Strategy', fontsize=14, fontweight='bold')
    ax.set_xticks(x_pos)
    ax.set_xticklabels(strategies, rotation=45, ha='right')
    ax.set_ylim(0, 110)
    
    # Add value labels on bars
    for i, (mean, std) in enumerate(zip(means, stds)):
        ax.text(i, mean + std + 3, f'{mean:.1f}%', ha='center', va='bottom', fontweight='bold')
    
    plt.tight_layout()
    plt.savefig(f"{output_path}/detection_rate_by_strategy.png", dpi=300, bbox_inches='tight')
    print(f"✅ Saved: {output_path}/detection_rate_by_strategy.png")
    plt.close()


def plot_detection_rates_by_parameters(metrics_df, output_path="./validation_results/plots"):
    """Create heatmap of detection rates by vote and magnitude thresholds"""
    Path(output_path).mkdir(parents=True, exist_ok=True)
    
    fig, axes = plt.subplots(2, 3, figsize=(16, 10))
    axes = axes.flatten()
    
    strategies = metrics_df['temporal_strategy'].unique()
    
    for idx, strategy in enumerate(strategies):
        if idx >= 6:
            break
            
        df_strategy = metrics_df[metrics_df['temporal_strategy'] == strategy]
        
        # Pivot for heatmap
        pivot = df_strategy.pivot_table(
            values='detection_rate',
            index='vote_threshold',
            columns='magnitude_db',
            aggfunc='mean'
        ) * 100  # Convert to percentage
        
        # Create heatmap
        sns.heatmap(pivot, annot=True, fmt='.1f', cmap='RdYlGn', 
                   vmin=0, vmax=100, ax=axes[idx],
                   cbar_kws={'label': 'Detection Rate (%)'})
        axes[idx].set_title(f'{strategy}', fontweight='bold')
        axes[idx].set_xlabel('Magnitude Threshold (dB)', fontweight='bold')
        axes[idx].set_ylabel('Vote Threshold', fontweight='bold')
    
    # Remove empty subplots
    for idx in range(len(strategies), 6):
        fig.delaxes(axes[idx])
    
    plt.suptitle('Detection Rate Heatmaps by Temporal Strategy', 
                 fontsize=16, fontweight='bold', y=1.00)
    plt.tight_layout()
    plt.savefig(f"{output_path}/heatmaps_all_strategies.png", dpi=300, bbox_inches='tight')
    print(f"✅ Saved: {output_path}/heatmaps_all_strategies.png")
    plt.close()


def plot_parameter_comparison(metrics_df, output_path="./validation_results/plots"):
    """Compare effect of individual parameters"""
    Path(output_path).mkdir(parents=True, exist_ok=True)
    
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    
    # Vote threshold effect
    vote_effect = metrics_df.groupby('vote_threshold')['detection_rate'].agg(['mean', 'std'])
    axes[0].bar(vote_effect.index, vote_effect['mean'] * 100, 
               yerr=vote_effect['std'] * 100, capsize=5, alpha=0.7, color='steelblue')
    axes[0].set_xlabel('Vote Threshold (out of 4)', fontweight='bold')
    axes[0].set_ylabel('Detection Rate (%)', fontweight='bold')
    axes[0].set_title('Effect of Vote Threshold', fontweight='bold')
    axes[0].set_ylim(0, 110)
    for i, (vote, mean) in enumerate(zip(vote_effect.index, vote_effect['mean'] * 100)):
        axes[0].text(vote, mean + 5, f'{mean:.1f}%', ha='center', va='bottom')
    
    # Magnitude threshold effect
    mag_effect = metrics_df.groupby('magnitude_db')['detection_rate'].agg(['mean', 'std'])
    axes[1].bar(mag_effect.index, mag_effect['mean'] * 100, 
               yerr=mag_effect['std'] * 100, capsize=5, alpha=0.7, color='coral')
    axes[1].set_xlabel('Magnitude Threshold (dB)', fontweight='bold')
    axes[1].set_ylabel('Detection Rate (%)', fontweight='bold')
    axes[1].set_title('Effect of Magnitude Threshold', fontweight='bold')
    axes[1].set_ylim(0, 110)
    for i, (mag, mean) in enumerate(zip(mag_effect.index, mag_effect['mean'] * 100)):
        axes[1].text(mag, mean + 5, f'{mean:.1f}%', ha='center', va='bottom')
    
    # Window size effect (only for yoy strategies)
    yoy_df = metrics_df[metrics_df['temporal_strategy'].str.contains('yoy')]
    window_effect = yoy_df.groupby('window_months')['detection_rate'].agg(['mean', 'std'])
    axes[2].bar(window_effect.index, window_effect['mean'] * 100, 
               yerr=window_effect['std'] * 100, capsize=5, alpha=0.7, color='mediumseagreen')
    axes[2].set_xlabel('Window Size (months)', fontweight='bold')
    axes[2].set_ylabel('Detection Rate (%)', fontweight='bold')
    axes[2].set_title('Effect of Window Size (YoY only)', fontweight='bold')
    axes[2].set_ylim(0, 110)
    for i, (window, mean) in enumerate(zip(window_effect.index, window_effect['mean'] * 100)):
        axes[2].text(window, mean + 5, f'{mean:.1f}%', ha='center', va='bottom')
    
    plt.tight_layout()
    plt.savefig(f"{output_path}/parameter_effects.png", dpi=300, bbox_inches='tight')
    print(f"✅ Saved: {output_path}/parameter_effects.png")
    plt.close()


def plot_per_point_performance(detections_df, output_path="./validation_results/plots"):
    """Show detection performance for each ground truth point"""
    Path(output_path).mkdir(parents=True, exist_ok=True)
    
    # Calculate detection rate per point across all combinations
    point_performance = detections_df.groupby('point_id').agg({
        'detected': 'mean',
        'detection_ratio': 'mean',
        'description': 'first'
    }).reset_index()
    
    point_performance['detected'] *= 100  # Convert to percentage
    point_performance['detection_ratio'] *= 100
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    
    # Detection success rate per point
    bars1 = ax1.bar(range(len(point_performance)), point_performance['detected'], 
                    alpha=0.7, color='steelblue')
    ax1.set_xlabel('Ground Truth Point', fontweight='bold')
    ax1.set_ylabel('Detection Success Rate (%)', fontweight='bold')
    ax1.set_title('Detection Success Rate by Point\n(across all parameter combinations)', 
                  fontweight='bold')
    ax1.set_xticks(range(len(point_performance)))
    ax1.set_xticklabels([f"P{i}" for i in point_performance['point_id']], rotation=0)
    ax1.set_ylim(0, 110)
    ax1.axhline(y=50, color='red', linestyle='--', alpha=0.5, label='50% threshold')
    ax1.legend()
    
    # Add value labels
    for i, (pt, val) in enumerate(zip(point_performance['point_id'], point_performance['detected'])):
        ax1.text(i, val + 3, f'{val:.0f}%', ha='center', va='bottom', fontweight='bold')
    
    # Average detection ratio per point
    bars2 = ax2.bar(range(len(point_performance)), point_performance['detection_ratio'], 
                    alpha=0.7, color='coral')
    ax2.set_xlabel('Ground Truth Point', fontweight='bold')
    ax2.set_ylabel('Avg Detection Ratio (%)', fontweight='bold')
    ax2.set_title('Average Pixel Detection Ratio by Point\n(when detected)', 
                  fontweight='bold')
    ax2.set_xticks(range(len(point_performance)))
    ax2.set_xticklabels([f"P{i}" for i in point_performance['point_id']], rotation=0)
    ax2.set_ylim(0, 110)
    
    # Add value labels
    for i, (pt, val) in enumerate(zip(point_performance['point_id'], point_performance['detection_ratio'])):
        ax2.text(i, val + 3, f'{val:.0f}%', ha='center', va='bottom', fontweight='bold')
    
    plt.tight_layout()
    plt.savefig(f"{output_path}/per_point_performance.png", dpi=300, bbox_inches='tight')
    print(f"✅ Saved: {output_path}/per_point_performance.png")
    plt.close()


def plot_top_combinations(metrics_df, top_n=10, output_path="./validation_results/plots"):
    """Show top N performing parameter combinations"""
    Path(output_path).mkdir(parents=True, exist_ok=True)
    
    # Sort by detection rate
    top_combos = metrics_df.nlargest(top_n, 'detection_rate').copy()
    
    # Create combo labels
    top_combos['label'] = (
        'ID' + top_combos['combo_id'].astype(str) + ': ' +
        top_combos['temporal_strategy'] + '\n' +
        'V' + top_combos['vote_threshold'].astype(str) + '/4, ' +
        top_combos['magnitude_db'].astype(str) + 'dB'
    )
    
    fig, ax = plt.subplots(figsize=(12, 8))
    
    y_pos = np.arange(len(top_combos))
    bars = ax.barh(y_pos, top_combos['detection_rate'] * 100, alpha=0.7)
    
    # Color bars by temporal strategy
    colors = {
        '1m-within': '#1f77b4',
        '1m-yoy': '#ff7f0e',
        '2m-within': '#2ca02c',
        '2m-yoy': '#d62728',
        '3m-yoy': '#9467bd',
        '6m-yoy': '#8c564b'
    }
    for bar, strategy in zip(bars, top_combos['temporal_strategy']):
        bar.set_color(colors.get(strategy, 'gray'))
    
    ax.set_yticks(y_pos)
    ax.set_yticklabels(top_combos['label'], fontsize=9)
    ax.set_xlabel('Detection Rate (%)', fontweight='bold', fontsize=12)
    ax.set_title(f'Top {top_n} Parameter Combinations', fontweight='bold', fontsize=14)
    ax.set_xlim(0, 110)
    ax.invert_yaxis()
    
    # Add value labels
    for i, (rate, detected, total) in enumerate(zip(
        top_combos['detection_rate'] * 100,
        top_combos['detected_points'],
        top_combos['total_points']
    )):
        ax.text(rate + 2, i, f'{rate:.1f}% ({detected}/{total})', 
               va='center', fontweight='bold')
    
    # Add legend for colors
    from matplotlib.patches import Patch
    legend_elements = [Patch(facecolor=colors[strategy], label=strategy) 
                      for strategy in colors.keys() if strategy in top_combos['temporal_strategy'].values]
    ax.legend(handles=legend_elements, loc='lower right', title='Temporal Strategy')
    
    plt.tight_layout()
    plt.savefig(f"{output_path}/top_combinations.png", dpi=300, bbox_inches='tight')
    print(f"✅ Saved: {output_path}/top_combinations.png")
    plt.close()


def generate_summary_report(metrics_df, detections_df, output_path="./validation_results"):
    """Generate text summary report"""
    Path(output_path).mkdir(parents=True, exist_ok=True)
    
    report = []
    report.append("=" * 80)
    report.append("SENBYGG 4-VOTE VALIDATION SUMMARY REPORT")
    report.append("=" * 80)
    report.append("")
    
    # Overall statistics
    report.append("📊 OVERALL STATISTICS")
    report.append("-" * 80)
    report.append(f"Total parameter combinations tested: {len(metrics_df)}")
    report.append(f"Total validation points: {metrics_df['total_points'].iloc[0]}")
    report.append(f"Total validation runs: {len(detections_df)}")
    report.append("")
    
    # Best combination
    best = metrics_df.loc[metrics_df['detection_rate'].idxmax()]
    report.append("🏆 BEST PERFORMING COMBINATION")
    report.append("-" * 80)
    report.append(f"Combination ID: {best['combo_id']}")
    report.append(f"Temporal Strategy: {best['temporal_strategy']}")
    report.append(f"Vote Threshold: {best['vote_threshold']}/4")
    report.append(f"Magnitude Threshold: {best['magnitude_db']} dB")
    report.append(f"Window Size: {best['window_months']} months")
    report.append(f"Detection Rate: {best['detection_rate']*100:.1f}% ({best['detected_points']}/{best['total_points']} points)")
    report.append(f"Avg Detection Ratio: {best['avg_detection_ratio']*100:.1f}%")
    report.append("")
    
    # Top 5 combinations
    report.append("🥇 TOP 5 COMBINATIONS")
    report.append("-" * 80)
    top5 = metrics_df.nlargest(5, 'detection_rate')
    for idx, row in top5.iterrows():
        report.append(f"{row['combo_id']:2d}. {row['temporal_strategy']:12s} | "
                     f"V{row['vote_threshold']}/4 | {row['magnitude_db']}dB | "
                     f"{row['detection_rate']*100:5.1f}% | "
                     f"{row['detected_points']}/{row['total_points']} points")
    report.append("")
    
    # Strategy comparison
    report.append("📈 PERFORMANCE BY TEMPORAL STRATEGY")
    report.append("-" * 80)
    strategy_stats = metrics_df.groupby('temporal_strategy')['detection_rate'].agg(['mean', 'std', 'count'])
    for strategy, stats in strategy_stats.iterrows():
        report.append(f"{strategy:12s}: {stats['mean']*100:5.1f}% ± {stats['std']*100:4.1f}% "
                     f"(n={int(stats['count'])})")
    report.append("")
    
    # Per-point analysis
    report.append("📍 PERFORMANCE BY VALIDATION POINT")
    report.append("-" * 80)
    point_stats = detections_df.groupby('point_id').agg({
        'detected': 'mean',
        'detection_ratio': 'mean',
        'description': 'first'
    })
    for pt_id, stats in point_stats.iterrows():
        report.append(f"Point {pt_id} ({stats['description']}): "
                     f"{stats['detected']*100:5.1f}% success rate, "
                     f"{stats['detection_ratio']*100:5.1f}% avg pixel ratio")
    report.append("")
    
    # Parameter sensitivity
    report.append("🔧 PARAMETER SENSITIVITY")
    report.append("-" * 80)
    report.append("Vote Threshold Effect:")
    for vote in sorted(metrics_df['vote_threshold'].unique()):
        avg = metrics_df[metrics_df['vote_threshold'] == vote]['detection_rate'].mean()
        report.append(f"  {vote}/4 votes: {avg*100:5.1f}% avg detection rate")
    
    report.append("\nMagnitude Threshold Effect:")
    for mag in sorted(metrics_df['magnitude_db'].unique()):
        avg = metrics_df[metrics_df['magnitude_db'] == mag]['detection_rate'].mean()
        report.append(f"  {mag} dB: {avg*100:5.1f}% avg detection rate")
    report.append("")
    
    # Recommendations
    report.append("💡 RECOMMENDATIONS")
    report.append("-" * 80)
    
    avg_rate = metrics_df['detection_rate'].mean()
    if avg_rate > 0.8:
        report.append("✅ Overall performance is EXCELLENT (>80% average)")
        report.append("   → Recommend deploying with best-performing combination")
        report.append("   → Consider operational testing on larger area")
    elif avg_rate > 0.6:
        report.append("⚠️  Overall performance is GOOD (60-80% average)")
        report.append("   → Recommend further parameter tuning")
        report.append("   → Add more validation points to confirm performance")
    else:
        report.append("❌ Overall performance is POOR (<60% average)")
        report.append("   → Review temporal window strategies")
        report.append("   → Check if validation points have sufficient SAR coverage")
        report.append("   → Consider adjusting thresholds or detection criteria")
    
    report.append("")
    report.append("=" * 80)
    
    # Save report
    report_text = "\n".join(report)
    report_path = Path(output_path) / "VALIDATION_SUMMARY.txt"
    with open(report_path, 'w') as f:
        f.write(report_text)
    
    print(f"✅ Saved: {report_path}")
    print("\n" + report_text)


def main():
    """Main visualization workflow"""
    print("=" * 80)
    print("🎨 SENBYGG VALIDATION VISUALIZATION")
    print("=" * 80)

    # Load results (default buffer size: 30m)
    buffer_size = 30  # Change this to use different buffer sizes: 10, 15, 20, 25, or 30
    try:
        metrics_df, detections_df = load_validation_results(buffer_size=buffer_size)
        print(f"✅ Loaded {len(metrics_df)} combinations and {len(detections_df)} detections")
        print(f"📏 Using {buffer_size}m buffer for analysis\n")
    except FileNotFoundError as e:
        print(f"❌ Error: Could not find validation results")
        print(f"   Please run validation_script.py first")
        print(f"   {e}")
        return
    
    # Generate all plots
    print("📊 Generating visualizations...\n")
    
    plot_detection_rates_by_strategy(metrics_df)
    plot_detection_rates_by_parameters(metrics_df)
    plot_parameter_comparison(metrics_df)
    plot_per_point_performance(detections_df)
    plot_top_combinations(metrics_df, top_n=10)
    
    # Generate summary report
    print("\n📄 Generating summary report...\n")
    generate_summary_report(metrics_df, detections_df)
    
    print("\n🎉 All visualizations complete!")
    print(f"📂 Results saved to: ./validation_results/plots/")


if __name__ == "__main__":
    main()
