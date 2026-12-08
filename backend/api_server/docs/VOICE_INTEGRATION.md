# 제출용 음성 분석

일반 모드의 `/api/voice`는 실제 로컬 STT와 고정 A.X 분류기를 호출합니다.

```text
음성 업로드 → 파일·DB pending 저장 → 202 {id}
→ processing → faster-whisper 한국어 전사
→ 문장 순서대로 최근 3문장 A.X 입력 → 무경보/주의/비상
→ 문장별 점수·변화·최초 경고 위치와 결과 DB 저장 → completed
GET /api/result/{id} / GET /api/history?type=voice
```

## 설치·실행

프로젝트 루트에서 `uv`를 사용합니다. 백엔드/A.X와 STT는 별도 환경입니다.

```bash
uv sync --group dev
uv pip install --python .venv/bin/python -r backend/services/voice/requirements-model.txt
uv venv --python 3.12 .venv-stt
uv pip install --python .venv-stt/bin/python -r backend/services/voice/requirements-stt.txt
.venv/bin/python -m backend.api_server.main
```

`.venv-stt` 생성 시 프로젝트 Python 요구사항(3.14)과 다르다는 경고는 별도 STT 환경에 대한 것입니다.
A.X 공개 가중치와 Whisper small 가중치는 최초 사용 시 내려받습니다. classifier head·정책은
`models/voice/artifacts/submission_v1/`에 포함하며 `data/` 원본·실험 폴더가 없어도 실행 가능합니다.
joblib 아티팩트는 저장소에 포함된 신뢰할 수 있는 파일만 사용합니다.

- 기본 STT: `faster-whisper small`, 한국어, CPU/int8. CPU만으로 실행 가능.
- `VOICE_STT_PYTHON`: 별도 STT Python 경로. 미설정 시 `.venv-stt` 자동 탐색, 없으면 현재 Python 사용.
- `VOICE_STT_MODEL`: 모델명/로컬 경로, 기본 `small`.
- `VOICE_STT_DEVICE=cpu|cuda`, `VOICE_STT_COMPUTE_TYPE=int8|float16`.
- `VOICE_MODEL_DEVICE=cpu|mps|cuda`: A.X 장치. 미설정 시 자동 선택.
- `VOICE_STT_TIMEOUT_SECONDS`: STT 실행 제한, 기본 900초.
- 위 변수는 **셸 환경변수**로 지정합니다. 백엔드 `.env`의 일반 설정과 다릅니다.
- 음성 경로에는 `AI_SERVER_URL`이 필요 없습니다. URL/SMS 경로는 기존 동작 유지.
- `--mock true/false`는 데모 전용이며 실제 분석·저장을 생략합니다. 실제 확인 시 `--mock`을 쓰지 않습니다.

```bash
curl -X POST http://127.0.0.1:8000/api/voice -F 'file=@record.wav'
curl http://127.0.0.1:8000/api/result/<id>
curl 'http://127.0.0.1:8000/api/history?type=voice'
.venv/bin/python -m backend.services.voice.smoke_test record.wav --output /tmp/voice-smoke.json
.venv/bin/python -m pytest backend/test -q
```

실제 HTTP 클라이언트는 202 이후 결과를 반복 조회합니다. FastAPI TestClient는 백그라운드 작업 종료까지 기다립니다.
프론트엔드 `EXPO_PUBLIC_USE_MOCK=false`, `EXPO_PUBLIC_API_URL=<백엔드 주소>`를 설정해야 실제 API에 요청합니다.

## 고정 모델·결과

- `voice-learned-early-dual-v1`: 공개 A.X 인코더 고정 + 기존 선형 head + 조기 head + 행동 규칙.
- 새 인코더 파인튜닝 후보·LLM·교차검증 모델은 서비스에 연결하지 않습니다.
- 기존 텍스트 개발 평가 355통화(피싱153/정상202): 비상 TP150 / FN3 / FP19 / TN183, Recall98.04%.
- 위 수치는 STT를 포함한 실제 음성 종단 정확도가 아닙니다. 기존 test 반복 열람에 따른 한계가 있습니다.
- `details`: `mock=false`, 전사·세그먼트·`sentence_results`·`first_attention_step`·`first_emergency_step`.
- `sentence_results`: 문장·최근 입력·점수·delta·누적 경고 단계. 현재까지 본 문장만 사용.
- 무경보=`unknown`, 주의=`medium`, 비상=`high`. 무경보는 안전 판정이 아닙니다.
- 점수는 보정된 확률이 아니며 행동 규칙이 점수와 별도로 단계를 올릴 수 있습니다.
- STT 문장 경계·오인식은 판별 결과에 영향을 줍니다. 실제 통화 가로채기나 실시간 STT 스트리밍은 구현하지 않습니다.
- 세그먼트 종료 시각은 문장 음성의 정확한 종료 시각/실제 탐지 지연이 아닙니다.
- 전사 실패·무음·모델 오류는 `failed`로 저장하며 mock/정상 판정으로 대체하지 않습니다.
- 분석은 API 프로세스 내 백그라운드 작업, 한 번에 한 음성 분석입니다. 재시도 큐·프로세스 재시작 복구는 없습니다.
