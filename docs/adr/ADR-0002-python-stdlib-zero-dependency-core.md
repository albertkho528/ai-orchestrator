# ADR-0002: Zero-Dependency Python 3.11+ Standard Library Core

- **Status**: Accepted
- **Date**: 2026-12-01

## Context
The repository owner prioritizes low maintenance, high security, and frictionless onboarding on Windows/macOS/Linux without dependency conflicts, while future workloads span academic math, quantitative finance, and data processing.

## Decision
Implement the v0.1.0 core exclusively with the Python 3.11+ standard library (`argparse`, `dataclasses`, `json`, `urllib.request`, `subprocess`, `unittest`).
