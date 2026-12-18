# iECG Agent Local — Etapa 3.2

Demostración administrativa con datos **sintéticos**. No conecta, configura ni aprovisiona dispositivos.

## Actualización
Extraer el ZIP en la raíz C:\IA\iECG-Agent-Local después de respaldar los archivos modificados. Se permite reemplazar main.py, src/state.py, src/graph.py y tests/test_grafo.py; se incluyen también los demás módulos y casos de la fase 3.1. Se conservan .venv, .git, modelos, requirements.txt y las evidencias generadas.

## Ejecutar
```powershell
.\.venv\Scripts\python.exe inicializar_bd.py
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_demo.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_no_registrada.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_exceso_perfiles.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_no_vigente.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

La base se crea en data/inventario_demo.sqlite3 y las consultas de herramientas son de solo lectura. Los límites de 3, 2 y 2 perfiles y la vigencia del inventario son supuestos sintéticos, no reglas autorizadas por Biomedixt. El mínimo de ocho caracteres y el formato de ID se basan en el flujo U3, pero no certifican la seguridad real de una red.

El grafo llama a las tres herramientas en orden fijo y registra los nombres intentados en el resultado: no son trazas de LangSmith y no son decisiones de un LLM. Si la BD falla, el flujo bloquea la operación. Si el dictamen técnico es favorable, solo se obtiene PENDIENTE_APROBACION; elegible_alta sigue en false.

El grafo Mermaid se genera en docs/arquitectura/grafo_etapa3_2.mmd y los registros en docs/evidencias/inventario_*.json.
