# iECG Agent Local — Etapa 3.1

Prototipo académico administrativo. Datos sintéticos exclusivamente. No conecta ni activa dispositivos médicos reales.

## Instalación en el proyecto de Windows existente
Extraer los archivos de este paquete dentro de C:\IA\iECG-Agent-Local; conservar .venv, .git, .gitignore, requirements.txt, modelos y prueba_modelo.py.

## Ejecutar
Desde la raíz del proyecto, en PowerShell:

```powershell
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_demo.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_clave_corta.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_invalida.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Resultados esperados (no resultados medidos): PENDIENTE_INVENTARIO, BLOQUEADA_REQUISITOS, ENTRADA_INVALIDA. Todas las rutas conservan elegible_alta=false. La entrada inválida termina con código 2; eso es intencional.

Las entradas no admiten nombres, contraseñas o texto libre. Se reciben solo metadatos de red declarados, no evidencia de cifrado ni de identidad del dispositivo. La longitud mínima de 8 es una regla del caso U3, no una certificación de seguridad.

El grafo Mermaid se genera en docs/arquitectura/grafo_etapa3_1.mmd; las evidencias JSON individuales, en docs/evidencias/. No hay integración del LLM, inventario, persistencia, notificaciones ni autorización humana todavía. La política de cierre seguro impide cualquier alta en esta entrega.
