#!/bin/bash
# Abre RViz en el PC con el LiDAR del robot en vivo (bringup ya corriendo en el robot).
DIR="$(cd "$(dirname "$0")" && pwd)"
source /opt/ros/humble/setup.bash
export FASTRTPS_DEFAULT_PROFILES_FILE="$DIR/fastdds_robot.xml"
exec rviz2 -d "$DIR/lidar.rviz"
