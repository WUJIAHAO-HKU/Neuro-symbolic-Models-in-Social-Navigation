#!/usr/bin/env python3
"""
Create a 3D performance comparison visualization from the four subplots.
This combines completion time, collision rate, social violations, and explanation quality
into a single 3D bar chart suitable for single-column display.
"""

import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
import numpy as np

# Define methods and metrics
methods = ['NSN-TOM', 'SARL', 'DeepRL-SAC', 'CADRL', 'ORCA', 'Social-Force']
metrics = ['Time (s)', 'Collision (%)', 'Social Viol.', 'Explain. (1-5)']

# Performance data from the paper
# [Completion Time (s), Collision Rate (%), Social Violations, Explanation Quality (1-5)]
data = {
    'NSN-TOM': [19.8, 3.2, 1.5, 4.5],
    'DeepRL-SAC': [22.1, 8.7, 4.8, 2.8],
    'SARL': [23.4, 6.5, 3.9, 2.5],
    'CADRL': [26.8, 12.3, 8.7, 1.8],
    'ORCA': [28.9, 15.6, 11.2, 3.2],
    'Social-Force': [31.2, 18.4, 13.5, 2.1]
}

# Normalize data to 0-1 range for better visualization
# For time and negative metrics (lower is better), we invert
def normalize(values, invert=False):
    min_val, max_val = min(values), max(values)
    normalized = [(v - min_val) / (max_val - min_val) for v in values]
    if invert:
        normalized = [1 - n for n in normalized]
    return normalized

# Extract data for normalization
all_times = [data[m][0] for m in methods]
all_collisions = [data[m][1] for m in methods]
all_violations = [data[m][2] for m in methods]
all_explanations = [data[m][3] for m in methods]

# Create figure
fig = plt.figure(figsize=(6.5, 5))
ax = fig.add_subplot(111, projection='3d')

# Improved color scheme: vibrant and distinct colors
colors = ['#27ae60', '#3498db', '#e74c3c', '#f39c12', '#9b59b6', '#34495e']

# Create 3D bars with increased spacing
x_spacing = 1.5  # Increase spacing between methods
y_spacing = 1.0  # Spacing between metrics
x_pos = np.arange(len(methods)) * x_spacing
y_pos = np.arange(len(metrics)) * y_spacing

# Draw bars from back to front to avoid occlusion
# Reverse order: draw farthest bars first
for i in reversed(range(len(methods))):
    for j in reversed(range(len(metrics))):
        method = methods[i]
        # Get raw values
        values = data[method]
        
        # Normalize for visualization
        norm_time = 1 - (values[0] - min(all_times)) / (max(all_times) - min(all_times))
        norm_collision = 1 - (values[1] - min(all_collisions)) / (max(all_collisions) - min(all_collisions))
        norm_violation = 1 - (values[2] - min(all_violations)) / (max(all_violations) - min(all_violations))
        norm_explain = (values[3] - min(all_explanations)) / (max(all_explanations) - min(all_explanations))
        
        norm_values = [norm_time, norm_collision, norm_violation, norm_explain]
        value = norm_values[j]
        
        ax.bar3d(x_pos[i], y_pos[j], 0, 0.7, 0.7, value, color=colors[i], alpha=0.5, edgecolor='black', linewidth=0.5)

# Set labels
ax.set_xlabel('Methods', fontsize=10, labelpad=12)
ax.set_ylabel('Metrics', fontsize=10, labelpad=12)
ax.set_zlabel('Normalized Performance\n(higher is better)', fontsize=9, labelpad=12)

# Set ticks - rotate labels to avoid overlap
ax.set_xticks(x_pos - 1.5)
ax.set_xticklabels(methods, fontsize=7, rotation=5, ha='right')
ax.set_yticks(y_pos + 0.35)
ax.set_yticklabels(metrics, fontsize=8)
ax.set_zlim(0, 1.1)

# Adjust viewing angle for better visibility and less overlap
ax.view_init(elev=22, azim=50)

# Add grid
ax.grid(True, alpha=0.1, linestyle='--', linewidth=0.5)

# Tight layout
plt.tight_layout()

# Save figure
output_path = '/home/wujiahao/Neuro-symbolic Models in Social Navigation/submit materials/figure_1_performance_comparison_3d.png'
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"3D performance comparison saved to: {output_path}")

# Also save as PDF for LaTeX
output_pdf = output_path.replace('.png', '.pdf')
plt.savefig(output_pdf, bbox_inches='tight')
print(f"PDF version saved to: {output_pdf}")

plt.close()

# Create a second version with better aspect ratio for single column
fig = plt.figure(figsize=(3.5, 3.5))
ax = fig.add_subplot(111, projection='3d')

# Create 3D bars with increased spacing for single column
x_spacing = 1.5
y_spacing = 1.0
x_pos_single = np.arange(len(methods)) * x_spacing
y_pos_single = np.arange(len(metrics)) * y_spacing

# Draw bars from back to front to avoid occlusion
# Reverse order: draw farthest bars first
for i in reversed(range(len(methods))):
    for j in reversed(range(len(metrics))):
        method = methods[i]
        values = data[method]
        norm_time = 1 - (values[0] - min(all_times)) / (max(all_times) - min(all_times))
        norm_collision = 1 - (values[1] - min(all_collisions)) / (max(all_collisions) - min(all_collisions))
        norm_violation = 1 - (values[2] - min(all_violations)) / (max(all_violations) - min(all_violations))
        norm_explain = (values[3] - min(all_explanations)) / (max(all_explanations) - min(all_explanations))
        norm_values = [norm_time, norm_collision, norm_violation, norm_explain]
        value = norm_values[j]
        
        ax.bar3d(x_pos_single[i], y_pos_single[j], 0, 0.5, 0.7, value, color=colors[i], alpha=0.55, edgecolor='black', linewidth=0.5)

ax.set_xlabel('Methods', fontsize=7, labelpad=3)
ax.set_ylabel('Metrics', fontsize=7, labelpad=3)
ax.set_zlabel('Norm. Perf.', fontsize=7, labelpad=3)
ax.set_xticks(x_pos_single - 1.5)
ax.set_xticklabels(methods, fontsize=5.5, rotation=1, ha='right')
ax.set_yticks(y_pos_single + 0.35)
ax.set_yticklabels(['Time', 'Coll.', 'Viol.', 'Expl.'], fontsize=6)
ax.set_zlim(0, 1.1)
ax.view_init(elev=22, azim=50)
ax.grid(True, alpha=0.1, linestyle='--', linewidth=0.5)
plt.tight_layout(pad=0.5)

output_single = '/home/wujiahao/Neuro-symbolic Models in Social Navigation/submit materials/figure_1_performance_comparison_3d_single.png'
plt.savefig(output_single, dpi=300, bbox_inches='tight')
print(f"Single-column version saved to: {output_single}")

output_single_pdf = output_single.replace('.png', '.pdf')
plt.savefig(output_single_pdf, bbox_inches='tight')
print(f"Single-column PDF saved to: {output_single_pdf}")
