"""Inicializa únicamente el catálogo sintético del piloto."""
from src.inventario import DB_PATH, DISPOSITIVOS_DEMO, inicializar_bd, consultar_dispositivo, consultar_politica

if __name__ == "__main__":
    inicializar_bd()
    print("Catálogo sintético SQLite:")
    for id_dispositivo, _, _ in DISPOSITIVOS_DEMO:
        print(consultar_dispositivo(DB_PATH, id_dispositivo))
    print("Política interna de demostración:", consultar_politica(DB_PATH))
    print("[OK] data/inventario_demo.sqlite3")
