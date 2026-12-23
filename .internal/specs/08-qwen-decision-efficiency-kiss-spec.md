## Qwen discovery-efficiency controls

### 1. Requirement analysis

The Qwen3.6 stop investigation found residual deadline and output-budget stops after completion enforcement, retries, and bounded timeout changes. Public traces showed bulky schema output, repeated reads, and delayed execution. Compact discovery removed three of four selected stops at 2048 tokens; the remaining hard task stopped at 2048 but succeeded with 4096 tokens on the same solution revision. Fatal repeated-read rejection and cached-output replay were rejected because they created validation stops or privacy/correctness risks. Repeated-read warnings were absent from the public protocol, leaving model exposure unproven; a restored structural-warning experiment worsened the eight-episode screen to six stops and was reverted.

Requirements:

- **R1. Immediate short action output and source-grounded verification.** The code-model prompt must require `ACTION` as the first characters, followed immediately by one short, closed fenced Python block. Preserve the existing `FINAL` JSON path and parser behavior. After each observation, retain exact source identifiers and values, completed writes, and a source-grounded pending plan. Derive pending targets only from observed evidence. Before rereading, identify the missing field; on an error, correct the failed step using existing schema and state instead of restarting discovery. After requested writes, verify once through a documented read API and complete immediately.
- **R2. Compact schema observations.** Onboarding must replace verbose successful-response payloads with recursive field structure and primitive types while retaining API names, descriptions, parameters, constraints, and response-field names. Do not suppress fields needed to use the API.
- **R3. Relationship-focused contact printing.** When whole-word, plural-aware relationship aliases occur in the public objective, print only contacts whose public relationship data matches those terms. Substrings such as `friendly` must not trigger contact discovery. Retain the full contact collection in the persistent `phone_contacts` variable for later filtering and computation. Preserve credential redaction and existing authentication behavior.
- **R4. Existing contracts, scope, and progress checkpoints.** Preserve action-only completion enforcement, credential/requester checks, bounded model/output retries, controlled stops, protocol output, action accounting, and private evaluation isolation. Expose `progress_feedback_interval` through environment and CLI configuration, defaulting to 5 and allowing 0 to disable it. Starting at twice the interval, add one nonfatal `progress_feedback` message at each interval until completion: consolidate retained evidence and execute the next pending write or answer instead of restarting discovery. Do not change the proposed action. Add no planner, repeated-read cache, rejection, or warning policy, task-specific branch, or private feedback.
- **R5. Evidence.** Run focused tests, the complete local suite, Ruff, and whitespace checks. Retain the compact-discovery diagnostics and the controlled 2048/4096 hard-task comparison. Require no more than one stopped episode in the selected 18-task stop cohort before adopting a larger registered output budget, then require no more than one stopped episode in a representative repeated partial population on the final revision. Partial results do not certify project acceptance.

Expected behavior variants:

- **B1. Normal action and pending plan.** The model emits `ACTION` first and one short complete code block. Its prompt requires retained source evidence, a pending plan, failed-step recovery, and one documented post-write verification.
- **B2. Nested response schema.** Nested dictionaries, lists, booleans, numbers, strings, and nulls retain their field structure without verbose example payloads.
- **B3. Relationship objective.** Nonmatching contacts are omitted only from printed bootstrap output; later code can still access every contact through `phone_contacts`.
- **B4. Existing policy violations.** Action-only narrative answers, credential printing, and raw requester access retain their existing behavior.
- **B5. Periodic progress checkpoint.** Before the configured threshold, `progress_feedback` is empty. At each later interval before completion, it asks for exact pending steps and immediate execution; generated actions remain unchanged.

### 2. Tests

- **T1. Prompt contract.** Tests verify the immediate `ACTION`, short closed-block wording, preserved `FINAL` behavior, source-grounded pending plan, failed-step recovery, and one documented post-write verification. Covers R1 and B1.
- **T2. Schema compaction.** Fake-API onboarding tests cover nested response fields, primitive types, empty lists, and retained parameters. Covers R2 and B2.
- **T3. Contact filtering and persistence.** Tests prove relationship-filtered output, no relationship-term false positives, full in-memory contact retention, and secret-safe bootstrap. Covers R3 and B3.
- **T4. Local quality gates and progress checkpoints.** Run all tests, Ruff, and `git diff --check` with no new failure or warning. Existing completion and safety tests remain green. Prompt tests prove pre-threshold silence, periodic nonfatal feedback, and unchanged actions. Covers R4, B4, and B5.
- **T5. Diagnostic evidence.** Retain run `20261222T182537-333960Z-b0d0a90d59d6`: three of four residual stops disappeared at 2048 tokens. Retain the same-revision hard-task pair `20261222T215824-622888Z-335563f02618` and `20261222T221448-900623Z-24806d8409af`: the first stopped at 2048 tokens and the second succeeded at 4096. These runs used a later removed read-warning design whose warning text is absent from the public protocol; model exposure is unknown, so they remain evidence for compact discovery and token-budget behavior, not for the removed policy. Neither pair proves population-level behavior. Covers R5.
- **T6. Cohort and repeated verification.** Record the 18-task 4096-token cohort outcome, then run the final revision on a representative repeated partial population. Near-zero stops means at most one stopped episode in the selected 18-task cohort and at most one stopped episode in the repeated verification population; every residual stop requires trace analysis before PR readiness. Covers R5.

### 3. High-level solution design

Implementation repository:

https://github.com/anton-pershin/reliable-agent-appworld — management and implementation repository.

The change adds no architectural component. `model.py` and `prompts/react.txt` define concise public decision guidance. The existing AppWorld onboarding string compacts public schemas and filters only printed relationship contacts. The existing public action policy and decision engine remain unchanged by this spec.

```mermaid
flowchart TD
  Objective[Public objective] --> Prompt[Concise ACTION-first prompt]
  Objective --> Onboarding[Deterministic public onboarding]
  Onboarding --> Schemas[Compact response-field structure]
  Onboarding --> Contacts[Relationship-filtered contact printing]
  Contacts --> Memory[Full persistent contact collection]
  Prompt --> Engine[Existing decision engine]
  Schemas --> Engine
  Memory --> Engine
  Engine --> Policy[Existing public action policy]
  Policy --> Release[Existing action release path]

  classDef modified fill:#fff2cc,stroke:#d6b656,color:#000000
  class Prompt,Schemas,Contacts modified
```

The implementation never evaluates model-authored values during onboarding, reads private data, stores replayable observation payloads, or changes generated code through a repeated-read policy. Full validation and constitution acceptance remain separate from this spec's partial stop-reduction gates.
