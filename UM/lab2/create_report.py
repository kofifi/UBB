import argparse
import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.datasets import load_wine
from sklearn.decomposition import PCA
from sklearn.metrics import confusion_matrix
from sklearn.preprocessing import StandardScaler

plt.rcParams["figure.dpi"] = 150
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.alpha"] = 0.3


def tex(text):
    text = str(text)
    for old, new in [("\\", r"\textbackslash{}"), ("_", r"\_"), ("%", r"\%"), ("&", r"\&"),
                     ("#", r"\#"), ("{", r"\{"), ("}", r"\}"), ("$", r"\$")]:
        text = text.replace(old, new)
    return text


def write_table(path, header, rows, columns, long=False, size=None):
    lines = []
    if size:
        lines.append("{" + size)
    env = "longtable" if long else "tabular"
    lines.append(rf"\begin{{{env}}}{{{columns}}}")
    lines.append(r"\hline")
    lines.append(" & ".join(header) + r" \\")
    lines.append(r"\hline")
    if long:
        lines.append(r"\endhead")
    for row in rows:
        lines.append(" & ".join(str(v) for v in row) + r" \\")
    lines.append(r"\hline")
    lines.append(rf"\end{{{env}}}")
    if size:
        lines.append("}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def pct(value):
    return f"{100 * value:.2f}"


def save(fig, path):
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def development_frame(results):
    data = load_wine(as_frame=True)
    splits = pd.read_csv(results / "splits.csv")
    holdout = splits[splits["split"] == "holdout"]
    dev_ids = holdout.loc[holdout["role"] == "development", "sample_id"].to_numpy()
    test_ids = holdout.loc[holdout["role"] == "test", "sample_id"].to_numpy()
    return data, dev_ids, test_ids


def figures_data(data, dev_ids, test_ids, figures):
    names = list(data.target_names)
    y = data.target
    dev_counts = y.iloc[dev_ids].value_counts().sort_index()
    test_counts = y.iloc[test_ids].value_counts().sort_index()
    x = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(7, 3.8))
    b1 = ax.bar(x - 0.2, dev_counts.values, 0.4, label=f"development (n={len(dev_ids)})")
    b2 = ax.bar(x + 0.2, test_counts.values, 0.4, label=f"test (n={len(test_ids)})")
    ax.bar_label(b1)
    ax.bar_label(b2)
    ax.set_xticks(x, [f"{i}: {n}" for i, n in enumerate(names)])
    ax.set_xlabel("klasa")
    ax.set_ylabel("liczba próbek")
    ax.legend()
    save(fig, figures / "fig01_class_distribution.png")

    X_dev = data.data.iloc[dev_ids]
    z = (X_dev - X_dev.mean()) / X_dev.std(ddof=1)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.boxplot([z[c] for c in z.columns], tick_labels=z.columns)
    ax.tick_params(axis="x", rotation=60)
    ax.set_ylabel("wartość standaryzowana (z-score)")
    ax.set_xlabel("cecha")
    save(fig, figures / "fig02_feature_boxplots.png")

    corr = X_dev.corr()
    fig, ax = plt.subplots(figsize=(9, 7.5))
    im = ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr)), corr.columns, rotation=60, ha="right")
    ax.set_yticks(range(len(corr)), corr.columns)
    for i in range(len(corr)):
        for j in range(len(corr)):
            ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", fontsize=6)
    ax.grid(False)
    fig.colorbar(im, ax=ax, label="współczynnik korelacji Pearsona")
    save(fig, figures / "fig03_correlation.png")

    scaled = StandardScaler().fit_transform(X_dev)
    pca = PCA(n_components=2).fit(scaled)
    points = pca.transform(scaled)
    fig, ax = plt.subplots(figsize=(7, 5.5))
    y_dev = y.iloc[dev_ids].to_numpy()
    for cls, name in enumerate(names):
        mask = y_dev == cls
        ax.scatter(points[mask, 0], points[mask, 1], s=18, label=f"{cls}: {name}")
    ev = pca.explained_variance_ratio_
    ax.set_xlabel(f"PC1 ({100 * ev[0]:.1f}% wariancji)")
    ax.set_ylabel(f"PC2 ({100 * ev[1]:.1f}% wariancji)")
    ax.legend()
    save(fig, figures / "fig04_pca.png")
    return corr, ev


