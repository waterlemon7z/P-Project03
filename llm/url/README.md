# URL 피싱 탐지 — 프로젝트 최종 모델

`POST /internal/url`은 기본적으로 `enhanced_rank_deep`을 사용합니다.
URL 형식을 정규화한 뒤 46개 특징(주소 구조·도메인/경로 패턴·고정 Tranco 순위)을 XGBoost에 입력합니다.
모델은 500개 트리, 최대 깊이 7이며 판정 임계값은 `0.7581841945648194`입니다.
HTML 수집·분석, 프론트·백엔드 변경, 원본 학습 데이터는 이번 변경에 포함하지 않습니다.

## 실행 전 최초 1회

기존 AI API 가상환경에서 실행합니다. 학습 당시 모델 형식과 도메인 접미사 처리를 맞추려면 다음 URL 전용 버전을 사용합니다.

```bash
# pip를 쓰는 환경
python -m pip install -r llm/url/requirements-final.txt
# uv 가상환경이면 대신: uv pip install -r llm/url/requirements-final.txt
python -m llm.url.setup_final_model
```

설정 명령은 공식 Tranco 목록 `GVWK`(2019-11-05, 약 23 MB)를 한 번 내려받아 SHA-256을 검증합니다.
이 파일은 Git에서 제외하며 검증된 파일이 이미 있으면 네트워크 요청 없이 재사용합니다.
요청을 분석할 때에는 외부 사이트나 DNS·HTML에 접근하지 않습니다.
Tranco는 인기 순위이며 안전 사이트 보증이나 화이트리스트가 아닙니다.

기존 URL/SMS API를 재시작할 때 사용합니다. 음성 서버의 별도 실행 설정은 유지합니다.

```bash
python -m uvicorn llm.app:app --host 127.0.0.1 --port 8003
```

기본 최종 모델에는 별도 환경변수 설정이 필요하지 않습니다. 기존 `URL_MODEL_PATH`가 설정돼 있다면 해당 경로가 우선하므로 해제합니다.

## API 및 복구

요청·최상위 응답 형식은 기존과 같습니다.

```json
{"id":"url-test","url":"https://www.google.com/"}
```

응답의 `details`에는 기존 필드와 함께 `model_version`, `preprocessing_version`, `decision_threshold`가 들어갑니다.
점수는 보정된 피싱 확률이 아니며, 실제 판정은 설정된 임계값을 사용합니다.
구글·네이버·example.com의 루트 주소는 끝의 `/` 유무와 관계없이 같은 점수로 판정합니다.

기존 V2로 복구하려면 `URL_MODEL_PATH`를 해제하고 `URL_MODEL_VERSION=v2`로 API를 재시작합니다.
`URL_MODEL_VERSION=final` 또는 환경변수 미설정이면 최종 모델을 사용합니다.

## 평가 결과와 범위

동일한 공개 PhreshPhish 평가 자료 97,213건 기준입니다.

| 모델 | 피싱 탐지율 | 정상 사이트 오탐률 | F1 |
|---|---:|---:|---:|
| 이전 후보(17개 특징) | 56.23% | 4.27% | 69.00% |
| 최종 선정 모델 | 65.99% | 4.14% | 76.50% |

피싱 37,696건 중 24,876건을 탐지해 이전보다 3,681건을 더 탐지했습니다. 12,820건은 놓쳤습니다.
모델·임계값은 출처별 정상 오탐률을 검증 자료에서 5% 이하로 제한한 뒤 탐지율을 비교해 선택했습니다.
학습 386,171건 / 검증 57,020건 / 평가 113,957건으로 도메인과 사용 가능한 페이지 해시를 분리했습니다.
추가 Phresh 자료의 학습·검증 날짜는 2025-09-08까지, 평가 날짜는 2025-09-09~12-16입니다.

이 공개 평가셋은 이전 실험에서 이미 확인했으므로 독립적인 최종 실서비스 평가를 의미하지 않습니다.
한국어 평가 자료는 정상 7건·피싱 118건뿐이므로 한국어 실사용 성능을 확정하지 않습니다.
별도로 학습·평가 도메인과 겹치지 않는 OpenPhish 양성 피드 86건에서는 56건을 탐지했습니다(이전 47건).
양성 목록만 있는 진단이므로 이 결과에서 정상 오탐률이나 전체 정확도를 추정하지 않습니다.

- [최종 선정 기록 및 자산 체크섬](evaluation/final_selection.json)
- [모든 특징·모델 조합의 평가와 한계](evaluation/enhanced_features.json)
- [별도 양성 피드 진단](evaluation/external_openphish_diagnostic.json)

위 기록은 원본 실험의 동결된 코드·모델 해시를 보관합니다. 이번 브랜치는 최종 실행에 필요한 파일만 추렸습니다.
원본 학습 CSV, HTML 원문, 다른 실험 모델과 학습 스크립트는 포함하지 않습니다.

## 파일 구성

- `model_runtime.py`: 최종 모델 기본 선택, 설정·특징·순위 체크섬 검증, V2 복구
- `url_features_v3.py`, `url_features_v4.py`: 정규화와 최종 URL 특징 추출
- `reputation.py`: 고정 순위 로딩; 순위가 없으면 미확인 값으로 처리
- `setup_final_model.py`: 최초 1회 공식 순위 자료 설치
- `models/final/`: 선정된 모델과 설정
- `models/reputation/snapshot.json`: 순위 자료 출처·날짜·체크섬
- `models/v2/`, `predict_url_v2.py`: 기존 V2 복구용 자산
- `tests/test_url_*.py`: 이번 브랜치의 실행·정규화·모델 전환·API 검사

```bash
python -m unittest discover -s tests -p 'test_url_*.py' -v
```

실제 모델 API 검사는 최초 설정 완료 후 실행됩니다. 초기 설정이 없으면 해당 통합 검사만 사유를 표시하고 건너뜁니다.
API 검사는 기존 공용 앱의 URL 경로를 사용하며 SMS 모델의 성능은 이번 검사 범위가 아닙니다.

출처: [Tranco GVWK](https://tranco-list.eu/list/GVWK),
[PhreshPhish](https://huggingface.co/datasets/phreshphish/phreshphish) (CC-BY-4.0, Dalton et al.).
