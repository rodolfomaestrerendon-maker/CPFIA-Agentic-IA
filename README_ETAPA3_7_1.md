# iECG Agent Local — Etapa 3.7.1: interfaz de escritorio

**Piloto académico CPFIA Intel / BIOMEDIXT. Todos los datos son sintéticos.**
No diagnostica, no provisiona, no activa dispositivos reales ni solicita contraseñas.
La interfaz usa el grafo, las herramientas, la inferencia y la persistencia ya
validados hasta 3.6.6. No es una aplicación certificada para operación clínica.

## Instalación

Requisitos: proyecto 3.6.6 ya operativo, entorno virtual existente y Tcl/Tk
disponible (comprobado por el usuario con `python -m tkinter`).

Extrae este ZIP directamente en `C:\IA\iECG-Agent-Local`. Conserva las carpetas
`src` y `tests` como están. Se agregan cuatro archivos, no se reemplaza ningún
archivo anterior, ni se agregan paquetes, modelos o bases de datos.

```powershell
cd C:\IA\iECG-Agent-Local
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe interfaz_iecg.py
```

Se esperan 249 pruebas (229 existentes + 20 nuevas). Las cinco nuevas pruebas
de integración requieren LangGraph/LangChain y usan un clasificador simulado,
SQLite temporal y dobles de los servicios. En el entorno de preparación se
ejecutaron 15 pruebas de contrato correctamente; las cinco de integración
fueron omitidas por ausencia de LangGraph/LangChain. La ventana no se ha probado
en Windows desde el entorno de preparación; se valida con esta guía.

## Pruebas funcionales

Usar únicamente los escenarios de demostración predefinidos o datos sintéticos.
No ejecutar simultáneamente otras instancias del agente o de los scripts CLI
contra las mismas bases. El formulario solicita longitud de clave, no la clave.

1. Seleccionar **Alta administrativa**, ID 1045, 2 perfiles y longitud 12.
   Pulsar **Procesar solicitud**, con permiso externo desmarcado.
   Esperado: PENDIENTE_APROBACION, requiere_decision_humana true,
   elegible_alta false, grafo_finalizado false. Copiar el hilo.
2. Pulsar **Aprobar (simulado)** y aceptar la confirmación de ese hilo.
   Esperado: APROBADA_SIMULACION, elegible_alta false, grafo_finalizado true,
   botones de decisión deshabilitados. Pulsar **Recuperar** para comprobar
   historial sin inferencia. Pulsar **Consultar Store por ID** para ver el
   registro. El historial no tiene que volver a ejecutar las herramientas.
3. Crear otra Alta administrativa y elegir **Rechazar (simulado)**.
   Esperado: RECHAZADA_SIMULACION; hilo distinto y ninguna activación real.
4. Seleccionar **Consulta de servicios**, permiso externo desmarcado.
   Esperado: CONSULTA_TECNICA_PENDIENTE, plan sin servicios, sin MCP/REST.
   Solo si deseas probar servicios reales, vuelve a procesar con el permiso
   explícito marcado. Si ambos servicios están disponibles:
   CONSULTA_TECNICA_REFERENCIAS y COMPLETADO. Si hay un fallo, se conserva la
   ruta de consulta pendiente y la auditoría. El permiso se consume tras cada
   envío y se restablece al cambiar de escenario/tema.
5. Seleccionar **Prueba de guardrail** y procesar.
   Esperado: BLOQUEADA_GUARDRAIL, herramientas_llamadas vacía, sin inferencia,
   sin opción de decisión. No introduzcas ataques adicionales o datos reales.
6. Seleccionar **Requisito incumplido** y procesar.
   Esperado: BLOQUEADA_REQUISITOS. No se puede aprobar.
7. Cerrar y abrir la interfaz, pegar el hilo de una operación anterior y
   recuperar. Esperado: los resultados y checkpoints se conservan.

## Persistencia y diseño

- Mantiene las bases del proyecto `data/memoria_agent.sqlite3` y
  `data/store_operativo.sqlite3`. No borra ni reemplaza registros.
- Evidencias nuevas: `docs/evidencias/ui_inicio_*.json` y
  `docs/evidencias/ui_decision_*.json`, con identificadores únicos.
- El pipeline de Qwen3 se reutiliza mientras se mantenga abierta la ventana;
  la primera solicitud puede tardar más. Las operaciones se serializan en un
  trabajador auxiliar para permitir que la ventana siga respondiendo.
- No se invoca el modelo al recuperar o reanudar una aprobación.
- La UI no cambia la elegibilidad del backend. El interrupt se valida al
  mostrar habilitación y nuevamente al reanudar.
- El texto libre no se incluye en el Checkpointer, Store ni evidencia JSON.
  No se debe introducir información real. Los filtros son los ya existentes,
  no constituyen una protección exhaustiva de datos.
- Captura de errores conservadora. Ante error en una decisión, recupera el
  hilo antes de repetir. Si solo falla la escritura de evidencia, el estado
  puede seguir persistido en SQLite.
- El Store se consulta hasta 100 registros por ID.
- No incluye autenticación de revisores, concurrencia entre procesos ni envío
  a LangSmith; continúa siendo una demostración local.

## Archivos

- `interfaz_iecg.py`: ventana principal Tkinter.
- `src/ui_iecg.py`: adaptador del grafo, HITL, Checkpointer, Store y evidencias.
- `tests/test_ui_iecg.py`: veinte pruebas.
- `README_ETAPA3_7_1.md`: guía de instalación y verificación.
