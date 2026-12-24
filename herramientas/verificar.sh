#!/bin/bash
# ¿Hay algo en el robot que no esté en este repo? Solo lee del robot.
# Uso: herramientas/verificar.sh     (IP del robot en ROBOT_IP)
export ROBOT_IP=${ROBOT_IP:-192.168.113.57}
REPO="$(cd "$(dirname "$0")/.." && pwd)"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
"$REPO/herramientas/recoger.sh" "$TMP" >/dev/null || { echo "No se pudo leer el robot"; exit 2; }
CAMBIOS=0
diff -u "$REPO/fabrica/base.txt" "$TMP/fabrica/base.txt" || CAMBIOS=1
for d in parches sistema; do diff -ru "$REPO/fabrica/$d" "$TMP/fabrica/$d" || CAMBIOS=1; done

# el clon del robot: sin cambios locales y en el mismo commit que GitHub
CLON=$(ssh jetson@"$ROBOT_IP" 'git -C UGV_AlphaBuilders_ws status --porcelain; git -C UGV_AlphaBuilders_ws rev-parse HEAD') || exit 2
SUCIO=$(sed '$d' <<< "$CLON")
[ -n "$SUCIO" ] && { echo "SIN SUBIR en el clon del robot:"; echo "$SUCIO"; CAMBIOS=1; }
MAIN=$(git -C "$REPO" ls-remote origin refs/heads/main | cut -f1)
[ "$(tail -1 <<< "$CLON")" = "$MAIN" ] || { echo "El clon del robot no está al día: falta git pull."; CAMBIOS=1; }

# scripts sueltos en la carpeta personal del robot
SUELTOS=$(ssh jetson@"$ROBOT_IP" 'find . -maxdepth 1 -type f \( -name "*.py" -o -name "*.sh" \)') || exit 2
[ -n "$SUELTOS" ] && { echo "SIN REGISTRAR, fuera del repo:"; echo "$SUELTOS"; CAMBIOS=1; }

[ $CAMBIOS = 0 ] && echo "Todo lo revisado del robot está en el repo."
exit $CAMBIOS
