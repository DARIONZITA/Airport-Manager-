"""Testes da ligação da Pessoa 3 ao servidor: endpoints, registo e chegadas espaçadas."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fastapi.testclient import TestClient

from backend_ai.engines import mirror_sim, ml_service
from backend_ai.main import app


class TestApiMl(unittest.TestCase):
    def setUp(self):
        self.c = TestClient(app)
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.registo = Path(pasta.name) / "logs" / "partidas.csv"
        p = mock.patch.object(ml_service, "REGISTO_PARTIDAS", self.registo)
        p.start()
        self.addCleanup(p.stop)

    def test_prever_atraso(self):
        r = self.c.post("/api/predict-delay", json={
            "hora_dia": 18, "classe_aeronave": "L", "codigo_clima": 3, "vento_kmh": 52,
            "ocupacao_pistas": 2, "ocupacao_portoes": 5, "atraso_voo_anterior": 10}).json()
        self.assertEqual(r["risco"], "Alto")
        self.assertIn("clima é tempestade", r["fatores_principais"])

    def test_jogadores_diferentes_recebem_niveis_diferentes(self):
        def turno(p, c, d):
            return self.c.post("/api/adapt-difficulty", json={
                "pontualidade": p, "conflitos": c, "score_delta": d, "nivel_actual": 3}).json()
        fraco, forte = turno(0.1, 6, -500), turno(1.0, 0, 200)
        self.assertEqual((fraco["perfil"], forte["perfil"]), ("Iniciante", "Avançado"))
        self.assertLess(fraco["voos_turno"], forte["voos_turno"])
        self.assertGreater(fraco["intervalo_chegadas_s"], forte["intervalo_chegadas_s"])
        with self.registo.open(encoding="utf-8") as f:
            self.assertEqual([x["perfil"] for x in csv.DictReader(f)], ["Iniciante", "Avançado"])

    def test_metricas_tem_a_chave_que_o_jogo_le(self):
        r = self.c.get("/api/ml-metrics").json()
        self.assertGreater(r["classificacao"]["f1_score"], 0)


class TestChegadas(unittest.TestCase):
    def passo(self, tick, voos=()):
        r = TestClient(app).post("/api/mirror/step", json={
            "tick": tick, "seed": 987654, "level": 2, "new_flights": list(voos)})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["agente_a"]

    def test_voo_so_aparece_a_sua_hora_e_repetir_nao_duplica(self):
        voos = [{"id": "A1", "class": "S", "fuel": 20, "chega_em_s": 0},
                {"id": "A2", "class": "S", "fuel": 20, "chega_em_s": 10}]
        self.assertEqual(self.passo(0, voos)["avioes_no_radar"], 1)
        self.assertEqual(self.passo(5, voos)["score"], 100)      # só o A1 foi atendido
        fim = self.passo(35, voos)
        self.assertEqual(fim["score"], 500)                       # 2x(100+50) e bónus
        self.assertEqual(self.passo(60)["score"], 500)            # o bónus só conta uma vez
        self.assertLess(fim["atraso_medio"], 2)                   # espera desde a chegada

    def test_espera_conta_desde_a_chegada(self):
        layout = mirror_sim.carregar_layout()
        sim = mirror_sim.Simulacao(layout, mirror_sim.AgenteB(layout),
                                   mirror_sim.cenario(1, 1, intervalo_s=20))
        while not sim.terminado:
            sim.avancar(1.0)
        self.assertLess(max(sim.esperas), 3)


if __name__ == "__main__":
    unittest.main()
