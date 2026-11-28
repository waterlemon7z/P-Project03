from __future__ import annotations

import argparse
import json
import random
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

try:
    from benchmark.rule_detectors import SmsRuleDetector, UrlRuleDetector, VoiceRuleDetector
except ImportError:
    from rule_detectors import SmsRuleDetector, UrlRuleDetector, VoiceRuleDetector

ROOT_DIR = Path(__file__).resolve().parent.parent


def resolve_candidate_path(given: Optional[Path], candidates: Sequence[Path]) -> Optional[Path]:
    if given is not None and given.exists():
        return given
    for cand in candidates:
        if cand.exists():
            return cand
    return given


# Common utilities
def norm_sms(text: str) -> str:
    text = re.sub(r"http\S+|www\.\S+", "URL", str(text))
    text = re.sub(r"\d", "0", text)
    text = re.sub(r"\s+", "", text)
    return text


def noisy_sms(text: str, p: float = 0.3, rng: Optional[random.Random] = None) -> str:
    rng = rng or random.Random(0)
    out = []
    for ch in str(text):
        out.append(ch)
        if ch != " " and rng.random() < p:
            out.append(rng.choice([" ", ".", "*", "_"]))
    return "".join(out)


def compute_binary_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_score: Optional[np.ndarray] = None,
) -> Dict[str, Optional[float]]:
    y_true = np.asarray(y_true, dtype=int)
    y_pred = np.asarray(y_pred, dtype=int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()

    fpr = fp / (fp + tn) if (fp + tn) > 0 else None
    auc = None
    if y_score is not None and len(np.unique(y_true)) == 2:
        auc = float(roc_auc_score(y_true, y_score))

    return {
        "n": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "fpr": round(float(fpr), 4) if fpr is not None else None,
        "roc_auc": round(auc, 4) if auc is not None else None,
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }


def measure_latency_ms(fn, inputs, repeats: int = 1) -> Tuple[np.ndarray, float]:
    t0 = time.perf_counter()
    out = None
    for _ in range(repeats):
        out = fn(inputs)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0 / repeats
    per_item_ms = elapsed_ms / max(len(inputs), 1)
    return out, round(per_item_ms, 4)


# 1. SMS Benchmark
def run_sms_benchmark(
    hard_test_path: Path,
    sms_baseline_path: Optional[Path],
    run_hf_tfidf: bool,
    out_dir: Path,
) -> List[Dict[str, object]]:
    print("\n" + "=" * 72)
    print("[1/3] SMS Benchmark (llm/sms/data/hard_test.csv + character obfuscation noise test)")
    print("=" * 72)

    hard = pd.read_csv(hard_test_path)
    y_hard = hard["label"].to_numpy()
    texts_clean = hard["content"].astype(str).tolist()

    rng = random.Random(0)
    texts_noisy = [noisy_sms(t, p=0.3, rng=rng) for t in texts_clean]

    rows: List[Dict[str, object]] = []
    type_table = pd.DataFrame(index=sorted(hard["type"].unique()))

    # 1-A. Non-AI rule-based detector
    rule_det = SmsRuleDetector(threshold=0.5)
    for split_name, texts in [("hard_test_clean", texts_clean), ("hard_test_noisy_p0.3", texts_noisy)]:
        probs, ms = measure_latency_ms(lambda x: rule_det.predict_proba(x)[:, 1], texts)
        preds = (probs >= rule_det.threshold).astype(int)
        metrics = compute_binary_metrics(y_hard, preds, probs)
        rows.append(
            {
                "modality": "SMS",
                "dataset": split_name,
                "model": "RuleBased(SmsRuleDetector)",
                "ms_per_item": ms,
                **metrics,
            }
        )
        type_table[f"Rule_{split_name}"] = (
            (pd.Series(preds) == hard["label"]).groupby(hard["type"]).mean().round(2)
        )
        print(f"\n--- SMS RuleBased ({split_name}) | {ms:.4f} ms/item ---")
        print(classification_report(y_hard, preds, target_names=["Normal", "Scam"], digits=3))
        print(f"False Positive Rate (FPR): {metrics['fpr']:.3f}")

    # 1-B. Evaluate existing trained baseline model (llm/sms/model/sms_baseline.pkl)
    if sms_baseline_path and sms_baseline_path.exists():
        try:
            bundle = joblib.load(sms_baseline_path)
            base_vec = bundle["vec"]
            base_clf = bundle["model"]

            for split_name, texts in [("hard_test_clean", texts_clean), ("hard_test_noisy_p0.3", texts_noisy)]:
                probs, ms = measure_latency_ms(
                    lambda x: base_clf.predict_proba(base_vec.transform(x))[:, 1], texts
                )
                preds = (probs >= 0.5).astype(int)
                metrics = compute_binary_metrics(y_hard, preds, probs)
                rows.append(
                    {
                        "modality": "SMS",
                        "dataset": split_name,
                        "model": "ML(sms_baseline.pkl)",
                        "ms_per_item": ms,
                        **metrics,
                    }
                )
                type_table[f"BaselinePkl_{split_name}"] = (
                    (pd.Series(preds) == hard["label"]).groupby(hard["type"]).mean().round(2)
                )
                print(f"\n--- SMS sms_baseline.pkl ({split_name}) | {ms:.4f} ms/item ---")
                print(classification_report(y_hard, preds, target_names=["Normal", "Scam"], digits=3))
                print(f"False Positive Rate (FPR): {metrics['fpr']:.3f}")
        except Exception as exc:
            print(f"[Info] Skipping sms_baseline.pkl evaluation: {exc}")

    # 1-C. Optional: Retrain and compare on HuggingFace Korean_message (--with-hf-sms)
    if run_hf_tfidf:
        try:
            from datasets import load_dataset

            print("\n[SMS ML] Loading meal-bbang/Korean_message, deduplicating, and training...")
            ds = load_dataset("meal-bbang/Korean_message")
            df = ds["train"].to_pandas()
            df["label"] = (df["class"] == 2).astype(int)
            df["norm"] = df["content"].apply(norm_sms)
            dd = df.drop_duplicates("norm")

            X_tr, X_te, y_tr, y_te = train_test_split(
                dd["content"], dd["label"], test_size=0.2, random_state=42, stratify=dd["label"]
            )
            vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), max_features=50000)
            X_tr_vec = vec.fit_transform(X_tr)
            clf = LogisticRegression(max_iter=1000).fit(X_tr_vec, y_tr)

            rng_te = random.Random(0)
            X_te_noisy = [noisy_sms(t, p=0.3, rng=rng_te) for t in X_te]
            for split_name, xs, ys in [
                ("korean_msg_dedup_test", list(X_te), y_te.to_numpy()),
                ("korean_msg_dedup_noisy_p0.3", X_te_noisy, y_te.to_numpy()),
                ("hard_test_clean", texts_clean, y_hard),
                ("hard_test_noisy_p0.3", texts_noisy, y_hard),
            ]:
                probs, ms = measure_latency_ms(lambda x: clf.predict_proba(vec.transform(x))[:, 1], xs)
                preds = (probs >= 0.5).astype(int)
                metrics = compute_binary_metrics(ys, preds, probs)
                rows.append(
                    {
                        "modality": "SMS",
                        "dataset": split_name,
                        "model": "ML(TF-IDF_char2-4+LR_retrain)",
                        "ms_per_item": ms,
                        **metrics,
                    }
                )
                if split_name.startswith("hard_test"):
                    type_table[f"TFIDF_LR_{split_name}"] = (
                        (pd.Series(preds) == hard["label"]).groupby(hard["type"]).mean().round(2)
                    )
                print(f"\n--- SMS TF-IDF+LR ({split_name}) | {ms:.4f} ms/item ---")
                print(classification_report(ys, preds, target_names=["Normal", "Scam"], digits=3))
                print(f"False Positive Rate (FPR): {metrics['fpr']:.3f}")
        except Exception as exc:
            print(f"[Info] Skipping HF dataset training (--with-hf-sms): {exc}")

    type_table.to_csv(out_dir / "sms_type_breakdown.csv", encoding="utf-8-sig")
    print("\n=== hard_test Accuracy by Type ===")
    print(type_table)
    return rows


