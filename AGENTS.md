# Contoso University Frontend agent and review guidance

## Scope

This repository contains the independently buildable Contoso University
ASP.NET Core frontend and its Playwright browser tests. Azure Boards is
authoritative for requirements. Link pull requests to the applicable `AB#`
work item. Azure Pipelines owns application CI/CD; GitHub Actions is limited
to approved repository automation.

## Review priorities

Review changed behavior and adjacent code. Report only specific,
high-confidence, actionable findings with a path, impact, and verification
step. Prioritize:

1. Authentication or authorization bypass and unsafe API-token handling.
2. Cross-site scripting, open redirects, request forgery, exposed secrets,
   sensitive logging, and unsafe URL or HTML construction.
3. Frontend/API contract drift, incorrect required-route behavior, and broken
   error or empty states.
4. Accessibility, keyboard navigation, validation, cancellation, and
   user-visible regression defects.
5. Missing negative-path tests, flaky Playwright tests, and tests that do not
   exercise the changed behavior.
6. Concrete performance regressions such as repeated remote calls, blocking
   I/O, oversized responses, or avoidable hot-path work.

Avoid style-only comments, speculative findings without a reachable failure
mode, and duplicates of existing CodeQL, dependency, test, or review results.

## Required evidence

Before recommending approval, verify the exact pull-request head has:

- Linked Azure Boards acceptance criteria.
- Passing locked restore, format, build, unit/package-integrity, and
  Playwright E2E checks in Azure Pipelines.
- Passing CodeQL and applicable dependency/secret checks.
- Every high-confidence AI or security finding resolved or explicitly
  dispositioned with evidence.
- At least one independent human approval. AI review is advisory and never
  supplies this approval.

Do not treat an agent summary or confidence statement as test evidence.

## Constraints

- Preserve user-facing behavior and API compatibility unless the work item
  explicitly authorizes a change.
- Keep secrets, credentials, connection strings, and customer data out of
  code, tests, prompts, logs, and fixtures.
- Preserve lock files and deterministic restore; do not bypass package audit.
- Do not weaken tests, security checks, branch rules, or reviewer requirements
  to obtain a green result.
- Do not add a competing application deployment workflow to GitHub Actions.
- Agents and reviewers must not approve, merge, deploy, or bypass policies.

## Review output

List blocking correctness/security findings first, then non-blocking
improvements, followed by the evidence needed to close each finding. If no
material defect is found, say so without claiming the PR is safe to merge
until all required checks and independent approval are complete.
