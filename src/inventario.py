"""Inventario y políticas internas sintéticas; las consultas son de solo lectura."""
from contextlib import closing
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "inventario_demo.sqlite3"

# Fixtures académicos, NO datos del inventario real de Biomedixt.
DISPOSITIVOS_DEMO = (
    ("1045", 1, 3),
    ("1046", 1, 2),
    ("1047", 0, 2),
)
POLITICA_DEMO = ("DEMO-U3-v1", 4, 8)

def inicializar_bd(ruta: Path = DB_PATH) -> None:
    """Crea el catálogo de demostración de forma idempotente, sin borrar registros."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(ruta)) as con, con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS inventario (
                id_dispositivo TEXT PRIMARY KEY CHECK (
                    length(id_dispositivo) = 4 AND id_dispositivo NOT GLOB '*[^0-9]*'
                ),
                vigente INTEGER NOT NULL CHECK (vigente IN (0, 1)),
                max_perfiles INTEGER NOT NULL CHECK (max_perfiles >= 1)
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS politicas (
                version TEXT PRIMARY KEY,
                longitud_id INTEGER NOT NULL,
                longitud_minima_clave INTEGER NOT NULL
            )
        """)
        con.executemany("INSERT OR IGNORE INTO inventario VALUES (?, ?, ?)", DISPOSITIVOS_DEMO)
        con.execute("INSERT OR IGNORE INTO politicas VALUES (?, ?, ?)", POLITICA_DEMO)

def abrir_lectura(ruta: Path):
    # SQLite no puede crear/escribir en la BD desde las herramientas de consulta.
    return sqlite3.connect(ruta.resolve().as_uri() + "?mode=ro", uri=True)

def consultar_dispositivo(ruta: Path, id_dispositivo: str) -> dict:
    with closing(abrir_lectura(ruta)) as con:
        fila = con.execute(
            "SELECT id_dispositivo, vigente, max_perfiles FROM inventario WHERE id_dispositivo = ?",
            (id_dispositivo,),
        ).fetchone()
    if fila is None:
        return {"id_dispositivo": id_dispositivo, "registrado": False,
                "vigente": False, "max_perfiles": 0}
    identificador, vigente, limite = fila
    if vigente not in (0, 1) or not isinstance(limite, int) or limite < 1:
        raise ValueError("INVENTARIO_INCONSISTENTE")
    return {"id_dispositivo": identificador, "registrado": True,
            "vigente": bool(vigente), "max_perfiles": limite}

def consultar_politica(ruta: Path) -> dict:
    with closing(abrir_lectura(ruta)) as con:
        fila = con.execute(
            "SELECT version, longitud_id, longitud_minima_clave FROM politicas WHERE version = ?",
            (POLITICA_DEMO[0],),
        ).fetchone()
    if fila is None:
        raise ValueError("POLITICA_NO_DISPONIBLE")
    return dict(zip(("version", "longitud_id", "longitud_minima_clave"), fila))
