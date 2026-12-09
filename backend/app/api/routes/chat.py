from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional

from app.api.deps import get_db, get_optional_user
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_agent import chat_agent

router = APIRouter(prefix="/agent", tags=["AI Agent Chat"])


@router.post("/chat", response_model=ChatResponse)
def chat_with_enterprise_brain(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Chat endpoint for Enterprise Brain Omni-Agent.
    Dispatches queries seamlessly across PostgreSQL, Neo4j, ChromaDB RAG, and Coordinator Agent.
    """
    try:
        response = chat_agent.handle_message(
            db=db,
            request=request,
            current_user=current_user,
        )
        return response
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Enterprise Brain Agent error: {str(e)}",
        )
