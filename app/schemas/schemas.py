from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field

class WhatsAppWebhookPayload(BaseModel):
    """Payload received from WhatsApp Webhook."""
    phone_number: str = Field(..., description="Sender's WhatsApp phone number", example="+8801700000000")
    message: str = Field(..., description="Original WhatsApp message text")
    lead_type: Optional[str] = Field(default="inbound", description="Lead type: inbound, client, or agent")

class OfficerCreate(BaseModel):
    """Schema for creating a new officer."""
    name: str = Field(..., description="Full name of the officer")
    phone: str = Field(..., description="Phone number of the officer")
    is_active: bool = Field(default=True, description="Whether the officer is active for routing")

class OfficerResponse(BaseModel):
    """Response schema for Officer."""
    id: int
    name: str
    phone: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class LeadResponse(BaseModel):
    """Response schema for Lead."""
    id: int
    phone_number: str
    assigned_officer_id: int
    lead_type: str
    last_contacted_at: Optional[datetime] = None
    response_time_seconds: Optional[float] = None
    assigned_officer: Optional[OfficerResponse] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class MessageResponse(BaseModel):
    """Response schema for Message."""
    id: int
    lead_id: int
    original_text: str
    rewritten_text: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class WebhookProcessResult(BaseModel):
    """Response returned after processing WhatsApp webhook."""
    status: str = Field(default="success")
    is_new_lead: bool
    lead_id: int
    phone_number: str
    assigned_officer: OfficerResponse
    original_message: str
    rewritten_message: str
    auto_reply_message: str
    lead_arrival_time: str
    response_time_ms: float
    n8n_synced: bool
    whatsapp_sent: bool = Field(default=False, description="Whether actual WhatsApp message was delivered via Meta Cloud API")

class CampaignDispatchRequest(BaseModel):
    """Payload for initiating batch outbound marketing campaign."""
    phone_numbers: List[str] = Field(..., description="List of target WhatsApp numbers")
    base_poster_text: str = Field(..., description="Original Job Poster / Marketing Message")
    lead_type: Optional[str] = Field(default="client", description="Category: client or agent")

class CampaignDispatchItem(BaseModel):
    phone_number: str
    is_new_number: bool
    assigned_officer_name: Optional[str] = None
    unique_rewritten_message: str
    status: str
    whatsapp_sent: bool = False

class CampaignDispatchResult(BaseModel):
    status: str = Field(default="success")
    total_provided: int
    new_contacts_processed: int
    skipped_existing: int
    dispatched_items: List[CampaignDispatchItem]
