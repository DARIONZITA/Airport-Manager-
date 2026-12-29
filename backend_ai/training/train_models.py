"""P3.2 - Treina e avalia os modelos de atraso, e exporta métricas e gráficos.

Uso (na raiz do projecto):
    backend_ai/.venv/Scripts/python backend_ai/training/train_models.py
"""
import json
import platform
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")  # grava PNG sem abrir janelas
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from matplotlib.colors import LinearSegmentedColormap
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix, f1_score,
    mean_absolute_error, r2_score,
)
from sklearn.model_selection import GridSearchCV, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder
from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree

BACKEND = Path(__file__).resolve().parents[1]
CSV_PATH = BACKEND / "data" / "voos_historico.csv"
METRICS_PATH = BACKEND / "data" / "ml_metrics.json"
MODELS_DIR = BACKEND / "models"
DOCS_DIR = BACKEND.parent / "docs_relatorio"

SEED = 42
FEATURES = [
    "hora_dia", "classe_aeronave", "codigo_clima", "vento_kmh",
    "ocupacao_pistas", "ocupacao_portoes", "atraso_voo_anterior",
]
CLASSES = ["Baixo", "Medio", "Alto"]

AZUL, TINTA, TINTA_2, GRELHA = "#257de0", "#191919", "#666666", "#e7e7e7"


def preparar():
    """Transforma texto e códigos em números; vai dentro do .joblib."""
    return ColumnTransformer(
        [
            ("classe", OrdinalEncoder(categories=[["S", "M", "L"]]), ["classe_aeronave"]),
            ("clima", OneHotEncoder(categories=[[0, 1, 2, 3]]), ["codigo_clima"]),
        ],
        remainder="passthrough",
        verbose_feature_names_out=False,
    )


def treinar(modelo, grelha, metrica, x, y):
    """Escolhe hiperparâmetros por validação cruzada, só com dados de treino."""
    pipe = Pipeline([("preparar", preparar()), ("modelo", modelo)])
    grelha = {f"modelo__{k}": v for k, v in grelha.items()}
    procura = GridSearchCV(pipe, grelha, scoring=metrica, cv=5, n_jobs=1)
    procura.fit(x, y)
    params = {k.removeprefix("modelo__"): v for k, v in procura.best_params_.items()}
    return procura.best_estimator_, params


def importancias(modelo, x, y, metrica):
    """Quanto piora a métrica, no teste, ao baralhar cada variável."""
    r = permutation_importance(modelo, x, y, scoring=metrica, n_repeats=10, random_state=SEED)
    valores = {f: round(float(v), 4) for f, v in zip(x.columns, r.importances_mean)}
    return dict(sorted(valores.items(), key=lambda kv: -kv[1]))


def grafico_matriz(matriz, destino):
    cmap = LinearSegmentedColormap.from_list("azul", ["#ffffff", "#cce3fd", AZUL, "#0e3d7e"])
    pct = matriz / matriz.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.imshow(pct, cmap=cmap, vmin=0, vmax=1)
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{matriz[i, j]}\n({pct[i, j]:.0%})", ha="center", va="center",
                    color="white" if pct[i, j] > 0.5 else TINTA)
    nomes = ["Baixo", "Médio", "Alto"]
    ax.set_xticks(range(3), nomes)
    ax.set_yticks(range(3), nomes)
    ax.set_xlabel("Risco previsto", color=TINTA_2)
    ax.set_ylabel("Risco real", color=TINTA_2)
    ax.set_title("Matriz de confusão (dados de teste)", color=TINTA)
    ax.tick_params(length=0, colors=TINTA_2)
    ax.spines[:].set_visible(False)
    fig.savefig(destino, dpi=150, bbox_inches="tight")
    plt.close(fig)


def grafico_importancias(clf_imp, reg_imp, destino):
    fig, eixos = plt.subplots(1, 2, figsize=(12, 4))
    paineis = [
        (clf_imp, "Classificação: perda de F1", "{:.2f}"),
        (reg_imp, "Regressão: aumento do MAE (min)", "{:.2f}"),
    ]
    for ax, (imp, titulo, fmt) in zip(eixos, paineis):
        nomes, valores = list(imp)[::-1], list(imp.values())[::-1]
        barras = ax.barh(nomes, valores, height=0.55, color=AZUL)
        ax.bar_label(barras, labels=[fmt.format(v) for v in valores], padding=4, color=TINTA)
        ax.set_title(titulo, loc="left", color=TINTA)
        ax.set_xlim(min(0, min(valores) * 1.2), max(valores) * 1.15)
        ax.set_xticks([])
        ax.tick_params(length=0, colors=TINTA_2)
        ax.spines[:].set_visible(False)
    fig.suptitle("Quanto cada variável pesa na previsão (dados de teste)", color=TINTA)
    fig.tight_layout()
    fig.savefig(destino, dpi=150, bbox_inches="tight")
    plt.close(fig)


