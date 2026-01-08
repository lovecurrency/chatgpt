"""
FFmpeg wrapper functions for video/audio processing operations.
"""

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Optional


def _run_ffmpeg(args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    """Run an FFmpeg command with proper error handling."""
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + args
    return subprocess.run(cmd, capture_output=True, text=True, check=check)


def _run_ffprobe(args: list[str]) -> subprocess.CompletedProcess:
    """Run an FFprobe command."""
    cmd = ["ffprobe", "-v", "quiet"] + args
    return subprocess.run(cmd, capture_output=True, text=True, check=True)


def trim_clip(
    input_path: str,
    start_time: float,
    duration: float,
    output_path: str,
) -> str:
    """
    Extract a portion of a video.

    Args:
        input_path: Path to input video
        start_time: Start time in seconds
        duration: Duration in seconds
        output_path: Path for output video

    Returns:
        Path to the trimmed video
    """
    args = [
        "-ss", str(start_time),
        "-i", input_path,
        "-t", str(duration),
        "-c", "copy",
        output_path,
    ]
    _run_ffmpeg(args)
    return output_path


def concat_clips(
    clip_paths: list[str],
    output_path: str,
    transition: str = "crossfade",
    transition_duration: float = 0.3,
) -> str:
    """
    Join multiple video clips with transitions.

    Args:
        clip_paths: List of paths to video clips
        output_path: Path for output video
        transition: Transition type ('crossfade' or 'none')
        transition_duration: Duration of transition in seconds

    Returns:
        Path to the concatenated video
    """
    if len(clip_paths) == 0:
        raise ValueError("No clips provided")

    if len(clip_paths) == 1:
        # Just copy the single clip
        args = ["-i", clip_paths[0], "-c", "copy", output_path]
        _run_ffmpeg(args)
        return output_path

    if transition == "none":
        # Simple concat without transitions
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            for clip_path in clip_paths:
                f.write(f"file '{clip_path}'\n")
            concat_file = f.name

        args = [
            "-f", "concat",
            "-safe", "0",
            "-i", concat_file,
            "-c", "copy",
            output_path,
        ]
        _run_ffmpeg(args)
        Path(concat_file).unlink()
        return output_path

    # Crossfade transition using xfade filter
    # Build complex filter for multiple clips with crossfades
    inputs = []
    for clip_path in clip_paths:
        inputs.extend(["-i", clip_path])

    # Get durations for offset calculation
    durations = [get_duration(clip) for clip in clip_paths]

    # Build xfade filter chain
    filter_parts = []
    current_offset = durations[0] - transition_duration

    # First xfade
    filter_parts.append(
        f"[0:v][1:v]xfade=transition=fade:duration={transition_duration}:offset={current_offset}[v01]"
    )
    filter_parts.append(
        f"[0:a][1:a]acrossfade=d={transition_duration}[a01]"
    )

    # Chain additional clips if more than 2
    for i in range(2, len(clip_paths)):
        prev_v = f"v{i-2:02d}{i-1:02d}" if i > 2 else "v01"
        prev_a = f"a{i-2:02d}{i-1:02d}" if i > 2 else "a01"
        curr_v = f"v{i-1:02d}{i:02d}"
        curr_a = f"a{i-1:02d}{i:02d}"

        current_offset += durations[i-1] - transition_duration

        filter_parts.append(
            f"[{prev_v}][{i}:v]xfade=transition=fade:duration={transition_duration}:offset={current_offset}[{curr_v}]"
        )
        filter_parts.append(
            f"[{prev_a}][{i}:a]acrossfade=d={transition_duration}[{curr_a}]"
        )

    # Determine final output labels
    if len(clip_paths) == 2:
        final_v, final_a = "v01", "a01"
    else:
        final_v = f"v{len(clip_paths)-2:02d}{len(clip_paths)-1:02d}"
        final_a = f"a{len(clip_paths)-2:02d}{len(clip_paths)-1:02d}"

    filter_complex = ";".join(filter_parts)

    args = inputs + [
        "-filter_complex", filter_complex,
        "-map", f"[{final_v}]",
        "-map", f"[{final_a}]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-c:a", "aac",
        output_path,
    ]
    _run_ffmpeg(args)
    return output_path


def mix_audio(layers: list[dict], output_path: str) -> str:
    """
    Mix multiple audio tracks with individual volumes.

    Args:
        layers: List of dicts with 'path', 'volume' (0-1), and optional 'delay' (seconds)
            Example: [{"path": "voice.wav", "volume": 1.0, "delay": 0},
                     {"path": "music.wav", "volume": 0.1}]
        output_path: Path for output audio

    Returns:
        Path to the mixed audio
    """
    if not layers:
        raise ValueError("No audio layers provided")

    inputs = []
    filter_parts = []

    for i, layer in enumerate(layers):
        inputs.extend(["-i", layer["path"]])
        volume = layer.get("volume", 1.0)
        delay = layer.get("delay", 0) * 1000  # Convert to milliseconds

        # Apply volume and delay
        if delay > 0:
            filter_parts.append(
                f"[{i}:a]adelay={int(delay)}|{int(delay)},volume={volume}[a{i}]"
            )
        else:
            filter_parts.append(f"[{i}:a]volume={volume}[a{i}]")

    # Mix all streams
    mix_inputs = "".join(f"[a{i}]" for i in range(len(layers)))
    filter_parts.append(f"{mix_inputs}amix=inputs={len(layers)}:duration=longest[out]")

    filter_complex = ";".join(filter_parts)

    args = inputs + [
        "-filter_complex", filter_complex,
        "-map", "[out]",
        "-c:a", "aac",
        "-b:a", "192k",
        output_path,
    ]
    _run_ffmpeg(args)
    return output_path


def add_text_overlay(
    video_path: str,
    texts: list[dict],
    output_path: str,
) -> str:
    """
    Add text overlays with fade-in effects.

    Args:
        video_path: Path to input video
        texts: List of text configurations
            Example: [{"text": "HERMÈS", "font_size": 72, "position": "center",
                      "fade_in_start": 22, "fade_duration": 2}]
        output_path: Path for output video

    Returns:
        Path to the video with text overlays
    """
    if not texts:
        # No text, just copy
        args = ["-i", video_path, "-c", "copy", output_path]
        _run_ffmpeg(args)
        return output_path

    # Build drawtext filters
    filter_parts = []

    for text_config in texts:
        text = text_config.get("text", "")
        font_size = text_config.get("font_size", 48)
        position = text_config.get("position", "center")
        fade_in_start = text_config.get("fade_in_start", 0)
        fade_duration = text_config.get("fade_duration", 1)
        font_color = text_config.get("font_color", "white")
        font = text_config.get("font", "Arial")

        # Calculate position
        if position == "center":
            x, y = "(w-text_w)/2", "(h-text_h)/2"
        elif position == "bottom":
            x, y = "(w-text_w)/2", "h-text_h-50"
        elif position == "top":
            x, y = "(w-text_w)/2", "50"
        else:
            x, y = position.get("x", "(w-text_w)/2"), position.get("y", "(h-text_h)/2")

        # Escape special characters in text
        escaped_text = text.replace("'", "'\\''").replace(":", "\\:")

        # Alpha fade expression
        fade_end = fade_in_start + fade_duration
        alpha_expr = f"if(lt(t,{fade_in_start}),0,if(lt(t,{fade_end}),(t-{fade_in_start})/{fade_duration},1))"

        drawtext = (
            f"drawtext=text='{escaped_text}':"
            f"fontsize={font_size}:"
            f"fontcolor={font_color}:"
            f"x={x}:y={y}:"
            f"alpha='{alpha_expr}'"
        )
        filter_parts.append(drawtext)

    filter_complex = ",".join(filter_parts)

    args = [
        "-i", video_path,
        "-vf", filter_complex,
        "-c:v", "libx264",
        "-preset", "fast",
        "-c:a", "copy",
        output_path,
    ]
    _run_ffmpeg(args)
    return output_path


def combine_audio_video(
    video_path: str,
    audio_path: str,
    output_path: str,
) -> str:
    """
    Mux audio and video together.

    Args:
        video_path: Path to input video
        audio_path: Path to input audio
        output_path: Path for output video

    Returns:
        Path to the combined video
    """
    args = [
        "-i", video_path,
        "-i", audio_path,
        "-c:v", "copy",
        "-c:a", "aac",
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-shortest",
        output_path,
    ]
    _run_ffmpeg(args)
    return output_path


def extract_frames(
    video_path: str,
    fps: float = 1,
    output_dir: Optional[str] = None,
) -> list[str]:
    """
    Extract frames from video at specified FPS.

    Args:
        video_path: Path to input video
        fps: Frames per second to extract
        output_dir: Directory for output frames (default: temp directory)

    Returns:
        List of paths to extracted frame images
    """
    if output_dir is None:
        output_dir = tempfile.mkdtemp(prefix="frames_")

    output_pattern = str(Path(output_dir) / "frame_%04d.jpg")

    args = [
        "-i", video_path,
        "-vf", f"fps={fps}",
        "-q:v", "2",
        output_pattern,
    ]
    _run_ffmpeg(args)

    # Return sorted list of extracted frames
    frames = sorted(Path(output_dir).glob("frame_*.jpg"))
    return [str(f) for f in frames]


def get_duration(file_path: str) -> float:
    """
    Get the duration of a media file in seconds.

    Args:
        file_path: Path to media file

    Returns:
        Duration in seconds
    """
    args = [
        "-print_format", "json",
        "-show_format",
        file_path,
    ]
    result = _run_ffprobe(args)
    data = json.loads(result.stdout)
    return float(data["format"]["duration"])


def detect_black_frames(
    video_path: str,
    threshold: float = 0.1,
    min_duration: float = 0.1,
) -> list[dict]:
    """
    Detect black frame segments in a video.

    Args:
        video_path: Path to input video
        threshold: Pixel value threshold (0-1)
        min_duration: Minimum black segment duration in seconds

    Returns:
        List of dicts with 'start', 'end', and 'duration' of black segments
    """
    args = [
        "-i", video_path,
        "-vf", f"blackdetect=d={min_duration}:pix_th={threshold}",
        "-an",
        "-f", "null",
        "-",
    ]
    result = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner"] + args,
        capture_output=True,
        text=True,
    )

    # Parse black frame detection output
    black_segments = []
    for line in result.stderr.split("\n"):
        if "black_start:" in line:
            parts = line.split()
            segment = {}
            for part in parts:
                if part.startswith("black_start:"):
                    segment["start"] = float(part.split(":")[1])
                elif part.startswith("black_end:"):
                    segment["end"] = float(part.split(":")[1])
                elif part.startswith("black_duration:"):
                    segment["duration"] = float(part.split(":")[1])
            if segment:
                black_segments.append(segment)

    return black_segments


