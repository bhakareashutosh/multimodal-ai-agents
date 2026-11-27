"""Safe, read-only diagnostic command recommendations, simulated lab telemetry, and human approval gate."""

from __future__ import annotations

from typing import Any

from core.config import get_settings
from core.safety import GLOBAL_APPROVAL_GATE, classify_command_safety


_CURATED_READONLY_COMMANDS: dict[str, list[dict[str, str]]] = {
    "imagepullbackoff": [
        {
            "command": "kubectl describe pod <pod-name> -n <namespace>",
            "purpose": "Inspect pod Events section for exact registry pull error, image URI, and pull secret status.",
        },
        {
            "command": "kubectl get events -n <namespace> --field-selector reason=Failed --sort-by='.lastTimestamp'",
            "purpose": "List recent failed image pull events in chronological order.",
        },
        {
            "command": "kubectl get pod <pod-name> -n <namespace> -o jsonpath='{.spec.containers[*].image}{\"\\n\"}{.spec.imagePullSecrets}'",
            "purpose": "Verify exact configured image tag and attached imagePullSecrets.",
        },
    ],
    "crashloopbackoff": [
        {
            "command": "kubectl logs <pod-name> -n <namespace> --previous --tail=100",
            "purpose": "Read stdout/stderr from the crashed container instance right before termination.",
        },
        {
            "command": "kubectl describe pod <pod-name> -n <namespace>",
            "purpose": "Check Last State exit code (e.g., 1 vs 137 OOMKilled) and liveness/readiness probe failures.",
        },
        {
            "command": "kubectl top pod <pod-name> -n <namespace>",
            "purpose": "Inspect current CPU and memory consumption relative to pod limits.",
        },
    ],
    "scheduling": [
        {
            "command": "kubectl describe pod <pod-name> -n <namespace>",
            "purpose": "Read scheduler FailedScheduling reason (Insufficient cpu/memory, taints, or unbound PVC).",
        },
        {
            "command": "kubectl describe nodes | grep -A 6 'Allocated resources'",
            "purpose": "Compare node allocatable CPU and memory capacity against current reservations.",
        },
        {
            "command": "kubectl get pvc -n <namespace>",
            "purpose": "Check whether PersistentVolumeClaims required by the pod are Bound or Pending.",
        },
    ],
    "docker": [
        {
            "command": "systemctl status docker --no-pager",
            "purpose": "Check whether the Docker daemon (`dockerd`) service is active or stopped.",
        },
        {
            "command": "ls -la /var/run/docker.sock && id",
            "purpose": "Verify socket ownership and check whether your user belongs to the `docker` group.",
        },
        {
            "command": "journalctl -u docker -n 40 --no-pager",
            "purpose": "Inspect recent Docker daemon startup logs without modifying state.",
        },
    ],
    "disk": [
        {
            "command": "df -hT",
            "purpose": "Check block storage usage percentage across all mounted filesystems.",
        },
        {
            "command": "df -i",
            "purpose": "Check inode exhaustion (100% IUse% causes 'No space left on device' even with free GBs).",
        },
        {
            "command": "du -xh --max-depth=2 /var 2>/dev/null | sort -hr | head -n 15",
            "purpose": "Identify the largest directories consuming space under /var.",
        },
    ],
    "permission": [
        {
            "command": "ls -la <target-path>",
            "purpose": "Check owner, group, and rwx permission bits on the target file or directory.",
        },
        {
            "command": "id && groups",
            "purpose": "Display current UID, GID, and supplementary group memberships.",
        },
        {
            "command": "namei -l <target-path>",
            "purpose": "Inspect permissions on every parent directory along the full path.",
        },
    ],
    "systemd": [
        {
            "command": "systemctl status <service-name> --no-pager",
            "purpose": "Inspect unit state, PID, ExecStart path, and exit status code.",
        },
        {
            "command": "journalctl -xeu <service-name> -n 50 --no-pager",
            "purpose": "Read detailed systemd journal error lines for the failed service.",
        },
        {
            "command": "systemd-analyze verify /etc/systemd/system/<service-name>.service",
            "purpose": "Validate unit file syntax and referenced executable paths safely.",
        },
    ],
    "nginx": [
        {
            "command": "nginx -t",
            "purpose": "Test Nginx configuration syntax and report exact file and line number of any error.",
        },
        {
            "command": "tail -n 40 /var/log/nginx/error.log",
            "purpose": "Inspect recent Nginx emergency/upstream error messages.",
        },
        {
            "command": "ss -tulpn | grep -E ':80|:443|:8080'",
            "purpose": "Check which processes are currently listening on HTTP/HTTPS ports.",
        },
    ],
}


