"""Original 2D medical game station scenery, never clinical evidence.
blender -b -t 6 --python render_station.py -- lab output.png
blender -b -t 6 --python render_station.py -- desk output.png
"""
import bpy
import math
import sys
from mathutils import Vector

args=sys.argv[sys.argv.index("--")+1:]
kind,out=args
if kind not in {"lab","desk"}: raise ValueError("lab or desk")
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
def mat(name,rgb,rough=.5,metal=0,emit=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*rgb,1);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*rgb,1);p.inputs["Roughness"].default_value=rough;p.inputs["Metallic"].default_value=metal
    if emit:p.inputs["Emission Color"].default_value=(*rgb,1);p.inputs["Emission Strength"].default_value=emit
    return m
wall=mat("petrol walls",(.045,.15,.20),.77)
accent=mat("deep teal",(.055,.30,.33),.5)
dark=mat("blank display",(.012,.036,.048),.23)
white=mat("warm powdercoat",(.72,.79,.79),.37)
sheet=mat("paper",(.78,.83,.76),.9)
jade=mat("muted jade",(.12,.38,.35),.86)
wood=mat("warm oak",(.49,.27,.12),.55)
metal=mat("brushed steel",(.44,.55,.59),.34,.66)
rubber=mat("rubber",(.027,.043,.048),.85)
glass=mat("opaque window",(.52,.78,.85),.42,0,.4)
green=mat("plant sage",(.18,.39,.22),.7)
terra=mat("ceramic",(.60,.33,.21),.55)
lamp=mat("warm light",(.95,.74,.43),.5,0,2)
slab=mat("base",(.045,.09,.13),.65)
floor=mat("floor",(.18,.30,.31),.65)
amber=mat("amber accessory",(.73,.43,.13),.55)
blue=mat("blue accessory",(.12,.28,.46),.55)
for m,scale,strength in [(wall,34,.10),(wood,13,.12),(floor,45,.13),(sheet,110,.07)]:
    nodes=m.node_tree.nodes;links=m.node_tree.links;n=nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value=scale;n.inputs["Detail"].default_value=2
    b=nodes.new("ShaderNodeBump");b.inputs["Strength"].default_value=strength;b.inputs["Distance"].default_value=.035
    links.new(n.outputs["Fac"],b.inputs["Height"]);links.new(b.outputs["Normal"],nodes["Principled BSDF"].inputs["Normal"])
def cube(name,loc,dimensions,m,bevel=.035,rot=None):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=dimensions
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(m)
    if rot:o.rotation_euler=rot
    if bevel:
        b=o.modifiers.new("soft edges","BEVEL");b.width=bevel;b.segments=3
        o.modifiers.new("weighted normals","WEIGHTED_NORMAL")
    return o
