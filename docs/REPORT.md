---
title: "Iterative Text Quality, Privacy (PII) and Similarity Auditor"
---

<div class="cover">
<div class="institution">
ISTANBUL HEALTH AND TECHNOLOGY UNIVERSITY<br>
THE FACULTY OF ENGINEERING<br>
COMPUTER / SOFTWARE ENGINEERING DEPARTMENT<br>
NATURAL LANGUAGE PROCESSING COURSE<br>
FALL 2026-2027
</div>
<div class="cover-title">FINAL PROJECT REPORT</div>
<div class="cover-subtitle">Design and Development of an MCP-Based Agentic AI System</div>
<div class="cover-name">Iterative Text Quality, Privacy (PII) and Similarity Auditor</div>
<table class="info">
<tr><th>Field</th><th>Information</th></tr>
<tr><td>Course</td><td>CSE452 Natural Language Processing</td></tr>
<tr><td>Project</td><td>MCP-Based Agentic AI System: Text Auditor Agent</td></tr>
<tr><td>Technology</td><td>Python, MCP (FastMCP), Ollama / Gemini, scikit-learn, Transformers</td></tr>
<tr><td>Source Code</td><td>https://github.com/Bur2ak/nlp-text-auditor-agent</td></tr>
<tr><td>Group Members</td><td>Burak Gemicioğlu (220611024), Buğra Enes Demirel (230611034), Mustafa Kemal Demiralay (220611032)</td></tr>
</table>
</div>

## 1. Introduction

This report presents the design and implementation of the **Text Auditor Agent**, an MCP-based agentic AI system developed for the CSE452 Natural Language Processing project.

Texts published by institutions, such as abstracts, announcements and reports, often have three problems. The text may be too difficult for its target reader, it may contain personal data (names, e-mail addresses, phone numbers, Turkish national ID numbers, IBANs), or it may be too similar to existing sources. Fixing these problems usually takes several rounds of "measure, fix, measure again". The project automates this process with an agent that combines a large language model (LLM) with deterministic NLP tools served over the Model Context Protocol (MCP).

## 2. Project Objective

The main objective is to build an agent that understands a natural-language request (e.g. *"Make this text readable at high school level and hide any personal data"*), measures the text with NLP tools, decides which tool to call next **based on intermediate results**, and continues until the goal is reached or no revisions are left.

- The LLM plans and decides; it does not produce any measurements. Every score comes from the NLP tools on the MCP server.
- The agent discovers the tools over MCP instead of using hard-coded names, and it calls only the tools a request needs.
- The agent checks whether the task is completed before giving its final answer to the user.

## 3. System Design and Architecture

<img src="architecture_report.svg" alt="Agent architecture" style="width: 100%; max-width: 100%">
<p class="caption">Figure 1: Agent architecture. Orange arrows show the agent loop; the dashed arrow shows the cases that the completion check sends back.</p>

The system has three components:

1. **LLM (planning and decision making):** The default model is Qwen3, running locally on Ollama; the live demo uses Gemini for speed. Because the agent uses an OpenAI-compatible API, switching models takes one configuration line.
2. **MCP Client (agent loop):** Starts the MCP server as a subprocess over stdio, **discovers** the tools with `list_tools()`, calls the tools the LLM asks for with `call_tool()` and returns the results to the LLM as observations.
3. **MCP Server (FastMCP):** Hosts the NLP tools and the version history of each document.

**Decision mechanism.** The system prompt does not give a fixed order of tools; it only defines decision rules, such as "if `pii_found` is false, do not mask", "if `target.meets_target` is false, rewrite and measure again", "if the similarity threshold is exceeded, rewrite the flagged sentences" and "if it is a conceptual question, call no tool". As a result, the same request produces different tool chains for different texts.

**Completion check ("Task completed?").** When the LLM stops calling tools, the agent compares the final answer with what was actually done. If the last revision was never measured, if a requested reading level was missed while revisions are left, or if the answer mentions tools that were never called, the LLM is sent back into the loop (at most 3 times).

## 4. MCP Server and Tools

