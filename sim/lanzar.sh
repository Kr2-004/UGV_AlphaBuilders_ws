#!/bin/bash
# lanzar.sh                -> simulación con Gazebo y RViz (sin misión)
# lanzar.sh sin-ventanas   -> solo el servidor
AQUI=$(dirname "$(readlink -f "$0")")
export DATOS=${DATOS:-$HOME/Alpha_Builders_datos} UGV_WS=${UGV_WS:-$HOME/Alpha_Builders/ugv_ws}
S=$DATOS/sim
python3 "$AQUI/mundo.py" && python3 "$AQUI/modelo.py" || exit 1
source /usr/share/gazebo/setup.sh; source /opt/ros/humble/setup.bash
export GAZEBO_MODEL_PATH=$UGV_WS/install/ugv_description/share:$GAZEBO_MODEL_PATH
unset FASTRTPS_DEFAULT_PROFILES_FILE; export ROS_DOMAIN_ID=50 ROS_LOCALHOST_ONLY=1
trap 'trap - EXIT INT TERM; kill -INT $(jobs -p) 2>/dev/null; sleep 4; kill -KILL $(jobs -p) 2>/dev/null; pkill -9 -f "[g]zserver.*mundo.world"; pkill -9 -f "[g]zclient"; pkill -9 -f "[r]viz2.*nav2_default"; exit' EXIT INT TERM
ros2 launch gazebo_ros gzserver.launch.py world:=$S/mundo.world > $S/gazebo.log 2>&1 &
sleep 6
read x y a < <(python3 -c "import json;print(*json.load(open('$S/escenario.json'))['inicio'])")
ros2 run gazebo_ros spawn_entity.py -entity beast -file $S/robot.sdf -x $x -y $y -Y $a > $S/spawn.log 2>&1
ros2 run tf2_ros static_transform_publisher --x 0.044 --z 0.177 --frame-id base_footprint --child-frame-id base_lidar_link > $S/tf.log 2>&1 &
ros2 run slam_toolbox async_slam_toolbox_node --ros-args --params-file $AQUI/slam.yaml > $S/slam.log 2>&1 &
ros2 launch nav2_bringup navigation_launch.py use_sim_time:=true params_file:=$AQUI/nav2.yaml > $S/nav.log 2>&1 &
if [ "$1" != sin-ventanas ]; then
  ros2 launch gazebo_ros gzclient.launch.py > $S/gzclient.log 2>&1 &
  ros2 launch nav2_bringup rviz_launch.py use_sim_time:=true > $S/rviz.log 2>&1 &
fi
wait
