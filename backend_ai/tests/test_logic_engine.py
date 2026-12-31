"""Testes do motor de regras lógicas (P2.5 e P2.6)."""
import json
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND.parent))
from backend_ai.engines.logic_engine import avaliar_regras

LAYOUT = json.loads((BACKEND.parent / "shared" / "airport_layout.json").read_text(encoding="utf-8"))


def voo(**extra):
    return {"id": "TP150", "classe": "M", "combustivel_min": 30, **extra}


class TestRegras(unittest.TestCase):
    def avaliar(self, desactivadas=(), **estado):
        return avaliar_regras(estado, LAYOUT, desactivadas)

    def test_dia_calmo_nao_dispara_nada(self):
        r = self.avaliar(voos=[voo()])
        self.assertEqual(r["regras_disparadas"], [])
        self.assertEqual(r["separacao_slots"], 2)

    def test_r1_encadeia_ate_ao_voo(self):
        r = self.avaliar(clima={"vento_kmh": 52}, voos=[voo()])
        self.assertEqual(r["pistas_interditadas"], ["RWY-27R"])
        self.assertEqual(r["pistas_proibidas"], {"TP150": ["RWY-27R"]})
        self.assertTrue(any("R1v" in p and "R1:" in p for p in r["prova"]))

    def test_r1_limite_exacto_nao_dispara(self):
        self.assertEqual(self.avaliar(clima={"vento_kmh": 45})["pistas_interditadas"], [])

    def test_r1_desligada_no_f1(self):
        r = self.avaliar({"R1"}, clima={"vento_kmh": 52}, voos=[voo()])
        self.assertEqual(r["pistas_interditadas"], [])

    def test_r2_chuva_ou_visibilidade(self):
        self.assertEqual(self.avaliar(clima={"chuva": "forte"})["separacao_slots"], 3)
        self.assertEqual(self.avaliar(clima={"visibilidade_m": 800})["separacao_slots"], 3)

    def test_r3_e_r4(self):
        r = self.avaliar(voos=[voo(classe="L", combustivel_min=12)])
        self.assertEqual(r["prioridades"], {"TP150": "CRITICA"})
        self.assertEqual(r["pistas_proibidas"], {"TP150": ["RWY-27R"]})

    def test_r5(self):
        r = self.avaliar(segmentos={"A-B": 2, "B-C": 1})
        self.assertEqual(r["penalizacoes"], {"A-B": 50})

    def test_r6(self):
        r = self.avaliar(voos=[voo(atraso_ml_min=25, portao="G1")], portoes_ocupados=["G1"])
        self.assertEqual(r["reorganizar"], ["TP150"])


if __name__ == "__main__":
    unittest.main()
