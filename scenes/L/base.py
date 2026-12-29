"""L | Through the roof. Author in millimetres, shoot in metres."""
import math
import bpy
import shared,filmlook,cuda_setup,shop,paper,tools_on_table

def build_base():
    sc=bpy.context.scene
    r=sc.render
    r.resolution_x,r.resolution_y,r.resolution_percentage=3840,2160,100
    r.fps=24
    r.fps_base=1
    r.compositor_device='CPU'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    print('L devices',cuda_setup.enable_cuda(sc))
    sc.cycles.samples=64
    sc.cycles.use_denoising=True
    sc.cycles.denoiser='OPENIMAGEDENOISE'
    sc.cycles.denoising_use_gpu=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_min_samples=16
    sc.cycles.adaptive_threshold=.012
    sc.cycles.max_bounces=4
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=2
    sc.cycles.sample_clamp_indirect=3
    sc.cycles.filter_width=1.38
    filmlook.motion_blur(sc,.5)
    sc['provenance']='Filmed reconstruction of the observing stations of Concorde 001. Original drawing.'
    sc.world=bpy.data.worlds.new('L_Gando before dawn')
    sc.world.use_nodes=True
    sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.067,.093,.169,1)
    camera=bpy.data.cameras.new('Spherical 60')
    camera.sensor_width=36
    camera.sensor_fit='HORIZONTAL'
    camera.lens=60
    camera.clip_start=.01
    camera.clip_end=8
    camera.dof.use_dof=True
    camera.dof.focus_distance=.874
    camera.dof.aperture_fstop=12
    camera.dof.aperture_blades=9
    o=bpy.data.objects.new('CAM_S1',camera)
    sc.collection.objects.link(o)
    sc.camera=o
    # Parallel to the baseline. Cut in at speed, long deceleration after the midpoint.
    elev=math.radians(55)
    o.rotation_euler=(math.pi/2-elev,0,0)
    for fr in range(0,114):
        t=(fr-1)/111
        u=.7*t+1.5*t**2-1.2*t**3
        o.location=(.013-.036*u,-.88*math.cos(elev),.88*math.sin(elev))
        o.keyframe_insert(data_path='location',frame=fr)
    shop.table()
    paper.form()
    tools_on_table.steel()
    tools_on_table.pencil()
    setup_shot('S1')
def setup_shot(shot_id):
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+shot_id]
    sc.frame_start=1
    sc.frame_end=112
    sc.frame_set(1)
