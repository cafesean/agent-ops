#!/usr/bin/env python3
"""Tests for hooks/destroy-guard.py (direct, and through hooks/run.sh with and without the agent-ops config).
Run: python3 plugin/tests/destroy-guard.test.py"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOOKS = os.path.join(HERE, "..", "hooks")
GUARD = os.path.join(HOOKS, "destroy-guard.py")
RID = "1234567"
API = "https://api.hetzner.cloud/v1/servers"


def run(cmd, tool="Bash", env=None, via=None):
    e = {k: v for k, v in os.environ.items() if not k.startswith("COS_")}
    e.update(env or {})
    payload = json.dumps({"tool_name": tool, "tool_input": {"command": cmd}})
    argv = via or [sys.executable, GUARD]
    return subprocess.run(argv, input=payload, capture_output=True, text=True, env=e).stdout.strip()


CASES = [
    # (name, command, tool, env, expect_deny)
    ("GET to a cloud API is allowed", f"curl -s {API}/{RID}", "Bash", None, False),
    ("HTTP DELETE to a cloud API is denied", f"curl -X DELETE {API}/{RID}", "Bash", None, True),
    ("--request DELETE to an AWS endpoint is denied",
     "curl --request DELETE https://ec2.us-east-1.amazonaws.com/vol-1", "Bash", None, True),
    ("DELETE word without -X or --request is allowed", f"echo DELETE {API}/{RID}", "Bash", None, False),
    ("DELETE to an unguarded route is allowed", "curl -X DELETE https://example.com/item/1", "Bash", None, False),
    ("COS_DESTROY_HTTP_ROUTES adds a route", "curl -X DELETE https://proxy.internal/cloud-servers/1", "Bash",
     {"COS_DESTROY_HTTP_ROUTES": "proxy.internal/cloud-, other.example"}, True),
    ("COS_DESTROY_HTTP_ROUTES replaces the defaults", f"curl -X DELETE {API}/{RID}", "Bash",
     {"COS_DESTROY_HTTP_ROUTES": "proxy.internal/cloud-"}, False),
    ("COS_DESTROY_HTTP_ROUTES=none turns the HTTP check off", f"curl -X DELETE {API}/{RID}", "Bash",
     {"COS_DESTROY_HTTP_ROUTES": "none"}, False),
    ("aws terminate-instances is denied", "aws ec2 terminate-instances --instance-ids i-0abc", "Bash", None, True),
    ("aws s3 rb is denied", "aws s3 rb s3://bucket-x --force", "Bash", None, True),
    ("hcloud server delete is denied", f"hcloud server delete {RID}", "Bash", None, True),
    ("hcloud server list is allowed", "hcloud server list", "Bash", None, False),
    ("terraform destroy is denied", "terraform destroy -auto-approve", "Bash", None, True),
    ("coolify delete is denied", "coolify app delete abc123", "Bash", None, True),
    ("named go with id and go verb is allowed",
     f"curl -X DELETE {API}/{RID}  # user-named-go: {RID} yes, delete server {RID}", "Bash", None, False),
    ("escape without the id in the quoted words is denied",
     f"hcloud server delete {RID}  # user-named-go: {RID} yes do it", "Bash", None, True),
    ("escape without a go verb is denied (a question is not a go)",
     f"hcloud server delete {RID}  # user-named-go: {RID} what is on {RID}?", "Bash", None, True),
    ("non-Bash tool is ignored", f"hcloud server delete {RID}", "Write", None, False),
]


def main():
    fails = 0
    total = 0

    def check(name, out, expect_deny):
        nonlocal fails, total
        total += 1
        denied = '"permissionDecision": "deny"' in out
        if denied == expect_deny:
            print(f"ok   {name}")
        else:
            fails += 1
            print(f"FAIL {name}\n     got: {out or '(allow)'}")

    for name, cmd, tool, env, expect_deny in CASES:
        check(name, run(cmd, tool, env), expect_deny)

    # a guard that breaks refuses the call
    broken = subprocess.run([sys.executable, GUARD], input="not json", capture_output=True, text=True).stdout
    check("input it cannot read: denies", broken, True)
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "guard.py"))
        check("approval guard path is a folder (open fails): denies",
              run(f"hcloud server delete {RID}  # needs-approval: a_12345678-1234-4234-8234-123456789012",
                  env={"COS_DESTROY_APPROVAL_GUARD": os.path.join(d, "guard.py")}), True)

    # through run.sh: inactive without the config, active with it (config keys reach the hook)
    via = ["bash", os.path.join(HOOKS, "run.sh"), "PreToolUse", "30", "--only", "destroy-guard"]
    with tempfile.TemporaryDirectory() as d:
        missing = os.path.join(d, "none.env")
        cfg = os.path.join(d, "config.env")
        with open(cfg, "w") as f:
            f.write(f"COS_DIR={d}\nCOS_DESTROY_HTTP_ROUTES=proxy.internal/cloud-\n")
        check("run.sh without config: inactive",
              run(f"hcloud server delete {RID}", env={"AGENT_OPS_CONFIG": missing, "HOME": d}, via=via), False)
        check("run.sh with config: denies",
              run(f"hcloud server delete {RID}", env={"AGENT_OPS_CONFIG": cfg, "HOME": d}, via=via), True)
        check("run.sh passes config keys to the hook",
              run("curl -X DELETE https://proxy.internal/cloud-servers/1", env={"AGENT_OPS_CONFIG": cfg, "HOME": d},
                  via=via), True)

    # a second guard takes one-time approvals: it alone decides on a command that names one
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "2.0.1"))
        other = os.path.join(d, "2.0.1", "guard.py")
        env = {"COS_DESTROY_APPROVAL_GUARD": os.path.join(d, "*", "guard.py")}
        cmd = f"hcloud server delete {RID}  # needs-approval: a_12345678-1234-4234-8234-123456789012"
        check("approval named, no second guard set: denies", run(cmd), True)
        check("second guard set but not there: denies", run(cmd, env=env), True)
        with open(other, "w") as f:
            f.write("knows nothing of it")
        check("second guard does not know the comment: denies", run(cmd, env=env), True)
        with open(other, "w") as f:
            f.write("takes # needs-approval: <id>")
        check("second guard is there: it decides", run(cmd, env=env), False)
        for name, bad in (("no approval named", f"hcloud server delete {RID}"),
                          ("a second line follows", cmd + f"\nhcloud server delete {RID}1"),
                          ("the comment stands in quotes", f'hcloud server delete {RID} "# needs-approval: a_12345678-1234-4234-8234-123456789012"'),
                          ("the blank before it is escaped", f"hcloud server delete {RID} a\\ # needs-approval: a_12345678-1234-4234-8234-123456789012"),
                          ("half an id", f"hcloud server delete {RID} # needs-approval: a_12345678"),
                          ("no id", f"hcloud server delete {RID} # needs-approval:")):
            check(f"second guard is there, {name}: denies", run(bad, env=env), True)
    print(f"{total - fails} passed, {fails} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
