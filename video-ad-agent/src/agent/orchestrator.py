"""
LangGraph orchestrator for the Video Ad Generator agent.

Workflow stages:
1. RESEARCH - Gather brand insights and cinematography notes
2. SCRIPT - Generate ad script with timing and scene descriptions
3. GENERATE - Create video clips, voiceover, and music
4. EDIT - Assemble final video with transitions and branding
5. EVALUATE - Check quality and determine if revision needed
6. COMPLETE - Return final video path
"""

import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Literal

import aisuite as ai
from langgraph.graph import StateGraph, END
from rich.console import Console

from .state import VideoAdState, SceneSegment, EvaluationResult
from .prompts import (
    get_research_prompt,
    get_cinematography_prompt,
    get_script_prompt,
    get_scene_prompt_generator,
)
from ..config import config
from ..tools.video_gen import VeoVideoGenerator
from ..tools.tts import ElevenLabsTTS
from ..tools.music import download_background_music, get_music_recommendations, add_fade
from ..tools.evaluation import VideoEvaluator
from ..tools.ffmpeg_tools import (
    concat_clips,
    mix_audio,
    add_text_overlay,
    combine_audio_video,
    get_duration,
)

console = Console()


def research_node(state: VideoAdState) -> dict:
    """Research brand and cinematography."""
    console.print("[bold blue]Stage: Research[/bold blue]")

    try:
        client = ai.Client()

        # Research brand
        console.print(f"  Researching brand: {state.brand_name}")
        brand_prompt = get_research_prompt(state.brand_name)

        brand_response = client.chat.completions.create(
            model="google:gemini-2.0-flash",
            messages=[{"role": "user", "content": brand_prompt}],
        )
        brand_insights = brand_response.choices[0].message.content

        # Research cinematography
        console.print(f"  Researching cinematography for {state.style} style")
        cinema_prompt = get_cinematography_prompt(state.style, state.ad_duration)

        cinema_response = client.chat.completions.create(
            model="google:gemini-2.0-flash",
            messages=[{"role": "user", "content": cinema_prompt}],
        )
        cinematography_notes = cinema_response.choices[0].message.content

        return {
            "brand_insights": brand_insights,
            "cinematography_notes": cinematography_notes,
            "current_stage": "script",
            "messages": state.messages + ["Research phase completed"],
        }

    except Exception as e:
        return {
            "error": f"Research failed: {str(e)}",
            "current_stage": "error",
        }


def script_node(state: VideoAdState) -> dict:
    """Generate ad script with scenes."""
    console.print("[bold blue]Stage: Script Writing[/bold blue]")

    try:
        client = ai.Client()

        # Generate script
        console.print("  Generating ad script...")
        script_prompt = get_script_prompt(
            brand_name=state.brand_name,
            style=state.style,
            duration=state.ad_duration,
            brand_insights=state.brand_insights,
            cinematography_notes=state.cinematography_notes,
        )

        script_response = client.chat.completions.create(
            model="google:gemini-2.0-flash",
            messages=[{"role": "user", "content": script_prompt}],
        )
        script_text = script_response.choices[0].message.content

        # Parse script into scenes
        scenes = parse_script(script_text, state.ad_duration)

        # Generate Veo-compatible prompts for each scene
        console.print("  Generating video prompts...")
        for scene in scenes:
            if scene.scene_description:
                prompt_request = get_scene_prompt_generator(
                    scene.scene_description, state.style
                )
                veo_response = client.chat.completions.create(
                    model="google:gemini-2.0-flash",
                    messages=[{"role": "user", "content": prompt_request}],
                )
                scene.veo_prompt = veo_response.choices[0].message.content.strip()

        # Extract voiceover text
        voiceover_parts = [s.text for s in scenes if s.text]
        voiceover_text = " ".join(voiceover_parts)

        return {
            "script": scenes,
            "voiceover_text": voiceover_text,
            "current_stage": "generate",
            "messages": state.messages + [f"Script created with {len(scenes)} scenes"],
        }

    except Exception as e:
        return {
            "error": f"Script generation failed: {str(e)}",
            "current_stage": "error",
        }