# 2. URL Benchmark
def run_url_benchmark(
    url_test_path: Path,
    url_model_path: Optional[Path],
    url_config_path: Optional[Path],
    url_train_path: Optional[Path],
) -> List[Dict[str, object]]:
    print("\n" + "=" * 72)
    print(f"[2/3] URL Benchmark ({url_test_path.name}: Overall and by Kaggle / PhiUSIIL source)")
    print("=" * 72)

    df_test = pd.read_csv(url_test_path)
    y_test = df_test["label"].to_numpy()
    rows: List[Dict[str, object]] = []

    def eval_and_record(model_name: str, probs: np.ndarray, threshold: float, ms: float) -> None:
        preds = (probs >= threshold).astype(int)
        metrics = compute_binary_metrics(y_test, preds, probs)
        rows.append(
            {
                "modality": "URL",
                "dataset": "v2_test_all",
                "model": model_name,
                "ms_per_item": ms,
                **metrics,
            }
        )
        print(f"\n--- URL {model_name} (threshold={threshold:.2f}) | {ms:.4f} ms/item ---")
        print(classification_report(y_test, preds, target_names=["Benign", "Phishing"], digits=3))
        print(f"False Positive Rate (FPR): {metrics['fpr']:.3f} | ROC-AUC: {metrics['roc_auc']:.4f}")

        if "source" in df_test.columns:
            for src, grp in df_test.groupby("source"):
                idx = grp.index.to_numpy()
                sub_m = compute_binary_metrics(y_test[idx], preds[idx], probs[idx])
                rows.append(
                    {
                        "modality": "URL",
                        "dataset": f"v2_test_{src}",
                        "model": model_name,
                        "ms_per_item": ms,
                        **sub_m,
                    }
                )
                print(
                    f"  └ Source [{src}] (n={sub_m['n']}): "
                    f"F1={sub_m['f1']:.3f}, Recall={sub_m['recall']:.3f}, "
                    f"FPR={sub_m['fpr']:.3f}, AUC={sub_m['roc_auc']:.4f}"
                )

    # 2-A. Non-AI rule-based detector
    url_rule = UrlRuleDetector(threshold=0.40)
    probs_rule, ms_rule = measure_latency_ms(lambda d: url_rule.predict_proba(d)[:, 1], df_test)
    eval_and_record("RuleBased(UrlRuleDetector)", probs_rule, url_rule.threshold, ms_rule)

    # 2-B. Evaluate existing XGBoost V2_A_All model
    if url_model_path and url_model_path.exists() and url_config_path and url_config_path.exists():
        try:
            from xgboost import XGBClassifier

            with open(url_config_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            features = cfg["features"]
            threshold = float(cfg["threshold"])

            xgb = XGBClassifier()
            xgb.load_model(str(url_model_path))

            X_test = df_test[features]
            probs_xgb, ms_xgb = measure_latency_ms(lambda x: xgb.predict_proba(x)[:, 1], X_test)
            eval_and_record("AI(XGBoost_V2_A_All)", probs_xgb, threshold, ms_xgb)
        except Exception as exc:
            print(f"[Info] Skipping XGBoost V2 model evaluation: {exc}")

    # 2-C. Optional: Lightweight ML baseline (LogisticRegression when v2_train.csv is provided)
    if url_train_path and url_train_path.exists():
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler

        df_train = pd.read_csv(url_train_path)
        feat_cols = [c for c in df_train.columns if c not in ("label", "source")]
        lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
        lr.fit(df_train[feat_cols], df_train["label"])
        probs_lr, ms_lr = measure_latency_ms(lambda x: lr.predict_proba(x)[:, 1], df_test[feat_cols])
        eval_and_record("ML(StandardScaler+LR)", probs_lr, 0.50, ms_lr)

    return rows


# 3. Voice Benchmark
def run_voice_benchmark(
    voice_phishing_path: Path,
    voice_normal_path: Optional[Path],
) -> List[Dict[str, object]]:
    print("\n" + "=" * 72)
    print(f"[3/3] Voice Benchmark ({voice_phishing_path.name} + early detection)")
    print("=" * 72)

    df_phish = pd.read_csv(voice_phishing_path)
    phish_texts = df_phish["text"].fillna("").astype(str).tolist()
    det = VoiceRuleDetector(threshold=0.50)

    rows: List[Dict[str, object]] = []

    # Compute overall binary classification metrics when normal call data is provided
    if voice_normal_path and voice_normal_path.exists():
        df_norm = pd.read_csv(voice_normal_path)
        norm_texts = df_norm["text"].fillna("").astype(str).tolist()
        all_texts = phish_texts + norm_texts
        y_all = np.array([1] * len(phish_texts) + [0] * len(norm_texts))

        probs, ms = measure_latency_ms(lambda x: det.predict_proba(x)[:, 1], all_texts)
        preds = (probs >= det.threshold).astype(int)
        metrics = compute_binary_metrics(y_all, preds, probs)
        rows.append(
            {
                "modality": "VOICE",
                "dataset": "phishing_plus_normal",
                "model": "RuleBased(VoiceRuleDetector)",
                "ms_per_item": ms,
                **metrics,
            }
        )
        print(f"\n--- Voice RuleBased (Phishing + Normal) | {ms:.4f} ms/item ---")
        print(classification_report(y_all, preds, target_names=["Normal", "Voice Phishing"], digits=3))
        print(f"False Positive Rate (FPR): {metrics['fpr']:.3f}")
    else:
        print(
            "[Info] --voice-normal not specified: Evaluating detection rate (Recall) "
            "and early detection rate on 101 FSS voice phishing cases."
        )

    # Measure early detection rate (Recall) across full transcript, first 50%, and first 25%
    for ratio, tag in [(1.0, "full_100pct"), (0.5, "early_50pct"), (0.25, "early_25pct")]:
        sliced = [t[: max(1, int(len(t) * ratio))] for t in phish_texts]
        probs, ms = measure_latency_ms(lambda x: det.predict_proba(x)[:, 1], sliced)
        preds = (probs >= det.threshold).astype(int)
        y_only = np.ones(len(sliced), dtype=int)
        metrics = compute_binary_metrics(y_only, preds, probs)
        rows.append(
            {
                "modality": "VOICE",
                "dataset": f"fss_qwen_101_{tag}",
                "model": "RuleBased(VoiceRuleDetector)",
                "ms_per_item": ms,
                **metrics,
            }
        )
        print(
            f"  └ [{tag:11s}] Recall={metrics['recall']:.3f} "
            f"({metrics['tp']}/{metrics['n']} cases), latency={ms:.4f} ms/item"
        )

    # Summarize hit counts per rule (for presentation/error analysis)
    rule_hits: Dict[str, int] = {}
    missed_ids: List[str] = []
    for call_id, text in zip(df_phish["id"], phish_texts):
        info = det.explain(text)
        for r in info["matched_rules"]:
            rule_hits[r] = rule_hits.get(r, 0) + 1
        if info["pred"] == 0:
            missed_ids.append(str(call_id))

    print("\n=== Voice Rule Hit Counts (out of 101 total cases) ===")
    for name, cnt in sorted(rule_hits.items(), key=lambda kv: -kv[1]):
        print(f"  - {name}: {cnt} cases ({cnt / len(phish_texts) * 100:.1f}%)")
    print(f"Missed calls: {len(missed_ids)} (example IDs: {missed_ids[:5]})")

    return rows


# CLI entry point
def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Team 3 Integrated AI vs. Rule-Based Benchmark Runner")
    p.add_argument(
        "--hard-test",
        type=Path,
        default=ROOT_DIR / "llm" / "sms" / "data" / "hard_test.csv",
        help="Default: llm/sms/data/hard_test.csv",
    )
    p.add_argument(
        "--sms-baseline",
        type=Path,
        default=ROOT_DIR / "llm" / "sms" / "model" / "sms_baseline.pkl",
        help="Default: llm/sms/model/sms_baseline.pkl",
    )
    p.add_argument(
        "--with-hf-sms",
        action="store_true",
        help="Include TF-IDF+LR retraining comparison using HuggingFace Korean_message",
    )
    p.add_argument(
        "--url-test",
        type=Path,
        default=None,
        help="Path to v2_test.csv (auto-searches data/ and root if omitted)",
    )
    p.add_argument(
        "--url-train",
        type=Path,
        default=None,
        help="Optional: Path to v2_train.csv for lightweight LR comparison",
    )
    p.add_argument(
        "--url-model",
        type=Path,
        default=ROOT_DIR / "backend" / "services" / "url" / "models" / "v2" / "V2_A_All.json",
    )
    p.add_argument(
        "--url-config",
        type=Path,
        default=ROOT_DIR / "backend" / "services" / "url" / "models" / "v2" / "V2_A_All_config.json",
    )
    p.add_argument(
        "--voice-phishing",
        type=Path,
        default=None,
        help="Path to qwen_transcripts.csv (auto-searches data/ and root if omitted)",
    )
    p.add_argument(
        "--voice-normal",
        type=Path,
        default=None,
        help="Optional: Normal call STT CSV (requires 'text' column)",
    )
    p.add_argument("--out-dir", type=Path, default=ROOT_DIR / "benchmark" / "results")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    all_rows: List[Dict[str, object]] = []

    hard_test_path = resolve_candidate_path(
        args.hard_test,
        [ROOT_DIR / "llm" / "sms" / "data" / "hard_test.csv", ROOT_DIR / "hard_test.csv"],
    )
    url_test_path = resolve_candidate_path(
        args.url_test,
        [
            ROOT_DIR / "data" / "url" / "v2_test.csv",
            ROOT_DIR / "backend" / "services" / "url" / "data" / "v2_test.csv",
            ROOT_DIR / "v2_test.csv",
        ],
    )
    url_train_path = resolve_candidate_path(
        args.url_train,
        [
            ROOT_DIR / "data" / "url" / "v2_train.csv",
            ROOT_DIR / "backend" / "services" / "url" / "data" / "v2_train.csv",
            ROOT_DIR / "v2_train.csv",
        ],
    )
    voice_phishing_path = resolve_candidate_path(
        args.voice_phishing,
        [
            ROOT_DIR / "data" / "voice_phishing" / "fss" / "qwen" / "qwen_transcripts.csv",
            ROOT_DIR / "data" / "qwen" / "qwen_transcripts.csv",
            ROOT_DIR / "data" / "qwen_transcripts.csv",
            ROOT_DIR / "qwen_transcripts.csv",
        ],
    )

    if hard_test_path and hard_test_path.exists():
        all_rows.extend(run_sms_benchmark(hard_test_path, args.sms_baseline, args.with_hf_sms, args.out_dir))
    else:
        print(f"[Skipped] SMS file not found: {hard_test_path}")

    if url_test_path and url_test_path.exists():
        all_rows.extend(
            run_url_benchmark(url_test_path, args.url_model, args.url_config, url_train_path)
        )
    else:
        print("[Skipped] URL file not found: data/url/v2_test.csv or v2_test.csv")

    if voice_phishing_path and voice_phishing_path.exists():
        all_rows.extend(run_voice_benchmark(voice_phishing_path, args.voice_normal))
    else:
        print(
            "[Skipped] Voice file not found: "
            "data/voice_phishing/fss/qwen/qwen_transcripts.csv or qwen_transcripts.csv"
        )

    if all_rows:
        summary_df = pd.DataFrame(all_rows)
        summary_df.to_csv(args.out_dir / "benchmark_summary.csv", index=False, encoding="utf-8-sig")
        with open(args.out_dir / "benchmark_summary.json", "w", encoding="utf-8") as f:
            json.dump(all_rows, f, ensure_ascii=False, indent=2)

        print("\n" + "=" * 72)
        print(f"Saved successfully: {args.out_dir / 'benchmark_summary.csv'}")
        print("=" * 72)
        cols = ["modality", "dataset", "model", "recall", "precision", "f1", "fpr", "roc_auc", "ms_per_item"]
        print(summary_df[cols].to_string(index=False))


if __name__ == "__main__":
    main()