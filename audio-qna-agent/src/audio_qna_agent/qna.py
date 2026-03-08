from typing import (
    List,
)

from pydantic import (
    BaseModel,
    Field,
)
from pydantic_ai import Agent

from audio_qna_agent.app_logger import get_logger
from audio_qna_agent.prompts import get_prompt


logger = get_logger(__name__)


class AttributedAnswer(BaseModel):
    """
    An answer with speaker attribution and
    confidence propagation.
    """

    answer: str = Field(
        description="The answer text",
    )
    attributed_to: str = Field(
        description=(
            "Speaker name the answer is "
            "attributed to"
        ),
    )
    attribution_confidence: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "Confidence in the attribution, "
            "propagated from identification"
        ),
    )
    source_segments: List[str] = Field(
        default_factory=list,
        description=(
            "Timestamps of segments used to "
            "form the answer"
        ),
    )


async def answer_question(
    question: str,
    attributed_transcript: str,
    model_name: str,
) -> AttributedAnswer:
    """
    Answer a question using the attributed
    transcript, with speaker attribution and
    confidence propagation.
    """
    agent = create_qna_agent(model_name)

    prompt = (
        "Here is an attributed transcript from "
        "a news interview. Each line includes "
        "the speaker name and a confidence "
        "score for that identification.\n\n"
        f"{attributed_transcript}\n\n"
        f"Question: {question}"
    )

    logger.info(
        f"Answering question: {question[:60]}..."
    )
    result = await agent.run(prompt)
    answer = result.data

    logger.info(
        f"Answer attributed to "
        f"{answer.attributed_to} "
        f"(confidence: "
        f"{answer.attribution_confidence:.2f})"
    )
    return answer


def create_qna_agent(
    model_name: str,
) -> Agent:
    """
    Create the Q&A Agent.
    """
    system_prompt = get_prompt("qna_agent")
    agent = Agent(
        model_name,
        system_prompt=system_prompt,
        result_type=AttributedAnswer,
    )
    return agent
