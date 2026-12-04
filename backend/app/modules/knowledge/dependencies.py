from typing import Annotated

from fastapi import Depends

from app.db.session import SessionDep
from app.integrations.embeddings.dependencies import EmbeddingDep
from app.modules.knowledge.repositories import KnowledgeRepository
from app.modules.knowledge.services import KnowledgeService


def get_knowledge_repository(session: SessionDep) -> KnowledgeRepository:
    return KnowledgeRepository(session=session)


KnowledgeRepositoryDep = Annotated[
    KnowledgeRepository, Depends(get_knowledge_repository)
]


def get_knowledge_service(
    knowledge_repo: KnowledgeRepositoryDep, embedding_client: EmbeddingDep
) -> KnowledgeService:
    return KnowledgeService(
        knowledge_repo=knowledge_repo, embedding_client=embedding_client
    )


KnowledgeServiceDep = Annotated[KnowledgeService, Depends(get_knowledge_service)]
