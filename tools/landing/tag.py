"""The picture on the front page: a price tag that is also a building, its front taken off. Each room is a step of the working.

Needs Blender as a Python module (`pip install bpy fonttools`). `light.py` renders it, `pack.py` readies it for the site.
"""
from kit import *
import random
from shapely.geometry import Polygon, box as R4
from shapely.ops import unary_union
def gear(z,M=.03):
    """the outline of a wheel with z teeth"""
    r=M*z/2; p=2*math.pi/z; P=[]
    for i in range(z):
        c=i*p
        for q,h in ((r-1.2*M,-.74),(r-.55*M,-.60),(r,-.47),(r+.55*M,-.35),(r+.95*M,-.24),(r+.95*M,.24),(r+.55*M,.35),(r,.47),(r-.55*M,.60),(r-1.2*M,.74)): a=c+h*p/2; P.append((q*math.cos(a),q*math.sin(a)))
    return P
ROOMS={}; GEARS=[]; BELT=[]; MATS={}
W,H,CUT,DEP,t=3.70,5.36,1.02,1.35,.085
L1,L2,L3,L4,L5=.085,.945,1.805,2.665,3.525; CH=.80; HOLE=(W/2,4.86,.20)
def build(ox=-.05,scale=1.05,sunp=2.6,fill=190,amb=.42):
    random.seed(11); s=reset(); world("#e6ddd6",amb)
    T,I=mat("teal","#2f6863",.42,bump=.04,scale=60,coat=.15),mat("ivory",IV,.8,bump=.05,scale=60); D=mat("deep","#1c403d",.5); P=mat("paper","#fbf7f5",.7); Wd=mat("wood","#c9b8a4",.6)
    G=mat("glow",CO,.4); b=G.node_tree.nodes["Principled BSDF"]; b.inputs["Emission Color"].default_value=(1,.27,.12,1); b.inputs["Emission Strength"].default_value=.95; MATS.update(G=G,P=P)
    def solid(name,pg,depth,m,y,bevel=.008):
        for q in getattr(pg,'geoms',[pg]):
            if q.area>1e-4: shape(name,[list(q.exterior.coords)[:-1]]+[list(r.coords)[:-1] for r in q.interiors],depth,m,bevel,(0,y,0))
    out=Polygon([(0,0),(W,0),(W,H-CUT),(W-CUT,H),(CUT,H),(0,H-CUT)]).buffer(-.07).buffer(.07,resolution=12)
    rooms=unary_union([R4(t,L5,W-t,L5+CH),R4(t,L4,W-t,L4+CH),R4(1.79,L3,W-t,L3+CH),R4(t,L2,1.80,L3+CH),R4(1.79,L2,W-t,L2+CH),R4(t,L1,W-t,L1+CH),
        R4(2.55,L4+CH-.01,3.42,L5+.01), R4(1.02,L3+CH-.01,1.72,L4+.01), R4(2.92,L1+CH-.01,3.52,L2+.01)])
    hole=Polygon(circle(HOLE[2],64,HOLE[0],HOLE[1]))
    solid("shell",out.difference(rooms).difference(hole),DEP,T,0,.010); solid("backing",out.buffer(-.012).difference(hole.buffer(.02)),.05,I,DEP/2-.03,.004)
    shape("ring",[circle(HOLE[2]+.105,96,*HOLE[:2]),circle(HOLE[2]-.005,96,*HOLE[:2])],.05,I,.012,(0,-DEP/2-.012,0))
    # the string: through the hole, round to a knot, and up
    for y0 in(-1,1):
        cu=bpy.data.curves.new("string",'CURVE'); cu.dimensions='3D'; cu.bevel_depth=.026; cu.bevel_resolution=4; cu.materials.append(D); sp=cu.splines.new('BEZIER'); hx,hz=HOLE[:2]
        pts=[(hx,0,hz-HOLE[2]+.05),(hx,y0*(DEP/2+.03),hz-HOLE[2]+.12),(hx,y0*(DEP/2+.02),hz+.42),(hx,0,H+.62),(hx,0,H+6)]; sp.bezier_points.add(len(pts)-1)
        for p,q in zip(sp.bezier_points,pts): p.co=q; p.handle_left_type=p.handle_right_type='AUTO'
        bpy.context.collection.objects.link(bpy.data.objects.new("string",cu))
    cyl("knot",.055,.13,D,(W/2,0,H+.62),'Z',24,.03)
    # walls inside, with arched doorways
    def part(x,f,w=.055,h=CH,door=.26,dh=.46):
        o=[(-DEP/2+.06,0),(DEP/2-.06,0),(DEP/2-.06,h),(-DEP/2+.06,h)]; d=[(-door/2+.05,.001)]+[(.05+door/2*math.cos(math.pi-math.pi*i/14),dh-door/2+door/2*math.sin(math.pi*i/14)) for i in range(15)]+[(door/2+.05,.001)]
        q=Polygon(o).difference(Polygon(d)); shape("part",[list(q.exterior.coords)[:-1]],w,I,.004,(x,0,f),(math.pi/2,0,math.pi/2))
    part(1.95,L4); part(1.77,L2); part(1.77,L3); box("lintel",(.055,DEP-.12,.07),I,(1.77,0,L3-.03),bev=.003); part(1.50,L1)
    def lamp(x,z,drop,room,e=1.,y=-.18,r=.05):
        cyl("cord",.0045,drop,D,(x,y,z-drop/2),'Z',8,0); bpy.ops.mesh.primitive_uv_sphere_add(radius=r,segments=24,ring_count=12,location=(x,y,z-drop-r*.7)); o=bpy.context.object; o.data.materials.append(P); o.visible_shadow=False; ROOMS.setdefault(room,[]).append(o)
        for p in o.data.polygons: p.use_smooth=True
        l=bpy.data.lights.new("l",'POINT'); l.energy=7.2*e; l['full']=7.2*e; l.color=(1,.34,.17); l.shadow_soft_size=.05; lo=bpy.data.objects.new("l",l); bpy.context.collection.objects.link(lo); lo.location=(x,y,z-drop-r*.7); ROOMS[room].append(lo)
    for x in(.42,2.02): lamp(x,L5+CH,.09,'sales',.8)
    for x in(.32,1.62): lamp(x,L4+CH,.09,'costs',.75)
    lamp(2.12,L4+CH,.09,'tax',.75); lamp(3.50,L4+CH,.09,'tax',.6,-.34); lamp(2.02,L3+CH,.09,'plants'); lamp(.50,L3+CH,.34,'files',1.1,-.30,.06); lamp(1.50,L3+CH,.78,'files',.9,-.05,.06); lamp(3.12,L2+CH,.13,'cash'); lamp(1.16,L1+CH,.13,'debt'); lamp(2.86,L1+CH,.16,'price',1.0)
    def word(b_,x,f,size=.27,up=.58): text(b_,size,T,(x,DEP/2-.0565,f+up),ext=.0008)
    word("sales",1.22,L5); word("costs",.97,L4); word("tax",2.27,L4); word("plants",2.13,L3-.22,.22) if 0 else None; word("cash",2.10,L2,up=.41); word("debt",.66,L1,up=.36); word("a price",2.42,L1,.27,up=.33)
    def crate(x,y,z,a=.16,m=Wd,r=.2): return box("crate",(a,a,a),m,(x,y,z+a/2),(0,0,random.uniform(-r,r)),.007,2)
    MM=dict(W=Wd,T=T,P=P)
    # sales: a belt that carries boxes out of the wall and away
    box("belt",(2.0,.26,.03),D,(1.12,.28,L5+.20),bev=.006); [box("leg",(.03,.2,.19),T,(x,.28,L5+.095),bev=.004) for x in(.35,1.10,1.85)]
    box("gateA",(.20,.34,.46),T,(.19,.28,L5+.23),bev=.012); box("gateB",(.20,.34,.46),T,(2.16,.28,L5+.23),bev=.012)
    for i in range(8): o=box("parcel",(.15,.15,.14),[P,Wd][i%2],(.0+i*.28,.28,L5+.285),(0,0,0),.007,2); BELT.append((o,i*.28))
    for x,y,n,ms in ((.32,-.22,2,"TP"),(.52,-.30,1,"W"),(.98,-.34,1,"P"),(2.36,-.30,2,"WT")):
        for k in range(n): crate(x+random.uniform(-.01,.01),y,L5+.161*k,.16,MM[ms[k]])
    def desk(x,f,y=-.08,m=T):
        box("top",(.44,.26,.026),m,(x,y,f+.235),bev=.005); [box("leg",(.022,.022,.22),m,(x+a,y+b_,f+.112),bev=.002) for a in(-.19,.19) for b_ in(-.10,.10)]
        for k in range(random.choice((3,6,9))): box("sheet",(.13,.17,.014),P,(x-.09+random.uniform(-.01,.01),y,f+.256+.015*k),(0,0,random.uniform(-.2,.2)),.001,1)
        box("ledger",(.11,.15,.035),Wd,(x+.10,y,f+.266),(0,0,.2),.004)
    def shelf(x0_,x1_,f,rows,y=DEP/2-.13,dz=.178):
        for q in range(rows+1): box("plank",(x1_-x0_,.17,.014),T,((x0_+x1_)/2,y,f+.03+q*dz),bev=.002,seg=1)
        for x in(x0_,x1_): box("side",(.016,.17,rows*dz),T,(x,y,f+.03+rows*dz/2),bev=.002,seg=1)
        for q in range(rows):
            x=x0_+.02
            while x<x1_-.03:
                w_=random.uniform(.018,.042); h_=random.uniform(.105,.150)
                if random.random()>.08: box("book",(w_-.003,.12,h_),random.choice([P,P,Wd,T,D,I]),(x+w_/2,y-.015,f+.038+q*dz+h_/2),(0,random.choice((0,0,0,0,.10)),0),.002,1)
                x+=w_
    desk(.42,L4); desk(.98,L4,.04); desk(1.52,L4,-.12); desk(2.30,L4); shelf(2.86,3.58,L4,4)
    shelf(.13,.90,L2,9); shelf(.92,1.70,L2,9); desk(1.32,L2,-.30)
    # new plants: two wheels in mesh, pipes
    bx,bz=2.98,L3+.41; sx,sz=bx+.525*math.cos(math.radians(168)),bz+.525*math.sin(math.radians(168)); th=math.radians(168)
    for z_,cx_,cz_,m_,p0,d in ((22,bx,bz,T,0,1),(13,sx,sz,I,th+math.pi-((0-th)*.33+math.pi*.03/2)/.195,-1)):
        e_=bpy.data.objects.new("axle",None); bpy.context.collection.objects.link(e_); e_.location=(cx_,.16,cz_); nh=6 if z_==22 else 0
        shape("gear",[gear(z_),circle(.05,32)]+[circle(.055,28,.19*math.cos(2*math.pi*i/nh),.19*math.sin(2*math.pi*i/nh)) for i in range(nh)],.09,m_,.005,(0,0,0),(math.pi/2,0,0),e_); e_.rotation_euler=(0,-p0,0); GEARS.append((e_,p0,z_,d)); cyl("pin",.045,.2,D,(cx_,.16,cz_),'Y',24,.004)
    for x,h_ in((3.40,.62),(3.53,.48),(1.92,.40)): cyl("pipe",.05,h_,T,(x,.30,L3+h_/2),'Z',32,.006); cyl("collar",.062,.03,I,(x,.30,L3+h_*.7),'Z',32,.004)
    # cash: the vault, and coins in piles
    vx,vz=2.62,L2+.38; cyl("vault",.30,.09,T,(vx,DEP/2-.10,vz),'Y',96,.012); cyl("vault2",.225,.05,I,(vx,DEP/2-.16,vz),'Y',96,.010); cyl("hub",.05,.08,T,(vx,DEP/2-.20,vz),'Y',32,.006)
    for q in range(5): a_=q*2*math.pi/5; box("spoke",(.17,.022,.022),T,(vx+.085*math.cos(a_),DEP/2-.215,vz+.085*math.sin(a_)),(0,-a_,0),.004,2)
    for i in range(12):
        x,y,n,m=1.93+.142*(i%6)+random.uniform(-.01,.01),-.38+.22*(i//6),random.choice((4,6,9,12,7)) if i>5 else random.choice((2,3,5)),[P,P,Wd,T][random.randrange(4)]
        for k in range(n): cyl("coin",.062,.019,m,(x+random.uniform(-.005,.005),y+random.uniform(-.005,.005),L2+.010+.0205*k),'Z',32,.003)
    desk(.42,L1); desk(.98,L1,.05); shelf(1.20,1.44,L1,3)
    # the way out: an arched door with the light on behind it, and a blank tag by it
    dr=[(-.13,.001)]+[(.13*math.cos(math.pi-math.pi*i/20),.36+.13*math.sin(math.pi*i/20)) for i in range(21)]+[(.13,.001)]
    o=shape("door",[dr],.02,P,.002,(1.80,DEP/2-.07,L1)); ROOMS['price'].append(o); shape("jamb",[[(x*1.28,z*1.06) for x,z in dr]],.03,T,.004,(1.80,DEP/2-.055,L1))
    def stair(xa,za,xb,zb,n,y,w):
        for i in range(n): box("step",(abs(xb-xa)/n+.03,w,.040),P,(xa+(xb-xa)*(i+.5)/n,y,za+(zb-za)*(i+1)/n-.017+.0),bev=.004,seg=1)
        a=math.atan2(zb-za,xb-xa); Ln=math.hypot(xb-xa,zb-za)
        box("string",(Ln,.03,.05),T,((xa+xb)/2,y+w/2,(za+zb)/2-.06),(0,-a,0),.004,1)
    stair(2.55,L5,3.42,L4,12,-.18,.42); stair(1.70,L4,.34,L2,23,-.22,.42); stair(3.50,L2,2.90,L1,11,-.14,.42)
    rig=bpy.data.objects.new("rig",None); bpy.context.collection.objects.link(rig)
    for o in list(bpy.data.objects):
        if o.parent is None and o is not rig: o.parent=rig
    rig.location=(ox,0,.12); rig.scale=(scale,)*3; rig.rotation_euler=(0,0,math.radians(-13))
    sun((.62,-.42,-.62),sunp,(1,.94,.88),5); area((-9,-9,7),(0,0,2.5),fill,6,(1,.97,.94))
    camera((-1.0,-14.5,4.3),(-1.0,0,3.06),41); s.cycles.diffuse_bounces=3
