"""Train, backtest, compare, and track weekly category Demand Forecasting models."""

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
from lightgbm import LGBMRegressor
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder
from xgboost import XGBRegressor

from ml.configs.ml_config import (
    DEMAND_ARTIFACTS_DIR,
    DEMAND_DATASET_PATH,
    DEMAND_EXPERIMENT_NAME,
    FORECAST_HORIZONS_WEEKS,
    ML_REPORTS_DIR,
    MLFLOW_TRACKING_URI,
    RANDOM_SEED,
)
from ml.evaluation.demand_metrics import compute_category_metrics, compute_forecast_metrics
from ml.preprocessing.demand_prep import (
    DEMAND_CATEGORICAL_FEATURES,
    DEMAND_MODEL_FEATURES,
    DEMAND_NUMERIC_FEATURES,
    TARGET_COL,
    build_rolling_origin_cutoffs,
    load_complete_demand_panel,
    recompute_lag_features_from_history,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("supplychainiq.ml.demand")


def _build_demand_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("num", Pipeline([("imputer", SimpleImputer(strategy="constant", fill_value=0.0))]), DEMAND_NUMERIC_FEATURES),
            (
                "cat",
                OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1),
                DEMAND_CATEGORICAL_FEATURES,
            ),
        ],
        remainder="drop",
    )


def _make_ml_model(name: str) -> tuple[Any, dict[str, Any]]:
    if name == "random_forest":
        params = {"n_estimators": 250, "max_depth": 14, "min_samples_leaf": 3}
        return RandomForestRegressor(n_jobs=-1, random_state=RANDOM_SEED, **params), params
    if name == "xgboost":
        params = {
            "n_estimators": 350,
            "max_depth": 5,
            "learning_rate": 0.05,
            "subsample": 0.85,
            "colsample_bytree": 0.85,
            "reg_alpha": 0.5,
            "reg_lambda": 2.0,
        }
        return XGBRegressor(tree_method="hist", n_jobs=4, random_state=RANDOM_SEED, **params), params
    if name == "lightgbm":
        params = {
            "n_estimators": 350,
            "max_depth": 6,
            "num_leaves": 31,
            "learning_rate": 0.05,
            "subsample": 0.85,
            "colsample_bytree": 0.85,
            "min_child_samples": 15,
            "verbose": -1,
        }
        return LGBMRegressor(n_jobs=4, random_state=RANDOM_SEED, **params), params
    raise ValueError(f"Unknown model name: {name}")


def _recursive_forecast_ml(
    model: Any,
    preprocessor: ColumnTransformer,
    history_df: pd.DataFrame,
    horizon_weeks: int,
) -> pd.DataFrame:
    """Recursively forecast `horizon_weeks` ahead for every category without future leakage."""
    work = history_df[["category_name_en", "week_dt", TARGET_COL]].copy()
    categories = sorted(work["category_name_en"].unique())
    last_week = work["week_dt"].max()
    preds_rows: list[pd.DataFrame] = []

    for step in range(1, horizon_weeks + 1):
        target_week = last_week + pd.Timedelta(days=7 * step)
        future_stub = pd.DataFrame(
            {
                "category_name_en": categories,
                "week_dt": target_week,
                TARGET_COL: np.nan,
            }
        )
        combined = pd.concat([work, future_stub], ignore_index=True)
        feat_df = recompute_lag_features_from_history(combined)
        step_rows = feat_df.loc[feat_df["week_dt"] == target_week].copy()
        X_step = preprocessor.transform(step_rows[DEMAND_MODEL_FEATURES])
        yhat = np.maximum(0.0, np.asarray(model.predict(X_step), dtype=float))
        step_rows["predicted"] = np.round(yhat, 2)
        step_rows["horizon_step"] = step

        preds_rows.append(step_rows[["category_name_en", "week_dt", "horizon_step", "predicted"]])
        # Feed predicted value back as lag input for subsequent horizon steps.
        append_df = step_rows[["category_name_en", "week_dt"]].copy()
        append_df[TARGET_COL] = yhat
        work = pd.concat([work, append_df], ignore_index=True)

    return pd.concat(preds_rows, ignore_index=True)


