import json
import re

from pathlib import Path
from typing import (
    Any,
    Dict,
    List,
)

from pydantic import (
    BaseModel,
    Field,
)

from audio_qna_agent.app_logger import get_logger
from audio_qna_agent.identify import (
    IdentificationResult,
)
from audio_qna_agent.orchestrator import (
    PipelineResult,
)


logger = get_logger(__name__)


class ClipEvaluation(BaseModel):
    """
    Evaluation metrics for a single clip.
    """

    clip_name: str = Field(
        description="Clip identifier",
    )
    sia: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "Speaker Identification Accuracy: "
            "fraction of speakers correctly "
            "identified"
        ),
    )
    qna_accuracy: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "Q&A Attribution Accuracy: fraction "
            "of answers attributed to the correct "
            "speaker"
        ),
    )
    details: Dict[str, Any] = Field(
        default_factory=dict,
        description="Per-speaker breakdown",
    )


class GroundTruth(BaseModel):
    """
    Ground truth for a single clip.
    """

    clip_name: str = Field(
        description="Clip identifier",
    )
    speaker_map: Dict[str, str] = Field(
        description=(
            "Mapping from SPEAKER_XX to actual "
            "name"
        ),
    )
    qna_answers: List[Dict[str, str]] = Field(
        description=(
            "List of {question, speaker_name} "
            "pairs"
        ),
    )


def _names_match(expected: str, actual: str) -> bool:
    """
    Helper function used to compare speaker names
    with tolerance for common variations: nickname
    vs full name ("Geoff" vs "Geoffrey"), titles
    ("Dr. Hinton" vs "Hinton"), and extra
    whitespace or punctuation.

    Returns True if the last name tokens overlap
    or one name contains the other after
    normalisation.
    """
    expected_norm = re.sub(
        r"[^a-z\s]", "", expected.lower(),
    ).strip()
    actual_norm = re.sub(
        r"[^a-z\s]", "", actual.lower(),
    ).strip()

    if expected_norm == actual_norm:
        return True

    if (
        expected_norm in actual_norm
        or actual_norm in expected_norm
    ):
        return True

    expected_parts = expected_norm.split()
    actual_parts = actual_norm.split()
    if not expected_parts or not actual_parts:
        return False

    # Last token (surname) match is sufficient
    if expected_parts[-1] == actual_parts[-1]:
        return True

    # Otherwise require at least one token overlap
    overlap = set(expected_parts) & set(actual_parts)
    return len(overlap) >= 1


def evaluate_clip(
    pipeline_result: PipelineResult,
    ground_truth: GroundTruth,
) -> ClipEvaluation:
    """
    Run full evaluation on a single clip.
    """
    sia = evaluate_identification(
        identification=(
            pipeline_result.identification
        ),
        ground_truth=ground_truth,
    )
    qna_accuracy = evaluate_qna(
        pipeline_result=pipeline_result,
        ground_truth=ground_truth,
    )

    return ClipEvaluation(
        clip_name=pipeline_result.clip_name,
        sia=sia,
        qna_accuracy=qna_accuracy,
        details={
            "num_speakers_detected": (
                pipeline_result.transcript
                .num_speakers
            ),
            "num_speakers_ground_truth": len(
                ground_truth.speaker_map,
            ),
            "num_resolved": len(
                pipeline_result.identification
                .mappings
            ),
            "num_unresolved": len(
                pipeline_result.identification
                .unresolved_speakers
            ),
        },
    )


def evaluate_identification(
    identification: IdentificationResult,
    ground_truth: GroundTruth,
) -> float:
    """
    Compute Speaker Identification Accuracy by
    comparing identified names against ground
    truth.
    """
    gt_map = ground_truth.speaker_map
    correct = 0
    total = len(gt_map)

    if total == 0:
        return 0.0

    for mapping in identification.mappings:
        label = mapping.speaker_label
        if label in gt_map:
            if _names_match(
                gt_map[label],
                mapping.identified_name,
            ):
                correct += 1

    sia = correct / total
    logger.info(
        f"SIA: {correct}/{total} = {sia:.2f}"
    )
    return sia


def evaluate_qna(
    pipeline_result: PipelineResult,
    ground_truth: GroundTruth,
) -> float:
    """
    Compute Q&A Attribution Accuracy by checking
    whether each answer is attributed to the
    correct speaker.
    """
    gt_answers = ground_truth.qna_answers
    correct = 0
    total = min(
        len(gt_answers),
        len(pipeline_result.answers),
    )

    if total == 0:
        return 0.0

    for i in range(total):
        if _names_match(
            gt_answers[i]["speaker_name"],
            pipeline_result.answers[i]
            .attributed_to,
        ):
            correct += 1

    accuracy = correct / total
    logger.info(
        f"Q&A accuracy: {correct}/{total} = "
        f"{accuracy:.2f}"
    )
    return accuracy


def load_ground_truth(
    path: Path,
) -> GroundTruth:
    """
    Load ground truth from a JSON file.
    """
    data = json.loads(
        path.read_text(encoding="utf-8"),
    )
    return GroundTruth(**data)
