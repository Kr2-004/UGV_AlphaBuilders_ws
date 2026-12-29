#!/bin/bash
# En el PC: reproduce una grabación por el filtro y compara el rumbo de cada giro. No toca el robot.
# Uso: repetir.sh bag_0.db3 giros.jsonl [segundos de grabación]. Necesita ros-humble-robot-localization.
DIR="$(cd "$(dirname "$0")" && pwd)"
BAG="$(realpath "$1")"; GIROS="$(realpath "$2")"; SEG=${3:-600}
export ROS_DOMAIN_ID=77 ROS_LOCALHOST_ONLY=1
unset FASTRTPS_DEFAULT_PROFILES_FILE
source /opt/ros/humble/setup.bash
SALIDA="$(dirname "$BAG")"
"$DIR/fusion.sh" /odom -p use_sim_time:=true > "$SALIDA/fusion.log" 2>&1 &
F=$!
python3 -u "$DIR/evaluar.py" "$GIROS" $((SEG / 2 + 15)) --ros-args -p use_sim_time:=true > "$SALIDA/eval.txt" 2>&1 &
E=$!
sleep 5
timeout -s INT $((SEG / 2 + 5)) ros2 bag play -s sqlite3 "$BAG" -r 2 --clock 100 \
  --topics /odom /odom/odom_raw /imu/data_raw > "$SALIDA/play.log" 2>&1
wait $E
kill -INT $F; sleep 2; pkill -INT -f 'fusion/preparar.py'; pkill -INT -f '__node:=ekf_'
cat "$SALIDA/eval.txt"
