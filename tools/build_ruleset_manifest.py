#!/usr/bin/env python3
"""Build and freeze the static-analysis ruleset manifest and vendor Semgrep rules.

This script creates:
1. src/auditor/static_analysis/rules/semgrep/python_security.yaml
   Vendor-pinned, offline copy of the 198 curated Python security rules from Semgrep Registry.
2. src/auditor/static_analysis/ruleset_manifest.json
   Authoritative manifest defining pinned tool versions (Ruff 0.16.10, Semgrep CE 1.180.0),
   tool CLI flags, licenses, deterministic rule-to-(category, primary_cwe, alternative_cwes)
   mappings, and explicit unmapped prediction handling.
"""

import json
import re
import shutil
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = REPO_ROOT / "src" / "auditor" / "static_analysis"
RULES_DIR = STATIC_DIR / "rules" / "semgrep"
MANIFEST_PATH = STATIC_DIR / "ruleset_manifest.json"

RULES_DIR.mkdir(parents=True, exist_ok=True)

# Copy scratch rules.yaml if present, or fetch
src_rules = REPO_ROOT / "scratch" / "test_semgrep_pack" / "rules.yaml"
dst_rules = RULES_DIR / "python_security.yaml"

if src_rules.exists():
    shutil.copy2(src_rules, dst_rules)
    print(f"Copied vendor rules to {dst_rules}")
else:
    raise FileNotFoundError(f"Missing {src_rules}")

with open(dst_rules, encoding="utf-8") as f:
    semgrep_data = yaml.safe_load(f)

semgrep_rules = semgrep_data.get("rules", [])
print(f"Loaded {len(semgrep_rules)} Semgrep rules.")

