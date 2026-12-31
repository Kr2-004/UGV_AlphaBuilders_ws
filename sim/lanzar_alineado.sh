#!/bin/bash
# Como lanzar.sh, pero con errores de obra: el robot no está donde cree y su odometría mide mal.
# ERROR_X ERROR_GIRO_INICIAL (arranque), ERROR_DIST ERROR_GIRO (odometría)
AQUI=$(dirname "$(readlink -f "$0")")
export OAK ERROR_VARIABLE SEMILLA
export DATOS=${DATOS:-$HOME/Alpha_Builders_datos} UGV_WS=${UGV_WS:-$HOME/Alpha_Builders/ugv_ws}
S=$DATOS/sim
python3 "$AQUI/mundo.py" && python3 "$AQUI/modelo.py" || exit 1
source /usr/share/gazebo/setup.sh; source /opt/ros/humble/setup.bash
export GAZEBO_MODEL_PATH=$UGV_WS/install/ugv_description/share:$GAZEBO_MODEL_PATH
unset FASTRTPS_DEFAULT_PROFILES_FILE; export ROS_DOMAIN_ID=50 ROS_LOCALHOST_ONLY=1
if pgrep -f "[s]lam_toolbox_node|[g]zserver|[c]ontroller_server" >/dev/null; then
  echo "Hay una simulación o un SLAM ya corriendo; ciérralo antes (pgrep -af 'slam_toolbox|gzserver')." >&2; exit 1
fi
set -m   # cada programa en su propio grupo, para cerrar también sus procesos hijos
cerrar() {
  trap - EXIT INT TERM
  for p in $(jobs -p); do kill -INT -- -$p 2>/dev/null; done; sleep 6
  for p in $(jobs -p); do kill -KILL -- -$p 2>/dev/null; done; exit
}
trap cerrar EXIT INT TERM
ros2 launch gazebo_ros gzserver.launch.py world:=$S/mundo.world > $S/gazebo.log 2>&1 &
sleep 6
read x y a < <(python3 -c "import json;print(*json.load(open('$S/${ESCENARIO:-escenario.json}'))['inicio'])")
export INI="$x $y $a"
sed 's#<publish_odom_tf>true</publish_odom_tf>#<publish_odom_tf>false</publish_odom_tf><ros><remapping>odom:=odom_real</remapping></ros>#' $S/robot.sdf > $S/robot_ruido.sdf
read x y a < <(python3 -c "import math;print($x+${ERROR_X:-0.3},$y,$a+math.radians(${ERROR_GIRO_INICIAL:-10}))")
ros2 run gazebo_ros spawn_entity.py -entity beast -file $S/robot_ruido.sdf -x $x -y $y -Y $a > $S/spawn.log 2>&1
python3 "$AQUI/odom_ruidoso.py" --ros-args -p use_sim_time:=true > $S/odom.log 2>&1 &
ros2 run tf2_ros static_transform_publisher --x 0.044 --z 0.177 --frame-id base_footprint --child-frame-id base_lidar_link > $S/tf.log 2>&1 &
NAV=$AQUI/nav2.yaml
if [ -n "$OAK" ]; then
  export OAK; NAV=$S/nav2_oak.yaml; python3 "$AQUI/nav2_oak.py" $NAV || exit 1
  ros2 run tf2_ros static_transform_publisher --x 0.070 --z 0.115 --pitch 0.0349 --frame-id base_footprint --child-frame-id oak_sim > $S/tf_oak.log 2>&1 &
  python3 "$AQUI/oak_sim.py" --ros-args -p use_sim_time:=true > $S/oak.log 2>&1 &
fi
ros2 run slam_toolbox async_slam_toolbox_node --ros-args --params-file $AQUI/slam.yaml > $S/slam.log 2>&1 &
ros2 launch nav2_bringup navigation_launch.py use_sim_time:=true params_file:=$NAV > $S/nav.log 2>&1 &
if [ "$1" != sin-ventanas ]; then
  ros2 launch gazebo_ros gzclient.launch.py > $S/gzclient.log 2>&1 &
  ros2 launch nav2_bringup rviz_launch.py use_sim_time:=true > $S/rviz.log 2>&1 &
fi
wait
