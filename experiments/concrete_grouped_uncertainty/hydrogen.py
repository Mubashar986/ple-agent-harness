import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

FEATURES = [
    "cement",
    "slag",
    "ash",
    "water",
    "superplasticizer",
    "coarse",
    "fine",
    "age_days",
]
TARGET = "strength_mpa"
RANDOM_STATE = 42


def load_split(path: Path, has_target: bool = True):
    df = pd.read_csv(path)
    X = df[FEATURES].to_numpy(dtype=np.float64)
    y = df[TARGET].to_numpy(dtype=np.float64) if has_target else None
    return df, X, y


def rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2, dtype=np.float64)))


def main() -> None:
    input_dir = Path("input")
    artifacts_dir = Path("artifacts")
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    train_df, X_train, y_train = load_split(input_dir / "train.csv", has_target=True)
    val_df, X_val, y_val = load_split(input_dir / "validation.csv", has_target=True)
    cal_df, X_cal, y_cal = load_split(input_dir / "calibration.csv", has_target=True)
    test_df, X_test, _ = load_split(input_dir / "test.csv", has_target=False)

    candidates = {
        "ridge": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("model", Ridge(random_state=RANDOM_STATE)),
            ]
        ),
        "extra_trees": ExtraTreesRegressor(
            n_estimators=200,
            random_state=RANDOM_STATE,
            n_jobs=1,
        ),
        "hist_gradient": HistGradientBoostingRegressor(
            random_state=RANDOM_STATE,
        ),
    }

    val_preds = {}
    val_rmse = {}
    for name, model in candidates.items():
        model.fit(X_train, y_train)
        pred = np.asarray(model.predict(X_val), dtype=np.float64)
        val_preds[name] = pred
        val_rmse[name] = rmse(y_val, pred)

    train_mean = float(np.mean(y_train, dtype=np.float64))
    mean_val_pred = np.full(len(val_df), train_mean, dtype=np.float64)
    val_preds["mean"] = mean_val_pred
    val_rmse["mean"] = rmse(y_val, mean_val_pred)

    selected_name = min(candidates.keys(), key=lambda name: val_rmse[name])
    selected_model = candidates[selected_name]

    val_out = pd.DataFrame(
        {
            "row_id": val_df["row_id"],
            "ridge": val_preds["ridge"],
            "extra_trees": val_preds["extra_trees"],
            "hist_gradient": val_preds["hist_gradient"],
            "mean": val_preds["mean"],
        }
    )
    val_out.to_csv(artifacts_dir / "validation_predictions.csv", index=False)

    cal_pred = np.asarray(selected_model.predict(X_cal), dtype=np.float64)
    cal_out = pd.DataFrame(
        {
            "row_id": cal_df["row_id"],
            "prediction": cal_pred,
        }
    )
    cal_out.to_csv(artifacts_dir / "calibration_predictions.csv", index=False)

    n_cal = int(len(y_cal))
    k = int((9 * (n_cal + 1) + 9) // 10)
    if k > n_cal:
        raise ValueError(f"Conformal quantile index k={k} exceeds calibration size n={n_cal}.")

    abs_residuals = np.abs(y_cal - cal_pred)
    sorted_residuals = np.sort(abs_residuals)
    radius = float(sorted_residuals[k - 1])

    test_pred = np.asarray(selected_model.predict(X_test), dtype=np.float64)
    baseline_test_pred = np.full(len(test_df), train_mean, dtype=np.float64)

    test_out = pd.DataFrame(
        {
            "row_id": test_df["row_id"],
            "prediction": test_pred,
            "lower": test_pred - radius,
            "upper": test_pred + radius,
            "baseline_prediction": baseline_test_pred,
        }
    )
    test_out.to_csv(artifacts_dir / "predictions.csv", index=False)

    report = {
        "selected": selected_name,
        "validation_rmse": val_rmse,
        "calibration_n": n_cal,
        "quantile_k": k,
        "radius": radius,
        "test_rows": int(len(test_df)),
    }
    with open(artifacts_dir / "report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)


if __name__ == "__main__":
    main()