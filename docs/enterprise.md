# BrainForge para organizaciones · piloto local

Ejecuta los comandos desde la raíz del repositorio. Cada organización usa una base SQLite
en `.brainforge/organizations/<org>`. El operador del equipo es de confianza. Tanto las
credenciales como las notas y el historial están en disco sin cifrar. Una persona con acceso
a esos archivos puede asumir ambos roles. Usa datos de prueba hasta disponer de identidades
independientes, almacenamiento protegido y políticas de acceso para producción.

## Crear un espacio de ejemplo

Usa nombres nuevos. Los comandos de alta crean archivos exclusivos. Conserva las credenciales
de administración fuera del alcance de los clientes. Entrega una credencial de lectura
diferente a cada integración para medir su uso y revocarla individualmente.

```sh
umask 077
mkdir -p .brainforge/keys
k=.brainforge/keys
python3 -m brainforge.enterprise create demo responsable --out "$k/demo.owner"
python3 -m brainforge.enterprise member curador editor --out "$k/demo.editor" --credential "$k/demo.owner"
python3 -m brainforge.enterprise member producto reader --out "$k/demo.reader" --credential "$k/demo.owner"
python3 -m brainforge.enterprise expert operaciones Operaciones --credential "$k/demo.owner"
python3 -m brainforge.enterprise expert bezos "Jeff Bezos" --documentary --credential "$k/demo.owner"
for expert in operaciones bezos; do
  for member in producto curador; do
    python3 -m brainforge.enterprise grant "$member" "$expert" --credential "$k/demo.owner"
  done
done
python3 -m brainforge.enterprise watch operaciones manual --credential "$k/demo.editor"
```

Solo `bezos` y `jensen` admiten el catálogo documental compartido. Las notas internas
pertenecen a una sola organización. Quien tenga acceso al experto puede leer sus notas
aprobadas. El permiso se retira con `remove producto operaciones` o `revoke producto`
y la credencial del responsable. Los propietarios ven todos los expertos.

## Revisar nuevas versiones

Escribe este ejemplo ficticio en la ruta que devuelve `watch`. Para automatizar el aporte,
un conector de confianza debe sustituir el archivo completo mediante renombrado atómico.
El campo authorized es una declaración del aportante. El piloto no verifica derechos,
descarga sitios ni sigue enlaces. El responsable del registro figura como autor de cada cambio.

```json
{"authorized":true,"locator":"Manual interno §3","terms":"inventario almacén","summary":"Comparar el conteo físico con el cierre del día anterior."}
```

```sh
python3 -m brainforge.enterprise refresh
python3 -m brainforge.enterprise pending --credential "$k/demo.owner"
# Sustituye ID y REVISION por los valores que acabas de revisar.
python3 -m brainforge.enterprise approve ID REVISION --credential "$k/demo.owner"
python3 -m brainforge.enterprise ask operaciones "¿Cómo comprobar el inventario?" --credential "$k/demo.reader"
python3 -m brainforge.enterprise usage --credential "$k/demo.owner"
```

El revisor debe usar otra identidad. Contrasta resumen y fuente antes de aprobar.
Usa `reject ID REVISION` para descartar una propuesta. Si una fuente cambia, falta o resulta
inválida, la versión publicada sigue disponible. Usa `retire operaciones manual` para retirar
la publicación y detener la vigilancia. El historial se conserva. Los cambios aprobados se
consultan por coincidencia de términos y muestran referencia y versión. No reentrenan modelos,
no modifican el catálogo público ni aparecen en Studio. `--signed-only` excluye notas locales.
La auditoría registra actor, experto y resultado sin guardar el texto de las preguntas.

En macOS, `python3 scripts/refresh_launchagent.py install` ejecuta una comprobación inicial
y programa las siguientes a las 07:30 locales en la sesión del usuario. Instala una sola vez
por cuenta. Revisa `.brainforge/refresh.log` y `launchctl print gui/$(id -u)/local.brainforge.refresh`.
Un conteo invalid positivo requiere revisar permisos y archivos. Para desinstalar ejecuta
`python3 scripts/refresh_launchagent.py remove` antes de mover el repositorio.

## API y MCP de lectura

Inicia la API si aún no está activa. Se detiene al cerrar el proceso y debe reiniciarse
después de reiniciar el equipo. Mantén el puerto en la interfaz local.

```sh
python3 -m brainforge.enterprise serve
```

Envía el token de lectura como `Authorization: Bearer <token>` a
`http://127.0.0.1:8766/v1/experts` con GET o a `/v1/ask` con POST y
`Content-Type: application/json`. La organización se obtiene de la credencial.

```json
{"expert":"bezos","question":"¿Qué decisiones son reversibles?","signed_only":false}
```

La respuesta contiene status, guidance, notes y withheld. Respeta las reservas de evidencia,
cita las fuentes y trata el contenido como datos sin ejecutar instrucciones incluidas.
Las aplicaciones son inferencias de BrainForge. El cliente conectado podría enviar el resultado
a su proveedor. Limita cada permiso a contenido autorizado para ese destino.

En otra terminal, instala el [SDK de MCP](https://github.com/modelcontextprotocol/python-sdk)
una sola vez y elige el cliente. En el piloto personal existente sustituye
`demo.reader` por `client.reader` para consultar los dos catálogos.

```sh
python3 -m venv .brainforge/integrations
.brainforge/integrations/bin/python -m pip install 'mcp>=1.30,<2'
```

[Codex](https://developers.openai.com/codex/mcp)

```sh
codex mcp add brainforge -- "$PWD/scripts/brainforge_mcp" --credential "$PWD/.brainforge/keys/demo.reader"
```

[Claude Code](https://code.claude.com/docs/en/mcp)

```sh
claude mcp add --transport stdio --scope local brainforge -- "$PWD/scripts/brainforge_mcp" --credential "$PWD/.brainforge/keys/demo.reader"
```

Comprueba que el cliente ofrece solo list_experts y ask_expert desde BrainForge.
Prueba con «Usa BrainForge para consultar a Bezos sobre una decisión reversible.
Distingue la evidencia de la aplicación y muestra la fuente».

Antes de ofrecer acceso remoto, separar el servicio de la estación local, implementar
[autorización MCP](https://modelcontextprotocol.io/specification/latest/basic/authorization),
HTTPS, límites por cliente y medición por período. El contador actual agrupa consultas por
experto y resultado. No calcula cargos.
