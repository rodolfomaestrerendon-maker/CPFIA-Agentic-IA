"""Registros de contexto operativo sintético, nunca decisiones de autorización."""
import re

ESTADOS_ADMITIDOS = {
    "PENDIENTE_APROBACION": "ALTA_Y_ACTIVACION",
    "APROBADA_SIMULACION": "ALTA_Y_ACTIVACION",
    "RECHAZADA_SIMULACION": "ALTA_Y_ACTIVACION",
    "CONSULTA_TECNICA_PENDIENTE": "CONSULTA_TECNICA",
    "CONSULTA_TECNICA_REFERENCIAS": "CONSULTA_TECNICA",
}
LIMITE_PREVIAS = 5

def namespace_dispositivo(id_dispositivo):
    if not isinstance(id_dispositivo, str) or not re.fullmatch(r"[0-9]{4}", id_dispositivo):
        raise ValueError("ID sintético inválido")
    return ("iecg", "operaciones_demo", id_dispositivo)

def registrar_evento(store, estado):
    if ESTADOS_ADMITIDOS.get(estado.get("estado")) != estado.get("categoria") or estado.get("estado") not in ESTADOS_ADMITIDOS:
        return {"memoria_largo_plazo_estado": "NO_APLICA", "memorias_previas": [],
                "memorias_previas_recuperadas": 0}
    if store is None:
        return {"memoria_largo_plazo_estado": "NO_CONFIGURADA", "memorias_previas": [],
                "memorias_previas_recuperadas": 0}
    ns = namespace_dispositivo(estado["id_dispositivo"])
    clave = estado["solicitud_id"]
    if not re.fullmatch(r"[0-9a-f]{32}", clave):
        # Las pruebas históricas del grafo pueden usar DEMO con store=None.
        raise ValueError("Identificador de solicitud inválido")
    resumen = {"categoria": estado["categoria"], "estado": estado["estado"]}
    # No transmitir comentarios, credenciales, respuestas del modelo o inventarios al Store.
    anterior = store.get(ns, clave)
    if anterior is not None and anterior.value != resumen:
        raise ValueError("Colisión de clave con contenido distinto")
    previas = []
    for item in store.search(ns, limit=LIMITE_PREVIAS + 1):
        if item.key == clave:
            continue
        valor = item.value
        if ESTADOS_ADMITIDOS.get(valor.get("estado")) == valor.get("categoria") and valor.get("estado") in ESTADOS_ADMITIDOS:
            previas.append({"thread_id": item.key, "categoria": valor["categoria"], "estado": valor["estado"]})
        if len(previas) == LIMITE_PREVIAS:
            break
    if anterior is None:
        store.put(ns, clave, resumen)
    return {
        "memoria_largo_plazo_estado": "REGISTRADA" if anterior is None else "YA_REGISTRADA",
        "memorias_previas": previas,
        "memorias_previas_recuperadas": len(previas),
    }
