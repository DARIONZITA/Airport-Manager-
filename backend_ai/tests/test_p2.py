"""Testes do CSP, dos agentes, do duelo e dos endpoints (P2.1 a P2.8)."""
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from engines import csp_engine
from engines.agents_engine import AgenteA, AgenteB, rota_taxi
from engines.mirror_sim import Simulacao, carregar_layout, cenario

LAYOUT = carregar_layout()
TEMPESTADE = {"vento_kmh": 52, "chuva": "forte"}


def voo(vid, classe="M", combustivel=25, prioridade="Regular"):
    return {"id": vid, "classe": classe, "combustivel": combustivel, "prioridade": prioridade}


def resolver(*voos, **extra):
    return csp_engine.resolver({"voos": list(voos), **extra}, LAYOUT)


def sem_sobreposicao(plano, recurso, duracao):
    por_recurso = {}
    for a in plano["assignments"]:
        por_recurso.setdefault(a[recurso], []).append(a["inicio_s"])
    return all(b - a >= duracao - 1e-6
               for t in por_recurso.values() for a, b in zip(sorted(t), sorted(t)[1:]))


class TestCSP(unittest.TestCase):
    def test_sem_conflitos_de_pista_nem_portao(self):
        plano = resolver(*[voo(f"V{i}", "SML"[i % 3], 40) for i in range(9)])
        self.assertEqual(plano["conflicts"], [])
        self.assertTrue(sem_sobreposicao(plano, "pista", 5.5))
        self.assertTrue(sem_sobreposicao(plano, "portao", 26))

    def test_classe_L(self):
        a = resolver(voo("X", "L"))["assignments"][0]
        self.assertEqual(a["pista"], "RWY-09L")
        self.assertIn(a["portao"], ("G1", "G2"))

    def test_emergencia_primeiro(self):
        plano = resolver(voo("N", "L"), voo("E", "L", 12, "Emergência"))
        self.assertEqual(plano["assignments"][0]["voo"], "E")

    def test_tempestade_so_usa_09L(self):
        plano = resolver(voo("A"), voo("B"), clima=TEMPESTADE)
        self.assertEqual({a["pista"] for a in plano["assignments"]}, {"RWY-09L"})
        self.assertTrue(sem_sobreposicao(plano, "pista", 7.5))

    def test_desligar_separacao(self):
        plano = resolver(voo("A", "L"), voo("B", "L"), restricoes={"separacao": False})
        self.assertEqual([a["inicio_s"] for a in plano["assignments"]], [0, 0])

    def test_desligar_classe(self):
        ocupados = {g: 100 for g in ("G1", "G2")}
        self.assertEqual(resolver(voo("X", "L"), portoes_livres_em_s=ocupados)["status"], "INFEASIBLE")
        plano = resolver(voo("X", "L"), portoes_livres_em_s=ocupados, restricoes={"classe": False})
        self.assertEqual(len(plano["assignments"]), 1)


class TestAgentes(unittest.TestCase):
    def test_rota_evita_aresta_bloqueada(self):
        rota = rota_taxi(LAYOUT, "RWY-09L", "G1", bloqueadas=[("A_G3", "A_G4")])
        self.assertEqual((rota[0], rota[-1]), ("R09_E", "G1"))
        self.assertNotIn(("A_G4", "A_G3"), list(zip(rota, rota[1:])))

    def test_A_prioriza_e_B_nao(self):
        estado = {"voos": [voo("N", "L"), voo("E", "L", 12, "Emergência")]}
        self.assertEqual(AgenteA(LAYOUT).decidir(estado)["voo"], "E")
        self.assertEqual(AgenteB(LAYOUT).decidir(estado)["voo"], "N")

    def test_nivel_1_sem_desvios(self):
        sim = Simulacao(LAYOUT, AgenteA(LAYOUT), cenario(1))
        while not sim.terminado:
            sim.avancar(1.0)
        self.assertEqual((sim.desviados, sim.concluidos, sim.falhou), (0, 7, False))


class TestEndpoints(unittest.TestCase):
    def test_endpoints(self):
        try:
            from fastapi import FastAPI
            from fastapi.testclient import TestClient
            from routes_p2 import router
        except (ImportError, RuntimeError) as erro:
            self.skipTest(str(erro))
        app = FastAPI()
        app.include_router(router)
        c = TestClient(app)
        self.assertEqual(c.post("/api/evaluate-rules", json={"clima": TEMPESTADE}).json()
                         ["pistas_interditadas"], ["RWY-27R"])
        self.assertIn(c.post("/api/schedule", json={"voos": [voo("A")]}).json()["status"],
                      ("OPTIMAL", "FEASIBLE"))
        self.assertEqual(c.post("/api/schedule", json={"voos": [{}]}).status_code, 422)
        c.post("/api/mirror/reset", json={"voos": cenario(1), "demo": True})
        r = c.post("/api/mirror/step", json={"dt": 5}).json()
        self.assertEqual(set(r), {"A", "B"})
        self.assertGreater(r["A"]["score"], 0)


if __name__ == "__main__":
    unittest.main()
