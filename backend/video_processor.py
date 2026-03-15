import os
import tempfile
import logging
from pathlib import Path
import subprocess

import yt_dlp
from faster_whisper import WhisperModel

logger = logging.getLogger(__name__)

# Initialize Whisper model (using tiny for max speed)
WHISPER_MODEL = "tiny.en"
whisper_model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")


class VideoProcessor:
    """Handles video downloading, audio extraction, and transcription."""

    def __init__(self):
        self.tmp_dir = Path(tempfile.gettempdir()) / "novalecture"
        self.tmp_dir.mkdir(exist_ok=True)

    def download_youtube_audio(self, url: str) -> str:
        """Download audio from a YouTube video."""
        logger.info(f"Downloading YouTube audio: {url}")
        output_template = str(self.tmp_dir / "%(id)s.%(ext)s")
        
        ydl_opts = {
            'format': 'bestaudio/best',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'wav',
                'preferredquality': '192',
            }],
            'outtmpl': output_template,
            'quiet': True,
            'nocheckcertificate': True,
            'cookiesfrombrowser': ('safari',), # Extract cookies from Safari
            'extractor_args': {
                'youtube': ['player_client=android', 'player_skip=webpage']
            }
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                audio_path = str(self.tmp_dir / f"{info['id']}.wav")
                return audio_path
        except Exception as e:
            logger.error(f"Failed to download YouTube video: {e}")
            raise Exception(f"Failed to process YouTube URL: {str(e)}")

    def extract_audio_from_file(self, video_path: str) -> str:
        """Extract audio from a local video file as WAV using FFmpeg directly."""
        logger.info(f"Extracting audio from file: {video_path}")
        try:
            video_name = Path(video_path).stem
            audio_path = str(self.tmp_dir / f"{video_name}.wav")
            
            # Using subprocess to call FFmpeg directly to avoid pydub Python 3.14 issues
            # For hackathon demo speed (<10s), truncate to first 2 minutes (-t 120)
            cmd = [
                "ffmpeg", 
                "-y",              # overwrite if exists
                "-i", video_path,  # input file
                "-vn",             # disable video
                "-t", "120",       # truncate to first 2 minutes for demo speed
                "-acodec", "pcm_s16le", # explicit WAV codec
                "-ar", "16000",    # 16 kHz sample rate
                "-ac", "1",        # mono channel
                audio_path         # output file
            ]
            
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return audio_path
        except subprocess.CalledProcessError as e:
            logger.error(f"FFmpeg failed: {e}")
            raise Exception(f"Failed to extract audio from video using FFmpeg: {str(e)}")
        except Exception as e:
            logger.error(f"Failed to extract audio: {e}")
            raise Exception(f"Failed to extract audio from video: {str(e)}")

    def transcribe_audio(self, audio_path: str) -> str:
        """Transcribe audio to text using faster-whisper."""
        logger.info(f"Transcribing audio: {audio_path}")
        try:
            segments, info = whisper_model.transcribe(
                audio_path, 
                beam_size=5,
                language="en",
                condition_on_previous_text=False
            )
            
            logger.info(f"Detected language '{info.language}' with probability {info.language_probability}")
            
            transcript_parts = []
            for segment in segments:
                transcript_parts.append(segment.text)
                
            full_transcript = " ".join(transcript_parts)
            logger.info(f"Transcription complete. Length: {len(full_transcript)} chars")
            
            return full_transcript
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            raise Exception(f"Failed to transcribe audio: {str(e)}")

    def process_video_file(self, video_path: str) -> str:
        """End-to-end processing for local video."""
        try:
            audio_path = self.extract_audio_from_file(video_path)
            transcript = self.transcribe_audio(audio_path)
            
            # Cleanup audio
            if os.path.exists(audio_path):
                os.remove(audio_path)
                
            return transcript
        except Exception as e:
            raise e

    def process_youtube_url(self, url: str) -> str:
        """End-to-end processing for YouTube video."""
        try:
            audio_path = self.download_youtube_audio(url)
            transcript = self.transcribe_audio(audio_path)
            
            # Cleanup audio
            if os.path.exists(audio_path):
                os.remove(audio_path)
                
            return transcript
        except Exception as e:
            raise e

# Singleton
video_processor = VideoProcessor()
