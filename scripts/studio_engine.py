import os
import sys
import time
import json
import asyncio
import tempfile
import urllib.parse
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont

if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.LANCZOS

from google import genai
from moviepy.editor import (
    ImageClip,
    AudioFileClip,
    CompositeVideoClip,
    concatenate_videoclips,
)

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
client = genai.Client(api_key=GEMINI_API_KEY)

os.makedirs("output", exist_ok=True)


def generate_pro_script(custom_topic: str, num_scenes: int = 5):
    topic_instruction = (
        f"Custom Story Topic: {custom_topic}"
        if custom_topic.strip()
        else "Invent a hilarious Dubai construction site comedy where a strict Indian supervisor inspects a goofy helper's funny mistake."
    )

    prompt = f"""
You are a Pixar-style 3D comedy director creating a {num_scenes}-scene vertical 9:16 viral Reel for "Elite Workforce Solutions" (UAE skilled workers & Dubai site comedy).
{topic_instruction}

Keep character appearances consistent across EVERY scene (same outfits, faces, setting).
Return ONLY valid JSON:
{{
  "episode_title": "Catchy English Title",
  "fb_caption": "2 punchy Hinglish lines with emojis",
  "hashtags": "#DubaiJobs #UAEWorkforce #HindiComedy #DubaiLife #Reels",
  "scenes": [
    {{
      "scene_number": 1,
      "character_role": "supervisor OR helper OR narrator",
      "camera_motion": "zoom_in OR zoom_out",
      "image_prompt": "Detailed 3D Pixar-style animated vertical 9:16 scene, sunny Dubai construction site with Burj Khalifa in background, expressive cartoon characters, vibrant lighting, cinematic depth of field, NO text or watermarks",
      "hindi_dialogue": "Short, punchy, funny spoken Hindi dialogue (1-2 sentences, natural comedy timing)",
      "subtitle": "Short bold Hinglish subtitle (max 8 words)"
    }}
  ]
}}
"""
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"},
    )
    return json.loads(response.text)


def generate_fallback_scene(save_path: str, seed: int):
    img = Image.new("RGB", (720, 1280), (20, 45, 90))
    draw = ImageDraw.Draw(img)
    for y in range(1280):
        r = int(255 - (y / 1280) * 180)
        g = int(165 - (y / 1280) * 110)
        b = int(60 + (y / 1280) * 140)
        draw.line([(0, y), (720, y)], fill=(max(0, r), max(0, g), min(255, b)))
    draw.rectangle([(0, 920), (720, 1280)], fill=(210, 165, 95))
    draw.polygon([(345, 220), (375, 220), (395, 920), (325, 920)], fill=(210, 230, 245))
    img.save(save_path)
    print("  -> Rendered via Backup Studio Scene")


def generate_3d_frame(image_prompt: str, save_path: str, seed: int):
    short_prompt = image_prompt[:320]
    encoded = urllib.parse.quote(short_prompt)
    urls = [
        f"https://image.pollinations.ai/prompt/{encoded}?width=720&height=1280&nologo=true&model=flux&seed={seed}",
        f"https://image.pollinations.ai/prompt/{encoded}?width=720&height=1280&nologo=true&model=turbo&seed={seed + 7}",
        f"https://image.pollinations.ai/prompt/{encoded}?width=720&height=1280&nologo=true&seed={seed + 19}",
    ]
    headers = {"User-Agent": "Mozilla/5.0 (EWS-Studio/1.0)"}

    for attempt, url in enumerate(urls, start=1):
        try:
            r = requests.get(url, headers=headers, timeout=90)
            ctype = r.headers.get("Content-Type", "")
            if r.status_code == 200 and "image" in ctype and len(r.content) > 5000:
                with open(save_path, "wb") as f:
                    f.write(r.content)
                print(f"  -> Rendered via AI 3D Engine (Try {attempt})")
                return
            print(f"  -> Retry {attempt}: status={r.status_code}, waiting 4s...")
        except Exception as e:
            print(f"  -> Retry {attempt} error: {e}")
        time.sleep(4)

    generate_fallback_scene(save_path, seed)


async def synthesize_character_voice(text: str, role: str, audio_path: str):
    if role == "supervisor":
        voice, rate, pitch = "hi-IN-MadhurNeural", "+0%", "-6Hz"
    elif role == "helper":
        voice, rate, pitch = "hi-IN-MadhurNeural", "+10%", "+12Hz"
    else:
        voice, rate, pitch = "hi-IN-SwaraNeural", "+5%", "+0Hz"

    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await communicate.save(audio_path)


def render_subtitle_overlay(img_path: str, subtitle_text: str, brand_tag: str, out_path: str):
    img = Image.open(img_path).convert("RGB").resize((720, 1280))
    draw = ImageDraw.Draw(img, "RGBA")

    draw.rounded_rectangle([(180, 45), (540, 95)], radius=20, fill=(0, 0, 0, 150))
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
        fill=(15, 15, 20, 195),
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

    img.save(out_path)


def apply_camera_motion(img_path: str, duration: float, motion: str):
    base_clip = ImageClip(img_path).set_duration(duration)
    if motion == "zoom_out":
        moved = base_clip.resize(lambda t: 1.12 - 0.10 * (t / duration))
    else:
        moved = base_clip.resize(lambda t: 1.0 + 0.10 * (t / duration))
    return CompositeVideoClip([moved.set_position("center")], size=(720, 1280))


def main():
    topic = sys.argv[1] if len(sys.argv) > 1 else ""
    scenes_count = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 5

    print(f"=== EWS AI Video Studio Started | Scenes: {scenes_count} ===")
    data = generate_pro_script(topic, scenes_count)
    print(f"Episode Title: {data['episode_title']}")

    temp_dir = tempfile.mkdtemp()
    final_clips = []

    for idx, scene in enumerate(data["scenes"]):
        print(f"[Scene {idx + 1}/{len(data['scenes'])}] Role: {scene.get('character_role')} | {scene['subtitle']}")
        raw_img = os.path.join(temp_dir, f"raw_{idx}.jpg")
        framed_img = os.path.join(temp_dir, f"framed_{idx}.jpg")
        voice_mp3 = os.path.join(temp_dir, f"voice_{idx}.mp3")

        if idx > 0:
            time.sleep(3)

        generate_3d_frame(scene["image_prompt"], raw_img, seed=1000 + idx)
        render_subtitle_overlay(raw_img, scene["subtitle"], "ELITE WORKFORCE UAE", framed_img)
        asyncio.run(synthesize_character_voice(scene["hindi_dialogue"], scene.get("character_role", "helper"), voice_mp3))

        audio_clip = AudioFileClip(voice_mp3)
        duration = max(audio_clip.duration + 0.35, 3.0)

        video_clip = apply_camera_motion(framed_img, duration, scene.get("camera_motion", "zoom_in"))
        video_clip = video_clip.set_audio(audio_clip)
        final_clips.append(video_clip)

    print("Rendering final 9:16 MP4...")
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


if __name__ == "__main__":
    main()
