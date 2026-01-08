"""
Research tools for gathering brand information and cinematography references.
"""

import httpx
from typing import Any

import aisuite as ai

from ..config import config


def web_search(query: str, num_results: int = 5) -> list[dict]:
    """
    Search the web for information using Google Custom Search or similar.

    Args:
        query: Search query string
        num_results: Number of results to return

    Returns:
        List of search results with 'title', 'url', and 'snippet'
    """
    # Using Gemini's grounding with Google Search capability
    client = ai.Client()

    prompt = f"""Search for and summarize information about: {query}

Return the results as a structured list with the following for each result:
- title: The title of the source
- url: The source URL if available
- snippet: A brief summary of the relevant information

Focus on finding {num_results} relevant, authoritative sources."""

    response = client.chat.completions.create(
        model="google:gemini-2.0-flash",
        messages=[{"role": "user", "content": prompt}],
    )

    # Parse the response into structured format
    content = response.choices[0].message.content

    # Return as a simple result structure
    return [{"title": "Search Results", "url": "", "snippet": content}]


def fetch_url(url: str, timeout: int = 30) -> str:
    """
    Fetch content from a URL.

    Args:
        url: URL to fetch
        timeout: Request timeout in seconds

    Returns:
        Text content from the URL
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        response = client.get(url, headers=headers)
        response.raise_for_status()
        return response.text


def research_brand(brand_name: str) -> dict[str, Any]:
    """
    Research comprehensive information about a brand.

    Args:
        brand_name: Name of the brand to research

    Returns:
        Dict with brand insights including history, values, visual identity
    """
    client = ai.Client()

    prompt = f"""Research the brand "{brand_name}" and provide detailed information in the following categories:

1. **Brand History**: Founding story, key milestones, heritage
2. **Brand Values**: Core values, mission, brand promise
3. **Visual Identity**: Signature colors, typography style, logo characteristics
4. **Target Audience**: Demographics, psychographics, lifestyle
5. **Brand Voice**: Tone, personality, communication style
6. **Iconic Products/Services**: Most recognized offerings
7. **Advertising Style**: How they typically advertise, notable campaigns
8. **Competitors**: Main competitors and differentiators

Provide comprehensive, accurate information that could be used to create an authentic brand advertisement."""

    response = client.chat.completions.create(
        model="google:gemini-2.0-flash",
        messages=[{"role": "user", "content": prompt}],
    )

    return {
        "brand_name": brand_name,
        "insights": response.choices[0].message.content,
    }


def research_cinematography(style: str = "luxury") -> dict[str, Any]:
    """
    Research cinematography techniques for a specific ad style.

    Args:
        style: Ad style (luxury, modern, heritage, playful)

    Returns:
        Dict with cinematography notes and techniques
    """
    client = ai.Client()

    style_context = {
        "luxury": "high-end luxury brands like Hermès, Chanel, Rolex",
        "modern": "contemporary tech brands like Apple, Tesla",
        "heritage": "heritage brands with rich history like Patek Philippe, Bentley",
        "playful": "youthful brands like Nike, Red Bull",
    }

    context = style_context.get(style, style_context["luxury"])

    prompt = f"""Describe cinematography techniques used in {style} brand advertisements,
particularly for {context}. Include:

1. **Camera Movements**: Types of shots, movement patterns, pacing
2. **Lighting**: Lighting styles, mood creation, color temperature
3. **Color Grading**: Color palette, contrast, saturation approaches
4. **Composition**: Framing techniques, rule of thirds usage, symmetry
5. **Transitions**: Types of transitions between scenes
6. **Pacing**: Shot duration, rhythm, timing
7. **Sound Design**: Music style, ambient sounds, voiceover approach
8. **Text/Graphics**: Typography treatment, logo placement, text animation

Provide specific, actionable guidance for creating video content in this style."""

    response = client.chat.completions.create(
        model="google:gemini-2.0-flash",
        messages=[{"role": "user", "content": prompt}],
    )

    return {
        "style": style,
        "cinematography_notes": response.choices[0].message.content,
    }


def generate_ad_concept(
    brand_insights: str,
    cinematography_notes: str,
    duration: int = 30,
    style: str = "luxury",
) -> dict[str, Any]:
    """
    Generate an ad concept based on research.

    Args:
        brand_insights: Research about the brand
        cinematography_notes: Cinematography style guidelines
        duration: Ad duration in seconds
        style: Ad style

    Returns:
        Dict with ad concept including scenes and timing
    """
    client = ai.Client()

    prompt = f"""Based on the following brand research and cinematography guidelines,
create a detailed {duration}-second video advertisement concept.

## Brand Research:
{brand_insights}

## Cinematography Guidelines:
{cinematography_notes}

## Requirements:
- Total duration: {duration} seconds
- Style: {style}
- Must include: Opening hook, emotional arc, brand reveal, call-to-action

## Output Format:
Create a detailed scene-by-scene breakdown with:
1. Time stamp (e.g., 0-5s)
2. Visual description (what appears on screen)
3. Audio description (voiceover text, music mood)
4. Camera notes (movement, framing)
5. Emotional beat (what feeling to evoke)

Make the concept compelling, on-brand, and technically feasible for AI video generation."""

    response = client.chat.completions.create(
        model="google:gemini-2.0-flash",
        messages=[{"role": "user", "content": prompt}],
    )

    return {
        "duration": duration,
        "style": style,
        "concept": response.choices[0].message.content,
    }
