# Hands-On Workshop Guide: Building Agents with Eyes and Ears

Welcome to **"Building Agents with Eyes and Ears: A Multimodal AI Workshop"**! This curriculum walks step-by-step from your first text agent to a production-minded, multimodal **AI DevOps Lab Assistant** built with **Google Gemini** and **Google Agent Development Kit (ADK)**.

---

## Workshop Learning Path (10 Modules)

### Module 1: Understanding Multimodal AI Agents (15 mins)
- **Concepts**: Perception (*Eyes & Ears*), Synthesis (*Brain*), Action (*Tools*), and State (*Short-Term & Long-Term Memory*).
- **Read**: `docs/architecture.md` and `core/schemas.py`.
- **Key Takeaway**: Structured outputs (`Pydantic`) turn unstructured pixels, audio waves, and PDFs into reliable software contracts.

### Module 2: Building Your First Gemini ADK Agent (15 mins)
- **Run**: `python examples/01_text_agent.py`
- **Inspect**: `LlmAgent`, `Runner`, `InMemorySessionService`, and `RunConfig(max_llm_calls=...)` in `agents/runner_utils.py`.
- **Exercise**: Change the agent's `instruction` in `examples/01_text_agent.py` to explain concepts using cooking analogies and observe how Turn 2 still remembers the user's name.

### Module 3: Giving an Agent Vision Capabilities — *Eyes* (20 mins)
- **Run**: `python examples/02_vision_agent.py`
- **Inspect**: `tools/image_analysis.py` (magic-byte validation & Lanczos downscaling) and `agents/vision_agent/agent.py`.
- **Try in UI**: Open **Vision Playground**, select `06_microservices_architecture.png`, and watch Gemini read service boxes, ports, and degraded health banners simultaneously.

### Module 4: Giving an Agent Audio Capabilities — *Ears* (20 mins)
- **Run**: `python examples/03_audio_agent.py` (and `python examples/03_audio_agent.py --live`)
- **Inspect**: Compare `agents/audio_agent/agent.py` (prerecorded files) with `agents/audio_agent/live_voice.py` (`client.aio.live.connect` on `gemini-3.8-live`).
- **Key Takeaway**: Know when to use unary/agentic file analysis vs. stateful WebSocket audio streaming.

### Module 5: Connecting Safe Tools & Reading Documents (20 mins)
- **Run**: `python examples/04_document_agent.py` and `python examples/05_tool_using_agent.py`
- **Inspect**: `tools/document_reader.py`, `tools/knowledge_search.py`, and `tools/diagnostic_tools.py`.
- **Exercise**: Add a new troubleshooting entry (e.g., `DNS lookup failure / CoreDNS`) to `DEVOPS_KNOWLEDGE_BASE` in `tools/knowledge_search.py` and query it via `examples/05_tool_using_agent.py`.

### Module 6: Implementing Short-Term & Long-Term Memory (15 mins)
- **Inspect**: `memory/database.py` and `memory/memory_manager.py`.
- **Verify**: Run `pytest tests/test_memory.py -v`.
- **Key Takeaway**: ADK `ToolContext` mutates in-flight session state (`tool_context.state`), while SQLite persists sanitized user preferences and resolved incidents across restarts without storing raw sensitive uploads.

### Module 7: Building Multi-Agent Workflows with ADK (20 mins)
- **Run**: `python examples/06_multi_agent_system.py`
- **Inspect**: `agents/root_agent.py` (`sub_agents=[vision_specialist, audio_specialist, document_specialist, reasoning_specialist]`).
- **Try in UI**: Open **Multi-Agent Playground**, ask a question spanning runbook configuration + troubleshooting commands, and expand **Inspect ADK Tool Activity** to trace every step.

### Module 8: Capstone — Creating the AI DevOps Lab Assistant (25 mins)
- **Run**: `python examples/07_lab_assistant.py`
- **Inspect**: `agents/lab_assistant/agent.py` (ADK `Workflow` graph chaining 3 stages via `START` edges and `output_key`).
- **Try in UI**: Open **AI Lab Assistant**, test `Kubernetes`, `OpenShift`, `Docker`, and `Linux` scenarios, and notice how `kubectl` commands automatically adapt to `oc` on OpenShift.

### Module 9: Evaluating & Securing Multimodal Agents (15 mins)
- **Inspect**: `core/safety.py` and `evaluation/evaluator.py`.
- **Read**: `docs/agent-safety.md`.
- **Run**: `pytest -v` to validate upload spoofing rejection, destructive command blocking, secret log redaction, and evaluation scoring.

### Module 10: Deploying Locally, with Docker, or to Google Cloud Run (15 mins)
- **Read**: `docs/deployment.md` and `Dockerfile`.
- **Key Takeaway**: Package as a non-root container, inject secrets via Google Cloud Secret Manager, and understand stateless container filesystems.
