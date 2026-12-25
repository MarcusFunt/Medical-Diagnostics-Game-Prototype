"""Original pre-rendered 2D game scenery; no medical measurements or case data.
Run: blender -b -t 6 --python render_ward.py -- output.png
"""
import bpy
import math
import sys
from mathutils import Vector

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
def mat(name, rgb, rough=.5, metallic=0, emission=0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*rgb,1); m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*rgb,1)
    p.inputs["Roughness"].default_value=rough
    p.inputs["Metallic"].default_value=metallic
    if emission:
        p.inputs["Emission Color"].default_value=(*rgb,1); p.inputs["Emission Strength"].default_value=emission
    return m
floor=mat("mottled linoleum",(.18,.30,.31),.65)
wall=mat("petrol walls",(.045,.15,.20),.77)
accent=mat("deep teal",(.055,.30,.33),.5)
dark=mat("screen glass",(.012,.036,.048),.23)
white=mat("warm powdercoat",(.72,.79,.79),.37)
sheet=mat("cotton",(.78,.83,.76),.9)
blanket=mat("muted jade linen",(.12,.38,.35),.86)
wood=mat("warm oak",(.49,.27,.12),.55)
metal=mat("brushed steel",(.44,.55,.59),.34,.66)
rubber=mat("dark rubber",(.027,.043,.048),.85)
glass=mat("window light",(.52,.78,.85),.42,0,.4)
green=mat("plant sage",(.18,.39,.22),.7)
leaf2=mat("leaf jade",(.07,.24,.14),.75)
terra=mat("ceramic",(.60,.33,.21),.55)
lamp=mat("soft warm white",(.95,.74,.43),.5,0,2)
slab=mat("base",(.045,.09,.13),.65)

# Add subtle texture through procedural noise to avoid external assets.
for m, scale, strength in [(floor,45,.13),(wall,34,.10),(sheet,110,.08),(blanket,95,.15),(wood,13,.12)]:
    nodes=m.node_tree.nodes; links=m.node_tree.links
    n=nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value=scale; n.inputs["Detail"].default_value=2
    b=nodes.new("ShaderNodeBump"); b.inputs["Strength"].default_value=strength; b.inputs["Distance"].default_value=.035
    links.new(n.outputs["Fac"],b.inputs["Height"]); links.new(b.outputs["Normal"],nodes["Principled BSDF"].inputs["Normal"])

def cube(name,loc,dimensions,material,bevel=.035):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    ob=bpy.context.object; ob.name=name; ob.dimensions=dimensions
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    ob.data.materials.append(material)
    if bevel:
        b=ob.modifiers.new("soft edges","BEVEL"); b.width=bevel; b.segments=3
        ob.modifiers.new("weighted normals","WEIGHTED_NORMAL")
    return ob