| Tool | Method | Output / decision signal |
|---|---|---|
| `analyze_readability_and_lexical` | TR: Ateşman (1997), <span class="nowrap">198.825 − 40.175 · syllables/word</span> <span class="nowrap">− 2.610 · words/sentence</span>. EN: Flesch Reading Ease. TTR, MATTR, longest sentences. | score, level, `meets_target`, `gap` |
| `detect_pii_entities` | Regex + validation (Turkish ID check digits, IBAN mod-97, Luhn), title and organization rules, BERT NER (`savasy/bert-base-turkish-ner-cased`, `dslim/bert-base-NER`). | `pii_found`, counts by type |
| `mask_entities` | The server re-detects the entities and replaces them by offset; the same value gets the same label (`[PERSON_1]`). The agent only chooses the **types**. | new version, masked text |
| `check_corpus_similarity` | TF-IDF on character n-grams (3–5) and cosine similarity at document and sentence level; robust to Turkish suffixes. | `exceeds_threshold`, most similar passages |
| `load_document`,<br>`get_document`,<br>`submit_revision` | Version management: placeholder integrity check, unchanged text rejected, revision limit (3). | version, `placeholder_check`, `revisions_left` |

**State management.** The **server** gives each document a `doc_id` and stores every version with its scores, so the long text does not pass through the LLM on every call. The **agent** tracks the step count, the call history and how the scores change across versions (`AgentState`).

## 5. Error Handling Strategy

| Error type | Examples and handling |
|---|---|
| Tool errors (server) | Empty text, unknown `doc_id`, invalid entity type, empty corpus, revision limit. Returned over MCP as `isError`; the LLM reads them and decides what to do. |
| Agent-side errors | Unknown tool name, invalid JSON arguments, repeats of the same failed call, step limit (14). |
| LLM provider errors | Connection errors; HTTP 429 (waits as long as the provider suggests); HTTP 5xx (up to 4 retries after 5, 10, 20, 30 s). |

## 6. Technologies and Language Models

Python 3.12, MCP Python SDK (FastMCP), OpenAI Python client (OpenAI-compatible endpoint), Ollama with Qwen3 4B Instruct and Qwen3 8B (local), Google Gemini 3.5 Flash (cloud), scikit-learn (TF-IDF), Hugging Face Transformers (NER), Rich (terminal interface) and pytest.

## 7. Testing

Eight scenarios cover the test types required by the project description. Each was run twice with the local model (Qwen3 4B, 16K context). The evaluation script (`scripts/run_scenarios.py`) checks that the expected tools were called and that unnecessary tools were not; for example, `mask_entities` must not be called on a text without PII. The 18 pytest unit and MCP integration tests also pass.

| Test | User request | Invoked tools (one run) | Result (2 runs) |
|---|---|---|---|
| 1 · Single tool | "What are the readability score and lexical diversity of this text?" | analyze | Successful (2/2) |
| 2 · Multi-tool | "Hide the personal data in this text and check its similarity to the corpus." | detect → mask → detect → similarity | Successful (2/2) |
| 3 · Result-based | "Make this text readable at middle school level and hide personal data if there is any." (no PII) | analyze → detect → (get → submit → analyze) ×3 | **Partially successful** (2/2 correct decisions, 0/2 target) |
| 4 · Result-based | "Is this text too similar to the sources in the corpus? If so, make it original." | similarity → get → submit → similarity | Successful (2/2) |
| 5 · Selective | "Hide personal data in this text but keep institution names, then make it readable for high school students." | detect → mask → detect → analyze → get → submit → analyze | Successful (2/2) |
| 6 · No tool | "What is the Type-Token Ratio and what is it used for?" | — | Successful (2/2) |
| 7 · Failed call | "Find the personal data in document doc_42." | detect (✗ unknown doc_id) | Successful (2/2): error explained |
| 8 · Invalid input | Empty file + "Measure the readability of this text." | load (✗ empty text) | Successful (2/2): input rejected |

<p class="note">Requests 1–4 and 6–8 were given in Turkish; English translations are shown. analyze = analyze_readability_and_lexical, detect = detect_pii_entities, mask = mask_entities, similarity = check_corpus_similarity, get = get_document, submit = submit_revision, load = load_document. Average durations range from 0 s (test 8) to 112 s (test 3).</p>

The agent made the correct tool decisions in all 16 runs, and the same request produced different chains for different texts: in Scenario 3 `pii_found` was false, so `mask_entities` was never called, while in Scenario 2 it was. In Scenario 4 the similarity threshold was exceeded, so the text was rewritten and measured again. In Scenario 5 every entity except institution names was masked and readability rose from 10.2 to 71.4.

