"""
brain/ai.py
JARVIS-X AI Engine
Automatic Model Fallback and Error Handling
"""

import logging
import re

from google import genai
from config import GEMINI_API_KEY
from brain.personality import SYSTEM_PROMPT


# ==========================
# LOGGER
# ==========================

logger = logging.getLogger(__name__)


# ==========================
# GEMINI CLIENT
# ==========================

client = genai.Client(
    api_key=GEMINI_API_KEY
)


# ==========================
# MODEL CONFIGURATION
# ==========================

PRIMARY = "gemini-3.5-flash-lite"
BACKUP = "gemini-3.6-flash"


# ==========================
# ERROR IDENTIFICATION
# ==========================

def _error_kind(error):

    status = getattr(error, "status_code", None)

    if status is None:
        status = getattr(error, "code", None)

    if not str(status).isdigit():

        if (
            isinstance(error, (ConnectionError, TimeoutError))
            or type(error).__name__ in {
                "APIConnectionError",
                "APITimeoutError",
                "ConnectError",
                "ConnectTimeout",
                "ReadTimeout"
            }
        ):
            return "connection"

        match = re.search(r"\b([45]\d\d)\b", str(error))

        status = match.group(1) if match else None

    if status is not None:

        if str(status) in {"500", "502", "503", "504"}:
            return "busy"

        if str(status) == "429":
            return "quota"

        if str(status) in {"401", "403"}:
            return "auth"

    message = str(error).lower()

    if "api_key_invalid" in message:
        return "auth"

    if "quota" in message or "resource_exhausted" in message:
        return "quota"

    if "high demand" in message or "service_unavailable" in message:
        return "busy"

    if "connection error" in message:
        return "connection"

    return "other"


# ==========================
# SAFE ERROR DIAGNOSTICS
# ==========================

def _diagnostic(error):

    chain = []

    while error is not None and len(chain) < 5:

        chain.append(type(error).__name__)

        error = error.__cause__ or error.__context__

    return " -> ".join(chain)


# ==========================
# AI REQUEST
# ==========================

def _request(model, prompt):

    interaction = client.interactions.create(
        model=model,
        system_instruction=SYSTEM_PROMPT,
        input=prompt
    )

    response = (interaction.output_text or "").strip()

    if not response:
        raise ValueError("Empty AI response")

    return response


# ==========================
# AUTOMATIC MODEL FALLBACK
# ==========================

def _generate(prompt):

    try:

        print(f"Using AI Model: {PRIMARY}")

        return _request(PRIMARY, prompt)

    except Exception as error:

        kind = _error_kind(error)

        if kind not in {"busy", "connection"}:
            raise

        logger.warning(
            "Primary model failed: %s (%s)",
            kind,
            _diagnostic(error)
        )

        print(f"Switching to backup model: {BACKUP}")

        return _request(BACKUP, prompt)


# ==========================
# NORMAL AI
# ==========================

def ask_ai(prompt):

    try:

        return _generate(prompt)

    except Exception as error:

        kind = _error_kind(error)

        logger.warning(
            "AI request failed: %s (%s)",
            kind,
            _diagnostic(error)
        )

        if kind == "connection":
            return (
                "I couldn't connect to my AI service, Boss. "
                "Please try again in a moment."
            )

        if kind == "busy":
            return (
                "My AI service is temporarily busy, Boss. "
                "Please try again in a moment."
            )

        if kind == "quota":
            return (
                "My AI request limit has been reached, Boss. "
                "Please try again later."
            )

        if kind == "auth":
            return (
                "AI authentication failed, Boss. "
                "Please check the API configuration."
            )

        return (
            "I encountered an AI service problem, Boss. "
            "My local commands are still available."
        )


# ==========================
# MEMORY AI
# ==========================

def ask_memory_ai(prompt):

    try:

        return _generate(prompt)

    except Exception as error:

        logger.warning(
            "Memory AI failed: %s (%s)",
            _error_kind(error),
            _diagnostic(error)
        )

        return None