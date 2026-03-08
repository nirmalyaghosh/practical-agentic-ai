from pathlib import Path
from typing import (
    Any,
    Dict,
    List,
)

import torch
import torch.serialization
from pydantic import (
    BaseModel,
    Field,
)

from audio_qna_agent.app_logger import get_logger


# PyTorch 2.6+ defaults to weights_only=True in
# torch.load, but pyannote checkpoints use
# omegaconf types that aren't in the safe globals
# list. Rather than allowlisting each type one by
# one, set weights_only=False for these trusted
# HuggingFace checkpoints.
_original_torch_load = torch.load


def _patched_torch_load(*args, **kwargs):
    """
    Helper function used to patch torch.load to
    force weights_only=False for pyannote
    checkpoint compatibility. Lightning Fabric
    passes weights_only explicitly, so we override
    it unconditionally.
    """
    kwargs["weights_only"] = False
    return _original_torch_load(*args, **kwargs)


torch.load = _patched_torch_load

logger = get_logger(__name__)


class DiarizedSegment(BaseModel):
    """
    A single segment from diarization output.
    """

    speaker: str = Field(
        description="Speaker label, e.g. SPEAKER_00",
    )
    start: float = Field(
        description="Start time in seconds",
    )
    end: float = Field(
        description="End time in seconds",
    )
    text: str = Field(
        description="Transcribed text for segment",
    )


class DiarizedTranscript(BaseModel):
    """
    Complete diarized transcript with segments
    and metadata.
    """

    segments: List[DiarizedSegment] = Field(
        default_factory=list,
    )
    num_speakers: int = Field(
        default=0,
        description="Number of distinct speakers",
    )
    duration_seconds: float = Field(
        default=0.0,
        description="Total audio duration",
    )


def _parse_segments(
    whisperx_result: Dict[str, Any],
) -> List[DiarizedSegment]:
    """
    Helper function used to convert WhisperX
    output into DiarizedSegment objects.
    """
    segments: List[DiarizedSegment] = []
    for seg in whisperx_result.get(
        "segments", [],
    ):
        speaker = seg.get("speaker", "UNKNOWN")
        segments.append(
            DiarizedSegment(
                speaker=speaker,
                start=seg.get("start", 0.0),
                end=seg.get("end", 0.0),
                text=seg.get("text", "").strip(),
            )
        )
    return segments


def transcribe_audio(
    audio_path: Path,
    hf_token: str,
    device: str = "cpu",
    min_speakers: int = 2,
    max_speakers: int = 5,
) -> DiarizedTranscript:
    """
    Run WhisperX on an audio file to produce a
    diarized transcript with word-level alignment.
    """
    import whisperx
    from whisperx.diarize import DiarizationPipeline

    logger.info(
        f"Loading WhisperX model on {device}..."
    )
    model = whisperx.load_model(
        "large-v2",
        device=device,
        compute_type="int8",
    )

    logger.info(
        f"Transcribing {audio_path}..."
    )
    audio = whisperx.load_audio(str(audio_path))
    result = model.transcribe(
        audio, batch_size=16,
    )

    logger.info("Aligning transcript...")
    align_model, metadata = (
        whisperx.load_align_model(
            language_code=result["language"],
            device=device,
        )
    )
    result = whisperx.align(
        result["segments"],
        align_model,
        metadata,
        audio,
        device,
        return_char_alignments=False,
    )

    logger.info("Running diarization...")
    diarize_model = DiarizationPipeline(
        use_auth_token=hf_token,
        device=device,
    )
    diarize_segments = diarize_model(
        audio,
        min_speakers=min_speakers,
        max_speakers=max_speakers,
    )
    result = whisperx.assign_word_speakers(
        diarize_segments, result,
    )

    segments = _parse_segments(result)
    speakers = {s.speaker for s in segments}
    duration = audio.shape[0] / 16000.0

    transcript = DiarizedTranscript(
        segments=segments,
        num_speakers=len(speakers),
        duration_seconds=duration,
    )

    logger.info(
        f"Transcription complete: "
        f"{len(segments)} segments, "
        f"{len(speakers)} speakers, "
        f"{duration:.1f}s"
    )
    return transcript
