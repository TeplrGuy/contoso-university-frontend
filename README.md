# Contoso University Frontend

The ASP.NET Core Razor Pages frontend calls the Contoso University Backend over
HTTP. It has no project reference to the backend and does not connect to a
database. The existing Razor Pages and backend route and
pagination contract are preserved. `GET /health` checks frontend liveness only;
it does not assert backend or database readiness. `GET /health/ready` checks
the configured backend's relative `health/ready` endpoint: it returns 200 only
when the backend returns 200, otherwise 503, including on timeout or redirect.
The check times out after six seconds, does not follow redirects or expose
backend response details, and sends `Cache-Control: no-store`. This reflects
the backend's readiness contract, not an end-to-end user journey.

## Build and run locally

Run these commands from the repository root in PowerShell. Installations are not
part of this workflow. The repository pins .NET SDK `10.0.405` for the local
build; upstream pinned `6.0.300` with `latestFeature` roll-forward. The target
remains `net6.0`, and running the publish output requires the .NET and ASP.NET
Core 6.0 runtimes (verified with `6.0.36`).

```powershell
dotnet --version
dotnet build .\src\ContosoUniversity.WebApplication\ContosoUniversity.WebApplication.csproj -c Release
dotnet publish .\src\ContosoUniversity.WebApplication\ContosoUniversity.WebApplication.csproj -c Release --no-build

$env:ASPNETCORE_ENVIRONMENT = 'Development'
$env:ASPNETCORE_URLS = 'http://127.0.0.1:5080'
$env:Api__Address = 'http://127.0.0.1:5081/' # Use the running backend's loopback URL.
Remove-Item Env:\URLAPI -ErrorAction SilentlyContinue

Push-Location .\src\ContosoUniversity.WebApplication\bin\Release\net6.0\publish
try {
    dotnet .\ContosoUniversity.WebApplication.dll
} finally {
    Pop-Location
}
```

In another terminal, run `curl.exe --fail http://127.0.0.1:5080/health` and open
`http://127.0.0.1:5080/Index`. Backend-driven pages such as `/Students` and
`/Students/Details/{id}` require a running backend. For a database-free smoke
check against a local HTTP fixture, run `python .\tests\smoke.py` after
publishing. The smoke check uses dynamically assigned loopback ports and
exercises liveness, student list, paging, search, details and startup
configuration validation. It also checks that the home illustration and site
icon are served. For an injected API `503`, it verifies that the frontend
returns its generic error page (not an empty result), remains live, and serves
student data again without a restart once the fixture recovers. This loopback
test does not replace integration with the real backend or hosted resilience
testing.
The smoke check also exercises backend readiness, failures, redirect rejection,
timeout, recovery and an API path prefix; `/health` remains a liveness check.

For the browser regression test, use Node.js and Python with the same published
app. The test verifies keyboard navigation past the header, the named search
field, and student search and details in Chromium against the synthetic
loopback fixture; it does not contact the backend or Azure.

```powershell
npm ci --ignore-scripts
npx --no-install playwright install chromium
npm run test:browser
```

Set `PLAYWRIGHT_JUNIT_OUTPUT_FILE` to an absolute file path to write a JUnit
report as well as terminal output. Azure Pipelines CI for pull requests
targeting `main` and commits to `main` publishes that report to the build's
Tests tab, including on test failure. Failed tests, missing results, and
publication failures fail the job.

## Configuration

- `URLAPI` takes precedence over `Api__Address` (JSON key `Api:Address`). Remove
  `URLAPI` to use the latter. An invalid override stops startup rather than silently
  falling back. Use an absolute HTTPS URL for remote backends, or HTTP for loopback.
  Do not include credentials, a query or a fragment. Put a trailing slash after
  any API host path prefix so the existing relative routes resolve beneath it.
- The default API address is `http://127.0.0.1:5081/`. `AllowedHosts` allows local
  hostnames by default; set it explicitly for approved hosting. TLS certificate
  validation remains enabled. HTTPS redirection and HSTS are retained outside
  `Development`; the documented plaintext listener is for loopback testing only.
- The split does not include upstream telemetry, launch profiles, deployment
  settings or the unused sample controller that reported synthetic database
  health. The Release build's `NETSDK1138` warning is expected: .NET 6 is out of
  support. Local smoke readiness is not deployment approval.

## CI packaging validation

Successful Azure Pipelines validation publishes `frontend-package-validation-<build-id>`
with a flat ZIP of the tested publish output and a `manifest.json` containing
the source commit, build ID, and ZIP SHA-256. The manifest marks the artifact
as ineligible for deployment. Retrieve it by the exact build ID, not `latest`.
Before writing the manifest, CI compares every ZIP file with the tested publish
output by SHA-256 without extracting it and rejects missing, extra, duplicate,
unsafe, linked, or altered entries. This integrity check is not independent
authentication of the build, source, branch checks, or approvals, and it does
not make the package eligible for deployment.

Run the verifier's focused tests with
`python -m unittest discover -s tests -p test_verify_package.py -v`.

## Bounded repository automation

Issue triage may publish one replaceable advisory comment on the triggering
issue, only for trusted human senders. The maintainer-dispatched test improver
runs from `main` and may open one draft PR changing only `tests/smoke.py`,
after running the existing smoke command. Both retain read-only agent jobs,
threat detection and their existing AI-credit/time limits. They cannot merge,
deploy or update Azure Boards; Boards remains authoritative for acceptance.
The separately dispatched PR-review workflow remains preview-only while its
diff integrity restriction is unresolved. Native automatic Copilot review is
advisory and does not replace required human approval or Azure Pipelines CI.
Only synthetic, non-sensitive repository context is permitted; never include
secrets or customer data. A successful agent job is not proof of a published
comment, a created PR or passing independent tests: inspect the actual output.

GitHub-native pull-request confidence checks add CodeQL, dependency review,
bounded Dependabot updates, and a structured PR summary without changing the
Azure Pipelines build gate. See
[`docs/github-native-sdlc.md`](docs/github-native-sdlc.md) for the review flow,
required repository capabilities, and safe rollout guidance.

## Source and notices

Adapted from [Gibs's MIT-licensed source at `0716ee7`](https://github.com/TeplrGuy/app-dotnet-azsql-appsvc/tree/0716ee7262eff2c268ebb72097ceb93e0fc83536).
The import allowlist was the root `LICENSE` and, under
`src/ContosoUniversity.WebApplication`, the web project file, `Program.cs`,
`PaginatedList.cs`, C# and Razor sources under `Pages`, C# API view models under
`Models/APIViewModels`, and static assets and licenses under `wwwroot`.
See [LICENSE](LICENSE). The campus illustration and site icon are original.
The upstream photos, banners, favicon and Glyphicon fonts are excluded from
source publication and build outputs because redistribution rights were not
established. Bundled Bootstrap, jQuery and validation library license notices
are retained under `wwwroot/lib`.
