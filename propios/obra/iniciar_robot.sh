#!/bin/bash
# Enciende todo para la inspección y reinicia lo que se caiga. Correr DENTRO del contenedor. Ctrl+C apaga todo.
# Antes, en la Jetson: ~/UGV_AlphaBuilders_ws/propios/jetson/modo_robot.sh ros
DIR="$(cd "$(dirname "$0")" && pwd)"
LOG="$DIR/logs/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$LOG"
source /opt/ros/humble/setup.bash
source /home/ws/ugv_ws/install/setup.bash
export UGV_MODEL=ugv_beast LDLIDAR_MODEL=ld19
echo "Encendiendo (unos 30 s). Deja esta terminal abierta. Registros en $LOG"
exec python3 "$DIR/vigilante.py" "$LOG"