def analyze_loudness(audio_path: str) -> dict:
    """
    Analyze audio loudness levels.

    Args:
        audio_path: Path to audio file

    Returns:
        Dict with loudness metrics (integrated, true_peak, range)
    """
    args = [
        "-i", audio_path,
        "-af", "loudnorm=print_format=json",
        "-f", "null",
        "-",
    ]
    result = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner"] + args,
        capture_output=True,
        text=True,
    )

    # Parse loudness analysis from stderr
    output = result.stderr

    # Find JSON in output
    json_start = output.rfind("{")
    json_end = output.rfind("}") + 1

    if json_start != -1 and json_end > json_start:
        json_str = output[json_start:json_end]
        try:
            data = json.loads(json_str)
            return {
                "integrated": float(data.get("input_i", -70)),
                "true_peak": float(data.get("input_tp", -70)),
                "range": float(data.get("input_lra", 0)),
                "threshold": float(data.get("input_thresh", -70)),
            }
        except (json.JSONDecodeError, KeyError, ValueError):
            pass

    return {
        "integrated": -70,
        "true_peak": -70,
        "range": 0,
        "threshold": -70,
    }


def create_silent_audio(duration: float, output_path: str) -> str:
    """
    Create a silent audio track.

    Args:
        duration: Duration in seconds
        output_path: Path for output audio

    Returns:
        Path to the silent audio file
    """
    args = [
        "-f", "lavfi",
        "-i", f"anullsrc=r=44100:cl=stereo:d={duration}",
        "-c:a", "aac",
        output_path,
    ]
    _run_ffmpeg(args)
    return output_path


def normalize_audio(
    input_path: str,
    output_path: str,
    target_lufs: float = -14,
) -> str:
    """
    Normalize audio to target loudness.

    Args:
        input_path: Path to input audio
        output_path: Path for output audio
        target_lufs: Target integrated loudness in LUFS

    Returns:
        Path to normalized audio
    """
    args = [
        "-i", input_path,
        "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
        "-c:a", "aac",
        "-b:a", "192k",
        output_path,
    ]
    _run_ffmpeg(args)
    return output_path
