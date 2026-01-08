"""
FastAPI Backend Wrapper for AI Video Ad Generator
Provides REST API endpoints for the frontend to interact with the video generation pipeline.
"""

import asyncio
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Literal
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import json

# Import the video ad generator components
from src.agent.orchestrator import create_video_ad_agent
from src.agent.state import VideoAdState

app = FastAPI(
    title="AI Video Ad Generator API",
    description="Generate professional video advertisements using AI",
    version="1.0.0"
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Store for job tracking
jobs: dict = {}

# Mount static files for generated videos
outputs_dir = Path("outputs")
outputs_dir.mkdir(exist_ok=True)
app.mount("/videos", StaticFiles(directory="outputs"), name="videos")


class BrandModeRequest(BaseModel):
    """Request for brand mode video generation"""
    brand_name: str = Field(..., description="Name of the brand")
    duration: int = Field(default=30, ge=15, le=60, description="Video duration in seconds")
    style: Literal["luxury", "modern", "heritage", "playful"] = Field(default="luxury")
    skip_evaluation: bool = Field(default=False)


class PromptModeRequest(BaseModel):
    """Request for prompt mode video generation"""
    prompt: str = Field(..., description="Video concept prompt")
    topic: Optional[str] = Field(default=None, description="Topic for prompt enhancement")
    duration: int = Field(default=30, ge=15, le=60)
    style: Literal["luxury", "modern", "heritage", "playful"] = Field(default="luxury")
    skip_evaluation: bool = Field(default=False)


class AnimationModeRequest(BaseModel):
    """Request for animation mode video generation"""
    prompt: str = Field(..., description="Animation concept")
    category: Literal["story", "mythological", "kids"] = Field(default="story")
    duration: int = Field(default=30, ge=15, le=60)
    style: Literal["luxury", "modern", "heritage", "playful"] = Field(default="luxury")
    skip_evaluation: bool = Field(default=False)


class JobStatus(BaseModel):
    """Job status response"""
    job_id: str
    status: Literal["queued", "processing", "completed", "failed"]
    stage: str
    progress: int
    message: str
    video_url: Optional[str] = None
    error: Optional[str] = None
    created_at: str
    updated_at: str


class JobResponse(BaseModel):
    """Response when creating a job"""
    job_id: str
    message: str


# Stage mapping for progress
STAGE_PROGRESS = {
    "INIT": 0,
    "RESEARCH": 10,
    "ENHANCE": 15,
    "ANIMATE": 15,
    "SCRIPT": 30,
    "GENERATE": 60,
    "EDIT": 80,
    "EVALUATE": 90,
    "COMPLETE": 100,
    "ERROR": 0
}

STAGE_MESSAGES = {
    "INIT": "Initializing video generation...",
    "RESEARCH": "Researching brand identity and visual style...",
    "ENHANCE": "Enhancing your creative prompt...",
    "ANIMATE": "Designing 3D animation concept...",
    "SCRIPT": "Writing cinematic script...",
    "GENERATE": "Generating video clips with AI...",
    "EDIT": "Editing and assembling final video...",
    "EVALUATE": "Evaluating video quality...",
    "COMPLETE": "Video generation complete!",
    "ERROR": "An error occurred"
}


async def run_video_generation(job_id: str, mode: str, config: dict):
    """Background task to run video generation"""
    try:
        jobs[job_id]["status"] = "processing"
        jobs[job_id]["updated_at"] = datetime.now().isoformat()

        # Create initial state based on mode
        if mode == "brand":
            initial_state = VideoAdState(
                mode="brand",
                brand_name=config["brand_name"],
                ad_duration=config["duration"],
                style=config["style"]
            )
        elif mode == "prompt":
            initial_state = VideoAdState(
                mode="prompt",
                user_prompt=config["prompt"],
                topic=config.get("topic") or "",
                ad_duration=config["duration"],
                style=config["style"]
            )
        else:  # animation
            initial_state = VideoAdState(
                mode="animation",
                user_prompt=config["prompt"],
                category=config["category"],
                ad_duration=config["duration"],
                style=config["style"]
            )

        # Create and run the graph
        graph = create_video_ad_agent()

        # Stage name mapping from orchestrator to API
        STAGE_MAP = {
            "research": "RESEARCH",
            "enhance": "ENHANCE",
            "animate": "ANIMATE",
            "script": "SCRIPT",
            "generate": "GENERATE",
            "edit": "EDIT",
            "evaluate": "EVALUATE",
            "complete": "COMPLETE",
            "error": "ERROR",
        }

        final_state = None

        # Run with streaming to track progress
        async for event in graph.astream(initial_state):
            # Update job status based on current stage
            for node_name, node_output in event.items():
                # Handle both dict and object responses
                if isinstance(node_output, dict):
                    stage_raw = node_output.get("current_stage")
                    final_video = node_output.get("final_video_path")
                    error = node_output.get("error")
                else:
                    stage_raw = getattr(node_output, "current_stage", None)
                    final_video = getattr(node_output, "final_video_path", None)
                    error = getattr(node_output, "error", None)

                # Update stage if present
                if stage_raw:
                    stage = STAGE_MAP.get(stage_raw, stage_raw.upper())
                    jobs[job_id]["stage"] = stage
                    jobs[job_id]["progress"] = STAGE_PROGRESS.get(stage, 0)
                    jobs[job_id]["message"] = STAGE_MESSAGES.get(stage, "Processing...")
                    jobs[job_id]["updated_at"] = datetime.now().isoformat()

                # Store final video path
                if final_video:
                    final_state = final_video

                # Check for errors
                if error:
                    jobs[job_id]["status"] = "failed"
                    jobs[job_id]["error"] = error
                    jobs[job_id]["message"] = "Video generation failed"
                    return

        # After streaming completes, check for final video
        if final_state and os.path.exists(final_state):
            video_filename = os.path.basename(final_state)
            jobs[job_id]["status"] = "completed"
            jobs[job_id]["video_url"] = f"/videos/{video_filename}"
            jobs[job_id]["progress"] = 100
            jobs[job_id]["stage"] = "COMPLETE"
            jobs[job_id]["message"] = "Video generation complete!"
            jobs[job_id]["updated_at"] = datetime.now().isoformat()
        elif jobs[job_id]["status"] != "failed":
            # Check outputs directory for latest video
            import glob
            pattern = f"outputs/*_{datetime.now().strftime('%Y%m%d')}*.mp4"
            videos = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
            if videos:
                video_filename = os.path.basename(videos[0])
                jobs[job_id]["status"] = "completed"
                jobs[job_id]["video_url"] = f"/videos/{video_filename}"
                jobs[job_id]["progress"] = 100
                jobs[job_id]["stage"] = "COMPLETE"
                jobs[job_id]["message"] = "Video generation complete!"
                jobs[job_id]["updated_at"] = datetime.now().isoformat()

    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"] = str(e)
        jobs[job_id]["message"] = "An unexpected error occurred"
        jobs[job_id]["updated_at"] = datetime.now().isoformat()


@app.get("/")
async def root():
    """API root endpoint"""
    return {
        "name": "AI Video Ad Generator API",
        "version": "1.0.0",
        "modes": ["brand", "prompt", "animation"],
        "endpoints": {
            "generate_brand": "POST /api/generate/brand",
            "generate_prompt": "POST /api/generate/prompt",
            "generate_animation": "POST /api/generate/animation",
            "job_status": "GET /api/jobs/{job_id}",
            "list_jobs": "GET /api/jobs"
        }
    }


@app.post("/api/generate/brand", response_model=JobResponse)
async def generate_brand_video(request: BrandModeRequest, background_tasks: BackgroundTasks):
    """Generate a brand advertisement video"""
    job_id = str(uuid.uuid4())[:8]

    jobs[job_id] = {
        "job_id": job_id,
        "mode": "brand",
        "status": "queued",
        "stage": "INIT",
        "progress": 0,
        "message": "Job queued for processing",
        "video_url": None,
        "error": None,
        "config": request.model_dump(),
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    }

    background_tasks.add_task(
        run_video_generation,
        job_id,
        "brand",
        request.model_dump()
    )

    return JobResponse(job_id=job_id, message="Brand video generation started")


@app.post("/api/generate/prompt", response_model=JobResponse)
async def generate_prompt_video(request: PromptModeRequest, background_tasks: BackgroundTasks):
    """Generate a video from a creative prompt"""
    job_id = str(uuid.uuid4())[:8]

    jobs[job_id] = {
        "job_id": job_id,
        "mode": "prompt",
        "status": "queued",
        "stage": "INIT",
        "progress": 0,
        "message": "Job queued for processing",
        "video_url": None,
        "error": None,
        "config": request.model_dump(),
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    }

    background_tasks.add_task(
        run_video_generation,
        job_id,
        "prompt",
        request.model_dump()
    )

    return JobResponse(job_id=job_id, message="Prompt video generation started")


@app.post("/api/generate/animation", response_model=JobResponse)
async def generate_animation_video(request: AnimationModeRequest, background_tasks: BackgroundTasks):
    """Generate a 3D animated video"""
    job_id = str(uuid.uuid4())[:8]

    jobs[job_id] = {
        "job_id": job_id,
        "mode": "animation",
        "status": "queued",
        "stage": "INIT",
        "progress": 0,
        "message": "Job queued for processing",
        "video_url": None,
        "error": None,
        "config": request.model_dump(),
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    }

    background_tasks.add_task(
        run_video_generation,
        job_id,
        "animation",
        request.model_dump()
    )

    return JobResponse(job_id=job_id, message="Animation video generation started")


@app.get("/api/jobs/{job_id}", response_model=JobStatus)
async def get_job_status(job_id: str):
    """Get the status of a video generation job"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = jobs[job_id]
    return JobStatus(
        job_id=job["job_id"],
        status=job["status"],
        stage=job["stage"],
        progress=job["progress"],
        message=job["message"],
        video_url=job["video_url"],
        error=job["error"],
        created_at=job["created_at"],
        updated_at=job["updated_at"]
    )


@app.get("/api/jobs")
async def list_jobs():
    """List all jobs"""
    return {
        "jobs": [
            {
                "job_id": job["job_id"],
                "mode": job["mode"],
                "status": job["status"],
                "progress": job["progress"],
                "created_at": job["created_at"]
            }
            for job in jobs.values()
        ]
    }


@app.delete("/api/jobs/{job_id}")
async def delete_job(job_id: str):
    """Delete a job from the tracking list"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    del jobs[job_id]
    return {"message": "Job deleted"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
