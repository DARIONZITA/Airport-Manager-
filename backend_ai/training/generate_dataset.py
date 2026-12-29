"""P3.1 - Gera o histórico sintético de voos usado para treinar os modelos.

Uso (na raiz do projecto):
    backend_ai/.venv/Scripts/python backend_ai/training/generate_dataset.py
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

BACKEND = Path(__file__).resolve().parents[1]
CSV_PATH = BACKEND / "data" / "voos_historico.csv"

# Mesmos códigos de `weather_mode` em scripts/main.gd.
SOL, ENTARDECER, NOITE, TEMPESTADE = 0, 1, 2, 3
# Vento médio de cada clima, igual ao que o jogo mostra no painel da torre.
VENTO_MEDIO = np.array([18.0, 24.0, 14.0, 52.0])
VENTO_DESVIO = np.array([6.0, 7.0, 5.0, 8.0])

LIMITE_BAIXO = 5.0  # até 5 min o voo conta como pontual (design do jogo)
LIMITE_ALTO = 20.0  # acima de 20 min a regra R6 pede reorganização


def classificar_risco(atraso_min):
    """Converte minutos de atraso em Baixo / Medio / Alto."""
    return np.select(
        [atraso_min <= LIMITE_BAIXO, atraso_min <= LIMITE_ALTO],
        ["Baixo", "Medio"],
        default="Alto",
    )


def _sortear_clima(rng, hora):
    n = len(hora)
    por_hora = np.select(
        [(hora >= 6) & (hora < 17), (hora >= 17) & (hora < 20)],
        [SOL, ENTARDECER],
        default=NOITE,
    )
    # No jogo o clima pode ser mudado à mão, sem relação com a hora.
    livre = rng.integers(0, 3, n)
    clima = np.where(rng.random(n) < 0.20, livre, por_hora)
    return np.where(rng.random(n) < 0.22, TEMPESTADE, clima)


def gerar(n=4000, seed=42):
    """Devolve um DataFrame com `n` voos; a mesma seed dá sempre os mesmos dados."""
    rng = np.random.default_rng(seed)
    hora = rng.integers(0, 24, n)
    classe = rng.choice(["S", "M", "L"], n, p=[0.40, 0.38, 0.22])
    clima = _sortear_clima(rng, hora)
    vento = np.clip(rng.normal(VENTO_MEDIO[clima], VENTO_DESVIO[clima]), 0, 90).round(1)

    # Horas de ponta enchem pistas e portões.
    ponta = np.isin(hora, [7, 8, 9, 17, 18, 19])
    pistas = rng.binomial(2, np.where(ponta, 0.60, 0.30))
    portoes = rng.binomial(6, np.where(ponta, 0.65, 0.38))
    # Metade dos voos anteriores chegou a horas; o resto tem atraso variável.
    anterior = np.where(rng.random(n) < 0.5, 0.0, rng.exponential(12.0, n))
    anterior = np.clip(anterior, 0, 60).round(1)

    # --- Regras que criam o atraso (minutos) ---
    atraso = np.full(n, -1.0)
    atraso += 2.5 * pistas
    atraso += 1.8 * np.maximum(portoes - 2, 0)
    atraso += 0.35 * anterior
    atraso += np.where(clima == TEMPESTADE, 6.0, 0.0)
    # R1: com vento > 45 km/h fecha a RWY-27R e tudo passa pela RWY-09L.
    atraso += np.where(vento > 45, 3.0 + 2.5 * pistas, 0.0)
    # A classe L só pode usar G1-G2, por isso sofre mais com portões cheios.
    atraso += np.where((classe == "L") & (portoes >= 4), 6.0, 0.0)
    atraso += np.where(classe == "M", 0.8, 0.0)

    # --- Realismo: variação normal e imprevistos que nenhuma variável explica ---
    atraso += rng.normal(0, 2.5, n)
    imprevisto = rng.random(n) < 0.04
    atraso += np.where(imprevisto, rng.uniform(8, 25, n), 0.0)
    atraso = np.clip(atraso, 0, 120).round(1)

    return pd.DataFrame({
        "hora_dia": hora,
        "classe_aeronave": classe,
        "codigo_clima": clima,
        "vento_kmh": vento,
        "ocupacao_pistas": pistas,
        "ocupacao_portoes": portoes,
        "atraso_voo_anterior": anterior,
        "risco_atraso": classificar_risco(atraso),
        "atraso_min": atraso,
    })


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=4000, help="número de voos")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    df = gerar(args.n, args.seed)
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CSV_PATH, index=False, lineterminator="\n")
    print(f"{len(df)} voos gravados em {CSV_PATH}")
    print(df["risco_atraso"].value_counts(normalize=True).round(3).to_string())
    print(f"Atraso médio: {df['atraso_min'].mean():.1f} min")


if __name__ == "__main__":
    main()
