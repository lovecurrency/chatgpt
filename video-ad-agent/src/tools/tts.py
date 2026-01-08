"""
ElevenLabs Text-to-Speech wrapper.
"""

from pathlib import Path

import httpx

from ..config import config


class ElevenLabsTTS:
    """
    High-quality text-to-speech using ElevenLabs API.

    Recommended voices for luxury brands:
    - Alexandra (British RP, sophisticated) - voice_id: "nPczCjzI2devNBz1zQrb"
    - Charlotte (elegant) - voice_id: "XB0fDUnXU5powFXDhCwa"
    """

    # Voice presets for different styles
    VOICES = {
        "alexandra": "nPczCjzI2devNBz1zQrb",
        "charlotte": "XB0fDUnXU5powFXDhCwa",
        "rachel": "21m00Tcm4TlvDq8ikWAM",
        "adam": "pNInz6obpgDQGcFmaJgB",
    }

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or config.ELEVENLABS_API_KEY
        self.base_url = config.ELEVENLABS_API_URL

    def generate_speech(
        self,
        text: str,
        output_path: str,
        voice_id: str | None = None,
        model_id: str = "eleven_multilingual_v2",
        stability: float | None = None,
        similarity_boost: float | None = None,
        style: float | None = None,
    ) -> str:
        """
        Generate speech from text.

        Args:
            text: Text to convert to speech
            output_path: Path to save the audio file
            voice_id: ElevenLabs voice ID (default: Alexandra)
            model_id: Model to use for synthesis
            stability: Voice stability (0-1), lower = more expressive
            similarity_boost: Voice similarity (0-1)
            style: Style exaggeration (0-1)

        Returns:
            Path to the generated audio file
        """
        voice_id = voice_id or config.DEFAULT_VOICE_ID
        stability = stability if stability is not None else config.TTS_SETTINGS["stability"]
        similarity_boost = (
            similarity_boost
            if similarity_boost is not None
            else config.TTS_SETTINGS["similarity_boost"]
        )
        style = style if style is not None else config.TTS_SETTINGS["style"]

        url = f"{self.base_url}/{voice_id}"

        headers = {
            "xi-api-key": self.api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        }

        payload = {
            "text": text,
            "model_id": model_id,
            "voice_settings": {
                "stability": stability,
                "similarity_boost": similarity_boost,
                "style": style,
                "use_speaker_boost": True,
            },
        }

        with httpx.Client(timeout=60) as client:
            response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()

            # Save audio file
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "wb") as f:
                f.write(response.content)

        return output_path

    def generate_speech_with_timing(
        self,
        segments: list[dict],
        output_path: str,
        voice_id: str | None = None,
    ) -> tuple[str, list[dict]]:
        """
        Generate speech for multiple timed segments.

        Args:
            segments: List of dicts with 'time' (start seconds) and 'text'
            output_path: Path to save the combined audio
            voice_id: ElevenLabs voice ID

        Returns:
            Tuple of (output_path, segments_with_durations)
        """
        import tempfile
        from .ffmpeg_tools import mix_audio, get_duration

        temp_dir = tempfile.mkdtemp(prefix="tts_")
        audio_layers = []
        segments_with_durations = []

        for i, segment in enumerate(segments):
            temp_path = f"{temp_dir}/segment_{i:02d}.mp3"

            # Generate speech for this segment
            self.generate_speech(segment["text"], temp_path, voice_id)

            # Get duration
            duration = get_duration(temp_path)

            audio_layers.append({
                "path": temp_path,
                "volume": 1.0,
                "delay": segment.get("time", 0),
            })

            segments_with_durations.append({
                **segment,
                "duration": duration,
            })

        # Mix all segments
        mix_audio(audio_layers, output_path)

        return output_path, segments_with_durations

    def get_voice_by_style(self, style: str) -> str:
        """
        Get recommended voice ID for a style.

        Args:
            style: One of 'luxury', 'modern', 'heritage', 'playful'

        Returns:
            Voice ID string
        """
        style_voices = {
            "luxury": self.VOICES["alexandra"],
            "heritage": self.VOICES["alexandra"],
            "modern": self.VOICES["rachel"],
            "playful": self.VOICES["charlotte"],
        }
        return style_voices.get(style, config.DEFAULT_VOICE_ID)

    def list_voices(self) -> list[dict]:
        """
        List available voices from ElevenLabs.

        Returns:
            List of voice information dicts
        """
        url = "https://api.elevenlabs.io/v1/voices"
        headers = {"xi-api-key": self.api_key}

        with httpx.Client(timeout=30) as client:
            response = client.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()

        return data.get("voices", [])
