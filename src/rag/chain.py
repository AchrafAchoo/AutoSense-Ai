import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Literal, Protocol

import yaml
from pydantic import BaseModel

from src.ingestion.schemas import Chunk
from src.rag import index

_PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "answer_v1.yaml"
_RETRIEVAL_LIMIT = 5


class Citation(BaseModel):
    document_id: str
    page: int
    element_id: str


class AnswerCard(BaseModel):
    status: Literal["answered", "needs_clarification", "abstained"]
    answer: str
    citations: list[Citation]
    uncertainties: list[str]
    clarification_question: str | None = None


class UserContext(Protocol):
    groupes_acces: Sequence[str]


class LLMClient(Protocol):
    def generate(self, prompt: str) -> str: ...


class CitationVerificationError(ValueError):
    """Citation de réponse absente des passages récupérés."""


_llm_client: LLMClient | None = None


def configure_llm_client(client: LLMClient) -> None:
    global _llm_client
    _llm_client = client


def verify_citations(
    answer_card: AnswerCard, passages: Sequence[Chunk]
) -> None:
    """Lève une erreur si une citation ne correspond pas à un passage récupéré."""
    available = {
        (chunk.document_id, chunk.page, chunk.element_id) for chunk in passages
    }
    missing = [
        citation
        for citation in answer_card.citations
        if (citation.document_id, citation.page, citation.element_id) not in available
    ]
    if missing:
        references = [
            f"{citation.document_id}:{citation.page}:{citation.element_id}"
            for citation in missing
        ]
        raise CitationVerificationError(
            "Citations absent from retrieved passages: " + ", ".join(references)
        )


def _prompt(question: str, passages: Sequence[Chunk]) -> str:
    prompt_config = yaml.safe_load(_PROMPT_PATH.read_text(encoding="utf-8"))
    passage_data = json.dumps(
        [
            {
                "document_id": chunk.document_id,
                "page": chunk.page,
                "element_id": chunk.element_id,
                "text": chunk.text,
            }
            for chunk in passages
        ],
        ensure_ascii=False,
    )
    user_prompt = prompt_config["user_template"].format(
        question=question,
        passages=passage_data,
    )
    return f"{prompt_config['system']}\n\n{user_prompt}"


def _user_groups(user: UserContext | Mapping[str, object]) -> list[str]:
    groups: object
    if isinstance(user, Mapping):
        groups = user.get("groupes_acces")
    else:
        groups = user.groupes_acces
    if isinstance(groups, (str, bytes)) or not isinstance(groups, Iterable):
        raise TypeError("user.groupes_acces must be an iterable of strings.")
    normalized = list(groups)
    if any(not isinstance(group, str) for group in normalized):
        raise TypeError("user.groupes_acces must contain only strings.")
    return normalized


def answer(
    question: str,
    user: UserContext | Mapping[str, object],
    *,
    llm_client: LLMClient | None = None,
) -> AnswerCard:
    passages = index.search(
        question,
        user_groups=_user_groups(user),
        k=_RETRIEVAL_LIMIT,
    )
    if not passages:
        return AnswerCard(
            status="abstained",
            answer="Aucun passage documentaire autorisé ne permet de répondre.",
            citations=[],
            uncertainties=["Aucune source pertinente n'a été récupérée."],
        )

    client = llm_client or _llm_client
    if client is None:
        raise RuntimeError("Configure an LLMClient before calling answer().")
    response = client.generate(_prompt(question, passages))
    answer_card = AnswerCard.model_validate_json(response)
    verify_citations(answer_card, passages)
    return answer_card