def generate_node(state: VideoAdState) -> dict:
    """Generate video clips, voiceover, and music."""
    console.print("[bold blue]Stage: Content Generation[/bold blue]")

    config.ensure_dirs()
    temp_dir = config.TEMP_DIR / f"ad_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    temp_dir.mkdir(parents=True, exist_ok=True)

    generated_clips = []
    voiceover_path = ""
    music_path = ""

    try:
        # Generate video clips
        console.print("  Generating video clips...")
        veo = VeoVideoGenerator()

        for i, scene in enumerate(state.script):
            if scene.veo_prompt:
                console.print(f"    Generating clip {i + 1}/{len(state.script)}...")
                clip_path = str(temp_dir / f"clip_{i:02d}.mp4")

                try:
                    veo.generate_clip(
                        prompt=scene.veo_prompt,
                        output_path=clip_path,
                        duration_seconds=min(8, int(scene.duration)),
                    )
                    generated_clips.append(clip_path)
                except Exception as e:
                    console.print(f"    [yellow]Warning: Clip {i} failed: {e}[/yellow]")

                # Rate limiting
                if i < len(state.script) - 1:
                    time.sleep(config.VEO_RATE_LIMIT_DELAY)

        # Generate voiceover
        if state.voiceover_text:
            console.print("  Generating voiceover...")
            tts = ElevenLabsTTS()
            voiceover_path = str(temp_dir / "voiceover.mp3")
            tts.generate_speech(
                text=state.voiceover_text,
                output_path=voiceover_path,
                voice_id=tts.get_voice_by_style(state.style),
            )

        # Download background music
        console.print("  Getting background music...")
        recommendations = get_music_recommendations(state.style)
        music_query = recommendations[0]["query"] if recommendations else "elegant piano"

        music_raw_path = str(temp_dir / "music_raw.mp3")
        music_path = str(temp_dir / "music.mp3")

        try:
            download_background_music(music_query, music_raw_path)
            # Add fade in/out to music
            add_fade(
                music_raw_path,
                music_path,
                fade_in=2.0,
                fade_out=3.0,
                duration=state.ad_duration + 2,
            )
        except Exception as e:
            console.print(f"    [yellow]Warning: Music download failed: {e}[/yellow]")
            music_path = ""

        return {
            "generated_clips": generated_clips,
            "voiceover_path": voiceover_path,
            "music_path": music_path,
            "current_stage": "edit",
            "messages": state.messages + [
                f"Generated {len(generated_clips)} clips, voiceover: {bool(voiceover_path)}, music: {bool(music_path)}"
            ],
        }

    except Exception as e:
        return {
            "error": f"Content generation failed: {str(e)}",
            "current_stage": "error",
        }


