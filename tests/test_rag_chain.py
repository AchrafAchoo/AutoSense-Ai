from collections.abc import Sequence

import pytest

import src.rag.chain as rag_chain
from src.ingestion.schemas import Chunk
from src.rag.chain import (
    AnswerCard,
    Citation,
    CitationVerificationError,
)


class StubLLMClient:
    def __init__(self, response: AnswerCard) -> None:
        self.response = response
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.response.model_dump_json()


def _chunk() -> Chunk:
    return Chunk(
        document_id="manual-001",
        page=4,
        element_id="text-7",
        type_element="text",
        text="Le voyant indique une température moteur élevée.",
        groupes_acces=["tous"],
    )


def test_answer_uses_retrieved_passages_and_verifies_citations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    passage = _chunk()
    llm_client = StubLLMClient(
        AnswerCard(
            status="answered",
            answer="La température moteur est élevée.",
            citations=[
                Citation(
                    document_id=passage.document_id,
                    page=passage.page,
                    element_id=passage.element_id,
                )
            ],
            uncertainties=[],
        )
    )
    searches: list[tuple[str, Sequence[str], int]] = []

    def fake_search(query: str, user_groups: Sequence[str], k: int) -> list[Chunk]:
        searches.append((query, user_groups, k))
        return [passage]

    monkeypatch.setattr(rag_chain.index, "search", fake_search)
    monkeypatch.setattr(rag_chain, "_llm_client", llm_client)

    result = rag_chain.answer("Que signifie le voyant ?", {"groupes_acces": ["tous"]})

    assert result.status == "answered"
    assert searches == [("Que signifie le voyant ?", ["tous"], 5)]
    assert passage.text in llm_client.prompts[0]


def test_answer_abstains_when_no_passage_is_retrieved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rag_chain.index, "search", lambda *args, **kwargs: [])
    monkeypatch.setattr(rag_chain, "_llm_client", StubLLMClient(
        AnswerCard(
            status="abstained",
            answer="No source.",
            citations=[],
            uncertainties=[],
        )
    ))

    result = rag_chain.answer("Question sans source", {"groupes_acces": ["tous"]})

    assert result.status == "abstained"


def test_verify_citations_rejects_citation_not_in_retrieved_passages() -> None:
    answer_card = AnswerCard(
        status="answered",
        answer="Réponse.",
        citations=[
            Citation(document_id="manual-001", page=99, element_id="missing")
        ],
        uncertainties=[],
    )

    with pytest.raises(CitationVerificationError, match="absent"):
        rag_chain.verify_citations(answer_card, [_chunk()])
