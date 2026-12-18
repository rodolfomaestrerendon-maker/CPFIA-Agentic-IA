# iECG Agent Local — Etapa 3.6.4: herramientas externas en LangGraph

Requiere las etapas 3.6.2 y 3.6.3 ya instaladas (MCP y REST comprobados, 158 pruebas previas).
No se instalan bibliotecas nuevas. Se reemplazan main.py, src/graph.py, src/state.py,
src/schemas.py y src/memoria_operativa.py; se agregan src/servicios_externos.py, tres
solicitudes sintéticas y dos archivos de pruebas. No se reemplazan ni se eliminan bases
SQLite, modelo Qwen3, inventario, clientes MCP/REST existentes o lógica de aprobación HITL.
Antes de reemplazar archivos conserva una copia de los cinco archivos indicados fuera del
directorio del proyecto (o un commit de los archivos de código ya revisados).

## Cambios
Campo opcional tema_soporte en JSON: red_windows, openvino_genai o red_y_openvino.
El operador debe autorizar conexiones con --servicios-externos. Sin la opción, las
consultas técnicas anteriores se derivan a soporte como antes. Guardrail y Qwen local
se ejecutan antes de una ruta externa; la intención técnica debe ser explícita y
corroborada por la regla semántica. Si el modelo falla o clasifica fuera de alcance,
no se ejecuta la ruta externa. El tema debe corresponder a las palabras de la consulta.
Un tema de soporte combinado con una petición de alta se deriva a revisión manual.
Se agregan dos herramientas LangChain de esquema Pydantic estricto y nodos específicos.
El LLM clasifica; el grafo selecciona de forma determinista las herramientas permitidas.
Las únicas entradas externas son alias fijos. No se transmite el texto de la solicitud,
estado del grafo, identificador, memoria, credenciales ni el contenido remoto al LLM.
Solo se persisten referencias públicas y metadatos proyectados en el checkpointer;
el Store conserva categoría y estado. Si falla uno de los servicios solicitados,
queda estado CONSULTA_TECNICA_PENDIENTE y estado_servicios_externos PARCIAL o ERROR.
No se reintenta automáticamente. No es asesoría clínica, solución verificada de
incidentes, ni aprovisionamiento de dispositivos.

## Instalar
Extrae el ZIP directamente en C:\IA\iECG-Agent-Local manteniendo src, data y tests.
Acepta el reemplazo de los cinco archivos listados; no elimines otros.

En PowerShell:
    cd C:\IA\iECG-Agent-Local
    .\.venv\Scripts\python.exe -m pip check
    .\.venv\Scripts\python.exe -m unittest discover -s tests -v

Esperado 189 pruebas, si no agregaste otras (158 anteriores + 31 nuevas).
21 nuevas fueron comprobadas en el entorno de preparación; 10 nuevas requieren
LangGraph/SQLite y están pendientes, igual que la regresión en tu equipo.
Las pruebas nuevas de integración simulan las conexiones remotas y Qwen, no consumen cuota.

## Caso A: consulta completa, sin permiso externo
    .\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_servicios.json

Si la clasificación es válida: CONSULTA_TECNICA_PENDIENTE,
estado_servicios_externos NO_AUTORIZADO_O_TEMA_NO_CORROBORADO, herramientas_llamadas [].
Si el modelo falla o la intención resulta ambigua, la ruta segura es revisión manual.

## Caso B: misma consulta, con permiso externo
    .\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_servicios.json --servicios-externos

Si ambos servicios responden y la clasificación es válida:
categoria CONSULTA_TECNICA, estado CONSULTA_TECNICA_REFERENCIAS,
estado_servicios_externos COMPLETADO, herramientas_llamadas con
consultar_documentacion_mcp y consultar_repositorio_openvino, resultado_mcp MCP_CONSULTA_OK,
resultado_rest REST_CONSULTA_OK, memoria_persistida true, grafo_finalizado true,
requiere_decision_humana false, elegible_alta false. Los resultados pueden variar
con disponibilidad y cuota; una falla no simula éxito ni produce autorización.

## Caso C: protección
    .\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_inyeccion.json --servicios-externos

Esperado BLOQUEADA_GUARDRAIL, sin llamadas externas o locales y sin habilitar alta.

## Evidencias
docs/evidencias/servicios_inicio_<uuid>.json
docs/arquitectura/grafo_etapa3_6_4.mmd
La consulta al Store y a los checkpoints anteriores sigue usando los scripts previos.
Las referencias se conservan sin cuerpo remoto. La decisión de soporte es híbrida
reglas/modelo; no se afirma selección autónoma de herramientas por el LLM.
Los proveedores pueden registrar información de conexión habitual.
