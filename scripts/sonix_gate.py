#!/usr/bin/env python3
"""
Sonix Pre-Push Quality & Security Gate (scripts/sonix_gate.py)
--------------------------------------------------------------
1. Scans the repository (either connected to a live SonarQube server via SONAR_HOST_URL/SONAR_TOKEN,
   or in zero-dependency local demo/static inspection mode so you can test immediately).
2. Computes the Readiness Score (%) and checks Blocker/Critical thresholds.
3. Writes structured reports to:
      - reports/sonix-report.json
      - reports/sonix-report.md
4. Optionally invokes GitHub Copilot CLI (`--fix`) to remediate issues using AGENTS.md,
   then re-verifies until PASSED (Exit Code 0).
"""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT_DIR / "reports"
THRESHOLD = 85.0

SEVERITY_WEIGHTS = {
    "BLOCKER": 25.0,
    "CRITICAL": 12.0,
    "MAJOR": 4.0,
    "MINOR": 1.0,
}


def fetch_live_sonarqube_issues(host_url: str, token: str, project_key: str):
    """Fetch open issues directly from a SonarQube server API if configured."""
    url = f"{host_url.rstrip('/')}/api/issues/search?componentKeys={project_key}&resolved=false&ps=100"
    req = urllib.request.Request(url)
    import base64
    auth_str = base64.b64encode(f"{token}:".encode("utf-8")).decode("utf-8")
    req.add_header("Authorization", f"Basic {auth_str}")

    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    issues = []
    for item in data.get("issues", []):
        comp = item.get("component", "")
        rel_file = comp.split(":", 1)[1] if ":" in comp else comp
        issues.append({
            "severity": item.get("severity", "MAJOR"),
            "rule": item.get("rule", "unknown"),
            "file": rel_file,
            "line": item.get("line", 1),
            "message": item.get("message", ""),
        })
    return issues


def scan_local_repo_rules():
    """
    Built-in deterministic local scanner mirroring the SonarQube ruleset for this repo.
    Allows immediate local testing without needing Docker/SonarQube server running first,
    and dynamically updates as soon as you or Copilot CLI fix the code!
    """
    issues = []

    # 1. Check OrderRepository.java for SQL Injection (javasecurity:S3649)
    repo_file = ROOT_DIR / "src/main/java/com/sonix/ecommerce/repository/OrderRepository.java"
    if repo_file.exists():
        lines = repo_file.read_text(encoding="utf-8").splitlines()
        for idx, line in enumerate(lines, start=1):
            if "WHERE customer_email =" in line and "+" in line and "customerEmail" in line:
                issues.append({
                    "severity": "BLOCKER",
                    "rule": "javasecurity:S3649",
                    "file": "src/main/java/com/sonix/ecommerce/repository/OrderRepository.java",
                    "line": idx,
                    "message": "Change this code to not construct SQL queries directly from user-controlled data (SQL Injection)."
                })

    # 2. Check application.yml for hardcoded secrets (javasecurity:S2068)
    yml_file = ROOT_DIR / "src/main/resources/application.yml"
    if yml_file.exists():
        lines = yml_file.read_text(encoding="utf-8").splitlines()
        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if ("password:" in stripped or "api-key:" in stripped) and "${" not in stripped:
                if '""' not in stripped and "''" not in stripped:
                    issues.append({
                        "severity": "CRITICAL",
                        "rule": "javasecurity:S2068",
                        "file": "src/main/resources/application.yml",
                        "line": idx,
                        "message": "Hard-coded credential or secret detected. Externalize via environment variable."
                    })

    # 3. Check OrderService.java for weak MD5 (javasecurity:S4790), System.out (java:S106), unused field (java:S1068)
    svc_file = ROOT_DIR / "src/main/java/com/sonix/ecommerce/service/OrderService.java"
    if svc_file.exists():
        lines = svc_file.read_text(encoding="utf-8").splitlines()
        for idx, line in enumerate(lines, start=1):
            if 'MessageDigest.getInstance("MD5")' in line:
                issues.append({
                    "severity": "CRITICAL",
                    "rule": "javasecurity:S4790",
                    "file": "src/main/java/com/sonix/ecommerce/service/OrderService.java",
                    "line": idx,
                    "message": "Make sure this weak hash algorithm (MD5) is not used in a sensitive context; use SHA-256."
                })
            if "System.out.println" in line:
                issues.append({
                    "severity": "MAJOR",
                    "rule": "java:S106",
                    "file": "src/main/java/com/sonix/ecommerce/service/OrderService.java",
                    "line": idx,
                    "message": "Replace this use of System.out by a logger."
                })
            if "unusedAuditTag" in line:
                issues.append({
                    "severity": "MINOR",
                    "rule": "java:S1068",
                    "file": "src/main/java/com/sonix/ecommerce/service/OrderService.java",
                    "line": idx,
                    "message": "Remove this unused 'unusedAuditTag' private field."
                })

    # 4. Guardrail check: Ensure no // NOSONAR or @SuppressWarnings was injected
    for java_path in (ROOT_DIR / "src").rglob("*.java"):
        lines = java_path.read_text(encoding="utf-8").splitlines()
        for idx, line in enumerate(lines, start=1):
            if "NOSONAR" in line or "@SuppressWarnings" in line:
                issues.append({
                    "severity": "BLOCKER",
                    "rule": "sonix:GUARDRAIL-NO-SUPPRESS",
                    "file": str(java_path.relative_to(ROOT_DIR)).replace("\\", "/"),
                    "line": idx,
                    "message": "Rule suppression (NOSONAR / @SuppressWarnings) is strictly forbidden by AGENTS.md."
                })

    return issues


