from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

SEED = 42
TARGET = "strength_mpa"
ID_COL = "row_id"
MIX_ID_COL = "mix_id"
INGREDIENT_COLS = [
    "cement",
    "slag",
    "ash",
    "water",
    "superplasticizer",
    "coarse",
    "fine",
]
FEATURE_COLS = [*INGREDIENT_COLS, "age_days"]
ALPHA_COVERAGE = 0.9


def load_csv(path: Path, expect_target: bool) -> pd.DataFrame:
    df = pd.read_csv(path)
    required = [ID_COL, MIX_ID_COL, *FEATURE_COLS]
    if expect_target:
        required.append(TARGET)
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"{path} is missing required columns: {missing}")
    if not expect_target and TARGET in df.columns:
        raise ValueError(f"{path} must not contain target column {TARGET!r}")
    if df.empty:
        raise ValueError(f"{path} is empty")
    numeric_cols = [*FEATURE_COLS, *([TARGET] if expect_target else [])]
    for col in numeric_cols:
        vals = df[col].to_numpy(dtype=np.float64)
        if not np.all(np.isfinite(vals)):
            raise ValueError(f"{path} column {col!r} contains non-finite values")
    return df


def verify_disjoint_mixtures(splits: dict[str, pd.DataFrame]) -> None:
    mixture_sets: dict[str, set[tuple[float, ...]]] = {}
    for name, df in splits.items():
        arr = df[INGREDIENT_COLS].to_numpy(dtype=np.float64)
        mixture_sets[name] = {tuple(row) for row in arr.tolist()}
    names = list(mixture_sets.keys())
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            overlap = mixture_sets[a] & mixture_sets[b]
            if overlap:
                raise ValueError(
                    f"Splits {a!r} and {b!r} share {len(overlap)} exact ingredient mixtures"
                )


def rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    diff = np.asarray(y_true, dtype=np.float64) - np.asarray(y_pred, dtype=np.float64)
    return float(np.sqrt(np.mean(diff * diff)))


def main() -> None:
    input_dir = Path("input")
    out_dir = Path("artifacts")
    out_dir.mkdir(parents=True, exist_ok=True)

    train_df = load_csv(input_dir / "train.csv", expect_target=True)
    val_df = load_csv(input_dir / "validation.csv", expect_target=True)
    cal_df = load_csv(input_dir / "calibration.csv", expect_target=True)
    test_df = load_csv(input_dir / "test.csv", expect_target=False)

    verify_disjoint_mixtures(
        {
            "train": train_df,
            "validation": val_df,
            "calibration": cal_df,
            "test": test_df,
        }
    )

    X_train = train_df[FEATURE_COLS].to_numpy(dtype=np.float64)
    y_train = train_df[TARGET].to_numpy(dtype=np.float64)
    X_val = val_df[FEATURE_COLS].to_numpy(dtype=np.float64)
    y_val = val_df[TARGET].to_numpy(dtype=np.float64)
    X_cal = cal_df[FEATURE_COLS].to_numpy(dtype=np.float64)
    y_cal = cal_df[TARGET].to_numpy(dtype=np.float64)
    X_test = test_df[FEATURE_COLS].to_numpy(dtype=np.float64)

    candidates = {
        "ridge": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("model", Ridge(alpha=1.0, random_state=SEED)),
            ]
        ),
        "extra_trees": ExtraTreesRegressor(
            n_estimators=500,
            random_state=SEED,
            n_jobs=1,
        ),
        "hist_gradient": HistGradientBoostingRegressor(
            max_iter=300,
            learning_rate=0.05,
            max_leaf_nodes=31,
            random_state=SEED,
        ),
    }

    mean_baseline = DummyRegressor(strategy="mean")
    mean_baseline.fit(X_train, y_train)

    val_preds: dict[str, np.ndarray] = {}
    validation_rmse: dict[str, float] = {}

    for name, model in candidates.items():
        model.fit(X_train, y_train)
        pred = np.asarray(model.predict(X_val), dtype=np.float64)
        val_preds[name] = pred
        validation_rmse[name] = rmse(y_val, pred)

    val_mean_pred = np.asarray(mean_baseline.predict(X_val), dtype=np.float64)
    val_preds["mean"] = val_mean_pred
    validation_rmse["mean"] = rmse(y_val, val_mean_pred)

    selected_name = min(candidates.keys(), key=lambda name: (validation_rmse[name], name))
    selected_model = candidates[selected_name]

    cal_pred = np.asarray(selected_model.predict(X_cal), dtype=np.float64)
    abs_residuals = np.abs(y_cal - cal_pred)
    n_cal = int(abs_residuals.shape[0])
    # Exact ceil((n_cal + 1) * 0.9) without binary float rounding error
    quantile_k = (9 * (n_cal + 1) + 9) // 10
    if quantile_k > n_cal:
        raise RuntimeError(
            f"Conformal quantile index k={quantile_k} exceeds calibration size n={n_cal}"
        )
    radius = float(np.sort(abs_residuals)[quantile_k - 1])

    test_pred = np.asarray(selected_model.predict(X_test), dtype=np.float64)
    test_lower = test_pred - radius
    test_upper = test_pred + radius
    test_baseline = np.asarray(mean_baseline.predict(X_test), dtype=np.float64)

    predictions_df = pd.DataFrame(
        {
            "row_id": test_df[ID_COL].to_numpy(),
            "prediction": test_pred,
            "lower": test_lower,
            "upper": test_upper,
            "baseline_prediction": test_baseline,
        }
    )
    predictions_df.to_csv(out_dir / "predictions.csv", index=False)

    val_predictions_df = pd.DataFrame(
        {
            "row_id": val_df[ID_COL].to_numpy(),
            "ridge": val_preds["ridge"],
            "extra_trees": val_preds["extra_trees"],
            "hist_gradient": val_preds["hist_gradient"],
            "mean": val_preds["mean"],
        }
    )
    val_predictions_df.to_csv(out_dir / "validation_predictions.csv", index=False)

    cal_predictions_df = pd.DataFrame(
        {
            "row_id": cal_df[ID_COL].to_numpy(),
            "prediction": cal_pred,
        }
    )
    cal_predictions_df.to_csv(out_dir / "calibration_predictions.csv", index=False)

    report = {
        "selected": selected_name,
        "validation_rmse": validation_rmse,
        "calibration_n": n_cal,
        "quantile_k": int(quantile_k),
        "radius": radius,
        "test_rows": int(len(test_df)),
    }
    (out_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
