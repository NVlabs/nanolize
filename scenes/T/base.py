"""A 50 mm rostrum camera looking straight down at a full-bleed title card."""
import bpy
import cuda_setup
import filmlook
import shared
import plates

W, H = 3840, 2160
FPS, FRAMES = 24, 140
GATE, LENS, HEIGHT = 36.0, 50.0, 2.0
PITCH = HEIGHT * GATE / (LENS * W)
FACES = ('PRINT.Title', 'PRINT.Credits')


def _camera(scene):
    lens = bpy.data.cameras.new('50 mm spherical')
    lens.lens = LENS
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = GATE
    lens.sensor_height = GATE * H / W
    lens.clip_start = .05
    lens.clip_end = 100
    lens.dof.focus_distance = HEIGHT
    lens.passepartout_alpha = 1.0
    cam = bpy.data.objects.new('CAM_S1', lens)
    scene.collection.objects.link(cam)
    cam.location = (0, 0, HEIGHT)
    cam.lock_location = cam.lock_rotation = cam.lock_scale = (True, True, True)
    scene.camera = cam
    filmlook.dof(cam, 'close', fstop=8.0)


def _card():
    # Front surface is exactly at focus. The stock spans 120% of the field.
    kit = shared._Kit('PRINT')
    black = kit.mat('Black stock', '000000', rough=1)
    black.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value = 0
    card = kit.box('Matte black', (0,0,-.00072), (1.2*W*PITCH,1.2*H*PITCH,.0012), black, None)
    card['Title'] = '\n'.join(plates.TITLE)
    card['Credits'] = '\n'.join(plates.CREDITS)
    card['mm per pixel'] = PITCH*1000

    # Two layers of 60 micron film on the black stock. Each line lives on
    # one clear strip, with all the lines of a card sharing its exposure.
    labels = ('Title', 'Mission and date', 'Credits 1 - Film', 'Credits 2 - Makers',
              'Credits 3 - Cycles', 'Credits 4 - NASA', 'Credits 5 - Motion capture',
              'Credits 6 - Harness')
    inks = [bpy.data.materials.new(name) for name in FACES]
    for ink in inks:
        ink.diffuse_color = shared._rgba(shared.PORCELAIN)
    copy = plates.TITLE + plates.CREDITS
    for i, (label, body, box) in enumerate(zip(labels, copy, plates.STRIPS, strict=True)):
        layer = int(i >= len(plates.TITLE))
        z = -.00006*layer
        pitch = PITCH * (HEIGHT-z)/HEIGHT
        l,t,r,b = box
        corners = ((l,b),(r,b),(r,t),(l,t))
        points = [((x-W/2)*pitch,(H/2-y)*pitch,z) for x,y in corners]
        strip = kit.mesh(label, points, [(0,1,2,3)], inks[layer], None)
        strip['Copy'] = body
        uv = strip.data.uv_layers.new(name='Gate')
        for j,(x,y) in enumerate(corners):
            uv.data[j].uv = ((x-plates.LEFT)/(W-2*plates.LEFT),
                             (H-plates.TOP-y)/(H-2*plates.TOP))


def build_base():
    sc = bpy.context.scene
    cuda_setup.enable_cuda(sc)
    r, c = sc.render, sc.cycles
    r.resolution_x, r.resolution_y = W, H
    r.resolution_percentage = 100
    r.pixel_aspect_x = r.pixel_aspect_y = 1
    r.fps, r.fps_base = FPS, 1.0
    r.compositor_device = 'CPU'
    r.use_motion_blur = False
    r.film_transparent = False
    r.dither_intensity = 0
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '8'
    sc.world = bpy.data.worlds.new('Black surround')
    sc.world.color = (0,0,0)
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0
    # Each primary ray sees an already optically filtered print. Keep the
    # sample footprint within that texel. A denoiser would blur it again.
    c.pixel_filter_type = 'BLACKMAN_HARRIS'
    c.filter_width = 0.39
    c.samples = 32
    c.use_adaptive_sampling = True
    c.adaptive_min_samples = 16
    c.adaptive_threshold = .015
    c.use_denoising = False
    c.use_animated_seed = False
    c.seed = 1969
    c.max_bounces = 0
    c.transparent_max_bounces = 4
    _camera(sc)
    _card()
    for frame, name in [(1,'After J.S6'), (7,'Title'), (60,'Clear title'),
                        (66,'Black'), (71,'Credits in'), (77,'Full credits'),
                        (117,'Master hold'), (140,'Last frame')]:
        sc.timeline_markers.new(name, frame=frame)
    setup_shot('S1')


def setup_shot(shot_id):
    if shot_id != 'S1':
        raise ValueError(shot_id)
    sc = bpy.context.scene
    sc.camera = bpy.data.objects['CAM_' + shot_id]
    sc.frame_start, sc.frame_end = 1, FRAMES
    sc.frame_set(1)
