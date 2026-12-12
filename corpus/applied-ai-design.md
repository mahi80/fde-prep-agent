---
title: Applied AI design interview framework
round: 2
topic: applied-ai-design
source: original study notes
---

# Applied AI design interview framework

The design round gives you an underspecified enterprise scenario and 60 minutes to design an agent end to end. There is no coding. The interviewer is evaluating how you discover requirements, choose an architecture, model data, define evaluation and reason about production risk.

## Minute-by-minute shape

- **Minutes 0–8: clarify.** Who is the user? What decision or action does the agent take? What does success look like numerically? What is the cost of a wrong answer? Which systems of record are involved? What are the privacy, residency and access constraints? What latency is tolerable? What is the rollback story?
- **Minutes 8–15: scope.** State the smallest useful slice. Name what is explicitly out of scope for v1 and why.
- **Minutes 15–30: architecture.** Draw the flow: input, retrieval or tool calls, policy checks, model calls, validation, human approval, output. Mark where state lives and where failures are contained.
- **Minutes 30–40: data model.** Entities, identifiers, freshness, provenance, permissions. For retrieval: chunking, embedding choice, hybrid search, metadata filters. For tools: typed schemas, idempotency keys, rate limits.
- **Minutes 40–50: evaluation.** Offline labelled set, retrieval metrics (recall at k, citation correctness), task metrics (resolution rate, edit distance, pass rate), human review, shadow mode, online guardrail metrics.
- **Minutes 50–60: rollout and risks.** Feature flags, canary by tenant, cost and latency budgets, monitoring, incident response, feedback loop, handover.

## Architecture decisions to defend

- **Workflow versus autonomous agent.** Prefer a fixed workflow with bounded agency for regulated, high-cost actions. Use a planner loop only where the path genuinely varies.
- **Retrieval versus fine-tuning.** Retrieval for changing facts and citations; fine-tuning for tone or narrow format adherence; usually retrieval first.
- **Single agent versus multi-agent.** Multi-agent adds coordination cost and failure surface. Split only when roles have different tools, permissions or evaluation criteria.
- **Deterministic checks around the model.** Schema validation, allow-lists for tools, numeric sanity checks, policy filters. The model proposes; deterministic code disposes.
- **Human in the loop.** Required for irreversible actions, payments, external communication and anything a regulator may audit. Design the approval UI and the escalation path.

## Data modeling prompts

- What is the unit of memory: a message, a ticket, a document, a customer?
- How do you represent provenance and freshness so stale facts can be excluded?
- How are permissions enforced at retrieval time, not just at the UI?
- What is the retention and deletion policy for conversational memory?
- How do you prevent one tenant's data from leaking into another's context?

## Evaluation plan that impresses

Build a small golden set with the customer in week one. Track retrieval recall, citation precision, task success, latency p95, cost per task and escalation rate. Run every prompt or model change against it. Add a red-team set for prompt injection, data exfiltration and unsafe tool use. Report confidence intervals or at least sample sizes; do not quote a single demo as evidence.

## Failure modes to name unprompted

Prompt injection through retrieved content, tool-call loops, stale index, permission bypass, hallucinated identifiers, silent truncation of long inputs, cost spikes from retries, and model deprecation. For each, state the detection signal and the mitigation.

## Close the loop

End with the operating model: who owns the agent after launch, how feedback becomes eval cases, what triggers a rollback, and what would make you revise the architecture. Interviewers remember candidates who design for the second year, not just the demo.
