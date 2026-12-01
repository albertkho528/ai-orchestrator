# Owner Handoff — Exact Steps to Publish to GitHub & Run Your First Task

1. **Install prerequisites** (skip if already installed):
   - Python 3.11+: https://www.python.org/downloads/ (on Windows, check "Add python.exe to PATH").
   - Git: https://git-scm.com/downloads
2. **Download and unzip** `ai-orchestrator-bootstrap.zip` to a convenient folder (e.g., `C:\\dev\\ai-orchestrator-staging` or `~/dev/ai-orchestrator-staging`).
3. **Clone your existing GitHub repository** and copy the unzipped files into it:
   ```bash
   git clone https://github.com/albertkho528/ai-orchestrator.git
   cd ai-orchestrator
   # Copy all files (including hidden .github/, .gitignore, .editorconfig, .env.example)
   # from the unzipped ai-orchestrator/ folder into this directory.
   ```
4. **Verify locally before committing**:
   ```bash
   PYTHONPATH=src python3 -m unittest discover -s tests -v
   ```
   Expected result: all tests pass (`OK`).
5. **Commit and push to `main`**:
   ```bash
   git add .
   git commit -m "chore: bootstrap verification-first ai-orchestrator v0.1.0 MVP"
   git push origin main
   ```
6. **Verify GitHub Actions CI**: Open https://github.com/albertkho528/ai-orchestrator/actions and confirm the `CI` workflow turns green.
7. **Run your first real Microeconomics task with DeepSeek Free**:
   - Run `PYTHONPATH=src python3 -m ai_orchestrator prepare --task examples/microecon_cobb_douglas/task.json --run-id econ-live-01`
   - Open `.orchestrator_runs/econ-live-01/attempt_01_prompt.md`, copy it, and paste it into https://chat.deepseek.com
   - Save DeepSeek's response to `deepseek_reply.txt`, then run `import`, `verify`, `repair` (if needed), and `approve`.
