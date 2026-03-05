#!/usr/bin/env bash
# Source ROS 2 Humble and set Gazebo paths for the mall social navigation scenario.

if [ -f /opt/ros/humble/setup.bash ]; then
  source /opt/ros/humble/setup.bash
else
  echo "[setup_mall_sim] ROS 2 Humble not found at /opt/ros/humble" >&2
  return 1 2>/dev/null || exit 1
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UNITREE_DIR="$ROOT_DIR/unitree_ros/unitree_gazebo"
HOSPITAL_DIR="$ROOT_DIR/aws-robomaker-hospital-world"
MODEL_DIRS=(
  "/usr/share/gazebo-11/models"
  "$HOME/.gazebo/models"
  "$UNITREE_DIR/models"
  "$ROOT_DIR/unitree_ros/robots/g1_description"
  "$HOSPITAL_DIR/models"
  "$HOSPITAL_DIR/fuel_models"
)
RESOURCE_DIRS=(
  "/usr/share/gazebo-11"
  "$HOME/.gazebo"
  "$ROOT_DIR/sim/worlds"
  "$ROOT_DIR/sim/robots/meshes"
  "$ROOT_DIR/unitree_ros/robots/g1_description"
  "$HOSPITAL_DIR"
)
PLUGIN_DIRS=(
  "/usr/lib/x86_64-linux-gnu/gazebo-11/plugins"
  "/opt/ros/humble/lib"
)

export GAZEBO_MODEL_PATH="$(IFS=:; echo "${MODEL_DIRS[*]}")"
export GAZEBO_RESOURCE_PATH="$(IFS=:; echo "${RESOURCE_DIRS[*]}")"
export GZ_SIM_RESOURCE_PATH="$GAZEBO_RESOURCE_PATH"
export GAZEBO_PLUGIN_PATH="$(IFS=:; echo "${PLUGIN_DIRS[*]}")"

echo "[setup_mall_sim] Environment configured."
echo "  GAZEBO_MODEL_PATH=$GAZEBO_MODEL_PATH"
echo "  GAZEBO_RESOURCE_PATH=$GAZEBO_RESOURCE_PATH"
echo "  GAZEBO_PLUGIN_PATH=$GAZEBO_PLUGIN_PATH"
