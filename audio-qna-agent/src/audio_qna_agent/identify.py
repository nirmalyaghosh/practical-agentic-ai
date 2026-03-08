from typing import (
    Dict,
    List,
)

from pydantic import (
    BaseModel,
    Field,
)
from pydantic_ai import Agent

from audio_qna_agent.app_logger import get_logger
from audio_qna_agent.prompts import get_prompt
from audio_qna_agent.transcribe import (
    DiarizedTranscript,
)


logger = get_logger(__name__)


class SpeakerMapping(BaseModel):
    """
    A mapping from an anonymous speaker label
    to an identified name with confidence.
    """

    speaker_label: str = Field(
        description=(
            "Original label, e.g. SPEAKER_00"
        ),
    )
    identified_name: str = Field(
        description=(
            "Resolved name, or 'Unknown' if "
            "identification failed"
        ),
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score 0.0 to 1.0",
    )
    strategy_used: str = Field(
        description=(
            "Which strategy produced this: "
            "introduction, title_role, or "
            "topic_expertise"
        ),
    )
    reasoning: str = Field(
        description=(
            "Brief explanation of how the "
            "identification was made"
        ),
    )


class IdentificationResult(BaseModel):
    """
    Complete result from speaker identification.
    """

    mappings: List[SpeakerMapping] = Field(
        default_factory=list,
    )
    unresolved_speakers: List[str] = Field(
        default_factory=list,
        description=(
            "Speaker labels that could not be "
            "identified"
        ),
    )


def build_attributed_transcript(
    transcript: DiarizedTranscript,
    identification: IdentificationResult,
) -> str:
    """
    Replace anonymous speaker labels with
    identified names in the transcript.
    """
    label_to_name: Dict[str, str] = {}
    label_to_confidence: Dict[str, float] = {}
    for m in identification.mappings:
        label_to_name[m.speaker_label] = (
            m.identified_name
        )
        label_to_confidence[m.speaker_label] = (
            m.confidence
        )

    lines: List[str] = []
    for seg in transcript.segments:
        name = label_to_name.get(
            seg.speaker, seg.speaker,
        )
        conf = label_to_confidence.get(
            seg.speaker, 0.0,
        )
        timestamp = (
            f"[{seg.start:.1f}s - {seg.end:.1f}s]"
        )
        lines.append(
            f"{timestamp} "
            f"{name} (confidence: {conf:.2f}): "
            f"{seg.text}"
        )
    return "\n".join(lines)


def create_identification_agent(
    model_name: str,
) -> Agent:
    """
    Create the Speaker Identification Agent.
    """
    system_prompt = get_prompt(
        "speaker_identification_agent",
    )
    agent = Agent(
        model_name,
        system_prompt=system_prompt,
        result_type=IdentificationResult,
    )
    return agent


def format_transcript_for_identification(
    transcript: DiarizedTranscript,
) -> str:
    """
    Format a diarized transcript into a string
    for the identification agent.
    """
    lines: List[str] = []
    for seg in transcript.segments:
        timestamp = (
            f"[{seg.start:.1f}s - {seg.end:.1f}s]"
        )
        lines.append(
            f"{timestamp} {seg.speaker}: "
            f"{seg.text}"
        )
    return "\n".join(lines)


async def identify_speakers(
    transcript: DiarizedTranscript,
    model_name: str,
) -> IdentificationResult:
    """
    Run the Speaker Identification Agent on a
    diarized transcript to resolve anonymous
    labels to named individuals.
    """
    agent = create_identification_agent(
        model_name,
    )
    formatted = (
        format_transcript_for_identification(
            transcript,
        )
    )

    prompt = (
        "Here is a diarized transcript from a "
        "news interview. Identify each speaker "
        "by name using introduction patterns, "
        "titles/roles, and topic expertise.\n\n"
        f"{formatted}"
    )

    logger.info(
        "Running speaker identification on "
        f"{transcript.num_speakers} speakers..."
    )
    result = await agent.run(prompt)
    identification = result.data

    resolved = len(identification.mappings)
    unresolved = len(
        identification.unresolved_speakers,
    )
    logger.info(
        f"Identification complete: "
        f"{resolved} resolved, "
        f"{unresolved} unresolved"
    )
    return identification
