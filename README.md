# LIZZY · Chatbot de orientación ciudadana sobre la ANT (Ecuador)

LIZZY es un chatbot flotante, al estilo de los asistentes de los sitios web: una foto de Lizzy en la esquina inferior derecha con un globo de saludo; al tocarla se abre una ventana de chat con campo de texto, dictado por voz y botón de enviar. No usa inteligencia artificial ni servidor: todo está en un solo archivo HTML.

Orienta en tres áreas:

- **Licencias y puntos:** obtención, renovación, canje de licencia extranjera, pérdida o recuperación de puntos y revisión de infracciones.
- **Multas y recursos:** valores de sanciones (SBU 2026 = $482), impugnaciones, apelaciones de actos administrativos y consultas jurídicas.
- **Trámites y operadoras:** turnos, transporte por cuenta propia, habilitación u operación de servicios y atención ciudadana (ANTEscucha).

> LIZZY no es un canal oficial de la Agencia Nacional de Tránsito. La información es orientativa; confirma requisitos y valores en ant.gob.ec o gob.ec.

## Uso

1. Instala Python 3 (gratis, sin paquetes adicionales).
2. Ejecuta `iniciar-windows.bat` (o `./iniciar-mac-linux.sh`). Se abre el chat en `http://localhost:8000`.
3. El administrador entra a `http://localhost:8000/admin`. La primera vez crea su contraseña (solo desde la misma computadora).

Si se abre `index.html` directo, el chat funciona con la guía incluida, pero no guarda preguntas ni lee los cambios del administrador.

## Base de datos

`server.py` crea `lizzy.db` (SQLite) la primera vez, con los 16 temas de `kb_inicial.json`.

- **temas**: título, área, palabras clave, respuesta (HTML), fuentes, temas relacionados, visible u oculto.
- **preguntas**: cada pregunta escrita o dictada en el chat, con fecha, tema con que se respondió (o sin respuesta), vía (texto o voz) y si ya fue revisada.

`lizzy.db` no se sube al repositorio (`.gitignore`).

## Pantalla del administrador

- **Preguntas recibidas**: totales, preguntas sin respuesta, temas más consultados, búsqueda, descarga CSV. Cada pregunta sin respuesta se puede agregar como palabra clave de un tema o convertir en un tema nuevo.
- **Banco de temas**: crear, editar, ocultar y eliminar temas con un editor de texto sencillo; probar qué tema respondería una pregunta.
- **Contraseña**: cambiarla.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `index.html` | El chat (widget flotante) con una página de demostración |
| `admin.html` | Pantalla del administrador |
| `server.py` | Servidor local con la base de datos (solo biblioteca estándar de Python) |
| `kb_inicial.json` | Los 16 temas iniciales con que se crea la base |
| `iniciar-windows.bat`, `iniciar-mac-linux.sh` | Arranque con doble clic |
| `assets/lizzy-avatar.jpg` | Foto original de Lizzy |
| `artifact-claude.html` | Versión de vista previa publicada en claude.ai (sin base de datos) |
| `LEEME.txt` | Guía de uso para personas no técnicas |

Revisa los valores cada enero, cuando cambia el salario básico.