def cyl(name,loc,r,depth,material,rotation=(0,0,0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=r,depth=depth,location=loc,rotation=rotation)
    ob=bpy.context.object; ob.name=name; ob.data.materials.append(material)
    b=ob.modifiers.new("rim","BEVEL"); b.width=min(.012,r*.15); b.segments=3
    return ob
def rod(name,a,b,r,m):
    a=Vector(a); b=Vector(b); o=cyl(name,(a+b)*.5,r,(b-a).length,m)
    o.rotation_euler=(b-a).to_track_quat("Z","Y").to_euler(); return o
def sphere(name,loc,dims,m,rotation=(0,0,0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,location=loc)
    o=bpy.context.object; o.name=name; o.scale=dims; o.rotation_euler=rotation; o.data.materials.append(m)
    for p in o.data.polygons:p.use_smooth=True
    return o

# Diorama cutaway: rear and left wall only; player-facing side open.
cube("floor slab",(0,0,-.16),(6.9,5.25,.34),slab,.11)
cube("floor finish",(0,0,.025),(6.72,5.08,.09),floor,.03)
cube("back wall",(0,2.52,1.52),(6.72,.16,3.05),wall,.035)
cube("left wall",(-3.29,0,1.52),(.16,5.08,3.05),wall,.035)
cube("back skirting",(0,2.39,.13),(6.60,.07,.17),white,.012)
cube("left skirting",(-3.17,0,.13),(.07,4.96,.17),white,.012)
# Window, inset opaque decorative light rather than a medical display.
cube("window frame",(1.42,2.40,2.0),(2.62,.12,1.60),wood,.035)
cube("window diffuse sky",(1.42,2.31,2.0),(2.43,.04,1.42),glass,.012)
for x in [.21,1.42,2.63]: cube("window mullion",(x,2.27,2.0),(.07,.09,1.48),white,.008)
for z in [1.29,2.0,2.71]: cube("window transom",(1.42,2.27,z),(2.47,.09,.07),white,.008)
cube("window sill",(1.42,2.23,1.22),(2.78,.45,.10),wood,.018)
# Cabinets and worktop, neatly rounded.
cube("counter body",(-2.64,.58,.59),(1.0,2.62,1.14),accent,.055)
cube("oak counter",(-2.64,.58,1.22),(1.12,2.72,.13),wood,.045)
for y in [-.27,.63,1.53]:
    cube("cabinet door",(-2.11,y,.59),(.08,.81,1.00),accent,.035)
    rod("cabinet pull",(-2.05,y-.12,.90),(-2.05,y+.12,.90),.022,metal)
cube("upper cabinet",(-2.98,1.32,2.28),(.52,1.9,1.08),white,.045)
for y in [.85,1.77]:
    cube("upper front",(-2.69,y,2.28),(.055,.86,.98),white,.025)
    rod("upper pull",(-2.64,y,2.05),(-2.64,y,2.31),.018,metal)
# Storage boxes, closed neutral objects.
for i,y in enumerate([.88,1.27,1.65]):
    cube("closed supply box",(-2.62,y,1.37),(.45,.32,.19),[white,blanket,white][i],.025)
# Bed running toward camera, broad smooth rounded shape.
bx=.68; by=.36
cube("bed underframe",(bx,by,.50),(1.20,2.38,.22),metal,.065)
cube("bed deck",(bx,by,.73),(1.51,2.72,.24),white,.075)
cube("mattress",(bx,by,.94),(1.41,2.56,.25),sheet,.12)
cube("headboard",(bx,by+1.30,1.18),(1.49,.14,.81),white,.08)
cube("footboard",(bx,by-1.30,.98),(1.49,.14,.55),white,.08)
cube("headboard inset",(bx,by+1.21,1.23),(1.19,.06,.36),accent,.075)
cube("footboard inset",(bx,by-1.39,1.02),(1.19,.06,.27),accent,.06)
cube("pillow",(bx,by+.82,1.16),(1.05,.57,.17),sheet,.10)
cube("folded duvet",(bx,by-.43,1.12),(1.35,1.55,.18),blanket,.09)
for x in [-.55,.55]:
    cube("blanket folded edge",(bx+x,by-.43,1.03),(.13,1.50,.24),blanket,.055)
cube("duvet upper fold",(bx,by+.30,1.19),(1.35,.17,.15),blanket,.08)
for side in [-1,1]:
    x=bx+side*.77
    for y in [by-.57,by+.64]:
        rod("side rail support",(x,y,.78),(x,y,1.26),.035,metal)
    rod("side rail",(x,by-.57,1.25),(x,by+.64,1.25),.049,white)
    for y in [by-.96,by+.96]:
        rod("leg",(bx+side*.49,y,.57),(bx+side*.49,y,.20),.075,metal)
        cyl("wheel",(bx+side*.49,y,.17),.115,.12,rubber,(0,math.pi/2,0))
        cyl("hub",(bx+side*.49-.065,y,.17),.046,.012,metal,(0,math.pi/2,0))
# Bedside stool + cup; neutral decorative equipment.
cyl("stool top",(2.22,-.63,.67),.39,.11,wood)
cyl("stool column",(2.22,-.63,.33),.055,.61,metal)
cyl("stool base",(2.22,-.63,.08),.28,.07,metal)
cyl("cup",(2.16,-.65,.78),.09,.13,white)
# Blank, powered-off display; no measurement or waveform.
cube("monitor housing",(-.73,1.53,1.79),(.91,.17,.64),white,.06)
cube("blank monitor screen",(-.73,1.43,1.79),(.78,.04,.48),dark,.035)
rod("monitor stand",(-.73,1.52,.40),(-.73,1.52,1.50),.06,metal)
cube("monitor trolley base",(-.73,1.52,.31),(.62,.54,.12),accent,.045)
for x in [-1.0,-.46]:
    for y in [1.32,1.72]: cyl("trolley caster",(x,y,.16),.075,.07,rubber,(0,math.pi/2,0))
# Visitor armchair with upholstered seat and warm wooden arms.
cube("chair seat",(-1.72,-1.62,.62),(.83,.78,.19),blanket,.10)
cube("chair back",(-1.72,-1.98,1.02),(.83,.18,.79),blanket,.09)
for x in [-2.10,-1.34]:
    for y in [-1.31,-1.91]:
        rod("chair leg",(x,y,.54),(x,y,.08),.035,wood)
    rod("chair arm",(x,-1.93,.89),(x,-1.30,.89),.055,wood)
# Plant by window
cyl("planter",(2.73,1.82,.25),.23,.42,terra)
cyl("soil",(2.73,1.82,.47),.21,.025,rubber)
for i in range(9):
    a=i*2.399; z=.77+(i%3)*.14; x=2.73+math.cos(a)*.26; y=1.82+math.sin(a)*.26
    rod("stem",(2.73,1.82,.47),(x,y,z),.014,green)
    sphere("leaf",(x,y,z),(.14,.07,.075+(i%2)*.025),green if i%2 else leaf2,(0,math.radians(26),a))
# Pendant light in room, stylized quiet environment.
cube("light housing",(-1.1,2.26,2.87),(1.13,.14,.10),metal,.035)
cube("light panel",(-1.1,2.15,2.85),(1.05,.10,.045),lamp,.018)
# Base/backdrop and lighting.
cube("studio floor",(0,0,-.42),(200,200,.15),slab,.0)
scene=bpy.context.scene
scene.world.color=(.20,.20,.20)
def area(name,loc,energy,color,size,target):
    bpy.ops.object.light_add(type="AREA",location=loc)
    ob=bpy.context.object; ob.name=name; ob.data.energy=energy; ob.data.color=color; ob.data.shape="DISK"; ob.data.size=size
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat("-Z","Y").to_euler()
area("gold window spill",(2.1,2.0,4.7),900,(1,.81,.56),3,(.0,0,.6))
area("soft key",(4,-4,6),1150,(.78,.91,1),5,(0,0,.8))
area("cool rim",(-2.5,-1.4,5),550,(.59,.78,1),3,(-.7,.1,.9))
bpy.ops.object.camera_add(location=(8.5,-10.0,8.0))
cam=bpy.context.object; cam.rotation_euler=(Vector((0,.15,1.0))-cam.location).to_track_quat("-Z","Y").to_euler()
cam.data.type="ORTHO";cam.data.ortho_scale=9.35;scene.camera=cam
scene.render.engine="CYCLES"; scene.cycles.samples=24; scene.cycles.use_denoising=True
scene.render.resolution_x=1200;scene.render.resolution_y=720;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG";scene.render.filepath=sys.argv[sys.argv.index("--")+1]
scene.view_settings.view_transform="AgX"
bpy.ops.render.render(write_still=True)
