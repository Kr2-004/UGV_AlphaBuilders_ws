#!/bin/bash
# ¿Hay algo en el robot que no esté en este repo? Solo lee del robot.
# Uso: herramientas/verificar.sh     (IP del robot en ROBOT_IP)
export ROBOT_IP=${ROBOT_IP:-192.168.113.57}
REPO="$(cd "$(dirname "$0")/.." && pwd)"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
"$REPO/herramientas/recoger.sh" "$TMP" >/dev/null || { echo "No se pudo leer el robot"; exit 2; }
CAMBIOS=0
diff -u "$REPO/base.txt" "$TMP/base.txt" || CAMBIOS=1
for d in parches sistema; do diff -ru "$REPO/$d" "$TMP/$d" || CAMBIOS=1; done

# scripts propios: cada archivo del robot debe existir igual en el repo
LISTA=$(ssh jetson@"$ROBOT_IP" 'sha256sum obra/*.py obra/*.sh modo_robot.sh *.py') || exit 2
while read -r huella archivo; do
  nombre=${archivo##*/}
  case "$archivo" in
    obra/*) local_=$REPO/propios/$archivo ;;
    modo_robot.sh) local_=$REPO/propios/jetson/$nombre ;;
    *) local_=$REPO/propios/jetson/pruebas/$nombre ;;
  esac
  if [ ! -f "$local_" ]; then echo "SIN REGISTRAR: $archivo"; CAMBIOS=1
  elif [ "$(sha256sum < "$local_" | cut -d' ' -f1)" != "$huella" ]; then echo "DISTINTO: $archivo"; CAMBIOS=1
  fi
done <<< "$LISTA"
[ $CAMBIOS = 0 ] && echo "Todo lo del robot está en el repo."
exit $CAMBIOS
