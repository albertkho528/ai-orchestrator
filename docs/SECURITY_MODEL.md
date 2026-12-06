# Security Model & Honest Limitations

## Controls Implemented
1. **No execution on import**: `import` only parses text and writes inert files.
2. **Localhost dashboard hardening**: Binds strictly to `127.0.0.1`, validates `Host` and `Origin` headers, and requires a per-session `X-Orchestrator-Token` CSRF header on every `POST`.
3. **Optional Docker container isolation (`--sandbox docker`)**: Runs `python_script` verifiers with `--network=none --read-only --memory=256m --cpus=1 --pids-limit=64 --user=65534:65534` and read-only mounts.
4. **Secret redaction & path confinement**: Redacts API keys in prompts/logs, strips secret env vars from subprocesses, and blocks path traversal.

## Honest Remaining Limitations
- When Docker is **not** installed or running, `python_script` verifiers execute in a local Python subprocess (`python -I`, stripped secret env vars, temp cwd, 15s timeout). **This is NOT a complete security sandbox**: malicious Python code could still read non-secret local files or make network calls. Always review untrusted code in the Artifact Preview panel before clicking **Run Verification** when running without Docker.
