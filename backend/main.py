"""
NovaLecture AI Backend — FastAPI server for video processing and Nova 2 Lite reasoning.
"""

import os
import uuid
import logging
from typing import Optional, Dict
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from nova_client import nova_client
from video_processor import video_processor
from visual_kit_generator import visual_kit_generator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("/tmp/novalecture_backend.log")
    ]
)
logger = logging.getLogger(__name__)

# In-memory storage for lectures during demo
# Structure: { lecture_id: { "transcript": str, "summary": str, "status": "processing"|"completed"|"failed", "error": str } }
lectures_db: Dict[str, dict] = {}


# --- Pydantic Models ---

class YouTubeUploadRequest(BaseModel):
    url: str

class QuestionRequest(BaseModel):
    lecture_id: str
    question: str

class ConceptRequest(BaseModel):
    lecture_id: str
    concept: str

class StudyMaterialRequest(BaseModel):
    lecture_id: str

class UploadResponse(BaseModel):
    lecture_id: str
    status: str

class AnswerResponse(BaseModel):
    answer: str

class StudyMaterialResponse(BaseModel):
    materials: str  # JSON string from Nova


# --- App Setup ---

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 NovaLecture backend starting up...")
    logger.info(f"   Model: {nova_client.model_id}")
    logger.info(f"   Mock mode: {nova_client.use_mock}")
    yield
    logger.info("NovaLecture backend shutting down.")

app = FastAPI(
    title="NovaLecture AI",
    description="Lecture understanding with Amazon Nova 2 Lite",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS config
cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount exports directory for downloads
app.mount("/exports", StaticFiles(directory="/tmp/novalecture_exports"), name="exports")


# --- Background Tasks ---

def process_lecture_task(lecture_id: str, file_path: Optional[str] = None, youtube_url: Optional[str] = None):
    """Background task to extract audio, transcribe, and summarize."""
    try:
        lectures_db[lecture_id] = {"status": "transcribing"}
        
        # 1. Process Video -> Transcript
        if file_path:
            transcript = video_processor.process_video_file(file_path)
            # Cleanup local file after processing
            if os.path.exists(file_path):
                os.remove(file_path)
        elif youtube_url:
            transcript = video_processor.process_youtube_url(youtube_url)
        else:
            raise ValueError("No video source provided")

        if not transcript.strip():
            raise ValueError("Transcription resulted in empty text")
            
        logger.info(f"[{lecture_id}] Transcription complete. Generating summary...")
        lectures_db[lecture_id]["status"] = "summarizing"
        lectures_db[lecture_id]["transcript"] = transcript

        # 2. Summarize (Nova 2 Lite)
        summary = nova_client.summarize_lecture(transcript)

        # 3. Store result and finish main analysis
        lectures_db[lecture_id].update({
            "status": "completed",
            "summary": summary
        })
        logger.info(f"[{lecture_id}] Main processing complete. Pre-generating materials...")

        # 4. Pre-generate Study Materials in background (don't block the status return)
        try:
            materials_json = nova_client.generate_study_materials(transcript)
            lectures_db[lecture_id]["pre_generated_materials"] = materials_json
            logger.info(f"[{lecture_id}] Study materials pre-generated")
        except Exception as mat_e:
            logger.warning(f"[{lecture_id}] Study material pre-generation failed (non-critical): {mat_e}")

    except Exception as e:
        logger.error(f"[{lecture_id}] Processing failed: {e}")
        lectures_db[lecture_id] = {
            "status": "failed",
            "error": str(e)
        }


# --- Endpoints ---

@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "NovaLecture API",
        "model": nova_client.model_id,
        "mock_mode": nova_client.use_mock,
    }

