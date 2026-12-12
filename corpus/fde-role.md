---
title: The Forward Deployed Engineer role
round: 1
topic: role-and-scope
source: original study notes
---

# The Forward Deployed Engineer role

A Forward Deployed Engineer (FDE) takes a product that works in a lab and makes it work inside a real customer's environment. The role sits between product engineering, solutions consulting and platform operations. You are measured less on how elegant the code is in isolation and more on whether a customer gets a reliable outcome on a deadline.

## What the work actually looks like

- **Discovery.** You interview customer engineers, read their tickets and trace the data path before proposing anything. Most failed deployments are requirement failures, not model failures.
- **Integration.** You connect the product to identity systems, ticketing tools, data warehouses and whatever legacy service nobody documents. Expect SSO, pagination quirks, rate limits and stale documentation.
- **Evaluation.** You build a small labelled set with the customer, define what "good" means, and turn it into a repeatable eval that runs on every change.
- **Deployment and support.** You ship behind feature flags, watch cost and latency, write runbooks, and train the customer's team so they can own the system after handover.
- **Escalation.** You are the person who turns a vague customer complaint into a reproducible bug report for the core product team.

## Signals interviewers look for

1. **Customer empathy with technical depth.** You can explain a trade-off to a non-engineer and still defend it in a design review.
2. **Scoping under ambiguity.** You cut a project into something shippable in weeks without pretending the hard parts do not exist.
3. **Ownership.** You stay with a problem through integration, rollout and the first production incident.
4. **Communication.** Written updates are short, honest and decision-oriented. Bad news arrives early.
5. **Adaptability.** When the customer's data changes shape or a dependency slips, you re-plan instead of defending the original design.

## How to answer "what does an FDE do?"

Lead with outcomes: "An FDE makes an AI product produce a measurable result inside a customer's constraints — their data, their security model, their timeline." Then give one concrete example from your experience with discovery, integration, evaluation and handover. Avoid describing the role as pure consulting or pure engineering; the value is the combination.

## Common traps

- Treating the customer's requested solution as the requirement. Ask what outcome they need and why the current process fails.
- Skipping the eval set because the demo looked good. Demos are curated; production is not.
- Building a bespoke fork that the core team cannot maintain. Prefer configuration, adapters and documented extension points.
- Disappearing during integration. Frequent, small updates build more trust than a perfect reveal at the end.
