#!/bin/bash
# Prueba continua con todos los sensores. Correr en la Jetson (no en el contenedor).
# Uso: nohup ./prueba_usb.sh [minutos] &    Junto a él debe estar prueba_usb.py.
MIN=${1:-60}
DIR="$(cd "$(dirname "$0")" && pwd)"
C=ugv_jetson_ros_humble
ROBOT=/home/ws/UGV_AlphaBuilders_ws/robot
MISION=USB-$(date -u +%Y%m%dT%H%M%SZ)
OUT="$DIR/$MISION"
mkdir -p "$OUT"
~/modo_robot.sh ros > "$OUT/modo.log" 2>&1 || exit 1
cat /proc/sys/kernel/random/boot_id > "$OUT/boot_id.txt"
lsusb -t > "$OUT/usb_antes.txt"
tegrastats --interval 5000 --logfile "$OUT/tegrastats.log" &
TEGRA=$!
docker cp "$DIR/prueba_usb.py" $C:/tmp/prueba_usb.py
docker exec -d $C bash -c "$ROBOT/iniciar_robot.sh > /tmp/vigilante_consola.log 2>&1"
cerrar() {
  docker exec $C pkill -INT -f vigilante.py
  sleep 20
  docker exec $C pkill -f prueba_usb.py
  kill $TEGRA
  lsusb -t > "$OUT/usb_despues.txt"
  docker exec $C dmesg | grep -iE 'usb .*(disconnect|reset|new)|over-?current|under-?volt|throttl' > "$OUT/kernel_usb.txt"
  LOG=$(docker exec $C bash -c "ls -td $ROBOT/logs/*/ | head -1")
  docker cp "$C:${LOG}fallos.log" "$OUT/fallos.log"
  echo "registros del vigilante: $LOG" >> "$OUT/modo.log"
  ~/modo_robot.sh web >> "$OUT/modo.log" 2>&1
  echo TERMINADA >> "$OUT/capturas.log"
}
trap cerrar EXIT
sleep 10
docker exec $C bash -c "source /opt/ros/humble/setup.bash; source /home/ws/ugv_ws/install/setup.bash; python3 -u /tmp/prueba_usb.py $MIN $MISION" > "$OUT/capturas.log" 2>&1
