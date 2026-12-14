import argparse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import subprocess
from threading import Event, Thread
from time import sleep
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_APP = (
    ROOT / "src" / "ContosoUniversity.WebApplication" / "bin" / "Release"
    / "net10.0" / "publish" / "ContosoUniversity.WebApplication.dll"
)
CLIENT = build_opener(ProxyHandler({}))
STUDENT = {
    "id": 7,
    "firstName": "Fixture",
    "lastName": "Learner",
    "enrollmentDate": "2024-01-02T00:00:00",
    "courses": [],
}


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in {"/health/ready", "/prefix/health/ready"}:
            self.server.readiness_paths.put(self.path)
            mode = self.server.readiness_mode
            if mode == "timeout":
                self.server.release_readiness.wait(timeout=9)
                return
            if mode == "slow_healthy":
                sleep(2.5)
            self.send_response({
                "healthy": 200, "slow_healthy": 200, "unhealthy": 503, "redirect": 302,
                "unauthorized": 401, "no_content": 204,
            }[mode])
            if mode == "redirect":
                self.send_header("Location", "/redirect-target")
            body = b"backend-private-detail" if mode == "unhealthy" else b""
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/redirect-target":
            self.server.redirect_followed.set()
            self.send_response(200)
            self.end_headers()
            return
        if self.path in {"/api/Students?page=1", "/api/Students?page=2"}:
            if self.server.api_unavailable.is_set():
                self.send_error(503, "fixture-private-error-detail")
                return
            data = {
                "count": 2,
                "pages": 2,
                "currentPage": 2 if self.path.endswith("page=2") else 1,
                "students": [STUDENT],
            }
        elif self.path in {"/api/Students/Search?name=Learner", "/api/Students/Search?name=Missing"}:
            data = {
                "count": 0,
                "pages": 0,
                "currentPage": 0,
                "students": [STUDENT] if self.path.endswith("=Learner") else [],
            }
        elif self.path == "/api/Students/7":
            data = STUDENT
        else:
            self.send_error(404)
            return
        body = json.dumps(data).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def app_env(api_address, urlapi=None, environment="Development"):
    env = {
        key: value for key, value in os.environ.items()
        if not key.upper().startswith((
            "ASPNETCORE_", "DOTNET_", "KESTREL__", "KESTREL:", "API__", "API:", "HOSTING__", "HOSTING:",
        ))
        and key.upper() not in {"URLS", "URLAPI", "ALLOWEDHOSTS"}
    }
    env.update(
        ASPNETCORE_ENVIRONMENT=environment,
        ASPNETCORE_URLS="http://127.0.0.1:0",
        Api__Address=api_address,
    )
    if urlapi is not None:
        env["URLAPI"] = urlapi
    return env


@contextmanager
def frontend(command, cwd, env):
    with subprocess.Popen(
        command, cwd=cwd, env=env, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True,
    ) as process:
        output = Queue()

        def capture():
            for line in process.stdout:
                output.put(line)
            output.put(None)

        reader = Thread(target=capture, daemon=True)
        reader.start()
        try:
            for line in iter(lambda: output.get(timeout=20), None):
                listening = re.search(r"Now listening on: (http://127\.0\.0\.1:\d+)", line)
                if listening:
                    yield listening[1]
                    return
            raise AssertionError(f"Frontend exited before binding: {process.wait(timeout=5)}")
        except Empty as error:
            raise AssertionError("Frontend did not report its loopback listener within 20 seconds") from error
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)
            reader.join(timeout=5)


def expect_page(base, path, marker):
    with CLIENT.open(base + path, timeout=5) as response:
        if response.status != 200 or marker not in response.read().decode("utf-8"):
            raise AssertionError(f"Unexpected response for {path}")
    print(f"PASS {path}")


def expect_dependency_failure(base, unavailable):
    unavailable.set()
    try:
        try:
            response = CLIENT.open(base + "/Students", timeout=5)
        except HTTPError as error:
            response = error
        with response:
            page = response.read().decode("utf-8")
            if (
                response.status != 500
                or "An error occurred while processing your request." not in page
                or "<p>No data</p>" in page
                or "fixture-private-error-detail" in page
                or "HttpRequestException" in page
            ):
                raise AssertionError("API outage did not return the frontend's generic error page")
        expect_page(base, "/health", "Healthy")
    finally:
        unavailable.clear()
    expect_page(base, "/Students", "Fixture")
    print("PASS API 503 surfaces as an error and recovers without a frontend restart")


