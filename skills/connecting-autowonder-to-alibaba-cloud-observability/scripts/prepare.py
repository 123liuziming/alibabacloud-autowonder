"""Read one Alibaba Cloud CLI CMS2 JSON response on stdin. Never print credentials."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def field(obj, key, pattern):
    value = obj.get(key)
    require(isinstance(value, str) and re.fullmatch(pattern, value),
            "Missing or invalid " + key)
    return value


MODULE = "com.apsara.javaagent.instrumentation.autowonder.AutoWonderModule"
SERVICE = "META-INF/services/io.opentelemetry.javaagent.extension.instrumentation.InstrumentationModule"


def contains_module(path, agent=False):
    with zipfile.ZipFile(path) as jar:
        if agent:
            require(b"Premain-Class:" in jar.read("META-INF/MANIFEST.MF"), "Invalid Java agent")
        for prefix in ("", "inst/") if agent else ("",):
            if prefix + SERVICE not in jar.namelist():
                continue
            entries = jar.read(prefix + SERVICE).decode().splitlines()
            if MODULE not in {line.partition("#")[0].strip() for line in entries}:
                continue
            base = prefix + MODULE.replace(".", "/")
            require(any(base + suffix in jar.namelist() for suffix in (".class", ".classdata")),
                    "AutoWonder module declared but implementation missing")
            return True
    return False


def needs_extension(root):
    if not root:
        return None
    agent = root / "agent" / "aliyun-java-agent.jar"
    require(agent.is_file(), "Missing agent/aliyun-java-agent.jar")
    if contains_module(agent, agent=True):
        return False
    extension = root / "autowonder.jar"
    require(extension.is_file() and contains_module(extension),
            "Missing compatible AutoWonder instrumentation. Supply a verified autowonder.jar.")
    return True


def prepare(payload, args):
    require(isinstance(payload, dict) and payload.get("success") is True,
            "CMS request failed. Check the profile, region and permissions.")
    data = payload.get("data")
    require(isinstance(data, dict) and data.get("status") == "Running",
            "Service observability is not Running.")
    region = field(data, "regionId", r"[a-z][a-z0-9-]*")
    workspace = field(data, "workspace", r"[a-zA-Z0-9][a-zA-Z0-9_.-]*")
    require((region, workspace) == (args.region, args.workspace),
            "Response does not match the selected region and workspace.")
    entry = data.get("entryPointInfo")
    require(isinstance(entry, dict), "Missing entryPointInfo")
    project = field(entry, "project", r"[a-z0-9][a-z0-9-]*")
    # A systemd EnvironmentFile value must not introduce a second assignment.
    key = field(entry, "authToken", r"[!-~]+")
    require("'" not in key, "Unexpected credential encoding")
    host = field(entry, args.pilot_network + "Domain", r"[a-z0-9.-]+")
    network_region = region + ("-intranet" if args.pilot_network == "private" else "")
    require(host == f"{project}.{network_region}.log.aliyuncs.com",
            "Unexpected Pilot domain. Verify custom endpoints separately.")
    endpoint = "https://" + host + "/apm/trace/opentelemetry"
    network = "INTRANET" if args.java_network == "private" else "PUBLIC"
    extension = needs_extension(args.artifacts)
    options = [
        "-javaagent:/opt/autowonder-observability/agent/aliyun-java-agent.jar",
        "-Darms.workspace=" + workspace,
        "-Dprofiler.network.strategy=" + network,
        "-Dapsara.apm.collector.secure_transport_enabled=true",
        "-Dapsara.apm.collector.force_use_one_endpoint=true",
    ]
    if extension:
        options.append("-Dotel.javaagent.extensions=/opt/autowonder-observability/autowonder.jar")
    options.append("-Dotel.instrumentation.autowonder.enabled=true")
    control = (
        f"ARMS_LICENSE_KEY='{key}'\nARMS_REGION_ID={region}\n"
        f"ARMS_APP_NAME={args.control_name}\n"
        f'JAVA_TOOL_OPTIONS="{" ".join(options)}"\n'
    )
    pilot = {
        "serviceName": args.pilot_name,
        "collectTrace": True,
        "collectLog": False,
        "cms": {"licenseKey": key, "workspace": workspace, "project": project,
                "endpoint": endpoint},
        "upstreamLink": {"enabled": True},
        "otlpTrace": {"captureMessageContent": False, "debug": False},
        "agents": {"qoder": {"enabled": True, "captureMessageContent": False},
                   "qoder-cli": {"captureMessageContent": False}},
    }
    summary = {"region": region, "workspace": workspace, "project": project,
               "javaNetwork": network, "pilotEndpoint": endpoint,
               "extensionRequired": extension, "credentialPresent": True}
    return summary, {"control.env": control, "pilot.patch.json": json.dumps(pilot, indent=2) + "\n"}


def stage(directory, files):
    # mkdir is exclusive, even for a dangling symlink. Never alter an existing directory.
    directory.mkdir(mode=0o700)
    try:
        for name, content in files.items():
            with (directory / name).open("x", encoding="utf-8") as stream:
                stream.write(content)
    except BaseException:
        shutil.rmtree(directory)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--java-network", choices=["private", "public"], required=True)
    parser.add_argument("--pilot-network", choices=["private", "public"], required=True)
    parser.add_argument("--artifacts", type=Path, help="Verified Java package directory (required to stage)")
    parser.add_argument("--control-name", default="autowonder-control")
    parser.add_argument("--pilot-name", default="autowonder-qoder")
    parser.add_argument("--output-dir", type=Path, help="New private directory, outside Git")
    args = parser.parse_args()
    try:
        require(not args.output_dir or args.artifacts, "Staging requires --artifacts")
        for name in (args.control_name, args.pilot_name):
            require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}", name),
                    "Invalid service name")
        require(args.control_name != args.pilot_name, "Choose distinct service names.")
        summary, files = prepare(json.load(sys.stdin), args)
        if args.output_dir:
            require(os.name == "posix", "Stage only on a host with POSIX permissions.")
            os.umask(0o077)
            stage(args.output_dir, files)
        summary["staged"] = bool(args.output_dir)
        print(json.dumps(summary))
    except (json.JSONDecodeError, UnicodeError):
        sys.exit("Expected one CMS JSON response on stdin.")
    except (zipfile.BadZipFile, KeyError, RuntimeError):
        sys.exit("Invalid Java agent or extension archive.")
    except OSError:
        sys.exit("Cannot create protected files. Supply a new directory in a private location.")
    except ValueError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
