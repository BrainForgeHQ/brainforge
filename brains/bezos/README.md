# Jeff Bezos · Perfil documental

BrainForge usa ocho modelos editoriales para analizar decisiones. Cada nota
resume una carta firmada por Jeff Bezos. Las aplicaciones y las preguntas
de evaluación son propuestas de BrainForge. Las cartas describen decisiones
y criterios históricos de Amazon. Las recomendaciones generadas no expresan
la opinión personal actual de Bezos.

| Carta | Qué aporta |
| --- | --- |
| [1997](https://www.aboutamazon.com/news/company-news/amazons-original-1997-letter-to-shareholders) | Horizonte de inversión, seguimiento de retornos y recompra |
| [2015](https://s2.q4cdn.com/299287126/files/doc_financials/annual/2015-Letter-to-Shareholders.PDF) | Revisión de decisiones difíciles de revertir |
| [2016](https://www.aboutamazon.com/news/company-news/2016-letter-to-shareholders) | Clientes, indicadores, reversibilidad y desacuerdos |
| [2017](https://www.aboutamazon.com/news/company-news/2017-letter-to-shareholders) | Calidad por disciplina y esfuerzo necesario |
| [2018](https://www.aboutamazon.com/news/company-news/2018-letter-to-shareholders) | Exploración y transferencia de aprendizajes |
| [2020](https://www.aboutamazon.com/news/company-news/2020-letter-to-shareholders) | Valor para distintos participantes y tiempo del cliente |

Las [16 notas](assets/research/cartas.md) incluyen enlaces al documento
original. Varias notas corresponden a una misma carta. Las huellas del
manifiesto verifican el texto local, sin certificar que el documento remoto
permanezca igual. El perfil no incluye transcripciones ni atribuciones de voz.

Desde la raíz del repositorio se pueden ejecutar las pruebas editoriales
sin conexión. Las pruebas semánticas y estratégicas requieren Ollama local.

```sh
python3 -m brainforge.cli.main --catalog brains/bezos ask --expert bezos --signed-only '¿Qué decisiones son reversibles?'
python3 -m brainforge.cli.main --catalog brains/bezos evaluate --expert bezos
python3 -m brainforge.cli.main --catalog brains/bezos evaluate --expert bezos --semantic
python3 -m brainforge.cli.main --catalog brains/bezos evaluate --expert bezos --strategy
```
