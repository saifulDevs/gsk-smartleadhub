import asyncio
import logging
import google.generativeai as genai
from app.core.config import settings

logger = logging.getLogger("ai_service")

if settings.GEMINI_API_KEY:
    genai.configure(api_key=settings.GEMINI_API_KEY)
else:
    logger.warning("GEMINI_API_KEY environment variable is not set.")

async def rewrite_message(base_text: str) -> str:
    """
    Asynchronously rewrites marketing message text using Gemini 1.5 Flash
    to produce unique, human-like variants and avoid WhatsApp spam detection.

    Args:
        base_text (str): The original marketing message.

    Returns:
        str: The rewritten unique text variant, or original text if key missing/error occurs.
    """
    if not base_text or not base_text.strip():
        return base_text

    if not settings.GEMINI_API_KEY:
        logger.info("Using original text as GEMINI_API_KEY is not configured.")
        return base_text

    try:
        model = genai.GenerativeModel("gemini-1.5-flash")
        prompt = (
            "You are an expert marketing copywriter. Rewrite the following WhatsApp marketing message "
            "to sound natural, engaging, professional, and unique while preserving all key information, "
            "offers, and contacts. Do not add markdown formatting or introductory text—return ONLY the rewritten message body.\n\n"
            f"Original Message:\n{base_text}"
        )

        response = await asyncio.to_thread(model.generate_content, prompt)

        if response and response.text:
            return response.text.strip()
        return base_text

    except Exception as e:
        logger.error(f"Failed to rewrite message via Gemini API: {e}")
        return base_text
