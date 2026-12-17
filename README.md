# TransparencIA tool nodes for AI Builder

Five MCP tool nodes that bring [TransparencIA](https://transparencia-aiod.air-institute.com)'s
news-quality analyses into the AIoD **AI Builder** and **AI Runner**. An agent built with the
LLM-Connector can use them to answer questions such as *"Is this headline clickbait?"* or
*"How balanced is the coverage of this topic?"*.

| Module | Tool | Returns |
|---|---|---|
| NewsExtractor | `search_news` | title, outlet, date, url, category, language, summary |
| ClickbaitDetector | `clickbait_check` | clickbait verdict, what the headline withholds, headline score, sensationalism |
| JournalisticQualityScorer | `quality_score` | stars, total and five criteria with a justification each |
| BiasDetector | `bias_check` | orientation, ideological position and uncertainty, impartiality, loaded language, source balance |
| SourceIntelligence | `source_check` | sourcing quality, source balance and a per-outlet summary |

Each node also has a `*_health()` tool.

## What the nodes do and do not do

- They **read analyses already published** on the TransparencIA website, through its public
  search endpoint. They do not analyse new articles and need no API key.
- They return no author data and no article text.
- Every result says whether its analysis is AI-generated (`ai_generated_analysis`,
  `ai_generated_fields`), so the agent can disclose it.
- Fields that were not assessed for an older article come back as `null`.
- Every call is capped: at most 5 results and a 200-character query. A rate-limited (429) or
  failed request is retried with backoff, and the whole call stays under the LLM-Connector's
  45-second tool timeout. Errors come back as `{"error": "..."}`, never as an exception.
- Scales are explained on the website's methodology page.

## Images

```
ghcr.io/airinstitute/transparencia-aibuilder-news-extractor
ghcr.io/airinstitute/transparencia-aibuilder-clickbait-detector
ghcr.io/airinstitute/transparencia-aibuilder-journalistic-quality-scorer
ghcr.io/airinstitute/transparencia-aibuilder-bias-detector
ghcr.io/airinstitute/transparencia-aibuilder-source-intelligence
```

They are built by `.github/workflows/publish.yml` when a `v*` tag is pushed.

## Using them in AI Builder

1. Add the LLM-Connector and the nodes you need to a pipeline in the Design Studio.
2. Wire each node: `llm-connector.McpClientOut → <node>.McpUplink` and
   `<node>.McpDownlink → llm-connector.McpClientIn`.
3. Deploy the pipeline to AI Runner and ask your question.

All nodes share the same `tool.proto`, the generic MCP tool-node interface from AI Builder's
own documentation, so they plug into the LLM-Connector like any other AI Builder tool node.

## Building and testing locally

```
docker build --build-arg MCP_SERVER_FILE=bias_detector_server.py -t transparencia-aibuilder-bias-detector .
docker run --rm -p 8061:8061 transparencia-aibuilder-bias-detector
```

Without Docker:

```
pip install -r requirements.txt
python tests/test_offline.py
python tests/test_tools.py
python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. tool.proto
python tests/e2e_grpc.py bias_detector_server.py bias_check
```

`TRANSPARENCIA_API_URL` overrides the endpoint the nodes read from.

## Licence

Code written by AIR Institute is under the MIT License (`LICENSE`). `server.py`, `entrypoint.sh`,
`tool.proto` and the `Dockerfile` come from the AI Builder tool-node template published in the
[AI Builder documentation](https://gitlab.eclipse.org/eclipse/graphene/tutorials) and stay under
the Apache License 2.0 (`LICENSES/Apache-2.0.txt`). See `NOTICE`.
