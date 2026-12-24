"""Render the tag one light at a time, so that the page can turn each room on and off by itself, and once close up.

    python tools/landing/light.py [width] [samples] [names]      into out/landing (about 25 minutes on two cores)
"""
import json, math, os, sys
import bpy, tag
from kit import WORK, render
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view as wc
W=int(sys.argv[1]) if len(sys.argv)>1 else 2160; SPP=int(sys.argv[2]) if len(sys.argv)>2 else 32; only=sys.argv[3].split(',') if len(sys.argv)>3 else None
tag.build(); s=bpy.context.scene; s.render.film_transparent=True; D=WORK+"/"; os.makedirs(D,exist_ok=True); s.render.resolution_x=W; s.render.resolution_y=W*9//16; bpy.context.view_layer.update()
suns=[o for o in bpy.data.objects if o.type=='LIGHT' and o.data.type in('SUN','AREA')]; full={o:o.data.energy for o in suns}; bg=s.world.node_tree.nodes["Background"].inputs[1]; amb=bg.default_value
rig=bpy.data.objects["rig"]
def region(x0,x1,y0,y1,z0,z1):
    P=[wc(s,s.camera,rig.matrix_world@Vector((x,y,z))) for x in(x0,x1) for y in(y0,y1) for z in(z0,z1)]; w,h=W,W*9//16
    f=lambda v,n,r:r(v*n)/n; return (f(min(p.x for p in P),w,math.floor),f(max(p.x for p in P),w,math.ceil),f(min(p.y for p in P),h,math.floor),f(max(p.y for p in P),h,math.ceil))
MAIN=(.5,1.0,0,1); GE=region(2.18,3.36,.05,.30,tag.L3+.02,tag.L3+.79); BE=region(.20,2.16,.12,.46,tag.L5+.20,tag.L5+.42)
a=wc(s,s.camera,rig.matrix_world@Vector((tag.W/2,0,tag.H+1.2)))
json.dump(dict(main=MAIN,gears=GE,belt=BE,top=[a.x,a.y],W=W),open(D+"regions.json","w"))
def border(b): s.render.use_border=True; s.render.use_crop_to_border=True; s.render.border_min_x,s.render.border_max_x,s.render.border_min_y,s.render.border_max_y=b
def state(day,room):
    bg.default_value=amb if day else 0
    for o in suns: o.data.energy=full[o] if day else 0
    for r,L in tag.ROOMS.items():
        for o in L:
            if o.type=='LIGHT': o.data.energy=o.data['full'] if r==room else 0
            else: o.data.materials[0]=tag.MATS['G'] if r==room else tag.MATS['P']
def shot(n,spp=SPP): render(D+n+".png",W,W*9//16,spp)
s.render.image_settings.color_depth='16'; border(MAIN)
for n in ['day']+list(tag.ROOMS):
    if only and n not in only: continue
    state(n=='day',n); shot(n)
if not only or 'depth' in only:
    m=bpy.data.materials.new("z"); m.use_nodes=True; n,l=m.node_tree.nodes,m.node_tree.links; e=n.new("ShaderNodeEmission"); c=n.new("ShaderNodeCameraData"); r=n.new("ShaderNodeMapRange"); r.inputs[1].default_value=12.5; r.inputs[2].default_value=17; r.inputs[3].default_value=1; r.inputs[4].default_value=0
    l.new(c.outputs["View Z Depth"],r.inputs[0]); l.new(r.outputs[0],e.inputs[0]); l.new(e.outputs[0],n["Material Output"].inputs["Surface"]); vl=s.view_layers[0]; vl.material_override=m; state(False,None); s.view_settings.view_transform='Raw'; shot('depth',4); vl.material_override=None; s.view_settings.view_transform='Standard'
if not only or 'gears' in only:
    border(GE)
    for k in range(12):
        for e,p0,z,d in tag.GEARS: e.rotation_euler=(0,-(p0+d*2*math.pi/z*k/12),0)
        for n in ('day','plants'): state(n=='day',n); shot(f"g{k:02d}_{n}",28)
if not only or 'belt' in only:
    border(BE)
    for k in range(16):
        for o,x in tag.BELT: o.location.x=x+.56*k/16
        for n in ('day','sales'): state(n=='day',n); shot(f"b{k:02d}_{n}",28)
if not only or 'close' in only:      # the whole inside, sharp enough to walk through, at night
    X0,X1,Y0,Y1=.52,.93,0,1; C=tag.CH; w_=tag.W
    def opening(x0,x1,z0,z1):
        P=[wc(s,s.camera,rig.matrix_world@Vector((x,-tag.DEP/2,z))) for x in(x0,x1) for z in(z0,z1)]; Q=[((p.x-X0)/(X1-X0),1-(p.y-Y0)/(Y1-Y0)) for p in P]
        return [round(v,4) for v in (min(q[0] for q in Q),min(q[1] for q in Q),max(q[0] for q in Q),max(q[1] for q in Q))]
    json.dump(dict(all=opening(0,w_,0,tag.H),sales=opening(.08,3.62,tag.L5,tag.L5+C),costs=opening(.08,3.62,tag.L4,tag.L4+C),files=opening(.08,1.77,tag.L2,tag.L3+C),plants=opening(1.80,3.62,tag.L3,tag.L3+C),
                   cash=opening(1.80,3.62,tag.L2,tag.L2+C),debt=opening(.08,1.50,tag.L1,tag.L1+C),price=opening(1.52,3.62,tag.L1,tag.L1+C)),open(D+"rooms.json","w"))
    state(True,None); bg.default_value=amb*.16
    for o in suns: o.data.energy=full[o]*.16
    for L in tag.ROOMS.values():
        for o in L:
            if o.type=='LIGHT': o.data.energy=o.data['full']*2.3
            else: o.data.materials[0]=tag.MATS['G']
    tag.MATS['G'].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value=2.0
    border((X0,X1,Y0,Y1)); render(D+"close.png",W*3-80,(W*3-80)*9//16,max(8,SPP*5//8),-2)
