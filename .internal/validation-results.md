## Full-validation history

| Run ID | Spec | Solution commit | Run status | Run directory |
|--------|------|-----------------|------------|---------------|
| `20261125T132059-063795Z-2c936467dd77` | [01: Baseline AppWorld agent](specs/01-baseline-agent-general-spec.md) | `f8da94d9e8747317eedefed7a0260a69c6b9d606` | completed | `/tmp/opencode/appworld-validation-agent-artifacts/20261125T132059-063795Z-2c936467dd77` |
| `20261126T131246-900491Z-c65d4f90b51e` | [02: Verified reactive accuracy improvements](specs/02-verified-react-accuracy-general-spec.md) | `21dc8d4014b0cfe68ab65ec0cd30876bb1bb2bc9` | completed | `/tmp/opencode/appworld-validation-agent-artifacts/20261126T131246-900491Z-c65d4f90b51e` |
| `20261128T060940-798055Z-8ecd81cbbef6` | [06: Fenced reactive accuracy and decision throughput](specs/06-fenced-react-accuracy-general-spec.md) | `46fea3b1b0fe8cca72fe0352521723eafca8e8ab` | completed | `/home/tony/reps/github/anton-pershin/gerry-please/.gerry-stage3/worktrees/wf_28e5cfa21ccc428a96e600dabc675445/artifacts/issue6-investigation/full-runs/20261128T060940-798055Z-8ecd81cbbef6` |
| `20261220T033859-309435Z-33d01e5453ef` | [Constitution: per-model acceptance](constitution-spec.md) | `acf77183d09f5013d76e38f8ed2b6a304fa1f943` | completed | `/home/tony/reps/github/anton-pershin/agent-validation/artifacts/runs/20261220T033859-309435Z-33d01e5453ef` |
| `20261222T063220-878572Z-8197c7551966` | [07: Action-only completion contract](specs/07-action-only-completion-kiss-spec.md) | `5c9c4c22efd5cb53eb0cad5897b5b8c53833647a` | aborted | `/home/tony/reps/github/anton-pershin/agent-validation/artifacts/runs/20261222T063220-878572Z-8197c7551966` |
| `20261223T112217-373933Z-ef008f2fc770` | [07: Action-only completion contract](specs/07-action-only-completion-kiss-spec.md); [08: Qwen discovery-efficiency controls](specs/08-qwen-decision-efficiency-kiss-spec.md) | `1506cf66a11dbec0b46587a914433db8d3567884` | completed | `/home/tony/reps/github/anton-pershin/agent-validation/artifacts/runs/20261223T112217-373933Z-ef008f2fc770` |

### Latest full-run details

Run `20261223T112217-373933Z-ef008f2fc770` used profile `appworld_qwen3_6_27b`, validator and acceptance-contract revision `96e8f174b489c3ba9139ff23b32a861a18afb3fb`, and verified solution commit `1506cf66a11dbec0b46587a914433db8d3567884`. It completed all 630 episodes with 240 successes (38.10%), 26 completed unsuccessful episodes, and 364 stops. AC1 and AC3 were valid; AC2 and AC7 were accepted. The user's >60% merge-readiness gate failed. A serving outage accounted for 348 connection stops. Full evidence: `investigations/evidence/qwen3-6-full-1506cf6-result.json`.
