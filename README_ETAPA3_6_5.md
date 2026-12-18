# iECG Agent Local — Etapa 3.6.5: resiliencia

Requiere etapa 3.6.4 validada (189 pruebas). No instala dependencias.
Este ZIP reemplaza main.py, src/graph.py, src/state.py y src/servicios_externos.py.
Agrega src/resiliencia_servicios.py, probar_resiliencia.py y dos archivos de pruebas.
Conserva los clientes MCP/REST, archivos de solicitud, bases SQLite, modelo, inventario y HITL.
Respalda los cuatro archivos a reemplazar antes de extraer en C:\IA\iECG-Agent-Local.

## Controles nuevos
- Plan completo autorizado, orden y prefijo de llamadas verificados antes de cada invocación.
- Hasta una invocación por cada herramienta prevista, máximo dos por ejecución normal de la solicitud.
- Argumentos fijos y validación adicional del resultado antes del checkpoint.
- No hay reintentos automáticos de herramientas en el código del agente.
- Auditoría acotada (nombre autorizado, código, categoría de resultado, número de invocaciones/reintentos y duración).
- Verificación de consistencia de plan, resultados y traza. Una inconsistencia no se presenta como éxito.
- Si existe un resultado válido y el otro falla, queda PARCIAL y deriva a soporte. Si ambos fallan, ERROR.
- Se conserva el estado y los resultados proyectados del checkpointer; Store solo categoría y estado.
- Timeout total previsto: MCP 45 s y REST 20 s, secuenciales; no es garantía de tiempo real.
  MCP puede usar varios mensajes de protocolo por una invocación de herramienta.
  El conteo de invocaciones no equivale a peticiones HTTP; no es control global de cuota,
  ni garantía exactamente-una-vez ante una terminación abrupta del proceso.
- Persistencia normal de bases no cifradas. Solo usar datos sintéticos académicos.
- No activa equipos, no interpreta ECG ni afirma una resolución clínica o técnica real del incidente.

## Pruebas automatizadas
    cd C:\IA\iECG-Agent-Local
    .\.venv\Scripts\python.exe -m pip check
    .\.venv\Scripts\python.exe -m unittest discover -s tests -v

Esperado: 217 pruebas (189 anteriores + 28 nuevas), OK.
21 nuevas comprobadas sin LangGraph en el entorno de preparación.
Las 7 de integración nuevas y regresión conjunta requieren el entorno del usuario.

## Simulación funcional de fallos externos
    .\.venv\Scripts\python.exe probar_resiliencia.py --escenario todos

Los clientes y modelo se simulan con unittest.mock; se usan bases de datos temporales.
No se contacta a servicios, no se carga Qwen y no se modifican las bases de datos del proyecto.
El único archivo permanente de la simulación es docs/evidencias/resiliencia_simulada_<uuid>.json.
La evidencia indica SIMULACION_FALLOS_SIN_RED_SIN_MODELO_REAL. No constituye evidencia de disponibilidad real.

Escenarios esperados:
- ambos_ok: COMPLETADO, 2 invocaciones simuladas
- mcp_timeout: PARCIAL, 2 invocaciones simuladas
- rest_cuota: PARCIAL, 2 invocaciones simuladas
- ambos_caidos: ERROR, 2 invocaciones simuladas
- respuesta_invalida: PARCIAL, 2 invocaciones simuladas
- sin_permiso: NO_AUTORIZADO_O_TEMA_NO_CORROBORADO, 0 invocaciones
- guardrail: NO_APLICA, 0 invocaciones
Esperado: aprobados 7, escenarios 7, resultado_verificado true; elegible_alta false siempre.

## Consulta real posterior opcional, solo si se requiere evidencia fresca
    .\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_servicios.json --servicios-externos

Genera docs/evidencias/resiliencia_inicio_<uuid>.json y grafo_etapa3_6_5.mmd.
Con respuesta real correcta, estado_servicios_externos COMPLETADO y traza_externa_verificada true.
No repitas la llamada si el servicio reporta límite de uso. No desactives TLS ni provoques sobrecarga.
