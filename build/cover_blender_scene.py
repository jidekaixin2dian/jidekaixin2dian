"""由 cover.py 在独立的 Blender 5.3 后台进程中调用，渲染透明底三叶结。"""

import argparse
import sys
from math import cos, pi, radians, sin, tau
from pathlib import Path

import bpy
from mathutils import Euler, Quaternion, Vector


def studio(gpu):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    render = scene.render
    render.engine = "CYCLES"
    render.resolution_x = render.resolution_y = 2160
    render.resolution_percentage = 100
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGBA"
    render.image_settings.color_depth = "16"
    render.film_transparent = True
    render.dither_intensity = 0

    cycles = scene.cycles
    cycles.samples = 128
    cycles.use_adaptive_sampling = False
    cycles.max_bounces = 7
    cycles.glossy_bounces = 5
    cycles.diffuse_bounces = 2
    cycles.use_denoising = True
    cycles.seed = 14
    if gpu:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        devices = prefs.get_devices_for_type("OPTIX")
        for device in devices:
            device.use = device.type == "OPTIX"
        if not any(device.use for device in devices):
            raise RuntimeError("找不到 OptiX 设备，请去掉 --gpu 选项。")
        cycles.device = "GPU"

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -1.07
    scene.world = bpy.data.worlds.new("Studio")
    sky = scene.world.node_tree.nodes["Background"]
    sky.inputs["Color"].default_value = (0.128, 0.128, 0.128, 1)
    sky.inputs["Strength"].default_value = 0.295
    return scene


