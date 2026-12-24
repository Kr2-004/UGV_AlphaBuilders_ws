# Checklist primer encendido – UGV Beast (orugas)

Seguridad
- [ ] Robot **elevado** (orugas sin tocar el suelo) para la primera prueba.
- [ ] Baterías 3S 18650 cargadas y bien orientadas; revisar voltaje (tópico `voltage` o OLED).
- [ ] Alguien con la mano lista para apagar el interruptor.

Conexión y arranque
- [ ] Encender; esperar arranque de la Jetson; conectar por red/SSH o pantalla.
- [ ] `ls /dev/ttyTHS* /dev/ttyACM* /dev/ttyUSB*` → anotar puertos presentes.
- [ ] Confirmar qué corre solo: `ps aux | grep -E "app.py|ros"` y `crontab -l`.
- [ ] Detener `app.py` si corre (`sudo killall -9 python`) para liberar la UART.
- [ ] Usuario en `dialout` (`groups`).
- [ ] Anotar qué trae el kit (LiDAR D500, OAK-D Lite, SSD) – pendiente de confirmar.

Primera prueba de orugas
- [ ] `python3 teleop_orugas.py --port /dev/ttyTHS0 --set-chassis`; si no responde, repetir con `/dev/ttyTHS1`.
- [ ] `w`: ambas orugas avanzan; `s`: retroceden; `a`/`d`: giran en sentidos opuestos; espacio: paran.
- [ ] Soltar teclas → paran solas (<0.5 s). `q` → paran.
- [ ] Si el sentido está invertido o gira al revés: anotar y revisar tipo de chasis (`main`/`module`).
- [ ] Bajar el robot al suelo y repetir con velocidad baja en espacio despejado.

ROS 2 (opcional)
- [ ] `export UGV_MODEL=ugv_beast`; `ros2 run ugv_bringup ugv_driver`; `ros2 topic list` muestra `/cmd_vel`.
- [ ] `ros2 run ugv_tools keyboard_ctrl` mueve el robot igual.
- [ ] Con `ugv_bringup` corriendo: `ros2 topic echo /voltage` y `/odom/odom_raw` dan datos.

Registrar resultados (puerto correcto, sentido de giro, velocidades cómodas) para actualizar este paquete.
