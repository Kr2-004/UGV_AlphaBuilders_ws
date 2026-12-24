#!/bin/bash
# Graba un rosbag con LiDAR, OAK-D, cámara pan-tilt, IMU y odometría. No mueve nada.
# Correr dentro del contenedor, con bringup_lidar.launch.py ya corriendo en otra terminal.
# Uso: grabar_rosbag.sh [segundos]    (por defecto 30)
SEG=${1:-30}
DIR=/home/ws/sensores_2026-12-22
SALIDA="$DIR/bag_sensores_$(date -u +%Y%m%dT%H%M%SZ)"
source /opt/ros/humble/setup.bash
source /home/ws/ugv_ws/install/setup.bash

echo "Encendiendo las cámaras (25 s)..."
setsid ros2 launch ugv_vision oak_d_lite.launch.py > "$DIR/oak.log" 2>&1 &
OAK=$!
setsid "$DIR/camara.sh" > "$DIR/camara.log" 2>&1 &
PT=$!
apagar() { kill -INT -- -$OAK -$PT 2>/dev/null; sleep 3; }
trap apagar EXIT
sleep 25

echo "Grabando $SEG s..."
timeout -s INT "$SEG" ros2 bag record -o "$SALIDA" \
  /scan /tf /tf_static /odom /odom/odom_raw /imu/data_raw /imu/data /voltage \
  /oak/rgb/image_raw/compressed /oak/rgb/camera_info \
  /oak/stereo/image_raw /oak/stereo/camera_info \
  /image_raw/compressed /camera_info
ros2 bag info "$SALIDA"
du -sh "$SALIDA"
