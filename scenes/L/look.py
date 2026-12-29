"""One shaded work lamp grazing across the board, against the predawn sky."""
import bpy,filmlook
from shop import material,brick
from mathutils import Vector
def area(name,loc,target,color,power,w,h):
    l=bpy.data.lights.new(name,'AREA')
    o=bpy.data.objects.new(name,l)
    bpy.context.scene.collection.objects.link(o)
    l.shape='RECTANGLE'
    l.size=w
    l.size_y=h
    l.energy=power
    l.color=color
    o.location=loc
    o.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    return o
def apply():
    sc=bpy.context.scene
    # Black foil extends the lower lip of the lamp shade.
    flag=brick('L_Shade • bottom lip',(354,80,13),(6,560,124),material('L_Black wrap','#17171B'))
    flag.rotation_euler.x=.122
    lamp=area('L_Filament • grazing',(.51,.16,.149),(-.047,-.054,0),(1,.54,.213),10.1,.091,.064)
    for fr,q in [(1,0),(19,.1),(44,1),(61,.72),(89,-.08),(112,.19)]:
        lamp.location.y=.16+.025*q
        lamp.location.z=.149-.003*q
        lamp.keyframe_insert(data_path='location',frame=fr)
    area('L_Cold apron',(-.48,.21,.65),(0,0,0),(.277,.467,1),4.64,1.4,.83)
    # One warm reflection of the lit shade, restricted to specular paths.
    glint=area('L_Filament • reflection in the shade',(-.334,.258,.334),(-.216,.006,0),(1,.831,.649),.186,.039,.3)
    glint.visible_diffuse=False
    glint.rotation_euler.rotate_axis('Z',.48)
    for frame,q in [(1,0),(19,.1),(44,1),(61,.72),(89,-.08),(112,.19)]:
        glint.location.y=.258+.042*q
        glint.location.x=-.334-.008*q
        glint.keyframe_insert(data_path='location',frame=frame)
    filmlook.lens(sc,grain=.041,grain_size=1.35,chroma=.23,halation=.049,chromatic=.00045,distortion=-.0007,vignette=.362)