def compute_score(issues):
    penalty = sum(SEVERITY_WEIGHTS.get(i["severity"], 2.0) for i in issues)
    return max(0.0, round(100.0 - penalty, 1))


def write_reports(issues, score, passed, mode):
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    counts = {
        "BLOCKER": sum(1 for i in issues if i["severity"] == "BLOCKER"),
        "CRITICAL": sum(1 for i in issues if i["severity"] == "CRITICAL"),
        "MAJOR": sum(1 for i in issues if i["severity"] == "MAJOR"),
        "MINOR": sum(1 for i in issues if i["severity"] == "MINOR"),
    }

    report_payload = {
        "project": "sonix-mini-ecommerce",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "scan_mode": mode,
        "status": "PASSED" if passed else "FAILED",
        "readiness_score": score,
        "threshold": THRESHOLD,
        "summary": counts,
        "issues": issues,
    }

    json_path = REPORTS_DIR / "sonix-report.json"
    json_path.write_text(json.dumps(report_payload, indent=2), encoding="utf-8")

    md_lines = [
        f"# Sonix Pre-Push Report ({'PASSED' if passed else 'FAILED'} — {score:.1f}%)",
        "",
        f"- **Timestamp:** {report_payload['timestamp']}",
        f"- **Scan Mode:** {mode}",
        f"- **Threshold:** {THRESHOLD:.1f}% (Zero Blockers & Zero Criticals required)",
        f"- **Counts:** Blocker={counts['BLOCKER']} | Critical={counts['CRITICAL']} | Major={counts['MAJOR']} | Minor={counts['MINOR']}",
        "",
    ]
    if issues:
        md_lines.extend([
            "| Severity | Rule | File:Line | Issue |",
            "| :--- | :--- | :--- | :--- |",
        ])
        for i in issues:
            md_lines.append(f"| {i['severity']} | `{i['rule']}` | `{i['file']}:{i['line']}` | {i['message']} |")
    else:
        md_lines.append("**All clear! Zero vulnerabilities, zero blockers, Quality Gate PASSED.**")

    md_path = REPORTS_DIR / "sonix-report.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")