# Authoritative Ruff rule mapping
RUFF_BANDIT_AND_BUGBEAR_MAPPINGS = [
    # Category 1: Boundary / Conditional / Logic
    ("S101", 1, "CWE-670", ["CWE-703"], "Use of assert detected"),
    ("S110", 1, "CWE-703", ["CWE-670"], "try-except-pass detected"),
    ("S112", 1, "CWE-703", ["CWE-670"], "try-except-continue detected"),
    ("B006", 1, "CWE-670", ["CWE-193"], "Mutable default argument in function definition"),
    ("B011", 1, "CWE-670", ["CWE-703"], "assert False used instead of raising exception"),
    ("B012", 1, "CWE-670", [], "return, break, or continue inside finally block"),
    ("B015", 1, "CWE-670", ["CWE-480"], "Pointless comparison without assignment or condition"),
    ("B017", 1, "CWE-670", ["CWE-703"], "assert raises Exception is too broad"),
    ("B018", 1, "CWE-670", [], "Useless expression that has no effect"),
    ("B020", 1, "CWE-670", [], "Loop variable overwrites existing outer variable"),
    ("B023", 1, "CWE-670", [], "Function definition uses loop variable (late binding bug)"),
    ("B033", 1, "CWE-670", [], "Duplicate items in set literal"),
    ("B034", 1, "CWE-670", [], "re.split called with flags as maxsplit"),
    ("F601", 1, "CWE-670", [], "Dictionary key repeated with different values"),
    ("F602", 1, "CWE-670", [], "Dictionary key repeated with variable name"),
    ("F631", 1, "CWE-670", [], "Asserting a non-empty tuple always evaluates to True"),
    ("F632", 1, "CWE-670", ["CWE-480"], "Use of is or is not with a literal comparison"),
    ("F634", 1, "CWE-670", [], "If test is a non-empty tuple always evaluates to True"),
    # Category 2: Input Validation / Sanitization
    ("S102", 2, "CWE-94", ["CWE-95"], "Use of exec detected"),
    ("S113", 2, "CWE-400", ["CWE-20"], "HTTP request call without timeout"),
    ("S301", 2, "CWE-502", ["CWE-20"], "Insecure deserialization via pickle"),
    ("S302", 2, "CWE-502", ["CWE-20"], "Insecure deserialization via marshal"),
    ("S307", 2, "CWE-95", ["CWE-94"], "Use of possibly insecure eval"),
    ("S308", 2, "CWE-79", ["CWE-116"], "Use of mark_safe may expose XSS"),
    ("S310", 2, "CWE-20", ["CWE-918"], "Audit URL open for unexpected schemes"),
    ("S313", 2, "CWE-611", ["CWE-20"], "Insecure XML parsing via xml.etree.cElementTree"),
    ("S314", 2, "CWE-611", ["CWE-20"], "Insecure XML parsing via xml.etree.ElementTree"),
    ("S315", 2, "CWE-611", ["CWE-20"], "Insecure XML parsing via xml.sax.expatreader"),
    ("S316", 2, "CWE-611", ["CWE-20"], "Insecure XML parsing via xml.dom.expatbuilder"),
    ("S317", 2, "CWE-611", ["CWE-20"], "Insecure XML parsing via xml.sax"),
    ("S318", 2, "CWE-611", ["CWE-20"], "Insecure XML parsing via xml.dom.minidom"),
    ("S319", 2, "CWE-611", ["CWE-20"], "Insecure XML parsing via xml.dom.pulldom"),
    ("S320", 2, "CWE-611", ["CWE-20"], "Insecure XML parsing via lxml"),
    ("S401", 2, "CWE-20", [], "Suspicious import of telnetlib"),
    ("S402", 2, "CWE-20", [], "Suspicious import of ftplib"),
    ("S403", 2, "CWE-502", ["CWE-20"], "Suspicious import of pickle or serialization modules"),
    ("S404", 2, "CWE-78", ["CWE-20"], "Suspicious import of subprocess"),
    ("S405", 2, "CWE-611", ["CWE-20"], "Suspicious import of xml.etree"),
    ("S406", 2, "CWE-611", ["CWE-20"], "Suspicious import of xml.sax"),
    ("S407", 2, "CWE-611", ["CWE-20"], "Suspicious import of xml.dom.expatbuilder"),
    ("S408", 2, "CWE-611", ["CWE-20"], "Suspicious import of xml.dom.minidom"),
    ("S409", 2, "CWE-611", ["CWE-20"], "Suspicious import of xml.dom.pulldom"),
    ("S410", 2, "CWE-611", ["CWE-20"], "Suspicious import of lxml"),
    ("S411", 2, "CWE-611", ["CWE-20"], "Suspicious import of xmlrpc"),
    ("S412", 2, "CWE-20", [], "Suspicious httpoxy environment vulnerability"),
    ("S413", 2, "CWE-327", [], "Suspicious pycrypto import"),
    ("S415", 2, "CWE-20", [], "Suspicious pyghmi import"),
    ("S506", 2, "CWE-502", ["CWE-20"], "Unsafe YAML load allows arbitrary object instantiation"),
    ("S601", 2, "CWE-78", ["CWE-20"], "Paramiko exec_command shell injection"),
    ("S602", 2, "CWE-78", ["CWE-20"], "subprocess with shell=True"),
    ("S603", 2, "CWE-78", ["CWE-20"], "subprocess call with untrusted input"),
    ("S604", 2, "CWE-78", ["CWE-20"], "Function call with shell=True"),
    ("S605", 2, "CWE-78", ["CWE-20"], "Starting process with a shell"),
    ("S606", 2, "CWE-78", ["CWE-20"], "Starting process without a shell"),
    ("S609", 2, "CWE-78", ["CWE-20"], "Unix command wildcard injection"),
    ("S612", 2, "CWE-20", [], "Logging config listen without security"),
    ("S701", 2, "CWE-79", ["CWE-116"], "Jinja2 template with autoescape=False"),
    ("S702", 2, "CWE-79", ["CWE-116"], "Mako templates open to XSS"),
    ("S704", 2, "CWE-79", ["CWE-116"], "Unsafe HTML markup usage"),
    # Category 3: SQL / ORM Injection
    ("S608", 3, "CWE-89", ["CWE-943"], "Possible SQL injection through string-based query construction"),
    ("S610", 3, "CWE-89", ["CWE-943"], "Django extra() query SQL injection"),
    ("S611", 3, "CWE-89", ["CWE-943"], "Django RawSQL() query SQL injection"),
    # Category 4: Path Traversal / Unsafe File Operations
    ("S103", 4, "CWE-732", ["CWE-73"], "os.chmod setting overly permissive mask on file"),
    ("S108", 4, "CWE-377", ["CWE-73"], "Insecure usage of temporary file or directory"),
    ("S202", 4, "CWE-22", ["CWE-73"], "Tarfile unsafe member extraction (Zip Slip / Path Traversal)"),
    ("S306", 4, "CWE-377", ["CWE-73"], "Use of insecure and deprecated mktemp function"),
    ("S607", 4, "CWE-426", ["CWE-73"], "Starting process with partial executable path"),
    # Category 5: Authentication
    ("S104", 5, "CWE-200", ["CWE-287"], "Possible binding to all network interfaces (0.0.0.0)"),
    ("S105", 5, "CWE-798", ["CWE-259"], "Possible hardcoded password string"),
    ("S106", 5, "CWE-798", ["CWE-259"], "Possible hardcoded password in function argument"),
    ("S107", 5, "CWE-798", ["CWE-259"], "Possible hardcoded password in function default argument"),
    ("S201", 5, "CWE-489", ["CWE-200"], "Flask debug=True mode detected"),
    ("S303", 5, "CWE-327", ["CWE-328"], "Use of insecure hash algorithm (MD5/SHA1)"),
    ("S304", 5, "CWE-327", [], "Use of insecure cipher algorithm (DES/RC4)"),
    ("S305", 5, "CWE-327", [], "Use of insecure cipher mode (ECB)"),
    ("S311", 5, "CWE-330", [], "Pseudo-random generator not suitable for cryptographic use"),
    ("S312", 5, "CWE-319", [], "Telnet usage is insecure"),
    ("S321", 5, "CWE-319", [], "FTP usage is insecure"),
    ("S323", 5, "CWE-295", [], "Unverified SSL context usage"),
    ("S324", 5, "CWE-327", ["CWE-328"], "Insecure hash function in hashlib"),
    ("S501", 5, "CWE-295", [], "Request call with verify=False disabling SSL verification"),
    ("S502", 5, "CWE-295", [], "Call made with insecure SSL protocol version"),
    ("S503", 5, "CWE-295", [], "Argument default set to insecure SSL protocol"),
    ("S504", 5, "CWE-295", [], "ssl.wrap_socket called without ssl_version"),
    ("S505", 5, "CWE-326", [], "Weak cryptographic key size"),
    ("S507", 5, "CWE-295", [], "Paramiko SSH client trusts unknown host keys without verification"),
    ("S508", 5, "CWE-319", [], "Insecure SNMP version without encryption"),
    ("S509", 5, "CWE-319", [], "SNMP weak cryptography"),
]

