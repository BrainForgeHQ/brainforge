# Jensen Huang · Fuentes y consultas

El perfil reúne 22 síntesis editoriales en español. Las primeras siete están en
[estrategia](estrategia.md) y otras catorce en [conversaciones](conversaciones.md).
La nota de [condiciones](condiciones.md) describe un escenario hipotético.
Las notas sobre videos resumen pasajes concretos. Los subtítulos automáticos no
identifican con certeza a cada hablante. Founders Podcast es un análisis de terceros.
El perfil no representa a Jensen Huang ni implica su aval.

## Consultar desde la raíz del proyecto

```sh
python3 -m brainforge.cli.main --catalog brains/jensen research --expert jensen "costo de inferencia y razonamiento"
python3 -m brainforge.cli.main --catalog brains/jensen research --transcripts "inference tokens power"
python3 -m brainforge.cli.main --catalog brains/jensen board "liderazgo y decisiones"
```

La primera consulta compara notas por tema. La segunda busca palabras en inglés
en las transcripciones locales y devuelve hasta tres videos distintos, con
enlaces al inicio del fragmento. Usa términos concretos, sin palabras de enlace.
La tercera selecciona una nota para el board. La selección es léxica y no infiere
consenso entre fuentes.

## Inventario de la importación

La [lista original](urls.txt) aportó 2,383 fragmentos. Para reconstruirla con
yt-dlp instalado, ejecuta `python3 -m examples.import_jensen_corpus`. Reutiliza
importaciones válidas, informa de los fallos y devuelve código 1 si quedó
alguna fuente pendiente. El video de Dell se importa por separado con BF-007.
Los conteos pertenecen a esta ejecución y pueden cambiar si cambian los subtítulos.

| Fuente | Duración | Fragmentos |
|---|---:|---:|
| [Joe Rogan Experience #2422 - Jensen Huang](https://www.youtube.com/watch?v=3hptKYix4X8) | 2:28:26 | 285 |
| [How NVIDIA's Jensen Huang Wants to be Remembered](https://www.youtube.com/watch?v=7ARBJQn6QkM) | 1:03:03 | 121 |
| [Jensen Huang – Will Nvidia’s moat persist?](https://www.youtube.com/watch?v=Hrbq66XqtCo) | 1:43:12 | 200 |
| [Jensen Huang: NVIDIA - The $4 Trillion Company & the AI Revolution · Lex Fridman Podcast #494](https://www.youtube.com/watch?v=vif8NQcjVf0) | 2:25:58 | 280 |
| [Jensen Huang: Nvidia's Future, Physical AI, Rise of the Agent, Inference Explosion, AI PR Crisis](https://www.youtube.com/watch?v=gwW8GKwHB3I) | 1:06:06 | 127 |
| [NVIDIA: OpenAI, Future of Compute, and the American Dream  · BG2 w/ Bill Gurley and Brad Gerstner](https://www.youtube.com/watch?v=pE6sw_E9Gh0) | 1:44:14 | 201 |
| [How Jensen Thinks](https://www.youtube.com/watch?v=3pY0KWwVAV4) | 1:40:45 | 196 |
| [Jensen Huang: Founder and CEO of NVIDIA](https://www.youtube.com/watch?v=8FOdAc_i_tM) | 1:26:49 | 166 |
| [NVIDIA’s Jensen Huang on Reasoning Models, Robotics, and Refuting the “AI Bubble” Narrative](https://www.youtube.com/watch?v=k-xtmISBCNE) | 1:16:21 | 147 |
| [Video privado](https://www.youtube.com/watch?v=tsQB0n0YV3k) | — | 0 |
| [If You Truly Want To Understand Jensen Huang, You Need To Take A Good Look At This · 黃仁勳精彩訪談：值得一聽](https://www.youtube.com/watch?v=GFzfOT3Yr-I) | 1:03:06 | 122 |
| [Nvidia's Jensen Huang on AI & the Next Frontier of Growth](https://www.youtube.com/watch?v=m1wfJOqDUv4) | 1:01:23 | 118 |
| [Jensen Huang talks with model builders on Nvidia GTC 2026, full session](https://www.youtube.com/watch?v=GxBrMX1NPiQ) | 1:21:59 | 158 |
| [Jensen Huang & Arthur Mensch: Why Every Nation Needs Its Own AI Strategy](https://www.youtube.com/watch?v=Ww9SkW0Em58) | 1:01:26 | 118 |
| [LIVE: Conversation with NVIDIA CEO Jensen Huang at World Economic forum · Davos · AI](https://www.youtube.com/watch?v=ZQezPbUx0M8) | 1:15:15 | 144 |
| [Jensen Huang on The Future of Computing · AI, Infrastructure & What’s Next](https://youtu.be/PY6TSu3U1Rg) | 0:12:54 | 25 |

El [artículo firmado de NVIDIA](https://blogs.nvidia.com/blog/ai-5-layer-cake/) se consulta mediante las notas editoriales y no forma parte de los 2,408 fragmentos de video.