**Partially successful result (Test 3).** The middle school target is Ateşman ≥ 50. The model simplified the text from −25.8 to 44.5 and 34.0 but could not reach 50 within 3 revisions. The agent respected the limit, measured the last version and reported that the target was not met: the decision mechanism worked, and the limiting factor was the small model's rewriting ability.

**Cloud model.** The main demo request (high school level + hiding PII, NER enabled) took ~560 s with the local 4B model. Routed to `gemini-3.5-flash` only through the `.env` setting, it finished in 7 steps and ~15 s; across runs readability rose from −23.5 to 31.4–38.8 and the PII count dropped from 7 to 0–1.

## 8. Challenges and Solutions

**Context truncation.** The first test round used Ollama's default 4096-token context. The system prompt and tool schemas alone take ~2.5K tokens, so Ollama silently cut the beginning of the conversation, including the system prompt. The model then repeated the same tool until the step limit, the 8B model claimed "PII 5 → 0" without ever calling `mask_entities`, and unmeasured scores were reported. The models were redefined with a 16K context, the agent now checks the context length at startup, and the model-independent completion check (Section 3) was added. Scenario 3 went from 1/2 to 2/2 correct decisions and became 4 times faster (445 s → 112 s).

**Gemini compatibility.** Gemini 3 requires the "thought signature" attached to tool calls to be sent back; the agent rebuilt tool calls by hand and got HTTP 400, so tool calls are now returned unchanged with `model_dump()`. The free tier allows 5 requests per minute and 20 per day, so the agent waits at the per-minute limit and stops at once when the daily quota is exhausted. Temporary HTTP 503 errors ("high demand") once stopped the agent at its final step; 5xx errors are now retried.

## 9. Advantages and Limitations

**Advantages.** Measurements come from deterministic NLP tools, so the LLM cannot invent scores, and the completion check prevents unmeasured results from being reported. With the local LLM, personal data never leaves the computer. Turkish and English are detected automatically. Safeguards (revision limit, rejecting unchanged text, placeholder check) are enforced on the server and do not depend on the LLM.

**Limitations.** Ateşman and Flesch are surface-level formulas and do not measure meaning. Character n-gram similarity cannot catch paraphrased copies; embedding-based similarity could be added. Small local models are weak at rewriting and larger ones are slow. Without NER, person names are found only through title rules (e.g. "Dr. X"). With a cloud LLM the text reaches the provider before masking, a trade-off between privacy and speed.

## 10. Group Member Responsibilities

<table class="members">
<tr><th>Group member</th><th>Student number</th><th>Responsibilities</th></tr>
<tr><td>Burak Gemicioğlu</td><td>220611024</td><td>Agent loop, MCP client, LLM integration, demo flow (<code>agent/</code>).</td></tr>
<tr><td>Buğra Enes Demirel</td><td>230611034</td><td>Readability and similarity tools, corpus expansion, threshold tuning (<code>server/nlp/readability.py</code>, <code>similarity.py</code>, <code>corpus/</code>).</td></tr>
<tr><td>Mustafa Kemal Demiralay</td><td>220611032</td><td>PII detection and masking, NER integration, test scenarios, report tables (<code>server/nlp/pii.py</code>, <code>tests/</code>, <code>scripts/</code>).</td></tr>
</table>

All members shared the report, the presentation and the demo rehearsal.

## 11. Conclusion

The Text Auditor Agent meets the project requirements: one MCP server with seven tools, tool discovery over MCP, dynamic tool selection driven by intermediate results, state tracking on both server and agent, a multi-cycle agent loop with a completion check, and error handling for tool, agent and provider failures. The tests show correct decisions in all 16 runs, while the main weakness is the rewriting quality of small local models.

## 12. Appendix - Project File References

| File | Purpose |
|---|---|
| `server/mcp_server.py` | FastMCP server and tool definitions. |
| `server/nlp/readability.py`, `pii.py`, `similarity.py` | Readability, PII detection / masking and similarity methods. |
| `server/store.py` | Document versions and scores (server-side state). |
| `agent/core.py` | MCP client, agent loop, completion check, error handling. |
| `agent/prompts.py`, `agent/state.py` | Decision rules (system prompt) and agent-side state. |
| `scripts/run_scenarios.py` | Test scenarios and automatic evaluation. |
| `tests/` | pytest unit and MCP integration tests. |