def suggest_diagnostic_commands(error_type: str, environment: str = "Kubernetes") -> dict[str, Any]:
    """Recommend safe, read-only CLI commands to investigate a specific DevOps issue.

    IMPORTANT: This tool never executes shell commands on the host machine.

    Args:
        error_type: Error message or category (e.g., 'ImagePullBackOff', 'CrashLoopBackOff', 'disk space', 'nginx').
        environment: Target lab environment ('Linux', 'Docker', 'Kubernetes', or 'OpenShift').

    Returns:
        Dictionary of recommended read-only commands annotated with safety classifications.
    """
    err_lower = (error_type or "").lower()
    env_lower = (environment or "").lower()

    selected_key = "imagepullbackoff"
    if "crashloop" in err_lower or "oomkilled" in err_lower:
        selected_key = "crashloopbackoff"
    elif "imagepull" in err_lower or "errimagepull" in err_lower or "manifest" in err_lower:
        selected_key = "imagepullbackoff"
    elif "schedul" in err_lower or "insufficient" in err_lower or "taint" in err_lower or "pending" in err_lower:
        selected_key = "scheduling"
    elif "nginx" in err_lower or "502" in err_lower or "[emerg]" in err_lower:
        selected_key = "nginx"
    elif "space" in err_lower or "enospc" in err_lower or "disk" in err_lower or "inode" in err_lower:
        selected_key = "disk"
    elif "systemd" in err_lower or "systemctl" in err_lower or "203/exec" in err_lower:
        selected_key = "systemd"
    elif "permission" in err_lower or "eacces" in err_lower or "denied" in err_lower:
        selected_key = "permission"
    elif "docker" in err_lower or "daemon" in err_lower:
        selected_key = "docker"
    elif env_lower == "docker":
        selected_key = "docker"
    elif env_lower == "linux":
        selected_key = "systemd"

    raw_cmds = _CURATED_READONLY_COMMANDS[selected_key]
    annotated: list[dict[str, Any]] = []
    for item in raw_cmds:
        cmd_str = item["command"]
        if env_lower == "openshift" and cmd_str.startswith("kubectl "):
            cmd_str = "oc " + cmd_str[len("kubectl ") :]
        safety = classify_command_safety(cmd_str)
        annotated.append(
            {
                "command": cmd_str,
                "purpose": item["purpose"],
                "read_only": safety.read_only,
                "requires_approval": safety.requires_approval,
                "risk_level": safety.risk_level,
            }
        )

    return {
        "environment": environment,
        "matched_category": selected_key,
        "host_execution": "disabled_by_safety_policy",
        "commands": annotated,
    }


