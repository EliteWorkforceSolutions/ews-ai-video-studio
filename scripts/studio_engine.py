import os
import sys
import json
import shutil
import asyncio
import tempfile
import subprocess
import edge_tts
from PIL import Image, ImageDraw, ImageFont

if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.LANCZOS

from google import genai
from moviepy.editor import (
    VideoFileClip,
    ImageClip,
    AudioFileClip,
    CompositeVideoClip,
    concatenate_videoclips,
)

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
client = genai.Client(api_key=GEMINI_API_KEY)

os.makedirs("output", exist_ok=True)


def fallback_script(num_scenes: int = 5):
    base = [
        ("supervisor", "scold", "Oye helper! Helmet ulta kyun pehna hai?", "Helmet seedha pehen bhai!"),
        ("helper", "panic", "Sir, garmi mein AC wala helmet dhundh raha tha!", "AC helmet mil nahi raha!"),
        ("supervisor", "look_around", "Burj Khalifa ke saamne stand-up comedy band kar!", "Kaam par dhyan de!"),
        ("helper", "celebrate", "Kal se pakka time par aur full speed!", "Kal se full speed!"),
        ("supervisor", "scold", "Elite Workforce UAE join karo, kaam seekho!", "Elite Workforce UAE!"),
    ]
    scenes = []
    for i in range(num_scenes):
        role, action, dialogue, sub = base[i % len(base)]
        scenes.append(
            {
                "scene_number": i + 1,
                "character_role": role,
                "action_type": action,
                "hindi_dialogue": dialogue,
                "subtitle": sub,
            }
        )
    return {
        "episode_title": "Dubai Site Comedy",
        "fb_caption": "Supervisor vs Helper at Dubai site! 😂🏗️",
        "hashtags": "#DubaiJobs #UAEWorkforce #HindiComedy #DubaiLife #Reels",
        "scenes": scenes,
    }


def generate_pro_script(custom_topic: str, num_scenes: int = 5):
    topic_instruction = (
        f"Custom Story Topic: {custom_topic}"
        if custom_topic.strip()
        else "Invent a hilarious Dubai construction site comedy where a strict Indian supervisor catches a goofy helper doing something silly."
    )

    prompt = f"""
You are a 3D animation comedy director creating a {num_scenes}-scene vertical 9:16 Reel for "Elite Workforce Solutions" (UAE skilled workers & Dubai site comedy).
{topic_instruction}

Return ONLY valid JSON:
{{
  "episode_title": "Catchy English Title",
  "fb_caption": "2 punchy Hinglish lines with emojis",
  "hashtags": "#DubaiJobs #UAEWorkforce #HindiComedy #DubaiLife #Reels",
  "scenes": [
    {{
      "scene_number": 1,
      "character_role": "supervisor OR helper",
      "action_type": "scold OR panic OR celebrate OR look_around",
      "hindi_dialogue": "Short, punchy, funny spoken Hindi dialogue (1-2 sentences)",
      "subtitle": "Short bold Hinglish subtitle (max 8 words)"
    }}
  ]
}}
"""
    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config={"response_mime_type": "application/json"},
        )
        raw = (response.text or "").strip()
        if raw.startswith("```"):
            raw = raw.strip("`").replace("json", "", 1).strip()
        data = json.loads(raw)
        if not data.get("scenes"):
            return fallback_script(num_scenes)
        return data
    except Exception as e:
        print(f"Script fallback triggered: {e}")
        return fallback_script(num_scenes)


async def synthesize_character_voice(text: str, role: str, audio_path: str):
    if role == "supervisor":
        voice, rate, pitch = "hi-IN-MadhurNeural", "+0%", "-6Hz"
    else:
        voice, rate, pitch = "hi-IN-MadhurNeural", "+10%", "+12Hz"

    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await communicate.save(audio_path)


