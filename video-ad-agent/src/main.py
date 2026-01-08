#!/usr/bin/env python3
"""
AI Video Ad Generator - CLI Entry Point

Usage:
    python main.py --brand "Hermès" --duration 30 --style luxury
    python main.py --brand "Rolex" --duration 15 --style heritage

Options:
    --brand: Brand name to create ad for (required)
    --duration: Target duration in seconds (default: 30)
    --style: Ad style - luxury, modern, heritage, playful (default: luxury)
    --output: Output directory (default: ./outputs)
    --no-evaluation: Skip AI evaluation step
    --verbose: Show detailed progress
"""

import argparse
import asyncio
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import config
from src.agent.orchestrator import run_video_ad_generation


console = Console()


def print_banner():
    """Print application banner."""
    banner = """
    ╔═══════════════════════════════════════════════════════════╗
    ║          AI Video Ad Generator Agent                      ║
    ║          Powered by Veo 2, ElevenLabs, and Gemini         ║
    ╚═══════════════════════════════════════════════════════════╝
    """
    console.print(banner, style="bold cyan")


def validate_config():
    """Validate API keys are configured."""
    missing = config.validate()
    if missing:
        console.print(
            f"[bold red]Missing API keys: {', '.join(missing)}[/bold red]"
        )
        console.print(
            "Please set them in your .env file or environment variables."
        )
        console.print(
            "\nExample .env file:"
        )
        console.print(
            "  GOOGLE_API_KEY=your_key_here"
        )
        console.print(
            "  ELEVENLABS_API_KEY=your_key_here"
        )
        return False
    return True


def print_summary(state):
    """Print workflow summary."""
    table = Table(title="Generation Summary")
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="green")

    summary = state.to_summary()
    for key, value in summary.items():
        if value is not None and value != "":
            table.add_row(key.replace("_", " ").title(), str(value))

    console.print(table)


async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="AI Video Ad Generator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --brand "Hermès" --duration 30 --style luxury
  python main.py --brand "Apple" --duration 15 --style modern
  python main.py --brand "Patek Philippe" --style heritage --verbose
        """,
    )

    parser.add_argument(
        "--brand",
        required=True,
        help="Brand name to create ad for",
    )
    parser.add_argument(
        "--duration",
        type=int,
        default=30,
        help="Target duration in seconds (default: 30)",
    )
    parser.add_argument(
        "--style",
        choices=["luxury", "modern", "heritage", "playful"],
        default="luxury",
        help="Ad style (default: luxury)",
    )
    parser.add_argument(
        "--output",
        default="./outputs",
        help="Output directory (default: ./outputs)",
    )
    parser.add_argument(
        "--no-evaluation",
        action="store_true",
        help="Skip AI evaluation step",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show detailed progress",
    )

    args = parser.parse_args()

    # Print banner
    print_banner()

    # Validate configuration
    if not validate_config():
        sys.exit(1)

    # Print parameters
    console.print(Panel(
        f"Brand: [bold]{args.brand}[/bold]\n"
        f"Duration: {args.duration}s\n"
        f"Style: {args.style}\n"
        f"Output: {args.output}",
        title="Parameters",
    ))

    try:
        # Run the workflow
        final_state = await run_video_ad_generation(
            brand_name=args.brand,
            duration=args.duration,
            style=args.style,
            output_dir=args.output,
            skip_evaluation=args.no_evaluation,
        )

        # Print results
        console.print("\n")
        print_summary(final_state)

        if final_state.error:
            console.print(f"\n[bold red]Error: {final_state.error}[/bold red]")
            sys.exit(1)

        if final_state.final_video_path:
            console.print(
                f"\n[bold green]✓ Video created successfully![/bold green]"
            )
            console.print(f"  Output: {final_state.final_video_path}")

            if final_state.evaluation:
                console.print(
                    f"  Score: {final_state.evaluation.average_score}/10"
                )

    except KeyboardInterrupt:
        console.print("\n[yellow]Generation cancelled by user[/yellow]")
        sys.exit(130)
    except Exception as e:
        console.print(f"\n[bold red]Fatal error: {e}[/bold red]")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


def cli():
    """CLI entry point for package."""
    asyncio.run(main())


if __name__ == "__main__":
    cli()
