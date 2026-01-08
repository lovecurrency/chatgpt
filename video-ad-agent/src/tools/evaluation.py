"""
Video evaluation tool using Gemini 2.0 Flash.
"""

import base64
import tempfile
from pathlib import Path
from typing import Any

import google.generativeai as genai

from ..config import config
from .ffmpeg_tools import extract_frames, get_duration


class VideoEvaluator:
    """
    Evaluates generated video ads using Gemini 2.0 Flash.

    Evaluation criteria:
    1. Brand alignment (1-10): Does it feel like the target brand?
    2. Pacing (1-10): Are cuts appropriate? Any dead space?
    3. Audio balance (1-10): VO clear? Music appropriate?
    4. Technical (1-10): Resolution, artifacts, sync issues?
    5. Overall (1-10): Would this work as a real ad?
    """

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or config.GOOGLE_API_KEY
        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel("gemini-2.0-flash")

    def evaluate(
        self,
        video_path: str,
        brand_name: str,
        script: list[dict] | None = None,
        style: str = "luxury",
    ) -> dict[str, Any]:
        """
        Evaluate a video ad comprehensively.

        Args:
            video_path: Path to the video file
            brand_name: Brand name for context
            script: Original script for reference
            style: Target ad style

        Returns:
            Dict with scores and detailed feedback
        """
        # Upload video to Gemini
        video_file = self._upload_video(video_path)

        # Build evaluation prompt
        script_context = ""
        if script:
            script_text = "\n".join(
                f"- {s.get('time', 0)}s: {s.get('text', '')} ({s.get('scene_description', '')})"
                for s in script
            )
            script_context = f"\n\nOriginal Script:\n{script_text}"

        prompt = f"""Evaluate this video advertisement for {brand_name} ({style} style).
{script_context}

Please evaluate on the following criteria (score 1-10 for each):

1. **Brand Alignment**: Does the video feel authentic to {brand_name}?
   Consider visual style, tone, and messaging consistency.

2. **Pacing**: Are the cuts and transitions appropriate?
   Is there good rhythm? Any dead space or rushed moments?

3. **Audio Balance**: Is the voiceover (if present) clear and well-timed?
   Is the background music appropriate and at the right level?

4. **Technical Quality**:
   - Video quality (resolution, artifacts, compression)
   - Color grading consistency
   - Any visual glitches or black frames
   - Audio/video sync issues

5. **Overall Effectiveness**: Would this work as a real advertisement?
   Does it tell a compelling story? Is there a clear call-to-action?

For each criterion, provide:
- Score (1-10)
- Specific observations
- Suggestions for improvement

Also provide:
- **Overall Score**: Average of all criteria
- **Key Strengths**: What works well
- **Critical Issues**: What must be fixed
- **Recommended Revisions**: Specific changes to make

Format your response as structured feedback that can be used to guide improvements."""

        # Generate evaluation
        response = self.model.generate_content([video_file, prompt])

        # Parse response into structured format
        evaluation = self._parse_evaluation(response.text)

        # Clean up uploaded file
        video_file.delete()

        return evaluation

    def _upload_video(self, video_path: str) -> Any:
        """Upload video to Gemini for processing."""
        return genai.upload_file(video_path, mime_type="video/mp4")

    def _parse_evaluation(self, response_text: str) -> dict[str, Any]:
        """Parse evaluation response into structured format."""
        # Extract scores using simple parsing
        scores = {
            "brand_alignment": self._extract_score(response_text, "Brand Alignment"),
            "pacing": self._extract_score(response_text, "Pacing"),
            "audio_balance": self._extract_score(response_text, "Audio Balance"),
            "technical": self._extract_score(response_text, "Technical"),
            "overall_effectiveness": self._extract_score(response_text, "Overall"),
        }

        # Calculate average
        valid_scores = [s for s in scores.values() if s > 0]
        average_score = sum(valid_scores) / len(valid_scores) if valid_scores else 0

        return {
            "scores": scores,
            "average_score": round(average_score, 1),
            "feedback": response_text,
            "needs_revision": average_score < config.MIN_EVALUATION_SCORE,
        }

    def _extract_score(self, text: str, criterion: str) -> int:
        """Extract numerical score for a criterion."""
        import re

        # Look for patterns like "Brand Alignment: 8/10" or "Score: 8"
        patterns = [
            rf"{criterion}[:\s]+(\d+)/10",
            rf"{criterion}[:\s]+(\d+)\s",
            rf"\*\*{criterion}\*\*[:\s]+(\d+)",
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                score = int(match.group(1))
                return min(10, max(1, score))

        return 0

    def quick_check(self, video_path: str) -> dict[str, Any]:
        """
        Quick technical check of a video.

        Args:
            video_path: Path to video file

        Returns:
            Dict with technical metrics
        """
        duration = get_duration(video_path)

        # Extract a few frames to check for issues
        frames_dir = tempfile.mkdtemp(prefix="eval_frames_")
        frames = extract_frames(video_path, fps=0.5, output_dir=frames_dir)

        # Check for black frames
        from .ffmpeg_tools import detect_black_frames
        black_frames = detect_black_frames(video_path)

        # Clean up
        for frame in frames:
            Path(frame).unlink(missing_ok=True)
        Path(frames_dir).rmdir()

        return {
            "duration": duration,
            "frame_count": len(frames),
            "black_frames": black_frames,
            "has_issues": len(black_frames) > 0,
        }

    def evaluate_with_frames(
        self,
        video_path: str,
        brand_name: str,
        num_frames: int = 6,
    ) -> dict[str, Any]:
        """
        Evaluate video using extracted frames (faster, lower cost).

        Args:
            video_path: Path to video file
            brand_name: Brand name for context
            num_frames: Number of frames to extract

        Returns:
            Evaluation results
        """
        # Extract frames
        duration = get_duration(video_path)
        fps = num_frames / duration

        frames_dir = tempfile.mkdtemp(prefix="eval_frames_")
        frame_paths = extract_frames(video_path, fps=fps, output_dir=frames_dir)

        # Load frames as images
        frame_parts = []
        for frame_path in frame_paths[:num_frames]:
            with open(frame_path, "rb") as f:
                frame_data = base64.b64encode(f.read()).decode()
            frame_parts.append({
                "mime_type": "image/jpeg",
                "data": frame_data,
            })

        # Build prompt
        prompt = f"""Evaluate these frames from a {brand_name} video advertisement.

The frames are in chronological order from a video ad.

Please evaluate:
1. Visual quality and consistency
2. Brand alignment with {brand_name}
3. Composition and framing
4. Color grading
5. Overall professional quality

Provide scores (1-10) and specific feedback."""

        # Generate evaluation
        response = self.model.generate_content([prompt] + frame_parts)

        # Clean up
        for frame_path in frame_paths:
            Path(frame_path).unlink(missing_ok=True)
        Path(frames_dir).rmdir()

        return {
            "feedback": response.text,
            "frames_evaluated": len(frame_paths),
        }