def expect_not_found(base, path):
    try:
        response = CLIENT.open(base + path, timeout=5)
    except HTTPError as error:
        response = error
    with response:
        if response.status != 404:
            raise AssertionError(f"Expected 404 for {path}, got {response.status}")
    print(f"PASS {path} returns 404 without an id")


def expect_read_only(base):
    with CLIENT.open(base + "/Students", timeout=5) as response:
        page = response.read().decode("utf-8")
        if "Read-only access." not in page or re.search(r'href="[^"]*/(?:Create|Edit|Delete)', page):
            raise AssertionError("Hosted student page exposes mutation links")
    for area in ("Students", "Courses", "Departments", "Instructors"):
        suffix = "?id=7" if area in ("Departments", "Instructors") else "/7"
        for action in ("Create", "Edit" + suffix, "Delete" + suffix):
            try:
                response = CLIENT.open(base + f"/{area}/{action}", timeout=5)
            except HTTPError as error:
                response = error
            with response:
                if response.status != 403:
                    raise AssertionError(f"Hosted mutation page {area}/{action} was not forbidden")
    for method in ("POST", "PUT", "DELETE", "PATCH"):
        try:
            response = CLIENT.open(Request(base + "/Students/Create", method=method, data=b""), timeout=5)
        except HTTPError as error:
            response = error
        with response:
            if response.status != 403:
                raise AssertionError(f"Hosted {method} was not forbidden")
    print("PASS hosted UI hides write actions and denies mutation pages/methods")


def expect_readiness(base, status):
    try:
        response = CLIENT.open(base + "/health/ready", timeout=10)
    except HTTPError as error:
        response = error
    with response:
        if (response.status != status or response.headers.get("Cache-Control") != "no-store"
                or b"backend-private-detail" in response.read()):
            raise AssertionError(f"Unexpected readiness response: {response.status}")


