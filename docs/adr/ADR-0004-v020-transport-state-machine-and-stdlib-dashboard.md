# ADR-0004: Stdlib Localhost Dashboard, 8-State Machine & Multi-Mode Artifact Transport

- **Status**: Accepted
- **Date**: 2026-12-02

## Context
Live Windows PowerShell testing on Python 3.14.3 exposed Markdown indentation corruption from consumer web chats, excessive CLI friction, attempt overwrites, stale verification, and demo contamination of benchmarks.

## Decision
1. Keep a zero-dependency Python stdlib backend (`ThreadingHTTPServer`) + vanilla JS/CSS UI so Python 3.14.3 Windows users never hit C-extension build failures.
2. Enforce an 8-state machine with immutable attempts and separate transport vs. implementation retries.
3. Replace delimiter-only transport with Raw/File upload + single-fence extraction + corruption/truncation/duplicate detection without speculative indentation rewriting.
