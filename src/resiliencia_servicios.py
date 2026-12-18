"""Controles de invocaciones externas y trazabilidad acotada del piloto iECG."""
from time import perf_counter
from src.servicios_externos import (
    MCP_NOMBRE, REST_NOMBRE, ERRORES_MCP, ERRORES_REST,
    resumen_mcp, resumen_rest, concluir_servicios,
)

MAX_INVOCACIONES = 2
PERMITIDAS = (MCP_NOMBRE, REST_NOMBRE)
PLANES = ((MCP_NOMBRE,), (REST_NOMBRE,), PERMITIDAS)
EXITO = {MCP_NOMBRE: "MCP_CONSULTA_OK", REST_NOMBRE: "REST_CONSULTA_OK"}
INVALIDA = {MCP_NOMBRE: "RESPUESTA_MCP_INVALIDA", REST_NOMBRE: "RESPUESTA_REST_INVALIDA"}
ERRORES = {
    MCP_NOMBRE: ERRORES_MCP | {"ERROR_CONEXION_MCP", "TIEMPO_AGOTADO_MCP", "MCP_RESPUESTA_SIN_ENLACES", INVALIDA[MCP_NOMBRE]},
    REST_NOMBRE: ERRORES_REST | {INVALIDA[REST_NOMBRE]},
}
NO_AUTORIZADA = "EJECUCION_EXTERNA_NO_AUTORIZADA"


def verificar_invocacion(plan_actual, plan_guardado, llamadas, nombre):
    """Comprueba plan entero, orden y presupuesto; no admite nombres o argumentos libres."""
    if (not isinstance(plan_actual, tuple) or plan_actual not in PLANES
            or not isinstance(plan_guardado, list) or tuple(plan_guardado) != plan_actual
            or not isinstance(llamadas, list) or len(llamadas) >= MAX_INVOCACIONES
            or tuple(llamadas) != plan_actual[:len(llamadas)]
            or len(llamadas) >= len(plan_actual) or nombre != plan_actual[len(llamadas)]):
        return False
    return True


def depurar_resultado(nombre, resultado):
    """Vuelve a validar la proyección de la herramienta antes del checkpoint."""
    if nombre not in PERMITIDAS:
        return {"estado": NO_AUTORIZADA}
    if not isinstance(resultado, dict) or not isinstance(resultado.get("estado"), str):
        return {"estado": INVALIDA[nombre]}
    codigo = resultado["estado"]
    if codigo == EXITO[nombre]:
        if nombre == MCP_NOMBRE:
            return resumen_mcp({
                "estado": codigo, "conexion_mcp": resultado.get("conexion_mcp"),
                "version_protocolo": resultado.get("version_protocolo"),
                "herramienta_llamada": resultado.get("herramienta_remota"),
                "tema": "red_windows", "referencias": resultado.get("referencias"),
            })
        return resumen_rest({
            "estado": codigo, "conexion_rest": resultado.get("conexion_rest"),
            "codigo_http": resultado.get("codigo_http"), "metodo_http": resultado.get("metodo_http"),
            "herramienta_llamada": REST_NOMBRE, "repositorio_autorizado": "openvino_genai",
            "metadatos": resultado.get("metadatos"),
        })
    if codigo not in ERRORES[nombre] and codigo != NO_AUTORIZADA:
        return {"estado": INVALIDA[nombre]}
    salida = {"estado": codigo}
    http = resultado.get("codigo_http")
    if nombre == REST_NOMBRE and type(http) is int and 100 <= http <= 599:
        salida["codigo_http"] = http
    return salida


def clasificar_resultado(nombre, codigo):
    if codigo == EXITO.get(nombre):
        return "OK"
    if codigo in {"LIMITE_API_REST"}:
        return "LIMITE_USO"
    if codigo in {"TIEMPO_AGOTADO_REST", "TIEMPO_AGOTADO_MCP"}:
        return "TIEMPO_ESPERA"
    if codigo in {"ERROR_CONEXION_MCP", "ERROR_CONEXION_REST", "SERVICIO_REST_NO_DISPONIBLE"}:
        return "DISPONIBILIDAD"
    if codigo in {NO_AUTORIZADA, "TEMA_NO_AUTORIZADO", "REPOSITORIO_NO_AUTORIZADO",
                  "REDIRECCION_REST_NO_PERMITIDA", "ACCESO_REST_DENEGADO"}:
        return "SEGURIDAD"
    if codigo in {"RESPUESTA_MCP_INVALIDA", "RESPUESTA_REST_INVALIDA", "MCP_RESPUESTA_SIN_ENLACES",
                  "RESPUESTA_REST_NO_JSON", "RESPUESTA_REST_INCOMPATIBLE", "RESPUESTA_REST_EXCEDE_LIMITE",
                  "ESQUEMA_MCP_INCOMPATIBLE", "CATALOGO_MCP_INCOMPATIBLE", "HERRAMIENTA_MCP_NO_DISPONIBLE"}:
        return "CONTRATO_RESPUESTA"
    return "ERROR_SERVICIO"


def invocar_con_auditoria(herramienta, argumentos, campo, error, *, autorizada):
    """Una invocación como máximo, sin reintento. Captura solo metadatos permitidos."""
    nombre = herramienta.name
    inicio = perf_counter()
    if autorizada and nombre in PERMITIDAS:
        try:
            fijos = {"tema": "red_windows"} if nombre == MCP_NOMBRE else {"repositorio": "openvino_genai"}
            if argumentos != fijos:
                autorizada = False
                resultado = {"estado": NO_AUTORIZADA}
            else:
                resultado = herramienta.invoke(fijos)
        except Exception:
            resultado = {"estado": error}
    else:
        autorizada = False
        resultado = {"estado": NO_AUTORIZADA}
    resultado = depurar_resultado(nombre, resultado)
    desempeno = round(max(0.0, perf_counter() - inicio), 3)
    codigo = resultado["estado"]
    auditoria = {"herramienta": nombre if nombre in PERMITIDAS else "NO_PERMITIDA",
                 "estado": codigo, "tipo_resultado": clasificar_resultado(nombre, codigo),
                 "invocaciones": 1 if autorizada else 0, "reintentos": 0, "duracion_s": desempeno}
    return {campo: resultado}, auditoria


def finalizar_con_auditoria(plan, llamadas, auditoria, mcp, rest):
    """Solo afirma éxito si los resultados y la traza corresponden al plan."""
    cambios = concluir_servicios(plan, mcp, rest)
    trazas = auditoria if isinstance(auditoria, list) else []
    resultados = {MCP_NOMBRE: mcp, REST_NOMBRE: rest}
    traza_valida = (
        isinstance(plan, list) and tuple(plan) in PLANES
        and llamadas == plan and len(trazas) == len(plan)
        and all(isinstance(a, dict) and a.get("herramienta") == nombre
                and a.get("invocaciones") == 1 and a.get("reintentos") == 0
                and isinstance(resultados.get(nombre), dict)
                and a.get("estado") == resultados[nombre].get("estado")
                for a, nombre in zip(trazas, plan))
    )
    if not traza_valida:
        cambios = {"estado": "CONSULTA_TECNICA_PENDIENTE", "estado_servicios_externos": "ERROR",
                   "motivos": ["TRAZA_EXTERNA_INCONSISTENTE_DERIVAR_SOPORTE"]}
    cambios["traza_externa_verificada"] = traza_valida
    return cambios
