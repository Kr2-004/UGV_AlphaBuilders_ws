"""Envia UN cmd_vel y mide cuando paran las orugas. ORUGAS LEVANTADAS."""
import time
import rclpy
from geometry_msgs.msg import Twist
from std_msgs.msg import Float32MultiArray

rclpy.init()
n = rclpy.create_node('parada_ros')
ultimo, cambios = [None], []

def odom(m):
    v = tuple(m.data)
    if ultimo[0] is not None and v != ultimo[0]:
        cambios.append(time.monotonic())
    ultimo[0] = v

n.create_subscription(Float32MultiArray, '/odom/odom_raw', odom, 10)
pub = n.create_publisher(Twist, '/cmd_vel', 10)

def esperar(seg):
    fin = time.monotonic() + seg
    while time.monotonic() < fin:
        rclpy.spin_once(n, timeout_sec=0.05)

try:
    esperar(5)
    if ultimo[0] is None or pub.get_subscription_count() == 0:
        raise SystemExit("ROS 2 no esta listo: revisa que el launch este corriendo")
    input("Mano en el interruptor y pulsa Enter...")
    esperar(0.5)
    cambios.clear()
    msg = Twist()
    msg.linear.x = 0.1
    t0 = time.monotonic()
    pub.publish(msg)
    esperar(8)
    if not cambios:
        print("No se detecto movimiento. Anota lo que viste.")
    elif cambios[-1] - t0 > 7.0:
        print("NO SE DETUVO SOLO en 8 s")
    else:
        print(f"Se detuvo solo a los {cambios[-1] - t0:.1f} s")
finally:
    for _ in range(5):
        pub.publish(Twist())
        esperar(0.1)