def _baseline_forecast(
    name: str,
    history_df: pd.DataFrame,
    horizon_weeks: int,
) -> pd.DataFrame:
    last_week = history_df["week_dt"].max()
    rows: list[dict] = []
    for cat, grp in history_df.sort_values("week_dt").groupby("category_name_en"):
        vals = grp[TARGET_COL].to_numpy(dtype=float)
        for step in range(1, horizon_weeks + 1):
            target_week = last_week + pd.Timedelta(days=7 * step)
            if name == "naive":
                pred = vals[-1] if len(vals) > 0 else 0.0
            elif name == "seasonal_naive_4w":
                # Cycle over the last 4 observed weeks
                idx = -4 + ((step - 1) % 4)
                pred = vals[idx] if len(vals) >= abs(idx) else vals[-1]
            else:
                raise ValueError(f"Unknown baseline: {name}")
            rows.append(
                {
                    "category_name_en": cat,
                    "week_dt": target_week,
                    "horizon_step": step,
                    "predicted": round(max(0.0, float(pred)), 2),
                }
            )
    return pd.DataFrame(rows)


def _compute_residual_intervals(bt_df: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Compute empirical residual quantiles by horizon step for 80% & 95% prediction intervals."""
    out: dict[str, dict[str, float]] = {}
    bt = bt_df.copy()
    bt["residual"] = bt["actual"] - bt["predicted"]
    for step in sorted(bt["horizon_step"].unique()):
        res = bt.loc[bt["horizon_step"] == step, "residual"].to_numpy(dtype=float)
        out[str(int(step))] = {
            "q10": round(float(np.quantile(res, 0.10)), 3),
            "q90": round(float(np.quantile(res, 0.90)), 3),
            "q025": round(float(np.quantile(res, 0.025)), 3),
            "q975": round(float(np.quantile(res, 0.975)), 3),
        }
    overall_res = bt["residual"].to_numpy(dtype=float)
    out["default"] = {
        "q10": round(float(np.quantile(overall_res, 0.10)), 3),
        "q90": round(float(np.quantile(overall_res, 0.90)), 3),
        "q025": round(float(np.quantile(overall_res, 0.025)), 3),
        "q975": round(float(np.quantile(overall_res, 0.975)), 3),
    }
    return out


def apply_prediction_intervals(
    forecasts_df: pd.DataFrame,
    residual_quantiles: dict[str, dict[str, float]],
) -> pd.DataFrame:
    """Apply empirical residual intervals scaled modestly for multi-step horizons beyond backtest."""
    df = forecasts_df.copy()
    default_q = residual_quantiles["default"]
    max_bt_step = max(int(k) for k in residual_quantiles if k.isdigit())

    low80, high80, low95, high95 = [], [], [], []
    for _, row in df.iterrows():
        step = int(row["horizon_step"])
        key = str(step)
        if key in residual_quantiles:
            q = residual_quantiles[key]
            scale = 1.0
        else:
            q = residual_quantiles.get(str(max_bt_step), default_q)
            scale = float(np.sqrt(step / max_bt_step))
        p = float(row["predicted"])
        low80.append(round(max(0.0, p + q["q10"] * scale), 2))
        high80.append(round(max(0.0, p + q["q90"] * scale), 2))
        low95.append(round(max(0.0, p + q["q025"] * scale), 2))
        high95.append(round(max(0.0, p + q["q975"] * scale), 2))

    df["lower_80"] = low80
    df["upper_80"] = high80
    df["lower_95"] = low95
    df["upper_95"] = high95
    return df


def train_and_evaluate_demand(
    dataset_path: Path = DEMAND_DATASET_PATH,
    artifacts_dir: Path = DEMAND_ARTIFACTS_DIR,
    reports_dir: Path = ML_REPORTS_DIR,
    n_folds: int = 3,
    horizon_weeks: int = 4,
    use_mlflow: bool = True,
) -> dict:
    """Backtest baselines + ML regressors chronologically, save champion & multi-horizon forecasts."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    raw_df = pd.read_parquet(dataset_path)
    panel, panel_meta = load_complete_demand_panel(raw_df)
    cutoffs = build_rolling_origin_cutoffs(panel["week_dt"], n_folds=n_folds, horizon_weeks=horizon_weeks)
    logger.info(
        "Demand panel: %d rows (%d cats x %d complete weeks through %s; dropped %d partial rows) | cutoffs=%s",
        panel_meta["retained_rows"],
        panel_meta["categories"],
        panel_meta["weeks"],
        panel_meta["last_complete_week"],
        panel_meta["dropped_partial_rows"],
        [c.strftime("%Y-%m-%d") for c in cutoffs],
    )

    # Identify top-20 active categories strictly from earliest train cutoff to avoid leakage
    first_cutoff = cutoffs[0]
    top20_cats = set(
        panel.loc[panel["week_dt"] <= first_cutoff]
        .groupby("category_name_en")[TARGET_COL]
        .sum()
        .sort_values(ascending=False)
        .head(20)
        .index
    )

    if use_mlflow:
        mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
        mlflow.set_experiment(DEMAND_EXPERIMENT_NAME)

    trained_at = datetime.now(UTC).isoformat()
    candidates = ["naive", "seasonal_naive_4w", "random_forest", "xgboost", "lightgbm"]
    comparison: list[dict] = []
    backtest_predictions: dict[str, pd.DataFrame] = {}

    for name in candidates:
        fold_frames: list[pd.DataFrame] = []
        fold_metrics: list[dict] = []
        params: dict[str, Any] = {"strategy": "baseline"} if name in ("naive", "seasonal_naive_4w") else {}

        for fold_idx, cutoff in enumerate(cutoffs, start=1):
            horizon_end = cutoff + pd.Timedelta(days=7 * horizon_weeks)
            train_hist = panel.loc[panel["week_dt"] <= cutoff].copy()
            actual_future = panel.loc[
                (panel["week_dt"] > cutoff) & (panel["week_dt"] <= horizon_end),
                ["category_name_en", "week_dt", TARGET_COL],
            ].rename(columns={TARGET_COL: "actual"})

            if name in ("naive", "seasonal_naive_4w"):
                preds = _baseline_forecast(name, train_hist, horizon_weeks)
            else:
                # Exclude first week where lag_1w is NaN for clean training
                train_rows = train_hist.loc[train_hist["lag_1w"].notna()].copy()
                prep = _build_demand_preprocessor()
                X_tr = prep.fit_transform(train_rows[DEMAND_MODEL_FEATURES])
                y_tr = train_rows[TARGET_COL].to_numpy(dtype=float)
                model, params = _make_ml_model(name)
                model.fit(X_tr, y_tr)
                preds = _recursive_forecast_ml(model, prep, train_hist, horizon_weeks)

            merged = actual_future.merge(preds, on=["category_name_en", "week_dt"], how="inner")
            merged["fold"] = fold_idx
            merged["cutoff_week"] = cutoff.strftime("%Y-%m-%d")
            fold_frames.append(merged)
            fm = compute_forecast_metrics(merged["actual"].to_numpy(), merged["predicted"].to_numpy())
            fold_metrics.append({"fold": fold_idx, "cutoff": cutoff.strftime("%Y-%m-%d"), **fm})

        bt_df = pd.concat(fold_frames, ignore_index=True)
        backtest_predictions[name] = bt_df
        overall = compute_forecast_metrics(bt_df["actual"].to_numpy(), bt_df["predicted"].to_numpy())
        top20_df = bt_df.loc[bt_df["category_name_en"].isin(top20_cats)]
        top20_metrics = compute_forecast_metrics(
            top20_df["actual"].to_numpy(), top20_df["predicted"].to_numpy()
        )

        record = {
            "model_name": name,
            "params": params,
            "overall": overall,
            "top20_categories": top20_metrics,
            "folds": fold_metrics,
        }
        comparison.append(record)

        if use_mlflow:
            with mlflow.start_run(run_name=f"demand_{name}"):
                mlflow.log_params({"model_name": name, "n_folds": n_folds, "horizon_weeks": horizon_weeks, **params})
                mlflow.log_metrics(
                    {
                        "overall_mae": overall["mae"],
                        "overall_rmse": overall["rmse"],
                        "overall_wape": overall["wape"] or 0.0,
                        "top20_wape": top20_metrics["wape"] or 0.0,
                        "top20_mae": top20_metrics["mae"],
                    }
                )

        logger.info(
            "  %s -> overall MAE=%.3f RMSE=%.3f WAPE=%s | top20 WAPE=%s",
            name,
            overall["mae"],
            overall["rmse"],
            overall["wape"],
            top20_metrics["wape"],
        )

    # Champion selection strictly by overall rolling-origin WAPE (tie-break MAE)
    champion_rec = min(comparison, key=lambda r: (r["overall"]["wape"] or 999.0, r["overall"]["mae"]))
    champion_name = champion_rec["model_name"]
    champion_bt = backtest_predictions[champion_name]
    cat_metrics_df = compute_category_metrics(champion_bt)
    residual_quantiles = _compute_residual_intervals(champion_bt)

    # Refit champion on all complete history through DEMAND_LAST_COMPLETE_WEEK
    max_horizon = max(FORECAST_HORIZONS_WEEKS.values())  # 13 weeks (~90d)
    if champion_name in ("naive", "seasonal_naive_4w"):
        future_raw = _baseline_forecast(champion_name, panel, max_horizon)
        final_model, final_prep = None, None
    else:
        full_train = panel.loc[panel["lag_1w"].notna()].copy()
        final_prep = _build_demand_preprocessor()
        X_full = final_prep.fit_transform(full_train[DEMAND_MODEL_FEATURES])
        y_full = full_train[TARGET_COL].to_numpy(dtype=float)
        final_model, _ = _make_ml_model(champion_name)
        final_model.fit(X_full, y_full)
        future_raw = _recursive_forecast_ml(final_model, final_prep, panel, max_horizon)

    forecasts_df = apply_prediction_intervals(future_raw, residual_quantiles)
    forecasts_df["week_start_date"] = forecasts_df["week_dt"].dt.date
    forecasts_df = forecasts_df.drop(columns=["week_dt"])

    # Persist artifacts
    if final_model is not None and final_prep is not None:
        joblib.dump(final_model, artifacts_dir / "model.joblib")
        joblib.dump(final_prep, artifacts_dir / "preprocessor.joblib")

    forecasts_df.to_parquet(artifacts_dir / "latest_forecasts.parquet", index=False)
    panel[["category_name_en", "week_dt", TARGET_COL]].tail(74 * 20).to_parquet(
        artifacts_dir / "last_history.parquet", index=False
    )
    cat_metrics_df.to_csv(artifacts_dir / "category_metrics.csv", index=False)
    (artifacts_dir / "residual_quantiles.json").write_text(
        json.dumps(residual_quantiles, indent=2), encoding="utf-8"
    )

    metadata = {
        "champion_model": champion_name,
        "task_type": "weekly_category_demand_forecasting",
        "target": TARGET_COL,
        "trained_at": trained_at,
        "dataset_path": str(dataset_path.name),
        "panel_meta": panel_meta,
        "backtest_strategy": {
            "method": "rolling_origin_recursive",
            "n_folds": n_folds,
            "horizon_weeks": horizon_weeks,
            "cutoffs": [c.strftime("%Y-%m-%d") for c in cutoffs],
        },
        "horizon_mapping": FORECAST_HORIZONS_WEEKS,
        "features": DEMAND_MODEL_FEATURES,
        "interval_method": "Empirical residual quantiles (80% & 95%) from rolling-origin backtest; scaled by sqrt(step / max_bt_step) beyond 4 weeks.",
        "zero_demand_note": "WAPE is used instead of MAPE to avoid division-by-zero on sparse category-weeks.",
    }
    metrics_payload = {
        "champion_model": champion_name,
        "models": comparison,
    }
    (artifacts_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (artifacts_dir / "metrics.json").write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

    # Horizon totals summary for report
    horizon_summary = {}
    for label, weeks in FORECAST_HORIZONS_WEEKS.items():
        sub = forecasts_df.loc[forecasts_df["horizon_step"] <= weeks]
        horizon_summary[label] = {
            "weeks": weeks,
            "total_predicted_units": round(float(sub["predicted"].sum()), 1),
            "lower_80_sum": round(float(sub["lower_80"].sum()), 1),
            "upper_80_sum": round(float(sub["upper_80"].sum()), 1),
        }

    (reports_dir / "demand_summary.json").write_text(
        json.dumps(
            {
                "metadata": metadata,
                "metrics": metrics_payload,
                "horizon_summary": horizon_summary,
                "top15_category_metrics": cat_metrics_df.head(15).to_dict(orient="records"),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    if use_mlflow and final_model is not None:
        with mlflow.start_run(run_name=f"demand_champion_{champion_name}"):
            mlflow.log_params({"champion": champion_name, "n_folds": n_folds, "horizon_weeks": horizon_weeks})
            mlflow.log_metrics(
                {
                    "champion_overall_wape": champion_rec["overall"]["wape"] or 0.0,
                    "champion_overall_mae": champion_rec["overall"]["mae"],
                    "champion_top20_wape": champion_rec["top20_categories"]["wape"] or 0.0,
                }
            )
            mlflow.log_artifact(str(artifacts_dir / "metadata.json"))
            mlflow.log_artifact(str(artifacts_dir / "category_metrics.csv"))
            mlflow.sklearn.log_model(
                sk_model=final_model,
                artifact_path="model",
                registered_model_name="supplychainiq_demand_forecaster",
            )

    logger.info("Champion demand model: %s | overall WAPE=%s MAE=%.3f", champion_name, champion_rec["overall"]["wape"], champion_rec["overall"]["mae"])
    return {
        "metadata": metadata,
        "metrics": metrics_payload,
        "horizon_summary": horizon_summary,
        "category_metrics": cat_metrics_df,
        "forecasts": forecasts_df,
    }


if __name__ == "__main__":
    train_and_evaluate_demand()
