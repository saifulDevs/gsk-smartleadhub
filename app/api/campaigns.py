import logging
from typing import List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.database import get_db
from app.models import models
from app.schemas import schemas
from app.services import ai_service
from app.api.webhooks import get_next_round_robin_officer

logger = logging.getLogger("campaigns_api")
router = APIRouter()

@router.post("/campaign/dispatch", response_model=schemas.CampaignDispatchResult, tags=["Campaigns"])
async def dispatch_outbound_campaign(
    payload: schemas.CampaignDispatchRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Outbound Marketing Automation Endpoint (Automation.pdf Page 2 Workflow):
    -------------------------------------------------------------------------
    1. Receives target phone numbers (Client/Agent list) and base job poster message.
    2. Queries Database to check validity and filter out existing contacts.
    3. Targets ONLY NEW numbers:
       - Assigns new leads via Round-Robin officer allocation.
       - Generates unique AI-rewritten variations of the job poster using Gemini API to prevent WhatsApp spam bans.
       - Saves lead and message records into the database.
    """
    base_poster = payload.base_poster_text.strip()
    phone_numbers = payload.phone_numbers
    lead_type = payload.lead_type or "client"

    if not base_poster or not phone_numbers:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="base_poster_text and phone_numbers array cannot be empty."
        )

    dispatched_items: List[schemas.CampaignDispatchItem] = []
    skipped_count = 0
    new_processed_count = 0

    for phone in phone_numbers:
        clean_phone = phone.strip()
        if not clean_phone:
            continue

        # Check database for existing contact
        existing_query = await db.execute(
            select(models.Lead).where(models.Lead.phone_number == clean_phone)
        )
        existing_lead = existing_query.scalar_one_or_none()

        if existing_lead:
            skipped_count += 1
            dispatched_items.append(schemas.CampaignDispatchItem(
                phone_number=clean_phone,
                is_new_number=False,
                assigned_officer_name=None,
                unique_rewritten_message="Skipped - Contact already exists in database.",
                status="skipped_existing"
            ))
        else:
            # Assign officer and create lead for new contact
            assigned_officer = await get_next_round_robin_officer(db)
            new_lead = models.Lead(
                phone_number=clean_phone,
                assigned_officer_id=assigned_officer.id,
                lead_type=lead_type,
                last_contacted_at=datetime.now(timezone.utc)
            )
            db.add(new_lead)
            await db.commit()
            await db.refresh(new_lead)

            # Generate unique AI message variation via Gemini to prevent anti-spam ban
            unique_message = await ai_service.rewrite_message(base_poster)

            # Save message record
            msg_record = models.Message(
                lead_id=new_lead.id,
                original_text=base_poster,
                rewritten_text=unique_message
            )
            db.add(msg_record)
            await db.commit()

            new_processed_count += 1
            dispatched_items.append(schemas.CampaignDispatchItem(
                phone_number=clean_phone,
                is_new_number=True,
                assigned_officer_name=assigned_officer.name,
                unique_rewritten_message=unique_message,
                status="dispatched"
            ))

    return schemas.CampaignDispatchResult(
        status="success",
        total_provided=len(phone_numbers),
        new_contacts_processed=new_processed_count,
        skipped_existing=skipped_count,
        dispatched_items=dispatched_items
    )
