# Industry Context Pack

> Summaries of public knowledge about AI safety, observability, and agent ops.
> Used as background context for comment generation.

## AI Agent Observability
- Structured logging of every LLM call, tool invocation, and decision point.
- Key metrics: latency per step, token usage, error rates, fallback triggers.
- Common pattern: audit trail → incident taxonomy → root-cause analysis.

## Common Agent Failure Modes
- Tool call hallucination (calling a tool that doesn't exist or with wrong params).
- Infinite loops / runaway costs from recursive agent calls.
- Context window overflow leading to dropped instructions.
- Unvalidated outputs passed to downstream systems (SQL injection via LLM, etc.).

## Guardrails & Patterns
- Input validation before and after every tool call.
- Cost caps and iteration limits on agent loops.
- Human-in-the-loop checkpoints for high-risk actions (financial, PII, external comms).
- Eval frameworks: offline evals (test suites) vs. online evals (production monitoring).

## Terminology
- **HITL**: Human-in-the-loop — requiring human approval for certain agent actions.
- **Evals**: Evaluation suites that test agent behavior against expected outcomes.
- **Incident response**: Process for detecting, triaging, and remediating agent failures.
- **Audit trail**: Immutable log of every action an agent took, with timestamps and context.
