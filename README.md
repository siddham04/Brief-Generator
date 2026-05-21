<div align="center" id="top">

<img src="https://github.com/assafelovic/gpt-researcher/assets/13554167/20af8286-b386-44a5-9a83-3be1365139c3" alt="Logo" width="80">

####

[![Website](https://img.shields.io/badge/Official%20Website-gptr.dev-teal?style=for-the-badge&logo=world&logoColor=white&color=0891b2)](https://gptr.dev)
[![Documentation](https://img.shields.io/badge/Documentation-DOCS-f472b6?logo=googledocs&logoColor=white&style=for-the-badge)](https://docs.gptr.dev)
[![Discord](https://img.shields.io/discord/1127851779011391548?logo=discord&logoColor=white&label=Discord&color=34b76a&style=for-the-badge)](https://discord.gg/QgZXvJAccX)

[![PyPI version](https://img.shields.io/pypi/v/gpt-researcher?logo=pypi&logoColor=white&style=flat)](https://badge.fury.io/py/gpt-researcher)
![GitHub Release](https://img.shields.io/github/v/release/assafelovic/gpt-researcher?style=flat&logo=github)
[![Open In Colab](https://img.shields.io/static/v1?message=Open%20in%20Colab&logo=googlecolab&labelColor=grey&color=yellow&label=%20&style=flat&logoSize=40)](https://colab.research.google.com/github/assafelovic/gpt-researcher/blob/master/docs/docs/examples/pip-run.ipynb)
[![Docker Image Version](https://img.shields.io/docker/v/elestio/gpt-researcher/latest?arch=amd64&style=flat&logo=docker&logoColor=white&color=1D63ED)](https://hub.docker.com/r/gptresearcher/gpt-researcher)
[![Twitter Follow](https://img.shields.io/twitter/follow/assaf_elovic?style=social)](https://twitter.com/assaf_elovic)

[English](README.md) | [中文](README-zh_CN.md) | [日本語](README-ja_JP.md) | [한국어](README-ko_KR.md)

</div>

# GPT Researcher

**GPT Researcher is an open deep research agent designed for both web and local research on any given task.**

The agent produces detailed, factual, and unbiased research reports with citations. It provides a full suite of customization options to create tailor-made and domain-specific research agents. Inspired by [Plan-and-Solve](https://arxiv.org/abs/2305.04091) and [RAG](https://arxiv.org/abs/2005.11401) papers, GPT Researcher addresses misinformation, speed, determinism, and reliability by offering stable performance and increased speed through parallelized agent work.

**Our mission is to empower individuals and organizations with accurate, unbiased, and factual information through AI.**

---

## Table of Contents

- [Why GPT Researcher?](#why-gpt-researcher)
- [Architecture Overview](#architecture-overview)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Usage](#usage)
- [Report Types](#report-types)
- [Configuration](#configuration)
- [Frontend Applications](#frontend-applications)
- [Multi-Agent System](#multi-agent-system)
- [MCP Integration](#mcp-integration)
- [Docker Deployment](#docker-deployment)
- [Documentation Links](#documentation-links)
- [Contributing](#contributing)

---

## Why GPT Researcher?

- Objective conclusions for manual research can take weeks, requiring vast resources and time.
- LLMs trained on outdated information can hallucinate, becoming irrelevant for current research tasks.
- Current LLMs have token limitations, insufficient for generating long research reports.
- Limited web sources in existing services lead to misinformation and shallow results.
- Selective web sources can introduce bias into research tasks.

## Demo

<a href="https://www.youtube.com/watch?v=f60rlc_QCxE" target="_blank" rel="noopener">
  <img src="https://github.com/user-attachments/assets/ac2ec55f-b487-4b3f-ae6f-b8743ad296e4" alt="Demo video" width="800" />
</a>

---

## Architecture Overview

The core idea is to utilize **planner** and **execution** agents. The planner generates research questions, while the execution agents gather relevant information. The publisher then aggregates all findings into a comprehensive report.

<div align="center">
<img align="center" height="600" src="https://github.com/assafelovic/gpt-researcher/assets/13554167/4ac896fd-63ab-4b77-9688-ff62aafcc527">
</div>

**High-Level Steps:**

1. **Agent Selection** — An LLM chooses a task-specific agent role based on the research query.
2. **Query Planning** — The planner generates sub-queries that collectively form an objective opinion on the task.
3. **Web Search & Scraping** — A crawler agent gathers information for each sub-query using configurable search engines and web scrapers.
4. **Context Compression** — Each scraped resource is chunked, embedded, and filtered by similarity to retain only relevant content.
5. **Report Generation** — An LLM aggregates all filtered context into a final, cited research report.

For detailed architecture documentation, see [docs/architecture.md](docs/architecture.md).
For the complete pipeline workflow, see [docs/workflow.md](docs/workflow.md).

---

## Project Structure

```
gpt-researcher/
├── main.py                        # Entry point — starts the FastAPI server
├── cli.py                         # CLI interface for running research from terminal
├── pyproject.toml                 # Project metadata and dependencies
├── requirements.txt               # Python dependencies
├── docker-compose.yml             # Multi-service Docker orchestration
├── Dockerfile                     # Main Docker image
├── .env.example                   # Environment variables template
│
├── gpt_researcher/                # Core research package
│   ├── agent.py                   # GPTResearcher — main orchestrator class
│   ├── prompts.py                 # All LLM prompt templates
│   ├── config/                    # Configuration system
│   ├── actions/                   # Atomic operations (search, scrape, report)
│   ├── skills/                    # High-level skills (researcher, writer, browser)
│   ├── retrievers/                # Search engine integrations (Tavily, Google, etc.)
│   ├── scraper/                   # Web scraping backends (BS4, Firecrawl, etc.)
│   ├── context/                   # Context compression and retrieval
│   ├── memory/                    # Embedding provider abstractions
│   ├── llm_provider/             # LLM provider factory (OpenAI, Anthropic, etc.)
│   ├── document/                  # Document loaders (PDF, DOCX, web)
│   ├── vector_store/              # Vector store wrapper
│   ├── mcp/                       # Model Context Protocol client
│   └── utils/                     # Utilities (costs, logging, rate limiting)
│
├── backend/                       # FastAPI server
│   ├── server/                    # App, WebSocket manager, routes
│   ├── report_type/               # Report runners (basic, detailed, deep)
│   ├── chat/                      # Chat-with-report functionality
│   └── memory/                    # Research and draft state
│
├── frontend/                      # Next.js frontend
│   └── nextjs/                    # App router, components, hooks
│
├── multi_agents/                  # LangGraph multi-agent system
│   ├── agents/                    # Agent roles (editor, researcher, writer, etc.)
│   └── memory/                    # Research and draft state
│
├── tests/                         # Test suite
├── evals/                         # Evaluation scripts
├── docs/                          # Docusaurus documentation site
├── outputs/                       # Generated reports (runtime)
├── data/                          # Report store (runtime)
└── logs/                          # Application logs (runtime)
```

---

## Getting Started

### Prerequisites

- Python 3.11 or later
- Node.js 18+ (for the Next.js frontend)
- API keys: `OPENAI_API_KEY` and `TAVILY_API_KEY` (minimum)

### Installation

```bash
git clone https://github.com/assafelovic/gpt-researcher.git
cd gpt-researcher
```

Set up environment variables:

```bash
cp .env.example .env
# Edit .env with your API keys
```

Install dependencies and start the server:

```bash
pip install -r requirements.txt
python -m uvicorn main:app --reload
```

Visit [http://localhost:8000](http://localhost:8000) to start researching.

### Install as PIP Package

```bash
pip install gpt-researcher
```

```python
from gpt_researcher import GPTResearcher
import asyncio

async def main():
    researcher = GPTResearcher(query="Why is Nvidia stock going up?")
    await researcher.conduct_research()
    report = await researcher.write_report()
    print(report)

asyncio.run(main())
```

---

## Usage

### Programmatic (Python)

```python
from gpt_researcher import GPTResearcher

researcher = GPTResearcher(
    query="Your research question",
    report_type="research_report",    # or "detailed_report", "deep_research"
    report_source="web",              # or "local", "hybrid", "vectorstore"
    tone="objective",
    source_urls=None,                 # optional: restrict to specific URLs
    query_domains=None,               # optional: restrict to specific domains
)

await researcher.conduct_research()
report = await researcher.write_report()
```

### REST API

```bash
curl -X POST http://localhost:8000/report/ \
  -H "Content-Type: application/json" \
  -d '{"task": "Your research question", "report_type": "research_report"}'
```

### WebSocket (Real-Time Streaming)

Connect to `ws://localhost:8000/ws` and send:

```json
{"type": "start", "task": "Your research question", "report_type": "research_report"}
```

The server streams logs, progress updates, and the final report in real-time.

### CLI

```bash
python cli.py
```

---

## Report Types

| Type | Description | Speed | Depth |
|------|-------------|-------|-------|
| **Basic Report** (`research_report`) | Single-pass research with sub-query planning | Fast (~2 min) | Standard |
| **Detailed Report** (`detailed_report`) | Multi-subtopic report with introduction, body sections, and conclusion | Medium (~5 min) | High |
| **Deep Research** (`deep_research`) | Recursive tree-like exploration with configurable depth and breadth | Slow (~5-10 min) | Very High |
| **Multi-Agent** (`multi_agents`) | Team of specialized LangGraph agents (editor, researcher, reviewer, writer, publisher) | Slow (~10 min) | Very High |

---

## Configuration

All configuration is managed via environment variables or a JSON config file. Key settings:

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | OpenAI API key |
| `TAVILY_API_KEY` | — | Tavily search API key |
| `FAST_LLM` | `gpt-4o-mini` | Model for fast tasks (sub-query generation) |
| `SMART_LLM` | `gpt-4.1` | Model for smart tasks (report writing) |
| `STRATEGIC_LLM` | `o4-mini` | Model for strategic tasks (planning) |
| `RETRIEVER` | `tavily` | Search engine (tavily, google, bing, duckduckgo, serper, etc.) |
| `SCRAPER` | `bs` | Web scraper (bs, firecrawl, browser, nodriver, tavily_extract) |
| `EMBEDDING_PROVIDER` | `openai` | Embedding provider |
| `SIMILARITY_THRESHOLD` | `0.35` | Minimum similarity for context filtering |
| `MAX_SEARCH_RESULTS_PER_QUERY` | `5` | Results per search query |
| `TOTAL_WORDS` | `3000` | Target report word count |
| `REPORT_FORMAT` | `APA` | Citation format |
| `DOC_PATH` | `./my-docs` | Local documents directory |
| `CURATE_SOURCES` | `false` | Enable LLM-based source ranking |
| `IMAGE_GENERATION_ENABLED` | `false` | Enable AI-generated inline images |

See `.env.example` for the complete list.

---

## Frontend Applications

### Next.js (Production)

```bash
cd frontend/nextjs
npm install
npm run dev
```

Visit [http://localhost:3000](http://localhost:3000). The frontend proxies API calls to the FastAPI backend at `localhost:8000`.

Features:
- Real-time research streaming via WebSocket
- Research history with persistence
- Multiple layout modes (standard, copilot, mobile)
- Chat with completed research reports
- PDF, DOCX, and Markdown export

### Static Frontend (Lightweight)

The FastAPI server also serves a lightweight static HTML frontend at [http://localhost:8000](http://localhost:8000).

---

## Multi-Agent System

The multi-agent system uses [LangGraph](https://python.langchain.com/v0.1/docs/langgraph/) to coordinate specialized agents:

```
Browser (initial research) → Planner (section outline)
  → Human (optional feedback) → Researcher (parallel per-section research)
    → Reviewer ⇄ Reviser (quality loop) → Writer → Publisher
```

| Agent | Role |
|-------|------|
| **Browser** | Initial broad research using GPTResearcher |
| **Editor/Planner** | Creates a structured section outline |
| **Human** | Optional human-in-the-loop feedback |
| **Researcher** | Deep research per section |
| **Reviewer** | Evaluates draft quality |
| **Reviser** | Improves draft based on review |
| **Writer** | Composes intro, conclusion, TOC, references |
| **Publisher** | Outputs PDF, DOCX, Markdown |

Start with:

```bash
python multi_agents/main.py
```

---

## MCP Integration

GPT Researcher supports [Model Context Protocol](https://docs.gptr.dev/docs/gpt-researcher/retrievers/mcp-configs) for connecting to specialized data sources:

```bash
export RETRIEVER=tavily,mcp
```

```python
researcher = GPTResearcher(
    query="Your question",
    mcp_configs=[{
        "name": "github",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-github"],
        "env": {"GITHUB_TOKEN": os.getenv("GITHUB_TOKEN")}
    }]
)
```

---

## Docker Deployment

```bash
cp .env.example .env
# Edit .env with your API keys
docker-compose up --build
```

Services:
- **gpt-researcher** (FastAPI): `localhost:8000`
- **gptr-nextjs** (Next.js): `localhost:3000`

---

## Documentation Links

- [Official Website](https://gptr.dev)
- [Documentation](https://docs.gptr.dev)
- [Getting Started Guide](https://docs.gptr.dev/docs/gpt-researcher/getting-started)
- [PIP Package Docs](https://docs.gptr.dev/docs/gpt-researcher/gptr/pip-package)
- [Deep Research Guide](https://docs.gptr.dev/docs/gpt-researcher/gptr/deep_research)
- [Multi-Agent Docs](https://docs.gptr.dev/docs/gpt-researcher/multi_agents/langgraph)
- [MCP Integration Guide](https://docs.gptr.dev/docs/gpt-researcher/retrievers/mcp-configs)
- [Frontend Docs](https://docs.gptr.dev/docs/gpt-researcher/frontend/introduction)
- [Architecture Details](docs/architecture.md)
- [Workflow Pipeline](docs/workflow.md)

---

## Contributing

We highly welcome contributions! Please check out [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

See our [roadmap](https://trello.com/b/3O7KBePw/gpt-researcher-roadmap) and join the [Discord community](https://discord.gg/QgZXvJAccX).

<a href="https://github.com/assafelovic/gpt-researcher/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=assafelovic/gpt-researcher" />
</a>

## Support / Contact

- [Community Discord](https://discord.gg/spBgZmm3Xe)
- Author Email: assaf.elovic@gmail.com

## Disclaimer

This project, GPT Researcher, is an experimental application and is provided "as-is" without any warranty, express or implied. We are sharing codes for academic purposes under the Apache 2 license. Nothing herein is academic advice, and NOT a recommendation to use in academic or research papers.

---

<p align="center">
<a href="https://star-history.com/#assafelovic/gpt-researcher">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=assafelovic/gpt-researcher&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=assafelovic/gpt-researcher&type=Date" />
    <img alt="Star History Chart" src="https://api.star-history.com/svg?repos=assafelovic/gpt-researcher&type=Date" />
  </picture>
</a>
</p>

<p align="right">
  <a href="#top">Back to Top</a>
</p>
