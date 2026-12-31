"""Testes do ml_engine (P3.3 a P3.5)."""
import json
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "training"))
import generate_dataset as gd
from engines.ml_engine import PARAMETROS, MLEngine, adaptar_dificuldade

CALMO = {"hora_dia": 10, "classe_aeronave": "S", "codigo_clima": 0, "vento_kmh": 18,
         "ocupacao_pistas": 0, "ocupacao_portoes": 1, "atraso_voo_anterior": 0}
CAOS = {"hora_dia": 18, "classe_aeronave": "L", "codigo_clima": 3, "vento_kmh": 52,
        "ocupacao_pistas": 2, "ocupacao_portoes": 5, "atraso_voo_anterior": 10}


class TestPrevisao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ml = MLEngine()

    def test_calmo_e_caos(self):
        calmo, caos = self.ml.prever_atraso(CALMO), self.ml.prever_atraso(CAOS)
        self.assertEqual((calmo["risco"], caos["risco"]), ("Baixo", "Alto"))
        self.assertLess(calmo["atraso_estimado_min"], 5)
        self.assertGreater(caos["atraso_estimado_min"], 20)

    def test_resposta_e_json_e_probabilidades_somam_1(self):
        r = json.loads(json.dumps(self.ml.prever_atraso(CAOS)))
        self.assertAlmostEqual(sum(r["probabilidades"].values()), 1, places=2)
        self.assertEqual(max(r["probabilidades"], key=r["probabilidades"].get), r["risco"])

    def test_factores_sao_verdadeiros_para_o_voo(self):
        self.assertIn("clima é tempestade", self.ml.prever_atraso(CAOS)["factores"])
        for voo in gd.gerar(100, 5).to_dict("records"):
            factores = self.ml.prever_atraso(voo)["factores"]
            self.assertTrue(factores)
            for f in factores:
                p = f.split()
                if p[0] == "classe":
                    self.assertIn(voo["classe_aeronave"], p[1:])
                elif p[0] != "clima":
                    v, n = voo[p[0]], [float(s) for s in p if s.replace(".", "").isdigit()]
                    # Folga de 0,06: o texto arredonda o limite a uma casa.
                    if "até" in p:
                        self.assertLessEqual(v, n[0] + 0.06, f)
                    elif "acima" in p:
                        self.assertGreaterEqual(v, n[0] - 0.06, f)
                    else:
                        self.assertTrue(n[0] - 0.06 <= v <= n[1] + 0.06, f)

    def test_recusa_dados_invalidos(self):
        for mau in ({"classe_aeronave": "X"}, {"codigo_clima": 4}, {"vento_kmh": "forte"},
                    {"vento_kmh": float("nan")}, {"ocupacao_pistas": 1.5}, {"hora_dia": 24}):
            with self.subTest(mau), self.assertRaises(ValueError):
                self.ml.prever_atraso({**CALMO, **mau})
        with self.assertRaises(ValueError):
            self.ml.prever_atraso({k: v for k, v in CALMO.items() if k != "hora_dia"})

    def test_metricas(self):
        self.assertIn("accuracy", self.ml.metricas["classificacao"])
        self.assertIn("mae", self.ml.metricas["regressao"])


class TestAdaptacao(unittest.TestCase):
    def perfil(self, p, c, d):
        return adaptar_dificuldade({"pontualidade": p, "conflitos": c, "score_delta": d})["perfil"]

    def test_perfis_e_fronteiras(self):
        self.assertEqual(self.perfil(0.69, 0, 500), "Iniciante")
        self.assertEqual(self.perfil(1.0, 4, 500), "Iniciante")
        self.assertEqual(self.perfil(0.70, 3, -100), "Intermédio")
        self.assertEqual(self.perfil(1.0, 0, -201), "Intermédio")
        self.assertEqual(self.perfil(1.0, 0, -200), "Avançado")
        self.assertEqual(self.perfil(0.90, 1, 0), "Avançado")

    def test_pontualidade_e_relativa_ao_nivel(self):
        turno = {"pontualidade": 0.25, "conflitos": 0, "score_delta": 0}
        self.assertEqual(adaptar_dificuldade({**turno, "nivel": 1})["perfil"], "Iniciante")
        self.assertEqual(adaptar_dificuldade({**turno, "nivel": 3})["perfil"], "Avançado")

    def test_dificuldade_cresce(self):
        a, b, c = (PARAMETROS[p] for p in ("Iniciante", "Intermédio", "Avançado"))
        for x, y in ((a, b), (b, c)):
            self.assertLess(x["num_voos"], y["num_voos"])
            self.assertLess(x["prob_tempestade"], y["prob_tempestade"])
            self.assertGreater(x["intervalo_chegadas_s"], y["intervalo_chegadas_s"])
            self.assertGreater(x["combustivel_min"], y["combustivel_min"])

    def test_recusa_dados_invalidos(self):
        for mau in ((85, 0, 0), (0.8, -1, 0), (0.8, 1.5, 0), (0.8, 0, None)):
            with self.subTest(mau), self.assertRaises(ValueError):
                self.perfil(*mau)


if __name__ == "__main__":
    unittest.main()
