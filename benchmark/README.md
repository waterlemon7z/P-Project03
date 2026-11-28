# Phishing Detection Benchmark (Rule-Based vs ML vs AI)

SMS · URL · Voice(STT) 3개 모달리티에 대해 규칙 기반(Rule-Based) 탐지기와 경량 ML / AI 모델의 성능을 동일 기준으로 비교하는 벤치마크 코드입니다.

## 폴더 구조

```text
benchmark/
├── rule_detectors.py              # 모달리티별 규칙 기반 탐지기 (SMS / URL / Voice)
├── run_benchmark.py               # 통합 벤치마크 실행 스크립트
├── README.md                      # 실행 가이드 및 결과 요약
└── results/
    ├── benchmark_summary.csv      # 전체 20개 시나리오 성능 지표
    ├── benchmark_summary.json     # 동일 결과 JSON
    └── sms_type_breakdown.csv     # SMS 유형별(12종) 정확도 비교
```

## 실행 방법

레포지토리 최상단(`P-Project03/`)에서 실행합니다.

```bash
pip install numpy pandas scikit-learn joblib xgboost

# 전체 벤치마크 실행 (기본 경로 자동 탐색)
python benchmark/run_benchmark.py

# 데이터셋 경로를 직접 지정할 경우
python benchmark/run_benchmark.py \
  --sms-hard-test llm/sms/data/hard_test.csv \
  --url-test data/url/v2_test.csv \
  --url-train data/url/v2_train.csv \
  --voice-phishing data/voice_phishing/fss/qwen/qwen_transcripts.csv
```

>음성 STT 원본 및 대용량 URL 학습/평가 데이터셋은 레포지토리에 포함되지 않았습니다. 재현 실행 없이 결과만 확인할 경우 `benchmark/results/` 내 사전 산출 파일을 참고하세요.

## 핵심 결과 요약

| 모달리티 | 데이터셋 | 모델 | Accuracy | F1 | FPR | 지연(ms/건) |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| **SMS** | `hard_test_clean` (n=100) | Rule-Based | 0.8000 | 0.7561 | 0.0200 | 0.0114 |
| **SMS** | `hard_test_noisy_p0.3` (n=100) | Rule-Based | 0.6600 | 0.5000 | 0.0200 | 0.0116 |
| **SMS** | `hard_test_clean` (n=100) | ML (`sms_baseline.pkl`) | 0.2200 | 0.2909 | 0.8800 | 0.0974 |
| **URL** | `v2_test_all` (n=16,791) | Rule-Based | 0.6536 | 0.5000 | 0.1075 | 0.0001 |
| **URL** | `v2_test_all` (n=16,791) | ML (`StandardScaler+LR`) | 0.7397 | 0.6882 | 0.1594 | 0.0003 |
| **URL** | `v2_test_all` (n=16,791) | AI (`XGBoost_V2_A_All`) | **0.9525** | **0.9490** | **0.0529** | 0.0011 |
| **Voice** | `fss_qwen_101_full_100pct` (n=101) | Rule-Based | 0.7624 | 0.8652 | - | 0.0486 |
| **Voice** | `fss_qwen_101_early_50pct` (n=101) | Rule-Based | 0.5347 | 0.6968 | - | 0.0466 |
| **Voice** | `fss_qwen_101_early_25pct` (n=101) | Rule-Based | 0.2871 | 0.4462 | - | 0.0298 |