rule_mappings = {}

# Process Ruff mappings
for code, cat_id, primary_cwe, alt_cwes, desc in RUFF_BANDIT_AND_BUGBEAR_MAPPINGS:
    rule_mappings[f"ruff.{code}"] = {
        "tool": "ruff",
        "rule_id": code,
        "category_id": cat_id,
        "primary_cwe": primary_cwe,
        "alternative_cwes": alt_cwes,
        "description": desc,
        "license": "MIT / Apache-2.0 (flake8-bandit port)",
    }

# Process Semgrep mappings
for r in semgrep_rules:
    rid = r["id"]
    meta = r.get("metadata", {})
    cwes = meta.get("cwe", [])
    cwe_str = cwes[0] if cwes else ""
    match = re.search(r"CWE-(\d+)", cwe_str)
    cwe_num = int(match.group(1)) if match else None

    # Determine Category and Primary CWE
    alt_cwes = []

    if cwe_num in [89, 943] or "sql" in rid.lower():
        cat = 3
        primary_cwe = "CWE-89"
        alt_cwes = ["CWE-943"]
    elif cwe_num in [22, 73, 434, 732, 377, 426] or any(k in rid.lower() for k in ["path", "tarfile", "zip", "file"]):
        cat = 4
        primary_cwe = f"CWE-{cwe_num}" if cwe_num in [22, 73, 434] else "CWE-22"
        if primary_cwe != "CWE-22":
            alt_cwes = ["CWE-22"]
    elif cwe_num in [287, 306, 347, 798, 259, 327, 326, 328, 295, 319, 330, 200, 489, 916, 532, 614, 668, 477] or any(
        k in rid.lower() for k in ["jwt", "authn", "token", "password", "secret", "crypto", "cert", "hash", "cookie"]
    ):
        cat = 5
        primary_cwe = f"CWE-{cwe_num}" if cwe_num in [287, 306, 347, 798, 327, 328, 295] else "CWE-287"
        if primary_cwe != "CWE-287" and primary_cwe != "CWE-306":
            alt_cwes = ["CWE-287"]
    elif cwe_num in [862, 639, 863, 942, 285] or any(
        k in rid.lower() for k in ["authz", "idor", "cors", "permission", "rbac"]
    ):
        cat = 6
        primary_cwe = f"CWE-{cwe_num}" if cwe_num in [862, 639, 863] else "CWE-862"
        if primary_cwe != "CWE-862":
            alt_cwes = ["CWE-862"]
    elif cwe_num in [193, 476, 480, 670, 754, 703, 252]:
        cat = 1
        primary_cwe = f"CWE-{cwe_num}" if cwe_num else "CWE-670"
    else:
        # Default to Category 2 (Input Validation & Sanitization) for injection/parsing/serialization flaws
        cat = 2
        primary_cwe = f"CWE-{cwe_num}" if cwe_num else "CWE-20"
        if primary_cwe not in ["CWE-20", "CWE-116"]:
            alt_cwes = ["CWE-20"]

    rule_mappings[f"semgrep.{rid}"] = {
        "tool": "semgrep",
        "rule_id": rid,
        "category_id": cat,
        "primary_cwe": primary_cwe,
        "alternative_cwes": alt_cwes,
        "description": r.get("message", "").strip().split("\n")[0],
        "license": meta.get("license", "Semgrep Rules License v1.0"),
    }

