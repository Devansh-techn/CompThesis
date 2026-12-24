"""Blender helpers for the front page picture: palette, materials, flat outlines turned into solid parts, lights, render."""
import math
import os

import bpy
from mathutils import Vector
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(os.path.dirname(HERE)); WORK=os.environ.get("COMPTHESIS_SCENE",os.path.join(ROOT,"out","landing"))
def font():
    """The site's own serif, unpacked once: Blender does not read woff2."""
    p=os.path.join(WORK,"tiro.ttf")
    if not os.path.exists(p):
        from fontTools.ttLib import TTFont
        os.makedirs(WORK,exist_ok=True); f=TTFont(os.path.join(ROOT,"web/node_modules/@fontsource/tiro-devanagari-hindi/files/tiro-devanagari-hindi-latin-400-normal.woff2")); f.flavor=None; f.save(p)
    return p
def lin(h):
    h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple((x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for x in c)+(1,)
IV,TE,CO="#F3ECE9","#234E4B","#EC6745"
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene; s.render.engine='CYCLES'; s.world=bpy.data.worlds.new("w"); s.world.use_nodes=True
    s.view_settings.view_transform='Standard'; s.view_settings.look='None'
    return s
def mat(name,hexc,rough=.45,metal=0,coat=0,bump=0,scale=300,sss=0):
    m=bpy.data.materials.new(name); m.use_nodes=True; n=m.node_tree.nodes; b=n["Principled BSDF"]
    b.inputs["Base Color"].default_value=lin(hexc); b.inputs["Roughness"].default_value=rough; b.inputs["Metallic"].default_value=metal
    if coat: b.inputs["Coat Weight"].default_value=coat; b.inputs["Coat Roughness"].default_value=.12
    if bump:
        t=n.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value=scale; t.inputs["Detail"].default_value=6
        u=n.new("ShaderNodeBump"); u.inputs["Strength"].default_value=bump; u.inputs["Distance"].default_value=.01
        m.node_tree.links.new(t.outputs["Fac"],u.inputs["Height"]); m.node_tree.links.new(u.outputs["Normal"],b.inputs["Normal"])
    return m
def shape(name,loops,depth,m,bevel=.01,loc=(0,0,0),rot=(math.pi/2,0,0),parent=None,res=2):
    """loops: list of closed outlines [(x,y)...]; the first is the outside, the rest are holes. Extruded and with softened edges."""
    c=bpy.data.curves.new(name,'CURVE'); c.dimensions='2D'; c.fill_mode='BOTH'; c.extrude=depth/2-bevel; c.bevel_depth=bevel; c.bevel_resolution=res; c.offset=-bevel
    for L in loops:
        s=c.splines.new('POLY'); s.points.add(len(L)-1); s.use_cyclic_u=True
        for p,(x,y) in zip(s.points,L): p.co=(x,y,0,1)
    o=bpy.data.objects.new(name,c); bpy.context.collection.objects.link(o); o.location=loc; o.rotation_euler=rot; c.materials.append(m)
    if parent: o.parent=parent
    return o
def circle(r,n=96,cx=0,cy=0): return [(cx+r*math.cos(2*math.pi*i/n),cy+r*math.sin(2*math.pi*i/n)) for i in range(n)]
def rrect(w,h,r,n=10,cx=0,cy=0):
    P=[]
    for (x,y,a) in ((w/2-r,h/2-r,0),(-w/2+r,h/2-r,90),(-w/2+r,-h/2+r,180),(w/2-r,-h/2+r,270)):
        P+=[(cx+x+r*math.cos(math.radians(a+90*i/n)),cy+y+r*math.sin(math.radians(a+90*i/n))) for i in range(n+1)]
    return P
def cyl(name,r,d,m,loc,axis='Y',verts=64,bev=.006):
    bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=d,vertices=verts,location=loc,rotation=(math.pi/2,0,0) if axis=='Y' else (0,math.pi/2,0) if axis=='X' else (0,0,0))
    o=bpy.context.object; o.name=name; o.data.materials.append(m); b=o.modifiers.new("b",'BEVEL'); b.width=bev; b.segments=2; b.limit_method='ANGLE'
    for p in o.data.polygons: p.use_smooth=True
    return o
def box(name,size,m,loc,rot=(0,0,0),bev=.01,seg=3):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc,rotation=rot); o=bpy.context.object; o.name=name; o.scale=size; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(m); b=o.modifiers.new("b",'BEVEL'); b.width=bev; b.segments=seg
    for p in o.data.polygons: p.use_smooth=True
    return o
def plane(name,size,m,loc,rot=(0,0,0)):
    bpy.ops.mesh.primitive_plane_add(size=1,location=loc,rotation=rot); o=bpy.context.object; o.scale=(size[0],size[1],1); o.name=name; o.data.materials.append(m); return o
def text(body,size,m,loc,rot=(math.pi/2,0,0),ext=.004,parent=None,align='CENTER'):
    c=bpy.data.curves.new("t",'FONT'); c.body=body; c.size=size; c.extrude=ext; c.align_x=align; c.align_y='CENTER'; c.font=bpy.data.fonts.load(font(),check_existing=True); c.materials.append(m)
    o=bpy.data.objects.new("t",c); bpy.context.collection.objects.link(o); o.location=loc; o.rotation_euler=rot
    if parent: o.parent=parent
    return o
def camera(loc,look,lens=60,shift=(0,0)):
    c=bpy.data.cameras.new("c"); c.lens=lens; c.shift_x,c.shift_y=shift; o=bpy.data.objects.new("c",c); bpy.context.collection.objects.link(o); o.location=loc
    o.rotation_euler=(Vector(look)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.camera=o; return o
def spot(loc,look,power,color=(1,1,1),size=.05,angle=60,blend=.1):
    l=bpy.data.lights.new("s",'SPOT'); l.energy=power; l.color=color; l.shadow_soft_size=size; l.spot_size=math.radians(angle); l.spot_blend=blend; o=bpy.data.objects.new("s",l); bpy.context.collection.objects.link(o)
    o.location=loc; o.rotation_euler=(Vector(look)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
def sun(direction,power,color=(1,1,1),angle=.6):
    l=bpy.data.lights.new("sun",'SUN'); l.energy=power; l.color=color; l.angle=math.radians(angle); o=bpy.data.objects.new("sun",l); bpy.context.collection.objects.link(o); o.rotation_euler=Vector(direction).to_track_quat('-Z','Y').to_euler(); return o
def area(loc,look,power,size=2,color=(1,1,1)):
    l=bpy.data.lights.new("a",'AREA'); l.energy=power; l.size=size; l.color=color; o=bpy.data.objects.new("a",l); bpy.context.collection.objects.link(o); o.location=loc; o.rotation_euler=(Vector(look)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
def world(hexc,strength):
    b=bpy.context.scene.world.node_tree.nodes["Background"]; b.inputs[0].default_value=lin(hexc); b.inputs[1].default_value=strength
def render(path,w=800,h=500,spp=32,exposure=0):
    s=bpy.context.scene; s.render.resolution_x=w; s.render.resolution_y=h; s.render.resolution_percentage=100; s.cycles.samples=spp; s.cycles.use_denoising=True; s.cycles.denoiser='OPENIMAGEDENOISE'; s.cycles.max_bounces=6; s.cycles.use_adaptive_sampling=True; s.cycles.adaptive_threshold=.03
    s.view_settings.exposure=exposure; s.render.filepath=path; s.render.image_settings.file_format='PNG'; bpy.ops.render.render(write_still=True)
