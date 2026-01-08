"""
Agent state definition for the Video Ad Generator.
"""

from typing import Literal, Optional
from pydantic import BaseModel, Field


class SceneSegment(BaseModel):
    """A single scene in the ad script."""

    time: float = Field(description="Start time in seconds")
    duration: float = Field(default=8.0, description="Duration in seconds")
    text: str = Field(default="", description="Voiceover text for this segment")
    scene_description: str = Field(
        default="", description="Visual description of the scene"
    )
    veo_prompt: str = Field(
        default="", description="Veo-compatible prompt (no brand names)"
    )


class EvaluationResult(BaseModel):
    """Results from video evaluation."""

    scores: dict = Field(default_factory=dict)
    average_score: float = Field(default=0.0)
    feedback: str = Field(default="")
    needs_revision: bool = Field(default=False)


class VideoAdState(BaseModel):
    """
    Complete state for the video ad generation workflow.

    This state is passed through all stages of the LangGraph workflow,
    accumulating data as each stage processes.
    """

    # Input parameters
    brand_name: str = Field(description="Name of the brand to create ad for")
    ad_duration: int = Field(default=30, description="Target duration in seconds")
    style: str = Field(
        default="luxury",
        description="Ad style: luxury, modern, heritage, playful",
    )
    output_dir: str = Field(
        default="./outputs", description="Directory for final output"
    )

    # Research phase outputs
    brand_insights: str = Field(
        default="", description="Research about brand history, values, identity"
    )
    cinematography_notes: str = Field(
        default="", description="Cinematography techniques for this style"
    )

    # Creative phase outputs
    script: list[SceneSegment] = Field(
        default_factory=list, description="Scene-by-scene script with timing"
    )
    voiceover_text: str = Field(
        default="", description="Complete voiceover script"
    )

    # Production phase outputs
    generated_clips: list[str] = Field(
        default_factory=list, description="Paths to generated video clips"
    )
    voiceover_path: str = Field(default="", description="Path to voiceover audio")
    music_path: str = Field(default="", description="Path to background music")

    # Assembly phase outputs
    edited_video_path: str = Field(
        default="", description="Path to edited video (before final branding)"
    )
    final_video_path: str = Field(
        default="", description="Path to final video with branding"
    )

    # Evaluation outputs
    evaluation: Optional[EvaluationResult] = Field(
        default=None, description="Evaluation results"
    )
    revision_count: int = Field(
        default=0, description="Number of revision iterations"
    )

    # Workflow state
    current_stage: Literal[
        "research", "script", "generate", "edit", "evaluate", "complete", "error"
    ] = Field(default="research", description="Current workflow stage")
    error: str = Field(default="", description="Error message if any")
    messages: list[str] = Field(
        default_factory=list, description="Log messages from workflow"
    )

    def add_message(self, message: str) -> None:
        """Add a log message."""
        self.messages.append(message)

    def to_summary(self) -> dict:
        """Return a summary of the current state."""
        return {
            "brand": self.brand_name,
            "duration": self.ad_duration,
            "style": self.style,
            "stage": self.current_stage,
            "clips_generated": len(self.generated_clips),
            "has_voiceover": bool(self.voiceover_path),
            "has_music": bool(self.music_path),
            "evaluation_score": (
                self.evaluation.average_score if self.evaluation else None
            ),
            "revision_count": self.revision_count,
            "final_video": self.final_video_path,
            "error": self.error,
        }

    class Config:
        """Pydantic configuration."""

        arbitrary_types_allowed = True
