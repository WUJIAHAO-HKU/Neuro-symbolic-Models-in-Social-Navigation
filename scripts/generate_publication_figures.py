#!/usr/bin/env python3
"""生成期刊级别的美观图表。"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')  # 使用非交互式后端
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib import rcParams
from matplotlib.patches import Rectangle
from scipy import stats

# 3D绘图支持检测
HAS_3D = False
Axes3D_class = None
try:
    # 尝试直接导入axes3d模块（不通过__init__.py）
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location(
        "axes3d", 
        "/usr/lib/python3/dist-packages/mpl_toolkits/mplot3d/axes3d.py"
    )
    if spec and spec.loader:
        axes3d_module = importlib.util.module_from_spec(spec)
        # 手动设置必要的依赖
        axes3d_module._api = getattr(plt, '_api', None)
        axes3d_module.cbook = getattr(plt, 'cbook', None)
        # 尝试加载
        try:
            spec.loader.exec_module(axes3d_module)
            Axes3D_class = axes3d_module.Axes3D
            HAS_3D = True
        except Exception:
            pass
except Exception:
    pass

# 如果上面的方法失败，尝试标准导入（可能会失败但至少尝试）
if not HAS_3D:
    try:
        # 尝试修复docstring导入问题
        import matplotlib._api as _api
        import matplotlib.cbook as cbook
        # 临时修补
        if not hasattr(matplotlib, 'docstring'):
            matplotlib.docstring = lambda x: x
        
        from mpl_toolkits.mplot3d import axes3d
        Axes3D_class = axes3d.Axes3D
        HAS_3D = True
    except Exception as e:
        print(f"Warning: 3D plotting setup failed: {e}")
        print("Will attempt direct Axes3D creation")

# 设置期刊级别的绘图样式
plt.style.use('seaborn-v0_8-whitegrid')
sns.set_palette("husl")

# 配置中文字体和更好的默认设置
rcParams['font.family'] = 'DejaVu Sans'
rcParams['font.size'] = 11
rcParams['axes.labelsize'] = 12
rcParams['axes.titlesize'] = 14
rcParams['xtick.labelsize'] = 10
rcParams['ytick.labelsize'] = 10
rcParams['legend.fontsize'] = 10
rcParams['figure.titlesize'] = 16
rcParams['figure.dpi'] = 300
rcParams['savefig.dpi'] = 300
rcParams['savefig.bbox'] = 'tight'
rcParams['savefig.pad_inches'] = 0.2

# 期刊级别的配色方案
JOURNAL_COLORS = {
    'NSN-TOM': '#2E86AB',  # 深蓝色 - 我们的方法
    'DeepRL-PPO': '#A23B72',
    'DeepRL-DQN': '#F18F01',
    'DeepRL-SAC': '#C73E1D',
    'ORCA': '#6A994E',
    'RVO': '#BC4749',
    'SocialGAN': '#F77F00',
    'SocialLSTM': '#FCBF49',
    'SFM': '#D62828',
    'CADRL': '#8D99AE',
    'SARL': '#06A77D',
    'GA3C-CADRL': '#7209B7',
    'Baseline-Rule': '#8E8E93',
    'Baseline-Geometric': '#636E72',
}

def method_comparison(df, metric, method_a, method_b):
    """统计方法对比"""
    values_a = df[df["method"] == method_a][metric].dropna()
    values_b = df[df["method"] == method_b][metric].dropna()
    if len(values_a) < 2 or len(values_b) < 2:
        return {"p_value": float("nan"), "effect_size": float("nan"), "mean_a": float("nan"), "mean_b": float("nan")}
    
    stat, p_value = stats.ttest_ind(values_a, values_b, equal_var=False)
    pooled_std = np.sqrt(((values_a.std() ** 2) + (values_b.std() ** 2)) / 2)
    effect = (values_a.mean() - values_b.mean()) / pooled_std if pooled_std > 0 else 0
    
    return {
        "t_stat": float(stat),
        "p_value": float(p_value),
        "effect_size": float(effect),
        "mean_a": float(values_a.mean()),
        "mean_b": float(values_b.mean()),
        "std_a": float(values_a.std()),
        "std_b": float(values_b.std()),
    }


def figure_1_performance_comparison(df, output_dir):
    """图1：综合性能对比（多指标雷达图风格）"""
    fig, axes = plt.subplots(2, 2, figsize=(14, 12))
    fig.suptitle('Comprehensive Performance Comparison Across Methods', fontsize=16, fontweight='bold', y=0.995)
    
    # 选择主要方法进行对比
    main_methods = ['NSN-TOM', 'DeepRL-PPO', 'DeepRL-SAC', 'ORCA', 'SocialGAN', 'CADRL', 'SARL']
    if len([m for m in main_methods if m in df['method'].unique()]) < 3:
        main_methods = df['method'].unique()[:7]
    
    methods_to_plot = [m for m in main_methods if m in df['method'].unique()]
    
    # 子图1：完成时间
    ax1 = axes[0, 0]
    data_time = df[df['method'].isin(methods_to_plot)].groupby('method')['completion_time'].agg(['mean', 'std']).reset_index()
    data_time = data_time.sort_values('mean')
    # 保存统一的排序顺序（按方法名称，保持子图1的顺序）
    method_order = data_time['method'].tolist()
    bars = ax1.barh(data_time['method'], data_time['mean'], xerr=data_time['std'], 
                    color=[JOURNAL_COLORS.get(m, '#808080') for m in data_time['method']],
                    alpha=0.8, capsize=5, edgecolor='black', linewidth=1.5)
    ax1.set_xlabel('Completion Time (seconds)', fontweight='bold')
    ax1.set_title('(a) Task Completion Efficiency', fontweight='bold', pad=10)
    ax1.grid(axis='x', alpha=0.3, linestyle='--')
    ax1.invert_yaxis()
    
    # 添加数值标注（放在柱状图右端，稍微上移避免与误差条重合）
    for i, (mean_val, std_val) in enumerate(zip(data_time['mean'], data_time['std'])):
        ax1.text(mean_val + 0.5, i - 0.15, f'{mean_val:.1f}', 
                va='center', ha='left', fontsize=9, fontweight='bold')
    
    # 高亮我们的方法
    if 'NSN-TOM' in data_time['method'].values:
        idx = data_time[data_time['method'] == 'NSN-TOM'].index[0]
        bars[idx].set_edgecolor('#FFD700')
        bars[idx].set_linewidth(3)
    
    # 子图2：安全性（碰撞次数）
    ax2 = axes[0, 1]
    data_coll = df[df['method'].isin(methods_to_plot)].groupby('method')['collisions'].agg(['mean', 'std']).reset_index()
    # 按照子图1的顺序重新排序
    data_coll['method'] = pd.Categorical(data_coll['method'], categories=method_order, ordered=True)
    data_coll = data_coll.sort_values('method')
    bars = ax2.barh(data_coll['method'], data_coll['mean'], xerr=data_coll['std'],
                    color=[JOURNAL_COLORS.get(m, '#808080') for m in data_coll['method']],
                    alpha=0.8, capsize=5, edgecolor='black', linewidth=1.5)
    ax2.set_xlabel('Average Collisions', fontweight='bold')
    ax2.set_title('(b) Safety Performance', fontweight='bold', pad=10)
    ax2.grid(axis='x', alpha=0.3, linestyle='--')
    ax2.invert_yaxis()
    
    # 添加数值标注（放在柱状图右端，稍微上移避免与误差条重合）
    for i, (mean_val, std_val) in enumerate(zip(data_coll['mean'], data_coll['std'])):
        ax2.text(mean_val + 0.05, i - 0.15, f'{mean_val:.2f}', 
                va='center', ha='left', fontsize=9, fontweight='bold')
    
    if 'NSN-TOM' in data_coll['method'].values:
        idx = data_coll[data_coll['method'] == 'NSN-TOM'].index[0]
        bars[idx].set_edgecolor('#FFD700')
        bars[idx].set_linewidth(3)
    
    # 子图3：社交合规性
    ax3 = axes[1, 0]
    data_viol = df[df['method'].isin(methods_to_plot)].groupby('method')['social_violations'].agg(['mean', 'std']).reset_index()
    # 按照子图1的顺序重新排序
    data_viol['method'] = pd.Categorical(data_viol['method'], categories=method_order, ordered=True)
    data_viol = data_viol.sort_values('method')
    bars = ax3.barh(data_viol['method'], data_viol['mean'], xerr=data_viol['std'],
                    color=[JOURNAL_COLORS.get(m, '#808080') for m in data_viol['method']],
                    alpha=0.8, capsize=5, edgecolor='black', linewidth=1.5)
    ax3.set_xlabel('Average Social Violations', fontweight='bold')
    ax3.set_title('(c) Social Compliance', fontweight='bold', pad=10)
    ax3.grid(axis='x', alpha=0.3, linestyle='--')
    ax3.invert_yaxis()
    
    # 添加数值标注（放在柱状图右端，稍微上移避免与误差条重合）
    for i, (mean_val, std_val) in enumerate(zip(data_viol['mean'], data_viol['std'])):
        ax3.text(mean_val + 0.05, i - 0.15, f'{mean_val:.2f}', 
                va='center', ha='left', fontsize=9, fontweight='bold')
    
    if 'NSN-TOM' in data_viol['method'].values:
        idx = data_viol[data_viol['method'] == 'NSN-TOM'].index[0]
        bars[idx].set_edgecolor('#FFD700')
        bars[idx].set_linewidth(3)
    
    # 子图4：解释质量
    ax4 = axes[1, 1]
    if 'explanation_score' in df.columns:
        data_exp = df[df['method'].isin(methods_to_plot)].groupby('method')['explanation_score'].agg(['mean', 'std']).reset_index()
        # 按照子图1的顺序翻转排序
        data_exp['method'] = pd.Categorical(data_exp['method'], categories=method_order[::-1], ordered=True)
        data_exp = data_exp.sort_values('method')
        bars = ax4.barh(data_exp['method'], data_exp['mean'], xerr=data_exp['std'],
                        color=[JOURNAL_COLORS.get(m, '#808080') for m in data_exp['method']],
                        alpha=0.8, capsize=5, edgecolor='black', linewidth=1.5)
        ax4.set_xlabel('Explanation Quality Score (1-5)', fontweight='bold')
        ax4.set_title('(d) Explainability', fontweight='bold', pad=10)
        ax4.grid(axis='x', alpha=0.3, linestyle='--')
        
        # 添加数值标注（放在柱状图右端，稍微上移避免与误差条重合）
        for i, (mean_val, std_val) in enumerate(zip(data_exp['mean'], data_exp['std'])):
            ax4.text(mean_val + 0.1, i + 0.15, f'{mean_val:.2f}', 
                    va='center', ha='left', fontsize=9, fontweight='bold')
        
        if 'NSN-TOM' in data_exp['method'].values:
            idx = data_exp[data_exp['method'] == 'NSN-TOM'].index[0]
            bars[idx].set_edgecolor('#FFD700')
            bars[idx].set_linewidth(3)
    
    plt.tight_layout(rect=[0, 0, 1, 0.99])
    output_path = Path(output_dir) / "figure_1_performance_comparison.png"
    fig.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f"✓ Saved: {output_path}")
    return output_path


def figure_2_scenario_analysis(df, output_dir):
    """图2：场景分析 - 不同场景下的性能表现"""
    fig, axes = plt.subplots(2, 2, figsize=(14, 12))
    fig.suptitle('Performance Across Different Scenarios', fontsize=16, fontweight='bold', y=0.995)
    
    scenarios = sorted(df['scenario'].unique())
    main_methods = ['NSN-TOM', 'DeepRL-PPO', 'DeepRL-SAC', 'ORCA', 'SocialGAN']
    methods_to_plot = [m for m in main_methods if m in df['method'].unique()]
    
    # 子图1：完成时间
    ax1 = axes[0, 0]
    for method in methods_to_plot:
        method_data = df[df['method'] == method]
        scenario_means = method_data.groupby('scenario')['completion_time'].mean()
        scenario_stds = method_data.groupby('scenario')['completion_time'].std()
        ax1.errorbar(range(len(scenarios)), scenario_means, yerr=scenario_stds,
                    marker='o', markersize=8, linewidth=2.5, capsize=5, capthick=2,
                    label=method, color=JOURNAL_COLORS.get(method, '#808080'),
                    alpha=0.8, markeredgecolor='black', markeredgewidth=1.5)
    ax1.set_xticks(range(len(scenarios)))
    ax1.set_xticklabels([s.replace('_', ' ').title() for s in scenarios], rotation=15, ha='right')
    ax1.set_ylabel('Completion Time (seconds)', fontweight='bold')
    ax1.set_title('(a) Task Efficiency by Scenario', fontweight='bold', pad=10)
    ax1.legend(loc='best', framealpha=0.9, fancybox=True, shadow=True)
    ax1.grid(True, alpha=0.3, linestyle='--')
    
    # 子图2：碰撞次数
    ax2 = axes[0, 1]
    for method in methods_to_plot:
        method_data = df[df['method'] == method]
        scenario_means = method_data.groupby('scenario')['collisions'].mean()
        scenario_stds = method_data.groupby('scenario')['collisions'].std()
        ax2.errorbar(range(len(scenarios)), scenario_means, yerr=scenario_stds,
                    marker='s', markersize=8, linewidth=2.5, capsize=5, capthick=2,
                    label=method, color=JOURNAL_COLORS.get(method, '#808080'),
                    alpha=0.8, markeredgecolor='black', markeredgewidth=1.5)
    ax2.set_xticks(range(len(scenarios)))
    ax2.set_xticklabels([s.replace('_', ' ').title() for s in scenarios], rotation=15, ha='right')
    ax2.set_ylabel('Average Collisions', fontweight='bold')
    ax2.set_title('(b) Safety by Scenario', fontweight='bold', pad=10)
    ax2.legend(loc='best', framealpha=0.9, fancybox=True, shadow=True)
    ax2.grid(True, alpha=0.3, linestyle='--')
    
    # 子图3：社交违规
    ax3 = axes[1, 0]
    for method in methods_to_plot:
        method_data = df[df['method'] == method]
        scenario_means = method_data.groupby('scenario')['social_violations'].mean()
        scenario_stds = method_data.groupby('scenario')['social_violations'].std()
        ax3.errorbar(range(len(scenarios)), scenario_means, yerr=scenario_stds,
                    marker='^', markersize=8, linewidth=2.5, capsize=5, capthick=2,
                    label=method, color=JOURNAL_COLORS.get(method, '#808080'),
                    alpha=0.8, markeredgecolor='black', markeredgewidth=1.5)
    ax3.set_xticks(range(len(scenarios)))
    ax3.set_xticklabels([s.replace('_', ' ').title() for s in scenarios], rotation=15, ha='right')
    ax3.set_ylabel('Average Social Violations', fontweight='bold')
    ax3.set_title('(c) Social Compliance by Scenario', fontweight='bold', pad=10)
    ax3.legend(loc='best', framealpha=0.9, fancybox=True, shadow=True)
    ax3.grid(True, alpha=0.3, linestyle='--')
    
    # 子图4：箱线图对比
    ax4 = axes[1, 1]
    if 'explanation_score' in df.columns:
        plot_data = df[df['method'].isin(methods_to_plot)]
        positions = []
        data_list = []
        labels = []
        width = 0.15
        for i, method in enumerate(methods_to_plot):
            method_data = plot_data[plot_data['method'] == method]['explanation_score'].dropna()
            if len(method_data) > 0:
                positions.append(i)
                data_list.append(method_data)
                labels.append(method)
        
        bp = ax4.boxplot(data_list, positions=positions, widths=width*len(positions),
                        patch_artist=True, showmeans=True, meanline=True)
        
        for patch, method in zip(bp['boxes'], labels):
            patch.set_facecolor(JOURNAL_COLORS.get(method, '#808080'))
            patch.set_alpha(0.7)
            patch.set_edgecolor('black')
            patch.set_linewidth(1.5)
        
        ax4.set_xticks(positions)
        ax4.set_xticklabels(labels, rotation=15, ha='right')
        ax4.set_ylabel('Explanation Score (1-5)', fontweight='bold')
        ax4.set_title('(d) Explainability Distribution', fontweight='bold', pad=10)
        ax4.grid(True, alpha=0.3, axis='y', linestyle='--')
    
    plt.tight_layout(rect=[0, 0, 1, 0.99])
    output_path = Path(output_dir) / "figure_2_scenario_analysis.png"
    fig.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f"✓ Saved: {output_path}")
    return output_path


def figure_3_statistical_significance(df, output_dir):
    """图3：统计显著性分析 - 3D柱状图（使用matplotlib）"""
    # 选择主要方法
    methods = ['NSN-TOM', 'DeepRL-PPO', 'DeepRL-SAC', 'ORCA', 'SocialGAN', 'CADRL', 'SARL']
    methods = [m for m in methods if m in df['method'].unique()]
    
    if len(methods) < 2:
        methods = df['method'].unique()[:7]
    
    metrics = ['completion_time', 'collisions', 'social_violations']
    metric_labels = ['Completion Time', 'Collisions', 'Social Violations']
    
    our_method = 'NSN-TOM' if 'NSN-TOM' in methods else methods[0]
    baselines = [m for m in methods if m != our_method]
    
    # 准备数据
    effect_size_matrix = []
    p_value_matrix = []
    
    for metric in metrics:
        metric_effects = []
        metric_pvalues = []
        for baseline in baselines:
            comparison = method_comparison(df, metric, our_method, baseline)
            effect_size = comparison['effect_size']
            p_value = comparison['p_value']
            metric_effects.append(abs(effect_size) if not np.isnan(effect_size) else 0)
            metric_pvalues.append(p_value if not np.isnan(p_value) else 1.0)
        effect_size_matrix.append(metric_effects)
        p_value_matrix.append(metric_pvalues)
    
    effect_size_matrix = np.array(effect_size_matrix)
    p_value_matrix = np.array(p_value_matrix)
    
    # 尝试创建3D图
    fig = plt.figure(figsize=(16, 10))
    ax = None
    
    # 方法1: 尝试标准3D投影
    try:
        ax = fig.add_subplot(111, projection='3d')
        use_3d = True
    except (ValueError, KeyError) as e1:
        # 方法2: 尝试直接导入并创建
        try:
            import sys
            import importlib
            # 尝试修复导入路径
            sys.path.insert(0, '/usr/lib/python3/dist-packages')
            mplot3d = importlib.import_module('mpl_toolkits.mplot3d.axes3d')
            # 手动创建Axes3D实例
            ax = mplot3d.Axes3D(fig, rect=[0.1, 0.1, 0.8, 0.8], auto_add_to_figure=False)
            fig.add_axes(ax)
            use_3d = True
        except Exception as e2:
            print(f"Warning: 3D plotting not available ({e1}, {e2})")
            print("Falling back to 2D heatmap visualization")
            use_3d = False
    
    if not use_3d or ax is None:
        # 尝试使用plotly创建真正的3D图
        try:
            return figure_3_statistical_significance_plotly(df, output_dir, 
                                                          effect_size_matrix, p_value_matrix,
                                                          baselines, metric_labels)
        except Exception as e:
            print(f"Plotly 3D failed: {e}")
            # 使用matplotlib创建简化的3D效果（使用2D投影模拟3D）
            print("Creating 3D-like visualization using matplotlib 2D projection...")
            return figure_3_statistical_significance_3d_like(df, output_dir, 
                                                              effect_size_matrix, p_value_matrix,
                                                              baselines, metric_labels)
    
    # 设置坐标轴
    x_labels = baselines
    y_labels = metric_labels
    x_pos = np.arange(len(x_labels))
    y_pos = np.arange(len(y_labels))
    
    # 创建更密集的网格用于平滑的surface plot
    # 使用插值创建更连续的山峰
    from scipy.interpolate import griddata
    
    # 原始数据点
    x_orig = np.arange(len(x_labels))
    y_orig = np.arange(len(y_labels))
    X_orig, Y_orig = np.meshgrid(x_orig, y_orig, indexing='ij')
    Z_orig = effect_size_matrix.T  # 转置以匹配x和y的顺序
    
    # 创建更密集的网格（用于平滑插值）
    x_dense = np.linspace(0, len(x_labels)-1, len(x_labels)*4)
    y_dense = np.linspace(0, len(y_labels)-1, len(y_labels)*4)
    X, Y = np.meshgrid(x_dense, y_dense, indexing='ij')
    
    # 使用插值创建平滑的表面
    points = np.column_stack([X_orig.ravel(), Y_orig.ravel()])
    values = Z_orig.ravel()
    Z = griddata(points, values, (X, Y), method='cubic', fill_value=0)
    
    # 如果插值有NaN，用最近邻填充
    if np.any(np.isnan(Z)):
        Z_fill = griddata(points, values, (X, Y), method='nearest')
        Z = np.where(np.isnan(Z), Z_fill, Z)
    
    # 创建自定义colormap：蓝->绿->黄->红（值越大越暖）
    from matplotlib.colors import LinearSegmentedColormap
    colors_list = ['#1E88E5', '#00ACC1', '#00C853', '#FFD600', '#FF6D00', '#D32F2F']  # 蓝->青->绿->黄->橙->红
    n_bins = 256
    custom_cmap = LinearSegmentedColormap.from_list('blue_green_yellow_red', colors_list, N=n_bins)
    
    # 绘制连续的山峰（surface plot）
    surf = ax.plot_surface(X, Y, Z, cmap=custom_cmap, alpha=0.9, 
                          linewidth=0, antialiased=True, shade=True,
                          vmin=0, vmax=np.max(Z_orig))
    
    # 添加等高线投影到底部（可选，使山峰更明显）
    ax.contour(X, Y, Z, zdir='z', offset=0, cmap=custom_cmap, 
              alpha=0.2, linewidths=0.5, levels=8)
    
    # 添加数值标注（在原始数据点位置）
    for i in range(len(x_labels)):
        for j in range(len(y_labels)):
            if Z_orig[i, j] > 0:
                ax.text(i, j, Z_orig[i, j] + 0.15, f'{Z_orig[i, j]:.2f}', 
                       fontsize=9, ha='center', va='bottom', 
                       color='black', fontweight='bold',
                       bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.7))
    
    # 设置坐标轴标签
    ax.set_xticks(x_pos)
    ax.set_xticklabels(x_labels, rotation=15, ha='right')
    ax.set_yticks(y_pos)
    ax.set_yticklabels(y_labels)
    ax.set_xlabel('Baseline Methods', fontweight='bold', labelpad=10)
    ax.set_ylabel('Metrics', fontweight='bold', labelpad=10)
    ax.set_zlabel('Effect Size (Cohen\'s d)', fontweight='bold', labelpad=10)
    
    # 设置标题
    ax.set_title('Statistical Significance Analysis (Our Method vs. Baselines)', 
                fontsize=16, fontweight='bold', pad=20)
    
    # 添加颜色条
    cbar = fig.colorbar(surf, ax=ax, shrink=0.5, aspect=20, pad=0.1)
    cbar.set_label('Effect Size (Cohen\'s d)', fontweight='bold', fontsize=10)
    
    # 设置视角（更好的山峰视角）
    ax.view_init(elev=30, azim=45)
    
    plt.tight_layout()
    output_path = Path(output_dir) / "figure_3_statistical_significance.png"
    fig.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f"✓ Saved: {output_path}")
    return output_path


def figure_3_statistical_significance_plotly(df, output_dir, effect_size_matrix, p_value_matrix, baselines, metric_labels):
    """图3：统计显著性分析 - 使用plotly创建3D柱状图"""
    import plotly.graph_objects as go
    
    # 准备数据：使用更简单的方法创建3D柱状图
    # 使用scatter3d配合自定义marker来模拟3D柱状图
    x_data = []
    y_data = []
    z_data = []
    colors_list = []
    sizes_list = []
    text_list = []
    
    for i, baseline in enumerate(baselines):
        for j, metric_label in enumerate(metric_labels):
            effect = effect_size_matrix[j, i]
            if effect > 0:
                p_val = p_value_matrix[j, i]
                
                x_data.append(i)
                y_data.append(j)
                z_data.append(effect)
                
                # 根据p值设置颜色
                if np.isnan(p_val) or p_val >= 0.05:
                    color = 'rgb(224, 224, 224)'  # 灰色
                elif p_val < 0.001:
                    color = 'rgb(46, 125, 50)'  # 深绿
                elif p_val < 0.01:
                    color = 'rgb(102, 187, 106)'  # 中绿
                elif p_val < 0.05:
                    color = 'rgb(165, 214, 167)'  # 浅绿
                else:
                    color = 'rgb(224, 224, 224)'
                
                colors_list.append(color)
                sizes_list.append(20 + effect * 5)  # 大小与effect size相关
                text_list.append(f'{baseline}<br>{metric_label}<br>d={effect:.2f}')
    
    # 创建3D散点图（模拟柱状图）
    fig_plotly = go.Figure(data=[go.Scatter3d(
        x=x_data,
        y=y_data,
        z=z_data,
        mode='markers+text',
        marker=dict(
            size=sizes_list,
            color=colors_list,
            opacity=0.8,
            line=dict(width=1, color='black'),
            symbol='square'
        ),
        text=[f'{z:.2f}' for z in z_data],
        textposition='middle center',
        hovertemplate='<b>%{text}</b><extra></extra>',
        customdata=text_list
    )])
    
    # 为每个柱子添加3D柱状图（使用Mesh3d）
    for i, baseline in enumerate(baselines):
        for j, metric_label in enumerate(metric_labels):
            effect = effect_size_matrix[j, i]
            if effect > 0:
                p_val = p_value_matrix[j, i]
                
                # 根据p值设置颜色
                if np.isnan(p_val) or p_val >= 0.05:
                    color = 'rgb(224, 224, 224)'
                elif p_val < 0.001:
                    color = 'rgb(46, 125, 50)'
                elif p_val < 0.01:
                    color = 'rgb(102, 187, 106)'
                elif p_val < 0.05:
                    color = 'rgb(165, 214, 167)'
                else:
                    color = 'rgb(224, 224, 224)'
                
                # 创建柱状图的8个顶点
                x_base, y_base = i, j
                width = 0.4
                x_verts = [x_base-width, x_base+width, x_base+width, x_base-width, 
                          x_base-width, x_base+width, x_base+width, x_base-width]
                y_verts = [y_base-width, y_base-width, y_base+width, y_base+width,
                          y_base-width, y_base-width, y_base+width, y_base+width]
                z_verts = [0, 0, 0, 0, effect, effect, effect, effect]
                
                # 定义面的索引（立方体的12个三角形面）
                i_face = [0, 0, 0, 0, 4, 4, 4, 4, 0, 1, 2, 3]
                j_face = [1, 2, 3, 0, 5, 6, 7, 4, 4, 5, 6, 7]
                k_face = [2, 3, 0, 1, 6, 7, 4, 5, 1, 2, 3, 0]
                
                # 使用Mesh3d创建3D柱状图
                fig_plotly.add_trace(go.Mesh3d(
                    x=x_verts,
                    y=y_verts,
                    z=z_verts,
                    i=i_face,
                    j=j_face,
                    k=k_face,
                    color=color,
                    opacity=0.8,
                    hovertemplate=f'<b>{baseline}</b><br>{metric_label}<br>Effect Size: {effect:.2f}<extra></extra>',
                    showscale=False
                ))
    
    # 更新布局
    fig_plotly.update_layout(
        title=dict(
            text='Statistical Significance Analysis (Our Method vs. Baselines)',
            font=dict(size=16)
        ),
        scene=dict(
            xaxis=dict(
                title='Baseline Methods',
                ticktext=baselines,
                tickvals=list(range(len(baselines))),
                tickangle=-15
            ),
            yaxis=dict(
                title='Metrics',
                ticktext=metric_labels,
                tickvals=list(range(len(metric_labels)))
            ),
            zaxis=dict(
                title='Effect Size (Cohen\'s d)'
            ),
            camera=dict(eye=dict(x=1.5, y=1.5, z=1.2))
        ),
        width=1600,
        height=1000,
        showlegend=False
    )
    
    # 保存为PNG（需要kaleido和Chrome）
    output_path = Path(output_dir) / "figure_3_statistical_significance.png"
    
    # 尝试多种方法保存PNG
    saved = False
    
    # 方法1: 使用kaleido
    try:
        fig_plotly.write_image(str(output_path), width=1600, height=1000, scale=2)
        print(f"✓ Saved (using plotly 3D with kaleido): {output_path}")
        saved = True
    except Exception as e1:
        print(f"Kaleido failed: {e1}")
    
    # 方法2: 尝试使用selenium截图（如果可用）
    if not saved:
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            import time
            
            # 保存HTML
            html_path = output_path.with_suffix('.html')
            fig_plotly.write_html(str(html_path))
            
            # 使用headless Chrome截图
            chrome_options = Options()
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--window-size=1600,1000')
            
            driver = webdriver.Chrome(options=chrome_options)
            driver.get(f'file://{html_path.absolute()}')
            time.sleep(2)  # 等待渲染
            driver.save_screenshot(str(output_path))
            driver.quit()
            print(f"✓ Saved (using plotly 3D with selenium): {output_path}")
            saved = True
        except Exception as e2:
            print(f"Selenium method failed: {e2}")
    
    # 方法3: 保存HTML并提示用户
    if not saved:
        html_path = output_path.with_suffix('.html')
        fig_plotly.write_html(str(html_path))
        print(f"Saved as interactive HTML: {html_path}")
        print("To convert to PNG, you can:")
        print("  1. Open the HTML file in a browser and take a screenshot")
        print("  2. Install Chrome: sudo apt install chromium-browser")
        print("  3. Then run: plotly_get_chrome")
        # 使用fallback生成2D版本
        return None
    
    return output_path


def figure_3_statistical_significance_3d_like(df, output_dir, effect_size_matrix, p_value_matrix, baselines, metric_labels):
    """图3：统计显著性分析 - 使用matplotlib创建3D效果的柱状图（2D投影）"""
    # 创建图形
    fig = plt.figure(figsize=(16, 10))
    ax = fig.add_subplot(111)
    
    # 准备数据
    x_pos = np.arange(len(baselines))
    y_pos = np.arange(len(metric_labels))
    
    # 绘制3D效果的柱状图（使用矩形模拟3D效果）
    width = 0.6
    depth = 0.6
    
    # 为每个柱子绘制
    for i, baseline in enumerate(baselines):
        for j, metric_label in enumerate(metric_labels):
            effect = effect_size_matrix[j, i]
            p_val = p_value_matrix[j, i]
            
            # 根据p值设置颜色
            if np.isnan(p_val) or p_val >= 0.05:
                color = '#E0E0E0'
            elif p_val < 0.001:
                color = '#2E7D32'
            elif p_val < 0.01:
                color = '#66BB6A'
            elif p_val < 0.05:
                color = '#A5D6A7'
            else:
                color = '#E0E0E0'
            
            # 绘制柱状图（使用矩形模拟3D效果）
            x = i - width/2
            y = j - depth/2
            rect = Rectangle((x, y), width, depth, facecolor=color, 
                           edgecolor='black', linewidth=1, alpha=0.8)
            ax.add_patch(rect)
            
            # 添加高度指示（使用颜色强度或数值标注）
            if effect > 0:
                ax.text(i, j, f'{effect:.2f}', ha='center', va='center', 
                       fontsize=9, fontweight='bold', color='black')
    
    # 设置坐标轴
    ax.set_xticks(x_pos)
    ax.set_xticklabels(baselines, rotation=15, ha='right')
    ax.set_yticks(y_pos)
    ax.set_yticklabels(metric_labels)
    ax.set_xlabel('Baseline Methods', fontweight='bold')
    ax.set_ylabel('Metrics', fontweight='bold')
    ax.set_title('Statistical Significance Analysis (Our Method vs. Baselines)\nEffect Size (Cohen\'s d)', 
                fontweight='bold', pad=15)
    ax.grid(True, alpha=0.3, linestyle='--')
    ax.set_aspect('equal')
    
    # 添加图例
    legend_elements = [
        plt.Rectangle((0,0),1,1, facecolor='#2E7D32', alpha=0.8, edgecolor='black', 
                     label='p<0.001, Significant'),
        plt.Rectangle((0,0),1,1, facecolor='#66BB6A', alpha=0.8, edgecolor='black',
                     label='p<0.01, Significant'),
        plt.Rectangle((0,0),1,1, facecolor='#A5D6A7', alpha=0.8, edgecolor='black',
                     label='p<0.05, Significant'),
        plt.Rectangle((0,0),1,1, facecolor='#E0E0E0', alpha=0.8, edgecolor='black',
                     label='Not Significant'),
    ]
    ax.legend(handles=legend_elements, loc='upper right', framealpha=0.9, fancybox=True, shadow=True)
    
    plt.tight_layout()
    output_path = Path(output_dir) / "figure_3_statistical_significance.png"
    fig.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f"✓ Saved (2D projection): {output_path}")
    return output_path


def figure_3_statistical_significance_heatmap(df, output_dir):
    """图3：统计显著性分析 - 2D热力图（作为3D的替代）"""
    methods = ['NSN-TOM', 'DeepRL-PPO', 'DeepRL-SAC', 'ORCA', 'SocialGAN', 'CADRL', 'SARL']
    methods = [m for m in methods if m in df['method'].unique()]
    
    if len(methods) < 2:
        methods = df['method'].unique()[:7]
    
    metrics = ['completion_time', 'collisions', 'social_violations']
    metric_labels = ['Completion Time', 'Collisions', 'Social Violations']
    
    our_method = 'NSN-TOM' if 'NSN-TOM' in methods else methods[0]
    baselines = [m for m in methods if m != our_method]
    
    # 准备数据
    effect_size_matrix = []
    p_value_matrix = []
    
    for metric in metrics:
        metric_effects = []
        metric_pvalues = []
        for baseline in baselines:
            comparison = method_comparison(df, metric, our_method, baseline)
            effect_size = comparison['effect_size']
            p_value = comparison['p_value']
            metric_effects.append(abs(effect_size) if not np.isnan(effect_size) else 0)
            metric_pvalues.append(p_value if not np.isnan(p_value) else 1.0)
        effect_size_matrix.append(metric_effects)
        p_value_matrix.append(metric_pvalues)
    
    effect_size_matrix = np.array(effect_size_matrix)
    p_value_matrix = np.array(p_value_matrix)
    
    # 创建热力图
    fig, ax = plt.subplots(figsize=(12, 6))
    
    # 创建颜色映射（基于p值）
    color_matrix = np.zeros_like(effect_size_matrix, dtype=object)
    for i in range(len(metrics)):
        for j in range(len(baselines)):
            p_val = p_value_matrix[i, j]
            if np.isnan(p_val) or p_val >= 0.05:
                color_matrix[i, j] = '#E0E0E0'
            elif p_val < 0.001:
                color_matrix[i, j] = '#2E7D32'
            elif p_val < 0.01:
                color_matrix[i, j] = '#66BB6A'
            elif p_val < 0.05:
                color_matrix[i, j] = '#A5D6A7'
    
    # 绘制热力图
    im = ax.imshow(effect_size_matrix, cmap='Greens', aspect='auto', vmin=0, vmax=np.max(effect_size_matrix))
    
    # 添加数值标注
    for i in range(len(metrics)):
        for j in range(len(baselines)):
            text = ax.text(j, i, f'{effect_size_matrix[i, j]:.2f}',
                          ha="center", va="center", color="black", fontweight='bold', fontsize=10)
    
    # 设置坐标轴
    ax.set_xticks(np.arange(len(baselines)))
    ax.set_yticks(np.arange(len(metric_labels)))
    ax.set_xticklabels(baselines, rotation=15, ha='right')
    ax.set_yticklabels(metric_labels)
    
    ax.set_xlabel('Baseline Methods', fontweight='bold')
    ax.set_ylabel('Metrics', fontweight='bold')
    ax.set_title('Statistical Significance Analysis (Our Method vs. Baselines)\nEffect Size (Cohen\'s d)', 
                fontweight='bold', pad=15)
    
    # 添加颜色条
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label('Effect Size (Cohen\'s d)', fontweight='bold')
    
    plt.tight_layout()
    output_path = Path(output_dir) / "figure_3_statistical_significance.png"
    fig.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f"✓ Saved (2D heatmap fallback): {output_path}")
    return output_path


def main():
    parser = argparse.ArgumentParser(description="Generate publication-quality figures")
    parser.add_argument("--input", type=Path, default=Path("data/experiments/results/sim_results_synthetic.csv"),
                       help="Input CSV file")
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/analysis/publication"),
                       help="Output directory for figures")
    
    args = parser.parse_args()
    
    if not args.input.exists():
        print(f"Error: Input file not found: {args.input}")
        print("Please run: python3 scripts/generate_synthetic_results.py first")
        return
    
    args.output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Loading data from {args.input}...")
    df = pd.read_csv(args.input)
    print(f"Loaded {len(df)} rows with {len(df['method'].unique())} methods")
    
    print("\n" + "="*60)
    print("Generating Publication-Quality Figures")
    print("="*60 + "\n")
    
    figure_1_performance_comparison(df, args.output_dir)
    figure_2_scenario_analysis(df, args.output_dir)
    figure_3_statistical_significance(df, args.output_dir)
    
    print(f"\n✓ All figures saved to: {args.output_dir}")
    print("\nGenerated figures:")
    print("  1. figure_1_performance_comparison.png - Comprehensive performance comparison")
    print("  2. figure_2_scenario_analysis.png - Scenario-specific performance analysis")
    print("  3. figure_3_statistical_significance.png - Statistical significance analysis")


if __name__ == "__main__":
    main()
