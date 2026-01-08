"""
Background music download tool using yt-dlp.
"""

import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from ..config import config


def download_background_music(
    query: str,
    output_path: str,
    duration: Optional[int] = None,
) -> str:
    """
    Download royalty-free background music.

    Args:
        query: Search query for music (e.g., "soft piano ambient")
        output_path: Path to save the audio file
        duration: Optional duration limit in seconds

    Returns:
        Path to downloaded audio file

    Note:
        This searches YouTube for royalty-free music.
        For production use, consider licensed music libraries.
    """
    # Ensure output directory exists
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    # Search for royalty-free/creative commons music
    search_query = f"{query} royalty free background music"

    # yt-dlp command to search and download
    cmd = [
        "yt-dlp",
        f"ytsearch1:{search_query}",  # Search and get first result
        "-x",  # Extract audio
        "--audio-format", "mp3",
        "--audio-quality", "192K",
        "-o", output_path.replace(".mp3", ".%(ext)s"),
        "--no-playlist",
        "--quiet",
    ]

    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)

        # Handle potential extension differences
        expected_path = output_path
        if not Path(expected_path).exists():
            # Try finding the actual output file
            parent = Path(output_path).parent
            stem = Path(output_path).stem
            for ext in [".mp3", ".m4a", ".opus", ".webm"]:
                potential = parent / f"{stem}{ext}"
                if potential.exists():
                    # Convert to mp3 if needed
                    if ext != ".mp3":
                        convert_to_mp3(str(potential), expected_path)
                        potential.unlink()
                    else:
                        return str(potential)
                    break

        return expected_path

    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Failed to download music: {e.stderr}")


def convert_to_mp3(input_path: str, output_path: str) -> str:
    """
    Convert audio file to MP3 format.

    Args:
        input_path: Path to input audio
        output_path: Path for MP3 output

    Returns:
        Path to converted file
    """
    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_path,
        "-codec:a", "libmp3lame",
        "-b:a", "192k",
        output_path,
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


def download_from_url(url: str, output_path: str) -> str:
    """
    Download audio from a specific URL.

    Args:
        url: YouTube or other supported URL
        output_path: Path to save the audio

    Returns:
        Path to downloaded file
    """
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "yt-dlp",
        url,
        "-x",
        "--audio-format", "mp3",
        "--audio-quality", "192K",
        "-o", output_path,
        "--no-playlist",
    ]

    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return output_path


def get_music_recommendations(style: str = "luxury") -> list[dict]:
    """
    Get music recommendations for a specific ad style.

    Args:
        style: Ad style (luxury, modern, heritage, playful)

    Returns:
        List of recommended music search queries
    """
    recommendations = {
        "luxury": [
            {"query": "elegant piano ambient", "mood": "sophisticated"},
            {"query": "soft orchestral cinematic", "mood": "grand"},
            {"query": "minimal ambient piano", "mood": "refined"},
            {"query": "classical strings elegant", "mood": "timeless"},
        ],
        "modern": [
            {"query": "electronic ambient minimal", "mood": "innovative"},
            {"query": "upbeat corporate tech", "mood": "energetic"},
            {"query": "synth wave cinematic", "mood": "futuristic"},
        ],
        "heritage": [
            {"query": "classical orchestra majestic", "mood": "historic"},
            {"query": "piano emotional cinematic", "mood": "nostalgic"},
            {"query": "strings elegant traditional", "mood": "prestigious"},
        ],
        "playful": [
            {"query": "upbeat pop instrumental", "mood": "fun"},
            {"query": "energetic electronic positive", "mood": "exciting"},
            {"query": "happy acoustic guitar", "mood": "cheerful"},
        ],
    }

    return recommendations.get(style, recommendations["luxury"])


def trim_audio(
    input_path: str,
    output_path: str,
    start_time: float = 0,
    duration: Optional[float] = None,
) -> str:
    """
    Trim audio to specific duration.

    Args:
        input_path: Path to input audio
        output_path: Path for trimmed output
        start_time: Start time in seconds
        duration: Duration in seconds (None for full length)

    Returns:
        Path to trimmed audio
    """
    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_path,
        "-ss", str(start_time),
    ]

    if duration:
        cmd.extend(["-t", str(duration)])

    cmd.extend([
        "-c:a", "libmp3lame",
        "-b:a", "192k",
        output_path,
    ])

    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


def add_fade(
    input_path: str,
    output_path: str,
    fade_in: float = 2.0,
    fade_out: float = 3.0,
    duration: Optional[float] = None,
) -> str:
    """
    Add fade in/out to audio.

    Args:
        input_path: Path to input audio
        output_path: Path for output audio
        fade_in: Fade in duration in seconds
        fade_out: Fade out duration in seconds
        duration: Total duration (needed for fade out calculation)

    Returns:
        Path to processed audio
    """
    from .ffmpeg_tools import get_duration

    if duration is None:
        duration = get_duration(input_path)

    fade_out_start = duration - fade_out

    filter_str = f"afade=t=in:st=0:d={fade_in},afade=t=out:st={fade_out_start}:d={fade_out}"

    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_path,
        "-af", filter_str,
        "-c:a", "libmp3lame",
        "-b:a", "192k",
        output_path,
    ]

    subprocess.run(cmd, check=True, capture_output=True)
    return output_path
