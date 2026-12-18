"""Pruebas de persistencia SQLite y lógica operativa sin LangGraph ejecutable."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from src.store_sqlite import conexion, obtener, guardar, buscar
from src.memoria_operativa import registrar_evento, namespace_dispositivo

A = "a" * 32
B = "b" * 32
NS = namespace_dispositivo("1045")
RESUMEN = {"categoria": "ALTA_Y_ACTIVACION", "estado": "PENDIENTE_APROBACION"}

class StoreSimulado:
    def __init__(self):
        self.datos = {}
    def get(self, ns, key):
        return self.datos.get((ns, key))
    def search(self, ns, limit=10):
        return [item for (n, _), item in self.datos.items() if n[:len(ns)] == ns][:limit]
    def put(self, ns, key, value):
        self.datos[(ns, key)] = SimpleNamespace(key=key, value=value)

class TestStoreSQLite(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ruta = Path(self.tmp.name) / "store.sqlite3"

    def test_persistencia_real(self):
        with conexion(self.ruta) as c:
            guardar(c, NS, A, RESUMEN)
        with conexion(self.ruta, existente=True) as c:
            self.assertEqual(obtener(c, NS, A)["value"], RESUMEN)

    def test_namespace_aislado(self):
        otro = namespace_dispositivo("1046")
        with conexion(self.ruta) as c:
            guardar(c, NS, A, RESUMEN)
            guardar(c, otro, A, {"estado": "OTRO"})
            self.assertEqual(len(buscar(c, NS)), 1)
            self.assertEqual(len(buscar(c, ("iecg", "operaciones_demo"))), 2)

    def test_upsert_no_duplica(self):
        with conexion(self.ruta) as c:
            guardar(c, NS, A, RESUMEN)
            guardar(c, NS, A, RESUMEN)
            self.assertEqual(len(buscar(c, NS)), 1)

    def test_eliminar(self):
        with conexion(self.ruta) as c:
            guardar(c, NS, A, RESUMEN)
            guardar(c, NS, A, None)
            self.assertIsNone(obtener(c, NS, A))

    def test_paginacion(self):
        with conexion(self.ruta) as c:
            guardar(c, NS, A, RESUMEN)
            guardar(c, NS, B, RESUMEN)
            self.assertEqual(len(buscar(c, NS, limit=1)), 1)
            self.assertEqual(len(buscar(c, NS, limit=1, offset=1)), 1)
            self.assertEqual(len(buscar(c, NS, limit=1, offset=2)), 0)

    def test_no_crea_al_consultar_ausente(self):
        with self.assertRaises(FileNotFoundError):
            with conexion(self.ruta, existente=True):
                pass
        self.assertFalse(self.ruta.exists())

    def test_transaccion_revierte(self):
        with self.assertRaises(RuntimeError):
            with conexion(self.ruta) as c:
                guardar(c, NS, A, RESUMEN)
                raise RuntimeError("simulado")
        with conexion(self.ruta) as c:
            self.assertIsNone(obtener(c, NS, A))

class TestEventoOperativo(unittest.TestCase):
    def estado(self, hilo=A, id_dispositivo="1045", **kw):
        return dict(RESUMEN, solicitud_id=hilo, id_dispositivo=id_dispositivo,
                    elegible_alta=False, **kw)

    def test_entre_hilos(self):
        s = StoreSimulado()
        r1 = registrar_evento(s, self.estado(A))
        r2 = registrar_evento(s, self.estado(B))
        self.assertEqual(r1["memorias_previas_recuperadas"], 0)
        self.assertEqual(r2["memorias_previas"][0]["thread_id"], A)
        self.assertNotIn("elegible_alta", r2)

    def test_entre_dispositivos(self):
        s = StoreSimulado()
        registrar_evento(s, self.estado(A))
        r = registrar_evento(s, self.estado(B, "1046"))
        self.assertEqual(r["memorias_previas_recuperadas"], 0)

    def test_no_persiste_campos_extras(self):
        s = StoreSimulado()
        registrar_evento(s, self.estado(comentario_sintetico="texto de prueba"))
        self.assertEqual(s.get(NS, A).value, RESUMEN)

    def test_no_duplica(self):
        s = StoreSimulado()
        registrar_evento(s, self.estado())
        r = registrar_evento(s, self.estado())
        self.assertEqual(r["memoria_largo_plazo_estado"], "YA_REGISTRADA")
        self.assertEqual(len(s.datos), 1)
        self.assertEqual(r["memorias_previas_recuperadas"], 0)

    def test_ignora_bloqueada(self):
        s = StoreSimulado()
        e = self.estado()
        e["estado"] = "BLOQUEADA_GUARDRAIL"
        self.assertEqual(registrar_evento(s, e)["memoria_largo_plazo_estado"], "NO_APLICA")
        self.assertEqual(len(s.datos), 0)

    def test_no_store(self):
        self.assertEqual(registrar_evento(None, self.estado())["memoria_largo_plazo_estado"], "NO_CONFIGURADA")
