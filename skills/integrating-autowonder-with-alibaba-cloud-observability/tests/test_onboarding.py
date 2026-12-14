"""Offline fixtures. No cloud account, service restart or user configuration."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
PROVIDER = "com.apsara.javaagent.instrumentation.autowonder.AutoWonderModule"
SPI = "META-INF/services/io.opentelemetry.javaagent.extension.instrumentation.InstrumentationModule"


def package(path, prefix="", register=False):
    with zipfile.ZipFile(path, "w") as jar:
        jar.writestr("META-INF/MANIFEST.MF", "Premain-Class: example.Agent\n")
        if register:
            jar.writestr(prefix + SPI, PROVIDER + "\n")
            jar.writestr(prefix + PROVIDER.replace(".", "/") +
                         (".classdata" if prefix else ".class"), b"fixture")


@unittest.skipUnless(os.name == "posix", "POSIX staging")
class Onboarding(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        (self.base / "agent").mkdir()
        self.agent = self.base / "agent" / "aliyun-java-agent.jar"
        self.out = self.base / "private"
        self.data = {
            "workspace": "demo", "regionId": "cn-test", "status": "Running",
            "entryPointInfo": {
                "project": "trace-demo", "authToken": "fixture@never-print",
                "publicDomain": "trace-demo.cn-test.log.aliyuncs.com",
                "privateDomain": "trace-demo.cn-test-intranet.log.aliyuncs.com",
            },
        }
        self.network = ["--java-network", "private", "--pilot-network", "public"]

    def render(self, *args, ok=True):
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "prepare.py"), "--region", "cn-test",
             "--workspace", "demo", *self.network, *args],
            input=json.dumps({"success": True, "data": self.data}), text=True,
            capture_output=True, timeout=10)
        self.assertNotIn("never-print", result.stdout + result.stderr)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return json.loads(result.stdout) if ok else None

    def stage(self, ok=True):
        return self.render("--artifacts", str(self.base), "--output-dir", str(self.out), ok=ok)

    def test_discovery_does_not_stage(self):
        result = self.render()
        self.assertFalse(result["staged"])
        self.assertFalse(self.out.exists())
        self.assertEqual(result["javaNetwork"], "INTRANET")
        self.assertEqual(result["pilotEndpoint"],
                         "https://trace-demo.cn-test.log.aliyuncs.com/apm/trace/opentelemetry")

    def test_agent_with_registered_module_never_loads_it_twice(self):
        package(self.agent, "inst/", True)
        package(self.base / "autowonder.jar", register=True)
        self.assertFalse(self.stage()["extensionRequired"])
        java = (self.out / "control.env").read_text()
        self.assertIn("autowonder.enabled=true", java)
        self.assertNotIn("javaagent.extensions", java)
        self.assertNotIn("never-print", java.split("JAVA_TOOL_OPTIONS=")[1])
        pilot = json.loads((self.out / "pilot.patch.json").read_text())
        self.assertTrue(pilot["upstreamLink"]["enabled"])
        self.assertTrue(pilot["collectTrace"])
        self.assertFalse(pilot["otlpTrace"]["captureMessageContent"])
        self.assertEqual(pilot["cms"]["licenseKey"], self.data["entryPointInfo"]["authToken"])
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o700)
        for path in self.out.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.stage(ok=False)
        self.assertEqual((self.out / "control.env").read_text(), java)

    def test_missing_module_blocks_both_files_then_extension_enables_both(self):
        package(self.agent)
        self.stage(ok=False)
        self.assertFalse(self.out.exists())
        package(self.base / "autowonder.jar", register=True)
        self.network[-1] = "private"
        plan = self.stage()
        self.assertTrue(plan["extensionRequired"])
        self.assertIn("cn-test-intranet", plan["pilotEndpoint"])
        self.assertIn("javaagent.extensions=", (self.out / "control.env").read_text())
        self.assertTrue((self.out / "pilot.patch.json").exists())

    def test_wrong_destination_incomplete_service_or_unsafe_input(self):
        package(self.agent, "inst/", True)
        for key, value in [("regionId", "cn-other"), ("workspace", "other"),
                           ("status", "Creating"), ("publicDomain", "other.invalid"),
                           ("authToken", "never-print\nOTHER=1"), ("authToken", "")]:
            obj = self.data if key in self.data else self.data["entryPointInfo"]
            previous, obj[key] = obj[key], value
            with self.subTest(key=key):
                self.stage(ok=False)
                self.assertFalse(self.out.exists())
            obj[key] = previous

    def test_documented_cli_commands(self):
        # Exercise the exact Bash examples with a synthetic deployment and CLI.
        guide = (ROOT / "references/endpoints.md").read_text()
        setup, listing, preview, stage = re.findall(r"```bash\n(.*?)\n```", guide, re.S)
        manifest = self.base / "manifest.json"
        cfg = {"accountUid": "123", "cloudProfile": "auto-wonder", "region": "cn-test"}
        package(self.agent, "inst/", True)
        cli = self.base / "aliyun"
        cli.write_text("""#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
assert args[:2] == ['--profile', 'auto-wonder']
assert args[args.index('--region') + 1] == 'cn-test'
assert 'ALIBABA_CLOUD_ACCESS_KEY_ID' not in os.environ
if args[2:4] == ['sts', 'GetCallerIdentity']:
    print(json.dumps({'AccountId': '123'}))
elif args[2:5] == ['cms2', 'workspace', 'list']:
    item = {'regionId':'cn-test', 'workspaceName':'demo'}
    print(json.dumps({'success':True,'data':{'nextToken':'next','workspaces':[item]}}))
else:
    assert args[2:6] == ['cms2', 'apm', 'configuration', 'get']
    assert args[args.index('--workspace') + 1] == 'demo'
    print(os.environ['TEST_RESPONSE'])
""")
        cli.chmod(0o700)
        env = dict(HOME=str(self.base), PATH=str(self.base) + os.pathsep + os.environ["PATH"],
                   MANIFEST=str(manifest), WORKSPACE="demo", ARTIFACTS=str(self.base),
                   TMPDIR=str(self.base), ALIBABA_CLOUD_ACCESS_KEY_ID="ambient",
                   TEST_RESPONSE=json.dumps({"success": True, "data": self.data}))

        def run_examples():
            result = subprocess.run(["bash", "-c", "\n".join([setup, listing, preview, stage])],
                                    cwd=ROOT, env=env, text=True, capture_output=True, timeout=10)
            self.assertNotIn("never-print", result.stdout + result.stderr)
            return result

        manifest.write_text(json.dumps(dict(cfg, accountUid="456")))
        failed = run_examples()
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("account mismatch", failed.stderr)
        self.assertFalse(failed.stdout)
        manifest.write_text(json.dumps(cfg))
        result = run_examples()
        self.assertEqual(result.returncode, 0, result.stderr)
        page, preview_json, staged_json = result.stdout.strip().rsplit("\n", 2)
        self.assertEqual(json.loads(page), {
            "workspaces": [{"workspaceName": "demo", "regionId": "cn-test"}], "nextToken": "next"})
        self.assertFalse(json.loads(preview_json)["staged"])
        self.assertTrue(json.loads(staged_json)["staged"])


if __name__ == "__main__":
    unittest.main()
