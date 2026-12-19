import argparse
import json
import platform
import subprocess
import sys
import time
import warnings
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from joblib import Parallel, delayed
from sklearn.base import clone
from sklearn.datasets import load_wine
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import (
    GridSearchCV,
    RepeatedStratifiedKFold,
    StratifiedKFold,
    train_test_split,
)
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.utils import all_estimators

from registry import EXCLUDED, NOTES, SEED, build_configs

SPLIT_SEED = 42
TEST_SIZE = 0.2
OUTER_SPLITS = 5
OUTER_REPEATS = 2
INNER_SPLITS = 3
FINAL_SPLITS = 5
TOP_K_TEST = 5
SCORING = "f1_macro"


def metrics(y_true, y_pred):
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision_macro": precision_score(y_true, y_pred, average="macro", zero_division=0),
        "recall_macro": recall_score(y_true, y_pred, average="macro", zero_division=0),
        "f1_macro": f1_score(y_true, y_pred, average="macro"),
    }


def load_data():
    data = load_wine(as_frame=True)
    X = data.data
    y = data.target
    dev_idx, test_idx = train_test_split(
        np.arange(len(y)), test_size=TEST_SIZE, stratify=y, random_state=SPLIT_SEED)
    return X, y, np.sort(dev_idx), np.sort(test_idx), list(data.target_names)


