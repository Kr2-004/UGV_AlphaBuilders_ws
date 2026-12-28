#!/bin/bash
# Comandos del PC para la obra. Uso: pc.sh <acción>   (IP del robot en ROBOT_IP)
#   actualizar  git pull en el robot                hora      pone en hora el robot
#   ver P01   baja las fotos del punto y las abre
#   mapa      SLAM + RViz                       guardar_mapa
#   rearmar   permitir movimiento (antes del teleop)
#   teleop    mover el robot con el teclado     traer     baja los datos del robot
#   orden X.json  envía una orden de misión     recibir X.json  copia y verifica la misión
# sin ROBOT_IP: si el PC está en el hotspot AccessPopup usa 192.168.50.5; si no, la IP en GERENCIA
if [ -z "$ROBOT_IP" ]; then
  ip -4 -o addr | grep -q ' 192\.168\.50\.' && ROBOT_IP=192.168.50.5 || ROBOT_IP=192.168.113.57
fi
echo "Robot: $ROBOT_IP"
DIR="$(cd "$(dirname "$0")" && pwd)"
DATOS="$HOME/Alpha_Builders_datos/$(date +%F)"
source /opt/ros/humble/setup.bash

# descubrimiento directo hacia la IP del robot
export FASTRTPS_DEFAULT_PROFILES_FILE=/tmp/fastdds_obra_$ROBOT_IP.xml
sed "s/192\.168\.113\.57/$ROBOT_IP/" "$DIR/fastdds_robot.xml" > "$FASTRTPS_DEFAULT_PROFILES_FILE"

REPO=UGV_AlphaBuilders_ws          # clon en la carpeta personal del robot
OBRA=$REPO/robot

case "$1" in
  actualizar) ssh jetson@"$ROBOT_IP" git -C $REPO pull --ff-only ;;
  hora)  # sin internet el robot arranca en 1970: se le pone la hora del PC (pide la clave)
    ssh -t jetson@"$ROBOT_IP" "sudo date -s @$(date +%s) >/dev/null && date" ;;
  ver)
    [ -n "$2" ] || { echo "Uso: pc.sh ver P01"; exit 1; }
    mkdir -p "$DATOS/datos" && rsync -a jetson@"$ROBOT_IP":"$OBRA"/datos/ "$DATOS/datos/" || exit 1
    CARPETA=$(ls -dt "$DATOS"/datos/*/"$2" 2>/dev/null | head -1)
    [ -n "$CARPETA" ] || { echo "No hay capturas de $2"; exit 1; }
    ls "$CARPETA"; xdg-open "$CARPETA" ;;
  mapa)
    # en su propio grupo, para cerrar también el nodo que lanza
    setsid ros2 launch slam_toolbox online_async_launch.py use_sim_time:=false &
    SLAM=$!
    cerrar() { kill -INT -- -$SLAM 2>/dev/null; sleep 3; kill -KILL -- -$SLAM 2>/dev/null; }
    trap cerrar EXIT
    trap 'exit 0' INT TERM HUP
    rviz2 -d "$DIR/mapa.rviz" ;;
  guardar_mapa)
    # con nombre de misión queda junto a sus fotos y sale en el informe
    if [ -n "$2" ]; then SALIDA="$DATOS/datos/$2/mapa"; else SALIDA="$DATOS/mapa_$(date +%H%M%S)"; fi
    mkdir -p "$(dirname "$SALIDA")" && ros2 run nav2_map_server map_saver_cli -f "$SALIDA" ;;
  rearmar)  # el robot arranca bloqueado y se bloquea si pierde el LiDAR
    ros2 service call /ugv/rearmar std_srvs/srv/Trigger ;;
  teleop)
    echo "i adelante, coma atrás, j/l girar, k PARAR. Mantener la tecla. Ctrl+C sale."
    exec ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -p speed:=0.15 -p turn:=1.5 ;;
  orden)
    [ -f "$2" ] || { echo "Uso: pc.sh orden orden.json"; exit 1; }
    scp "$2" jetson@"$ROBOT_IP":"$OBRA"/orden.json ;;
  recibir)  # se puede correr durante la misión; si se cae el WiFi reintenta
    [ -f "$2" ] || { echo "Uso: pc.sh recibir orden.json"; exit 1; }
    MISION=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["mission_id"])' "$2") || exit 1
    DESTINO="$DATOS/datos/$MISION"; mkdir -p "$DESTINO"
    CSV="$DESTINO/transferencias.csv"
    [ -f "$CSV" ] || echo "punto,hora,segundos,bytes,integro" > "$CSV"
    declare -A HECHO
    while true; do
      # primero el estado y la lista de puntos terminados, después sus archivos
      LISTA=$(ssh -o ConnectTimeout=5 jetson@"$ROBOT_IP" "cd $OBRA/datos/$MISION 2>/dev/null && ls */manifiesto.sha256 2>/dev/null; true")         || { echo "Sin conexión; reintento en 5 s"; sleep 5; continue; }
      for M in $LISTA; do
        P=${M%/*}
        HUELLA=$(ssh -o ConnectTimeout=5 jetson@"$ROBOT_IP" "sha256sum $OBRA/datos/$MISION/$M") || continue
        [ "${HECHO[$P]}" = "${HUELLA%% *}" ] && continue
        T0=$(date +%s.%N)
        rsync -a --partial --timeout=20 jetson@"$ROBOT_IP":"$OBRA"/datos/"$MISION/$P" "$DESTINO/" || continue
        SEG=$(echo "$(date +%s.%N) - $T0" | bc)
        if (cd "$DESTINO/$P" && sha256sum --quiet -c manifiesto.sha256); then
          HECHO[$P]=${HUELLA%% *}
          echo "$P,$(date +%T),$SEG,$(du -sb "$DESTINO/$P" | cut -f1),si" >> "$CSV"
          echo "$P recibido e íntegro en $SEG s"
        fi
      done
      rsync -a --timeout=20 jetson@"$ROBOT_IP":"$OBRA"/datos/"$MISION"/mision.json "$DESTINO/" 2>/dev/null
      if [ -f "$DESTINO/mision.json" ] && ! grep -q '"estado": "en curso"' "$DESTINO/mision.json"; then
        # termina cuando cada punto registrado en la misión ya está verificado
        FALTAN=0
        for P in $(python3 -c 'import json,sys; print(*[p["point_id"] for p in json.load(open(sys.argv[1]))["puntos"]])' "$DESTINO/mision.json"); do
          [ -n "${HECHO[$P]}" ] || FALTAN=1
        done
        [ $FALTAN = 0 ] && break
      fi
      sleep 3
    done
    grep '"estado"' "$DESTINO/mision.json"; echo "Misión en $DESTINO" ;;
  traer) mkdir -p "$DATOS" && scp -r jetson@"$ROBOT_IP":"$OBRA"/datos jetson@"$ROBOT_IP":"$OBRA"/logs "$DATOS"/ ;;
  *) sed -n '2,8p' "$0"; exit 1 ;;
esac
