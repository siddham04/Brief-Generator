# GPT Researcher — Pipeline Workflow

This document describes the complete end-to-end pipeline of how a research query flows through the system, from user input to final report delivery.

---

## Table of Contents

- [1. Entry Points](#1-entry-points)
- [2. Basic Report Pipeline](#2-basic-report-pipeline)
- [3. Detailed Report Pipeline](#3-detailed-report-pipeline)
- [4. Deep Research Pipeline](#4-deep-research-pipeline)
- [5. Multi-Agent Pipeline](#5-multi-agent-pipeline)
- [6. Step-by-Step Data Flow](#6-step-by-step-data-flow)
- [7. WebSocket Communication Protocol](#7-websocket-communication-protocol)
- [8. Report Delivery and Persistence](#8-report-delivery-and-persistence)

---

## 1. Entry Points

There are four ways a research task enters the system:

### 1.1 WebSocket (Primary — Real-Time Streaming)

```
Frontend (Next.js) → WebSocket ws://localhost:8000/ws
  → handle_websocket_communication()     [backend/server/server_utils.py]
  → handle_start_command()               [backend/server/server_utils.py]
  → WebSocketManager.start_streaming()   [backend/server/websocket_manager.py]
  → run_agent()                          [backend/server/websocket_manager.py]
```

The frontend sends a `start {json}` message over WebSocket. The backend parses the task parameters, creates a `CustomLogsHandler` that wraps the WebSocket for streaming, and dispatches to the appropriate report type.

### 1.2 REST API (Background or Sync)

```
POST /report/  → write_report()  [backend/server/app.py]
  → run_agent()                  [backend/server/websocket_manager.py]
```

The REST endpoint accepts a `ResearchRequest` JSON body. It can run synchronously or in the background (via `generate_in_background` flag).

### 1.3 Python PIP Package (Programmatic)

```python
from gpt_researcher import GPTResearcher

researcher = GPTResearcher(query="...", report_type="research_report")
await researcher.conduct_research()
report = await researcher.write_report()
```

Directly instantiates the `GPTResearcher` class and calls its methods.

### 1.4 CLI

```
python cli.py → GPTResearcher → conduct_research() → write_report()
```

Interactive command-line interface that prompts for a query and runs the research pipeline.

---

## 2. Basic Report Pipeline

**Report Type:** `research_report`
**Handler:** `backend/report_type/basic_report/basic_report.py`
**Duration:** ~2 minutes

```
┌─────────────────────────────────────────────────────────────────┐
│                    BASIC REPORT PIPELINE                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. Instantiate GPTResearcher(query, report_type, ...)          │
│     │                                                           │
│  2. researcher.conduct_research()                               │
│     │                                                           │
│     ├─ choose_agent()                                           │
│     │   └─ LLM picks agent name + role from query               │
│     │                                                           │
│     └─ ResearchConductor.conduct_research()                     │
│        │                                                        │
│        ├─ Source routing:                                        │
│        │   ├─ "web"        → _get_context_by_web_search()       │
│        │   ├─ "local"      → DocumentLoader + web search        │
│        │   ├─ "hybrid"     → local docs + web search            │
│        │   ├─ "vectorstore"→ _get_context_by_vectorstore()      │
│        │   └─ source_urls  → _get_context_by_urls()             │
│        │                                                        │
│        ├─ plan_research(query)                                  │
│        │   ├─ get_search_results() → initial search             │
│        │   └─ plan_research_outline() → LLM generates 3-5      │
│        │       sub-queries from search results                  │
│        │                                                        │
│        ├─ For EACH sub-query (in parallel via asyncio.gather):  │
│        │   ├─ _search_relevant_source_urls()                    │
│        │   │   └─ Retriever.search() → list of URLs             │
│        │   ├─ BrowserManager.browse_urls()                      │
│        │   │   └─ scrape_urls() → raw content from each URL     │
│        │   └─ ContextManager.get_similar_content_by_query()     │
│        │       └─ ContextCompressor → chunk → embed → filter    │
│        │                                                        │
│        └─ Optional: SourceCurator.curate_sources()              │
│           └─ LLM ranks and filters sources by quality           │
│                                                                 │
│  3. researcher.write_report()                                   │
│     │                                                           │
│     └─ ReportGenerator.write_report()                           │
│        └─ generate_report()                                     │
│           ├─ Build prompt with all context + tone + format      │
│           └─ create_chat_completion() → LLM generates report    │
│                                                                 │
│  4. Output: Markdown report with inline citations               │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Detailed Report Pipeline

**Report Type:** `detailed_report`
**Handler:** `backend/report_type/detailed_report/detailed_report.py`
**Duration:** ~5 minutes

The detailed report extends the basic report by breaking the topic into subtopics and writing each as a separate section:

```
1. Run initial research (same as basic report)
2. Generate subtopics via LLM (construct_subtopics)
3. For EACH subtopic:
   a. Create a sub-GPTResearcher for the subtopic
   b. conduct_research() on the subtopic
   c. write_report() for the subtopic section
4. Generate introduction (write_report_introduction)
5. Generate conclusion (write_conclusion)
6. Combine: TOC + Introduction + Body Sections + Conclusion + References
```

Each subtopic gets its own full research cycle, producing much deeper coverage.

---

## 4. Deep Research Pipeline

**Report Type:** `deep_research`
**Handler:** `backend/report_type/deep_research/main.py` + `gpt_researcher/skills/deep_research.py`
**Duration:** ~5-10 minutes

Deep research uses a recursive tree-like exploration pattern:

```
                        Root Query
                       /    |    \
                  Sub-Q1  Sub-Q2  Sub-Q3      ← Breadth
                  /    \    |
            Sub-Q1a Sub-Q1b Sub-Q2a           ← Depth Level 2
            /    \
      Sub-Q1a1 Sub-Q1a2                       ← Depth Level 3
```

At each level:
1. Generate sub-queries from the current query + accumulated context
2. Research each sub-query (search → scrape → compress)
3. Add findings to the shared context
4. Go deeper if depth limit not reached

The final report is synthesized from the entire accumulated context tree.

---

## 5. Multi-Agent Pipeline

**Report Type:** `multi_agents`
**Handler:** `multi_agents/main.py` + `multi_agents/agents/orchestrator.py`
**Duration:** ~10 minutes

Uses LangGraph to coordinate a team of specialized agents:

```
┌─────────────────────────────────────────────────────────────────┐
│                   MULTI-AGENT PIPELINE                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────┐                                                   │
│  │ Browser  │ Initial broad research via GPTResearcher          │
│  │ Agent    │ Produces initial_research context                 │
│  └────┬─────┘                                                   │
│       │                                                         │
│  ┌────▼─────┐                                                   │
│  │ Planner  │ EditorAgent creates section outline               │
│  │ (Editor) │ from initial research                             │
│  └────┬─────┘                                                   │
│       │                                                         │
│  ┌────▼─────┐                                                   │
│  │ Human    │ Optional human feedback on the plan               │
│  │ Agent    │ Accept → continue, Revise → back to planner       │
│  └────┬─────┘                                                   │
│       │                                                         │
│  ┌────▼──────────────────────────────────────┐                  │
│  │ Researcher (parallel per section)          │                  │
│  │                                            │                  │
│  │  For each section:                         │                  │
│  │  ┌────────────┐  ┌──────────┐  ┌────────┐ │                  │
│  │  │ Researcher │→ │ Reviewer │→ │Reviser │ │                  │
│  │  └────────────┘  └──────────┘  └────┬───┘ │                  │
│  │                        ▲            │     │                  │
│  │                        └────────────┘     │                  │
│  │                     (loop until accepted)  │                  │
│  └────┬──────────────────────────────────────┘                  │
│       │                                                         │
│  ┌────▼─────┐                                                   │
│  │ Writer   │ Composes intro, conclusion, TOC, references       │
│  │ Agent    │                                                   │
│  └────┬─────┘                                                   │
│       │                                                         │
│  ┌────▼─────┐                                                   │
│  │Publisher │ Outputs PDF, DOCX, Markdown                       │
│  │ Agent    │                                                   │
│  └──────────┘                                                   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**State Management:**
- `ResearchState` (shared): task, initial_research, sections, research_data, title, headers, date, draft, revision_notes
- `DraftState` (per-section): task, topic, draft, review, revision_notes

---

## 6. Step-by-Step Data Flow

This section traces exactly what happens to data at each stage of the basic pipeline.

### Step 1: Query Planning

```
Input:  "What are the latest advances in quantum computing?"
Action: get_search_results() + plan_research_outline()
Output: [
  "quantum computing breakthroughs 2024 2025",
  "latest quantum processors IBM Google",
  "quantum error correction recent advances",
  "quantum computing practical applications progress"
]
```

**File:** `gpt_researcher/actions/query_processing.py`
The LLM receives the original query plus initial search results and generates focused sub-queries.

### Step 2: Web Search (per sub-query)

```
Input:  "quantum computing breakthroughs 2024 2025"
Action: Retriever.search(max_results=5)
Output: [
  {"title": "...", "href": "https://example.com/article1", "body": "snippet..."},
  {"title": "...", "href": "https://example.com/article2", "body": "snippet..."},
  ...
]
```

**Files:** `gpt_researcher/retrievers/tavily/tavily_search.py` (or other retriever)
Each retriever implements `.search()` returning a standardized list of `{title, href, body}` dicts.

### Step 3: Web Scraping

```
Input:  ["https://example.com/article1", "https://example.com/article2", ...]
Action: scrape_urls() via WorkerPool with rate limiting
Output: [
  {"url": "https://...", "raw_content": "Full article text...", "title": "..."},
  ...
]
```

**Files:** `gpt_researcher/scraper/scraper.py`, `gpt_researcher/actions/web_scraping.py`
The scraper auto-selects the appropriate backend: BeautifulSoup for HTML, PyMuPDF for PDFs, ArxivScraper for arxiv.org, etc. Content shorter than 100 characters is discarded.

### Step 4: Context Compression

```
Input:  Raw content (potentially thousands of words per page) + sub-query
Action: ContextCompressor.async_get_context()
        → RecursiveCharacterTextSplitter (1000 chars, 100 overlap)
        → Embed chunks
        → EmbeddingsFilter (similarity_threshold=0.35)
Output: Compressed context string (only relevant paragraphs)
```

**Files:** `gpt_researcher/context/compression.py`, `gpt_researcher/skills/context_manager.py`
This is where the most important filtering happens — irrelevant content is dropped based on embedding similarity to the query.

### Step 5: Context Accumulation

All compressed context from all sub-queries is accumulated into `researcher.context` — a list of strings representing the total research findings.

### Step 6: Source Curation (Optional)

```
Input:  All accumulated context + source metadata
Action: SourceCurator.curate_sources() — LLM ranks sources by relevance and quality
Output: Filtered and ranked source list
```

**File:** `gpt_researcher/skills/curator.py`
Enabled via `CURATE_SOURCES=true`. The LLM evaluates each source for relevance, credibility, and information density.

### Step 7: Report Generation

```
Input:  All compressed context + original query + tone + format
Action: generate_report() → create_chat_completion()
Output: Markdown report with inline citations ([Source Title](url))
```

**File:** `gpt_researcher/actions/report_generation.py`
A report-type-specific prompt template is filled with the context and sent to the SMART_LLM for final synthesis.

---

## 7. WebSocket Communication Protocol

The frontend and backend communicate via WebSocket with JSON messages:

### Client → Server

| Message | Format | Purpose |
|---------|--------|---------|
| Start research | `start {"task":"...", "report_type":"...", ...}` | Begin a research task |
| Ping | `ping` | Keep-alive |
| Human feedback | `human_feedback {"response":"...", "researchId":"..."}` | Provide feedback to multi-agent planner |
| Chat | `chat {"message":"...", "report":"...", "researchId":"..."}` | Chat about a completed report |

### Server → Client

| Type | Content | When |
|------|---------|------|
| `logs` | Progress messages, agent actions | Throughout research |
| `report` | Report text chunks | During report generation (streaming) |
| `report_complete` | Full final report | After generation completes |
| `path` | File paths (PDF, DOCX, MD) | After file export |
| `human_feedback` | Plan for review | Multi-agent: planner output |
| `chat` | Chat response | During chat interaction |
| `error` | Error message | On failure |

### Message Format

```json
{
  "type": "logs",
  "content": "researching",
  "output": "Searching for: quantum computing breakthroughs...",
  "metadata": "added_source_url"
}
```

---

## 8. Report Delivery and Persistence

### Real-Time Delivery

1. During research, `type: "logs"` messages stream progress to the frontend.
2. During report generation, `type: "report"` messages stream the report text incrementally.
3. On completion, `type: "report_complete"` sends the full report.
4. After file generation, `type: "path"` sends download paths.

### File Generation

After the report is generated, the backend creates:
- **Markdown:** `outputs/{sanitized_task}.md`
- **DOCX:** `outputs/{sanitized_task}.docx` (via `write_md_to_word()`)
- **PDF:** `outputs/{sanitized_task}.pdf` (via `write_md_to_pdf()`)

### Persistence

| Store | Location | Purpose |
|-------|----------|---------|
| Backend ReportStore | `data/reports.json` | Server-side report CRUD via REST API |
| Frontend localStorage | Browser | Client-side research history fallback |
| Log files | `outputs/{task}.json` | WebSocket log archive per research |

### Chat with Reports

After a report is generated, users can chat about it:
- `POST /api/reports/{id}/chat` — sends the report as context to an LLM along with the user's question
- Uses `ChatAgentWithMemory` from `backend/chat/chat.py` for conversational memory

---

## Pipeline Comparison

```
                    Basic           Detailed         Deep            Multi-Agent
                    ─────           ────────         ────            ───────────
Planning:           1 round         1 round          Recursive       Editor + Human
Sub-queries:        3-5             3-5 + subtopics  Tree branches   Per-section
Research cycles:    1               1 per subtopic   N per branch    1 per section
Quality loop:       None            None             None            Reviewer ⇄ Reviser
Report structure:   Flat            TOC + Sections   Synthesized     TOC + Sections
Output formats:     MD              MD               MD              MD + PDF + DOCX
Typical duration:   ~2 min          ~5 min           ~5-10 min       ~10 min
```
