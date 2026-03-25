from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Dict, Any
from app.services.llm_service import LLMService
from app.services.anomaly_service import AnomalyService
from app.database import get_async_session
from sqlalchemy.ext.asyncio import AsyncSession
from app.users import current_active_user
from app.db.models import User
import uuid

router = APIRouter()

class QueryRequest(BaseModel):
    text: str

@router.post("/parse")
async def parse_query(
    request: QueryRequest,
    llm_service: LLMService = Depends(LLMService),
    current_user: User = Depends(current_active_user),
) -> Dict[str, Any]:
    """
    Endpoint to parse natural language queries into structured intents.
    """
    try:
        result = await llm_service.parse_query(request.text)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/explain/{anomaly_id}")
async def explain_anomaly(
    anomaly_id: uuid.UUID,
    db: AsyncSession = Depends(get_async_session),
    llm_service: LLMService = Depends(LLMService),
    current_user: User = Depends(current_active_user),
) -> Dict[str, Any]:
    """
    On-demand "Deep Dive" explanation for a specific anomaly.
    """
    anomaly_service = AnomalyService(db)
    # Fetch anomaly
    from sqlalchemy import select
    from app.db.models import Anomaly
    
    stmt = select(Anomaly).where(Anomaly.id == anomaly_id)
    result = await db.execute(stmt)
    anomaly = result.scalar_one_or_none()
    
    if not anomaly:
        raise HTTPException(status_code=404, detail="Anomaly not found")
        
    # Generate a more detailed deep dive if requested
    # For now, we return the existing reasoning or generate a fresh one if missing
    if anomaly.reasoning:
        return {"explanation": anomaly.reasoning}
        
    receipt_data = {
        "date": anomaly.date.date().isoformat(),
        "type": anomaly.type,
        "actual_value": anomaly.actual_value,
        "baseline_value": anomaly.baseline_value,
        "estimated_roi_impact": anomaly.estimated_roi_impact,
        "weather_summary": "Check reasoning for details", # Simpler for deep dive context
        "events_summary": "Check reasoning for details"
    }
    explanation = await llm_service.generate_anomaly_receipt(receipt_data)
    
    # Update anomaly with reasoning
    anomaly.reasoning = explanation
    await db.commit()
    
    return {"explanation": explanation}
