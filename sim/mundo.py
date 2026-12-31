"""Crea mundo.world (la realidad simulada: estructura, muros construidos, escombro y, si el escenario las pide, cadenas de humedad)."""
import json,os,re,math,random
D=os.environ.get('DATOS',os.path.expanduser('~/Alpha_Builders_datos')); SIM=D+'/sim/'
esc=json.load(open(SIM+os.environ.get('ESCENARIO','escenario.json')))
els=json.load(open(os.path.join(D,esc['corte']))); est={x['id']:x['estado'] for x in json.load(open(os.path.join(D,esc['muros'])))}
col=lambda e:e['clase']=='IfcColumn' or bool(re.search('Diafragma|hormigon|Riostra',e['nombre'] or '',re.I)) and 'Resanado' not in (e['nombre'] or '')
def caja(n,x,y,yaw,lx,ly,lz,color='0.6 0.6 0.6 1'):
    g=f'<geometry><box><size>{lx:.3f} {ly:.3f} {lz}</size></box></geometry>'
    return f'<collision name="c{n}"><pose>{x:.3f} {y:.3f} {lz/2} 0 0 {yaw:.4f}</pose>{g}</collision><visual name="v{n}"><pose>{x:.3f} {y:.3f} {lz/2} 0 0 {yaw:.4f}</pose>{g}<material><ambient>{color}</ambient><diffuse>{color}</diffuse></material></visual>'
c=[];n=0
for e in els:
    if not (col(e) or est.get(e['id'])=='presente'): continue
    for x1,y1,x2,y2 in e['segs']:
        L=math.hypot(x2-x1,y2-y1)
        if L<0.02: continue
        n+=1; c.append(caja(n,(x1+x2)/2,(y1+y2)/2,math.atan2(y2-y1,x2-x1),L,0.02,1.0))
if esc.get('cadenas'):   # bajas (15 cm): quedan por debajo del LiDAR
    for e in json.load(open(os.path.join(D,esc['cadenas']))):
        for x1,y1,x2,y2 in e['segs']:
            L=math.hypot(x2-x1,y2-y1)
            if L<0.02: continue
            n+=1; c.append(caja(n,(x1+x2)/2,(y1+y2)/2,math.atan2(y2-y1,x2-x1),L,0.02,0.15,'0.1 0.3 0.9 1'))
random.seed(1); escombro=esc['escombro']; vx,vy,vz=esc['vista']
for x,y in escombro: n+=1; c.append(caja(n,x,y,random.uniform(0,3),random.uniform(.2,.45),random.uniform(.15,.3),0.3,'0.8 0.4 0.1 1'))
for x,y,yaw,lx,ly,lz in esc.get('obstaculos',[]): n+=1; c.append(caja(n,x,y,yaw,lx,ly,lz,'0.6 0.2 0.6 1'))
piso='<include><uri>model://ground_plane</uri></include>'
huecos=esc.get('huecos',[])   # [x, y, ancho, largo]: el piso se arma por piezas, con un fondo 0,5 m más abajo
if huecos:
    p=[v for e in els for s in e['segs'] for v in ((s[0],s[1]),(s[2],s[3]))]
    xs=sorted({min(v[0] for v in p)-4,max(v[0] for v in p)+4,*[h[0]+k*h[2]/2 for h in huecos for k in (-1,1)]})
    ys=sorted({min(v[1] for v in p)-4,max(v[1] for v in p)+4,*[h[1]+k*h[3]/2 for h in huecos for k in (-1,1)]})
    def losa(i,x1,x2,y1,y2,z,color):
        g=f'<geometry><box><size>{x2-x1:.3f} {y2-y1:.3f} 0.05</size></box></geometry>'; q=f'<pose>{(x1+x2)/2:.3f} {(y1+y2)/2:.3f} {z-0.025} 0 0 0</pose>'
        return f'<collision name="p{i}">{q}{g}</collision><visual name="p{i}">{q}{g}<material><ambient>{color}</ambient><diffuse>{color}</diffuse></material></visual>'
    l=[losa('fondo',xs[0],xs[-1],ys[0],ys[-1],-0.5,'0.15 0.1 0.1 1')]
    for i,(x1,x2) in enumerate(zip(xs,xs[1:])):
        for j,(y1,y2) in enumerate(zip(ys,ys[1:])):
            cx,cy=(x1+x2)/2,(y1+y2)/2
            if not any(abs(cx-h[0])<h[2]/2 and abs(cy-h[1])<h[3]/2 for h in huecos): l.append(losa(f'{i}_{j}',x1,x2,y1,y2,0.0,'0.75 0.73 0.7 1'))
    piso=f'<model name="piso"><static>true</static><link name="l">{"".join(l)}</link></model>'
open(SIM+'mundo.world','w').write(f'''<?xml version="1.0"?><sdf version="1.6"><world name="piso4">
{piso}<include><uri>model://sun</uri></include><gui><camera name="v"><pose>{vx} {vy} {vz} 0 1.5707 1.5707</pose></camera></gui>
<model name="muros"><static>true</static><link name="l">{''.join(c)}</link></model></world></sdf>''')
print('cajas',n)
