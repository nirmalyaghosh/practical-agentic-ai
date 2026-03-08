from pathlib import Path
from typing import (
    List,
)

from pydantic import (
    BaseModel,
    Field,
)

from audio_qna_agent.app_logger import get_logger
from audio_qna_agent.config import get_settings
from audio_qna_agent.extract import extract_audio
from audio_qna_agent.identify import (
    IdentificationResult,
    build_attributed_transcript,
    identify_speakers,
)
from audio_qna_agent.qna import (
    AttributedAnswer,
    answer_question,
)
from audio_qna_agent.transcribe import (
    DiarizedTranscript,
    transcribe_audio,
)


logger = get_logger(__name__)


class PipelineResult(BaseModel):
    """
    Complete result from running the full
    pipeline on a single clip.
    """

    clip_name: str = Field(
        description="Identifier for this clip",
    )
    audio_path: str = Field(
        description="Path to extracted audio",
    )
    transcript: DiarizedTranscript = Field(
        description="Diarized transcript",
    )
    identification: IdentificationResult = Field(
        description="Speaker identification result",
    )
    attributed_transcript: str = Field(
        description=(
            "Transcript with named speakers"
        ),
    )
    answers: List[AttributedAnswer] = Field(
        default_factory=list,
        description="Q&A answers with attribution",
    )


async def run_pipeline(
    youtube_url: str,
    clip_name: str,
    questions: List[str],
    hf_token: str,
    output_dir: Path,
    device: str = "cpu",
    min_speakers: int = 2,
    max_speakers: int = 5,
) -> PipelineResult:
    """
    Run the full pipeline on a single clip:
    extract, transcribe, identify, answer.
    """
    settings = get_settings()

    # Stage 1: Audio extraction
    logger.info(
        f"[{clip_name}] Stage 1: "
        f"Extracting audio..."
    )
    audio_path = extract_audio(
        youtube_url=youtube_url,
        output_dir=output_dir,
        filename=clip_name,
    )

    # Stage 2: Diarization + transcription
    logger.info(
        f"[{clip_name}] Stage 2: "
        f"Transcribing and diarizing..."
    )
    transcript = transcribe_audio(
        audio_path=audio_path,
        hf_token=hf_token,
        device=device,
        min_speakers=min_speakers,
        max_speakers=max_speakers,
    )

    if not transcript.segments:
        logger.warning(
            f"[{clip_name}] No segments from "
            f"diarization. Stopping pipeline."
        )
        return PipelineResult(
            clip_name=clip_name,
            audio_path=str(audio_path),
            transcript=transcript,
            identification=IdentificationResult(),
            attributed_transcript="",
            answers=[],
        )

    # Stage 3: Speaker identification
    logger.info(
        f"[{clip_name}] Stage 3: "
        f"Identifying speakers..."
    )
    try:
        identification = await identify_speakers(
            transcript=transcript,
            model_name=settings.model_name,
        )
    except Exception as e:
        logger.error(
            f"[{clip_name}] Speaker identification "
            f"failed: {e}"
        )
        return PipelineResult(
            clip_name=clip_name,
            audio_path=str(audio_path),
            transcript=transcript,
            identification=IdentificationResult(),
            attributed_transcript="",
            answers=[],
        )

    attributed = build_attributed_transcript(
        transcript=transcript,
        identification=identification,
    )

    # Stage 4: Q&A
    logger.info(
        f"[{clip_name}] Stage 4: "
        f"Answering {len(questions)} questions..."
    )
    answers: List[AttributedAnswer] = []
    for q in questions:
        try:
            answer = await answer_question(
                question=q,
                attributed_transcript=attributed,
                model_name=settings.model_name,
            )
            answers.append(answer)
        except Exception as e:
            logger.error(
                f"[{clip_name}] Q&A failed for "
                f"'{q[:50]}...': {e}"
            )

    logger.info(
        f"[{clip_name}] Pipeline complete."
    )
    return PipelineResult(
        clip_name=clip_name,
        audio_path=str(audio_path),
        transcript=transcript,
        identification=identification,
        attributed_transcript=attributed,
        answers=answers,
    )