@app.post("/api/upload/file", response_model=UploadResponse)
async def upload_file(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    """Upload a local video file for processing."""

    lecture_id = str(uuid.uuid4())
    
    # Save uploaded file temporarily
    file_bytes = await file.read()
    file_path = f"/tmp/{lecture_id}_{file.filename}"
    with open(file_path, "wb") as f:
        f.write(file_bytes)
        
    logger.info(f"Started file upload processing: {lecture_id}")
    background_tasks.add_task(process_lecture_task, lecture_id=lecture_id, file_path=file_path)

    return {"lecture_id": lecture_id, "status": "processing"}


@app.post("/api/upload/youtube", response_model=UploadResponse)
async def upload_youtube(request: YouTubeUploadRequest, background_tasks: BackgroundTasks):
    """Process a YouTube URL."""
    if "youtube.com" not in request.url and "youtu.be" not in request.url:
        raise HTTPException(status_code=400, detail="Invalid YouTube URL")

    lecture_id = str(uuid.uuid4())
    logger.info(f"Started YouTube processing: {lecture_id}")
    
    background_tasks.add_task(process_lecture_task, lecture_id=lecture_id, youtube_url=request.url)

    return {"lecture_id": lecture_id, "status": "processing"}


@app.get("/api/lecture/{lecture_id}")
async def get_lecture(lecture_id: str):
    """Get the status and data of a processed lecture."""
    if lecture_id not in lectures_db:
        raise HTTPException(status_code=404, detail="Lecture not found")
        
    return lectures_db[lecture_id]


@app.post("/api/ask", response_model=AnswerResponse)
async def ask_question(request: QuestionRequest):
    """Ask a question about the lecture using Nova 2 Lite."""
    if request.lecture_id not in lectures_db or lectures_db[request.lecture_id].get("status") != "completed":
        raise HTTPException(status_code=400, detail="Lecture not found or not finished processing")
        
    transcript = lectures_db[request.lecture_id]["transcript"]
    
    try:
        answer = nova_client.answer_question(request.question, transcript)
        return {"answer": answer}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/explain", response_model=AnswerResponse)
async def explain_concept(request: ConceptRequest):
    """Explain a complex concept simply."""
    if request.lecture_id not in lectures_db or lectures_db[request.lecture_id].get("status") != "completed":
        raise HTTPException(status_code=400, detail="Lecture not found or not finished processing")
        
    transcript = lectures_db[request.lecture_id]["transcript"]
    
    try:
        answer = nova_client.explain_simply(request.concept, transcript)
        return {"answer": answer}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/study-materials", response_model=StudyMaterialResponse)
async def generate_study_materials(request: StudyMaterialRequest):
    """Generate MCQs and flashcards using Nova 2 Lite JSON output."""
    if request.lecture_id not in lectures_db:
        raise HTTPException(status_code=404, detail="Lecture not found")
        
    status = lectures_db[request.lecture_id].get("status")
    if status not in ["completed", "summarizing"]:
        raise HTTPException(status_code=400, detail="Transcription not yet available")
        
    # Check if we already pre-generated these in the background
    pre_gen = lectures_db[request.lecture_id].get("pre_generated_materials")
    if pre_gen:
        logger.info(f"[{request.lecture_id}] Returning pre-generated study materials")
        return {"materials": pre_gen}
        
    transcript = lectures_db[request.lecture_id]["transcript"]
    
    try:
        materials_json = nova_client.generate_study_materials(transcript)
        return {"materials": materials_json}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def process_visual_kit_task(lecture_id: str, transcript: str):
    """Background task to generate all 3 visual exports."""
    try:
        lectures_db[lecture_id]["visual_kit_status"] = "processing"
        
        # Only generate PPTX as per user request
        pptx_path = visual_kit_generator.generate_pptx(lecture_id, transcript)
        
        # Store download URLs
        base_url = "http://localhost:8000/exports"
        lectures_db[lecture_id]["visual_kit_urls"] = {
            "pptx": f"{base_url}/{os.path.basename(pptx_path)}",
        }
        lectures_db[lecture_id]["visual_kit_status"] = "completed"
        logger.info(f"[{lecture_id}] Visual kit processing complete")
    except Exception as e:
        logger.error(f"[{lecture_id}] Visual kit generation failed: {e}")
        lectures_db[lecture_id]["visual_kit_status"] = "failed"
        lectures_db[lecture_id]["visual_kit_error"] = str(e)


@app.post("/api/generate-visual-kit")
async def generate_visual_kit(request: StudyMaterialRequest, background_tasks: BackgroundTasks):
    """Trigger background generation of PDF, PPTX, and MP4 from the lecture."""
    if request.lecture_id not in lectures_db or lectures_db[request.lecture_id].get("status") != "completed":
        raise HTTPException(status_code=400, detail="Lecture not found or not finished processing")
        
    transcript = lectures_db[request.lecture_id]["transcript"]
    
    # Don't regenerate if already running/done (but allow retry after failure)
    status = lectures_db[request.lecture_id].get("visual_kit_status")
    if status == "processing":
        return {"lecture_id": request.lecture_id, "status": status}
    if status == "completed" and lectures_db[request.lecture_id].get("visual_kit_urls"):
        return {"lecture_id": request.lecture_id, "status": status}
        
    logger.info(f"[{request.lecture_id}] Starting Visual Kit Background Task")
    background_tasks.add_task(process_visual_kit_task, lecture_id=request.lecture_id, transcript=transcript)
    return {"lecture_id": request.lecture_id, "status": "processing"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
