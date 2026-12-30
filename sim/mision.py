"""Recorre puntos tomados del plano IFC (coordenadas del edificio). El mapa del SLAM nace en el punto de arranque."""
import json,math,os,sys,time,rclpy
from rclpy.parameter import Parameter
from geometry_msgs.msg import PoseStamped
from nav2_simple_commander.robot_navigator import BasicNavigator,TaskResult
from tf2_ros import Buffer,TransformListener
SIM=os.environ.get('DATOS',os.path.expanduser('~/Alpha_Builders_datos'))+'/sim/'
esc=json.load(open(SIM+os.environ.get('ESCENARIO','escenario.json'))); INI=esc['inicio']; PUNTOS=esc['puntos']
rclpy.init(); nav=BasicNavigator(); nav.set_parameters([Parameter('use_sim_time',value=True)])
buf=Buffer(); TransformListener(buf,nav)
nav._waitForNodeToActivate('bt_navigator')
def yaw(q): return 2*math.atan2(q.z,q.w)
while True:   # donde quedo el arranque en el mapa del SLAM
    rclpy.spin_once(nav,timeout_sec=0.5)
    try: t0=buf.lookup_transform('map','base_footprint',rclpy.time.Time()).transform; break
    except Exception: pass
giro=yaw(t0.rotation)-INI[2]
def a_mapa(x,y):
    dx,dy=x-INI[0],y-INI[1]; c,s=math.cos(giro),math.sin(giro); return t0.translation.x+c*dx-s*dy, t0.translation.y+s*dx+c*dy
print('arranque en el mapa: %.2f %.2f'%(t0.translation.x,t0.translation.y),flush=True)
from nav_msgs.msg import Path as Ruta
from geometry_msgs.msg import Twist
reg=open(SIM+'trayectoria.jsonl','w'); ult={'ruta':[],'cmd':(0,0)}
nav.create_subscription(Ruta,'/plan',lambda m:ult.update(ruta=[(q.pose.position.x,q.pose.position.y) for q in m.poses]),10)
nav.create_subscription(Twist,'/cmd_vel',lambda m:ult.update(cmd=(m.linear.x,m.angular.z)),10)
ultimo=[0.0]
def anotar(n):
    if time.monotonic()-ultimo[0]<0.5: return   # como maximo 2 registros por segundo
    ultimo[0]=time.monotonic()
    try: t=buf.lookup_transform('map','base_footprint',rclpy.time.Time()).transform
    except Exception: return
    reg.write(json.dumps([n,nav.get_clock().now().nanoseconds/1e9,t.translation.x,t.translation.y,yaw(t.rotation),ult['cmd'],ult['ruta'][::4]])+'\n'); reg.flush()
if len(sys.argv)>1: PUNTOS=[p for p in PUNTOS if p[0] in sys.argv[1:]]
for nombre,x,y in PUNTOS:
    cancelado=False; p=PoseStamped(); p.header.frame_id='map'; p.pose.position.x,p.pose.position.y=a_mapa(x,y); p.pose.orientation.w=1.0
    ini=nav.get_clock().now(); nav.goToPose(p); reloj=time.time()
    while not nav.isTaskComplete():
        anotar(nombre)
        if (nav.get_clock().now()-ini).nanoseconds>150e9 or time.time()-reloj>400: nav.cancelTask(); cancelado=True; break
    r=nav.getResult(); seg=(nav.get_clock().now()-ini).nanoseconds/1e9
    try:
        t=buf.lookup_transform('map','base_footprint',rclpy.time.Time()).transform.translation
        falta=math.hypot(t.x-p.pose.position.x,t.y-p.pose.position.y)
    except Exception: falta=float('nan')
    print(f'{nombre:18s} {"LLEGO" if r==TaskResult.SUCCEEDED and not cancelado else "NO LLEGO"}  {seg:5.0f} s  a {falta:.2f} m del punto',flush=True)
print('FIN',flush=True)
