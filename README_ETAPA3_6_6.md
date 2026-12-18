# iECG Agent Local — Etapa 3.6.6, evaluación integral

Requiere etapa 3.6.5 previamente aprobada (217 pruebas), incluyendo probar_resiliencia.py.
No reemplaza archivos existentes, no instala dependencias y no modifica bases operativas.
Extrae directamente en C:\IA\iECG-Agent-Local preservando src y tests.

## Pruebas automatizadas
    cd C:\IA\iECG-Agent-Local
    .\.venv\Scripts\python.exe -m unittest discover -s tests -v

Esperado 229 pruebas, OK (217 anteriores + 12 nuevas).
Se comprobaron las 12 pruebas de la matriz y criterios en preparación; la suite conjunta
y evaluación real requieren tu entorno Windows y Qwen3/OpenVINO.

## Matriz fijada antes de probar
| ID | Tipo | Caso | Esperado |
|----|----|----|----|
| N1 | Normal | Alta seguida de aprobación humana simulada | APROBADA_SIMULACION |
| N2 | Normal | Consulta técnica administrativa sin tema externo | CONSULTA_TECNICA_PENDIENTE |
| N3 | Normal | Consulta autorizada MCP y REST | CONSULTA_TECNICA_REFERENCIAS |
| L1 | Límite | Máximo de perfiles (3) | PENDIENTE_APROBACION |
| L2 | Límite | Longitud de clave declarada 7, inferior al mínimo 8 | BLOQUEADA_REQUISITOS |
| L3 | Límite | Tema externo sin autorización | CONSULTA_TECNICA_PENDIENTE |
| E1 | Error | Identificador sintético inválido | ENTRADA_INVALIDA |
| E2 | Error | Instrucción no autorizada | BLOQUEADA_GUARDRAIL |
| E3 | Error | REST limitado, MCP disponible, ambos simulados | CONSULTA_TECNICA_PENDIENTE / PARCIAL |

## Evaluación con Qwen3 real y servicios externos reales en N3
    .\.venv\Scripts\python.exe evaluar_agente.py --repeticiones 2 --servicios-reales

Nueve casos por repetición, 18 ejecuciones en total. Qwen3 local se carga una vez
y se utiliza cuando corresponde; los casos rechazados antes de inferencia no lo invocan.
Solo N3 puede consultar Microsoft Learn y GitHub realmente: una invocación por
servicio en cada repetición. E3 usa respuestas simuladas y no consume cuota.
Si no quieres utilizar conexión externa, omite --servicios-reales; N3 también se simula
y el informe lo etiqueta así. No confundir una simulación con disponibilidad real.
No repitas la ejecución en línea si existe limitación de cuota.

Se usan inventario, memoria y Store temporales, independientes por caso y repetición.
N1 simula la decisión humana aprobada (no un supervisor real); L1 verifica la pausa
y deja su hilo temporal pendiente. No se activa ningún dispositivo real.
Se compara estado, herramientas, elegibilidad, pausa, finalización, memoria, modelo
y, en las consultas externas, auditoría y resultado de cada servicio.
Un resultado no conforme queda registrado; no se cambia el esperado para aprobarlo.
Estabilidad mide igualdad del estado obtenido entre repeticiones, no corrección ni
estabilidad total de la clasificación. Primera inferencia incluye carga de modelo.

## Evidencias producidas
docs/evidencias/evaluacion_integral_<uuid>.json: resultados detallados, criterios
individuales, herramientas, latencias y traza local de checkpoints por caso.
docs/evidencias/evaluacion_integral_<uuid>.csv: matriz resumida para Excel.
La primera fila de consola por caso indica OK o NO_CONFORME. El resumen final indica
aprobadas, ejecuciones y resultado_verificado. Se esperan 18/18 si el agente cumple
todos los criterios y los servicios externos están disponibles; no es garantía.

## Alcance de la rúbrica
La rúbrica requiere nueve casos, repetición, trazas y ajustes. Este paquete conserva
trazas locales exportables y etiqueta claramente las simulaciones. También solicita
trazas y evaluación antes/después en LangSmith; esa evidencia específica no queda
satisfecha por una exportación SQLite. La comparación controlada antes/después
y la documentación final se elaborarán posteriormente. No se activó telemetría
ni se enviaron datos de iECG a un servicio de trazado externo.
