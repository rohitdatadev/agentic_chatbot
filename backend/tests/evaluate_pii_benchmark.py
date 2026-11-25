import os
import sys
import json
import argparse
from pathlib import Path
from collections import defaultdict
from typing import Dict, Set, List, Any, Tuple

# Enable offline mode for Hugging Face Hub
os.environ["HF_HUB_OFFLINE"] = "1"

# Ensure backend directory is in sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services import pii_service

# Target entities specified by user
TARGET_ENTITIES: Set[str] = {
    "customer_id", "first_name", "US_DRIVER_LICENSE", "fax_number", 
    "medical_record_number", "TAXNUM", "EMAIL_ADDRESS", "certificate_license_number",
    "api_key", "IP_ADDRESS", "employer", "TELEPHONENUM", "PERSON", "bank_routing_number", "employment_status", 
    "CREDIT_CARD", "account_number", "email", "pin", "credit_card_number", 
    "EMAIL", "biometric_identifier", "license_plate", "url", "credit_debit_card", 
    "IMEI", "name", "PHONE_NUMBER", "health_plan_beneficiary_number", "ipv6", 
    "IDCARDNUM", "US_LICENSE_PLATE", "swift_bic", "CREDITCARDNUMBER", 
    "tax_id", "cvv", "DRIVERLICENSENUM"
}

def normalize_label(label: str) -> str:
    """Normalizes labels for case-insensitive matching."""
    return label.strip().lower().replace("_", "").replace(" ", "")

TARGET_LABELS_NORM = {normalize_label(t): t for t in TARGET_ENTITIES}

LABEL_EXPANSIONS: Dict[str, str] = {
    "telephonenum": "telephone number",
    "idcardnum": "id card number",
    "driverlicensenum": "driver license number",
    "creditcardnumber": "credit card number",
    "taxnum": "tax number",
    "swift_bic": "swift bic code",
    "imei": "device imei number"
}

def get_gliner_search_labels() -> Tuple[List[str], Dict[str, str]]:
    """Generates natural language labels for GLiNER and a mapping back to target entities."""
    search_labels = []
    clean_to_target = {}
    for raw in TARGET_ENTITIES:
        clean = raw.lower().replace("_", " ")
        for abbr, full in LABEL_EXPANSIONS.items():
            if clean == abbr.replace("_", " "):
                clean = full
        clean_to_target[clean] = raw
        if clean not in search_labels:
            search_labels.append(clean)
    return search_labels, clean_to_target

