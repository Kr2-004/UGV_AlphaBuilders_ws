"""Como mision.py, pero acomodando el mapa sobre el plano mientras avanza. Con 'sin-alinear' solo mide."""
import json,math,os,sys,rclpy,numpy as np
from rclpy.parameter import Parameter
from rclpy.qos import QoSProfile,DurabilityPolicy
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Odometry,OccupancyGrid
from nav2_simple_commander.robot_navigator import BasicNavigator,TaskResult
from tf2_ros import Buffer,TransformListener
from alinear import Plano,al_plano,al_mapa
D=os.environ.get('DATOS',os.path.expanduser('~/Alpha_Builders_datos')); SIM=D+'/sim/'
esc=json.load(open(SIM+os.environ.get('ESCENARIO','escenario.json'))); PUNTOS=esc['puntos']
ALINEAR='sin-alinear' not in sys.argv
plano=Plano(os.path.join(D,esc['corte'])); T=np.zeros(3)
rclpy.init(); nav=BasicNavigator(); nav.set_parameters([Parameter('use_sim_time',value=True)])
buf=Buffer(); TransformListener(buf,nav); dato={'mapa':None,'real':None}
def mapa(m):
    g=np.array(m.data).reshape(m.info.height,m.info.width); r,c=np.nonzero(g>50); o=m.info.origin.position
    dato['mapa']=np.c_[o.x+(c+.5)*m.info.resolution, o.y+(r+.5)*m.info.resolution]
nav.create_subscription(OccupancyGrid,'/map',mapa,QoSProfile(depth=1,durability=DurabilityPolicy.TRANSIENT_LOCAL))
nav.create_subscription(Odometry,'/odom_real',lambda m:dato.update(real=np.array([m.pose.pose.position.x,m.pose.pose.position.y])),20)
def robot():   # posición según el SLAM, en coordenadas del mapa
    try: t=buf.lookup_transform('map','base_footprint',rclpy.time.Time()).transform.translation; return np.array([t.x,t.y])
    except Exception: return None
def ahora(): return nav.get_clock().now().nanoseconds/1e9
nav._waitForNodeToActivate('bt_navigator')
while robot() is None or dato['mapa'] is None or dato['real'] is None: rclpy.spin_once(nav,timeout_sec=0.5)
def alinear():
    global T
    p=robot()
    if ALINEAR and p is not None: T,_=plano.ajustar(T,dato['mapa'],p)
def error_ubicacion(): return float(np.linalg.norm(al_plano(T,robot()[None])[0]-dato['real']))
def enviar(q):
    p=PoseStamped(); p.header.frame_id='map'; p.pose.position.x,p.pose.position.y=float(q[0]),float(q[1]); p.pose.orientation.w=1.0; nav.goToPose(p)
print('alineación:',('activada' if ALINEAR else 'DESACTIVADA'),flush=True)
errores=[]; historia=open(SIM+'ubicacion.jsonl','w')
def anotar(n):   # error de ubicación a lo largo del recorrido
    if robot() is not None: historia.write(json.dumps([n,ahora(),*dato['real'],error_ubicacion(),*T])+'\n'); historia.flush()
for nombre,x,y in PUNTOS:
    meta=np.array([x,y]); alinear(); destino=al_mapa(T,meta[None])[0]; ini=ult=ahora(); enviar(destino); cancelado=False
    while not nav.isTaskComplete():
        if ahora()-ult>4:
            ult=ahora(); alinear(); anotar(nombre); nuevo=al_mapa(T,meta[None])[0]
            if np.linalg.norm(nuevo-destino)>0.25: destino=nuevo; enviar(destino)   # el destino se corrigió
        if ahora()-ini>180: nav.cancelTask(); cancelado=True; break
    ok=nav.getResult()==TaskResult.SUCCEEDED and not cancelado
    real=float(np.linalg.norm(dato['real']-meta)); errores.append(real)
    print(f'{nombre:18s} {"llegó" if ok else "NO LLEGÓ"}  {ahora()-ini:4.0f} s | quedó de verdad a {real:.2f} m | error de ubicación {error_ubicacion():.2f} m',flush=True)
print('RESUMEN: a menos de 0,5 m del punto real: %d de %d; mediana %.2f m'%(sum(e<0.5 for e in errores),len(errores),np.median(errores)))
print('FIN',flush=True)
