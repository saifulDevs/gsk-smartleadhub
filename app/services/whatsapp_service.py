import logging
import httpx
from app.core.config import settings

logger = logging.getLogger("whatsapp_service")

async def send_whatsapp_text_message(recipient_phone: str, message_text: str) -> bool:
    """
    Sends an actual WhatsApp text message to recipient via Meta WhatsApp Business Cloud API.
    
    Args:
        recipient_phone (str): Target phone number in format e.g. +8801636157139 or 8801636157139.
        message_text (str): The body text of the WhatsApp message.

    Returns:
        bool: True if Meta API successfully accepts message dispatch, False otherwise.
    """
    if not settings.WHATSAPP_PHONE_NUMBER_ID or not settings.WHATSAPP_ACCESS_TOKEN:
        logger.warning("Meta WhatsApp Cloud API credentials (WHATSAPP_PHONE_NUMBER_ID / WHATSAPP_ACCESS_TOKEN) are not set in environment.")
        return False

    # Format phone number for Meta Graph API (remove +, whitespace, or hyphens)
    clean_phone = recipient_phone.replace("+", "").replace(" ", "").replace("-", "").strip()

    url = f"https://graph.facebook.com/{settings.WHATSAPP_VERSION}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": clean_phone,
        "type": "text",
        "text": {
            "preview_url": False,
            "body": message_text
        }
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            if response.is_success:
                logger.info(f"Meta WhatsApp Cloud API successfully delivered message to {clean_phone}.")
                return True
            else:
                logger.error(f"Meta WhatsApp Cloud API error ({response.status_code}): {response.text}")
                return False
    except Exception as e:
        logger.error(f"Failed to communicate with Meta WhatsApp Cloud API for recipient {clean_phone}: {e}")
        return False