def main():
    parser = argparse.ArgumentParser(description="Smoke-test the published frontend against a loopback fixture.")
    parser.add_argument("--dotnet", default="dotnet")
    parser.add_argument("--app", type=Path, default=DEFAULT_APP)
    parser.add_argument(
        "--environment",
        choices=("Development", "Production"),
        default="Development",
        help="Set the ASP.NET Core environment for the frontend process.",
    )
    parser.add_argument("--browser", action="store_true", help="Run the Playwright browser checks instead.")
    args = parser.parse_args()
    app = args.app.resolve(strict=True)
    command = [args.dotnet, str(app)]

    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
        server.api_unavailable = Event()
        server.readiness_paths = Queue()
        server.readiness_mode = "healthy"
        server.release_readiness = Event()
        server.redirect_followed = Event()
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            fixture = f"http://127.0.0.1:{server.server_port}/"
            with frontend(command, app.parent, app_env(fixture, environment=args.environment)) as base:
                if args.browser:
                    cli = ROOT / "node_modules" / "@playwright" / "test" / "cli.js"
                    reporter = "dot,junit" if os.environ.get("PLAYWRIGHT_JUNIT_OUTPUT_FILE") else "dot"
                    subprocess.run(
                        ["node", str(cli), "test", "students.spec.ts", "--workers=1",
                         "--global-timeout=90000", "--reporter", reporter],
                        cwd=ROOT,
                        env=dict(
                            os.environ,
                            CI="true",
                            CONTOSO_TEST_URL=base,
                            CONTOSO_TEST_ENVIRONMENT=args.environment,
                        ),
                        check=True, timeout=120,
                    )
                    return
                expect_page(base, "/health", "Healthy")
                expect_readiness(base, 200)
                server.readiness_mode = "slow_healthy"
                expect_readiness(base, 200)
                server.readiness_mode = "unhealthy"
                expect_readiness(base, 503)
                expect_page(base, "/health", "Healthy")
                for mode in ("unauthorized", "no_content"):
                    server.readiness_mode = mode
                    expect_readiness(base, 503)
                server.readiness_mode = "redirect"
                expect_readiness(base, 503)
                if server.redirect_followed.is_set():
                    raise AssertionError("Readiness followed an API redirect")
                server.readiness_mode = "timeout"
                expect_readiness(base, 503)
                server.release_readiness.set()
                server.readiness_mode = "healthy"
                expect_readiness(base, 200)
                print("PASS readiness reports API status, rejects redirects, times out and recovers")
                expect_page(base, "/", 'src="/images/campus.svg"')
                expect_page(base, "/images/campus.svg", "<svg")
                expect_page(base, "/images/university-icon.svg", "<svg")
                expect_page(base, "/Students", "Fixture")
                expect_page(base, "/Students?PageNumber=2", "Page 2 of 2")
                expect_page(base, "/Students?SearchString=Learner", "Fixture")
                expect_page(base, "/Students?SearchString=Missing", "No data")
                expect_page(base, "/Students/Details/7", "Learner")
                if args.environment != "Development":
                    expect_read_only(base)
                else:
                    expect_page(base, "/Students/Create", "Create")
                expect_not_found(base, "/Students/Details")
                expect_dependency_failure(base, server.api_unavailable)
            with frontend(
                command,
                app.parent,
                app_env("not-an-address", fixture, environment=args.environment),
            ) as base:
                expect_page(base, "/Students", "Fixture")
                print("PASS URLAPI overrides Api__Address")
            while not server.readiness_paths.empty():
                server.readiness_paths.get_nowait()
            with frontend(
                command,
                app.parent,
                app_env(fixture + "prefix/", environment=args.environment),
            ) as base:
                expect_readiness(base, 200)
                if server.readiness_paths.get(timeout=2) != "/prefix/health/ready":
                    raise AssertionError("Readiness did not preserve the API path prefix")
                print("PASS readiness preserves the API path prefix")
        finally:
            server.shutdown()
            thread.join()

    with frontend(command, app.parent, app_env(fixture, environment=args.environment)) as base:
        expect_readiness(base, 503)
        expect_page(base, "/health", "Healthy")
        print("PASS readiness fails closed when the backend refuses connections")

    for api_address, urlapi, key in (
        ("relative/path", None, "Api:Address (Api__Address)"),
        ("http://example.invalid/", None, "Api:Address (Api__Address)"),
        ("http://127.0.0.1:5081/", "http://127.0.0.1:5081/?unexpected=1", "URLAPI"),
    ):
        result = subprocess.run(
            command,
            cwd=app.parent,
            env=app_env(api_address, urlapi, environment=args.environment),
            timeout=20,
            capture_output=True, text=True,
        )
        if result.returncode == 0 or f"{key} must be an absolute HTTPS URL" not in result.stderr:
            raise AssertionError(f"Expected startup validation to reject {key}; exit code {result.returncode}")
        if (urlapi or api_address) in result.stderr:
            raise AssertionError("Startup validation echoed the configured value")
        print(f"PASS startup rejects invalid {key}")

    for changes in (
        {"Api__BaseUrl": "https://backend.invalid/", "Api__Scope": "api://university/.default",
         "Hosting__Mode": "AzureDev", "ASPNETCORE_ENVIRONMENT": "Development"},
        {"Api__BaseUrl": fixture, "Api__Scope": "api://university/.default", "Hosting__Mode": "AzureDev"},
        {"Api__BaseUrl": "https://backend.invalid/", "Api__Scope": "https://management.azure.com/.default",
         "Hosting__Mode": "AzureDev"},
        {"Api__BaseUrl": "https://backend.invalid/"},
        {"Hosting__Mode": "Typo"},
    ):
        env = app_env(fixture, environment="AzureDev")
        env.update(changes)
        result = subprocess.run(command, cwd=app.parent, env=env, timeout=20, capture_output=True, text=True)
        if result.returncode == 0 or "InvalidOperationException" not in result.stderr:
            raise AssertionError("Unsafe hosting configuration was not rejected at startup")
    print("PASS AzureDev rejects insecure configuration and remote anonymous access")

    env = app_env(fixture, environment="AzureDev")
    env.update(Hosting__Mode="AzureDev", Api__BaseUrl="https://backend.invalid/",
               Api__Scope="api://university/.default")
    with frontend(command, app.parent, env) as base:
        expect_page(base, "/health", "Healthy")
        try:
            response = CLIENT.open(base + "/Students/Create", timeout=5)
        except HTTPError as error:
            response = error
        with response:
            if response.status != 403:
                raise AssertionError("AzureDev exposed a mutation page")
    print("PASS explicit AzureDev configuration starts and denies mutation before credential acquisition")


if __name__ == "__main__":
    main()