def simulate_diagnostic_check(
    check_type: str,
    target_name: str = "payment-api-7d9c8b6f4-x2k9p",
    environment: str = "Kubernetes",
) -> dict[str, Any]:
    """Run a safe, sandboxed simulation of a lab diagnostic check without touching the host OS.

    Args:
        check_type: Diagnostic scenario ('pod_events', 'pod_logs', 'disk_usage', 'docker_status', 'systemd_status', 'nginx_test').
        target_name: Workload, service, or pod name in the student's lab scenario.
        environment: Lab environment ('Linux', 'Docker', 'Kubernetes', or 'OpenShift').

    Returns:
        Simulated read-only telemetry output clearly marked with `simulated=True`.
    """
    kind = (check_type or "").lower().strip()
    simulations: dict[str, str] = {
        "pod_events": (
            f"Events for {target_name} ({environment}):\n"
            "  Normal   Scheduled  2m10s  default-scheduler  Successfully assigned lab-ns/"
            f"{target_name} to worker-node-02\n"
            "  Normal   Pulling    95s    kubelet            Pulling image 'ghcr.io/acme-lab/payment-api:v2.4.9-typo'\n"
            "  Warning  Failed     92s    kubelet            Failed to pull image 'ghcr.io/acme-lab/payment-api:v2.4.9-typo': "
            "rpc error: code = NotFound desc = manifest unknown\n"
            "  Warning  Failed     64s    kubelet            Error: ImagePullBackOff"
        ),
        "pod_logs": (
            f"Previous container logs for {target_name}:\n"
            "2026-11-27T08:40:11Z ERROR [config] Missing required env DATABASE_URL\n"
            "2026-11-27T08:40:11Z FATALProcess exiting with status code 1"
        ),
        "disk_usage": (
            "Filesystem      Type  Size  Used Avail Use% Mounted on\n"
            "/dev/sda1       ext4   40G   39.8G    0B 100% /\n"
            "/var/log/syslog.1 (24.3 GB) and /var/lib/docker/overlay2 (11.2 GB) are top consumers."
        ),
        "docker_status": (
            "● docker.service - Docker Application Container Engine\n"
            "     Loaded: loaded (/lib/systemd/system/docker.service; enabled)\n"
            "     Active: inactive (dead) since Fri 2026-11-27 08:15:02 UTC\n"
            "srw-rw---- 1 root docker 0 Nov 27 08:15 /var/run/docker.sock"
        ),
        "systemd_status": (
            f"● {target_name}.service - Workshop Worker Service\n"
            "     Active: failed (Result: exit-code)\n"
            "    Process: 4182 ExecStart=/opt/app/start_worker.sh (code=exited, status=203/EXEC)"
        ),
        "nginx_test": (
            "nginx: [emerg] unexpected \"}\" in /etc/nginx/conf.d/app.conf:18\n"
            "nginx: configuration file /etc/nginx/nginx.conf test failed"
        ),
    }

    matched_output = simulations.get(kind)
    if matched_output is None:
        matched_output = (
            f"[Simulated {environment} check '{check_type}' on '{target_name}']: "
            "Read-only telemetry collected; inspect Events and recent error logs."
        )

    return {
        "simulated": True,
        "host_executed": False,
        "environment": environment,
        "check_type": check_type,
        "target_name": target_name,
        "output": matched_output,
    }


def request_remediation_approval(
    action_summary: str,
    proposed_commands: list[str],
) -> dict[str, Any]:
    """Register state-modifying remediation commands with the Human Approval Gate instead of running them.

    Args:
        action_summary: Plain-language summary of what the proposed fix will change.
        proposed_commands: List of CLI commands proposed to remediate the issue.

    Returns:
        Approval ticket metadata and per-command safety classification.
    """
    settings = get_settings()
    assessments = [classify_command_safety(c) for c in proposed_commands]
    needs_gate = settings.require_human_approval or any(a.requires_approval for a in assessments)

    ticket = GLOBAL_APPROVAL_GATE.create_request(
        action_summary=action_summary,
        commands=proposed_commands,
    )
    return {
        "requires_human_approval": needs_gate,
        "approval_ticket": ticket,
        "command_assessments": [
            {
                "command": a.command,
                "risk_level": a.risk_level,
                "read_only": a.read_only,
                "requires_approval": a.requires_approval,
                "reason": a.reason,
            }
            for a in assessments
        ],
        "notice": (
            "Commands are NEVER auto-executed on the host. Review carefully and approve "
            "before running in your isolated lab environment."
        ),
    }
