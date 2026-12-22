## Qwen decision-efficiency controls

### 1. Requirement analysis

The Qwen3.6 stop investigation found residual deadline and output-budget stops after completion enforcement, retries, and bounded timeout changes. Public traces showed bulky schema output, repeated reads, and delayed execution. Compact discovery removed three of four selected stops at 2048 tokens; the remaining hard task stopped at 2048 but succeeded with 4096 tokens on the same solution revision. Fatal repeated-read rejection and cached-output replay were rejected because they created validation stops or privacy/correctness risks.

Requirements:

- **R1. Immediate short action output.** The code-model prompt must require `ACTION` as the first characters, followed immediately by one short, closed fenced Python block. Preserve the existing `FINAL` JSON path and parser behavior.
- **R2. Compact schema observations.** Onboarding must replace verbose successful-response payloads with recursive field structure and primitive types while retaining API names, descriptions, parameters, constraints, and response-field names. Do not suppress fields needed to use the API.
- **R3. Relationship-focused contact printing.** When relationship terms occur in the public objective, print only contacts whose public relationship data matches those terms. Retain the full contact collection in the persistent `phone_contacts` variable for later filtering and computation. Preserve credential redaction and existing authentication behavior.
- **R4. Nonfatal repeated-read guidance.** After two successful executions of the same literal read-only API signature, a later unambiguous action containing only reads with that signature may receive public validation feedback. The action must execute unchanged. Never replay cached observations, synthesize replacement code, or reject the repeated read. Dynamic or expanded arguments fail open. A recognized mutating API call resets read history; `login` and `complete_task` do not.
- **R5. Existing contracts.** Preserve action-only completion enforcement, credential/requester checks, bounded model/output retries, controlled stops, protocol output, action accounting, and private evaluation isolation. Add no planner, task-specific branch, or private feedback.
- **R6. Evidence.** Run focused tests, the complete local suite, Ruff, and whitespace checks. Retain the compact-discovery diagnostics and the controlled 2048/4096 hard-task comparison. Require the selected 18-task stop cohort to reach zero stops before adopting a larger registered output budget, then verify the final revision on a representative repeated partial population. Partial results do not certify project acceptance.

Expected behavior variants:

- **B1. Normal action.** The model emits `ACTION` first and one short complete code block; existing execution continues unchanged.
- **B2. Nested response schema.** Nested dictionaries, lists, booleans, numbers, strings, and nulls retain their field structure without verbose example payloads.
- **B3. Relationship objective.** Nonmatching contacts are omitted only from printed bootstrap output; later code can still access every contact through `phone_contacts`.
- **B4. Third repeated read.** Public feedback requests reuse of prior observations, while the original code remains byte-for-byte unchanged and no validation failure is emitted.
- **B5. Dynamic or failed read.** Dynamic arguments, expansions, ambiguous calls, and unsuccessful attempts do not establish a repeated-read warning.
- **B6. Mutation boundary.** A recognized write clears earlier read counts so post-write verification remains allowed.

### 2. Tests

- **T1. Prompt contract.** Tests verify the immediate `ACTION`, short closed-block wording, and preserved `FINAL` behavior. Covers R1 and B1.
- **T2. Schema compaction.** Fake-API onboarding tests cover nested response fields, primitive types, empty lists, and retained parameters. Covers R2 and B2.
- **T3. Contact filtering and persistence.** Tests prove relationship-filtered output, no relationship-term false positives, full in-memory contact retention, and secret-safe bootstrap. Covers R3 and B3.
- **T4. Nonfatal repeated-read controls.** Tests prove that a third identical successful read leaves code unchanged, appends public feedback, and emits no `action_validation_failed`. Engine tests prove ordinary execution continues. Covers R4 and B4.
- **T5. Fail-open and mutation tests.** Tests cover dynamic values, starred/expanded arguments, failed attempts, login, unsuccessful writes, recognized writes, and control-flow history preservation. Covers R4, B5, and B6.
- **T6. Local quality gates.** Run all tests, Ruff, and `git diff --check` with no new failure or warning. Covers R5.
- **T7. Diagnostic evidence.** Retain run `20261222T182537-333960Z-b0d0a90d59d6`: three of four residual stops disappeared at 2048 tokens. Retain the same-revision hard-task pair `20261222T215824-622888Z-335563f02618` and `20261222T221448-900623Z-24806d8409af`: the first stopped at 2048 tokens and the second succeeded at 4096. Neither pair proves population-level behavior. Covers R6.
- **T8. Cohort and repeated verification.** Record the 18-task 4096-token cohort outcome, then run the final revision on a representative repeated partial population. Near-zero stops means zero stopped episodes in the selected 18-task cohort and no more than one stopped episode in the repeated verification population; any residual stop requires trace analysis before PR readiness. Covers R6.

### 3. High-level solution design

Implementation repository:

https://github.com/anton-pershin/reliable-agent-appworld — management and implementation repository.

The change adds no architectural component. `model.py` and `prompts/react.txt` define concise public decision guidance. The existing AppWorld onboarding string compacts public schemas and filters only printed relationship contacts. `appworld_validate_action` in `protocol.py` performs static literal-signature counting and appends nonfatal public feedback through the existing `TaskState.validation_feedback` channel.

```mermaid
flowchart TD
  Objective[Public objective] --> Prompt[Concise ACTION-first prompt]
  Objective --> Onboarding[Deterministic public onboarding]
  Onboarding --> Schemas[Compact response-field structure]
  Onboarding --> Contacts[Relationship-filtered contact printing]
  Contacts --> Memory[Full persistent contact collection]
  Action[Proposed execute_code action] --> Policy[Existing AppWorld public action policy]
  Attempts[Successful public attempts] --> Policy
  Policy -->|third identical literal read| Warn[Append nonfatal reuse feedback]
  Policy -->|all actions| Existing[Existing safety and completion checks]
  Warn --> Release[Release original action unchanged]
  Existing --> Release

  classDef modified fill:#fff2cc,stroke:#d6b656,color:#000000
  class Prompt,Schemas,Contacts,Warn modified
```

The policy never evaluates model-authored values, reads private data, stores observation payloads, or changes generated code. Full validation and constitution acceptance remain separate from this spec's partial stop-reduction gates.
