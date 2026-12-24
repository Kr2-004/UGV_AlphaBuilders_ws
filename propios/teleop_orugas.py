#!/usr/bin/env python3
"""Teleop minimo de orugas para Waveshare UGV Beast (SIN ROS, solo pyserial).

Envia JSON por UART al ESP32 (controlador de bajo nivel), igual que
ugv_jetson/base_ctrl.py:  {"T":1,"L":<m/s>,"R":<m/s>}  (L=oruga izq, R=oruga der).
Los comandos expiran solos en el ESP32 si no se reciben nuevos (heartbeat),
por eso se reenvia la orden a 10 Hz mientras hay tecla activa.

Uso:
  python3 teleop_orugas.py --dry-run                 # sin robot: solo imprime JSON
  python3 teleop_orugas.py --port /dev/ttyTHS0       # robot real (verificar puerto!)
Teclas: w adelante | s atras | a giro izq | d giro der | ESPACIO parar | q salir
"""
import argparse, json, select, sys, termios, time, tty

SPEED = 0.2      # m/s, valor usado en el tutorial de Waveshare (tutorial_en/02)
TURN = 0.2       # m/s diferencial para giro sobre su eje
HOLD = 0.4       # s: sin tecla nueva -> parar (el terminal no avisa al soltar)
PERIOD = 0.1     # 10 Hz

KEYS = {'w': (SPEED, SPEED), 's': (-SPEED, -SPEED),
        'a': (-TURN, TURN), 'd': (TURN, -TURN)}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', default='/dev/ttyTHS0')
    ap.add_argument('--baud', type=int, default=115200)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--set-chassis', action='store_true',
                    help='envia {"T":900,"main":3,"module":0} (UGV Beast oruga) al inicio')
    a = ap.parse_args()

    ser = None
    if not a.dry_run:
        import serial
        ser = serial.Serial(a.port, a.baud, timeout=1)

    def send(d):
        line = json.dumps(d, separators=(',', ':'))
        if ser: ser.write((line + '\n').encode())
        else: print('[dry-run]', line, end='\r\n')

    if a.set_chassis:
        send({"T": 900, "main": 3, "module": 0})
        time.sleep(0.5)

    old = termios.tcgetattr(sys.stdin)
    cmd, last_key = (0.0, 0.0), 0.0
    print(__doc__.split('Teclas:')[1].strip(), end='\r\n')
    try:
        tty.setcbreak(sys.stdin.fileno())
        while True:
            if select.select([sys.stdin], [], [], PERIOD)[0]:
                k = sys.stdin.read(1).lower()
                if k == 'q': break
                if k == ' ': cmd = (0.0, 0.0)
                elif k in KEYS: cmd, last_key = KEYS[k], time.monotonic()
            if cmd != (0.0, 0.0) and time.monotonic() - last_key > HOLD:
                cmd = (0.0, 0.0)
            send({"T": 1, "L": cmd[0], "R": cmd[1]})
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)
        for _ in range(3):
            send({"T": 1, "L": 0, "R": 0})
            time.sleep(0.05)
        if ser: ser.close()

if __name__ == '__main__':
    main()