def cyl(name,loc,r,depth,m,rotation=(0,0,0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=r,depth=depth,location=loc,rotation=rotation)
    o=bpy.context.object;o.name=name;o.data.materials.append(m);b=o.modifiers.new("rim","BEVEL");b.width=min(.012,r*.15);b.segments=3
    return o
def rod(name,a,b,r,m):
    a=Vector(a);b=Vector(b);o=cyl(name,(a+b)*.5,r,(b-a).length,m)
    o.rotation_euler=(b-a).to_track_quat("Z","Y").to_euler();return o
def sphere(name,loc,dims,m,rotation=(0,0,0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,location=loc)
    o=bpy.context.object;o.name=name;o.scale=dims;o.rotation_euler=rotation;o.data.materials.append(m)
    for p in o.data.polygons:p.use_smooth=True
    return o
# Shared architectural shell.
cube("floor slab",(0,0,-.16),(6.9,5.25,.34),slab,.11)
cube("floor finish",(0,0,.025),(6.72,5.08,.09),floor,.03)
cube("back wall",(0,2.52,1.52),(6.72,.16,3.05),wall,.035)
cube("left wall",(-3.29,0,1.52),(.16,5.08,3.05),wall,.035)
cube("back skirting",(0,2.39,.13),(6.60,.07,.17),white,.012)
cube("left skirting",(-3.17,0,.13),(.07,4.96,.17),white,.012)
cube("window frame",(1.42,2.40,2.0),(2.62,.12,1.60),wood,.035)
cube("window diffuse sky",(1.42,2.31,2.0),(2.43,.04,1.42),glass,.012)
for x in [.21,1.42,2.63]:cube("window mullion",(x,2.27,2.0),(.07,.09,1.48),white,.008)
for z in [1.29,2.0,2.71]:cube("window transom",(1.42,2.27,z),(2.47,.09,.07),white,.008)
cube("window sill",(1.42,2.23,1.22),(2.78,.45,.10),wood,.018)
# Neutral plant at the same corner in each station.
cyl("planter",(2.75,1.82,.25),.23,.42,terra);cyl("soil",(2.75,1.82,.47),.21,.025,rubber)
for i in range(9):
    a=i*2.399;z=.77+(i%3)*.14;x=2.75+math.cos(a)*.26;y=1.82+math.sin(a)*.26
    rod("stem",(2.75,1.82,.47),(x,y,z),.014,green)
    sphere("leaf",(x,y,z),(.14,.07,.075+(i%2)*.025),green,(0,math.radians(26),a))
def drawer(x,y,z,dimensions):
    cube("cabinet front",(x,y,z),dimensions,accent,.028)
    if dimensions[0]>.3:rod("pull",(x-.14,y-.06,z+.05),(x+.14,y-.06,z+.05),.022,metal)
    else:rod("pull",(x+.06,y-.14,z+.05),(x+.06,y+.14,z+.05),.022,metal)
def monitor(x,y,z,w=.8):
    cube("display enclosure",(x,y,z),(w,.14,w*.67),white,.045)
    cube("screen off",(x,y-.084,z),(w-.10,.025,w*.67-.10),dark,.016)
    rod("display stalk",(x,y,z-w*.36),(x,y,z-w*.67),.038,metal)
    cube("screen foot",(x,y,z-w*.67),(.39,.27,.06),metal,.025)
def chair(x,y,z=.57):
    cube("seat",(x,y,z),(.83,.78,.19),jade,.10)
    cube("back",(x,y-.36,z+.41),(.83,.18,.79),jade,.09)
    cyl("column",(x,y,.30),.065,.51,metal)
    for i in range(5):
        a=math.tau*i/5;end=(x+.37*math.cos(a),y+.37*math.sin(a),.12)
        rod("base spoke",(x,y,.14),end,.035,metal);sphere("caster",end,(.058,.058,.058),rubber)
if kind=="lab":
    # L-shaped clean bench, closed generic diagnostic equipment, empty capped tubes.
    cube("left counter",(-2.66,.25,.57),(1.04,3.76,1.10),accent,.055)
    cube("left worktop",(-2.66,.25,1.19),(1.14,3.85,.13),white,.045)
    for y in [-1.10,-.22,.66,1.54]:drawer(-2.10,y,.59,(.06,.83,.95))
    cube("back counter",(-.39,1.92,.57),(3.45,.94,1.10),accent,.055)
    cube("back worktop",(-.375,1.92,1.19),(3.42,1.06,.13),white,.045)
    for x in [-1.52,-.72,.08,.88]:drawer(x,1.40,.59,(.76,.06,.95))
    # Generic monitor and analysis instrument; blank, no graph or numbers.
    cube("analyser housing",(-1.48,1.90,1.52),(1.08,.80,.54),white,.09)
    cube("analyser panel",(-1.48,1.47,1.56),(.83,.05,.35),dark,.035)
    cube("closed sample drawer",(-1.48,1.44,1.32),(.69,.055,.10),accent,.025)
    monitor(-.18,1.84,1.79,.74)
    cube("keyboard",(-.19,1.45,1.28),(.56,.23,.043),dark,.02)
    # Microscope silhouette: base, upright, angled eyepiece and stage.
    cube("microscope base",(-2.50,-.65,1.29),(.64,.64,.12),white,.06)
    rod("microscope pillar",(-2.73,-.62,1.36),(-2.73,-.62,1.89),.085,white)
    rod("microscope arm",(-2.73,-.62,1.89),(-2.39,-.62,1.89),.075,white)
    cyl("microscope objective",(-2.39,-.62,1.65),.058,.19,metal)
    rod("eyepiece",(-2.39,-.62,1.88),(-2.20,-.77,2.10),.075,dark)
    cube("stage",(-2.39,-.62,1.53),(.47,.38,.06),dark,.025)
    # Closed centrifuge, no operational settings or measurements.
    cube("centrifuge plinth",(.84,1.91,1.33),(.70,.71,.18),white,.09)
    cyl("centrifuge lid",(.84,1.91,1.51),.31,.27,accent)
    cyl("lid highlight",(.84,1.91,1.66),.22,.025,metal)
    # Free-standing small empty tube rack, rendered as a decorative prop.
    cube("tube rack base",(-2.64,.52,1.30),(.68,.53,.10),wood,.03)
    cube("tube rack top",(-2.64,.52,1.47),(.68,.53,.06),white,.02)
    for i in range(3):
        for j in range(2):
            x=-2.85+.22*i;y=.39+.24*j
            cyl("empty tube",(x,y,1.60),.055,.33,white)
            cyl("generic cap",(x,y,1.78),.066,.07,[blue,jade,amber][i])
    # Small neutral workstation stool.
    cyl("stool seat",(-.95,-.63,.65),.41,.11,jade);cyl("stool post",(-.95,-.63,.33),.06,.61,metal);cyl("stool foot",(-.95,-.63,.08),.29,.07,metal)
else:
    # Documentation desk with blank screens and unlabelled closed files.
    cube("desk top",(.05,.81,1.06),(3.15,1.23,.13),wood,.06)
    for x in [-1.43,1.40]:
        cube("desk leg",(x,.81,.54),(.16,1.04,1.0),white,.035)
    cube("drawer stack",(1.15,.85,.58),(.62,.95,.87),accent,.05)
    for z in [.33,.60,.86]:drawer(1.15,.34,z,(.57,.055,.23))
    monitor(-.54,1.03,1.63,.98);monitor(.63,1.03,1.61,.91)
    cube("keyboard",(-.06,.47,1.15),(.71,.23,.055),dark,.028)
    cube("mouse pad",(.61,.47,1.145),(.37,.35,.025),jade,.025)
    sphere("mouse",(.61,.47,1.19),(.072,.11,.041),white)
    for k in range(3):
        cube("blank closed folder",(-1.02,.58,1.17+k*.043),(.50,.38,.043),[blue,sheet,amber][k],.018,(0,0,math.radians(k*4)))
    chair(-.10,-.45)
    # Closed storage cabinet with colorful unlabelled upright binders.
    cube("shelf back",(-3.00,.57,1.44),(.10,2.69,2.72),wood,.035)
    for y in [-.76,1.90]:cube("shelf side",(-2.70,y,1.44),(.67,.10,2.72),wood,.025)
    for z in [.14,.32,1.03,1.76,2.48,2.77]:cube("shelf",(-2.69,.57,z),(.68,2.61,.10),wood,.025)
    for i in range(7):
        y=-.52+.33*i
        cube("blank binder",(-2.65,y,1.34),(.41,.23,.52),[blue,jade,amber,white][i%4],.015)
    for i,y in enumerate([-.48,.16,.80]):cube("closed storage box",(-2.67,y,1.99),(.42,.55,.35),[white,jade,white][i],.025)
    # Reading lamp: angled arm and warm shade.
    cyl("lamp base",(1.19,.96,1.16),.15,.075,metal)
    rod("lamp lower",(1.19,.96,1.20),(1.31,.96,1.70),.03,metal)
    rod("lamp upper",(1.31,.96,1.70),(.99,.74,1.85),.026,metal)
    cyl("lamp head",(.99,.74,1.81),.17,.145,amber)
    cyl("diffuser",(.99,.74,1.735),.12,.025,lamp)
    # Quiet side table, mug and second chair.
    cyl("side table",(2.15,-.72,.70),.39,.11,wood);cyl("side post",(2.15,-.72,.36),.055,.65,metal);cyl("side foot",(2.15,-.72,.08),.28,.07,metal)
    cyl("mug",(2.15,-.72,.81),.09,.13,white)
cube("lighting housing",(-1.1,2.26,2.87),(1.13,.14,.10),metal,.035)
cube("light panel",(-1.1,2.15,2.85),(1.05,.10,.045),lamp,.018)
cube("studio floor",(0,0,-.42),(200,200,.15),slab,.0)
scene=bpy.context.scene
scene.world.color=(.20,.20,.20)
def area(name,loc,energy,color,size,target):
    bpy.ops.object.light_add(type="AREA",location=loc)
    ob=bpy.context.object;ob.name=name;ob.data.energy=energy;ob.data.color=color;ob.data.shape="DISK";ob.data.size=size
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat("-Z","Y").to_euler()
area("gold window spill",(2.1,2.0,4.7),900,(1,.81,.56),3,(0,0,.6))
area("soft key",(4,-4,6),1150,(.78,.91,1),5,(0,0,.8))
area("cool rim",(-2.5,-1.4,5),550,(.59,.78,1),3,(-.7,.1,.9))
bpy.ops.object.camera_add(location=(8.5,-10.0,8.0))
cam=bpy.context.object;cam.rotation_euler=(Vector((0,.15,1.0))-cam.location).to_track_quat("-Z","Y").to_euler()
cam.data.type="ORTHO";cam.data.ortho_scale=10.05;scene.camera=cam
scene.render.engine="CYCLES";scene.cycles.samples=24;scene.cycles.use_denoising=True
scene.render.resolution_x=1200;scene.render.resolution_y=720;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG";scene.render.filepath=out
scene.view_settings.view_transform="AgX"
bpy.ops.render.render(write_still=True)
