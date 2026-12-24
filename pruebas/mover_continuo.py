"""Envia cmd_vel continuo (10 Hz) hasta 20 s. ORUGAS LEVANTADAS."""
import time
import rclpy
from geometry_msgs.msg import Twist

rclpy.init()
n = rclpy.create_node('mover_continuo')
pub = n.create_publisher(Twist, '/cmd_vel', 10)
fin = time.monotonic() + 5
while pub.get_subscription_count() == 0:
    if time.monotonic() > fin:
        raise SystemExit("ROS 2 no esta listo: revisa que el launch este corriendo")
    rclpy.spin_once(n, timeout_sec=0.1)

input("Mano en el interruptor y pulsa Enter...")
msg = Twist()
msg.linear.x = 0.1
t0 = time.monotonic()
try:
    while time.monotonic() - t0 < 20:
        pub.publish(msg)
        print(f"\renviando... {time.monotonic() - t0:4.1f} s", end="", flush=True)
        time.sleep(0.1)
finally:
    for _ in range(5):
        pub.publish(Twist())
        time.sleep(0.1)
    print("\nfin")
