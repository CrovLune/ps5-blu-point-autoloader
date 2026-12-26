#!/usr/bin/env python3
"""Collect a privacy-cleaned diagnostic report for PS5 blu-point autoloader issues.

The report is a Markdown file that can be attached to a GitHub issue. IPv4/IPv6
addresses, MAC addresses and obvious secrets are replaced with stable
placeholders by default; pass --raw only for a private debugging session.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTAINER_DEFAULT = "ps5-autoload"
PORTS = (9020, 9021, 2121, 3232)

_IPV4_RE = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])")
_MAC_RE = re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:])")
_IPV6_TOKEN_RE = re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?![0-9A-Fa-f:])")
_SECRET_RE = re.compile(
    r"(?i)(bearer\s+|(?:api[_-]?key|access[_-]?token|refresh[_-]?token|password|passwd|secret|token)\s*[=:]\s*)(\S+)"
)
_HOME_RE = re.compile(r"(?<![\w.-])(?:/home/|/Users/|/root/)([^/\s\"'`]+)")


def _valid_ipv6(token: str) -> bool:
    try:
        socket.inet_pton(socket.AF_INET6, token)
        return True
    except OSError:
        return False


def anonymize_text(text: str) -> str:
    """Replace IPs, MACs and obvious secrets with stable placeholders."""
    if not text:
        return ""
    text = _SECRET_RE.sub(lambda m: m.group(1) + "<redacted-secret>", text)
    text = _HOME_RE.sub(lambda m: m.group(0).rsplit("/", 1)[0] + "/<user>", text)

    ips = sorted(set(_IPV4_RE.findall(text)))
    ip_map = {ip: f"<IP-{i + 1}>" for i, ip in enumerate(ips)}
    text = _IPV4_RE.sub(lambda m: ip_map.get(m.group(0), m.group(0)), text)

    macs = sorted(set(_MAC_RE.findall(text)))
    mac_map = {mac: f"<MAC-{i + 1}>" for i, mac in enumerate(macs)}
    text = _MAC_RE.sub(lambda m: mac_map.get(m.group(0), m.group(0)), text)

    ipv6s = sorted({tok for tok in _IPV6_TOKEN_RE.findall(text) if _valid_ipv6(tok)})
    ipv6_map = {ip: f"<IPv6-{i + 1}>" for i, ip in enumerate(ipv6s)}

    def repl_ipv6(match: re.Match) -> str:
        tok = match.group(0)
        return ipv6_map.get(tok, tok)

    return _IPV6_TOKEN_RE.sub(repl_ipv6, text)


def load_dotenv(path: Path) -> dict[str, str]:
    """Read simple KEY=VALUE lines from a local .env without executing it."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    try:
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                val = val[1:-1]
            values[key] = val
    except OSError:
        pass
    return values


def run_cmd(args: list[str], timeout: float = 20.0, cwd: Path | None = None,
            combined: bool = False) -> str:
    """Run a command and return captured text; never raises on command failure."""
    try:
        proc = subprocess.run(
            args, cwd=str(cwd) if cwd else None, capture_output=True, text=True,
            timeout=timeout, errors="replace",
        )
        if combined:
            return ((proc.stdout or "") + (proc.stderr or "")).strip()
        out = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        if proc.returncode != 0 and err:
            return (out + ("\n" if out else "") + f"[exit {proc.returncode}] {err}").strip()
        return out
    except FileNotFoundError:
        return f"[not found: {args[0]}]"
    except Exception as exc:  # noqa: BLE001 - diagnostics must never crash
        return f"[error running {' '.join(args)}: {exc}]"


def ping_target(ip: str, timeout: float = 1.0) -> str:
    if not ip:
        return "not configured"
    cmd = ["ping", "-n", "-c", "1"]
    if platform.system() == "Darwin":
        cmd += ["-W", str(int(timeout * 1000))]
    else:
        cmd += ["-W", str(max(1, int(timeout)))]
    cmd.append(ip)
    out = run_cmd(cmd, timeout=timeout + 3, combined=True)
    return "ok" if "ttl=" in out.lower() or "bytes from" in out.lower() else f"failed ({out.splitlines()[0] if out else 'no output'})"