def figures_results(results, figures, names):
    ranking = pd.read_csv(results / "ranking.csv")
    test = pd.read_csv(results / "test_results.csv")
    scaling = pd.read_csv(results / "scaling.csv")
    predictions = pd.read_csv(results / "predictions.csv")
    winner = test.loc[test["is_winner"], "config"].iloc[0]

    order = ranking.sort_values("rank", ascending=False)
    fig, ax = plt.subplots(figsize=(8, 11))
    colors = ["C3" if c == winner else "C0" for c in order["config"]]
    ax.barh(order["config"], 100 * order["f1_macro"], xerr=order["f1_macro_sd_pp"],
            color=colors, capsize=2)
    ax.set_xlabel("F1 macro w zewnętrznej CV [%] (słupki błędu: ±1 SD między foldami)")
    ax.set_ylabel("konfiguracja")
    ax.set_xlim(0, 105)
    save(fig, figures / "fig05_cv_ranking.png")

    fig, ax = plt.subplots(figsize=(9, 4))
    x = np.arange(len(test))
    cv_f1 = [100 * ranking.loc[ranking["config"] == c, "f1_macro"].iloc[0] for c in test["config"]]
    ax.bar(x - 0.27, cv_f1, 0.27, label="F1 macro CV")
    ax.bar(x, 100 * test["f1_macro"], 0.27, label="F1 macro test")
    ax.bar(x + 0.27, 100 * test["accuracy"], 0.27, label="accuracy test")
    ax.set_xticks(x, [f"{o}. {c}" for o, c in zip(test["frozen_order"], test["config"])],
                  rotation=20, ha="right")
    ax.set_ylabel("wynik [%]")
    ax.set_xlabel("model (kolejność zamrożona przed testem)")
    ax.set_ylim(0, 105)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3)
    save(fig, figures / "fig06_test_results.png")

    summary = scaling.groupby(["model", "scaling"])["f1_macro"].agg(["mean", "std"]).reset_index()
    models = list(dict.fromkeys(summary["model"]))
    fig, ax = plt.subplots(figsize=(7, 4))
    x = np.arange(len(models))
    for k, (label, offset) in enumerate([("bez skalowania", -0.2), ("StandardScaler", 0.2)]):
        part = summary[summary["scaling"] == label].set_index("model").loc[models]
        bars = ax.bar(x + offset, 100 * part["mean"], 0.4, yerr=100 * part["std"], capsize=3,
                      label=label)
        ax.bar_label(bars, fmt="%.1f", padding=2)
    ax.set_xticks(x, models)
    ax.set_ylabel("F1 macro w zewnętrznej CV [%]")
    ax.set_xlabel("model (te same parametry i foldy)")
    ax.set_ylim(0, 110)
    ax.legend()
    save(fig, figures / "fig07_scaling.png")

    oof = predictions[(predictions["set"] == "oof") & (predictions["config"] == winner)]
    tst = predictions[(predictions["set"] == "test") & (predictions["config"] == winner)]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.3))
    for ax, part, title in [(axes[0], oof, f"OOF, {len(oof)} predykcji (142 próbki × 2)"),
                            (axes[1], tst, f"test, {len(tst)} próbek")]:
        cm = confusion_matrix(part["y_true"], part["y_pred"], labels=range(len(names)))
        ax.imshow(cm, cmap="Blues")
        for i in range(len(names)):
            for j in range(len(names)):
                ax.text(j, i, cm[i, j], ha="center", va="center",
                        color="white" if cm[i, j] > cm.max() / 2 else "black")
        ax.set_xticks(range(len(names)), names)
        ax.set_yticks(range(len(names)), names)
        ax.set_xlabel("klasa przewidziana")
        ax.set_ylabel("klasa prawdziwa")
        ax.set_title(title, fontsize=10)
        ax.grid(False)
    fig.suptitle(f"Macierze pomyłek: {winner}")
    save(fig, figures / "fig08_confusion.png")

    order = ranking.sort_values("tuning_gain_pp")
    fig, ax = plt.subplots(figsize=(8, 11))
    ax.barh(order["config"], order["tuning_gain_pp"],
            color=["C2" if v >= 0 else "C3" for v in order["tuning_gain_pp"]])
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("zmiana F1 macro po strojeniu [pp] (strojony − bazowy, te same foldy)")
    ax.set_ylabel("konfiguracja")
    save(fig, figures / "fig09_base_vs_tuned.png")

    order = ranking.sort_values("gap_train_val_pp")
    fig, ax = plt.subplots(figsize=(8, 11))
    ax.barh(order["config"], order["gap_train_val_pp"])
    ax.set_xlabel("luka F1 trening − walidacja [pp]")
    ax.set_ylabel("konfiguracja")
    save(fig, figures / "fig10_train_val_gap.png")
    return winner


