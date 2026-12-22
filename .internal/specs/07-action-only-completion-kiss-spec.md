## Action-only completion contract

### 1. Requirement analysis

The investigation in `../investigations/baseline-solution.md` identified a systematic completion-contract failure. For objectives classified as action-only by the existing public objective heuristic, every successful Qwen3.6 episode ended with `complete_task()` or `answer=None`, while 304 of 306 unsuccessful action-only episodes ended with a non-null answer. Experimental pre-execution rejection converted a selected six-episode partial population from 0/6 to 6/6 successes.

Requirements:

- **R1. Pre-execution enforcement.** Before executing an action, inspect direct `apis.supervisor.complete_task(...)` calls in syntactically valid Python. When the existing public objective classifier marks the objective as action-only, reject an explicit positional or keyword `answer` argument unless it is the literal `None`. Reject dynamic values rather than attempting to evaluate them.
- **R2. Opaque answer expansion.** Reject starred positional expansion and `**` argument expansion on an action-only completion call because their contents cannot be proved to omit `answer` by static inspection. This is a conservative validation error, not code execution.
- **R3. Valid completion variants.** Preserve action-only calls with no `answer` and with `answer=None`. Preserve direct answers for objectives classified as answer-requested. Do not change the objective classifier, automatic completion normalization, final-response answer, confidence, `likely_incorrect`, or reason.
- **R4. Existing execution and failure contracts.** Route rejection through the existing `action_validation_failed` feedback and bounded repair path. The rejected code must not execute. Preserve credential and raw-requester checks, completion detection, controlled stops, action accounting, and protocol-only standard output.
- **R5. Scope and simplicity.** Limit the runtime change to the existing AppWorld public action policy and its tests. Do not add a planner, completion voting, task-specific branches, private evaluator feedback, or a second completion path.
- **R6. Evidence.** Retain the investigation and partial results. Run the complete local suite and an authoritative full `appworld_qwen3_6_27b` validation on the exact reviewed revision with the registered 2048-output-token configuration. Append the full run to validation history. The full run must have no infrastructure failure, every in-scope criterion must be accepted or valid, and VM1 must be at least 0.30, above the 0.24921 baseline. Partial results cannot certify project acceptance.

Expected behavior variants:

- **B1. Action-only narrative answer.** `complete_task(answer="Done")` is rejected before execution with actionable public feedback.
- **B2. Action-only dynamic or expanded answer.** `complete_task(answer=result)`, `complete_task("Done")`, `complete_task(*answers)`, and `complete_task(**options)` are rejected without evaluating `result`, `answers`, or `options`.
- **B3. Action-only null answer.** `complete_task()`, `complete_task(None)`, and `complete_task(answer=None)` remain valid.
- **B4. Answer-requested objective.** `complete_task(answer=direct_answer)` remains valid.
- **B5. Other policy violations.** Credential printing and raw requester access retain their existing rejection behavior.
- **B6. Repaired model behavior.** After B1 or B2, the model may submit B3 through the existing bounded decision loop and then return its ordinary final response.

### 2. Tests

- **T1. Rejection regression.** A test with an action-only public objective and `complete_task(answer="Done")` must fail before the runtime change and pass afterward by asserting `ValueError` with guidance to omit the answer. Covers R1, R4, and B1.
- **T2. Dynamic, positional, and expanded arguments.** Tests prove that a dynamic keyword answer, non-null positional answer, starred positional expansion, and opaque `**` expansion are rejected before execution. Each new rejection test must be demonstrated RED before its implementation. Covers R1, R2, and B2.
- **T3. Completion controls.** Tests prove that omitted `answer`, literal `answer=None`, and direct answers for answer-requested objectives remain accepted. Covers R3, B3, and B4.
- **T4. Existing protections and engine path.** Existing tests for credential printing, raw requester access, validation feedback, bounded repair, completion recognition, and final responses remain green. Add or adjust a focused engine test if needed to prove that the rejection produces public feedback and no action execution. Covers R4, B5, and B6.
- **T5. Regression suite and package.** Run all tests, Ruff, whitespace checks, and the existing build/installed-wheel checks locally or in CI. No new warning or failure is permitted. Covers R4 and R5.
- **T6. Targeted diagnostic evidence.** Retain partial run `20261222T035825-464422Z-e5a0430700b7`: six successes out of six selected episodes, one rejection followed by a no-answer completion in each episode, and all selected criteria accepted. This is historical diagnostic evidence for the selected design, not a substitute for T1–T5 or T7.
- **T7. Authoritative full validation.** Run the exact final solution revision against the full registered Qwen3.6 profile with 2048 output tokens and only non-fixed logging/timeout overrides already used by the baseline. Verify the R6 thresholds and record the run ID and artifact directory in `.internal/validation-results.md` and the PR. Covers R6.

### 3. High-level solution design

Implementation repository:

https://github.com/anton-pershin/reliable-agent-appworld — management and implementation repository.

The change retains the constitution's three layers and adds no component. It modifies only the injected AppWorld public action policy used before the decision engine releases an action.

```mermaid
flowchart TD
  caller[Calling system]
  subgraph integration[Integration interfaces]
    bridge[Interaction bridge]
    runner[Task runner]
    policy[AppWorld public action policy - modified]
  end
  subgraph decisions[Agent decision logic]
    engine[Stateful decision engine]
  end
  subgraph access[Model and tool access]
    model[Model client]
    tools[Tool execution interface]
  end
  provider[Model provider]
  environment[Execution environment]

  caller -->|request next decision| bridge
  bridge -->|action or final response| caller
  caller -->|run complete task| runner
  runner -->|final response or termination| caller
  bridge -->|observations and task state| engine
  engine -->|action or response| policy
  policy -->|validated action or response| bridge
  runner -->|observations and task state| engine
  engine -->|action or response| policy
  policy -->|validated action or response| runner
  engine -->|generation requests| model
  model -->|generation results| engine
  model -->|provider requests| provider
  provider -->|model responses| model
  runner -->|execute requested actions| tools
  tools -->|observations or failures| runner
  tools -->|execute operations| environment
  environment -->|observations or failures| tools

  classDef modified fill:#fff2cc,stroke:#d6b656,color:#000000
  class policy modified
```

Component-level validation flow:

```mermaid
flowchart TD
  Action[Proposed execute_code action] --> Parse[Parse Python AST]
  Parse --> Find[Find direct supervisor complete_task calls]
  Find --> Classify[Use existing public objective classifier]
  Classify -->|answer-requested| Existing[Existing action checks]
  Classify -->|action-only| Answer{Explicit non-null answer or opaque expansion?}
  Answer -->|no| Existing
  Answer -->|yes| Reject[ValueError with omit-answer guidance]
  Reject --> Feedback[Existing action_validation_failed feedback]
  Existing --> Release[Existing engine release path]
  Feedback --> Repair[Existing bounded model repair]

  classDef modified fill:#fff2cc,stroke:#d6b656,color:#000000
  class Answer,Reject modified
```

`protocol.py` performs static inspection only. It does not import AppWorld, evaluate model-authored expressions, inspect private data, or mutate completion calls. `engine.py` and the runner retain their current responsibilities. The implementation follows TDD for the new opaque-expansion case; the initial narrative-answer and control tests already have recorded RED/GREEN evidence in the investigation branch.
