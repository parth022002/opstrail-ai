# OpsTrail AI — Controlled LangGraph Agent Architecture

**Orchestrator:** `langgraph==1.3.3` (`apps/api/app/modules/ai/graph.py`)  
**Model Runtime:** Local-only Ollama (`ollama_client.py`) — candidate `qwen3:4b`  
**Checkpoints:** Relational `ai_approval_threads` table (`0004_zero_cost_ai_langgraph.py`)

---

## 1. Single Controlled Workflow Nodes

```text
START
  -> authorize_request       (workspace scope + COST_MODE=zero_cost span)
  -> classify_intent         (PROMPT_INJECTION_RE + UNSUPPORTED_DOMAIN_RE + intent routing)
  -> [if refused] END
  -> resolve_context         (extract case_token, metric_id M01-M17, segment dimension)
  -> call_analytics_tools    (ALLOWLISTED domain services + DuckDB analytical queries ONLY)
  -> validate_tool_result    (enforce unavailable metric/cohort checks)
  -> [if refused] END
  -> compose_answer          (local Ollama loopback call inside <untrusted_event_data> boundaries;
                              graceful unavailable degradation with zero cloud fallback)
  -> verify_claims           (numeric grounding match against tool outputs + causal word sanitizer)
  -> prepare_action          (constructs non-mutating proposal card; sets awaiting_approval=True)
END
```

Human-in-the-loop continuation occurs exclusively through `POST /api/v1/ai/threads/{thread_id}/decision` (`commit_approved_action_thread`), which performs a fresh server-side RBAC check (`edit_action`), prevents duplicate commits (`409 Conflict`), and writes `ImprovementAction` + `AuditEvent` only on explicit `"approve"`.

## 2. Typed Allowlisted Tool Surface (`apps/api/app/modules/ai/tools.py`)
- `get_dataset_profile(run_id, events, dq_report)`
- `get_kpi_summary(run_result, metric_id)`
- `get_process_variants(run_result, limit)`
- `get_bottleneck_evidence(run_result, events, limit)`
- `get_case_timeline(events, token)`
- `compare_process_cohorts(events, outcome_metric, dimension, ...)`
- `draft_improvement_action(events, filters)` *(read-only draft builder — never writes to database)*
- `search_approved_runbooks(db, workspace_id, query)` *(strictly workspace-scoped & approved-only SOP retrieval)*

---

## 3. Agentic RAG Project Guide (`apps/api/app/modules/ai/rag_chatbot.py`, `/api/v1/assistant/ask`)

Implemented using `langchain-core==1.9.4` (`Document`, `@tool`) + `langgraph==1.3.3` (`StateGraph`, `MemorySaver`) + local `scikit-learn` TF-IDF vectorization (zero external embedding APIs):

```text
START
  -> safety_and_plan       (GUIDE_INJECTION_RE guard, multi-turn context, route suggestions)
  -> agentic_retrieve      (@tool retrieve_project_docs across README, docs/**/*.md, M01-M17 KPI dictionary,
                            built-in walkthroughs, and optionally authorized workspace SOPs)
  -> grade_and_rewrite     (if Pass 1 yields < 2 strong chunks, rewrites query with domain synonyms -> Pass 2)
  -> synthesize_answer     (Cost-Guard Ollama/BYOK conversational synthesis OR cited deterministic RAG fallback)
END
```

Available across both the public marketing/documentation pages and the Angular app shell via the floating **Ask OpsTrail AI Guide** drawer (`ProjectRagChatbotComponent`).
