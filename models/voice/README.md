# 제출용 음성 판별 모델

서비스 모델은 `voice-learned-early-dual-v1`로 고정합니다. LLM과 신규 인코더 파인튜닝 후보는 적용하지 않습니다.

```text
models/voice/
  encoder.py              공개 A.X 고정 인코더
  final_model.py          기존 선형 head·과거 top-3 집계
  learned_early_model.py  조기 head 결합
  staged_model.py         무경보·주의·비상 상태
  early_actions.py        기존 행동 규칙 (해시 고정)
  text.py                 문장 분리·정규화
  artifacts/submission_v1/  제출 head·정책·해시 목록
  tests/                  서비스 회귀 테스트
  experiments/            로컬 학습·실험 보관 (Git 제외)
```

음성 STT와 API 연결은 `backend/services/voice/analyzer.py`가 담당합니다.
A.X 공개 가중치는 최초 실행 시 다운로드하며, raw data와 실험 결과는 서비스 실행에 필요하지 않습니다.

```python
from models.voice.learned_early_model import LearnedEarlyVoiceModel
model = LearnedEarlyVoiceModel(mode="dual")
call = model.new_call()
result = call.push("문자 메시지로 보낸 파일을 설치해 주세요.")
print(result["alert_label"], result["score"])
```

```bash
.venv/bin/python -m pytest backend/test models/voice/tests -q
```

`tests/`에는 서비스 테스트·과거 실험 테스트·실험 보고서를 로컬 보관하며 Git에서 제외합니다.
실험 보고서 경로는 `tests/reports/`입니다.
실험 스크립트의 옛 실행 명령·데이터 경로는 제출 실행 경로가 아닙니다.

[설치·API 호출](../../backend/api_server/VOICE_INTEGRATION.md)
