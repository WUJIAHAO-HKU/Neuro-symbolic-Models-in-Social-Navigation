#!/usr/bin/env python3
"""生成机器人从远离障碍物到靠近障碍物时风险和动作变化的动态可视化。"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation
from matplotlib.patches import Circle, Rectangle, FancyArrow

# 设置期刊级别的绘图样式
plt.style.use('seaborn-v0_8-whitegrid')
plt.rcParams['font.size'] = 11
plt.rcParams['axes.labelsize'] = 12
plt.rcParams['axes.titlesize'] = 14
plt.rcParams['figure.dpi'] = 300

def calculate_risk(distance, speed=0.0, crowd_level=0.5):
    """计算风险值（基于论文中的公式）"""
    # 距离风险（60%权重）
    if distance < 1.0:
        risk_dist = 1.0
    elif distance < 2.0:
        risk_dist = 0.8 - 0.3 * (distance - 1.0)
    elif distance < 3.0:
        risk_dist = 0.5 - 0.3 * (distance - 2.0)
    else:
        risk_dist = max(0.0, 0.2 - 0.05 * (distance - 3.0))
    
    # 速度风险（20%权重）
    risk_vel = 0.2 if speed > 0.8 else 0.0
    
    # 上下文风险（20%权重）
    risk_context = 0.2 * crowd_level
    
    total_risk = risk_dist + risk_vel + risk_context
    return min(1.0, total_risk), risk_dist, risk_vel, risk_context

def select_action(risk, distance, close_prob, fast_prob):
    """根据风险和谓词选择动作（基于论文中的逻辑）"""
    if risk > 0.7 or (close_prob > 0.5 and fast_prob > 0.3):
        return "buffer", "Retreat and create space"
    elif risk > 0.4 or close_prob > 0.3:
        return "support", "Wait and yield"
    elif distance > 2.0:
        return "navigate", "Navigate to goal"
    else:
        return "hold", "Stop and wait"

def generate_timeline_data(num_frames=50, obstacle_position=10.0):
    """生成时间序列数据"""
    # 机器人从距离10m移动到1m
    distances = np.linspace(10.0, 1.0, num_frames)
    
    # 模拟速度（先加速后减速）
    speeds = np.concatenate([
        np.linspace(0.3, 0.8, num_frames // 3),
        np.full(num_frames // 3, 0.8),
        np.linspace(0.8, 0.2, num_frames - 2 * (num_frames // 3))
    ])
    
    crowd_level = 0.6  # 固定人群密度
    
    timeline = []
    for i, (dist, speed) in enumerate(zip(distances, speeds)):
        total_risk, risk_dist, risk_vel, risk_context = calculate_risk(dist, speed, crowd_level)
        
        # 计算谓词概率（简化版，基于距离和速度）
        close_prob = 1.0 / (1.0 + np.exp(5 * (dist - 1.5)))  # 距离越近，close概率越高
        fast_prob = 1.0 / (1.0 + np.exp(-10 * (speed - 0.6)))  # 速度越快，fast概率越高
        
        action, action_desc = select_action(total_risk, dist, close_prob, fast_prob)
        
        timeline.append({
            'frame': i,
            'distance': dist,
            'speed': speed,
            'total_risk': total_risk,
            'risk_dist': risk_dist,
            'risk_vel': risk_vel,
            'risk_context': risk_context,
            'close_prob': close_prob,
            'fast_prob': fast_prob,
            'action': action,
            'action_desc': action_desc,
        })
    
    return timeline

def create_timeline_figure(timeline, output_path):
    """创建时间线图表"""
    fig = plt.figure(figsize=(16, 12))
    # 增加行间距，避免x轴标签与标题重叠
    gs = fig.add_gridspec(4, 2, hspace=0.4, wspace=0.3)
    
    distances = [t['distance'] for t in timeline]
    risks = [t['total_risk'] for t in timeline]
    risk_dists = [t['risk_dist'] for t in timeline]
    risk_vels = [t['risk_vel'] for t in timeline]
    risk_contexts = [t['risk_context'] for t in timeline]
    close_probs = [t['close_prob'] for t in timeline]
    fast_probs = [t['fast_prob'] for t in timeline]
    speeds = [t['speed'] for t in timeline]
    
    # 子图1：距离和风险
    ax1 = fig.add_subplot(gs[0, 0])
    ax1_dist = ax1
    ax1_risk = ax1.twinx()
    
    line1 = ax1_dist.plot(distances, 'b-', linewidth=2.5, label='Distance to Obstacle', marker='o', markersize=4)
    line2 = ax1_risk.plot(risks, 'r-', linewidth=2.5, label='Total Risk', marker='s', markersize=4)
    
    # 添加风险区域着色
    ax1_risk.fill_between(range(len(risks)), 0, 0.3, alpha=0.2, color='green', label='Low Risk Zone')
    ax1_risk.fill_between(range(len(risks)), 0.3, 0.6, alpha=0.2, color='yellow', label='Medium Risk Zone')
    ax1_risk.fill_between(range(len(risks)), 0.6, 1.0, alpha=0.2, color='red', label='High Risk Zone')
    
    ax1_dist.set_xlabel('Time Step', fontweight='bold')
    ax1_dist.set_ylabel('Distance (m)', fontweight='bold', color='b')
    ax1_risk.set_ylabel('Risk Score', fontweight='bold', color='r')
    ax1_dist.tick_params(axis='y', labelcolor='b')
    ax1_risk.tick_params(axis='y', labelcolor='r')
    ax1_dist.set_title('(a) Distance and Risk Evolution', fontweight='bold', pad=10)
    ax1_dist.grid(True, alpha=0.3)
    ax1_dist.legend(loc='upper left', framealpha=0.9)
    ax1_risk.legend(loc='upper right', framealpha=0.9)
    
    # 子图2：风险分解
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.plot(risk_dists, 'r-', linewidth=2, label='Distance Risk (60%)', marker='o', markersize=3)
    ax2.plot(risk_vels, 'g-', linewidth=2, label='Velocity Risk (20%)', marker='s', markersize=3)
    ax2.plot(risk_contexts, 'b-', linewidth=2, label='Context Risk (20%)', marker='^', markersize=3)
    ax2.set_xlabel('Time Step', fontweight='bold')
    ax2.set_ylabel('Risk Component', fontweight='bold')
    ax2.set_title('(b) Risk Decomposition', fontweight='bold', pad=10)
    ax2.legend(loc='best', framealpha=0.9)
    ax2.grid(True, alpha=0.3)
    
    # 子图3：谓词概率
    ax3 = fig.add_subplot(gs[1, 0])
    ax3.plot(close_probs, 'purple', linewidth=2.5, label='CloseTo Predicate', marker='o', markersize=4)
    ax3.plot(fast_probs, 'orange', linewidth=2.5, label='MovingFast Predicate', marker='s', markersize=4)
    ax3.axhline(y=0.2, color='gray', linestyle='--', linewidth=1.5, label='Threshold (0.2)')
    ax3.fill_between(range(len(close_probs)), 0, 0.2, alpha=0.1, color='gray')
    ax3.set_xlabel('Time Step', fontweight='bold')
    ax3.set_ylabel('Predicate Probability', fontweight='bold')
    ax3.set_title('(c) Symbolic Predicate Probabilities', fontweight='bold', pad=10)
    ax3.legend(loc='best', framealpha=0.9)
    ax3.grid(True, alpha=0.3)
    ax3.set_ylim([0, 1.1])
    
    # 子图4：动作序列
    ax4 = fig.add_subplot(gs[1, 1])
    actions = [t['action'] for t in timeline]
    action_map = {'navigate': 1, 'hold': 2, 'support': 3, 'buffer': 4}
    action_values = [action_map[a] for a in actions]
    
    colors = {'navigate': '#2E86AB', 'hold': '#A23B72', 'support': '#F18F01', 'buffer': '#C73E1D'}
    for i, action in enumerate(actions):
        ax4.bar(i, action_values[i], color=colors.get(action, 'gray'), alpha=0.8, edgecolor='black', linewidth=1)
    
    ax4.set_xlabel('Time Step', fontweight='bold')
    ax4.set_ylabel('Action', fontweight='bold')
    ax4.set_title('(d) Action Sequence', fontweight='bold', pad=10)
    ax4.set_yticks([1, 2, 3, 4])
    ax4.set_yticklabels(['Navigate', 'Hold', 'Support', 'Buffer'])
    ax4.grid(True, alpha=0.3, axis='y')
    
    # 添加图例
    from matplotlib.patches import Patch
    legend_elements = [Patch(facecolor=color, alpha=0.8, edgecolor='black', label=action.capitalize())
                      for action, color in colors.items()]
    ax4.legend(handles=legend_elements, loc='upper left', framealpha=0.9)
    
    # 子图5：场景可视化（5个关键时刻）
    ax5 = fig.add_subplot(gs[2:, :])
    
    key_frames = [0, len(timeline)//4, len(timeline)//2, 3*len(timeline)//4, len(timeline)-1]
    key_distances = [timeline[i]['distance'] for i in key_frames]
    key_risks = [timeline[i]['total_risk'] for i in key_frames]
    key_actions = [timeline[i]['action'] for i in key_frames]
    
    # 创建场景可视化
    obstacle_x = 10.0
    robot_initial_y = 5.0
    robot_y = robot_initial_y  # 定义robot_y
    
    ax5.set_xlim([-1, 12])
    ax5.set_ylim([3, 7])
    
    # 绘制障碍物
    obstacle = Circle((obstacle_x, robot_y), 0.8, color='red', alpha=0.6, label='Obstacle')
    ax5.add_patch(obstacle)
    ax5.text(obstacle_x, robot_y, 'Obstacle', ha='center', va='center', fontweight='bold', fontsize=10)
    
    # 绘制5个时刻的机器人位置
    colors_robot = ['#2E86AB', '#4CAF50', '#FFC107', '#FF9800', '#F44336']
    robot_path_x = [obstacle_x - d for d in key_distances]
    robot_path_y = [robot_y] * len(key_distances)
    
    for i, (dist, risk, action, color) in enumerate(zip(key_distances, key_risks, key_actions, colors_robot)):
        robot_x = obstacle_x - dist
        robot = Circle((robot_x, robot_y), 0.3, color=color, alpha=0.8, edgecolor='black', linewidth=2)
        ax5.add_patch(robot)
        ax5.text(robot_x, robot_y - 0.6, f't{i+1}\n{action}\nR:{risk:.2f}', 
                ha='center', va='top', fontsize=8, fontweight='bold',
                bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
    
    # 绘制路径
    ax5.plot(robot_path_x, robot_path_y, 'k--', linewidth=1, alpha=0.5, label='Robot Trajectory')
    
    # 添加安全区域
    safety_zone_1 = Circle((obstacle_x, robot_y), 2.0, fill=False, linestyle='--', 
                          linewidth=2, color='yellow', alpha=0.7, label='Medium Risk Zone (2m)')
    safety_zone_2 = Circle((obstacle_x, robot_y), 1.0, fill=False, linestyle='--', 
                          linewidth=2, color='red', alpha=0.7, label='High Risk Zone (1m)')
    ax5.add_patch(safety_zone_1)
    ax5.add_patch(safety_zone_2)
    
    ax5.set_xlabel('X Position (m)', fontweight='bold')
    ax5.set_ylabel('Y Position (m)', fontweight='bold')
    ax5.set_title('(e) Spatial Evolution: Robot Approaching Obstacle at 5 Key Moments', 
                 fontweight='bold', pad=10)
    ax5.legend(loc='upper left', framealpha=0.9)
    ax5.grid(True, alpha=0.3)
    ax5.set_aspect('equal')
    
    # 添加总标题
    fig.suptitle('Dynamic Risk Assessment and Action Selection During Obstacle Approach', 
                fontsize=16, fontweight='bold', y=0.999)
    
    # 使用subplots_adjust代替tight_layout，避免警告
    plt.subplots_adjust(left=0.08, right=0.95, top=0.94, bottom=0.08, hspace=0.4, wspace=0.3)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f"✓ Saved: {output_path}")

def main():
    parser = argparse.ArgumentParser(description="Generate risk-action timeline visualization")
    parser.add_argument("--output", type=Path, default=Path("artifacts/analysis/publication/figure_4_risk_action_timeline.png"),
                       help="Output figure path")
    parser.add_argument("--num-frames", type=int, default=50, help="Number of time frames")
    
    args = parser.parse_args()
    
    print("Generating risk-action timeline data...")
    timeline = generate_timeline_data(num_frames=args.num_frames)
    
    print("Creating visualization figure...")
    create_timeline_figure(timeline, args.output)
    
    print(f"\n✓ Timeline visualization complete!")
    print(f"  Output: {args.output}")
    print(f"\nKey Insights:")
    print(f"  - Initial distance: {timeline[0]['distance']:.2f}m, Risk: {timeline[0]['total_risk']:.2f}, Action: {timeline[0]['action']}")
    print(f"  - Mid distance: {timeline[len(timeline)//2]['distance']:.2f}m, Risk: {timeline[len(timeline)//2]['total_risk']:.2f}, Action: {timeline[len(timeline)//2]['action']}")
    print(f"  - Final distance: {timeline[-1]['distance']:.2f}m, Risk: {timeline[-1]['total_risk']:.2f}, Action: {timeline[-1]['action']}")

if __name__ == "__main__":
    main()

