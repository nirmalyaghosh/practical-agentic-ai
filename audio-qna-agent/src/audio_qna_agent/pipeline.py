import asyncio
import json
import sys

from pathlib import Path

from audio_qna_agent.app_logger import get_logger
from audio_qna_agent.config import get_settings
from audio_qna_agent.evaluate import (
    evaluate_clip,
    load_ground_truth,
)
from audio_qna_agent.orchestrator import (
    run_pipeline,
)


logger = get_logger(__name__)


def main() -> None:
    """
    CLI entry point.
    """
    if len(sys.argv) < 2:
        print(
            "Usage: python -m audio_qna_agent "
            "<clips_config.json>"
        )
        sys.exit(1)

    clips_config_path = Path(sys.argv[1])
    if not clips_config_path.exists():
        print(
            f"Config not found: "
            f"{clips_config_path}"
        )
        sys.exit(1)

    asyncio.run(
        run_all_clips(clips_config_path),
    )


async def run_all_clips(
    clips_config_path: Path,
) -> None:
    """
    Run the pipeline on all clips defined in a
    config file and evaluate against ground truth.
    """
    config = json.loads(
        clips_config_path.read_text(
            encoding="utf-8",
        ),
    )
    settings = get_settings()
    output_dir = settings.output_dir

    results = []
    for clip in config["clips"]:
        clip_name = clip["name"]
        youtube_url = clip["url"]
        questions = clip["questions"]
        gt_path = Path(clip["ground_truth"])
        min_speakers = clip.get(
            "min_speakers", 2,
        )
        max_speakers = clip.get(
            "max_speakers", 5,
        )

        logger.info(
            f"Processing clip: {clip_name}"
        )

        pipeline_result = await run_pipeline(
            youtube_url=youtube_url,
            clip_name=clip_name,
            questions=questions,
            hf_token=settings.hf_token,
            output_dir=output_dir,
            min_speakers=min_speakers,
            max_speakers=max_speakers,
        )

        ground_truth = load_ground_truth(gt_path)
        evaluation = evaluate_clip(
            pipeline_result=pipeline_result,
            ground_truth=ground_truth,
        )
        results.append(evaluation)

        print(
            f"\n{clip_name}: "
            f"SIA={evaluation.sia:.2f}, "
            f"Q&A={evaluation.qna_accuracy:.2f}"
        )

    print("\n--- Summary ---")
    print(
        f"{'Clip':<20} "
        f"{'SIA':>6} "
        f"{'Q&A':>6}"
    )
    print("-" * 34)
    for e in results:
        print(
            f"{e.clip_name:<20} "
            f"{e.sia:>5.2f} "
            f"{e.qna_accuracy:>5.2f}"
        )


if __name__ == "__main__":
    main()
