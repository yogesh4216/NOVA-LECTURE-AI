import os
import json
import logging
import uuid
from pathlib import Path
from gtts import gTTS
from moviepy import AudioFileClip, ImageClip, concatenate_videoclips, vfx
from PIL import Image, ImageDraw, ImageFont

from nova_client import nova_client

logger = logging.getLogger(__name__)

class VisualKitGenerator:
    def __init__(self):
        self.output_dir = Path("/tmp/novalecture_exports")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        # Ensure file logging is active for this module too
        if not logger.handlers:
            fh = logging.FileHandler("/tmp/video_generator.log")
            fh.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
            logger.addHandler(fh)

    def generate_explainer_video(self, lecture_id: str, transcript: str) -> str:
        """Generate an mp4 explainer video from the transcript."""
        logger.info(f"[{lecture_id}] Generating MP4 explainer video...")
        try:
            json_str = nova_client.generate_video_script(transcript)
            start = json_str.find('{')
            end = json_str.rfind('}') + 1
            if start != -1 and end != 0:
                json_str = json_str[start:end]
                
            data = json.loads(json_str)
            scenes = data.get("scenes", [])
            
            video_clips = []
            
            # Temporary directory for scene assets
            temp_assets = Path(f"/tmp/video_assets_{lecture_id}")
            temp_assets.mkdir(exist_ok=True)
            
            # ImageMagick is often missing or broken, so we generate image slides via Pillow,
            # then render those static images with audio using moviepy.
            for i, scene in enumerate(scenes):
                text = scene.get("visual_text", "")
                narration = scene.get("narration", "")
                
                # 1. Generate Voiceover TTS
                tts_path = str(temp_assets / f"scene_{i}.mp3")
                tts = gTTS(text=narration, lang='en', slow=False)
                tts.save(tts_path)
                
                audio_clip = AudioFileClip(tts_path)
                duration = audio_clip.duration + 0.5 # Add a small buffer
                
                # 2. Pick a background image (loop through downloaded ones)
                bg_index = i % 4
                bg_path = f"/tmp/video_assets_backgrounds/bg_{bg_index}.jpg"
                
                # Setup slide with Pillow
                img_path = str(temp_assets / f"slide_{i}.png")
                self._create_text_slide_image(text, bg_path, img_path)
                
                # 3. Create Moviepy ImageClip
                img_clip = ImageClip(img_path).with_duration(duration)
                
                # Apply crossfadein transition (skip for first scene)
                video_scene = img_clip.with_audio(audio_clip)
                if i > 0:
                    video_scene = video_scene.with_effects([vfx.CrossFadeIn(1.0)])
                
                video_clips.append(video_scene)
                
            # 4. Concatenate and Export
            final_video = concatenate_videoclips(video_clips, method="compose")
            output_path = str(self.output_dir / f"{lecture_id}_explainer.mp4")
            
            # Use extremely fast preset for hackathon demo
            final_video.write_videofile(output_path, fps=24, codec="libx264", audio_codec="aac", preset="ultrafast", logger=None)
            
            # Cleanup clips
            for clip in video_clips:
                clip.close()
            final_video.close()
                
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate Video: {e}")
            raise

    def _create_text_slide_image(self, text: str, bg_path: str, output_path: str):
        """Helper to create a 1920x1080 slide image with centered text over a background image using Pillow."""
        width, height = 1920, 1080
        
        # Load background image and resize
        if os.path.exists(bg_path):
            img = Image.open(bg_path).convert('RGB')
            # Crop to 16:9
            w, h = img.size
            if w/h > 16/9:
                new_w = int(h * 16/9)
                left = (w - new_w) / 2
                img = img.crop((left, 0, left + new_w, h))
            else:
                new_h = int(w * 9/16)
                top = (h - new_h) / 2
                img = img.crop((0, top, w, top + new_h))
            img = img.resize((width, height), Image.Resampling.LANCZOS)
            
            # Add a dark semi-transparent overlay to make text readable
            overlay = Image.new('RGBA', (width, height), color=(0, 0, 0, 150))
            img.paste(overlay, (0, 0), overlay)
        else:
            img = Image.new('RGB', (width, height), color=(15, 17, 21))
            
        draw = ImageDraw.Draw(img)
        
        # Load a default font. If a clean ttf isn't found, use basic
        try:
            # Try to find Arial or Helvetica on Mac
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 80)
        except:
            font = ImageFont.load_default()
            
        # Very rough text wrapping
        words = text.split()
        lines = []
        current_line = []
        for word in words:
            current_line.append(word)
            test_text = " ".join(current_line)
            # Check length (approximate)
            if len(test_text) > 40:
                current_line.pop()
                lines.append(" ".join(current_line))
                current_line = [word]
        if current_line:
            lines.append(" ".join(current_line))
            
        # Draw text lines centered
        y_text = height / 2 - (len(lines) * 50)
        for line in lines:
            # textbbox gives (left, top, right, bottom)
            bbox = draw.textbbox((0, 0), line, font=font)
            w = bbox[2] - bbox[0]
            draw.text(((width - w) / 2, y_text), line, font=font, fill=(255, 255, 255))
            y_text += 100
            
        img.save(output_path)

visual_kit_generator = VisualKitGenerator()