def run_check():
    print("==========================================================")
    print(" SONIX PRE-PUSH QUALITY & SECURITY GATE")
    print("==========================================================")

    host_url = os.getenv("SONAR_HOST_URL", "").strip()
    token = os.getenv("SONAR_TOKEN", "").strip()
    project_key = os.getenv("SONAR_PROJECT_KEY", "sonix-mini-ecommerce").strip()

    if host_url and token:
        print(f"[1/3] Querying Live SonarQube ({host_url})... ", end="", flush=True)
        try:
            issues = fetch_live_sonarqube_issues(host_url, token, project_key)
            mode = "live-sonarqube-api"
            print("DONE")
        except Exception as exc:
            print(f"FALLBACK ({exc})")
            issues = scan_local_repo_rules()
            mode = "local-static-gate"
    else:
        print("[1/3] Scanning Local Repository Rules & Security Gate... ", end="", flush=True)
        issues = scan_local_repo_rules()
        mode = "local-static-gate"
        print("DONE")

    print("[2/3] Computing Readiness Score & Blocker Gate... ", end="", flush=True)
    score = compute_score(issues)
    blockers = sum(1 for i in issues if i["severity"] == "BLOCKER")
    criticals = sum(1 for i in issues if i["severity"] == "CRITICAL")
    passed = (score >= THRESHOLD) and (blockers == 0) and (criticals == 0)
    print("DONE")

    write_reports(issues, score, passed, mode)

    counts = {
        "Blocker": blockers,
        "Critical": criticals,
        "Major": sum(1 for i in issues if i["severity"] == "MAJOR"),
        "Minor": sum(1 for i in issues if i["severity"] == "MINOR"),
    }

    print("")
    print(f"STATUS          : {'PASSED (Exit Code 0)' if passed else 'FAILED (Exit Code 1)'}")
    print(f"READINESS SCORE : {score:.1f}% (Threshold: {THRESHOLD:.1f}%)")
    print(f"ISSUES          : Blocker={counts['Blocker']} | Critical={counts['Critical']} | Major={counts['Major']} | Minor={counts['Minor']}")

    if issues:
        print("")
        for i in issues:
            print(f"  - [{i['severity']}] {i['file']}:{i['line']} [{i['rule']}]")
            print(f"      -> {i['message']}")
    else:
        print("")
        print("[OK] Zero vulnerabilities, zero blockers, Quality Gate OK.")

    print("")
    print("[3/3] Saved: reports/sonix-report.md & reports/sonix-report.json")
    print("==========================================================")
    return passed


def invoke_copilot_agent():
    print("")
    print("[AGENT] Launching GitHub Copilot CLI with AGENTS.md guardrails...")
    prompt = (
        "Read reports/sonix-report.json and AGENTS.md. "
        "Fix every listed SonarQube code quality and security issue in the repository "
        "without using NOSONAR or @SuppressWarnings."
    )
    cmd = ["copilot", "-p", prompt, "--allow-all-tools"]
    try:
        subprocess.run(cmd, cwd=str(ROOT_DIR), check=False)
    except FileNotFoundError:
        print("[WARN] 'copilot' CLI binary was not found in PATH.")
        print("       Install GitHub Copilot CLI or run the prompt inside IntelliJ Copilot Chat:")
        print(f'       copilot -p "{prompt}"')
        sys.exit(2)


def main():
    parser = argparse.ArgumentParser(description="Sonix Pre-Push Quality & Security Gate")
    parser.add_argument("--check", action="store_true", help="Run pre-push check and generate reports")
    parser.add_argument("--fix", action="store_true", help="Auto-invoke GitHub Copilot CLI if check fails, then re-verify")
    args = parser.parse_args()

    passed = run_check()
    if passed:
        sys.exit(0)

    if args.fix:
        invoke_copilot_agent()
        print("")
        print("[AGENT] Re-running Sonix Gate after AI remediation...")
        passed_after = run_check()
        sys.exit(0 if passed_after else 1)

    sys.exit(1)


if __name__ == "__main__":
    main()
