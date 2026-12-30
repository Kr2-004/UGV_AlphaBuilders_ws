# Simulación de navegación (Gazebo, RViz, SLAM y Nav2)

Los muros, puntos y coordenadas de la obra **no están en este repo** (es público). Se leen de `~/Alpha_Builders_datos/`:

- `sim/escenario.json`: arranque, puntos, escombro, vista de la cámara y rutas de los datos (ver `escenario.ejemplo.json`).
- Corte del modelo IFC (muros y columnas como segmentos) y lista de muros construidos.

Para otro recorrido: `ESCENARIO=otro.json ./probar.sh` (archivo en la misma carpeta).

Requiere ROS 2 Humble con Nav2, slam_toolbox, Gazebo Classic y el paquete `ugv_gazebo` de Waveshare (`UGV_WS`, por defecto `~/Alpha_Builders/ugv_ws`).

    ./probar.sh      # abre Gazebo y RViz, recorre los puntos y guarda el mapa
    ./lanzar.sh      # solo la simulación; destinos a mano con "Nav2 Goal" en RViz

## Con errores de obra y alineación con el plano

    ./probar_alineado.sh               # corrige los destinos acomodando el mapa sobre el plano
    ./probar_alineado.sh sin-alinear   # mismos errores, sin corregir (para comparar)

`probar.sh` sigue siendo el caso ideal.

## Modelo y límites

Del modelo de Waveshare se usa una copia con el LiDAR de 270° y 8 m, movimiento plano y una caja de colisión.

Límites: sin huecos ni personas; el error de odometría es una aproximación (factor fijo de distancia y giro).