def grafico_arvore(pipe, destino):
    nomes = list(pipe[:-1].get_feature_names_out())
    fig, ax = plt.subplots(figsize=(22, 10))
    plot_tree(pipe[-1], max_depth=3, feature_names=nomes, class_names=list(pipe[-1].classes_),
              filled=True, rounded=True, impurity=False, proportion=True, fontsize=9, ax=ax)
    ax.set_title("Árvore de decisão do risco de atraso (primeiros níveis)", color=TINTA)
    fig.savefig(destino, dpi=130, bbox_inches="tight")
    plt.close(fig)
    return export_text(pipe[-1], feature_names=nomes)


def main():
    if not CSV_PATH.exists():
        raise SystemExit(f"Falta {CSV_PATH}. Corre primeiro generate_dataset.py.")
    df = pd.read_csv(CSV_PATH)
    x = df[FEATURES]  # risco_atraso e atraso_min são respostas: nunca entram aqui
    treino, teste = train_test_split(
        df.index, test_size=0.20, random_state=SEED, stratify=df["risco_atraso"])
    x_tr, x_te = x.loc[treino], x.loc[teste]
    yc_tr, yc_te = df.loc[treino, "risco_atraso"], df.loc[teste, "risco_atraso"]
    yr_tr, yr_te = df.loc[treino, "atraso_min"], df.loc[teste, "atraso_min"]

    print("A treinar a árvore de decisão...")
    clf, clf_params = treinar(
        DecisionTreeClassifier(random_state=SEED),
        {"max_depth": [3, 4, 5, 6, 8], "min_samples_leaf": [5, 15, 30],
         "class_weight": [None, "balanced"]},
        "f1_macro", x_tr, yc_tr)
    print("A treinar a random forest...")
    reg, reg_params = treinar(
        RandomForestRegressor(n_estimators=100, random_state=SEED, n_jobs=2),
        {"max_depth": [6, 10], "min_samples_leaf": [3, 10]},
        "neg_mean_absolute_error", x_tr, yr_tr)

    prev_c, prev_r = clf.predict(x_te), reg.predict(x_te)
    base_c = DummyClassifier(strategy="most_frequent").fit(x_tr, yc_tr).predict(x_te)
    base_r = DummyRegressor(strategy="median").fit(x_tr, yr_tr).predict(x_te)
    matriz = confusion_matrix(yc_te, prev_c, labels=CLASSES)
    clf_imp = importancias(clf, x_te, yc_te, "f1_macro")
    reg_imp = importancias(reg, x_te, yr_te, "neg_mean_absolute_error")
    relatorio = classification_report(yc_te, prev_c, labels=CLASSES, output_dict=True, zero_division=0)

    r4 = lambda v: round(float(v), 4)
    metricas = {
        "dados": {"origem": "sintetico", "total": len(df), "treino": len(treino),
                  "teste": len(teste), "seed": SEED},
        "versoes": {"python": platform.python_version(), "scikit_learn": sklearn.__version__},
        "features": FEATURES,
        "classificacao": {
            "modelo": "DecisionTreeClassifier",
            "hiperparametros": clf_params,
            "accuracy": r4(accuracy_score(yc_te, prev_c)),
            "accuracy_treino": r4(accuracy_score(yc_tr, clf.predict(x_tr))),
            "f1_score": r4(f1_score(yc_te, prev_c, average="macro")),
            "por_classe": {c: {k: r4(relatorio[c][k]) for k in ("precision", "recall", "f1-score")}
                           for c in CLASSES},
            "classes": CLASSES,
            "confusion_matrix": matriz.tolist(),
            "feature_importances": clf_imp,
            "baseline": {"accuracy": r4(accuracy_score(yc_te, base_c)),
                         "f1_score": r4(f1_score(yc_te, base_c, average="macro"))},
        },
        "regressao": {
            "modelo": "RandomForestRegressor",
            "hiperparametros": {"n_estimators": 100, **reg_params},
            "mae": r4(mean_absolute_error(yr_te, prev_r)),
            "mae_treino": r4(mean_absolute_error(yr_tr, reg.predict(x_tr))),
            "r2": r4(r2_score(yr_te, prev_r)),
            "feature_importances": reg_imp,
            "baseline": {"mae": r4(mean_absolute_error(yr_te, base_r))},
        },
    }

    MODELS_DIR.mkdir(exist_ok=True)
    DOCS_DIR.mkdir(exist_ok=True)
    reg.set_params(modelo__n_jobs=1)  # prever um voo não precisa de paralelismo
    joblib.dump(clf, MODELS_DIR / "delay_clf.joblib", compress=3)
    joblib.dump(reg, MODELS_DIR / "delay_reg.joblib", compress=3)
    METRICS_PATH.write_text(json.dumps(metricas, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8", newline="\n")
    grafico_matriz(matriz, DOCS_DIR / "matriz_confusao.png")
    grafico_importancias(clf_imp, reg_imp, DOCS_DIR / "importancia_variaveis.png")
    regras = grafico_arvore(clf, DOCS_DIR / "arvore_decisao.png")
    (DOCS_DIR / "arvore_decisao.txt").write_text(regras, encoding="utf-8", newline="\n")
    print(json.dumps({k: metricas[k] for k in ("classificacao", "regressao")},
                     indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
