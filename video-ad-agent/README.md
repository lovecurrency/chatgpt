# AI Video Ad Generator Agent

An AI-powered video advertisement generation agent that creates professional 30-second luxury brand ads. The agent researches the brand, generates video clips, creates voiceover, mixes audio, and produces a polished final video with branding.

## Features

- **Brand Research**: Automatically researches brand history, values, and visual identity
- **Script Generation**: Creates compelling ad scripts with precise timing
- **Video Generation**: Uses Google Veo 2 for high-quality video clip generation
- **Professional Voiceover**: ElevenLabs TTS with sophisticated voice options
- **Audio Mixing**: Background music with proper voice/music balance
- **Text Overlays**: Animated brand text with fade-in effects
- **AI Evaluation**: Gemini 2.0 Flash evaluates output and suggests improvements
- **Automatic Revision**: Re-generates if quality score is below threshold

## Tech Stack

- **Python 3.11+**
- **FFmpeg** - Video/audio processing
- **LangGraph** - Agent orchestration
- **AISuite** - LLM abstraction
- **Google Veo 2** - Video generation
- **ElevenLabs** - Text-to-speech
- **Gemini 2.0 Flash** - Evaluation and research

## Installation

### 1. Install FFmpeg

```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt install ffmpeg

# Windows (with chocolatey)
choco install ffmpeg
```

### 2. Set up Python environment

```bash
cd video-ad-agent
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure API keys

Copy `.env.example` to `.env` and add your API keys:

```bash
cp .env.example .env
```

Edit `.env`:

```
GOOGLE_API_KEY=your_google_api_key
ELEVENLABS_API_KEY=your_elevenlabs_api_key
```

## Usage

### Basic Usage

```bash
python src/main.py --brand "Hermès" --duration 30 --style luxury
```

### Options

| Option | Description | Default |
|--------|-------------|---------|
| `--brand` | Brand name (required) | - |
| `--duration` | Video duration in seconds | 30 |
| `--style` | Ad style: luxury, modern, heritage, playful | luxury |
| `--output` | Output directory | ./outputs |
| `--no-evaluation` | Skip AI evaluation | False |
| `--verbose` | Show detailed progress | False |

### Examples

```bash
# Luxury brand ad
python src/main.py --brand "Chanel" --duration 30 --style luxury

# Tech brand ad
python src/main.py --brand "Apple" --duration 15 --style modern

# Heritage brand ad
python src/main.py --brand "Patek Philippe" --duration 30 --style heritage --verbose
```

## Project Structure

```
video-ad-agent/
├── src/
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── orchestrator.py      # Main LangGraph agent
│   │   ├── state.py             # Agent state definition
│   │   └── prompts.py           # System prompts for each stage
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── research.py          # Web search, brand research
│   │   ├── video_gen.py         # Veo 2 API wrapper
│   │   ├── tts.py               # ElevenLabs wrapper
│   │   ├── music.py             # Background music (yt-dlp)
│   │   ├── ffmpeg_tools.py      # FFmpeg operations
│   │   └── evaluation.py        # Video evaluation (Gemini)
│   ├── config.py                # Configuration
│   └── main.py                  # CLI entry point
├── outputs/                     # Generated videos
├── temp/                        # Working directory
├── requirements.txt
├── .env.example
└── README.md
```

## Workflow Stages

1. **RESEARCH** - Gather brand insights and cinematography guidelines
2. **SCRIPT** - Generate ad script with timing and scene descriptions
3. **GENERATE** - Create video clips via Veo 2, voiceover via ElevenLabs
4. **EDIT** - Concatenate clips, mix audio, add text overlays
5. **EVALUATE** - AI evaluation, revision if score < 7
6. **COMPLETE** - Return final video path

## Configuration

Key settings in `src/config.py`:

```python
# Video settings
DEFAULT_AD_DURATION = 30  # seconds
TRANSITION_DURATION = 0.3  # seconds

# Audio settings
VOICE_VOLUME = 1.0
MUSIC_VOLUME = 0.1  # 10% - subtle background

# Evaluation
MIN_EVALUATION_SCORE = 7  # Out of 10
MAX_REVISIONS = 3
```

## API Notes

### Google Veo 2
- Generates 8-second clips
- Rate limited (~3-5 videos/minute)
- Rejects brand names in prompts - use generic descriptions

### ElevenLabs
- Free tier: 10 minutes/month
- Recommended voices for luxury: Alexandra, Charlotte

## Troubleshooting

### FFmpeg not found
Ensure FFmpeg is installed and in your PATH:
```bash
ffmpeg -version
```

### API rate limits
The agent includes built-in rate limiting. For heavy usage, consider:
- Adding delays between requests
- Using multiple API keys
- Running during off-peak hours

### Black frames in output
Common with crossfade transitions. Try:
- Reducing transition duration
- Using "none" transition type
- Checking source clip compatibility

## License

MIT
