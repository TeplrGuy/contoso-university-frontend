# GitHub-native agentic SDLC demonstration

Every change remains a pull request into protected `main`. AI output is
advisory: it does not approve, merge, deploy, or replace a human reviewer.

## Pull-request confidence path

1. Use the pull-request template to record intent, risk, rollback, exact test
   evidence, and review focus. Clearly identify AI-assisted changes.
2. Azure Pipelines remains the independent build and test gate.
3. CodeQL scans C# and JavaScript/TypeScript on pull requests, `main`, and
   weekly. Dependency Review blocks newly introduced high-or-higher vulnerable
   dependencies when GitHub Advanced Security supports the action.
4. Dependabot proposes bounded npm, NuGet, and GitHub Actions updates. Review
   and test those PRs exactly like human-authored changes.
5. Native automatic Copilot review may be enabled in repository settings when
   the required plan is available. The bounded agentic review workflow remains
   maintainer-dispatched and advisory.

Repository administrators should require the Azure Pipelines build, `CodeQL /
Analyze C# and JavaScript`, and `Dependency Review / Review dependency changes`
before merge only after each check has completed successfully on a trial PR.
Keep at least one human approval and dismiss stale approvals. Do not weaken
branch protection to make this demonstration pass.

## Interpreting results

- Inspect the actual check, review, and Security tab result; workflow success
  alone is not evidence that an agent published useful output.
- Treat Copilot and agent comments as untrusted review suggestions. Verify cited
  files and behavior, and resolve or document every material finding.
- Code scanning and dependency alerts require repository security features and
  suitable licensing. If unavailable, leave protections intact and record the
  check as blocked rather than bypassing it.
- Never place secrets, customer data, or production context in prompts,
  comments, test fixtures, or artifacts.

This configuration is repository-scoped and does not change organization
settings or infrastructure release automation.
