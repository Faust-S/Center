"""Engineering-only browser interoperability at 11 canonical origins.
Uses actual Agent Core and unchanged public T3 adapter; synthetic browser pages,
not current websites or the full owner assistant UI. No deployment or live grant.
All connection codes, prompts, responses and weights remain in disposable QA.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError

CANONICAL = json.loads(r'''[{"id":"D01","origin":"https://learn.iwxa.ru"},{"id":"D02","origin":"https://club.iwxa.ru"},{"id":"D03","origin":"https://artbazy.ru"},{"id":"D04","origin":"https://bazmed.ru"},{"id":"D05","origin":"https://cehovod.ru"},{"id":"D06","origin":"https://komplektovod.ru"},{"id":"D07","origin":"https://uslugovod.ru"},{"id":"D08","origin":"https://market-ops.ru"},{"id":"D09","origin":"https://hop.iwxa.ru"},{"id":"D10","origin":"https://artbazi.ru"},{"id":"D11","origin":"https://advice-logistics.ru"}]''')
MODEL = "QWEN3_0_6B_Q8_0"
MODEL_SHA = "9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031"
PROVIDER = "IWXA_BASIC_RUNTIME_V1"


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def marker(name):
    print(name, flush=True)


def verify_domains(agent):
    source = (agent / "desktop/src/domain-integration-control.tsx").read_text(encoding="utf-8")
    match = re.search(r"export const IWXA_DOMAIN_LINKS = (\[[\s\S]*?\]) as const;", source)
    require(match is not None, "canonical_desktop_catalog_missing")
    rows = [{"id": r["id"], "origin": r["url"]} for r in json.loads(match.group(1))]
    require(rows == CANONICAL, "canonical_desktop_catalog_mismatch")


def start_synthetic_https(owner, root, core):
    # Real loopback HTTPS, never a DNS/system hosts-file modification.
    # Chromium maps the eleven exact hostnames to this ephemeral listener.
    # The one pinned disposable certificate is accepted only by that profile.
    tls, spki = owner.make_certificate(root)
    policy = (core / "integration-sources/bli1/policy.mjs").read_bytes()
    page = (b'<!doctype html><html><head><meta charset="utf-8">'
            b'<title>IWXA synthetic transport witness</title></head>'
            b'<body><main>LOCAL QA FIXTURE - NOT A LIVE SITE</main></body></html>')
    hosts = {urlsplit(row["origin"]).hostname for row in CANONICAL}
    visits = []

    class FixtureHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            host = self.headers.get("Host")
            if host not in hosts:
                self.send_error(403)
                return
            if self.path == "/":
                data, content_type = page, "text/html; charset=utf-8"
                visits.append(host)
            elif self.path == "/qa-original-policy.mjs":
                data, content_type = policy, "text/javascript; charset=utf-8"
            elif self.path == "/favicon.ico":
                data, content_type = b"", "image/x-icon"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
    try:
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        thread = owner.start(server)
    except BaseException:
        server.server_close()
        raise
    return server, thread, spki, visits


def run(agent, core):
    require(os.name == "nt", "native_windows_required")
    verify_domains(agent)
    # Reuse original owner's server lifecycle functions from the exact public
    # witness. Do not patch its code or copy a model/authority implementation.
    spec = importlib.util.spec_from_file_location("owner_witness",
        core / "tests/t3-shared-agent-model-native.py")
    owner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(owner)
    sys.path.insert(0, str(agent))
    with tempfile.TemporaryDirectory(prefix="iwxa-eleven-browser-") as directory:
        root = Path(directory).resolve()
        for key, suffix in (("USERPROFILE","home"),("HOME","home"),
                ("APPDATA","roaming"),("LOCALAPPDATA","local"),
                ("TMP","temp"),("TEMP","temp"),("TMPDIR","temp")):
            path = root / suffix
            path.mkdir(exist_ok=True)
            os.environ[key] = str(path)
        os.environ["IWXA_DISPOSABLE_HARNESS_ROOT"] = str(root)
        os.environ["IWXA_STORAGE_AUTHORITY"] = str(root / "unused-storage-authority.json")
        from runtime.daily_driver_engine import DailyDriverEngine
        from runtime.daily_driver_server import Handler, allow_bound_loopback_origin
        config = json.loads((agent / "config/daily-driver.example.json").read_text(encoding="utf-8"))
        config["instance_root"] = str(root / "instance")
        config_file = root / "daily-driver.json"
        config_file.write_text(json.dumps(config), encoding="utf-8")
        engine = DailyDriverEngine(config_file)
        server = None
        thread = None
        calls = []
        http_observations = []
        unexpected_authority = []
        site_server = site_thread = None

        class ObservedHandler(Handler):
            def send_response(self, code, message=None):
                if self.path in ("/api/t3-local-model/status", "/api/t3-local-model/invoke"):
                    http_observations.append((self.headers.get("Origin"), self.command, self.path, code))
                    if any(self.headers.get(h) for h in ("X-IWXA-Session-Token","Cookie","Authorization","X-Telegram-Init-Data")):
                        unexpected_authority.append(True)
                return super().send_response(code, message)


        def observe(current, pin):
            invoke = current.model_invocation.invoke
            def observed(**kwargs):
                require(kwargs["binding_ctx"]["provider"]["provider_id"] == PROVIDER
                        and kwargs["local_model"] == pin, "unexpected_model_route")
                calls.append(1)
                return invoke(**kwargs)
            current.model_invocation.invoke = observed

        try:
            engine.update_ui_preferences(t3_enabled=False)
            plan = engine.iwxa_basic_runtime_plan()
            engine.iwxa_basic_runtime_install(plan["plan_sha256"], confirmed=True, accept_license=True)
            require(engine.iwxa_basic_runtime_status()["verified"], "original_runtime_not_verified")
            offer = engine.iwxa_basic_model_download_plan(MODEL)
            require(offer["sha256"] == MODEL_SHA, "model_pin_mismatch")
            downloaded = engine.iwxa_basic_model_download(MODEL, offer["plan_sha256"],
                confirmed=True, accept_license=True)
            require(downloaded["sha256"] == MODEL_SHA, "original_model_bytes_not_verified")
            engine.iwxa_basic_model_select(downloaded["file_path"], MODEL_SHA,
                offer["license"], offer["source"], confirmed=True, license_acknowledged=True)
            engine.iwxa_basic_model_control(True, confirmed=True)
            engine.configure_provider_limits(PROVIDER, {"reasoning_effort_level":-1})
            engine.switch_provider("model", PROVIDER)
            engine.update_ui_preferences(t3_enabled=True)
            state = engine.iwxa_basic_model_status()
            pin = state["pin"]
            require(state["ready"] and state["active"] and pin["digest"] == MODEL_SHA,
                    "original_model_not_ready")
            weights = Path(downloaded["file_path"])
            weight_stat = (weights.stat().st_size, weights.stat().st_mtime_ns)
            observe(engine, pin)
            marker("ELEVEN_PINNED_REAL_MODEL_READY")
            token = secrets.token_urlsafe(32)
            os.environ["IWXA_WEB_SESSION_TOKEN"] = token

            def start_core(current, port):
                Handler.engine = current
                instance = ThreadingHTTPServer(("127.0.0.1", port), ObservedHandler)
                try:
                    allow_bound_loopback_origin(current, "127.0.0.1", instance.server_port)
                    return instance, owner.start(instance)
                except BaseException:
                    instance.server_close()
                    raise

            server, thread = start_core(engine, 0)
            port = server.server_port
            base = f"http://127.0.0.1:{port}"

            def admin(action, body, credential=True):
                headers = {"Origin":base, "Content-Type":"application/json"}
                if credential:
                    headers["X-IWXA-Session-Token"] = token
                req = Request(base+"/api/t3-local-model/"+action,
                    data=json.dumps(body).encode(), headers=headers)
                try:
                    response = urlopen(req, timeout=60)
                except HTTPError as exc:
                    response = exc
                with response:
                    return response.status, json.load(response)

            def listing():
                status, result = admin("list", {})
                require(status == 200, "permission_readback_failed")
                return {r["origin"] for r in result["sites"]}

            def authorize(origin):
                status, result = admin("authorize", {"origin":origin,"confirmed":True})
                require(status == 200 and result["origin"] == origin
                        and result["permission_persisted"] is True, "permission_save_failed")
                return result["connection_code"]

            def verify_http_phase(phase, observed):
                # A browser denial alone is insufficient: verify the genuine
                # Core received and denied the request, even if a preflight
                # was not visible to Playwright routing.
                require(all(origin in {r["origin"] for r in CANONICAL}
                            and method in ("POST","OPTIONS") for origin,method,_,_ in observed),
                        "unexpected_http_observation")
                posts = Counter((origin,path,code) for origin,method,path,code in observed if method=="POST")
                status_path = "/api/t3-local-model/status"
                invoke_path = "/api/t3-local-model/invoke"
                expected = Counter()
                for row in CANONICAL:
                    origin = row["origin"]
                    domain = row["id"]
                    if phase == "ungranted" or (phase == "changed" and domain == "D04"):
                        denied = [o for o in observed if o[0]==origin]
                        require(bool(denied) and all(o[2]==status_path and o[3]==403 for o in denied),
                                "denial_not_observed_at_core")
                        # OPTIONS denial or POST denial are both valid. It
                        # must not be counted as a successful inference.
                        for o in denied:
                            if o[1]=="POST":
                                expected[(origin,status_path,403)] += 1
                        continue
                    expected[(origin,status_path,200)] += 1
                    if phase == "warm":
                        expected[(origin,status_path,403)] += 10
                        expected[(origin,invoke_path,200)] += 1
                    elif phase == "changed":
                        if domain=="D02":
                            expected[(origin,status_path,403)] += 1
                        if domain in ("D01","D02"):
                            expected[(origin,invoke_path,200)] += 1
                require(posts == expected, "actual_core_http_matrix_mismatch")

            site_server, site_thread, tls_spki, visits = start_synthetic_https(owner, root, core)

            def browser(phase, sites, old_code=None):
                setup = {"phase":phase,"agent":base,"sites":sites,"model":pin["name"],
                         "core":str(core),"profile":str(root/"browser-profile"),
                         "oldCode":old_code,"fixturePort":site_server.server_port,"tlsSpki":tls_spki}
                env = dict(os.environ, IWXA_ELEVEN_WITNESS=json.dumps(setup))
                # The browser process receives only disposable site codes,
                # never the normal Agent session credential.
                env.pop("IWXA_WEB_SESSION_TOKEN", None)
                offset = len(http_observations)
                visit_offset = len(visits)
                subprocess.run(["node", str(Path(__file__).with_name("browser.mjs"))],
                               env=env, check=True, timeout=1800)
                require(Counter(visits[visit_offset:]) == Counter(urlsplit(r["origin"]).hostname for r in CANONICAL),
                        "actual_synthetic_https_visits_missing")
                require(not unexpected_authority, "unexpected_browser_authority")
                verify_http_phase(phase, http_observations[offset:])

            require(listing() == set(), "unexpected_initial_grants")
            require(admin("authorize", {"origin":CANONICAL[0]["origin"],
                                        "confirmed":False})[0] == 403, "confirmation_required")
            require(admin("authorize", {"origin":CANONICAL[0]["origin"],
                                        "confirmed":True}, credential=False)[0] == 403,
                    "session_authority_required")
            # Well-formed but deliberately ungranted tokens. Browser must be denied.
            sites = [{**r,"code":f"iwxa-local-v1:{port}:{secrets.token_urlsafe(32)}"} for r in CANONICAL]
            browser("ungranted", sites)
            require(not calls and not listing(), "ungranted_invocation_or_write")
            marker("ELEVEN_UNGRANTED_BROWSER_DENIAL")
            for site in sites:
                site["code"] = authorize(site["origin"])
            require(len({r["code"] for r in sites}) == 11
                    and listing() == {r["origin"] for r in sites}, "independent_grants_missing")
            persisted = engine.t3_local_model_sharing.path.read_text(encoding="utf-8")
            require(all(r["code"].split(":")[-1] not in persisted for r in sites),
                    "plaintext_grant_persisted")
            browser("warm", sites)
            require(len(calls) == 11, "unexpected_model_call_count")
            marker("ELEVEN_REAL_INFERENCE_CALLS_CONFIRMED")

            owner.stop(server, thread)
            server = thread = None
            engine.iwxa_basic_model_control(False, confirmed=True)
            engine = DailyDriverEngine(config_file)
            # Stop/start control intentionally changes active state; restore
            # the same selected model explicitly, not a new model selection.
            engine.iwxa_basic_model_control(True, confirmed=True)
            require(engine.ui_preferences()["t3_enabled"] is True
                    and engine.iwxa_basic_model_status()["pin"] == pin, "cold_model_pin_changed")
            observe(engine, pin)
            server, thread = start_core(engine, port)
            require(listing() == {r["origin"] for r in sites}, "cold_grant_readback_failed")
            browser("cold", sites)
            require(len(calls) == 11, "cold_status_invoked_model")
            marker("ELEVEN_COLD_GRANTS_CONFIRMED")

            revoked = next(r for r in sites if r["id"] == "D04")
            rotated = next(r for r in sites if r["id"] == "D02")
            require(admin("revoke", {"origin":revoked["origin"]})[0] == 200, "revoke_failed")
            old_code = rotated["code"]
            rotated["code"] = authorize(rotated["origin"])
            require(old_code != rotated["code"] and listing() ==
                    {r["origin"] for r in sites if r["id"] != "D04"}, "rotation_readback_failed")
            browser("changed", sites, old_code)
            require(len(calls) == 13, "unexpected_model_call_count")
            marker("ELEVEN_REVOKE_ROTATE_ISOLATION_CONFIRMED")
            require((weights.stat().st_size, weights.stat().st_mtime_ns) == weight_stat,
                    "weights_changed_or_redownloaded")
            with weights.open("rb") as handle:
                require(hashlib.file_digest(handle,"sha256").hexdigest() == MODEL_SHA,
                        "model_bytes_changed")
            marker("ELEVEN_SAME_MODEL_BYTES_CONFIRMED")
        finally:
            try:
                if server is not None:
                    owner.stop(server, thread)
            finally:
                try:
                    if site_server is not None:
                        owner.stop(site_server, site_thread)
                finally:
                    engine.iwxa_basic_model_control(False, confirmed=True)
                os.environ.pop("IWXA_WEB_SESSION_TOKEN", None)
    marker("ELEVEN_TEMPORARY_WITNESS_CLEANUP")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--agent-root", required=True, type=Path)
    parser.add_argument("--core-root", required=True, type=Path)
    args = parser.parse_args()
    run(args.agent_root.resolve(strict=True), args.core_root.resolve(strict=True))
