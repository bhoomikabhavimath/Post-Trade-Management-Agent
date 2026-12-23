# Trade Confirmation Mismatch Policy

## Purpose
Defines the handling of trade confirmation mismatches.

## Policy ID
POL-TRD-001

## Version
1.0

## Effective From
2026-01-01

## Applicable Exception Types
trade_confirmation_mismatch

## Rules

1. Compare the internal trade record with the counterparty
   confirmation.

2. Identify all mismatching fields and preserve their original values.

3. Do not automatically overwrite the internal trade record
   or counterparty confirmation.

4. Request counterparty clarification when the mismatch
   cannot be resolved from authoritative evidence.

5. Every proposed corrective change requires authorised
   human approval.

6. Record the evidence, decision, approval and final outcome.