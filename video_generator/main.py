import logging
import uuid
import os
from typing import Optional
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from contextlib import asynccontextmanager

from video_generator import visual_kit_generator

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("/tmp/video_generator.log")
    ]
)
logger = logging.getLogger(__name__)

# Temporary in-memory state tracking DB
video_tasks_db = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🎬 Video Generator Backend starting up...")
    yield
    logger.info("Video Generator Backend shutting down.")

app = FastAPI(title="Video Generator MS", lifespan=lifespan)

# CORS config
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/exports", StaticFiles(directory="/tmp/novalecture_exports"), name="exports")

class VideoRequest(BaseModel):
    transcript: str
    lecture_id: Optional[str] = None

def generate_video_task(lecture_id: str, transcript: str):
    try:
        video_tasks_db[lecture_id] = {"status": "processing"}
        mp4_path = visual_kit_generator.generate_explainer_video(lecture_id, transcript)
        
        base_url = "http://localhost:8001/exports"
        final_url = f"{base_url}/{os.path.basename(mp4_path)}"
        
        video_tasks_db[lecture_id] = {
            "status": "completed",
            "url": final_url
        }
        logger.info(f"[{lecture_id}] MP4 generation complete!")
    except Exception as e:
        logger.error(f"Failed to generate video for {lecture_id}: {str(e)}")
        video_tasks_db[lecture_id] = {
            "status": "failed",
            "error": str(e)
        }

@app.post("/api/generate-video")
async def start_generation(req: VideoRequest, background_tasks: BackgroundTasks):
    lecture_id = req.lecture_id or str(uuid.uuid4())
    logger.info(f"Started video generation for {lecture_id}")
    background_tasks.add_task(generate_video_task, lecture_id, req.transcript)
    return {"lecture_id": lecture_id, "status": "processing"}

@app.get("/api/video-status/{lecture_id}")
async def get_status(lecture_id: str):
    if lecture_id not in video_tasks_db:
        raise HTTPException(status_code=404, detail="Task not found")
    return video_tasks_db[lecture_id]

if __name__ == "__main__":
    import uvicorn
    # Using 8001 so it doesn't conflict with main backend on 8000
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True)