def create_overlay_png(subtitle_text: str, brand_tag: str, png_path: str):
    img = Image.new("RGBA", (720, 1280), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([(180, 45), (540, 95)], radius=20, fill=(0, 0, 0, 175))
    try:
        font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
        font_top = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
    except Exception:
        font_sub = ImageFont.load_default()
        font_top = ImageFont.load_default()

    draw.text((205, 58), brand_tag, fill=(255, 215, 0, 255), font=font_top)

    draw.rounded_rectangle(
        [(35, 1010), (685, 1185)],
        radius=24,
        fill=(15, 15, 20, 210),
        outline=(255, 204, 0, 255),
        width=4,
    )

    words = subtitle_text.split()
    lines, current = [], ""
    for w in words:
        test = (current + " " + w).strip()
        if len(test) <= 26:
            current = test
        else:
            lines.append(current)
            current = w
    if current:
        lines.append(current)

    y_text = 1035
    for line in lines[:3]:
        draw.text((65, y_text), line, fill=(255, 255, 255, 255), font=font_sub)
        y_text += 44

    img.save(png_path)


BLENDER_SCRIPT = r"""
import os
import sys
import math
import bpy

argv = sys.argv
argv = argv[argv.index("--") + 1:]
out_dir = argv[0]
frames_total = int(argv[1])
role = argv[2]
action_type = argv[3]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.render.resolution_x = 720
scene.render.resolution_y = 1280
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = frames_total
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = os.path.join(out_dir, "frame_")

world = bpy.data.worlds.new("DubaiSky")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.45, 0.72, 0.96, 1.0)
    bg.inputs[1].default_value = 1.0

def make_mat(name, rgba):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = rgba
    return mat

mat_sand = make_mat("Sand", (0.86, 0.72, 0.50, 1.0))
mat_tower = make_mat("BurjSilver", (0.75, 0.82, 0.90, 1.0))
mat_skin = make_mat("Skin", (0.76, 0.52, 0.36, 1.0))
mat_orange = make_mat("OrangeVest", (0.98, 0.38, 0.05, 1.0))
mat_blue = make_mat("BlueSuit", (0.12, 0.32, 0.72, 1.0))
mat_white = make_mat("WhiteHelmet", (0.96, 0.96, 0.98, 1.0))
mat_yellow = make_mat("YellowHelmet", (0.98, 0.82, 0.08, 1.0))
mat_dark = make_mat("Dark", (0.08, 0.08, 0.10, 1.0))

bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
bpy.context.active_object.data.materials.append(mat_sand)

tiers = [(2.2, 6, 3), (1.7, 12, 9), (1.3, 18, 15), (0.9, 24, 21), (0.5, 30, 27), (0.15, 38, 34)]
for rad, z_pos, height in tiers:
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=rad, depth=height, location=(0, 26, z_pos))
    bpy.context.active_object.data.materials.append(mat_tower)

def build_character(name, x_pos, body_mat, helmet_mat, scale_z=1.0):
    root = bpy.data.objects.new(name + "_Root", None)
    scene.collection.objects.link(root)
    root.location = (x_pos, 0, 0)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.42, depth=1.1 * scale_z, location=(0, 0, 1.25 * scale_z))
    torso = bpy.context.active_object
    torso.data.materials.append(body_mat)
    torso.parent = root

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.34, location=(0, 0, 2.05 * scale_z))
    head = bpy.context.active_object
    head.data.materials.append(mat_skin)
    head.parent = root

    for side in (-0.12, 0.12):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05, location=(side, -0.30, 2.10 * scale_z))
        eye = bpy.context.active_object
        eye.data.materials.append(mat_dark)
        eye.parent = root

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.37, location=(0, 0, 2.18 * scale_z))
    helmet = bpy.context.active_object
    helmet.scale = (1.05, 1.05, 0.75)
    helmet.data.materials.append(helmet_mat)
    helmet.parent = root

    arms = []
    for side in (-0.55, 0.55):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=0.85, location=(side, 0, 1.35 * scale_z))
        arm = bpy.context.active_object
        arm.data.materials.append(body_mat)
        arm.parent = root
        arms.append(arm)

    return root, head, arms[0], arms[1]

sup_root, sup_head, sup_l_arm, sup_r_arm = build_character("Supervisor", -0.85, mat_orange, mat_white, 1.05)
hlp_root, hlp_head, hlp_l_arm, hlp_r_arm = build_character("Helper", 0.85, mat_blue, mat_yellow, 0.95)

cam_data = bpy.data.cameras.new("MainCam")
cam_obj = bpy.data.objects.new("MainCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj
cam_data.lens = 38

for f in range(1, frames_total + 1):
    t = f / 24.0
    scene.frame_set(f)

    sup_root.location.z = 0.03 * abs(math.sin(t * 4.0))
    hlp_root.location.z = 0.04 * abs(math.sin(t * 5.0 + 1.0))

    if role == "supervisor":
        sup_head.rotation_euler = (0.12 * math.sin(t * 10.0), 0, 0.15 * math.cos(t * 4.0))
        sup_r_arm.rotation_euler = (-1.4 + 0.45 * math.sin(t * 9.0), 0.2, 0)
        hlp_head.rotation_euler = (0.15, 0, -0.25)
        cam_obj.location = (-0.35, -4.6 + 0.25 * (f / frames_total), 1.85)
    else:
        hlp_root.location.z = 0.14 * abs(math.sin(t * 7.0))
        hlp_head.rotation_euler = (0.15 * math.sin(t * 12.0), 0, 0.25 * math.sin(t * 6.0))
        hlp_l_arm.rotation_euler = (-2.2 + 0.5 * math.sin(t * 10.0), 0, -0.3)
        hlp_r_arm.rotation_euler = (-2.2 - 0.5 * math.sin(t * 10.0), 0, 0.3)
        sup_head.rotation_euler = (0, 0, 0.30)
        cam_obj.location = (0.35, -4.6 + 0.25 * (f / frames_total), 1.80)

    cam_obj.rotation_euler = (math.radians(88), 0, 0)

    for obj in (sup_root, sup_head, sup_r_arm, hlp_root, hlp_head, hlp_l_arm, hlp_r_arm, cam_obj):
        obj.keyframe_insert(data_path="location", frame=f)
        obj.keyframe_insert(data_path="rotation_euler", frame=f)

bpy.ops.render.render(animation=True)
"""


def render_blender_clip(blender_py_path: str, out_mp4: str, duration: float, role: str, action: str):
    frames = max(int(duration * 24), 72)
    frames_dir = tempfile.mkdtemp(prefix="bld_frames_")
    try:
        cmd = [
            "blender",
            "-b",
            "-P",
            blender_py_path,
            "--",
            frames_dir,
            str(frames),
            role,
            action,
        ]
        subprocess.run(cmd, check=True)

        ffmpeg_cmd = [
            "ffmpeg",
            "-y",
            "-framerate",
            "24",
            "-i",
            os.path.join(frames_dir, "frame_%04d.png"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            out_mp4,
        ]
        subprocess.run(ffmpeg_cmd, check=True)
    finally:
        shutil.rmtree(frames_dir, ignore_errors=True)


def main():
    topic = sys.argv[1] if len(sys.argv) > 1 else ""
    scenes_count = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 5

    print(f"=== EWS Blender 3D Video Studio Started | Scenes: {scenes_count} ===")
    data = generate_pro_script(topic, scenes_count)
    print(f"Episode Title: {data['episode_title']}")

    temp_dir = tempfile.mkdtemp()
    blender_py = os.path.join(temp_dir, "animate_scene.py")
    with open(blender_py, "w", encoding="utf-8") as f:
        f.write(BLENDER_SCRIPT)

    final_clips = []
    source_clips = []
    final_video = None

    try:
        for idx, scene in enumerate(data["scenes"]):
            role = scene.get("character_role", "helper")
            action = scene.get("action_type", "scold")
            print(f"[Scene {idx + 1}/{len(data['scenes'])}] 3D Render Role: {role} | {scene['subtitle']}")

            voice_mp3 = os.path.join(temp_dir, f"voice_{idx}.mp3")
            raw_3d_mp4 = os.path.join(temp_dir, f"raw3d_{idx}.mp4")
            overlay_png = os.path.join(temp_dir, f"overlay_{idx}.png")

            asyncio.run(synthesize_character_voice(scene["hindi_dialogue"], role, voice_mp3))
            audio_clip = AudioFileClip(voice_mp3)
            duration = max(audio_clip.duration + 0.35, 3.0)

            render_blender_clip(blender_py, raw_3d_mp4, duration, role, action)
            create_overlay_png(scene["subtitle"], "ELITE WORKFORCE UAE", overlay_png)

            base_vid = VideoFileClip(raw_3d_mp4).subclip(0, duration)
            sub_img = ImageClip(overlay_png).set_duration(duration)
            comp = CompositeVideoClip([base_vid, sub_img], size=(720, 1280)).set_audio(audio_clip)
            final_clips.append(comp)
            source_clips.extend([base_vid, sub_img, audio_clip])

        print("Merging all 3D Blender scenes into final MP4...")
        final_video = concatenate_videoclips(final_clips, method="compose")
        output_mp4 = os.path.join("output", "ews_studio_reel.mp4")
        final_video.write_videofile(
            output_mp4,
            fps=24,
            codec="libx264",
            audio_codec="aac",
            threads=2,
            logger=None,
        )

        with open(os.path.join("output", "episode_meta.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print("=== DONE! Saved output/ews_studio_reel.mp4 ===")
    finally:
        for clip in final_clips + source_clips:
            try:
                clip.close()
            except Exception:
                pass
        if final_video is not None:
            try:
                final_video.close()
            except Exception:
                pass
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
