# iECG Agent Local — Etapa 3.4.1: Store de largo plazo
Actualización incremental de 3.4. Solo simulación administrativa con datos sintéticos. No conecta a dispositivos reales.

## Diseño
Checkpointer conserva estados dentro del hilo; el Store conserva recuerdos operativos entre hilos del mismo dispositivo sintético.
- Se implementa un adaptador propio y limitado de BaseStore de LangGraph, usando SQLite estándar (StoreSQLiteLocal).
- El grafo recibe el Store mediante compile(store=store); el nodo registrar_memoria_largo_plazo usa Runtime.store después de una consulta técnica o una evaluación de alta pendiente de aprobación.
- Namespace: ("iecg", "operaciones_demo", id_dispositivo). Clave: solicitud_id, igual al thread_id. Valor: solo categoría y estado administrativo del evento; no comentarios, credenciales, datos clínicos ni criterios para autorizar.
- Recupera hasta cinco antecedentes del mismo dispositivo, los agrega al estado para trazabilidad y registra el evento nuevo. No altera elegibilidad ni autoriza nada. Solicitudes bloqueadas, fuera de alcance, ambiguas y rechazadas no se registran en Store.
- La primera ejecución aceptada de esta versión crea data/store_operativo.sqlite3. Conserva data/memoria_agent.sqlite3 y el inventario. Sin migración automática: los hilos antiguos siguen accesibles por Checkpointer pero no se copian al nuevo Store.
- El adaptador implementa get/put/delete y search por prefijo de namespace con paginación, y abatch. No implementa búsqueda semántica, filtros, TTL ni listado general de namespaces. Está destinado al piloto local de un solo usuario.
- SQLite no está cifrado, usar datos sintéticos solamente y no compartir/importar bases de terceros. Checkpointer y Store son bases separadas: no hay transacción distribuida entre ellas. Un fallo parcial puede requerir revisión; el registro de Store es idempotente por solicitud y no autoriza ningún alta.

## Instalación
Primero verificar las 81 pruebas de la etapa 3.4.
Respaldar main.py, src/graph.py, src/state.py. Extraer este ZIP sobre C:\IA\iECG-Agent-Local, sin eliminar bases ni evidencias.

## Pruebas 
```powershell
cd C:\IA\iECG-Agent-Local
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_alta.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_tecnica.json
.\.venv\Scripts\python.exe consultar_store.py --dispositivo 1045
Get-Item .\data\store_operativo.sqlite3
```
En el primer hilo nuevo (Store nuevo sin registros) se espera memoria_largo_plazo_estado=REGISTRADA y memorias_previas_recuperadas=0. En el segundo, con el mismo ID de dispositivo, REGISTRADA y memorias_previas_recuperadas=1, con el thread_id de la primera operación. No confundir memoria previa con elegibilidad de alta. Si se repiten las pruebas pueden aparecer más antecedentes.

Consultar el mismo dispositivo desde un proceso separado devuelve los dos registros de este Store sin realizar inferencia. No se copian los registros de la etapa 3.4.
Comprobar git check-ignore data/store_operativo.sqlite3; si no aparece, añadir data/store_operativo.sqlite3* a .gitignore y comprobar nuevamente. No añadir bases SQLite a Git.

Total esperado: 99 pruebas (81 previas más 13 de almacenamiento/lógica y 5 de integración Store). Se verificaron 71 pruebas aquí, incluidas las 13 de almacenamiento y lógica. Las 28 restantes de integración LangGraph deben ejecutarse en Windows. Las ejecuciones reales Qwen se validan allí.

## Referencias
- https://docs.langchain.com/oss/python/langgraph/stores
- https://reference.langchain.com/python/langgraph.store/base/BaseStore
