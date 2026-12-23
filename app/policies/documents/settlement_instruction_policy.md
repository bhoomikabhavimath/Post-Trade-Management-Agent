# Settlement Instruction Correction Policy

## Purpose
Defines the procedure for handling settlement instruction mismatches.

## Policy ID
POL-SET-001

## Version
1.0

## Effective From
2026-01-01

## Applicable Exception Types
settlement_instruction_mismatch

## Rules

1. The internal trade record alone must not be treated as
   sufficient authority to modify a settlement instruction.

2. Before proposing a settlement instruction correction,
   operations must verify that the internal trade record and
   counterparty confirmation agree on the settlement date.

3. If the internal trade record and counterparty confirmation
   disagree, do not propose an automatic correction.
   Request counterparty clarification.

4. Every proposed correction must identify:
   - Trade ID
   - Existing settlement instruction
   - Proposed settlement date
   - Supporting evidence
   - Policy reference

5. Every settlement instruction correction requires
   authorised human approval before execution.

6. All corrections must be recorded in the operational audit trail.