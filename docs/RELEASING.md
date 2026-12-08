# Release checklist

AI Orchestrator uses semantic versioning for prototype milestones. A changelog entry records what changed; it does not imply a GitHub release has been published.

1. Update the version consistently in `pyproject.toml`, `src/ai_orchestrator/__init__.py`, the dashboard startup message, the dashboard header and the README. Update `CHANGELOG.md` with the changes users can verify.
2. Run the [contributor checks](../CONTRIBUTING.md#local-checks) and confirm CI on the exact release commit. Start the dashboard on localhost and check that it loads.
3. Verify the intended tag does not already exist. Publish a GitHub release for the exact verified commit using `vX.Y.Z`; do not move an existing tag. Summarize changes and limits in the release notes.
4. Verify that the GitHub release points to the versioned commit. Publishing a GitHub release is separate from distribution through a package registry.

Use synthetic test inputs. Do not upload local run bundles, provider credentials, or private prompts as release assets.
