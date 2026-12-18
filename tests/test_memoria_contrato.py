"""Contratos de memoria con objetos simulados; no requieren LangGraph."""
from types import SimpleNamespace
from unittest.mock import Mock
import unittest
from src.memoria import configurar_hilo, leer_estado, leer_historial, ejecutar_nuevo_hilo

ID = "a" * 32
CONFIG = configurar_hilo(ID)

def snapshot(valores, nodos=(), cid="checkpoint-demo", paso=1):
    return SimpleNamespace(
        values=valores, next=nodos,
        config={"configurable": {"thread_id": ID, "checkpoint_id": cid}},
        metadata={"step": paso},
    )

class TestMemoriaContrato(unittest.TestCase):
    def test_configuracion_hilo(self):
        self.assertEqual(CONFIG, {"configurable": {"thread_id": ID}})

    def test_hilo_invalido(self):
        for valor in ("", "../archivo", "short", None):
            with self.assertRaises(ValueError):
                configurar_hilo(valor)

    def test_lectura_no_invoca(self):
        g = Mock()
        g.get_state.return_value = snapshot({"solicitud_id": ID, "estado": "REVISION_MANUAL"})
        r = leer_estado(g, ID)
        self.assertTrue(r["grafo_finalizado"])
        self.assertEqual(r["estado_recuperado"]["estado"], "REVISION_MANUAL")
        g.invoke.assert_not_called()

    def test_hilo_ausente(self):
        g = Mock()
        g.get_state.return_value = snapshot({})
        with self.assertRaises(LookupError):
            leer_estado(g, ID)

    def test_historial_cronologico(self):
        g = Mock()
        g.get_state.return_value = snapshot({"solicitud_id": ID, "estado": "REVISION_MANUAL"})
        g.get_state_history.return_value = [
            snapshot({"solicitud_id": ID, "estado": "REVISION_MANUAL"}, paso=1),
            snapshot({"solicitud_id": ID, "estado": "RECIBIDA"}, ("validar_requisitos",), paso=0),
        ]
        self.assertEqual([x["paso"] for x in leer_historial(g, ID)], [0, 1])

    def test_rechaza_reutilizacion(self):
        g, saver = Mock(), Mock()
        saver.get_tuple.return_value = object()
        with self.assertRaises(ValueError):
            ejecutar_nuevo_hilo(g, saver, {"solicitud_id": ID}, ID)
        g.invoke.assert_not_called()

    def test_verifica_checkpoint(self):
        g, saver = Mock(), Mock()
        saver.get_tuple.return_value = None
        resultado = {"solicitud_id": ID, "estado": "REVISION_MANUAL"}
        g.invoke.return_value = resultado
        g.get_state.return_value = snapshot(resultado)
        g.get_state_history.return_value = [snapshot(resultado)]
        r, m = ejecutar_nuevo_hilo(g, saver, {"solicitud_id": ID}, ID)
        self.assertEqual(r, resultado)
        self.assertEqual(m["checkpoints_guardados"], 1)
        self.assertTrue(m["memoria_persistida"])
