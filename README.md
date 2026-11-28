# LIZZY · Chatbot de orientación ciudadana sobre la ANT (Ecuador)

LIZZY orienta a la ciudadanía sobre trámites de tránsito en Ecuador en tres áreas:

- **Licencias y puntos:** obtención, renovación, canje de licencia extranjera, pérdida o recuperación de puntos y revisión de infracciones.
- **Multas y recursos:** valores de sanciones (SBU 2026 = $482), impugnaciones, apelaciones de actos administrativos y consultas jurídicas.
- **Trámites y operadoras:** turnos, transporte por cuenta propia, habilitación u operación de servicios y atención ciudadana (ANTEscucha).

> LIZZY no es un canal oficial de la Agencia Nacional de Tránsito. La información es orientativa; confirma requisitos y valores en ant.gob.ec o gob.ec.

## Uso rápido (sin instalar nada)

Abre `index.html` en cualquier navegador. Funciona sin internet con su guía de 16 fichas, tolera errores de tipeo y cita la fuente de cada respuesta.

## Uso con IA (opcional)

1. Instala Python 3.10 o superior.
2. Crea `clave_api.txt` con tu clave de API de Claude (no se sube al repositorio; está en `.gitignore`).
3. Ejecuta `iniciar-windows.bat` o `./iniciar-mac-linux.sh` (instala `anthropic` y abre `http://localhost:8000`).

Las preguntas abiertas se responden con Claude usando la misma base de conocimiento (`lizzy_prompt.txt`). Sin clave, LIZZY sigue funcionando con la guía.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `index.html` | El chatbot completo (HTML, CSS y JS en un solo archivo) |
| `server.py` | Servidor local opcional con IA (`/api/chat`, `/api/health`) |
| `lizzy_prompt.txt` | Instrucciones y base de conocimiento que recibe la IA |
| `iniciar-windows.bat`, `iniciar-mac-linux.sh` | Arranque con doble clic |
| `artifact-claude.html` | Versión publicada como artifact en claude.ai |
| `LEEME.txt` | Guía de uso para personas no técnicas |

## Actualizar el contenido

Las fichas están en la lista `KB` dentro de `index.html`. Después de editarlas, regenera `lizzy_prompt.txt` para que la IA use la misma información. Revisa los valores cada enero, cuando cambia el salario básico.
