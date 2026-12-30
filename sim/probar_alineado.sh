#!/bin/bash
# probar_alineado.sh [sin-alinear] : con errores de obra, recorre los puntos alineando (o no) con el plano
AQUI=$(dirname "$(readlink -f "$0")")
export DATOS=${DATOS:-$HOME/Alpha_Builders_datos}; S=$DATOS/sim
ulimit -f 300000        # tope de ~300 MB por archivo
"$AQUI/lanzar_alineado.sh" > $S/lanzar.out 2>&1 & L=$!
trap 'kill -TERM $L 2>/dev/null; wait $L; exit 130' INT TERM   # Ctrl+C cierra también la simulación
sleep 25
source /opt/ros/humble/setup.bash; unset FASTRTPS_DEFAULT_PROFILES_FILE; export ROS_DOMAIN_ID=50 ROS_LOCALHOST_ONLY=1 PYTHONDONTWRITEBYTECODE=1
N=${1:-alineado}
timeout 3000 python3 "$AQUI/mision_alineada.py" "$@" 2> $S/$N.err | tee $S/$N.out
ros2 run nav2_map_server map_saver_cli -f $S/mapa_$N > $S/saver.log 2>&1
kill -TERM $L; wait $L
