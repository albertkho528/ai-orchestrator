# Model Evaluation Methodology

Models are evaluated separately on **model intelligence** versus **interface automation**:
- A strong model on a free web GUI (e.g., DeepSeek Chat, Qwen Studio) is scored on its reasoning/coding quality first, with manual handoff overhead tracked separately via `human_minutes` in the ledger.
- Subjective capability ratings are explicitly separated from empirical benchmark results.
- Always measure **Effective Cost per Accepted Deliverable** = `API Cost + (Human Minutes / 60 * Hourly Rate)` divided by `Approved Deliverables`.