manifest = {
    "manifest_version": "1.0.0",
    "freeze_date": "2026-10-09",
    "thesis_stage": "Phase 3B - Configuration A Implementation",
    "tools": {
        "ruff": {
            "version": "0.16.10",
            "cli_command": "ruff",
            "active_linters": ["flake8-bandit", "flake8-bugbear", "pyflakes"],
            "select_prefixes": ["S", "B", "F601", "F602", "F631", "F632", "F634"],
            "cli_flags": [
                "--isolated",
                "--ignore-noqa",
                "--no-respect-gitignore",
                "--no-cache",
                "--output-format",
                "json",
            ],
            "license": "MIT / Apache-2.0",
            "total_mapped_rules": len(RUFF_BANDIT_AND_BUGBEAR_MAPPINGS),
        },
        "semgrep": {
            "version": "1.180.0",
            "edition": "Community Edition (CE)",
            "cli_command": "semgrep",
            "rule_pack_identity": "semgrep-python-security-v1",
            "rules_file": "src/auditor/static_analysis/rules/semgrep/python_security.yaml",
            "cli_flags": [
                "--config",
                "src/auditor/static_analysis/rules/semgrep/python_security.yaml",
                "--disable-version-check",
                "--metrics=off",
                "--no-git-ignore",
                "--json",
            ],
            "license": "Semgrep Rules License v1.0 / Community",
            "total_mapped_rules": len(semgrep_rules),
        },
    },
    "taxonomy_categories": {
        "1": "Boundary / conditional / logic defects",
        "2": "Input validation / sanitization",
        "3": "SQL / ORM injection",
        "4": "Path traversal / unsafe file operations",
        "5": "Authentication",
        "6": "Authorization",
    },
    "unmapped_prediction_policy": {
        "policy": "DESIGNATED_FALSE_POSITIVE_PATH",
        "fallback_category_id": 1,
        "fallback_primary_cwe": "CWE-UNMAPPED",
        "fallback_alternative_cwes": [],
        "rationale": (
            "Any static-analysis prediction emitted by an unmapped or unapproved rule "
            "is normalized with category_id=1 and primary_cwe='CWE-UNMAPPED'. In benchmark "
            "evaluation against ground truth, this finding cannot match any ground-truth "
            "defect and is strictly scored as a False Positive (FP). It is never silently "
            "suppressed (which would inflate precision) nor misassigned to an arbitrary category."
        ),
    },
    "rule_mappings": rule_mappings,
}

with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2)

print(f"Ruleset manifest successfully written to {MANIFEST_PATH}")
print(
    f"Total rules mapped: {len(rule_mappings)} (Ruff: {len(RUFF_BANDIT_AND_BUGBEAR_MAPPINGS)}, Semgrep: {len(semgrep_rules)})"
)
