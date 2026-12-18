# iECG Agent Local — Etapa 3.4: memoria persistente por solicitud
Actualización incremental sobre 3.3.2. Piloto académico, datos sintéticos solamente. No activa equipos médicos. No implementa aún aprobación humana interactiva ni reanudación después de una interrupción. La memoria de largo plazo transversal (Store) se implementará en un apartado posterior.

## Diseño
- LangGraph compila con SqliteSaver, un checkpointer de corto plazo por hilo almacenado en disco, en data/memoria_agent.sqlite3, separado de data/inventario_demo.sqlite3.
- Cada ejecución válida recibe un UUID aleatorio nuevo, idéntico a solicitud_id. No se acepta un hilo existente para iniciar otra solicitud.
- Los estados intermedios y final se conservan. La aplicación verifica el checkpoint final y registra su identificador y el número de checkpoints.
- consultar_memoria.py utiliza get_state y get_state_history sin invocar nodos ni cargar el modelo. La conexión se cierra al salir.
- El comentario sintético permanece fuera del estado. No guardamos ECG, contraseñas, datos clínicos, nombres, comentarios libres ni salida cruda del LLM. La base SQLite no está cifrada: no introducir datos reales ni publicar el archivo. No importar bases de memoria de terceros.
- Una entrada inválida no genera hilo. Si una ejecución falla, pueden quedar checkpoints parciales; no se reanudan en esta etapa y se registra un error sin autorización de alta. No confundir grafo_finalizado con alta aprobada: aún elegible_alta permanece false.
- SQLite es adecuado para este piloto local de un solo usuario, no para un servicio clínico de producción.

## Instalación
Respaldar main.py y src/graph.py, extraer este ZIP sobre C:\IA\iECG-Agent-Local. No se modifica la base de inventario ni los archivos de evidencias previos. La primera ejecución válida crea la base de memoria automáticamente.

## Comprobación
```powershell
cd C:\IA\iECG-Agent-Local
.\.venv\Scripts\python.exe -m pip show langgraph langgraph-checkpoint-sqlite
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_alta.json
Get-Item .\data\memoria_agent.sqlite3
```

Copiar el thread_id de la ejecución y consultar en un proceso nuevo:
```powershell
$hilo = Read-Host "Pega el thread_id de la solicitud"
.\.venv\Scripts\python.exe consultar_memoria.py --hilo $hilo --historial
```

Comprobar estado PENDIENTE_APROBACION, elegible_alta=false; leer historial cronológico sin generar otra solicitud. Luego ejecutar el archivo de consulta técnica y verificar que el primer hilo se conserva.

```powershell
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_tecnica.json
.\.venv\Scripts\python.exe consultar_memoria.py --hilo $hilo
```

Comprobar exclusión de SQLite en Git (incluidos archivos auxiliares de journal y WAL):
```powershell
git check-ignore data/memoria_agent.sqlite3 data/memoria_agent.sqlite3-wal data/memoria_agent.sqlite3-shm
```
Si alguna ruta no está ignorada, añadir patrones data/memoria_agent.sqlite3* y ejecutar de nuevo.

## Pruebas y límites
81 pruebas esperadas (67 anteriores + 7 de contrato + 7 de integración real de SQLite con inferencia simulada). 58 verificadas en el entorno de preparación, sin LangGraph instalado. Las restantes 23 pruebas de integración se deben ejecutar en el equipo Windows, además de las pruebas de Qwen real. No se fija una cantidad exacta de checkpoints: depende de nodos y versión. Se mantiene la etapa 3.3.2 de validación híbrida; en particular, una salida válida del modelo no garantiza su interpretación correcta.

## Referencias técnicas
- https://docs.langchain.com/oss/python/langgraph/persistence
- https://reference.langchain.com/python/langgraph.checkpoint.sqlite/SqliteSaver
- https://reference.langchain.com/python/langgraph.checkpoint.sqlite/SqliteSaver/from_conn_string