def tcp_check(ip: str, port: int, timeout: float = 1.0) -> str:
    if not ip:
        return "skipped"
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return "open"
    except ConnectionRefusedError:
        return "closed (refused)"
    except socket.timeout:
        return "timeout"
    except OSError as exc:
        return f"error ({exc.__class__.__name__})"


def collect_git() -> list[str]:
    lines = []
    for label, args in [
        ("commit", ["git", "rev-parse", "HEAD"]),
        ("branch", ["git", "rev-parse", "--abbrev-ref", "HEAD"]),
        ("describe", ["git", "describe", "--tags", "--always", "--dirty"]),
    ]:
        out = run_cmd(args, cwd=REPO_ROOT)
        if out and not out.startswith("[not found"):
            lines.append(f"- **{label}:** `{out}`")
    for label, args in [
        ("working tree changes", ["git", "status", "--short"]),
        ("recent commits", ["git", "log", "-5", "--oneline", "--decorate"]),
    ]:
        out = run_cmd(args, cwd=REPO_ROOT)
        if out and not out.startswith("[not found"):
            lines += [f"- **{label}:**", "```text", out, "```"]
    return lines


def collect_docker(container: str, tail: int) -> tuple[list[str], str]:
    lines: list[str] = []
    lines.append(f"- **docker:** `{run_cmd(['docker', '--version'])}`")
    lines.append(f"- **docker compose:** `{run_cmd(['docker', 'compose', 'version'])}`")
    ps = run_cmd(["docker", "ps", "-a", "--filter", f"name=^{container}$",
                  "--format", "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"])
    lines += ["", "### Container list", "```text", ps or "(none)", "```"]

    compose_ps = run_cmd(["docker", "compose", "ps"], cwd=REPO_ROOT)
    if compose_ps and not compose_ps.startswith("[not found"):
        lines += ["", "### docker compose ps", "```text", compose_ps, "```"]

    inspect_raw = run_cmd(["docker", "inspect", container], timeout=15)
    if inspect_raw and not inspect_raw.startswith("[not found"):
        try:
            data = json.loads(inspect_raw)
            d = data[0] if isinstance(data, list) and data else {}
            state = d.get("State", {})
            cfg = d.get("Config", {})
            host = d.get("HostConfig", {})
            mounts = [{k: m.get(k) for k in ("Type", "Destination", "Mode", "RW")}
                      for m in d.get("Mounts", [])]
            safe_env = {}
            for item in cfg.get("Env", []) or []:
                if "=" not in item:
                    continue
                key, val = item.split("=", 1)
                if key in {"IFACE", "TARGET_IP", "FIRMWARE", "PS5_LL", "PS5_MAC",
                           "PAYLOAD", "RETRY_DELAY", "ELFLDR_PORT", "PYTHONUNBUFFERED"}:
                    safe_env[key] = val
            summary = {
                "Id": d.get("Id"),
                "Created": d.get("Created"),
                "RestartCount": d.get("RestartCount"),
                "State": {k: state.get(k) for k in
                          ("Status", "Running", "StartedAt", "FinishedAt",
                           "OOMKilled", "ExitCode", "Error")},
                "Image": cfg.get("Image"),
                "Environment": safe_env,
                "NetworkMode": host.get("NetworkMode"),
                "Privileged": host.get("Privileged"),
                "RestartPolicy": host.get("RestartPolicy"),
                "Mounts": mounts,
            }
            lines += ["", "### Container inspect (selected fields)", "```json",
                      json.dumps(summary, indent=2), "```"]
        except Exception as exc:  # noqa: BLE001
            lines += ["", "### Container inspect", f"(could not parse inspect output: {exc})"]
    else:
        lines += ["", "### Container inspect", "(container not found)"]

    logs = run_cmd(["docker", "logs", "--tail", str(tail), "--timestamps", container],
                   timeout=25, combined=True)
    if not logs:
        logs = "(no container logs available)"
    return lines, logs


