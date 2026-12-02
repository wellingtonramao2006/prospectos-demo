import tempfile
import unittest
from pathlib import Path

import db
from app import create_app


class DemoTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original = db.CAMINHO_BANCO
        db.CAMINHO_BANCO = Path(self.temp.name) / "leads.db"
        self.client = create_app().test_client()
        self.dados = {
            "nome": "Oficina Exemplo",
            "cidade": "Cidade de Teste",
            "origem": "Fonte fictícia",
            "evidencia": "Exemplo sintético para o teste local."
        }

    def tearDown(self):
        db.CAMINHO_BANCO = self.original
        self.temp.cleanup()

    def test_cadastro_validacao_e_duplicidade(self):
        self.assertEqual(self.client.post("/api/leads/manual", json={}).status_code, 400)
        feito = self.client.post("/api/leads/manual", json=self.dados)
        self.assertEqual(feito.status_code, 201)
        self.assertEqual(self.client.post("/api/leads/manual", json=self.dados).status_code, 409)
        self.assertEqual(self.client.get("/api/leads").status_code, 200)
        self.assertEqual(self.client.get("/api/metricas").status_code, 200)

    def test_entrega_e_pdf_local(self):
        lead = self.client.post("/api/leads/manual", json=self.dados).get_json()["place_id"]
        base = f"/api/leads/{lead}"
        nao_fechado = self.client.post(base + "/entrega", json={"entregue": True})
        self.assertIn(nao_fechado.status_code, (400, 409))
        self.assertEqual(self.client.post(base + "/status", json={"status": "fechou"}).status_code, 200)
        entregue = self.client.post(base + "/entrega", json={"entregue": True})
        self.assertEqual(entregue.status_code, 200)
        self.assertTrue(entregue.get_json()["entregue_em"])
        pdf = self.client.get(base + "/diagnostico.pdf")
        self.assertEqual(pdf.status_code, 200)
        self.assertTrue(pdf.data.startswith(b"%PDF"))
        csv = self.client.get("/api/exportar")
        self.assertEqual(csv.status_code, 200)
        self.assertIn("Oficina Exemplo", csv.get_data(as_text=True))
        self.assertEqual(self.client.post("/api/buscar", json={}).status_code, 405)