def edit_node(state: VideoAdState) -> dict:
    """Assemble final video."""
    console.print("[bold blue]Stage: Video Editing[/bold blue]")

    try:
        temp_dir = Path(state.generated_clips[0]).parent if state.generated_clips else config.TEMP_DIR
        output_dir = Path(state.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Concatenate clips
        console.print("  Concatenating video clips...")
        if len(state.generated_clips) > 1:
            concat_path = str(temp_dir / "concat.mp4")
            concat_clips(
                state.generated_clips,
                concat_path,
                transition="crossfade",
                transition_duration=config.TRANSITION_DURATION,
            )
        elif state.generated_clips:
            concat_path = state.generated_clips[0]
        else:
            raise ValueError("No video clips to edit")

        # Mix audio
        edited_video_path = concat_path
        if state.voiceover_path or state.music_path:
            console.print("  Mixing audio...")
            audio_layers = []

            if state.voiceover_path:
                audio_layers.append({
                    "path": state.voiceover_path,
                    "volume": config.VOICE_VOLUME,
                    "delay": 0,
                })

            if state.music_path:
                audio_layers.append({
                    "path": state.music_path,
                    "volume": config.MUSIC_VOLUME,
                    "delay": 0,
                })

            if audio_layers:
                mixed_audio_path = str(temp_dir / "mixed_audio.aac")
                mix_audio(audio_layers, mixed_audio_path)

                # Combine with video
                with_audio_path = str(temp_dir / "with_audio.mp4")
                combine_audio_video(concat_path, mixed_audio_path, with_audio_path)
                edited_video_path = with_audio_path

        # Add text overlays (brand name at end)
        console.print("  Adding branding...")
        video_duration = get_duration(edited_video_path)
        brand_texts = [
            {
                "text": state.brand_name.upper(),
                "font_size": 72,
                "position": "center",
                "fade_in_start": video_duration - 5,
                "fade_duration": 2,
                "font_color": "white",
            },
        ]

        final_path = str(
            output_dir / f"{state.brand_name.lower().replace(' ', '_')}_ad_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
        )
        add_text_overlay(edited_video_path, brand_texts, final_path)

        return {
            "edited_video_path": edited_video_path,
            "final_video_path": final_path,
            "current_stage": "evaluate",
            "messages": state.messages + [f"Video edited: {final_path}"],
        }

    except Exception as e:
        return {
            "error": f"Video editing failed: {str(e)}",
            "current_stage": "error",
        }


def evaluate_node(state: VideoAdState) -> dict:
    """Evaluate the final video."""
    console.print("[bold blue]Stage: Evaluation[/bold blue]")

    try:
        evaluator = VideoEvaluator()

        # Create script summary for evaluation
        script_summary = "\n".join(
            f"{s.time}s: {s.text} - {s.scene_description}"
            for s in state.script
        )

        console.print("  Evaluating video quality...")
        evaluation_result = evaluator.evaluate(
            video_path=state.final_video_path,
            brand_name=state.brand_name,
            script=[s.model_dump() for s in state.script],
            style=state.style,
        )

        evaluation = EvaluationResult(
            scores=evaluation_result.get("scores", {}),
            average_score=evaluation_result.get("average_score", 0),
            feedback=evaluation_result.get("feedback", ""),
            needs_revision=evaluation_result.get("needs_revision", False),
        )

        console.print(f"  Evaluation score: {evaluation.average_score}/10")

        # Determine next stage
        if evaluation.needs_revision and state.revision_count < config.MAX_REVISIONS:
            next_stage = "script"  # Go back to regenerate
            console.print(f"  [yellow]Score below threshold, revision needed[/yellow]")
        else:
            next_stage = "complete"
            console.print(f"  [green]Video approved![/green]")

        return {
            "evaluation": evaluation,
            "revision_count": state.revision_count + 1 if evaluation.needs_revision else state.revision_count,
            "current_stage": next_stage,
            "messages": state.messages + [
                f"Evaluation: {evaluation.average_score}/10"
            ],
        }

    except Exception as e:
        # If evaluation fails, consider it complete
        console.print(f"  [yellow]Evaluation failed, proceeding: {e}[/yellow]")
        return {
            "current_stage": "complete",
            "messages": state.messages + [f"Evaluation skipped: {str(e)}"],
        }


def complete_node(state: VideoAdState) -> dict:
    """Finalize the workflow."""
    console.print("[bold green]Stage: Complete[/bold green]")
    console.print(f"  Final video: {state.final_video_path}")

    return {
        "current_stage": "complete",
        "messages": state.messages + ["Workflow completed successfully"],
    }


def error_node(state: VideoAdState) -> dict:
    """Handle errors."""
    console.print(f"[bold red]Error: {state.error}[/bold red]")
    return {"current_stage": "error"}


def route_next(state: VideoAdState) -> Literal["research", "script", "generate", "edit", "evaluate", "complete", "error"]:
    """Route to the next node based on current stage."""
    return state.current_stage


def parse_script(script_text: str, total_duration: int) -> list[SceneSegment]:
    """Parse script text into scene segments."""
    scenes = []

    # Try to find scene blocks
    scene_pattern = r"SCENE\s*\[?(\d+)\]?\s*\(Time:\s*(\d+)-(\d+)s?\)"
    matches = list(re.finditer(scene_pattern, script_text, re.IGNORECASE))

    if matches:
        for i, match in enumerate(matches):
            start_time = float(match.group(2))
            end_time = float(match.group(3))

            # Extract content until next scene or end
            if i + 1 < len(matches):
                content = script_text[match.end():matches[i + 1].start()]
            else:
                content = script_text[match.end():]

            # Parse content sections
            visual = extract_section(content, "VISUAL")
            voiceover = extract_section(content, "VOICEOVER")
            if voiceover and voiceover.upper() == "NONE":
                voiceover = ""

            scenes.append(SceneSegment(
                time=start_time,
                duration=end_time - start_time,
                text=voiceover,
                scene_description=visual,
            ))
    else:
        # Fallback: divide evenly
        num_scenes = max(3, total_duration // 8)
        scene_duration = total_duration / num_scenes

        for i in range(num_scenes):
            scenes.append(SceneSegment(
                time=i * scene_duration,
                duration=scene_duration,
                text="",
                scene_description=f"Scene {i + 1}",
            ))

    return scenes


def extract_section(text: str, section_name: str) -> str:
    """Extract a section from scene content."""
    pattern = rf"{section_name}:\s*(.+?)(?=\n[A-Z]+:|$)"
    match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
    if match:
        return match.group(1).strip().strip('"')
    return ""


def create_video_ad_agent() -> StateGraph:
    """Create the LangGraph workflow for video ad generation."""

    # Create the graph
    workflow = StateGraph(VideoAdState)

    # Add nodes
    workflow.add_node("research", research_node)
    workflow.add_node("script", script_node)
    workflow.add_node("generate", generate_node)
    workflow.add_node("edit", edit_node)
    workflow.add_node("evaluate", evaluate_node)
    workflow.add_node("complete", complete_node)
    workflow.add_node("error", error_node)

    # Set entry point
    workflow.set_entry_point("research")

    # Add edges
    workflow.add_conditional_edges(
        "research",
        route_next,
        {
            "script": "script",
            "error": "error",
        }
    )

    workflow.add_conditional_edges(
        "script",
        route_next,
        {
            "generate": "generate",
            "error": "error",
        }
    )

    workflow.add_conditional_edges(
        "generate",
        route_next,
        {
            "edit": "edit",
            "error": "error",
        }
    )

    workflow.add_conditional_edges(
        "edit",
        route_next,
        {
            "evaluate": "evaluate",
            "error": "error",
        }
    )

    workflow.add_conditional_edges(
        "evaluate",
        route_next,
        {
            "script": "script",  # For revisions
            "complete": "complete",
            "error": "error",
        }
    )

    # End nodes
    workflow.add_edge("complete", END)
    workflow.add_edge("error", END)

    return workflow.compile()


async def run_video_ad_generation(
    brand_name: str,
    duration: int = 30,
    style: str = "luxury",
    output_dir: str = "./outputs",
    skip_evaluation: bool = False,
) -> VideoAdState:
    """
    Run the video ad generation workflow.

    Args:
        brand_name: Name of the brand
        duration: Ad duration in seconds
        style: Ad style (luxury, modern, heritage, playful)
        output_dir: Output directory for final video
        skip_evaluation: Skip AI evaluation step

    Returns:
        Final workflow state
    """
    # Create initial state
    initial_state = VideoAdState(
        brand_name=brand_name,
        ad_duration=duration,
        style=style,
        output_dir=output_dir,
    )

    # Create and run workflow
    workflow = create_video_ad_agent()

    console.print(f"\n[bold]Creating {duration}s {style} ad for {brand_name}[/bold]\n")

    # Run the workflow
    final_state = None
    async for state in workflow.astream(initial_state):
        final_state = list(state.values())[0]

    return final_state
