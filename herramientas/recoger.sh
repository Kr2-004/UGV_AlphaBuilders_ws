#!/bin/bash
# Trae del robot los parches, los commits base y la configuración del sistema. Solo lee del robot.
# Uso: herramientas/recoger.sh [carpeta de salida]     (IP del robot en ROBOT_IP)
set -e
ROBOT_IP=${ROBOT_IP:-192.168.113.57}
OUT=${1:-"$(cd "$(dirname "$0")/.." && pwd)"}
R() { ssh jetson@"$ROBOT_IP" "$@"; }
OUT="$OUT/fabrica"
mkdir -p "$OUT"/{parches,sistema}
{
  echo "# Repo de terceros, URL y commit sobre el que se aplica su parche"
  for r in ugv_ws ugv_jetson; do
    R "echo $r \$(git -C $r remote get-url origin) \$(git -C $r rev-parse HEAD)"
  done
} > "$OUT/base.txt"
# fileMode=false deja fuera los cambios que son solo de permisos
for r in ugv_ws ugv_jetson; do
  R "git -C $r -c core.fileMode=false diff --binary -- . ':(exclude)*.pyc'" > "$OUT/parches/$r.patch"
done
R "cat /etc/udev/rules.d/99-ugv-camara.rules" > "$OUT/sistema/99-ugv-camara.rules"
R "cat /etc/udev/rules.d/99-ugv-lidar.rules" > "$OUT/sistema/99-ugv-lidar.rules"
R "cat /etc/systemd/system/ugv_jupyter.service" > "$OUT/sistema/ugv_jupyter.service"
R "crontab -l | grep -v '^#'" > "$OUT/sistema/crontab.txt"
echo "Recogido en $OUT"
