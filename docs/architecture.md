# GPT Researcher — System Architecture

This document provides a comprehensive technical reference for every module, file, and subsystem in the GPT Researcher codebase.

---

## Table of Contents

- [1. System Overview](#1-system-overview)
- [2. Core Package — gpt_researcher/](#2-core-package--gpt_researcher)
- [3. Backend Server — backend/](#3-backend-server--backend)
- [4. Multi-Agent System — multi_agents/](#4-multi-agent-system--multi_agents)
- [5. Frontend — frontend/](#5-frontend--frontend)
- [6. Module-by-Module Reference](#6-module-by-module-reference)
- [7. Data Flow Across Layers](#7-data-flow-across-layers)
- [8. Configuration System](#8-configuration-system)
- [9. Supported Integrations](#9-supported-integrations)

---

## 1. System Overview

GPT Researcher is a three-layer architecture:

```
┌──────────────────────────────────────────────────────────────┐
│                    PRESENTATION LAYER                         │
│                                                              │
│  Next.js Frontend (localhost:3000)                            │
│  ├─ App Router (page.tsx, research/[id]/page.tsx)            │
│  ├─ WebSocket client (real-time streaming)                   │
│  ├─ REST client (report CRUD, chat)                          │
│  └─ Research history (localStorage + backend store)          │
│                                                              │
│  Static Frontend (localhost:8000, served by FastAPI)          │
└────────────────────────┬─────────────────────────────────────┘
                         │ WebSocket / REST
┌────────────────────────▼─────────────────────────────────────┐
│                    APPLICATION LAYER                          │
│                                                              │
│  FastAPI Backend (backend/server/)                            │
│  ├─ WebSocket manager (streaming, logs handler)              │
│  ├─ Report type dispatcher (basic, detailed, deep)           │
│  ├─ Report store (JSON file CRUD)                            │
│  ├─ Chat handler (conversational memory)                     │
│  └─ File generator (PDF, DOCX, Markdown)                     │
│                                                              │
│  Multi-Agent System (multi_agents/)                          │
│  └─ LangGraph workflow (editor → researcher → writer → pub)  │
└────────────────────────┬─────────────────────────────────────┘
                         │
┌────────────────────────▼─────────────────────────────────────┐
│                    RESEARCH LAYER                             │
│                                                              │
│  GPTResearcher (gpt_researcher/agent.py)                     │
│  ├─ Skills: ResearchConductor, ReportGenerator,              │
│  │          ContextManager, BrowserManager, SourceCurator,   │
│  │          DeepResearchSkill, ImageGenerator                │
│  ├─ Actions: search, scrape, plan, compress, generate        │
│  ├─ Retrievers: Tavily, Google, Bing, DuckDuckGo, Exa, ...  │
│  ├─ Scrapers: BeautifulSoup, Firecrawl, Browser, PyMuPDF    │
│  ├─ LLM Providers: OpenAI, Anthropic, Google, Ollama, ...   │
│  ├─ Embeddings: OpenAI, Cohere, Ollama, Voyage, ...         │
│  └─ Context: chunking, embedding, similarity filtering       │
└──────────────────────────────────────────────────────────────┘
```

---

## 2. Core Package — `gpt_researcher/`

### 2.1 `agent.py` — GPTResearcher (Main Orchestrator)

The central class that coordinates the entire research pipeline.

**Key Attributes:**
- `query` — the research question
- `report_type` — "research_report", "detailed_report", "deep_research"
- `report_source` — "web", "local", "hybrid", "vectorstore", "langchain_documents", "azure"
- `context` — accumulated research findings (list of strings)
- `visited_urls` — set of already-scraped URLs
- `research_sources` — curated source list

**Key Methods:**
- `conduct_research()` — runs the full research pipeline, populates `self.context`
- `write_report()` — generates a report from accumulated context
- `write_introduction()`, `write_conclusion()` — standalone section generators
- `write_report_by_type()` — dispatches to the correct report format
- `get_subtopics()` — generates subtopics for detailed reports

**Skills Instantiated:**
| Skill | Class | Purpose |
|-------|-------|---------|
| `research_conductor` | `ResearchConductor` | Orchestrates search → scrape → compress |
| `report_generator` | `ReportGenerator` | Writes the final report |
| `context_manager` | `ContextManager` | Similarity-based context filtering |
| `scraper_manager` | `BrowserManager` | URL scraping and image extraction |
| `source_curator` | `SourceCurator` | LLM-based source ranking |

### 2.2 `prompts.py` — Prompt Templates

All LLM prompts used throughout the system:
- Agent role selection prompts
- Sub-query generation prompts
- Report generation prompts (per report type)
- Source curation prompts
- Subtopic generation prompts
- Introduction and conclusion prompts

### 2.3 `config/` — Configuration System

**`config.py`** — `Config` class:
- Loads from JSON file or `DEFAULT_CONFIG` dict
- Every setting can be overridden via environment variables
- Parses comma-separated lists (e.g., `RETRIEVER=tavily,google`)

**`variables/default.py`** — Default values:
- LLMs: `gpt-4o-mini` (fast), `gpt-4.1` (smart), `o4-mini` (strategic)
- Embedding: `openai` with `text-embedding-3-small`
- Retriever: `tavily`
- Scraper: `bs` (BeautifulSoup)
- Report: APA format, 3000 words, English
- Similarity threshold: 0.35

### 2.4 `actions/` — Atomic Operations

| File | Functions | Purpose |
|------|-----------|---------|
| `retriever.py` | `get_retrievers()` | Maps retriever names to classes |
| `query_processing.py` | `get_search_results()`, `plan_research_outline()` | Run searches, generate sub-queries via LLM |
| `web_scraping.py` | `scrape_urls()` | Parallel URL scraping with WorkerPool |
| `agent_creator.py` | `choose_agent()` | LLM picks agent name and role |
| `report_generation.py` | `generate_report()`, `write_conclusion()`, `write_report_introduction()`, `generate_draft_section_titles()` | Report section generation |
| `markdown_processing.py` | `extract_headers()`, `extract_sections()`, `table_of_contents()`, `add_references()` | Markdown parsing and formatting |
| `utils.py` | `stream_output()` | WebSocket streaming helper |

### 2.5 `skills/` — High-Level Skills

| File | Class | Purpose |
|------|-------|---------|
| `researcher.py` | `ResearchConductor` | Full research flow: plan → search → scrape → compress. Routes by `report_source` (web, local, hybrid, vectorstore). Runs sub-queries in parallel via `asyncio.gather`. |
| `writer.py` | `ReportGenerator` | Generates complete reports. Handles subtopic reports for detailed mode. Manages image embedding. |
| `context_manager.py` | `ContextManager` | Wraps `ContextCompressor` for similarity search. Gets relevant content by query from scraped data. |
| `browser.py` | `BrowserManager` | Manages URL scraping via `scrape_urls()`. Selects and scores relevant images. Saves scraped data to files. |
| `curator.py` | `SourceCurator` | Optional LLM-based source ranking and filtering. Enabled via `CURATE_SOURCES=true`. |
| `deep_research.py` | `DeepResearchSkill` | Recursive tree-like research with configurable depth and breadth. Accumulates context across branches. |
| `image_generator.py` | `ImageGenerator` | Plans image descriptions from research context. Generates images via Google Gemini. Embeds inline in reports. |

### 2.6 `retrievers/` — Search Engine Integrations

Each retriever implements the same interface:
- **Constructor:** `(query, headers=None, query_domains=None)`
- **Method:** `search(max_results=N)` → `[{"title", "href", "body"}, ...]`

| Retriever | File | API/Source | Domain Filtering |
|-----------|------|------------|-----------------|
| `tavily` | `tavily/tavily_search.py` | Tavily API | `include_domains`, `exclude_domains` |
| `google` | `google/google.py` | Google Custom Search | `site:` operator |
| `bing` | `bing/bing.py` | Bing Web Search v7 | No |
| `duckduckgo` | `duckduckgo/duckduckgo.py` | DDG (no API key) | No |
| `serper` | `serper/serper.py` | Serper (Google) | `site:` operator |
| `serpapi` | `serpapi/serpapi.py` | SerpApi | `site:` operator |
| `searchapi` | `searchapi/searchapi.py` | SearchApi.io | No |
| `searx` | `searx/searx.py` | SearxNG (self-hosted) | No |
| `arxiv` | `arxiv/arxiv.py` | Arxiv API | N/A |
| `exa` | `exa/exa.py` | Exa API (neural) | No |
| `pubmed_central` | `pubmed_central/pubmed_central.py` | PubMed Central | N/A |
| `semantic_scholar` | `semantic_scholar/semantic_scholar.py` | Semantic Scholar | N/A |
| `custom` | `custom/custom.py` | Custom HTTP endpoint | Configurable |
| `mcp` | `mcp/retriever.py` | Model Context Protocol | N/A |

**`utils.py`** — `VALID_RETRIEVERS` list, `get_all_retriever_names()` for dynamic discovery.

### 2.7 `scraper/` — Web Scraping

**`scraper.py`** — Router: `get_scraper(link)` auto-selects scraper based on URL:
- `.pdf` → PyMuPDFScraper
- `arxiv.org` → ArxivScraper
- `linkedin.com` → LinkedInScraper
- Otherwise → configured scraper from `SCRAPER` env var

| Scraper | File | Method | When Used |
|---------|------|--------|-----------|
| `bs` | `beautiful_soup/beautiful_soup.py` | `requests` + lxml | Default for all HTML |
| `web_base_loader` | `web_base_loader/web_base_loader.py` | LangChain WebBaseLoader | Alternative HTML |
| `browser` | `browser/browser.py` | Selenium (Chrome/Firefox) | JS-rendered pages |
| `nodriver` | `browser/nodriver_scraper.py` | zendriver (async) | JS-rendered, rate-limited |
| `firecrawl` | `firecrawl/firecrawl.py` | Firecrawl SDK | Managed scraping |
| `tavily_extract` | `tavily_extract/tavily_extract.py` | Tavily extract API | Tavily users |
| `pymupdf` | `pymupdf/pymupdf.py` | PyMuPDF | PDF files |
| `arxiv` | `arxiv/arxiv.py` | LangChain ArxivRetriever | Arxiv papers |
| `linkedin` | `linkedin/linkedin.py` | Custom | LinkedIn profiles |

**Execution Flow:**
1. `Scraper.run()` → `asyncio.gather()` all URLs concurrently
2. `extract_data_from_url()` → `worker_pool.throttle()` for concurrency control
3. Each scraper returns `(content, image_urls, title)`
4. Content < 100 chars → discarded as empty

**`utils.py`** — Image scoring (`get_relevant_images`), HTML cleaning (`clean_soup`), text extraction.

### 2.8 `context/` — Context Compression

**`compression.py`:**

| Class | Purpose |
|-------|---------|
| `ContextCompressor` | Chunks text (1000 chars, 100 overlap) → embeds → filters by similarity (threshold 0.35) → returns relevant passages |
| `VectorstoreCompressor` | Similarity search against an existing vector store |
| `WrittenContentCompressor` | Filters previously written sections by relevance (for detailed reports) |

**`retriever.py`:**
- `SearchAPIRetriever` — wraps scraped pages as LangChain `Document` objects
- `SectionRetriever` — wraps written sections as `Document` objects

### 2.9 `memory/` — Embedding Providers

**`embeddings.py`** — `Memory` class:
- Factory that returns LangChain embedding instances
- Supported: `openai`, `azure_openai`, `cohere`, `google_vertexai`, `google_genai`, `fireworks`, `ollama`, `together`, `mistralai`, `huggingface`, `nomic`, `voyageai`, `dashscope`, `bedrock`, `aimlapi`, `custom`, `netmind`, `gigachat`
- Default: `text-embedding-3-small` via OpenAI

### 2.10 `llm_provider/` — LLM Provider Abstraction

**`generic/base.py`** — `GenericLLMProvider`:
- `from_provider(provider, **kwargs)` — factory returning LangChain chat model
- Supports 25+ providers (OpenAI, Anthropic, Google, Ollama, Groq, Bedrock, etc.)
- Handles temperature-unsupported models (o1, o3, o4, deepseek-reasoner)
- Handles reasoning effort models
- Custom OpenAI-compatible endpoints via `OPENAI_BASE_URL`

**`image/image_generator.py`** — Google Gemini image generation for inline report images.

### 2.11 `document/` — Document Loaders

| File | Class | Purpose |
|------|-------|---------|
| `document.py` | `DocumentLoader` | Loads local documents (PDF, DOCX, TXT, CSV, MD, PPTX) |
| `online_document.py` | `OnlineDocumentLoader` | Fetches and processes online documents |
| `langchain_document.py` | `LangChainDocumentLoader` | Wraps pre-loaded LangChain documents |
| `azure_document_loader.py` | `AzureDocumentLoader` | Azure Cognitive Services document processing |

### 2.12 `mcp/` — Model Context Protocol

| File | Purpose |
|------|---------|
| `client.py` | MCP client connection management |
| `tool_selector.py` | LLM selects 2-3 relevant MCP tools per query |
| `research.py` | Executes MCP tool calls for research |
| `streaming.py` | Streams MCP results to WebSocket |

### 2.13 `vector_store/` — Vector Store

**`vector_store.py`** — `VectorStoreWrapper`: wraps LangChain vector stores for similarity search. Used when `report_source=vectorstore`.

### 2.14 `utils/` — Utilities

| File | Key Functions/Classes | Purpose |
|------|----------------------|---------|
| `llm.py` | `get_llm()`, `create_chat_completion()`, `construct_subtopics()` | LLM helper functions with retry logic (up to 10 retries) |
| `tools.py` | `create_chat_completion_with_tools()`, `create_search_tool()` | Tool-enabled LLM calls |
| `workers.py` | `WorkerPool` | Thread pool + async semaphore for concurrency control |
| `rate_limiter.py` | `GlobalRateLimiter` | Singleton rate limiter for API calls |
| `costs.py` | `estimate_llm_cost()`, `estimate_embedding_cost()` | Token counting and cost estimation |
| `validators.py` | `Subtopic`, `Subtopics` | Pydantic models for structured output |
| `enum.py` | `ReportType`, `ReportSource`, `Tone` | Enumerations |
| `logger.py` | Logging utilities | Structured logging |
| `logging_config.py` | Log configuration | File and console handlers |

---

## 3. Backend Server — `backend/`

### 3.1 `server/app.py` — FastAPI Application

**Lifespan:** Creates `outputs/` directory, mounts static files.

**CORS:** Allows `localhost:3000`, `127.0.0.1:3000`, `https://app.gptr.dev` (configurable via `CORS_ALLOW_ORIGINS`).

**Routes:**

| Method | Path | Handler | Purpose |
|--------|------|---------|---------|
| GET | `/` | `read_root` | Serve static frontend |
| POST | `/report/` | `write_report` | Generate report (sync or background) |
| GET | `/report/{id}` | `get_report` | Download DOCX file |
| GET | `/api/reports` | — | List all reports |
| GET | `/api/reports/{id}` | — | Get report by ID |
| POST | `/api/reports` | — | Create/update report |
| PUT | `/api/reports/{id}` | — | Update report |
| DELETE | `/api/reports/{id}` | — | Delete report |
| POST | `/api/chat` | — | Chat (no report context) |
| GET | `/api/reports/{id}/chat` | — | Get chat messages |
| POST | `/api/reports/{id}/chat` | — | Chat with report context |
| POST | `/api/multi_agents` | — | Run multi-agent research |
| WS | `/ws` | WebSocket | Real-time research streaming |

### 3.2 `server/websocket_manager.py` — WebSocket Manager

- `WebSocketManager`: manages active connections, message queues, sender tasks
- `connect()` / `disconnect()`: connection lifecycle
- `start_streaming()`: dispatches to `run_agent()`
- `run_agent()`: routes to `BasicReport`, `DetailedReport`, or `run_research_task()` (multi-agent)

### 3.3 `server/server_utils.py` — WebSocket Command Handler

- `handle_websocket_communication()`: message loop that routes commands
- `handle_start_command()`: parses research parameters, starts streaming
- `handle_human_feedback()`: forwards feedback to multi-agent planner
- `handle_chat_command()`: chat with completed report
- `CustomLogsHandler`: wraps WebSocket for structured log streaming
- `generate_report_files()`: creates PDF, DOCX, Markdown after report completion

### 3.4 `server/report_store.py` — Report Persistence

- `ReportStore`: JSON file-based CRUD at `data/reports.json`
- Async file I/O with `asyncio.Lock` for concurrency safety
- Operations: `list_reports`, `get_report`, `upsert_report`, `delete_report`

### 3.5 `report_type/` — Report Type Runners

| Type | File | Flow |
|------|------|------|
| `basic_report` | `basic_report/basic_report.py` | `GPTResearcher.conduct_research()` → `write_report()` |
| `detailed_report` | `detailed_report/detailed_report.py` | Research → subtopics → per-subtopic research → intro + sections + conclusion |
| `deep_research` | `deep_research/main.py` | Recursive deep research via `DeepResearchSkill` |

### 3.6 `chat/` — Chat with Reports

- `ChatAgentWithMemory`: LangChain-based conversational agent
- Uses report text as context for follow-up questions
- Maintains conversation history

---

## 4. Multi-Agent System — `multi_agents/`

### 4.1 Architecture

Built on [LangGraph](https://python.langchain.com/v0.1/docs/langgraph/) — a graph-based orchestration framework for LLM agents.

### 4.2 `agents/orchestrator.py` — Chief Editor

The `ChiefEditorAgent` defines the LangGraph workflow:

```python
StateGraph(ResearchState)
  .add_node("browser",    ResearchAgent)       # Initial research
  .add_node("planner",    EditorAgent)         # Plan sections
  .add_node("human",      HumanAgent)          # Optional feedback
  .add_node("researcher", EditorAgent)         # Parallel research
  .add_node("writer",     WriterAgent)         # Compose report
  .add_node("publisher",  PublisherAgent)      # Export files
  .add_edge(START → "browser" → "planner" → "human")
  .add_conditional_edge("human", accept|revise)
  .add_edge("researcher" → "writer" → "publisher" → END)
```

### 4.3 Agent Roles

| Agent | File | Description |
|-------|------|-------------|
| `ResearchAgent` | `researcher.py` | Uses `GPTResearcher` for initial broad research on the topic |
| `EditorAgent` | `editor.py` | As planner: creates section outline from research. As researcher: runs parallel per-section research with review loop. |
| `HumanAgent` | `human.py` | Presents the plan to the user for optional feedback. Routes to accept (continue) or revise (back to planner). |
| `ReviewerAgent` | `reviewer.py` | Evaluates each draft section for quality, accuracy, and completeness |
| `ReviserAgent` | `revisor.py` | Improves draft based on reviewer feedback |
| `WriterAgent` | `writer.py` | Composes introduction, conclusion, table of contents, and references from all sections |
| `PublisherAgent` | `publisher.py` | Generates PDF, DOCX, and Markdown output files |

### 4.4 State Management

**`memory/research.py`** — `ResearchState`:
- `task`, `initial_research`, `sections`, `research_data`
- `title`, `headers`, `date`, `draft`
- `revision_notes`, `human_feedback`

**`memory/draft.py`** — `DraftState` (per-section):
- `task`, `topic`, `draft`, `review`, `revision_notes`

### 4.5 Sub-Workflow (Review Loop)

For each section, the editor runs a sub-graph:
```
Researcher → Reviewer → Reviser → (loop if not accepted) → Final Draft
```

### 4.6 `agents/utils/`

| File | Purpose |
|------|---------|
| `llms.py` | LLM factory for multi-agent system |
| `utils.py` | Shared utilities |
| `views.py` | Output formatting |
| `file_formats.py` | PDF, DOCX, Markdown generators |

---

## 5. Frontend — `frontend/`

### 5.1 `frontend/nextjs/` — Next.js Application

**App Router:**
- `app/page.tsx` — Home page with research input
- `app/research/[id]/page.tsx` — Individual research view
- `app/layout.tsx` — Root layout with providers

**API Routes (Proxy to Backend):**
- `app/api/chat/route.ts` → `POST /api/chat`
- `app/api/reports/route.ts` → `GET/POST /api/reports`
- `app/api/reports/[id]/route.ts` → `GET/PUT/DELETE /api/reports/{id}`
- `app/api/reports/[id]/chat/route.ts` → `GET/POST /api/reports/{id}/chat`

### 5.2 Key Components

| Component | File | Purpose |
|-----------|------|---------|
| `Hero` | `components/Hero.tsx` | Main input form for new research |
| `ResearchForm` | `components/Task/ResearchForm.tsx` | Task configuration (type, source, tone) |
| `Report` | `components/Task/Report.tsx` | Rendered research report |
| `AgentLogs` | `components/Task/AgentLogs.tsx` | Real-time agent activity logs |
| `ResearchContent` | `components/research/ResearchContent.tsx` | Full research view (report + sources + logs) |
| `CopilotResearchContent` | `components/research/CopilotResearchContent.tsx` | Copilot-style research view |
| `ChatInterface` | `components/ResearchBlocks/ChatInterface.tsx` | Chat with completed reports |
| `Sources` | `components/ResearchBlocks/Sources.tsx` | Source list with links |
| `ResearchSidebar` | `components/ResearchSidebar.tsx` | Research history sidebar |

### 5.3 Research Modes

| Mode | Trigger | Communication |
|------|---------|---------------|
| **WebSocket** | Default for most report types | `ws://host/ws` with `start {json}` |
| **LangGraph Cloud** | `multi_agents` + `LANGGRAPH_HOST_URL` set | LangGraph SDK streaming |
| **REST** | Mobile layout | `POST /api/chat` |

### 5.4 State Management

- `GPTResearcher.tsx` — main state container (orderedData, answer, loading, socket)
- `ResearchHistoryContext.tsx` — research history hook with backend sync
- `localStorage` — fallback persistence

---

## 6. Module-by-Module Reference

### What Each File Does

#### Root Level

| File | Purpose |
|------|---------|
| `main.py` | Entry point: loads .env, configures logging, starts uvicorn on port 8000 |
| `cli.py` | Interactive CLI: prompts for query, runs research, prints report |
| `pyproject.toml` | Project metadata, dependencies (v0.14.6), pytest config |
| `setup.py` | Setuptools packaging for `pip install gpt-researcher` |
| `requirements.txt` | Root Python dependencies |
| `docker-compose.yml` | Defines services: gpt-researcher, gptr-nextjs, tests |
| `Dockerfile` | Main Docker image |
| `Dockerfile.fullstack` | Combined frontend + backend image |
| `.env.example` | Template for environment variables |
| `langgraph.json` | LangGraph deployment configuration |

#### `gpt_researcher/`

| File | Purpose |
|------|---------|
| `__init__.py` | Exports `GPTResearcher` class |
| `agent.py` | Main orchestrator: `conduct_research()`, `write_report()` |
| `prompts.py` | All LLM prompt templates |

#### `gpt_researcher/config/`

| File | Purpose |
|------|---------|
| `config.py` | `Config` class: loads settings from JSON/env vars |
| `variables/default.py` | Default configuration values |
| `variables/base.py` | Base configuration schema |

#### `gpt_researcher/actions/`

| File | Purpose |
|------|---------|
| `retriever.py` | Maps retriever names to classes |
| `query_processing.py` | Search execution and sub-query planning |
| `web_scraping.py` | Parallel URL scraping with WorkerPool |
| `agent_creator.py` | LLM-based agent role selection |
| `report_generation.py` | Report section generation (intro, body, conclusion) |
| `markdown_processing.py` | Markdown parsing, TOC, references |
| `utils.py` | WebSocket streaming helper |

#### `gpt_researcher/skills/`

| File | Purpose |
|------|---------|
| `researcher.py` | Full research pipeline orchestration |
| `writer.py` | Report writing and formatting |
| `context_manager.py` | Context filtering via embeddings |
| `browser.py` | URL scraping and image management |
| `curator.py` | LLM-based source ranking |
| `deep_research.py` | Recursive deep research |
| `image_generator.py` | AI image generation for reports |

#### `gpt_researcher/retrievers/`

| File | Purpose |
|------|---------|
| `tavily/tavily_search.py` | Tavily search with depth, topic, date, domain filters |
| `google/google.py` | Google Custom Search API |
| `bing/bing.py` | Bing Web Search v7 |
| `duckduckgo/duckduckgo.py` | DuckDuckGo (no API key required) |
| `serper/serper.py` | Serper Google Search |
| `serpapi/serpapi.py` | SerpApi Google Search |
| `searchapi/searchapi.py` | SearchApi.io |
| `searx/searx.py` | SearxNG self-hosted search |
| `arxiv/arxiv.py` | Arxiv academic paper search |
| `exa/exa.py` | Exa neural/keyword search |
| `pubmed_central/pubmed_central.py` | PubMed Central biomedical search |
| `semantic_scholar/semantic_scholar.py` | Semantic Scholar academic search |
| `custom/custom.py` | Custom HTTP endpoint retriever |
| `mcp/retriever.py` | Model Context Protocol retriever |

#### `gpt_researcher/scraper/`

| File | Purpose |
|------|---------|
| `scraper.py` | Router: selects scraper based on URL |
| `beautiful_soup/beautiful_soup.py` | requests + lxml HTML scraping |
| `web_base_loader/web_base_loader.py` | LangChain WebBaseLoader |
| `browser/browser.py` | Selenium-based JS rendering |
| `browser/nodriver_scraper.py` | zendriver async scraping |
| `firecrawl/firecrawl.py` | Firecrawl SDK managed scraping |
| `tavily_extract/tavily_extract.py` | Tavily extract API |
| `pymupdf/pymupdf.py` | PDF content extraction |
| `arxiv/arxiv.py` | Arxiv paper extraction |
| `linkedin/linkedin.py` | LinkedIn profile scraping |

#### `gpt_researcher/context/`

| File | Purpose |
|------|---------|
| `compression.py` | ContextCompressor (chunk → embed → filter), VectorstoreCompressor, WrittenContentCompressor |
| `retriever.py` | SearchAPIRetriever, SectionRetriever (LangChain BaseRetriever wrappers) |

#### `gpt_researcher/memory/`

| File | Purpose |
|------|---------|
| `embeddings.py` | Memory class: factory for 18+ embedding providers |

#### `gpt_researcher/llm_provider/`

| File | Purpose |
|------|---------|
| `generic/base.py` | GenericLLMProvider: factory for 25+ LLM providers |
| `image/image_generator.py` | Google Gemini image generation |

#### `backend/server/`

| File | Purpose |
|------|---------|
| `app.py` | FastAPI app definition, routes, CORS, static files |
| `websocket_manager.py` | WebSocket connection management, agent dispatch |
| `server_utils.py` | Command handling, CustomLogsHandler, file generation |
| `report_store.py` | JSON-based report CRUD |
| `logging_config.py` | Backend logging configuration |

#### `backend/report_type/`

| File | Purpose |
|------|---------|
| `basic_report/basic_report.py` | Single-pass research → report |
| `detailed_report/detailed_report.py` | Subtopic-based multi-section report |
| `deep_research/main.py` | Recursive deep research runner |

#### `multi_agents/agents/`

| File | Purpose |
|------|---------|
| `orchestrator.py` | ChiefEditorAgent: LangGraph workflow definition |
| `researcher.py` | ResearchAgent: initial research |
| `editor.py` | EditorAgent: planning and per-section research |
| `human.py` | HumanAgent: human-in-the-loop feedback |
| `reviewer.py` | ReviewerAgent: draft quality evaluation |
| `revisor.py` | ReviserAgent: draft improvement |
| `writer.py` | WriterAgent: final report composition |
| `publisher.py` | PublisherAgent: file format export |

---

## 7. Data Flow Across Layers

```
┌─────────────┐
│   Frontend   │  User types query, selects options
└──────┬──────┘
       │ WebSocket: start {"task":"...", "report_type":"..."}
       ▼
┌─────────────┐
│   Backend    │  handle_start_command() → run_agent()
│   (FastAPI)  │  Dispatches to BasicReport / DetailedReport / DeepResearch
└──────┬──────┘
       │
       ▼
┌─────────────┐
│GPTResearcher│  conduct_research()
│  (agent.py) │
└──────┬──────┘
       │
       ├──► choose_agent() ──► LLM picks agent role
       │
       ├──► ResearchConductor.conduct_research()
       │    │
       │    ├──► plan_research()
       │    │    ├── get_search_results() ──► Retriever.search()
       │    │    └── plan_research_outline() ──► LLM generates sub-queries
       │    │
       │    └──► For each sub-query (parallel):
       │         ├── Retriever.search() ──► URLs
       │         ├── BrowserManager.browse_urls() ──► Scraper ──► raw content
       │         └── ContextManager.get_similar_content() ──► compressed context
       │
       ├──► Optional: SourceCurator.curate_sources()
       │
       └──► ReportGenerator.write_report() ──► LLM generates markdown report
              │
              ▼
       ┌─────────────┐
       │   Backend    │  generate_report_files() → PDF, DOCX, MD
       │   (FastAPI)  │  Sends file paths via WebSocket
       └──────┬──────┘
              │ WebSocket: {"type":"report_complete", "output":"..."}
              │ WebSocket: {"type":"path", "output":{...}}
              ▼
       ┌─────────────┐
       │   Frontend   │  Renders report, shows sources, enables chat
       └─────────────┘
```

---

## 8. Configuration System

### Environment Variables

Configuration flows in this priority order:
1. Constructor arguments (highest priority)
2. Environment variables
3. JSON config file
4. Default values in `variables/default.py` (lowest priority)

### Config Categories

**LLM Settings:**
- `FAST_LLM`, `FAST_LLM_PROVIDER` — for quick tasks (sub-query generation, agent selection)
- `SMART_LLM`, `SMART_LLM_PROVIDER` — for quality tasks (report writing)
- `STRATEGIC_LLM`, `STRATEGIC_LLM_PROVIDER` — for planning tasks
- `LLM_TEMPERATURE` — controls randomness (default: 0.4)
- `MAX_TOKENS` — maximum response tokens

**Search Settings:**
- `RETRIEVER` — comma-separated list of search engines
- `MAX_SEARCH_RESULTS_PER_QUERY` — results per query
- `QUERY_DOMAINS` — restrict to specific domains

**Scraping Settings:**
- `SCRAPER` — scraping backend
- `BROWSER_TYPE` — for browser-based scraping
- `MAX_SCRAPING_WORKERS` — concurrency limit

**Report Settings:**
- `TOTAL_WORDS` — target word count
- `REPORT_FORMAT` — citation format (APA, MLA, etc.)
- `LANGUAGE` — output language
- `TONE` — writing tone

**Embedding Settings:**
- `EMBEDDING_PROVIDER` — embedding backend
- `OPENAI_EMBEDDING_MODEL` — model name
- `SIMILARITY_THRESHOLD` — minimum similarity for context retention

---

## 9. Supported Integrations

### LLM Providers (25+)

OpenAI, Anthropic, Azure OpenAI, Google VertexAI, Google GenAI, Fireworks, Ollama, Together, Mistral, HuggingFace, Groq, AWS Bedrock, DashScope, xAI, DeepSeek, LiteLLM, GigaChat, OpenRouter, vLLM, AIMLAPI, Netmind, Cohere

### Embedding Providers (18+)

OpenAI, Azure OpenAI, Cohere, GigaChat, Google VertexAI, Google GenAI, Fireworks, Ollama, Together, Netmind, Mistral, HuggingFace, Nomic, VoyageAI, DashScope, AWS Bedrock, AIMLAPI, Custom

### Search Engines (14+)

Tavily, Google, Bing, DuckDuckGo, Serper, SerpApi, SearchApi, SearxNG, Arxiv, Exa, PubMed Central, Semantic Scholar, Custom, MCP

### Web Scrapers (9+)

BeautifulSoup, WebBaseLoader, Selenium Browser, NoDriver, Firecrawl, Tavily Extract, PyMuPDF, Arxiv, LinkedIn

### Output Formats

Markdown, PDF (via md2pdf), DOCX (via python-docx)
