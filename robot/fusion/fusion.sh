#!/bin/bash
# Arranca el filtro en paralelo (dentro del contenedor). Uso: fusion.sh [topico_rumbo] [args de ROS]
# Salidas: /fusion/a (encoders + giroscopio) y /fusion/b (además rf2o). Ctrl+C apaga.
DIR="$(cd "$(dirname "$0")" && pwd)"
RUMBO="${1:-/odom_rf2o}"; shift
trap 'kill 0' INT TERM EXIT
python3 "$DIR/preparar.py" --ros-args -p topico_rumbo:="$RUMBO" "$@" &
for n in a b; do
  ros2 run robot_localization ekf_node --ros-args -r __node:=ekf_$n -r odometry/filtered:=/fusion/$n \
    --params-file "$DIR/ekf.yaml" "$@" &
done
wait
