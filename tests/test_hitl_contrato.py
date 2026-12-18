from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from src.hitl import (
    HERRAMIENTAS, solicitud_aprobable, construir_interrupcion,
    aplicar_decision, verificar_pausa, reanudar_hilo, iniciar_hilo_hitl
)
HILO = "a" * 32

def datos(**kw):
    base = dict(solicitud_id=HILO, id_dispositivo="1045",
                estado="PENDIENTE_APROBACION", categoria="ALTA_Y_ACTIVACION",
                elegible_tecnica=True, elegible_alta=False, error_operacion=None,
                herramientas_llamadas=list(HERRAMIENTAS), decision_humana="PENDIENTE")
    base.update(kw)
    return base

def snapshot(e=None, next=("solicitar_aprobacion",), payload=None):
    e = datos() if e is None else e
    payload = construir_interrupcion(datos()) if payload is None else payload
    return SimpleNamespace(values=e, next=next, tasks=[
        SimpleNamespace(name="solicitar_aprobacion", interrupts=[SimpleNamespace(value=payload)])
    ])

class TestHitlContrato(unittest.TestCase):
    def test_pendiente_elegible(self):
        self.assertTrue(solicitud_aprobable(datos()))

    def test_aprobacion_simulada_no_autoriza_real(self):
        r = aplicar_decision(datos(), "APROBAR")
        self.assertEqual(r["estado"], "APROBADA_SIMULACION")
        self.assertTrue(r["aprobacion_simulada"])
        self.assertFalse(r["elegible_alta"])

    def test_rechazo(self):
        r = aplicar_decision(datos(), "RECHAZAR")
        self.assertEqual(r["estado"], "RECHAZADA_SIMULACION")
        self.assertFalse(r["aprobacion_simulada"])
        self.assertFalse(r["elegible_alta"])

    def test_no_elegible(self):
        for e in (datos(elegible_tecnica=False), datos(error_operacion="ERROR"),
                  datos(herramientas_llamadas=[]), datos(estado="REVISION_MANUAL")):
            self.assertEqual(aplicar_decision(e, "APROBAR")["estado"], "REVISION_MANUAL")

    def test_decision_invalida(self):
        for d in (True, "si", None, {"decision": "APROBAR"}):
            self.assertFalse(aplicar_decision(datos(), d)["aprobacion_simulada"])

    def test_payload_minimo(self):
        p = construir_interrupcion(datos())
        self.assertEqual(p["thread_id"], HILO)
        self.assertEqual(p["opciones"], ["APROBAR", "RECHAZAR"])
        self.assertNotIn("comentario_sintetico", p)

    def test_pausa_real(self):
        self.assertEqual(verificar_pausa(snapshot(), HILO)["thread_id"], HILO)

    def test_finalizado_no_se_reanuda(self):
        g = Mock()
        g.get_state.return_value = snapshot(next=())
        with self.assertRaises(ValueError):
            reanudar_hilo(g, HILO, "APROBAR")
        g.invoke.assert_not_called()

    def test_payload_otro_hilo(self):
        p = construir_interrupcion(datos())
        p["thread_id"] = "b" * 32
        with self.assertRaises(ValueError):
            verificar_pausa(snapshot(payload=p), HILO)

    def test_sin_interrupt(self):
        s = snapshot()
        s.tasks = []
        with self.assertRaises(ValueError):
            verificar_pausa(s, HILO)

    def test_decision_invalida_no_invoca(self):
        g = Mock()
        with self.assertRaises(ValueError):
            reanudar_hilo(g, HILO, "si")
        g.invoke.assert_not_called()

    def test_nuevo_hilo_no_reutiliza(self):
        g, saver = Mock(), Mock()
        saver.get_tuple.return_value = object()
        with self.assertRaises(ValueError):
            iniciar_hilo_hitl(g, saver, datos(), HILO)
        g.invoke.assert_not_called()