def place(data, location):
    obj = bpy.data.objects.new(data.name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    return obj


def panel(name, location, watts, color, width, height, roll):
    light = bpy.data.lights.new(name, "AREA")
    light.energy = watts
    light.color = color
    light.shape = "RECTANGLE"
    light.size = width
    light.size_y = height
    obj = place(light, location)
    aim = (-Vector(location)).to_track_quat("-Z", "Y")
    obj.rotation_euler = (aim @ Quaternion((0, 0, 1), radians(roll))).to_euler()


def lighting(scene, finish):
    camera = bpy.data.cameras.new("Camera")
    camera.type = "ORTHO"
    camera.ortho_scale = 4.25
    scene.camera = place(camera, (0, 0, 9))

    # 宽灯照出弧面，窄灯只在一部分切边上留下反光。
    warm = (1, 0.75, 0.50) if finish == "pine" else (1, 0.89, 0.77)
    cool = (0.91, 0.931, 1) if finish == "copper" else (0.80, 0.91, 1)
    panel("Sky", (-3, 3, 4), 670, (0.98, 0.99, 1), 5.8, 2.2, 25)
    panel("Bounce", (2, -3, 3), 200, cool, 6, 2, -20)
    panel("Back", (-1.1, 3.5, -1.6), 560, warm, 5.2, 2.3, 8)
    panel("Edge", (-3.4, 1.1, 0.8), 390, warm, 3.6, 0.44, 26)
    panel("Rim", (-3, -1, -2.1), 380, cool, 4.7, 2.6, -10)
    panel("Raking", (4.2, 1.6, -3), 610, cool, 4.7, 1.2, 18)
    panel("Window", (3.5, 1, 0.3), 310, (1, 0.95, 0.89), 4.7, 0.4, -15)
    panel("Fill", (-1.7, -1.8, 4), 74, cool, 4, 0.24, 50)
    panel("Strip", (0.3, -2.5, -1.6), 178, (0.96, 0.98, 1), 3.9, 0.22, -10)
    panel("Softbox", (1.5, 0.4, 5), 120, (1, 0.96, 0.91), 4, 0.39, 42)


def alloy(name, color, roughness, metallic=1):
    material = bpy.data.materials.new(name)
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return material


def brushed_metal(color):
    # 横向坐标沿整条金属带连续，拉丝跟着扭转，在闭合处也能接上。
    material = alloy("Brushed metal", color, 0.35, 0.93)
    nodes = material.node_tree.nodes
    link = material.node_tree.links.new
    across = nodes.new("ShaderNodeAttribute")
    across.attribute_name = "across"
    grain = nodes.new("ShaderNodeTexNoise")
    grain.noise_dimensions = "1D"
    grain.inputs["Scale"].default_value = 116
    grain.inputs["Detail"].default_value = 1
    span = nodes.new("ShaderNodeMapRange")
    span.inputs["To Min"].default_value = 0.19
    span.inputs["To Max"].default_value = 0.52
    link(across.outputs["Fac"], grain.inputs["W"])
    link(grain.outputs["Fac"], span.inputs["Value"])
    link(span.outputs["Result"], nodes["Principled BSDF"].inputs["Roughness"])
    return material


# 线性 RGB。依次为弧面、侧壁、内层倒角和外层倒角。
FINISHES = {
    "titanium": ((0.108, 0.119, 0.128), (0.013, 0.016, 0.020), (0.29, 0.32, 0.34), (0.68, 0.69, 0.71)),
    "pine": ((0.042, 0.117, 0.118), (0.008, 0.024, 0.026), (0.18, 0.307, 0.303), (0.79, 0.715, 0.58)),
    "copper": ((0.275, 0.079, 0.039), (0.041, 0.017, 0.012), (0.39, 0.155, 0.073), (0.95, 0.64, 0.45)),
}


def layers(finish):
    face, side, bevel, rim = FINISHES[finish]
    wall = alloy("Shadow", side, 0.25, 0.91)
    outer = (brushed_metal(face), wall, alloy("Rim", rim, 0.23))
    inner = (wall, wall, alloy("Bevel", bevel, 0.29))
    if finish == "titanium":
        enamel = alloy("Enamel", (0.98, 0.087, 0.009), 0.28, 0.31)
        shader = enamel.node_tree.nodes["Principled BSDF"]
        shader.inputs["Emission Color"].default_value = (1, 0.08, 0.002, 1)
        shader.inputs["Emission Strength"].default_value = 0.24
        middle = (enamel,) * 3
    else:
        middle = inner
    return (outer, inner, inner, middle, inner, inner, outer)


def frame(t):
    # 个人站 plate.js 的三叶结中心线和解析切向量。截面沿整条曲线反转一周。
    r = 1.08 + 0.48 * cos(3 * t)
    dr = -1.44 * sin(3 * t)
    x, y = cos(2 * t), sin(2 * t)
    center = Vector((r * x, r * y, 0.62 * sin(3 * t)))
    tangent = Vector((dr * x - 2 * r * y, dr * y + 2 * r * x, 1.86 * cos(3 * t))).normalized()
    normal = Vector((-tangent.y, tangent.x, 0)).normalized()
    binormal = tangent.cross(normal)
    a = 0.7 - t
    return center, normal * cos(a) + binormal * sin(a), binormal * cos(a) - normal * sin(a)


def cross_section(width):
    # 从右侧中点走到顶点。每条边各有一个材质编号，镜像得到完整的圆角截面。
    half_height, radius, crown = 0.026, 0.013, 0.004
    flat = width - radius
    side = half_height - radius
    quarter = [(width, 0), (width, side)]
    for i in range(1, 9):
        angle = i * pi / 16
        quarter.append((flat + radius * cos(angle), side + radius * sin(angle)))
    for i in range(1, 17):
        u = 1 - i / 16
        quarter.append((flat * u, half_height + crown * (1 - u * u)))
    edges = [1] + [2] * 8 + [0] * 16  # 侧壁、倒角、正面
    half = quarter + [(-x, y) for x, y in reversed(quarter[:-1])]
    section = [(sign * x, sign * y) for sign in (1, -1) for x, y in half[:-1]]
    return section, (edges + edges[::-1]) * 2


def ribbon(index, frames, materials):
    outside = abs(index) == 3
    section, slots = cross_section(0.335 if outside else 0.332)
    offset = 0.063 * index  # 单片最厚 0.060，留 0.003 的缝隙。
    vertices = [
        center + x * u + (y + offset) * v
        for center, u, v in frames for x, y in section
    ]
    count, stride = len(frames), len(section)
    faces = []
    for i in range(count):
        a, b = i * stride, ((i + 1) % count) * stride
        for j in range(stride):
            k = (j + 1) % stride
            faces.append((a + j, a + k, b + k, b + j))

    mesh = bpy.data.meshes.new(f"Ribbon {index:+d}")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    across = mesh.attributes.new("across", "FLOAT", "POINT")
    across.data.foreach_set("value", [x for x, _ in section] * count)
    for material in materials:
        mesh.materials.append(material)
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    mesh.polygons.foreach_set("material_index", slots * count)
    obj = place(mesh, (0, 0, 0))
    obj.rotation_euler = Euler(tuple(map(radians, (-8, -10, 67))), "XYZ")


def main():
    if not bpy.app.background:
        raise RuntimeError("请从 cover.py 启动独立的 Blender 后台进程。")
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--gpu", action="store_true")
    parser.add_argument("--finish", choices=FINISHES, default="titanium")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    scene = studio(args.gpu)
    lighting(scene, args.finish)
    frames = [frame(tau * i / 960) for i in range(960)]
    for index, materials in enumerate(layers(args.finish), start=-3):
        ribbon(index, frames, materials)
    scene.render.filepath = str(args.output.resolve())
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
