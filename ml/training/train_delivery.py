"""Train, compare, threshold-tune, SHAP-explain, and track Delivery Delay models."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import mlflow
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from xgboost import XGBClassifier

from ml.configs.ml_config import (
    DELIVERY_ARTIFACTS_DIR,
    DELIVERY_DATASET_PATH,
    DELIVERY_EXPERIMENT_NAME,
    ML_REPORTS_DIR,
    MLFLOW_TRACKING_URI,
    RANDOM_SEED,
)
from ml.evaluation.delivery_metrics import (
    analyze_thresholds,
    assign_risk_bucket,
    compute_classification_metrics,
)
from ml.preprocessing.delivery_prep import (
    ALL_MODEL_FEATURES,
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    build_delivery_preprocessor,
    chronological_delivery_split,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("supplychainiq.ml.delivery")


def _compute_shap_artifacts(
    model_name: str,
    model: Any,
    feature_names: list[str],
    X_test_tx: np.ndarray,
    test_order_ids: pd.Series,
    y_test: pd.Series,
    y_prob: np.ndarray,
    threshold: float,
    rng_seed: int = RANDOM_SEED,
) -> tuple[list[dict], list[dict]]:
    """Generate global feature importance and sample individual SHAP explanations."""
    rng = np.random.default_rng(rng_seed)
    n_sample = min(1000, len(X_test_tx))
    idx = rng.choice(len(X_test_tx), size=n_sample, replace=False)
    X_sample = X_test_tx[idx]

    if model_name == "logistic_regression":
        explainer = shap.LinearExplainer(model, X_sample)
        shap_vals = explainer.shap_values(X_sample)
    elif model_name == "random_forest":
        explainer = shap.TreeExplainer(model)
        sv = explainer.shap_values(X_sample[:300])
        # sklearn RF returns (n, f, 2) or list[array]
        if isinstance(sv, list):
            shap_vals = sv[1]
        elif sv.ndim == 3:
            shap_vals = sv[:, :, 1]
        else:
            shap_vals = sv
        X_sample = X_sample[:300]
        idx = idx[:300]
    else:
        explainer = shap.TreeExplainer(model)
        shap_vals = explainer.shap_values(X_sample)

    mean_abs = np.mean(np.abs(shap_vals), axis=0)
    order = np.argsort(mean_abs)[::-1]
    global_importance = [
        {
            "feature": feature_names[i],
            "mean_abs_shap": round(float(mean_abs[i]), 6),
        }
        for i in order[:25]
    ]

    # Pick 5 illustrative samples: 2 highest-risk TPs, 2 low-risk TNs, 1 borderline
    local_samples: list[dict] = []
    sample_probs = y_prob[idx]
    pick_positions = [
        int(np.argmax(sample_probs)),
        int(np.argsort(sample_probs)[-2]),
        int(np.argmin(np.abs(sample_probs - threshold))),
        int(np.argsort(sample_probs)[0]),
        int(np.argsort(sample_probs)[1]),
    ]
    for pos in dict.fromkeys(pick_positions):
        orig_i = int(idx[pos])
        sv_row = shap_vals[pos]
        top_idx = np.argsort(np.abs(sv_row))[::-1][:8]
        prob = float(y_prob[orig_i])
        local_samples.append(
            {
                "order_id": str(test_order_ids.iloc[orig_i]),
                "actual_is_delayed": int(y_test.iloc[orig_i]),
                "predicted_probability": round(prob, 4),
                "risk_level": assign_risk_bucket(prob, medium_threshold=threshold),
                "top_factors": [
                    {
                        "feature": feature_names[j],
                        "shap_value": round(float(sv_row[j]), 5),
                        "direction": "increases_delay_risk" if sv_row[j] > 0 else "reduces_delay_risk",
                    }
                    for j in top_idx
                ],
            }
        )
    return global_importance, local_samples


def train_and_evaluate_delivery(
    dataset_path: Path = DELIVERY_DATASET_PATH,
    artifacts_dir: Path = DELIVERY_ARTIFACTS_DIR,
    reports_dir: Path = ML_REPORTS_DIR,
    use_mlflow: bool = True,
) -> dict:
    """Execute complete training, validation, threshold tuning, SHAP, and MLflow logging."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(dataset_path)
    split = chronological_delivery_split(df)
    pos_count = int(split.y_train.sum())
    neg_count = int(len(split.y_train) - pos_count)
    scale_pos_weight = neg_count / max(pos_count, 1)

    logger.info(
        "Delivery split: train=%d (%.2f%% pos), val=%d (%.2f%% pos), test=%d (%.2f%% pos)",
        len(split.y_train),
        split.y_train.mean() * 100,
        len(split.y_val),
        split.y_val.mean() * 100,
        len(split.y_test),
        split.y_test.mean() * 100,
    )

    if use_mlflow:
        mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
        mlflow.set_experiment(DELIVERY_EXPERIMENT_NAME)

    trained_at = datetime.now(UTC).isoformat()

    model_specs: list[tuple[str, bool, Any, dict[str, Any]]] = [
        (
            "logistic_regression",
            True,
            LogisticRegression(
                class_weight="balanced",
                max_iter=1000,
                C=0.5,
                random_state=RANDOM_SEED,
            ),
            {"class_weight": "balanced", "C": 0.5, "max_iter": 1000},
        ),
        (
            "random_forest",
            False,
            RandomForestClassifier(
                n_estimators=250,
                max_depth=16,
                min_samples_leaf=5,
                class_weight="balanced_subsample",
                n_jobs=-1,
                random_state=RANDOM_SEED,
            ),
            {
                "n_estimators": 250,
                "max_depth": 16,
                "min_samples_leaf": 5,
                "class_weight": "balanced_subsample",
            },
        ),
        (
            "xgboost",
            False,
            XGBClassifier(
                n_estimators=400,
                max_depth=5,
                learning_rate=0.05,
                subsample=0.8,
                colsample_bytree=0.8,
                min_child_weight=5,
                scale_pos_weight=round(scale_pos_weight, 4),
                eval_metric="aucpr",
                early_stopping_rounds=30,
                tree_method="hist",
                n_jobs=4,
                random_state=RANDOM_SEED,
            ),
            {
                "n_estimators": 400,
                "max_depth": 5,
                "learning_rate": 0.05,
                "subsample": 0.8,
                "colsample_bytree": 0.8,
                "scale_pos_weight": round(scale_pos_weight, 4),
            },
        ),
    ]

    comparison: list[dict] = []
    fitted_cache: dict[str, dict[str, Any]] = {}

    for name, scale_num, model, params in model_specs:
        logger.info("Training delivery model: %s", name)
        preprocessor = build_delivery_preprocessor(scale_numeric=scale_num)
        X_train_tx = preprocessor.fit_transform(split.X_train)
        X_val_tx = preprocessor.transform(split.X_val)
        X_test_tx = preprocessor.transform(split.X_test)
        feature_names = list(preprocessor.get_feature_names_out())

        if name == "xgboost":
            model.fit(
                X_train_tx,
                split.y_train.to_numpy(),
                eval_set=[(X_val_tx, split.y_val.to_numpy())],
                verbose=False,
            )
            params["best_iteration"] = int(model.best_iteration)
        else:
            model.fit(X_train_tx, split.y_train.to_numpy())

        val_prob = model.predict_proba(X_val_tx)[:, 1]
        test_prob = model.predict_proba(X_test_tx)[:, 1]

        val_metrics_default = compute_classification_metrics(split.y_val.to_numpy(), val_prob, 0.5)
        test_metrics_default = compute_classification_metrics(split.y_test.to_numpy(), test_prob, 0.5)
        threshold_curve, best_val_th = analyze_thresholds(split.y_val.to_numpy(), val_prob)
        test_metrics_tuned = compute_classification_metrics(
            split.y_test.to_numpy(), test_prob, threshold=best_val_th["threshold"]
        )

        record = {
            "model_name": name,
            "params": params,
            "n_encoded_features": len(feature_names),
            "val_metrics_050": val_metrics_default,
            "val_best_threshold": best_val_th,
            "test_metrics_050": test_metrics_default,
            "test_metrics_tuned": test_metrics_tuned,
            "threshold_curve": threshold_curve,
        }
        comparison.append(record)
        fitted_cache[name] = {
            "model": model,
            "preprocessor": preprocessor,
            "feature_names": feature_names,
            "X_test_tx": X_test_tx,
            "test_prob": test_prob,
            "record": record,
        }

        if use_mlflow:
            with mlflow.start_run(run_name=f"delivery_{name}"):
                mlflow.log_params({"model_name": name, "dataset": dataset_path.name, **params})
                mlflow.log_metrics(
                    {
                        "val_pr_auc": val_metrics_default["pr_auc"],
                        "val_roc_auc": val_metrics_default["roc_auc"],
                        "val_best_f1": best_val_th["f1"],
                        "val_best_threshold": best_val_th["threshold"],
                        "test_pr_auc": test_metrics_default["pr_auc"],
                        "test_roc_auc": test_metrics_default["roc_auc"],
                        "test_tuned_f1": test_metrics_tuned["f1"],
                        "test_tuned_precision": test_metrics_tuned["precision"],
                        "test_tuned_recall": test_metrics_tuned["recall"],
                    }
                )
        logger.info(
            "  %s -> val PR-AUC=%.4f | test PR-AUC=%.4f | test ROC-AUC=%.4f | tuned(t=%.2f) P=%.4f R=%.4f F1=%.4f",
            name,
            val_metrics_default["pr_auc"],
            test_metrics_default["pr_auc"],
            test_metrics_default["roc_auc"],
            best_val_th["threshold"],
            test_metrics_tuned["precision"],
            test_metrics_tuned["recall"],
            test_metrics_tuned["f1"],
        )

    # Select champion strictly using validation PR-AUC (never test leakage!)
    champion_rec = max(comparison, key=lambda r: r["val_metrics_050"]["pr_auc"])
    champion_name = champion_rec["model_name"]
    champion_bundle = fitted_cache[champion_name]
    selected_threshold = float(champion_rec["val_best_threshold"]["threshold"])
    high_risk_threshold = round(min(0.85, max(selected_threshold + 0.20, 0.65)), 2)

    logger.info("Champion delivery model: %s (val PR-AUC=%.4f, threshold=%.2f)", champion_name, champion_rec["val_metrics_050"]["pr_auc"], selected_threshold)

    shap_global, shap_samples = _compute_shap_artifacts(
        model_name=champion_name,
        model=champion_bundle["model"],
        feature_names=champion_bundle["feature_names"],
        X_test_tx=champion_bundle["X_test_tx"],
        test_order_ids=split.test_order_ids,
        y_test=split.y_test,
        y_prob=champion_bundle["test_prob"],
        threshold=selected_threshold,
    )

    # Persist artifacts
    joblib.dump(champion_bundle["model"], artifacts_dir / "model.joblib")
    joblib.dump(champion_bundle["preprocessor"], artifacts_dir / "preprocessor.joblib")

    feature_schema = {
        "raw_input_features": ALL_MODEL_FEATURES,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "encoded_feature_names": champion_bundle["feature_names"],
        "excluded_post_delivery_note": "Actual delivery timestamps, carrier dates, delivery_days, delay_days, review scores, and purchase_year are strictly excluded.",
    }
    metadata = {
        "model_name": champion_name,
        "task_type": "binary_classification",
        "target": "is_delayed",
        "dataset_path": str(dataset_path.name),
        "dataset_rows": int(len(df)),
        "trained_at": trained_at,
        "selected_threshold": selected_threshold,
        "risk_thresholds": {
            "low": f"< {selected_threshold:.2f}",
            "medium": f"{selected_threshold:.2f} to < {high_risk_threshold:.2f}",
            "high": f">= {high_risk_threshold:.2f}",
            "medium_cutoff": selected_threshold,
            "high_cutoff": high_risk_threshold,
        },
        "splits": {
            "train_rows": int(len(split.y_train)),
            "train_range": [str(split.train_ts.min()), str(split.train_ts.max())],
            "train_positive_rate": round(float(split.y_train.mean()), 4),
            "val_rows": int(len(split.y_val)),
            "val_range": [str(split.val_ts.min()), str(split.val_ts.max())],
            "val_positive_rate": round(float(split.y_val.mean()), 4),
            "test_rows": int(len(split.y_test)),
            "test_range": [str(split.test_ts.min()), str(split.test_ts.max())],
            "test_positive_rate": round(float(split.y_test.mean()), 4),
        },
        "params": champion_rec["params"],
    }
    metrics_payload = {
        "champion_model": champion_name,
        "selected_threshold": selected_threshold,
        "models": comparison,
    }

    (artifacts_dir / "feature_schema.json").write_text(json.dumps(feature_schema, indent=2), encoding="utf-8")
    (artifacts_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (artifacts_dir / "metrics.json").write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")
    (artifacts_dir / "shap_global.json").write_text(json.dumps(shap_global, indent=2), encoding="utf-8")
    (artifacts_dir / "shap_samples.json").write_text(json.dumps(shap_samples, indent=2), encoding="utf-8")

    # Copy concise report payload to ml/reports/
    (reports_dir / "delivery_summary.json").write_text(
        json.dumps(
            {
                "metadata": metadata,
                "metrics": metrics_payload,
                "shap_global_top15": shap_global[:15],
                "shap_samples": shap_samples,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    if use_mlflow:
        with mlflow.start_run(run_name=f"delivery_champion_{champion_name}"):
            mlflow.log_params({"champion": champion_name, "selected_threshold": selected_threshold})
            mlflow.log_metrics(
                {
                    "champion_val_pr_auc": champion_rec["val_metrics_050"]["pr_auc"],
                    "champion_test_pr_auc": champion_rec["test_metrics_050"]["pr_auc"],
                    "champion_test_roc_auc": champion_rec["test_metrics_050"]["roc_auc"],
                    "champion_test_tuned_f1": champion_rec["test_metrics_tuned"]["f1"],
                }
            )
            mlflow.log_artifact(str(artifacts_dir / "metadata.json"))
            mlflow.log_artifact(str(artifacts_dir / "shap_global.json"))
            mlflow.sklearn.log_model(
                sk_model=champion_bundle["model"],
                artifact_path="model",
                registered_model_name="supplychainiq_delivery_delay_classifier",
            )

    return {
        "metadata": metadata,
        "metrics": metrics_payload,
        "shap_global": shap_global,
        "shap_samples": shap_samples,
    }


if __name__ == "__main__":
    train_and_evaluate_delivery()
