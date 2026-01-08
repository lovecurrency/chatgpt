"""
Google Veo 2 API wrapper for video generation.
"""

import base64
import time
from pathlib import Path

import httpx

from ..config import config


class VeoVideoGenerator:
    """
    Wrapper for Google Veo 2 API.

    Generates 8-second video clips from text prompts.
    Handles polling for completion (can take 60-120 seconds).
    """

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or config.GOOGLE_API_KEY
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"
        self.model = "veo-2.0-generate-001"

    def generate_clip(
        self,
        prompt: str,
        output_path: str,
        aspect_ratio: str = "16:9",
        duration_seconds: int = 8,
        timeout: int = 300,
    ) -> str:
        """
        Generate a video clip from a text prompt.

        Args:
            prompt: Text description of the video to generate
            output_path: Path to save the generated video
            aspect_ratio: Video aspect ratio (e.g., "16:9", "9:16")
            duration_seconds: Length of video (5-8 seconds for Veo 2)
            timeout: Maximum time to wait for generation in seconds

        Returns:
            Path to the generated video file

        Note:
            Veo 2 rejects prompts with brand names (Hermès, LVMH, etc.).
            Use generic luxury descriptions instead.
        """
        # Start the generation operation
        operation_name = self._start_generation(
            prompt, aspect_ratio, duration_seconds
        )

        # Poll for completion
        video_data = self._poll_operation(operation_name, timeout)

        # Save the video
        self._save_video(video_data, output_path)

        return output_path

    def _start_generation(
        self,
        prompt: str,
        aspect_ratio: str,
        duration_seconds: int,
    ) -> str:
        """Start a video generation operation."""
        url = f"{self.base_url}/models/{self.model}:predictLongRunning"

        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }

        payload = {
            "instances": [
                {
                    "prompt": prompt,
                }
            ],
            "parameters": {
                "aspectRatio": aspect_ratio,
                "durationSeconds": duration_seconds,
                "personGeneration": "allow_adult",
                "sampleCount": 1,
            },
        }

        with httpx.Client(timeout=60) as client:
            response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()

        return data["name"]

    def _poll_operation(self, operation_name: str, timeout: int) -> bytes:
        """Poll the operation until completion."""
        url = f"{self.base_url}/{operation_name}"
        headers = {"x-goog-api-key": self.api_key}

        start_time = time.time()
        poll_interval = 10  # seconds

        with httpx.Client(timeout=30) as client:
            while time.time() - start_time < timeout:
                response = client.get(url, headers=headers)
                response.raise_for_status()
                data = response.json()

                if data.get("done"):
                    if "error" in data:
                        raise RuntimeError(
                            f"Video generation failed: {data['error']}"
                        )

                    # Extract video from response
                    response_data = data.get("response", {})
                    videos = response_data.get("generatedVideos", [])

                    if not videos:
                        raise RuntimeError("No video generated")

                    # Get the video data (base64 encoded)
                    video_info = videos[0]
                    if "video" in video_info:
                        video_b64 = video_info["video"]
                        return base64.b64decode(video_b64)
                    elif "uri" in video_info:
                        # Download from URI
                        video_response = client.get(video_info["uri"])
                        video_response.raise_for_status()
                        return video_response.content

                    raise RuntimeError("No video data in response")

                time.sleep(poll_interval)

        raise TimeoutError(
            f"Video generation timed out after {timeout} seconds"
        )

    def _save_video(self, video_data: bytes, output_path: str) -> None:
        """Save video data to file."""
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(video_data)

    def generate_multiple_clips(
        self,
        prompts: list[str],
        output_dir: str,
        rate_limit_delay: float | None = None,
    ) -> list[str]:
        """
        Generate multiple video clips with rate limiting.

        Args:
            prompts: List of text prompts
            output_dir: Directory to save generated videos
            rate_limit_delay: Seconds to wait between requests

        Returns:
            List of paths to generated videos
        """
        if rate_limit_delay is None:
            rate_limit_delay = config.VEO_RATE_LIMIT_DELAY

        output_paths = []
        output_dir_path = Path(output_dir)
        output_dir_path.mkdir(parents=True, exist_ok=True)

        for i, prompt in enumerate(prompts):
            output_path = str(output_dir_path / f"clip_{i:02d}.mp4")

            try:
                self.generate_clip(prompt, output_path)
                output_paths.append(output_path)
            except Exception as e:
                print(f"Failed to generate clip {i}: {e}")
                continue

            # Rate limiting between requests
            if i < len(prompts) - 1:
                time.sleep(rate_limit_delay)

        return output_paths
