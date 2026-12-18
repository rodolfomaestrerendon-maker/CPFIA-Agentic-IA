# iECG Agent Local — Etapa 3.5: Human-in-the-Loop
Actualización incremental sobre 3.4.1. Prototipo académico de SIMULACION ADMINISTRATIVA con dispositivos y datos sintéticos. No activa, configura ni opera equipos médicos.

## Diseño
- Después del dictamen técnico favorable, el agente persiste el estado PENDIENTE_APROBACION y ejecuta interrupt() en el nodo solicitar_aprobacion.
- El nodo no realiza acciones ni escrituras antes de la interrupción. El proceso Python termina conservando la pausa en el Checkpointer SQLite.
- resolver_aprobacion.py verifica que el hilo tiene una interrupción real y única, coincidencia de identidad, categoría administrativa, herramientas requeridas y elegibilidad técnica. Reanuda el mismo hilo con Command(resume=...) y no instancia Qwen3.
- APROBAR conduce a APROBADA_SIMULACION; RECHAZAR a RECHAZADA_SIMULACION. En ambos casos elegible_alta sigue false. El indicador aprobacion_simulada expresa únicamente la decisión administrativa ficticia. El Store registra el resultado al terminar y conserva los antecedentes antiguos.
- Los casos bloqueados, ambiguos y consultas técnicas no pasan por esta aprobación. Una segunda decisión sobre un hilo finalizado se rechaza.
- Las etapas anteriores tenían estados pendientes sin interrupción; no se pueden reanudar mediante este comando. Iniciar una solicitud NUEVA de etapa 3.5.
- La decisión se refiere al dictamen sintético ya evaluado, no a una revalidación actualizada de dispositivos. No se implementan autenticación de revisores, control multiusuario concurrente ni protección criptográfica del archivo SQLite. No es adecuado para un sistema clínico real.
- Se preserva el modo de grafo sin HITL solo en pruebas de regresión de etapas anteriores; main.py siempre habilita HITL.
- No se envían datos a servicios externos ni se guardan comentarios libres. El Store y el Checkpointer tienen transacciones separadas y un fallo parcial requeriría revisión.

## Instalación
Respaldar main.py, consultar_memoria.py, src/graph.py, src/state.py y src/memoria_operativa.py. Extraer sobre C:\IA\iECG-Agent-Local. No borrar ni reemplazar las bases SQLite actuales.

## Prueba 1
```powershell
cd C:\IA\iECG-Agent-Local
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Esperadas: 119 pruebas (99 anteriores + 12 de contrato + 8 de integración HITL).

## Prueba 2 — Pausa persistente
```powershell
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_alta.json
```
Esperado: etapa=3.5, estado=PENDIENTE_APROBACION, decision_humana=PENDIENTE, requiere_decision_humana=true, grafo_finalizado=false, siguientes_nodos=["solicitar_aprobacion"], elegible_alta=false. Copiar el thread_id nuevo.

## Prueba 3 — Aprobar una solicitud ficticia
Tras confirmar la pausa, asignar el thread_id de la PRUEBA 2 a la variable $hilo (reemplazar ID_NUEVO por el valor real, sin Read-Host). Todo en la misma PowerShell:
```powershell
$hilo = "ID_NUEVO"
.\.venv\Scripts\python.exe consultar_memoria.py --hilo $hilo
.\.venv\Scripts\python.exe resolver_aprobacion.py --hilo $hilo --decision aprobar
```
Esperado: APROBADA_SIMULACION, decision_humana=APROBADA, aprobacion_simulada=true, elegible_alta=false, grafo_finalizado=true, requiere_decision_humana=false, memoria_largo_plazo_estado=REGISTRADA.
Para repetir una decisión sobre este hilo ya terminado, debe indicar DECISION_NO_APLICADA y no cambiar el estado.

## Prueba 4 — Rechazar otra solicitud
Ejecutar main.py de nuevo con solicitud_ia_alta.json, copiar el nuevo thread_id y usar resolver_aprobacion.py --hilo ID_NUEVO --decision rechazar.
Esperado: RECHAZADA_SIMULACION, decision_humana=RECHAZADA, aprobacion_simulada=false, elegible_alta=false.

## Prueba 5 — Consultar la trazabilidad
```powershell
.\.venv\Scripts\python.exe consultar_store.py --dispositivo 1045
```
El Store mostrará resultados simulados, además de registros previos. Los documentos hitl_inicio_*.json y hitl_decision_*.json son evidencias separadas.

## Validación
83 pruebas verificadas en el entorno de preparación sin LangGraph instalado, incluidas 12 de contrato HITL. Las restantes 36 pruebas de integración requieren el entorno Windows; las ejecuciones reales con Qwen se validan ahí.

Referencia: https://docs.langchain.com/oss/python/langgraph/interrupts