def outer_splits(y_dev):
    cv = RepeatedStratifiedKFold(n_splits=OUTER_SPLITS, n_repeats=OUTER_REPEATS,
                                 random_state=SEED)
    splits = []
    for i, (train, val) in enumerate(cv.split(np.zeros(len(y_dev)), y_dev)):
        splits.append((i // OUTER_SPLITS + 1, i % OUTER_SPLITS + 1, train, val))
    return splits


def inner_cv():
    return StratifiedKFold(n_splits=INNER_SPLITS, shuffle=True, random_state=SEED)


def data_stats(X, y, dev_idx, test_idx, names):
    rows = []

    def add(section, item, statistic, value):
        rows.append({"section": section, "item": item, "statistic": statistic, "value": value})

    add("dataset", "all", "n_samples", len(y))
    add("dataset", "all", "n_features", X.shape[1])
    add("dataset", "all", "n_classes", y.nunique())
    add("dataset", "all", "missing_values", int(X.isna().sum().sum()))
    add("dataset", "all", "duplicate_feature_rows", int(X.duplicated().sum()))
    for part, idx in [("all", np.arange(len(y))), ("development", dev_idx), ("test", test_idx)]:
        counts = y.iloc[idx].value_counts().sort_index()
        add("split", part, "n_samples", len(idx))
        for cls, count in counts.items():
            add("split", part, f"class_{cls}_{names[cls]}", int(count))
    X_dev = X.iloc[dev_idx]
    for feature in X.columns:
        col = X_dev[feature]
        for statistic, value in [
            ("mean", col.mean()), ("std", col.std(ddof=1)), ("min", col.min()),
            ("q1", col.quantile(0.25)), ("median", col.median()),
            ("q3", col.quantile(0.75)), ("max", col.max()),
        ]:
            add("development_features", feature, statistic, value)
    return pd.DataFrame(rows)


def splits_table(dev_idx, test_idx, splits):
    rows = [{"split": "holdout", "repeat": 0, "fold": 0, "sample_id": int(i), "role": "development"}
            for i in dev_idx]
    rows += [{"split": "holdout", "repeat": 0, "fold": 0, "sample_id": int(i), "role": "test"}
             for i in test_idx]
    for repeat, fold, train, val in splits:
        rows += [{"split": "outer_cv", "repeat": repeat, "fold": fold,
                  "sample_id": int(dev_idx[i]), "role": "train"} for i in train]
        rows += [{"split": "outer_cv", "repeat": repeat, "fold": fold,
                  "sample_id": int(dev_idx[i]), "role": "validation"} for i in val]
    return pd.DataFrame(rows)


def registry_table(configs):
    by_class = {}
    for config in configs:
        by_class.setdefault(config.estimator, []).append(config.name)
    rows = []
    for name, _ in all_estimators(type_filter="classifier"):
        if name in EXCLUDED:
            rows.append({"api_class": name, "status": "poza rankingiem",
                         "configurations": "", "reason": EXCLUDED[name]})
        else:
            rows.append({"api_class": name, "status": "przetestowana",
                         "configurations": ", ".join(by_class.get(name, [])),
                         "reason": NOTES.get(name, "")})
    return pd.DataFrame(rows)


def configs_table(configs):
    return pd.DataFrame([{
        "name": c.name, "estimator": c.estimator, "preprocessing": c.preprocessing,
        "grid": json.dumps({k: [str(v) for v in vals] for k, vals in c.grid.items()},
                           ensure_ascii=False),
        "n_candidates": c.n_candidates, "rationale": c.rationale,
    } for c in configs])


def evaluate_config(config, X_dev, y_dev, dev_idx, splits):
    fold_rows = []
    predictions = []
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for repeat, fold, train, val in splits:
            X_tr, X_val = X_dev.iloc[train], X_dev.iloc[val]
            y_tr, y_val = y_dev.iloc[train], y_dev.iloc[val]

            base = clone(config.pipeline())
            base.fit(X_tr, y_tr)
            base_pred = base.predict(X_val)

            search = GridSearchCV(clone(config.pipeline()), config.grid, scoring=SCORING,
                                  cv=inner_cv(), n_jobs=1)
            start = time.perf_counter()
            search.fit(X_tr, y_tr)
            fit_time = time.perf_counter() - start
            start = time.perf_counter()
            pred = search.predict(X_val)
            predict_time = time.perf_counter() - start
            train_pred = search.predict(X_tr)

            row = {"config": config.name, "estimator": config.estimator,
                   "repeat": repeat, "fold": fold,
                   "n_train": len(train), "n_val": len(val),
                   "n_candidates": config.n_candidates}
            row.update(metrics(y_val, pred))
            row["f1_train"] = f1_score(y_tr, train_pred, average="macro")
            for key, value in metrics(y_val, base_pred).items():
                row[f"base_{key}"] = value
            row["inner_best_f1"] = search.best_score_
            row["best_params"] = json.dumps({k: str(v) for k, v in search.best_params_.items()},
                                            ensure_ascii=False)
            row["fit_time_s"] = fit_time
            row["predict_time_s"] = predict_time
            fold_rows.append(row)

            for i, true, predicted in zip(val, y_val, pred):
                predictions.append({"config": config.name, "set": "oof", "repeat": repeat,
                                    "fold": fold, "sample_id": int(dev_idx[i]),
                                    "y_true": int(true), "y_pred": int(predicted)})
    messages = Counter(f"{type(w.message).__name__}: {str(w.message).splitlines()[0]}"
                       for w in caught)
    return fold_rows, predictions, messages


def ranking_table(folds):
    grouped = folds.groupby(["config", "estimator"])
    table = grouped[["accuracy", "precision_macro", "recall_macro", "f1_macro",
                     "f1_train", "base_f1_macro", "base_accuracy",
                     "fit_time_s", "predict_time_s"]].mean()
    for metric in ["accuracy", "precision_macro", "recall_macro", "f1_macro"]:
        table[f"{metric}_sd_pp"] = grouped[metric].std(ddof=1) * 100
    table["base_f1_sd_pp"] = grouped["base_f1_macro"].std(ddof=1) * 100
    table["gap_train_val_pp"] = (table["f1_train"] - table["f1_macro"]) * 100
    table["tuning_gain_pp"] = (table["f1_macro"] - table["base_f1_macro"]) * 100
    table = table.reset_index().sort_values(
        ["f1_macro", "accuracy", "config"], ascending=[False, False, True]).reset_index(drop=True)
    table.insert(0, "rank", np.arange(1, len(table) + 1))
    return table


def git_commit():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def scaling_experiment(X_dev, y_dev, splits):
    models = {
        "KNeighbors (k=5)": KNeighborsClassifier(n_neighbors=5),
        "SVC RBF (C=1, gamma=scale)": SVC(kernel="rbf", C=1.0, gamma="scale"),
    }
    rows = []
    for name, model in models.items():
        for scaling in ["bez skalowania", "StandardScaler"]:
            steps = [("model", clone(model))]
            if scaling == "StandardScaler":
                steps.insert(0, ("preprocess", StandardScaler()))
            for repeat, fold, train, val in splits:
                pipe = Pipeline(steps).fit(X_dev.iloc[train], y_dev.iloc[train])
                row = {"model": name, "scaling": scaling, "repeat": repeat, "fold": fold}
                row.update(metrics(y_dev.iloc[val], pipe.predict(X_dev.iloc[val])))
                rows.append(row)
    return pd.DataFrame(rows)


def final_evaluation(configs, selected, X, y, dev_idx, test_idx, names):
    by_name = {c.name: c for c in configs}
    rows, predictions, per_class = [], [], []
    X_dev, y_dev = X.iloc[dev_idx], y.iloc[dev_idx]
    X_test, y_test = X.iloc[test_idx], y.iloc[test_idx]
    final_cv = StratifiedKFold(n_splits=FINAL_SPLITS, shuffle=True, random_state=SEED)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for order, name in enumerate(selected, start=1):
            config = by_name[name]
            search = GridSearchCV(clone(config.pipeline()), config.grid, scoring=SCORING,
                                  cv=final_cv, n_jobs=1).fit(X_dev, y_dev)
            pred = search.predict(X_test)
            row = {"frozen_order": order, "config": name, "estimator": config.estimator,
                   "is_winner": order == 1, "n_test": len(test_idx)}
            row.update(metrics(y_test, pred))
            row["n_errors"] = int((pred != y_test.to_numpy()).sum())
            row["final_cv_f1"] = search.best_score_
            row["best_params"] = json.dumps({k: str(v) for k, v in search.best_params_.items()},
                                            ensure_ascii=False)
            rows.append(row)
            for sample, true, predicted in zip(test_idx, y_test, pred):
                predictions.append({"config": name, "set": "test", "repeat": 0, "fold": 0,
                                    "sample_id": int(sample), "y_true": int(true),
                                    "y_pred": int(predicted)})
            if order == 1:
                for cls in range(len(names)):
                    per_class.append({
                        "config": name, "class": cls, "class_name": names[cls],
                        "precision": precision_score(y_test, pred, labels=[cls], average="macro",
                                                     zero_division=0),
                        "recall": recall_score(y_test, pred, labels=[cls], average="macro",
                                               zero_division=0),
                        "f1": f1_score(y_test, pred, labels=[cls], average="macro"),
                        "support": int((y_test == cls).sum()),
                    })
    return pd.DataFrame(rows), pd.DataFrame(predictions), pd.DataFrame(per_class)


def environment_table(jobs):
    return pd.DataFrame([
        {"item": "python", "value": sys.version.split()[0]},
        {"item": "scikit-learn", "value": sklearn.__version__},
        {"item": "numpy", "value": np.__version__},
        {"item": "pandas", "value": pd.__version__},
        {"item": "platform", "value": platform.platform()},
        {"item": "processor", "value": platform.processor() or platform.machine()},
        {"item": "jobs", "value": jobs},
        {"item": "git_commit", "value": git_commit()},
        {"item": "run_date", "value": datetime.now().isoformat(timespec="seconds")},
    ])


def main():
    parser = argparse.ArgumentParser(description="Wine classifier tournament")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    X, y, dev_idx, test_idx, names = load_data()
    X_dev, y_dev = X.iloc[dev_idx], y.iloc[dev_idx]
    splits = outer_splits(y_dev)
    configs = build_configs()
    if args.smoke:
        configs = [c for c in configs if c.name in {"Dummy", "LogisticRegression", "DecisionTree"}]
        splits = splits[:2]

    data_stats(X, y, dev_idx, test_idx, names).to_csv(out / "data_stats.csv", index=False)
    splits_table(dev_idx, test_idx, splits).to_csv(out / "splits.csv", index=False)
    registry_table(configs).to_csv(out / "registry.csv", index=False)
    configs_table(configs).to_csv(out / "configs.csv", index=False)
    environment_table(args.jobs).to_csv(out / "environment.csv", index=False)

    print(f"{len(configs)} configurations, {len(splits)} outer folds, jobs={args.jobs}")
    start = time.perf_counter()
    results = Parallel(n_jobs=args.jobs)(
        delayed(evaluate_config)(c, X_dev, y_dev, dev_idx, splits) for c in configs)
    print(f"cross-validation finished in {time.perf_counter() - start:.1f} s")

    folds = pd.DataFrame([row for rows, _, _ in results for row in rows])
    folds.to_csv(out / "folds.csv", index=False)
    oof = pd.DataFrame([p for _, preds, _ in results for p in preds])

    with open(out / "warnings.txt", "w", encoding="utf-8") as f:
        for config, (_, _, messages) in zip(configs, results):
            for message, count in sorted(messages.items()):
                f.write(f"{config.name}\t{count}x\t{message}\n")

    ranking = ranking_table(folds)
    ranking.to_csv(out / "ranking.csv", index=False)

    selected = list(ranking["config"].head(TOP_K_TEST))
    if "Dummy" in ranking["config"].values and "Dummy" not in selected:
        selected.append("Dummy")
    frozen = {
        "winner": selected[0],
        "selected_in_order": selected,
        "rule": "f1_macro desc, accuracy desc, config asc",
        "frozen_at": datetime.now().isoformat(timespec="seconds"),
        "git_commit": git_commit(),
    }
    (out / "frozen_selection.json").write_text(json.dumps(frozen, indent=2, ensure_ascii=False))
    print(f"frozen winner before test: {frozen['winner']}")

    scaling_experiment(X_dev, y_dev, splits).to_csv(out / "scaling.csv", index=False)

    if args.smoke:
        oof.to_csv(out / "predictions.csv", index=False)
        print("smoke run: test set not evaluated")
        return

    test_results, test_predictions, per_class = final_evaluation(
        configs, selected, X, y, dev_idx, test_idx, names)
    test_results.to_csv(out / "test_results.csv", index=False)
    per_class.to_csv(out / "test_per_class.csv", index=False)
    pd.concat([oof, test_predictions], ignore_index=True).to_csv(
        out / "predictions.csv", index=False)

    print(ranking[["rank", "config", "f1_macro", "f1_macro_sd_pp", "accuracy"]]
          .head(10).to_string(index=False))
    print(test_results[["frozen_order", "config", "accuracy", "f1_macro"]].to_string(index=False))


if __name__ == "__main__":
    main()
