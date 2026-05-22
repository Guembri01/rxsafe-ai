"""Whisper Large v3 via DeepInfra — pharmacist voice consultation intake."""
from __future__ import annotations

import os
from typing import Any, Dict, Optional

import openai

from app.config import settings


class WhisperService:
    def __init__(self) -> None:
        env_mock = os.environ.get("MOCK_WHISPER", "").lower() in {"1", "true", "yes"}
        self.mock_mode = env_mock or bool(getattr(settings, "MOCK_WHISPER", False))

        if self.mock_mode:
            self.client: Optional[openai.AsyncOpenAI] = None
            self.model = "mock-whisper"
            self.provider = "mock"
        elif getattr(settings, "DEEPINFRA_API_KEY", None):
            self.client = openai.AsyncOpenAI(
                api_key=settings.DEEPINFRA_API_KEY,
                base_url=getattr(settings, "DEEPINFRA_BASE_URL", "https://api.deepinfra.com/v1/openai"),
            )
            self.model = settings.WHISPER_MODEL or "openai/whisper-large-v3"
            self.provider = "deepinfra"
        elif getattr(settings, "OPENAI_API_KEY", None):
            self.client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            self.model = settings.WHISPER_MODEL or "whisper-1"
            self.provider = "openai"
        else:
            self.client = None
            self.model = "mock-whisper"
            self.provider = "mock"
            self.mock_mode = True

    async def transcribe_audio(self, audio_file_path: str, language: str = "en") -> Dict[str, Any]:
        if self.mock_mode or self.client is None:
            return _mock_transcript(audio_file_path)
        try:
            with open(audio_file_path, "rb") as f:
                resp = await self.client.audio.transcriptions.create(
                    model=self.model, file=f, language=language, temperature=0.0,
                )
        except FileNotFoundError:
            return {"error": f"Audio file not found: {audio_file_path}"}
        except Exception as e:
            return {"error": f"Transcription failed ({self.provider}): {e}"}
        return {
            "transcript": getattr(resp, "text", "") or "",
            "language": language,
            "status": "completed",
            "provider": self.provider,
            "model": self.model,
        }


def _mock_transcript(audio_file_path: str) -> Dict[str, Any]:
    name = os.path.basename(audio_file_path) or "consultation.wav"
    transcript = (
        "Hi Mrs. Garcia, I'm the pharmacist on duty. I see you're picking up your "
        "warfarin refill. Are you also still taking the metformin twice a day? "
        "Now, I noticed you mentioned you started taking ibuprofen for your knee "
        "and some St John's Wort for mood — those can interact with the warfarin "
        "and raise your bleeding risk. Also you said you're allergic to penicillin, "
        "right? Let me check your record. I'm increasing your warfarin INR monitoring "
        "to every two weeks until we stabilise."
    )
    return {
        "transcript": transcript,
        "language": "en",
        "status": "completed",
        "provider": "mock",
        "model": "mock-whisper",
        "source_file": name,
    }
