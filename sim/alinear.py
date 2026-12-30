"""Acomoda el mapa del SLAM sobre el plano (IFC completo, sin saber qué muros faltan).

T = [tx, ty, giro]: punto_del_plano = rot(giro)·punto_del_mapa + (tx, ty).
"""
import json,re,numpy as np
from scipy.ndimage import distance_transform_edt
C=0.02
rot=lambda g:np.array([[np.cos(g),-np.sin(g)],[np.sin(g),np.cos(g)]])
def al_plano(T,P): return P@rot(T[2]).T+T[:2]
def al_mapa(T,Q): return (Q-T[:2])@rot(T[2])

class Plano:
    def __init__(self,ruta_corte):
        els=json.load(open(ruta_corte))
        muro=lambda e:e['clase']=='IfcColumn' or bool(re.search('Bloque|Diafragma|hormigon|Riostra',e['nombre'] or '',re.I)) and 'Resanado' not in (e['nombre'] or '')
        ref=np.vstack([np.c_[np.linspace(a,c,n),np.linspace(b,d,n)] for e in els if muro(e) for a,b,c,d in e['segs']
                       for n in [max(int(np.hypot(c-a,d-b)/C),2)]])
        self.lo=ref.min(0)-6; self.n=((ref.max(0)+6-self.lo)/C).astype(int)+1
        libre=np.ones((self.n[1],self.n[0])); i=((ref-self.lo)/C).astype(int); libre[i[:,1],i[:,0]]=0
        self.cerca=np.exp(-(distance_transform_edt(libre)*C/.08)**2)

    def puntaje(self,Q):
        i=((Q-self.lo)/C).astype(int); np.clip(i,0,self.n-1,out=i)
        return self.cerca[i[:,1],i[:,0]].mean()

    def ajustar(self,T,ocupadas,robot,radio=5.0):
        """ocupadas y robot en coordenadas del mapa. Devuelve (T, cambiado)."""
        W=ocupadas[np.hypot(*(ocupadas-robot).T)<radio]
        if len(W)<120: return T,False
        Q=al_plano(T,W[::max(len(W)//1500,1)]); c=al_plano(T,robot[None])[0]
        mover=lambda q:(Q-c)@rot(np.radians(q[0])).T+c+q[1:]
        base=self.puntaje(Q)
        mejor=max((np.array([g,x,y]) for g in range(-8,9,2) for x in np.arange(-.6,.61,.1) for y in np.arange(-.6,.61,.1)),
                  key=lambda q:self.puntaje(mover(q)))
        val=self.puntaje(mover(mejor))
        for pa,pt in ((1,.05),(.5,.02),(.2,.01)):
            sigue=True
            while sigue:
                sigue=False
                for d in ([pa,0,0],[-pa,0,0],[0,pt,0],[0,-pt,0],[0,0,pt],[0,0,-pt]):
                    v=self.puntaje(mover(mejor+d))
                    if v>val+1e-9: mejor,val=mejor+d,v; sigue=True
        if val<max(base*1.08,0.25): return T,False
        g=np.radians(mejor[0])
        return np.array([*(rot(g)@(T[:2]-c)+c+mejor[1:]),T[2]+g]),True
