"""Testes da parte de ML. Correr na raiz do projecto, depois de treinar:
    backend_ai/.venv/Scripts/python -m unittest discover -s backend_ai/tests -v
"""
import json
import sys
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND / "training"))
import generate_dataset as gd
import train_models as tm


def voo(**mudancas):
    base = {"hora_dia": 10, "classe_aeronave": "S", "codigo_clima": 0, "vento_kmh": 18.0,
            "ocupacao_pistas": 0, "ocupacao_portoes": 1, "atraso_voo_anterior": 0.0}
    return pd.DataFrame([{**base, **mudancas}])


class TestDataset(unittest.TestCase):
    def test_mesma_seed_mesmos_dados(self):
        pd.testing.assert_frame_equal(gd.gerar(300, 7), gd.gerar(300, 7))
        self.assertFalse(gd.gerar(300, 7).equals(gd.gerar(300, 8)))

    def test_valores_dentro_dos_limites(self):
        df = gd.gerar(3000, 1)
        self.assertFalse(df.isna().any().any())
        self.assertTrue(df["hora_dia"].between(0, 23).all())
        self.assertTrue(df["ocupacao_pistas"].between(0, 2).all())
        self.assertTrue(df["ocupacao_portoes"].between(0, 6).all())
        self.assertTrue((df["atraso_min"] >= 0).all())
        self.assertEqual(set(df["codigo_clima"]), {0, 1, 2, 3})

    def test_fronteiras_do_risco(self):
        r = gd.classificar_risco(np.array([0, 5.0, 5.1, 20.0, 20.1]))
        self.assertEqual(list(r), ["Baixo", "Baixo", "Medio", "Medio", "Alto"])


class TestModelos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clf = joblib.load(tm.MODELS_DIR / "delay_clf.joblib")
        cls.reg = joblib.load(tm.MODELS_DIR / "delay_reg.joblib")
        cls.m = json.loads(tm.METRICS_PATH.read_text(encoding="utf-8"))

    def test_respostas_nao_sao_entradas(self):
        self.assertFalse({"risco_atraso", "atraso_min"} & set(tm.FEATURES))
        self.assertEqual(list(self.clf.feature_names_in_), tm.FEATURES)

    def test_melhor_que_modelo_trivial(self):
        c, r = self.m["classificacao"], self.m["regressao"]
        self.assertGreater(c["f1_score"], c["baseline"]["f1_score"] + 0.2)
        self.assertLess(r["mae"], r["baseline"]["mae"] * 0.7)

    def test_cenarios_extremos(self):
        calmo = voo()
        caos = voo(classe_aeronave="L", codigo_clima=3, vento_kmh=55.0, ocupacao_pistas=2,
                   ocupacao_portoes=6, atraso_voo_anterior=30.0)
        self.assertEqual(self.clf.predict(calmo)[0], "Baixo")
        self.assertEqual(self.clf.predict(caos)[0], "Alto")
        self.assertGreater(self.reg.predict(caos)[0], self.reg.predict(calmo)[0] + 15)

    def test_metricas_guardadas_batem_certo_com_dados_novos(self):
        novo = gd.gerar(2000, 999)  # voos que nem o treino nem o teste viram
        acc = (self.clf.predict(novo[tm.FEATURES]) == novo["risco_atraso"]).mean()
        self.assertAlmostEqual(acc, self.m["classificacao"]["accuracy"], delta=0.05)


if __name__ == "__main__":
    unittest.main()