def evaluate_benchmark(
    dataset_path: str = "data/test_sentences.jsonl",
    sample_limit: int = 1500,
    stride: int = 10,
    sort_by: str = "recall",
    engine: str = "gliner",
    threshold: float = 0.35,
    model_name: str = "knowledgator/gliner-pii-base-v1.0",
    full_dataset: bool = False
) -> Dict[str, Any]:
    """
    Evaluates PII masking engines (Presidio, GLiNER, or Ensemble) against the benchmark dataset
    strictly for the specified target entities.
    """
    data_file = Path(BACKEND_DIR) / dataset_path
    if not data_file.exists():
        raise FileNotFoundError(f"Dataset file not found at {data_file}")

    gliner_model = None
    search_labels = []
    clean_to_target = {}
    is_gliner2 = "gliner2" in model_name.lower() or "fastino/" in model_name.lower()

    if engine in ("gliner", "ensemble"):
        print(f"Loading GLiNER model ('{model_name}')...")
        if is_gliner2:
            from gliner2 import GLiNER2
            gliner_model = GLiNER2.from_pretrained(model_name)
        else:
            from gliner import GLiNER
            gliner_model = GLiNER.from_pretrained(model_name)
        search_labels, clean_to_target = get_gliner_search_labels()
        print(f"Loaded GLiNER with {len(search_labels)} query labels.\n")

    stats = defaultdict(lambda: {"gt": 0, "tp": 0, "fp": 0, "fn": 0, "sample_hits": [], "sample_misses": []})
    false_positives_list: List[Dict[str, Any]] = []
    languages_seen: Dict[str, int] = defaultdict(int)

    total_evaluated_sentences = 0
    total_target_spans = 0
    total_tp = 0
    total_fp = 0
    total_fn = 0

    print(f"Loading dataset from: {data_file}")
    if full_dataset:
        total_target_matches = 37415
        step = max(1.0, total_target_matches / sample_limit)
        next_target = 0.0
        match_counter = 0
        print(f"Evaluating target entities (engine={engine.upper()}, FULL DATASET UNIFORM SAMPLING across all 150,022 lines, max_samples={sample_limit}, threshold={threshold}, sort_by={sort_by})...\n")
    else:
        print(f"Evaluating target entities (engine={engine.upper()}, stride={stride}, max_samples={sample_limit}, threshold={threshold}, sort_by={sort_by})...\n")

    with open(data_file, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if not full_dataset and idx % stride != 0:
                continue

            item = json.loads(line)
            raw_entities = item.get("entities", [])
            
            # Filter strictly to target entities requested by user
            matching_gts = []
            for e in raw_entities:
                norm = normalize_label(e["label"])
                if norm in TARGET_LABELS_NORM:
                    matching_gts.append(e)

            if not matching_gts:
                continue

            if full_dataset:
                if match_counter < int(next_target):
                    match_counter += 1
                    continue
                next_target += step
                match_counter += 1

            total_evaluated_sentences += 1
            lang_tag = item.get("language") or item.get("lang") or "en"
            languages_seen[lang_tag] += 1

            # Progress update every 250 sentences for large evaluations
            if total_evaluated_sentences % 250 == 0 and total_evaluated_sentences > 0:
                pct = (total_evaluated_sentences / sample_limit) * 100
                print(f"  Processed {total_evaluated_sentences}/{sample_limit} sentences ({pct:.1f}%)...")

            text = item["text"]

            # Run chosen engine(s)
            p_clean_results = []
            if engine in ("presidio", "ensemble"):
                p_raw = pii_service._analyzer.analyze(text=text, language="en")
                p_clean_results = pii_service._filter_and_deduplicate_results(p_raw)

            g_results = []
            if engine in ("gliner", "ensemble") and gliner_model is not None:
                if is_gliner2:
                    raw_extracted = gliner_model.extract_entities(
                        text, search_labels, threshold=threshold, include_spans=True, include_confidence=True
                    )
                    for lbl, items in raw_extracted.get("entities", {}).items():
                        for it in items:
                            g_results.append({
                                "label": clean_to_target.get(lbl, lbl),
                                "start": it["start"],
                                "end": it["end"],
                                "score": it.get("confidence", 1.0),
                                "source": "gliner"
                            })
                else:
                    raw_g = gliner_model.predict_entities(text, search_labels, threshold=threshold)
                    for r in raw_g:
                        g_results.append({
                            "label": clean_to_target.get(r["label"], r["label"]),
                            "start": r["start"],
                            "end": r["end"],
                            "score": r["score"],
                            "source": "gliner"
                        })

            # Assemble active predictions
            all_active_preds = []
            if engine == "presidio":
                for r in p_clean_results:
                    all_active_preds.append({"start": r.start, "end": r.end, "label": r.entity_type, "score": r.score, "source": "presidio"})
            elif engine == "gliner":
                all_active_preds = g_results
            elif engine == "ensemble":
                for r in p_clean_results:
                    all_active_preds.append({"start": r.start, "end": r.end, "label": r.entity_type, "score": r.score, "source": "presidio"})
                all_active_preds.extend(g_results)

            # Deduplicate overlapping predictions (keep higher score)
            all_active_preds.sort(key=lambda x: (x["start"], -x["score"]))
            deduped_preds = []
            last_end = -1
            for p in all_active_preds:
                if p["start"] >= last_end:
                    deduped_preds.append(p)
                    last_end = p["end"]
                else:
                    if deduped_preds and p["score"] > deduped_preds[-1]["score"]:
                        deduped_preds[-1] = p
                        last_end = p["end"]

            # 1. Match Ground Truths (Compute TP and FN)
            matched_pred_indices = set()
            for gt in matching_gts:
                label = gt["label"]
                gt_start, gt_end = gt["start"], gt["end"]
                gt_text = text[gt_start:gt_end]
                
                stats[label]["gt"] += 1
                total_target_spans += 1

                matching_hit = None
                for p_idx, p in enumerate(deduped_preds):
                    if p["start"] < gt_end and p["end"] > gt_start:
                        matching_hit = p
                        matched_pred_indices.add(p_idx)
                        break

                if matching_hit:
                    stats[label]["tp"] += 1
                    total_tp += 1
                    if len(stats[label]["sample_hits"]) < 2:
                        stats[label]["sample_hits"].append({
                            "text": gt_text,
                            "detected_as": matching_hit["label"],
                            "score": round(matching_hit["score"], 2)
                        })
                else:
                    stats[label]["fn"] += 1
                    total_fn += 1
                    if len(stats[label]["sample_misses"]) < 2:
                        stats[label]["sample_misses"].append(gt_text)

            # 2. Check False Positives (predictions on normal text with NO ground truth entity)
            for p_idx, p in enumerate(deduped_preds):
                if p_idx not in matched_pred_indices:
                    # Does it overlap ANY ground truth entity in the dataset? (e.g. non-target labels like location/date)
                    overlaps_any = any(p["start"] < e["end"] and p["end"] > e["start"] for e in raw_entities)
                    if not overlaps_any:
                        # Genuine False Positive on innocent text!
                        p_label = p["label"]
                        stats[p_label]["fp"] += 1
                        total_fp += 1
                        
                        s_ctx = max(0, p["start"] - 25)
                        e_ctx = min(len(text), p["end"] + 25)
                        false_positives_list.append({
                            "fp_text": text[p["start"]:p["end"]],
                            "label": p_label,
                            "score": round(p["score"], 2),
                            "context": text[s_ctx:e_ctx].replace("\n", " "),
                            "engine": p["source"]
                        })

            if total_evaluated_sentences >= sample_limit:
                break

    # Determine sorting order
    if sort_by == "name":
        sorted_items = sorted(stats.items(), key=lambda x: x[0].lower())
    elif sort_by == "count":
        sorted_items = sorted(stats.items(), key=lambda x: (-x[1]["gt"], x[0]))
    elif sort_by == "precision":
        def _prec_key(x):
            p = (x[1]["tp"] / (x[1]["tp"] + x[1]["fp"]) * 100) if (x[1]["tp"] + x[1]["fp"]) > 0 else 0.0
            return (-p, -x[1]["gt"], x[0])
        sorted_items = sorted(stats.items(), key=_prec_key)
    else:  # "recall" (default: highest recall to lowest)
        def _recall_key(x):
            rec = (x[1]["tp"] / x[1]["gt"] * 100) if x[1]["gt"] > 0 else 0.0
            return (-rec, -x[1]["gt"], x[0])
        sorted_items = sorted(stats.items(), key=_recall_key)

    # Print Report Table
    print("=" * 105)
    print(f"PII BENCHMARK EVALUATION: ENGINE = {engine.upper()} (Threshold = {threshold})")
    print("=" * 105)
    print(f"{'Target Entity Label':<28} | {'GT':<5} | {'TP':<5} | {'FP':<5} | {'FN':<5} | {'Precision':<10} | {'Recall':<10} | {'F1-Score':<10}")
    print("-" * 105)

    for label, d in sorted_items:
        gt_cnt = d["gt"]
        tp_cnt = d["tp"]
        fp_cnt = d["fp"]
        fn_cnt = d["fn"]
        
        prec = (tp_cnt / (tp_cnt + fp_cnt) * 100) if (tp_cnt + fp_cnt) > 0 else 0.0
        rec = (tp_cnt / gt_cnt * 100) if gt_cnt > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        
        print(f"{label:<28} | {gt_cnt:<5} | {tp_cnt:<5} | {fp_cnt:<5} | {fn_cnt:<5} | {prec:>8.1f} % | {rec:>8.1f} % | {f1:>8.1f} %")

    print("=" * 105)
    overall_prec = (total_tp / (total_tp + total_fp) * 100) if (total_tp + total_fp) > 0 else 0.0
    overall_rec = (total_tp / total_target_spans * 100) if total_target_spans > 0 else 0.0
    overall_f1 = (2 * overall_prec * overall_rec / (overall_prec + overall_rec)) if (overall_prec + overall_rec) > 0 else 0.0
    
    print(f"{'TOTAL / OVERALL':<28} | {total_target_spans:<5} | {total_tp:<5} | {total_fp:<5} | {total_fn:<5} | {overall_prec:>8.1f} % | {overall_rec:>8.1f} % | {overall_f1:>8.1f} %")
    print(f"Total Sentences Tested: {total_evaluated_sentences}")
    if languages_seen:
        en_count = languages_seen.get("en", 0)
        other_langs = {k: v for k, v in languages_seen.items() if k != "en"}
        other_count = sum(other_langs.values())
        if other_count > 0:
            print(f"Languages Represented: English: {en_count} sentences ({en_count*100/total_evaluated_sentences:.1f}%), Multilingual: {other_count} sentences across {len(other_langs)} languages")
        else:
            print(f"Languages Represented: 100% English ({en_count} sentences)")
    print("=" * 105)

    # Print Sample False Positives (Innocent text wrongly flagged)
    if false_positives_list:
        print(f"\n⚠️  FALSE POSITIVES AUDIT (Innocent Text Incorrectly Flagged as PII):")
        print(f"Total False Positives Detected: {total_fp}")
        print("-" * 105)
        print(f"{'Falsely Flagged Text':<25} | {'Predicted Label':<20} | {'Score':<6} | {'Engine':<10} | Context Snippet")
        print("-" * 105)
        for fp in false_positives_list[:15]:
            print(f"{fp['fp_text']:<25} | {fp['label']:<20} | {fp['score']:<6.2f} | {fp['engine']:<10} | ...{fp['context']}...")
        print("-" * 105)
    return {
        "engine": engine,
        "total_evaluated_sentences": total_evaluated_sentences,
        "total_target_spans": total_target_spans,
        "total_tp": total_tp,
        "total_fp": total_fp,
        "total_fn": total_fn,
        "overall_precision": overall_prec,
        "overall_recall": overall_rec,
        "overall_f1": overall_f1,
        "entity_breakdown": dict(stats),
        "false_positives": false_positives_list
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate PII Masking on User Target Entities")
    parser.add_argument("--engine", type=str, default="gliner", choices=["gliner", "presidio", "ensemble"], help="Engine to evaluate: gliner (default), presidio, or ensemble")
    parser.add_argument("--model", type=str, default="fastino/gliner2-privacy-filter-PII-multi", help="HuggingFace model ID")
    parser.add_argument("--samples", type=int, default=500, help="Max target sentences to test")
    parser.add_argument("--stride", type=int, default=50, help="Stride to sample evenly across dataset")
    parser.add_argument("--threshold", type=float, default=0.35, help="Detection confidence threshold")
    parser.add_argument("--sort-by", type=str, default="recall", choices=["recall", "precision", "count", "name"], help="Sort table by: recall, precision, count, or name")
    parser.add_argument("--full-dataset", action="store_true", help="Sample evenly across the 100% full dataset from start to end (covers English top + Multilingual bottom)")
    args = parser.parse_args()

    evaluate_benchmark(
        sample_limit=args.samples,
        stride=args.stride,
        sort_by=args.sort_by,
        engine=args.engine,
        threshold=args.threshold,
        model_name=args.model,
        full_dataset=args.full_dataset
    )



