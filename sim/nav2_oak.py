"""Crea nav2_oak.yaml: nav2.yaml más una capa aparte para la OAK-D."""
import copy,os,sys,yaml
AQUI=os.path.dirname(os.path.abspath(__file__))
c=yaml.safe_load(open(AQUI+'/nav2.yaml'))
capa={'plugin':'nav2_costmap_2d::ObstacleLayer','enabled':True,'observation_sources':'oak',
      'oak':{'topic':'/oak/points','data_type':'PointCloud2','marking':True,
             'clearing':False,        # si borrara, al mirar por encima de una cadena la quitaría del mapa
             'min_obstacle_height':0.04,'max_obstacle_height':0.5,'obstacle_max_range':2.0}}
for n in ('local_costmap','global_costmap'):
    p=c[n][n]['ros__parameters']; p['oak_layer']=copy.deepcopy(capa); p['plugins'].insert(p['plugins'].index('inflation_layer'),'oak_layer')
yaml.safe_dump(c,open(sys.argv[1],'w'))
