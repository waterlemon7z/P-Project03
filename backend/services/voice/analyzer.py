from pathlib import Path
from typing import Any


def analyze_voice(file_path: Path, content_type: str) -> dict[str, Any]:
    """Replace this body with STT/model inference; return the same result keys.

    file_path is the saved upload, content_type is its MIME type. IDs,
    processing status and database writes are owned by the API layer.
    The current implementation returns fixed mock data without reading audio.
    """
    # TODO: 여기서 실제 모델을 수정하면 된다
    return {
        "risk_level": "high",
        "score": 0.92,
        "summary": "보이스피싱 의심",
        "reasons": ["기관 사칭", "송금 요구"],
        "recommendation": "송금을 중단하고 해당 기관에 직접 확인하세요.",
        "details": {
            "mock": True,
            "transcript": "검찰청입니다. 안전계좌로 송금해 주세요.",
        },
    }
