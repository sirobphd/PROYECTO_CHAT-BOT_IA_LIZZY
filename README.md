# LIZZY · Chatbot de orientación ciudadana sobre la ANT (Ecuador)

LIZZY es un chatbot flotante, al estilo de los asistentes de los sitios web: una foto de Lizzy en la esquina inferior derecha con un globo de saludo; al tocarla se abre una ventana de chat con campo de texto, dictado por voz y botón de enviar. No usa inteligencia artificial ni servidor: todo está en un solo archivo HTML.

Orienta en tres áreas:

- **Licencias y puntos:** obtención, renovación, canje de licencia extranjera, pérdida o recuperación de puntos y revisión de infracciones.
- **Multas y recursos:** valores de sanciones (SBU 2026 = $482), impugnaciones, apelaciones de actos administrativos y consultas jurídicas.
- **Trámites y operadoras:** turnos, transporte por cuenta propia, habilitación u operación de servicios y atención ciudadana (ANTEscucha).

> LIZZY no es un canal oficial de la Agencia Nacional de Tránsito. La información es orientativa; confirma requisitos y valores en ant.gob.ec o gob.ec.

## Uso

Abre `index.html` en cualquier navegador. Responde con una guía de 16 fichas, tolera errores de tipeo y cita la fuente de cada respuesta. El dictado por voz usa el reconocimiento de voz del navegador (Chrome y Edge); donde no existe, el micrófono se oculta. No se pueden subir archivos.

## Insertar en un sitio web

Copia de `index.html` el bloque `<style>`, el bloque `<div id="lz">` y el `<script>`. Todo el estilo del widget está bajo `#lz`. El dictado por voz necesita https.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `index.html` | El chatbot completo con una página de demostración |
| `assets/lizzy-avatar.jpg` | Foto original de Lizzy (la versión recortada va incrustada en el HTML) |
| `artifact-claude.html` | Versión publicada como artifact en claude.ai |
| `LEEME.txt` | Guía de uso para personas no técnicas |

## Actualizar el contenido

Las fichas están en la lista `KB` dentro de `index.html`. Revisa los valores cada enero, cuando cambia el salario básico.
