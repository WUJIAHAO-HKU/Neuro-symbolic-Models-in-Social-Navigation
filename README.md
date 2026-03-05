# Neuro-symbolic Models in Social Navigation

该项目提供一个神经符号社会导航研究原型，包含文档、感知与符号推理模块、Gazebo仿真桥接示例，以及基础测试脚本。项目目标是为撰写《社会导航中的神经符号模型：理论与仿真方法全面解析》提供可复现的代码支撑。

## 快速概览（当前真实进展）

- ✅ **Gazebo/ROS 场景**：医院场景 (`aws-robomaker-hospital-world`) 已完成，包含 G1 机器人 URDF、动态医护人员（`scripts/move_hospital_staff.py`）及 RViz 配置。
- ✅ **管线打通**：`PerceptionPipeline` 订阅 `/g1/scan`、`/g1/g1_rgbd_camera/rgb/image_raw`、`/g1/imu/data`，`SymbolGrounder` 支持可训练谓词，`SocialReasoner` 结合规则 + ToM 模型，`HRLPlanner` 输出可执行命令，`hrl_control_node.py` 将动作发布到 `/g1/cmd_vel` / `/nsn/nav_goal` 并记录日志。
- ✅ **训练/评测脚本**：已实现数据记录 (`record_predicate_data.py`)、谓词训练 (`tools/train_predicates.py`)、ToM 训练 (`tools/train_tom.py`)、实验聚合 (`scripts/run_sim_suite.py`)、统计分析 (`analysis/statistics.py`)、解释质量评估 (`analysis/explanation_eval.py`)。
- 📄 **论文/文档**：`Computer_Society_LaTeX_template/trami_social_navigation.tex` 为 TRAMI 稿件，`docs/paper.md` 与 `The_program_introduction.md` 用于背景与方向规划。

## 快速开始

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 仿真与机器人启动

**in  another shell:**
cd "/home/wujiahao/Neuro-symbolic Models in Social Navigation" && colcon build --packages-select nsn_social_navigation

1. **医院场景（推荐）**

   ```bash
   cd "/home/wujiahao/Neuro-symbolic Models in Social Navigation"
   source /opt/ros/humble/setup.bash
   source install/setup.bash    # 如果通过 colcon build 安装
   source ./setup_mall_sim.sh   # 设置 Gazebo/模型路径
   ros2 launch sim/launch/g1_hospital_navigation.launch.py
   ```

   - 自动启动 Gazebo、G1 机器人、医院动态行人、RViz（`config/hospital_rviz.rviz`）。
   - **Sensor 话题：**`b`、**camera:** /g1/g1_rgbd_camera/image_raw、**depth camera(pointcloud2):**/g1/g1_rgbd_camera/points
   - **3D Lidar(pointcloud2):** /g1_velodyne_points/out
   - `/g1/g1_rgbd_camera/rgb/camera_info`、`/g1/imu/data`。
   - **传感器健康检查：**`ros2 run nsn_social_navigation test_sensors.py`。

### 键盘控制机器人

使用键盘控制机器人需要 **3 个终端**：

**终端 1 - 启动仿真环境：**
```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 launch sim/launch/g1_hospital_navigation.launch.py
```

**终端 2 - 启动键盘控制（推荐使用脚本）：**
```bash
cd "/home/wujiahao/Neuro-symbolic Models in Social Navigation"
./run_teleop.sh
```

或者手动运行：
```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/g1/cmd_vel
```

**键盘控制说明：**
- `i` - 前进
- `,` (逗号) - 后退
- `j` - 左转
- `l` - 右转
- `k` - 停止
- `q/z` - 增加/减少线速度
- `w/x` - 增加/减少角速度

**终端 3 - 启动 HRL 控制节点（可选）：**
如果要同时运行智能控制，可以在第三个终端启动：
2. **HRL 闭环控制节点**

   ```bash
   source /opt/ros/humble/setup.bash
   source install/setup.bash

   ros2 run nsn_social_navigation hrl_control_node \
     --ros-args \
     -p predicate_model:=artifacts/rich_predicate_model_v2.pt \
     -p tom_model:=artifacts/tom_model.pt \
     -p action_log:=data/experiments/logs/nsn_tom/hospital/episode_log.csv \
     -p log_level:=INFO \
     -p yolo_confidence_threshold:=0.05
   ```

   - 订阅感知→符号接地→ToM→HRL→控制闭环，向 `/g1/cmd_vel` 或 `/nsn/nav_goal` 发送命令。
   - 将解释发布至 `/nsn/explanations/text`、`/nsn/explanations/tts`、`/nsn/explanations/markers`；日志写入 `data/experiments/logs/...`。
3. **商场场景（Legacy）**

   ```bash
   source ./setup_mall_sim.sh
   ros2 launch sim/launch/g1_mall_navigation.launch.py
   ```

## 数据记录与训练流程

1. **记录谓词/ToM 数据**
   ```bash
   ros2 run nsn_social_navigation record_predicate_data \
     --ros-args -p output:=data/experiments/predicate_dataset.npz \
                -p max_samples:=4000
   ```
2. **训练谓词模型**
   ```bash
   python3 -m nsn_social_navigation.tools.train_predicates \
     --dataset data/experiments/predicate_dataset.npz \
     --output artifacts/predicate_model.pt
   ```
3. **训练 ToM 模型**
   ```bash
   python3 -m nsn_social_navigation.tools.train_tom \
     --dataset data/experiments/predicate_dataset.npz \
     --output artifacts/tom_model.pt
   ```

## 实验日志与统计

1. **聚合真实实验数据**

   ```bash
   python3 -m nsn_social_navigation.scripts.run_sim_suite \
     --scenarios config/experiment_scenarios.yaml \
     --log-dir data/experiments/logs \
     --output data/experiments/sim_results.csv
   ```

   - 日志目录结构需为 `data/experiments/logs/<method>/<scenario>/episode_XX.json`，由 `hrl_control_node` 运行时产生。
2. **统计分析与可视化**

   ```bash
   python3 -m nsn_social_navigation.analysis.analyze_results \
     --sim data/experiments/sim_results.csv
   ```

   - 自动生成 `artifacts/figures/*.png` 与 `artifacts/summary_tables/*.csv`。
3. **解释质量评估（问卷/专家打分）**

   ```bash
   python3 -m nsn_social_navigation.analysis.explanation_eval \
     --responses data/experiments/explanation_surveys.csv
   ```

## 规则与心理模型学习（频率驱动示例）

```bash
python3 -m nsn_social_navigation.tools.train_rules \
  --log data/samples/interaction_log.jsonl \
  --rules-out artifacts/social_rules_learned.yaml
```

## 目录结构

- `docs/`：方向规划与论文草稿。
- `nsn_social_navigation/`：核心包，包含 `perception/`、`grounding/`、`reasoning/`、`planning/`、`scripts/`、`analysis/` 等模块。
- `sim/`：Gazebo 世界、URDF、Launch 文件。
- `data/`：实验数据、示例日志。
- `artifacts/`：训练模型、可视化输出。
- `Computer_Society_LaTeX_template/`：TRAMI 论文。

## 测试

```bash
pytest
```

## 论文与文档

- `Computer_Society_LaTeX_template/trami_social_navigation.tex`：TRAMI 模板下的完整英文稿。
- `docs/paper.md`、`The_program_introduction.md`：背景、理论与计划说明。
