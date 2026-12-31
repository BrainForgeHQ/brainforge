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

El catálogo documental compartido admite `bezos`, `jensen`, [`hormozi`](../brains/hormozi/assets/research/notes.md), [`dunford`](../brains/dunford/assets/research/notes.md), [`damodaran`](../brains/damodaran/assets/research/notes.md) y [`mcneill`](../brains/mcneill/README.md).
También admite `duke`, `goldratt`, `lencioni`, `andreessen`, `ng`, `torres`, `cialdini`,
`munger`, `drucker`, `edmondson` y `harnish`. Salvo Bezos y Huang, la actualización es manual. Sus notas son paráfrasis editoriales y quedan fuera del filtro de fuentes firmadas. Las notas internas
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

Para consultas HTTP inicia la API si aún no está activa. MCP funciona de forma independiente. Se detiene al cerrar el proceso y debe reiniciarse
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

La respuesta contiene status, guidance, notes, references y withheld. Respeta las reservas de evidencia,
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

Comprueba que el cliente ofrece list_experts, ask_expert y ask_board desde BrainForge.
Prueba con «Usa BrainForge para consultar a Bezos sobre una decisión reversible.
Distingue la evidencia de la aplicación y muestra la fuente».

Antes de ofrecer acceso remoto, separar el servicio de la estación local, implementar
[autorización MCP](https://modelcontextprotocol.io/specification/latest/basic/authorization),
HTTPS, límites por cliente y medición por período. El contador local estima costos y no realiza cobros.

## Descubrimiento y revisión

Crea una credencial de editor dedicada y otórgale acceso solo a los expertos documentales
que quieras rastrear. Ejemplo para el espacio demo con Bezos y Jensen Huang.

```sh
k=.brainforge/keys
python3 -m brainforge.enterprise expert jensen "Jensen Huang" --documentary --credential "$k/demo.owner"
python3 -m brainforge.enterprise member scout editor --credential "$k/demo.owner" --out "$k/scout.editor"
for expert in bezos jensen; do
  python3 -m brainforge.enterprise grant scout "$expert" --credential "$k/demo.owner"
done
python3 -m brainforge.enterprise refresh --discover-credential "$k/scout.editor"
```

Para automatizar este paso en macOS agrega `--discover-credential "$k/scout.editor"` al
comando de instalación del LaunchAgent. Si ya está instalado, usa primero la operación
remove. Sin ese argumento, la tarea solo valida archivos locales.

Se revisan la primera página del [archivo de Huang](https://blogs.nvidia.com/blog/author/jen-hsun-huang/)
y las cartas hasta 2020 y enlaces con jeff-bezos en el [índice de Amazon](https://www.aboutamazon.com/sitemap.xml).
El proceso consulta hasta 20 páginas por experto y turno, rota el punto de inicio, omite
URLs ya citadas en research y exige autor y URL canónica coincidentes. No sigue redirecciones.
En el registro, skipped indica páginas sin atribución o metadatos suficientes y failed indica
errores de lectura o procesamiento. No se envían preguntas ni notas privadas a los sitios.

Se versionan título, fecha, enlace y etiquetas derivadas de metadatos. Los cambios de texto
que no alteren estos campos no se detectan. La etiqueta authorized permanece en false en
las referencias porque el rastreador no otorga derechos sobre el contenido de terceros.
Aprobar una referencia autoriza únicamente mostrarla como lectura relacionada. Para añadir
una conclusión, prepara una nota con resumen propio y localizador preciso mediante stage o
watch, usando otro identificador sin el prefijo reservado web-. Las referencias nunca
aportan por sí mismas el estado supported. El filtro signed_only las excluye.

Abre Studio con `python3 -m brainforge.studio --open`. En Revisión de fuentes, selecciona
tu credencial .owner desde la carpeta local del proyecto. En macOS usa ⇧⌘G y la ruta
absoluta de la carpeta .brainforge/keys. La credencial se transmite al servidor de Studio
en el equipo local para cada operación. La pantalla muestra propuestas, versión, procedencia
y consumo mensual. Comprueba el documento antes de confirmar o descartar. Cierra la revisión
al terminar. Las decisiones se aplican a la organización y no alteran el catálogo común.

## Preguntas críticas

En Studio, el ejemplo comercial reúne tres perfiles. Para probarlo por MCP o HTTP usa

```json
{"experts":["hormozi","dunford","damodaran"],"question":"¿Cómo posicionar nuestra oferta y evaluar la reinversión necesaria?"}
```

Cada par genera dos preguntas, una por dirección. En `challenges`, busca
`author_case` y `target_case` en las respectivas perspectivas para consultar
sus fuentes. BrainForge aplica la pregunta del primer caso del revisor a la
propuesta principal del otro participante. Contrasta el resultado con su
prueba original. Una pregunta abierta no implica un desacuerdo.

API y MCP usan el primer caso documental disponible o, en su defecto, un patrón
revisado. Excluyen perspectivas incompletas, notas sueltas y referencias.
Studio muestra las preguntas sobre acciones editoriales al preparar el board.
Al deliberar, el modelo local revisa las propuestas simuladas y la síntesis pasa
por una auditoría. Si falla, solo se conservan las preguntas preliminares.
La ronda no consume consultas adicionales a expertos.

## Boards y consumo

Usa POST /v1/board o ask_board por MCP con el mismo objeto.

```json
{"experts":["jensen","bezos"],"question":"¿Cómo validar una inversión reversible en infraestructura de IA y medir su impacto en clientes?","signed_only":false}
```

Incluye entre dos y ocho expertos distintos autorizados para esa credencial. La respuesta
devuelve las perspectivas separadas y las comprobaciones sugeridas. El cliente puede
sintetizarlas conservando las discrepancias y las fuentes. No se invoca Ollama ni se guarda
una decisión en el historial personal. MCP utiliza directamente el servicio local por
defecto. Usa el argumento --port 8766 del adaptador para probar la ruta HTTP explícita.

Cada consulta procesada cuenta una unidad por experto, incluso si falta evidencia. Una
solicitud denegada o fallida se revierte completa. La cuota mensual UTC es compartida por
la organización y se verifica antes de ejecutar el board. El exceso devuelve HTTP 429.
El registro mensual comienza al habilitar esta versión. Las consultas anteriores siguen
disponibles en usage. El costo estimado usa la tarifa vigente al hacer cada consulta.

```sh
python3 -m brainforge.enterprise meter --credential "$k/demo.owner"
# Ejemplo opcional, 1000 unidades al mes y un costo estimado de 0.002 USD por unidad
python3 -m brainforge.enterprise budget --limit 1000 --microusd 2000 --credential "$k/demo.owner"
```

Cada uso de budget reemplaza ambos valores. Omitir el límite permite consumo ilimitado
y omitir la tarifa deja el costo sin estimar. Son los valores iniciales.

## Extracción incremental con revisión

Añade `--learn` a refresh o a la instalación del LaunchAgent junto con
`--discover-credential`. Requiere Ollama local con el modelo qwen3.6:35b-a3b.
La instalación personal usa este modo. Ejemplo de ejecución manual desde la raíz

```sh
python3 -m brainforge.enterprise refresh --discover-credential .brainforge/keys/discovery.editor --learn
```

Además de los artículos, el modo de aprendizaje consulta las entrevistas de Lex Fridman
con [Bezos](https://lexfridman.com/jeff-bezos-transcript/) y
[Huang](https://lexfridman.com/jensen-huang-transcript/), y hasta cuatro charlas del
[perfil de Huang en Stanford](https://stvp.stanford.edu/people/jensen-huang).
Solo utiliza turnos explícitamente identificados en esas entrevistas. En Stanford requiere
un único ponente enlazado y una transcripción cuya URL de origen coincida. La cobertura
depende de los formatos reconocidos. No es un rastreo general de podcasts o videos.

El extractor muestrea hasta 16 pasajes de al menos 90 caracteres por documento y hasta
750 caracteres por pasaje. Propone como máximo una regla por fuente. Una segunda llamada al
mismo modelo contrasta la paráfrasis con el pasaje y el catálogo editorial del experto.
Las etiquetas indican coincidencia, posible novedad, contexto diferente, posible contradicción
o falta de contexto. No prueban que una persona haya cambiado de opinión. Los dos últimos
casos no pueden aprobarse. Examina la procedencia y descarta las propuestas inadecuadas.

La huella incluye los pasajes reconocidos, versión de referencia, reglas de comparación,
instrucciones y nombre del modelo. Un cambio detectado invalida los derivados anteriores.
Los errores de red se reintentan en el próximo ciclo sin interpretar la indisponibilidad
como una retractación. Un artículo sin cambios se registra como cached. El registro
empty significa que no se obtuvo una propuesta aceptable. No se guardan artículos
completos en la base de la organización. Los localizadores § indican el bloque del
analizador y los tiempos corresponden a la transcripción.

En Studio aprueba primero la referencia y después, por separado, la interpretación.
Revisa el pasaje, los límites y la pregunta de comprobación. Para retirar la fuente,
usa retire con el identificador web- de la referencia. Esto también retira su modelo.
Los identificadores rule- están reservados. Los modelos aprobados aparecen en patterns
para temas coincidentes y aportan pruebas al board. Se excluyen con signed_only.
El catálogo compartido se conserva.

## Síntesis opcional del board

POST /v1/board y ask_board aceptan el mismo parámetro opcional.

```json
{"experts":["jensen","bezos"],"question":"¿Qué medir antes de ampliar la infraestructura de IA para mejorar la experiencia de clientes?","synthesize_board":true}
```

El plan alterna las comprobaciones de los expertos, identifica perspectivas sin evidencia o
sin prueba disponible y propone un criterio conjunto. La síntesis requiere cobertura de todos
los participantes. Solo se envían a Ollama local el objetivo y hasta doce preguntas ordenadas.
La regla de decisión y el experimento se construyen a partir del plan. Ollama propone una pregunta sobre posibles discrepancias y audita el conjunto en otra llamada. La salida reviewed es una simulación. No equivale
a aprobación humana. Con withheld se omite el borrador, con unavailable falló el modelo
local y con insufficient_evidence falta cobertura. En esos casos se conserva el plan base.
El consumo de las consultas a expertos se registra antes de generar la síntesis, aunque
la síntesis se retenga. Si cambian los permisos o resultados durante la generación, la
respuesta se cancela. No se cobran unidades extra por la síntesis.

## Agente de revisión previa

Al finalizar cada ciclo con `--learn`, el editor ejecuta una revisión orientativa de las
versiones pendientes de cada experto documental autorizado. Los resultados se guardan en
la base local de esa organización. Para consultarlos abre **Revisión de fuentes** en Studio
o usa la credencial del responsable desde la raíz del proyecto.

```sh
python3 -m brainforge.enterprise pending --credential .brainforge/keys/personal.owner
```

En Studio usa el filtro **Atención** para revisar primero los casos dudosos. Abre el
modelo, comprueba el fragmento señalado en la propuesta y contrástalo con el localizador
del original. Si falta respaldo, descarta la propuesta o conserva la versión pendiente
hasta disponer de evidencia. Una referencia verificada solo confirma la procedencia y la
presencia de texto. El agente no publica, descarta ni da permiso de uso.

| Tipo | Control | Resultado |
|---|---|---|
| Referencia | Contrasta los metadatos y la disponibilidad de pasajes atribuidos en el rastreo | Referencia verificada o requiere atención |
| Modelo | Verifica origen, versión, pasaje y catálogo. Evalúa fidelidad, calidad, novedad frente a las reglas editoriales, aplicabilidad y evidencia | Atención, posible novedad o coincidencia |
| Nota interna | Comprueba el formato y, para archivos vigilados, la versión del archivo | Revisión manual, sin enviar la nota a Ollama ni abrir su enlace |

Para cada modelo, una segunda llamada al mismo modelo local busca una afirmación que vaya
más allá del pasaje. Solo se muestra como fragmento si está literalmente en la propuesta.
Una discrepancia con la extracción, una objeción o evidencia insuficiente elevan la
prioridad. Ambas llamadas pueden compartir errores. Una coincidencia no constituye una
aprobación y una discrepancia no demuestra una contradicción. El filtro **Novedades**
muestra únicamente propuestas nuevas sin alertas. Una alerta orientativa no impide por sí
sola una decisión del responsable. Siguen vigentes los bloqueos de la extracción, la
revisión por otra identidad y la dependencia de la referencia aprobada.

La evaluación se identifica por versión, contenido comparado, catálogo e instrucciones.
El registro de la tarea distingue revisiones procesadas (checked), reutilizadas (cached),
fuentes fuera del lote de este ciclo (deferred), cambios durante el proceso (obsolete) y
errores (failed). Una fuente fuera del lote conserva la evaluación anterior con su fecha.
Una revisión incompleta por fallo local se reintenta en el próximo ciclo. El historial de
evaluaciones no se expone mediante la API de consultas ni las herramientas MCP de lectura.

## Borradores alternativos

Durante el ciclo con `--learn`, el agente intenta corregir las propuestas marcadas para
atención que tengan un pasaje verificable. No reformula contradicciones ni modelos
bloqueados por falta de contexto. Usa el mismo pasaje y el mismo modelo local para
proponer una redacción más precisa y repetir la evaluación. Si el primer intento no
supera la revisión, permite un segundo intento con la observación recibida.

El filtro **Alternativas** de Studio muestra los borradores que superaron la comprobación
automática. El original y su revisión siguen intactos. El botón de aprobación se refiere
al original. El borrador es solo orientativo y no se publica en el catálogo, la API ni MCP.
El agente no consulta nuevas fuentes durante este paso.

En el registro de la tarea, correction distingue los borradores disponibles (draft),
las propuestas retenidas (withheld), la ausencia de una alternativa válida (abstained),
los resultados reutilizados (cached), los cambios durante la generación (obsolete) y
los fallos técnicos (failed). Un fallo técnico se reintenta en el siguiente ciclo.

## Contrastar una propuesta retenida

En **Revisión de fuentes → Con evidencia**, abre una propuesta y despliega los pasajes.
Cada ficha indica qué parte de la formulación tiene respaldo y qué parte sigue en duda.
El tiempo identifica la intervención en una entrevista, § indica un bloque del analizador
y ¶ cuenta los turnos de ambos hablantes en la transcripción de Dwarkesh Patel.
El enlace intenta localizar el inicio del pasaje en la página original. Varios pasajes de
una misma entrevista cuentan como una sola publicación. Escuchar al mismo experto en otra
fecha aporta contexto, pero no demuestra que una regla sea universal.

La primera selección editorial cubre cuatro casos.

| Caso | Interpretación acotada | Pasajes consultados |
| --- | --- | --- |
| Bezos y las métricas | Comprobar si el indicador sigue representando el objetivo al cambiar el contexto. No se especifica una cadencia. | [Lex Fridman, 01:27:41](https://lexfridman.com/jeff-bezos-transcript/) y [carta de 2016, §12](https://www.aboutamazon.com/news/company-news/2016-letter-to-shareholders) |
| Huang y la simplificación | La descripción de Musk y el método de diseño de Huang requieren atribuciones separadas. Un buen razonamiento inicial puede conducir a una solución equivocada. | [Lex Fridman, 00:57:09](https://lexfridman.com/jensen-huang-transcript/) y [Dwarkesh Patel, ¶105](https://www.dwarkesh.com/p/jensen-huang) |
| Huang y la aceleración | Identificar qué operaciones paralelas se pueden trasladar a una GPU. El ejemplo no determina la arquitectura de todas las demás cargas. | [NVIDIA, §11](https://blogs.nvidia.com/blog/accelerating-ai-artificial-intelligence-gpus/) y [Dwarkesh Patel, ¶47 y ¶280](https://www.dwarkesh.com/p/jensen-huang) |
| Huang y la ambigüedad | Huang sí asocia liderazgo y tolerancia a la incertidumbre. Sus ejemplos también incluyen planificación anticipada. | [Stanford, §9](https://stvp.stanford.edu/av/comfort-ambiguity), [Dwarkesh Patel, ¶22](https://www.dwarkesh.com/p/jensen-huang) y [Lex Fridman, 02:06:51](https://lexfridman.com/jensen-huang-transcript/) |

El ciclo con `--learn` comprueba las fichas de `brainforge/enterprise/evidence.json`
contra las fuentes públicas. Los textos y su interpretación se seleccionaron durante la
investigación. La verificación automática compara las huellas de los pasajes y la formulación
concreta. No busca libremente en internet a partir de preguntas o datos de la organización.
Las dos consultas adicionales usan direcciones fijas. Para Amazon se verifica la firma
de la carta publicada por su equipo editorial. Para la entrevista de Patel solo se usan
turnos identificados como intervenciones de Huang.

En el registro, `supplement.matched` cuenta fichas cuyos pasajes coincidieron, sin otorgar
aprobación. Si falta uno o cambia su contenido, la ficha queda como `unverified` y se
oculta la conclusión. Un error de descarga adicional incrementa `failed`. Una propuesta
modificada durante la comprobación se cuenta como `obsolete`. Cuando el original queda
fuera del lote se conserva la última fecha de verificación. Los comentarios solo se
muestran al responsable y no cambian el texto original ni se usan en respuestas de expertos.


## Ejercicio privado en Studio

La portada ofrece un ejercicio cuando existe `.brainforge/practice.json` en
el equipo. Se abre también desde `http://127.0.0.1:8765/#practice`. El archivo
queda fuera de Git y se sirve solo desde Studio local, sin autenticación
entre usuarios de la misma máquina. Usa datos sintéticos.

Incluye `title`, `subtitle`, `decision`, `facts` (lista de textos),
`options` (pares de respuesta y comentario), `pilot`, `strategy`, `sources`
y `groups` (lista de mesas). Cada mesa contiene `title`, `objective` y
`seats`, un objeto indexado por dos a cinco identificadores documentales.
Cada asiento aporta `proposal` y `check` preparados para el caso.
Los criterios documentales se vuelven a consultar al abrir. Las preguntas
preparadas se pueden revisar sin Ollama. La deliberación opcional envía
al modelo local el objetivo, la decisión y los hechos con el catálogo
de los participantes. Se audita por separado y no guarda decisiones.

## Board Chairman

Studio ofrece la sección Board Chairman. Se selecciona la presidencia y se
escribe un objetivo de hasta 1,200 caracteres. Se admiten de dos a ocho
participantes, contando a la presidencia. El filtro de textos firmados
excluye los resúmenes editoriales, incluido el perfil inicial de
[Verne Harnish](../brains/harnish/assets/research/notes.md).

Para MCP usa `ask_board`. Para HTTP usa `POST /v1/board`. Ambos admiten el
siguiente objeto.

```json
{"chairman":"harnish","experts":[],"question":"¿Cómo escalar la oferta sin agotar la caja y medir la rentabilidad?"}
```

Con la lista vacía y una presidencia, el motor busca hasta cuatro acompañantes
autorizados. Prioriza términos del objetivo que la presidencia no cubre.
Con una lista explícita incluye la presidencia entre los identificadores.
Solo se cobran las consultas efectivas de los participantes. El filtro de
permisos de la organización también se aplica a la selección automática.

El campo `session` contiene la pregunta de apertura, la agenda, controles
cruzados, tareas sugeridas y plazos relativos. La lógica usa el primer
caso documental respaldado por participante. Si falta alguno, se devuelve
`collect_evidence` sin plan de acción. El estado `ready_for_review` indica
que hay material para debatir. La aprobación corresponde a la organización.
Sin `chairman` se conserva el comportamiento anterior. El modo presidido
funciona sin Ollama. La síntesis generativa sigue siendo opcional.

El acceso directo `http://127.0.0.1:8765/#chair` abre el ejercicio privado
si existe `.brainforge/strategy.json`. El escenario contiene el objetivo,
los miembros, las preguntas, los supuestos del simulador y las acciones.
Es un ejercicio de crecimiento con supuestos configurados en el equipo.
Studio local lo muestra sin autenticación a quien tenga acceso a ese puerto
desde la máquina. El archivo no se incluye en Git ni en las respuestas
del adaptador MCP o del servicio empresarial.

El seguimiento se guarda en localStorage por navegador, origen y plan.
La copia HTML independiente y Studio no sincronizan los resultados.
Los controles con resultado adverso o disputado impiden avanzar. Cada
control necesita un responsable y una referencia. La aplicación comprueba
que se registren, pero la validez de los documentos requiere revisión humana.
Los cambios de escenario son simulaciones temporales. La impresión de una
página conserva los supuestos base.