def collect_network(iface: str, target_ip: str) -> list[str]:
    lines = []
    lines.append(f"- **target IPv4:** `{target_ip}`")
    lines.append(f"- **interface:** `{iface}`")
    lines.append(f"- **ping:** {ping_target(target_ip)}")
    for port in PORTS:
        lines.append(f"- **tcp {port}:** {tcp_check(target_ip, port)}")
    if shutil.which("ip"):
        addr = run_cmd(["ip", "-br", "addr", "show", "dev", iface])
        if addr:
            lines += ["", f"### Interface `{iface}`", "```text", addr, "```"]
        if target_ip:
            neigh = run_cmd(["ip", "neigh", "show", target_ip])
            if neigh:
                lines += ["", "### Neighbor entry for target", "```text", neigh, "```"]
            neigh6 = run_cmd(["ip", "-6", "neigh", "show", "dev", iface])
            if neigh6:
                lines += ["", f"### IPv6 neighbors on `{iface}`", "```text", neigh6, "```"]
        disable6 = Path(f"/proc/sys/net/ipv6/conf/{iface}/disable_ipv6")
        if disable6.exists():
            try:
                lines.append(f"- **IPv6 disabled on `{iface}`:** {disable6.read_text().strip()}")
            except OSError:
                pass
    elif shutil.which("ifconfig"):
        out = run_cmd(["ifconfig", iface])
        if out:
            lines += ["", f"### Interface `{iface}`", "```text", out, "```"]
    return lines


def build_report(container: str, iface: str, target_ip: str, firmware: str,
                 tail: int, raw: bool) -> str:
    now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    docker_lines, logs = collect_docker(container, tail)
    network_lines = collect_network(iface, target_ip)
    git_lines = collect_git()

    sections = [
        "# PS5 blu-point autoloader diagnostic report",
        "",
        f"- **generated:** {now}",
        f"- **firmware:** `{firmware}`",
        f"- **privacy:** {'RAW (contains real network data)' if raw else 'anonymized (IPs/MACs/secrets replaced)'}",
        f"- **report script:** `scripts/collect_logs.py`",
        "",
        "## Environment",
        f"- **OS:** {platform.system()} {platform.release()} ({platform.machine()})",
        f"- **Python:** {platform.python_version()}",
        *git_lines,
        "",
        "## Docker",
        *docker_lines,
        "",
        "## Network checks",
        *network_lines,
        "",
        "## Docker logs",
        "```text",
        logs,
        "```",
        "",
        "## Notes for maintainers",
        "- Attach this file to the bug/firmware-support issue.",
        "- Include whether this was a cold boot, rest-mode wake, or manual run, and how many boots failed.",
        "- If `--raw` was used for a private report, review it before posting publicly.",
        "",
    ]
    report = "\n".join(sections)
    return report if raw else anonymize_text(report)


def main() -> int:
    env_file = load_dotenv(REPO_ROOT / ".env")
    def default(key: str, fallback: str) -> str:
        return os.environ.get(key, env_file.get(key, fallback))

    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--container", default=CONTAINER_DEFAULT, help="Docker container name")
    ap.add_argument("--iface", default=default("IFACE", "eth0"), help="host interface facing the PS5")
    ap.add_argument("--target-ip", default=default("TARGET_IP", "10.77.0.2"), help="PS5 IPv4 address")
    ap.add_argument("--firmware", default=default("FIRMWARE", "13.00"), help="PS5 firmware version")
    ap.add_argument("--tail", type=int, default=2000, help="number of Docker log lines to include")
    ap.add_argument("--output", default="", help="output Markdown path (default: timestamped file in cwd)")
    ap.add_argument("--raw", action="store_true",
                    help="do not anonymize IPs/MACs/secrets (only for private debugging)")
    args = ap.parse_args()

    report = build_report(args.container, args.iface, args.target_ip, args.firmware,
                          args.tail, args.raw)
    if args.output:
        out_path = Path(args.output)
    else:
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        out_path = Path.cwd() / f"ps5-autoload-report-{stamp}.md"
    if out_path.parent and not out_path.parent.exists():
        out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report, encoding="utf-8")
    print(f"Wrote {out_path} ({len(report)} bytes, "
          f"{'RAW' if args.raw else 'anonymized'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
