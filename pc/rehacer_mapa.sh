#!/bin/bash
# Arma el mapa en el PC a partir del rosbag grabado por el robot. No necesita al robot.
# Uso: rehacer_mapa.sh [carpeta_del_bag] [velocidad] [resolución_m]
#      resolución: tamaño de celda, 0.05 por defecto; 0.02 da más detalle (usar velocidad 1 o 2)
#      sin carpeta: el bag más reciente traído con `pc.sh traer`
DIR="$(cd "$(dirname "$0")" && pwd)"
BAG=${1:-$(ls -d "$HOME"/Alpha_Builders_datos/*/logs/*/bag 2>/dev/null | sort -t/ -k7 | tail -1)}
VEL=${2:-1.0}
RES=${3:-0.05}
[ -d "$BAG" ] || { echo "No encuentro el bag. Corre antes: pc.sh traer"; exit 1; }
[ -f "$BAG/metadata.yaml" ] || { echo "El bag no se cerró bien. Prueba: ros2 bag reindex \"$BAG\" -s sqlite3"; exit 1; }
source /opt/ros/humble/setup.bash
# aislado: que no se mezcle con el robot encendido
unset FASTRTPS_DEFAULT_PROFILES_FILE
export ROS_DOMAIN_ID=42 ROS_LOCALHOST_ONLY=1

TMP=$(mktemp -d)
sed -e 's/map_update_interval: .*/map_update_interval: 1.0/' -e 's#scan_topic: .*#scan_topic: /scan_fijo#' -e "s/^\( *\)resolution: .*/\1resolution: $RES/" \
  -e 's/minimum_travel_distance: .*/minimum_travel_distance: 0.2/' -e 's/minimum_travel_heading: .*/minimum_travel_heading: 0.2/' \
  /opt/ros/humble/share/slam_toolbox/config/mapper_params_online_async.yaml > "$TMP/slam.yaml"

PIDS=()
# cada programa va en su propio grupo, para cerrar también los procesos que lanza
apagar() { for p in "${PIDS[@]}"; do kill -INT -- -"$p" 2>/dev/null; done; sleep 3
  for p in "${PIDS[@]}"; do kill -TERM -- -"$p" 2>/dev/null; done; wait 2>/dev/null; rm -rf "$TMP"; }
trap apagar EXIT

# si el mapa en vivo estaba abierto al grabar, el bag trae su transformada map->odom: se descarta
setsid python3 "$DIR/filtrar_tf.py" 2>"$TMP/filtro.log" & PIDS+=($!)
setsid python3 "$DIR/../robot/slam/scan_fijo.py" 2>"$TMP/scan_fijo.log" & PIDS+=($!)
setsid ros2 launch slam_toolbox online_async_launch.py use_sim_time:=true slam_params_file:="$TMP/slam.yaml" \
  > "$TMP/slam.log" 2>&1 & PIDS+=($!)
setsid rviz2 -d "$DIR/mapa.rviz" --ros-args -p use_sim_time:=true > "$TMP/rviz.log" 2>&1 & PIDS+=($!)
sleep 6

echo "Reproduciendo $BAG a velocidad $VEL..."
ros2 bag play "$BAG" --clock --rate "$VEL" --topics /scan /tf /tf_static --remap /tf:=/tf_grabado
sleep 3

SALIDA="$(dirname "$BAG")/mapa_rehecho_${RES}_$(date +%H%M%S)"
ros2 run nav2_map_server map_saver_cli -f "$SALIDA" --ros-args -p use_sim_time:=false > "$TMP/saver.log" 2>&1
if [ -f "$SALIDA.pgm" ]; then echo "Mapa guardado: $SALIDA.pgm"; else echo "No se pudo guardar el mapa:"; tail -5 "$TMP/saver.log" "$TMP/slam.log"; fi
read -r -p "Revisa el mapa en RViz. Enter para cerrar... "
