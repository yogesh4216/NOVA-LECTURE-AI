import os
import json
import uuid
import logging
from pathlib import Path
from fpdf import FPDF
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from gtts import gTTS
from moviepy import AudioFileClip, ColorClip, TextClip, CompositeVideoClip, ImageClip, concatenate_videoclips
from PIL import Image, ImageDraw, ImageFont

from nova_client import nova_client

logger = logging.getLogger(__name__)

class VisualKitGenerator:
    def __init__(self):
        self.output_dir = Path("/tmp/novalecture_exports")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        # Ensure file logging is active for this module too
        if not logger.handlers:
            fh = logging.FileHandler("/tmp/novalecture_backend.log")
            fh.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
            logger.addHandler(fh)

    def _sanitize_text(self, text: str) -> str:
        """Strip characters outside Latin-1 range so fpdf2 helvetica font won't crash."""
        return text.encode('latin-1', errors='replace').decode('latin-1')

    def generate_pdf_notes(self, lecture_id: str, transcript: str) -> str:
        """Generate structured PDF study notes from the transcript."""
        logger.info(f"[{lecture_id}] Generating PDF notes...")
        try:
            markdown_content = nova_client.generate_notes_markdown(transcript)
            
            # Simple FPDF setup
            pdf = FPDF()
            pdf.set_auto_page_break(auto=True, margin=15)
            pdf.add_page()
            
            # Use built-in Helvetica (Latin-1 only, no Unicode bullets)
            pdf.set_font("Helvetica", size=12)
            
            # Very basic markdown rendering
            lines = markdown_content.split('\n')
            base_margin = pdf.l_margin
            for line in lines:
                clean = self._sanitize_text(line.replace('**', '').replace('•', '-'))
                # Reset margin/x for every line
                pdf.set_left_margin(base_margin)
                pdf.set_x(base_margin)
                if line.startswith('# '):
                    pdf.ln(3)
                    pdf.set_font("Helvetica", 'B', 16)
                    pdf.multi_cell(0, 10, text=clean.lstrip('# '))
                    pdf.set_font("Helvetica", size=12)
                elif line.startswith('##') or line.startswith('###'):
                    pdf.ln(2)
                    pdf.set_font("Helvetica", 'B', 13)
                    pdf.multi_cell(0, 9, text=clean.lstrip('# '))
                    pdf.set_font("Helvetica", size=12)
                elif line.startswith('- ') or line.startswith('* '):
                    pdf.set_left_margin(base_margin + 8)
                    pdf.set_x(base_margin + 8)
                    pdf.multi_cell(0, 7, text='- ' + clean[2:])
                    pdf.set_left_margin(base_margin)
                else:
                    stripped = clean.strip()
                    if stripped:
                        pdf.multi_cell(0, 8, text=stripped)
            
            output_path = str(self.output_dir / f"{lecture_id}_notes.pdf")
            pdf.output(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate PDF: {e}")
            raise

    def generate_pptx(self, lecture_id: str, transcript: str) -> str:
        """Generate an animated PowerPoint presentation from the transcript."""
        logger.info(f"[{lecture_id}] Generating PPTX...")
        try:
            json_str = nova_client.generate_pptx_json(transcript)
            # Find JSON payload if Nova wrapped it
            start = json_str.find('{')
            end = json_str.rfind('}') + 1
            if start != -1 and end != 0:
                json_str = json_str[start:end]
                
            data = json.loads(json_str)
            slides_data = data.get("slides", [])
            
            prs = Presentation()
            
            for slide_dict in slides_data:
                slide_type = slide_dict.get("type", "content")
                title = slide_dict.get("title", "")
                
                if slide_type == "title":
                    slide_layout = prs.slide_layouts[0] # Title slide
                    slide = prs.slides.add_slide(slide_layout)
                    title_shape = slide.shapes.title
                    subtitle_shape = slide.placeholders[1]
                    
                    title_shape.text = title
                    subtitle_shape.text = slide_dict.get("subtitle", "")
                else:
                    slide_layout = prs.slide_layouts[1] # Title and Content
                    slide = prs.slides.add_slide(slide_layout)
                    title_shape = slide.shapes.title
                    body_shape = slide.placeholders[1]
                    
                    title_shape.text = title
                    tf = body_shape.text_frame
                    
                    for bullet in slide_dict.get("bullets", []):
                        p = tf.add_paragraph()
                        p.text = bullet
                        p.level = 0
            
            output_path = str(self.output_dir / f"{lecture_id}_presentation.pptx")
            prs.save(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate PPTX: {e}")
            raise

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
                
                # 2. Generate Slide Image via Pillow
                img_path = str(temp_assets / f"slide_{i}.png")
                self._create_text_slide_image(text, img_path)
                
                # 3. Create Moviepy ImageClip
                img_clip = ImageClip(img_path).with_duration(duration)
                
                # Crossfade transition (fade in slightly) # NOTE: native crossfade requires compose
                # For hackathon, just direct cuts are safest and fastest to render
                video_scene = img_clip.with_audio(audio_clip)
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

    def _create_text_slide_image(self, text: str, output_path: str):
        """Helper to create a 1920x1080 slide image with centered text using Pillow."""
        width, height = 1920, 1080
        # Dark modern background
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
