---
title: Coding interviews with and without AI assistance
topic: coding
source: original study notes
---

# Coding interviews with and without AI assistance

There are two coding rounds. Stage 2 is a classic data structures and algorithms interview in your own IDE with your own test runner. Stage 3 is an AI-enabled round in a hosted IDE with an existing repository: you extend, fix or refactor code while an assistant is available. Both are 60 minutes and both are observed live over screen share.

## Stage 2: data structures interview

Use a repeatable loop so you never freeze:

1. **Restate and clarify.** Inputs, outputs, constraints, edge cases, expected scale. Ask about duplicate values, empty input, integer range.
2. **Give the baseline.** A brute-force solution with its complexity proves you can ship something correct.
3. **Improve with a named pattern.** Two pointers, sliding window, hash map, heap, BFS/DFS, binary search on the answer, dynamic programming, union-find. Say the pattern out loud and why it fits.
4. **Code in small steps.** Narrate invariants. Keep names meaningful. Extract a helper only when it reduces duplication.
5. **Test before declaring done.** Walk a tiny case, an edge case and a failing case. If time permits, write the tests in your framework.
6. **Discuss trade-offs.** Time versus space, readability versus micro-optimization, what changes at 10x scale.

The interviewer wants to see several viable approaches and a reasoned choice, not a memorized trick. Debugger use is welcome; print-statement archaeology under time pressure is slower than stepping through.

## Stage 3: AI-assisted code design

You get a repository in a language you may not know well. The assessment is about directing the assistant, reading unfamiliar code and keeping quality high, not about language trivia.

### A workflow that scores well

- **Orient first.** Ask the assistant to summarize the module layout, the entry point and how tests run. Verify its claims by opening the files yourself.
- **Find the seam.** Identify the smallest existing pattern that matches the change: a handler, a service, a test fixture. Extending a local pattern beats inventing a new abstraction.
- **Write the test first.** Describe the behavior you want in a failing test. Use the assistant to draft it, then read it line by line.
- **Make the smallest change.** Ask for a patch scoped to one file. Reject rewrites that touch unrelated code.
- **Review every line.** You own the code, including hallucinated imports and silently changed error handling.
- **Run the suite.** Fix failures by reading the failure, not by asking the assistant to "make tests pass" indiscriminately.

### Things that hurt candidates

- Accepting a large generated diff without reading it.
- Hiding uncertainty about the language. Say "I am not sure how this language handles X; I will check the existing code and ask the assistant to explain."
- Skipping tests because the assistant said the change was simple.
- Refactoring unrelated code because it looked messy. Mention it; do not do it mid-task.

## Communication under observation

Think aloud in short units: "I will add a parser branch, then a test for the empty case, then run the suite." When blocked for more than a minute, state the hypothesis and the next experiment. Interviewers grade adaptability as much as correctness.