def most_common_params(folds, config):
    params = folds.loc[folds["config"] == config, "best_params"]
    value, count = Counter(params).most_common(1)[0]
    return json.loads(value), count, len(params)


def params_text(params):
    if not params:
        return "--"
    return ", ".join(f"{k.split('__')[-1]}={v}" for k, v in params.items())


def tables(results, tables_dir, data, dev_ids, winner):
    stats = pd.read_csv(results / "data_stats.csv")
    features = stats[stats["section"] == "development_features"].pivot(
        index="item", columns="statistic", values="value").loc[list(data.data.columns)]
    write_table(tables_dir / "t_stats.tex", ["Cecha", "Średnia", "SD", "Minimum", "Maksimum"],
                [[rf"\texttt{{{tex(f)}}}", f"{r['mean']:.3f}", f"{r['std']:.3f}",
                  f"{r['min']:.3f}", f"{r['max']:.3f}"] for f, r in features.iterrows()],
                "|l|r|r|r|r|")
    write_table(tables_dir / "t_quartiles.tex", ["Cecha", "Q1", "Mediana", "Q3"],
                [[rf"\texttt{{{tex(f)}}}", f"{r['q1']:.3f}", f"{r['median']:.3f}",
                  f"{r['q3']:.3f}"] for f, r in features.iterrows()],
                "|l|r|r|r|")

    registry = pd.read_csv(results / "registry.csv").fillna("")
    write_table(tables_dir / "t_registry.tex", ["Klasa API", "Status", "Konfiguracje / uzasadnienie"],
                [[rf"\texttt{{{tex(r['api_class'])}}}", tex(r["status"]),
                  tex("; ".join(x for x in [r["configurations"], r["reason"]] if x))]
                 for _, r in registry.iterrows()],
                "|p{0.32\\textwidth}|p{0.15\\textwidth}|p{0.43\\textwidth}|", long=True,
                size=r"\small")

    configs = pd.read_csv(results / "configs.csv")
    rows = []
    for _, r in configs.iterrows():
        grid = json.loads(r["grid"])
        grid_text = "; ".join(f"{k.split('__')[-1]}: {', '.join(v)}" for k, v in grid.items())
        rows.append([tex(r["name"]), rf"\texttt{{{tex(r['estimator'])}}}", tex(r["preprocessing"]),
                     tex(grid_text), r["n_candidates"]])
    rows.append([r"\textbf{Razem}", "", "", "", rf"\textbf{{{configs['n_candidates'].sum()}}}"])
    write_table(tables_dir / "t_configs.tex",
                ["Nazwa", "Estymator", "Preprocessing", "Siatka parametrów", "Kand."], rows,
                "|p{0.17\\textwidth}|p{0.25\\textwidth}|p{0.13\\textwidth}|p{0.3\\textwidth}|r|",
                long=True, size=r"\scriptsize")

    ranking = pd.read_csv(results / "ranking.csv")
    write_table(tables_dir / "t_cv.tex",
                ["Nr", "Model", "Accuracy", "Precision", "Recall", "F1 macro", "SD F1 [pp]"],
                [[r["rank"], tex(r["config"]), pct(r["accuracy"]), pct(r["precision_macro"]),
                  pct(r["recall_macro"]), pct(r["f1_macro"]), f"{r['f1_macro_sd_pp']:.2f}"]
                 for _, r in ranking.iterrows()],
                "|r|l|r|r|r|r|r|", long=True, size=r"\small")

    test = pd.read_csv(results / "test_results.csv")
    write_table(tables_dir / "t_test.tex",
                ["Kolejność", "Model", "Accuracy test", "F1 macro test", "Błędy (z 36)"],
                [[r["frozen_order"], tex(r["config"]) + (r" \textbf{(zwycięzca)}" if r["is_winner"] else ""),
                  pct(r["accuracy"]), pct(r["f1_macro"]), r["n_errors"]] for _, r in test.iterrows()],
                "|r|l|r|r|r|")

    write_table(tables_dir / "t_base_tuned.tex",
                ["Model", "Bazowe F1 CV", "Strojone F1 CV", "Zmiana [pp]"],
                [[tex(r["config"]), pct(r["base_f1_macro"]), pct(r["f1_macro"]),
                  f"{r['tuning_gain_pp']:+.2f}"] for _, r in ranking.iterrows()],
                "|l|r|r|r|", long=True, size=r"\small")

    scaling = pd.read_csv(results / "scaling.csv")
    summary = scaling.groupby(["model", "scaling"])["f1_macro"].mean().unstack()
    write_table(tables_dir / "t_scaling.tex",
                ["Model", "Bez skalowania", "Ze skalowaniem", "Zmiana [pp]"],
                [[tex(m), pct(r["bez skalowania"]), pct(r["StandardScaler"]),
                  f"{100 * (r['StandardScaler'] - r['bez skalowania']):+.2f}"]
                 for m, r in summary.iterrows()],
                "|l|r|r|r|")

    folds = pd.read_csv(results / "folds.csv")
    rows = []
    for _, r in ranking.iterrows():
        params, count, total = most_common_params(folds, r["config"])
        rows.append([tex(r["config"]), tex(params_text(params)) + f" ({count}/{total})",
                     f"{1000 * r['fit_time_s']:.0f}", f"{1000 * r['predict_time_s']:.2f}"])
    write_table(tables_dir / "t_params_cost.tex",
                ["Model", "Najczęściej wybrane parametry (foldy)", "Fit [ms]", "Predykcja [ms]"],
                rows, "|l|p{0.45\\textwidth}|r|r|", long=True, size=r"\small")

    write_table(tables_dir / "t_gap.tex", ["Model", "F1 trening", "F1 walidacja", "Luka [pp]"],
                [[tex(r["config"]), pct(r["f1_train"]), pct(r["f1_macro"]),
                  f"{r['gap_train_val_pp']:.2f}"] for _, r in ranking.iterrows()],
                "|l|r|r|r|", long=True, size=r"\small")

    per_class = pd.read_csv(results / "test_per_class.csv")
    write_table(tables_dir / "t_per_class.tex",
                ["Klasa", "Precision", "Recall", "F1", "Liczba próbek testowych"],
                [[f"{r['class']} ({tex(r['class_name'])})", f"{r['precision']:.3f}",
                  f"{r['recall']:.3f}", f"{r['f1']:.3f}", r["support"]]
                 for _, r in per_class.iterrows()],
                "|l|r|r|r|r|")

    predictions = pd.read_csv(results / "predictions.csv")
    errors = predictions[(predictions["set"] == "test") & (predictions["config"] == winner)
                         & (predictions["y_true"] != predictions["y_pred"])]
    rows = [[r["sample_id"], r["y_true"], r["y_pred"]] for _, r in errors.iterrows()]
    if not rows:
        rows = [[r"\multicolumn{3}{|c|}{brak błędnych predykcji}"]]
    write_table(tables_dir / "t_errors.tex",
                [r"\texttt{sample\_id}", "Klasa prawdziwa", "Klasa przewidziana"], rows, "|r|r|r|")

    frozen = json.loads((results / "frozen_selection.json").read_text(encoding="utf-8"))
    (tables_dir / "t_frozen.tex").write_text(
        rf"\newcommand{{\frozenwinner}}{{{tex(frozen['winner'])}}}" + "\n"
        + rf"\newcommand{{\frozenat}}{{{tex(frozen['frozen_at'].replace('T', ' '))}}}" + "\n"
        + rf"\newcommand{{\frozencommit}}{{{tex(frozen['git_commit'])}}}" + "\n",
        encoding="utf-8")

    env = pd.read_csv(results / "environment.csv")
    write_table(tables_dir / "t_env.tex", ["Element", "Wartość"],
                [[tex(r["item"]), tex(r["value"])] for _, r in env.iterrows()],
                "|l|p{0.6\\textwidth}|")


