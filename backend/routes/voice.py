"""
Voice API Routes
Handles speech-to-text (OpenAI Whisper) and text-to-speech (OpenAI TTS)
"""

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse
from typing import Optional
from datetime import datetime
import logging
import base64
import os
import tempfile

from agent.react_agent import agent_manager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/voice", tags=["Voice"])

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")


async def transcribe_audio(audio_data: bytes, filename: str = "audio.webm") -> str:
    """Transcribe audio using OpenAI Whisper API"""
    from openai import OpenAI

    client = OpenAI(api_key=OPENAI_API_KEY)

    # Write audio to temp file (Whisper needs a file-like object with name)
    suffix = "." + filename.rsplit(".", 1)[-1] if "." in filename else ".webm"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(audio_data)
        tmp_path = tmp.name

    try:
        with open(tmp_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language="en",
            )
        return transcript.text
    finally:
        os.unlink(tmp_path)


async def generate_speech(text: str) -> bytes:
    """Generate speech from text using OpenAI TTS API"""
    from openai import OpenAI

    client = OpenAI(api_key=OPENAI_API_KEY)

    # Truncate very long responses to keep audio reasonable
    tts_text = text[:4000] if len(text) > 4000 else text

    response = client.audio.speech.create(
        model="tts-1",
        voice="alloy",
        input=tts_text,
        response_format="mp3",
    )

    return response.content


@router.post("/transcribe")
async def voice_chat(
    audio: UploadFile = File(...),
    session_id: Optional[str] = Form(None),
    user_id: Optional[str] = Form(None),
    tts: Optional[str] = Form("true"),
):
    """
    Voice chat endpoint:
    1. Receives audio recording from the browser
    2. Transcribes it with OpenAI Whisper
    3. Sends the text to the Clarity agent
    4. Optionally generates TTS audio of the response
    5. Returns transcription, AI response, and audio (base64)
    """
    if not OPENAI_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="OPENAI_API_KEY not configured. Voice features require an OpenAI API key.",
        )

    try:
        # 1. Read the uploaded audio
        audio_data = await audio.read()
        filename = audio.filename or "recording.webm"
        logger.info(f"Received voice audio: {filename} ({len(audio_data)} bytes)")

        # 2. Transcribe with Whisper
        transcription = await transcribe_audio(audio_data, filename)
        logger.info(f"Transcription: {transcription[:100]}...")

        if not transcription.strip():
            return JSONResponse(content={
                "transcription": "",
                "response": "I couldn't hear anything. Please try again.",
                "audio": None,
                "timestamp": datetime.utcnow().isoformat(),
            })

        # 3. Send to Clarity agent
        agent = agent_manager.get_agent(session_id)
        result = await agent.chat(
            message=transcription,
            user_id=user_id,
            user_context=None,
        )

        ai_response = result["response"]

        # 4. Generate TTS audio if requested
        audio_base64 = None
        if tts.lower() == "true":
            try:
                speech_bytes = await generate_speech(ai_response)
                audio_base64 = base64.b64encode(speech_bytes).decode("utf-8")
            except Exception as e:
                logger.error(f"TTS generation error: {e}")
                # Continue without audio — still return text

        # 5. Return response
        return JSONResponse(content={
            "transcription": transcription,
            "response": ai_response,
            "audio": audio_base64,
            "tools_used": result.get("tools_used", []),
            "timestamp": datetime.utcnow().isoformat(),
        })

    except Exception as e:
        logger.error(f"Voice chat error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Voice processing error: {str(e)}")


@router.get("/health")
async def voice_health():
    """Check if voice services are configured"""
    return {
        "status": "ready" if OPENAI_API_KEY else "unavailable",
        "stt_model": "whisper-1",
        "tts_model": "tts-1",
        "message": "Voice services ready" if OPENAI_API_KEY else "OPENAI_API_KEY not configured",
    }
