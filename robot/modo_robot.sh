#!/bin/bash
# Alterna quién usa el puerto serie del ESP32: la app web o ROS 2.
# Uso: modo_robot.sh estado | ros | web
APP='python /home/jetson/ugv_jetson/app.py'
ROS='lib/ugv_bringup/ugv_'

app_activa() { pgrep -f "$APP" >/dev/null; }
ros_activo() { pgrep -f "$ROS" >/dev/null; }

estado() {
  app_activa && echo "App web: activa" || echo "App web: detenida"
  ros_activo && echo "Nodos ROS del puerto serie: activos" || echo "Nodos ROS del puerto serie: detenidos"
}

# señal WiFi cada 2 s en ~/wifi.csv (el contenedor no puede leerla); una línea sin dBm = sin red
registrar_wifi() {
  pgrep -f 'registro_wifi' >/dev/null && return
  setsid nohup bash -c 'while true; do
    echo "$(TZ=America/Bogota date "+%F %T"),$({ iw dev wlan0 link; iw dev wlan0 station dump; } | awk "/signal:/{print \$2; exit}")"
    sleep 2
  done >> "$HOME/wifi.csv"' registro_wifi >/dev/null 2>&1 < /dev/null &
}

case "$1" in
  estado) estado ;;
  ros)
    if app_activa; then
      pkill -f "$APP"
      for i in $(seq 10); do app_activa || break; sleep 1; done
      app_activa && pkill -9 -f "$APP" && sleep 2
    fi
    app_activa && { echo "No se pudo detener la app web"; exit 1; }
    registrar_wifi
    estado
    echo "Puerto libre. Entra al contenedor: docker exec -it ugv_jetson_ros_humble bash"
    ;;
  web)
    ros_activo && { echo "Cierra primero ROS 2 (Ctrl+C en su terminal)"; exit 1; }
    app_activa && { echo "La app web ya está activa"; exit 0; }
    cd "$HOME" || exit 1
    XDG_RUNTIME_DIR=/run/user/1000 setsid nohup \
      "$HOME/ugv_jetson/ugv-env/bin/python" "$HOME/ugv_jetson/app.py" >> "$HOME/ugv.log" 2>&1 < /dev/null &
    sleep 20
    estado
    ;;
  *) echo "Uso: $0 estado | ros | web"; exit 1 ;;
esac
