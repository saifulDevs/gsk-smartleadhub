import time
import logging
from typing import List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
import httpx

from app.db.database import get_db
from app.models import models
from app.schemas import schemas
from app.services import ai_service, whatsapp_service
from app.core.config import settings

logger = logging.getLogger("webhooks_api")
router = APIRouter()

# Default thank-you auto reply message as specified in Automation.pdf
DEFAULT_AUTO_REPLY = "ধন্যবাদ, কিছু সময়ের মধ্যে আমাদের প্রতিনিধি আপনাকে কল করবে।"

async def get_next_round_robin_officer(db: AsyncSession) -> models.Officer:
    """
    Round-Robin Lead Assignment Logic:
    ----------------------------------
    1. Query all active Marketing Officers (is_active == True).
    2. Raise HTTP 503 if no active officers exist.
    3. Calculate total leads assigned per active officer.
    4. Select active officer with minimum leads for equal distribution.
    """
    result = await db.execute(
        select(models.Officer).where(models.Officer.is_active == True)
    )
    active_officers = result.scalars().all()

    if not active_officers:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No active marketing officers available in database for lead routing."
        )

    active_officer_ids = [officer.id for officer in active_officers]

    count_query = (
        select(
            models.Lead.assigned_officer_id,
            func.count(models.Lead.id).label("total_leads")
        )
        .where(models.Lead.assigned_officer_id.in_(active_officer_ids))
        .group_by(models.Lead.assigned_officer_id)
    )
    count_result = await db.execute(count_query)
    lead_counts = {row.assigned_officer_id: row.total_leads for row in count_result.all()}

    selected_officer = min(
        active_officers,
        key=lambda officer: lead_counts.get(officer.id, 0)
    )

    return selected_officer


@router.post("/webhook/whatsapp", response_model=schemas.WebhookProcessResult, tags=["Webhook"])
async def handle_whatsapp_webhook(
    payload: schemas.WhatsAppWebhookPayload,
    db: AsyncSession = Depends(get_db)
):
    """
    Inbound WhatsApp Lead Routing & Processing (Automation.pdf Workflow):
    ----------------------------------------------------------------------
    1. Receive incoming WhatsApp message payload.
    2. Check Database for Sender's Phone Number:
       - If OLD Lead: Route to previously assigned Marketing Officer.
       - If NEW Lead: Assign via Round-Robin, send Auto-Reply ("ধন্যবাদ, কিছু সময়ের মধ্যে আমাদের প্রতিনিধি আপনাকে কল করবে").
    3. AI Message Rewriting: Use Gemini API to convert incoming/outgoing texts to human-like responses.
    4. Meta WhatsApp Cloud API Dispatch: Sends physical WhatsApp text message to user's phone.
    5. Metrics & n8n Sync: Send phone number, lead arrival time, response time, & officer details to n8n webhook.
    """
    start_time = time.time()
    phone_number = payload.phone_number.strip()
    raw_message = payload.message
    lead_type = payload.lead_type or "inbound"

    if not phone_number or not raw_message:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="phone_number and message are required fields."
        )

    lead_arrival_time = datetime.now(timezone.utc)

    # 1. Query DB for existing lead
    lead_query = await db.execute(
        select(models.Lead)
        .options(selectinload(models.Lead.assigned_officer))
        .where(models.Lead.phone_number == phone_number)
    )
    existing_lead = lead_query.scalar_one_or_none()

    if existing_lead:
        logger.info(f"Existing lead found for phone {phone_number}. Routing to assigned officer ID {existing_lead.assigned_officer_id}.")
        lead = existing_lead
        assigned_officer = existing_lead.assigned_officer
        is_new_lead = False
        lead.last_contacted_at = lead_arrival_time
    else:
        logger.info(f"New lead detected for phone {phone_number}. Executing Round-Robin officer assignment.")
        assigned_officer = await get_next_round_robin_officer(db)
        
        lead = models.Lead(
            phone_number=phone_number,
            assigned_officer_id=assigned_officer.id,
            lead_type=lead_type,
            last_contacted_at=lead_arrival_time
        )
        db.add(lead)
        await db.commit()
        await db.refresh(lead)
        is_new_lead = True
        logger.info(f"New lead created with ID {lead.id}, assigned to officer '{assigned_officer.name}'.")

    # 2. AI Message Rewriting via Gemini 1.5 Flash
    rewritten_text = await ai_service.rewrite_message(raw_message)

    # 3. Formulate Auto-Reply message for lead
    auto_reply = DEFAULT_AUTO_REPLY

    # Store message record in DB
    message_record = models.Message(
        lead_id=lead.id,
        original_text=raw_message,
        rewritten_text=rewritten_text
    )
    db.add(message_record)

    # Response time metric calculation
    response_time_ms = round((time.time() - start_time) * 1000, 2)
    lead.response_time_seconds = round(response_time_ms / 1000.0, 3)
    await db.commit()

    # 4. Dispatch actual WhatsApp message via Meta WhatsApp Cloud API
    whatsapp_sent = await whatsapp_service.send_whatsapp_text_message(phone_number, auto_reply)

    # 5. n8n Syncing to Google Sheets as defined in Automation.pdf
    n8n_payload = {
        "lead_id": lead.id,
        "phone_number": lead.phone_number,
        "is_new_lead": is_new_lead,
        "lead_arrival_time": lead_arrival_time.isoformat(),
        "response_time_ms": response_time_ms,
        "assigned_officer_name": assigned_officer.name,
        "assigned_officer_phone": assigned_officer.phone,
        "original_message": raw_message,
        "rewritten_message": rewritten_text,
        "auto_reply_message": auto_reply,
        "lead_type": lead.lead_type,
        "whatsapp_sent": whatsapp_sent
    }

    n8n_synced = False
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            n8n_response = await client.post(settings.N8N_WEBHOOK_URL, json=n8n_payload)
            if n8n_response.is_success:
                n8n_synced = True
                logger.info(f"Successfully synced lead data to n8n webhook at {settings.N8N_WEBHOOK_URL}.")
            else:
                logger.warning(f"n8n webhook returned status code: {n8n_response.status_code}")
    except Exception as e:
        logger.error(f"Failed to communicate with n8n webhook: {e}")

    return schemas.WebhookProcessResult(
        status="success",
        is_new_lead=is_new_lead,
        lead_id=lead.id,
        phone_number=lead.phone_number,
        assigned_officer=schemas.OfficerResponse.model_validate(assigned_officer),
        original_message=raw_message,
        rewritten_message=rewritten_text,
        auto_reply_message=auto_reply,
        lead_arrival_time=lead_arrival_time.isoformat(),
        response_time_ms=response_time_ms,
        n8n_synced=n8n_synced,
        whatsapp_sent=whatsapp_sent
    )
