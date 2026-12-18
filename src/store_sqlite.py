"""Almacenamiento local JSON clave-valor para el Store del piloto sintético."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

STORE_PATH = Path(__file__).resolve().parents[1] / "data" / "store_operativo.sqlite3"

def codificar_namespace(namespace):
    if not isinstance(namespace, tuple) or any(not isinstance(x, str) or not x for x in namespace):
        raise ValueError("Namespace inválido")
    return json.dumps(namespace, ensure_ascii=False, separators=(",", ":"))

@contextmanager
def conexion(ruta=STORE_PATH, *, existente=False):
    ruta = Path(ruta)
    if existente and not ruta.is_file():
        raise FileNotFoundError("Store no creado")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(ruta), timeout=10)
    c.row_factory = sqlite3.Row
    try:
        with c:
            c.execute("""CREATE TABLE IF NOT EXISTS elementos (
                namespace TEXT NOT NULL, clave TEXT NOT NULL, valor TEXT NOT NULL,
                creado TEXT NOT NULL, actualizado TEXT NOT NULL,
                PRIMARY KEY(namespace, clave)
            )""")
            yield c
    finally:
        c.close()

def _registro(fila):
    if fila is None:
        return None
    return dict(
        namespace=tuple(json.loads(fila["namespace"])),
        key=fila["clave"], value=json.loads(fila["valor"]),
        created_at=datetime.fromisoformat(fila["creado"]),
        updated_at=datetime.fromisoformat(fila["actualizado"]),
    )

def obtener(c, namespace, clave):
    f = c.execute("SELECT * FROM elementos WHERE namespace=? AND clave=?",
                  (codificar_namespace(namespace), clave)).fetchone()
    return _registro(f)

def guardar(c, namespace, clave, valor):
    ns = codificar_namespace(namespace)
    if not isinstance(clave, str) or not clave:
        raise ValueError("Clave inválida")
    if valor is None:
        c.execute("DELETE FROM elementos WHERE namespace=? AND clave=?", (ns, clave))
        return
    if not isinstance(valor, dict):
        raise ValueError("El valor debe ser un diccionario JSON")
    ahora = datetime.now(timezone.utc).isoformat()
    dato = json.dumps(valor, ensure_ascii=False, allow_nan=False)
    c.execute("""INSERT INTO elementos(namespace, clave, valor, creado, actualizado)
        VALUES(?,?,?,?,?) ON CONFLICT(namespace, clave) DO UPDATE SET
        valor=excluded.valor, actualizado=excluded.actualizado""", (ns, clave, dato, ahora, ahora))

def buscar(c, prefijo, *, limit=10, offset=0):
    if type(limit) is not int or type(offset) is not int or limit < 0 or offset < 0:
        raise ValueError("Paginación inválida")
    ns = codificar_namespace(prefijo)
    # Política del piloto: búsqueda por prefijo de namespace, no por vectores.
    if not prefijo:
        filas = c.execute(
            "SELECT * FROM elementos ORDER BY actualizado DESC, clave LIMIT ? OFFSET ?",
            (limit, offset)
        ).fetchall()
    else:
        inicio = ns[:-1] + ","
        filas = c.execute(
            """SELECT * FROM elementos WHERE namespace=? OR substr(namespace,1,?)=?
               ORDER BY actualizado DESC, clave LIMIT ? OFFSET ?""",
            (ns, len(inicio), inicio, limit, offset)
        ).fetchall()
    return [_registro(f) for f in filas]