def main():
    parser = argparse.ArgumentParser(description="Figures and tables for the Wine tournament report")
    parser.add_argument("--results", default="results")
    parser.add_argument("--figures", default="figures")
    args = parser.parse_args()

    results = Path(args.results)
    figures = Path(args.figures)
    tables_dir = results / "tables"
    figures.mkdir(parents=True, exist_ok=True)
    tables_dir.mkdir(parents=True, exist_ok=True)

    data, dev_ids, test_ids = development_frame(results)
    corr, ev = figures_data(data, dev_ids, test_ids, figures)
    winner = figures_results(results, figures, list(data.target_names))
    tables(results, tables_dir, data, dev_ids, winner)

    pairs = corr.where(np.triu(np.ones(corr.shape, dtype=bool), k=1)).stack()
    strongest = pairs.reindex(pairs.abs().sort_values(ascending=False).index).head(5)
    print(f"winner: {winner}")
    print(f"PCA explained variance: PC1 {100 * ev[0]:.1f}%, PC2 {100 * ev[1]:.1f}%")
    print("strongest correlations:")
    print(strongest.round(3).to_string())
    print(f"figures: {len(list(figures.glob('*.png')))}, tables: {len(list(tables_dir.glob('*.tex')))}")


if __name__ == "__main__":
    main()
