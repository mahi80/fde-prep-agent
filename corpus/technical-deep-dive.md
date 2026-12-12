---
title: Technical deep dive storytelling
round: 1
topic: project-story
source: original study notes
---

# Technical deep dive storytelling

The deep dive is a 60-minute conversation about one complex AI or ML project you owned end to end. The interviewer is testing judgment, not trivia. Structure the story so every technical choice is connected to a constraint, a stakeholder and a measurable outcome.

## A workable narrative arc

1. **Context in 90 seconds.** Team, customer, scale, why the project mattered, your exact role. State your scope precisely: what you owned, what you influenced, what you did not touch.
2. **Problem framing.** What was broken or missing? What did success look like numerically? Who disagreed about the definition of success, and how was it resolved?
3. **Constraints.** Latency, cost, privacy, data quality, compliance, team size, deadlines. Constraints are what make the story technical.
4. **Options and trade-offs.** Present two or three real alternatives. Explain why you rejected each one, including the ones that were politically attractive but technically weak.
5. **Build.** Architecture in one breath, then the two hardest parts. For each: the failure mode you hit, how you diagnosed it, what you changed.
6. **Evaluation.** How you knew it worked. Offline metrics, human review, A/B or shadow traffic. Mention what the metrics missed.
7. **Rollout.** Staged exposure, guardrails, monitoring, on-call. What happened in the first week.
8. **Outcome and reflection.** Business or user metric, cost and latency numbers, what you would do differently.

## Depth probes to expect

- "Why this model or retrieval strategy rather than the simpler baseline?"
- "What was the failure rate, and what did a failure cost the user?"
- "How did you know the labelled set was representative?"
- "Who could have blocked this, and how did you get them on board?"
- "What did you cut, and what did that cost later?"
- "If you had one more month, what would you fix first?"

For each probe, answer with a decision, the evidence behind it, and the residual risk. Do not claim certainty you did not have. Saying "we accepted a 4% false-positive rate because the human review step caught it" is stronger than claiming the system was accurate.

## Quantify honestly

Prepare a small fact sheet: dataset size, label quality, baseline score, final score, p95 latency, cost per request, incident count, adoption. Round numbers are fine if you say they are approximate. Never invent precision.

## Handling "it failed" questions

Pick a real failure. Describe the signal you missed, the blast radius, how you contained it, the permanent fix, and the process change that prevented recurrence. Interviewers trust candidates who can narrate a mistake without becoming defensive.

## Close with leverage

End on what generalized: a pattern you now reuse, a review habit, a way of scoping evals. The story should leave the impression that you can repeat the outcome on a new problem, not just that one project went well.
