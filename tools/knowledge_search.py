"""Curated DevOps runbook knowledge search combined with SQLite long-term incident recall."""

from __future__ import annotations

import re
from typing import Any

from memory.memory_manager import GLOBAL_MEMORY

DEVOPS_KNOWLEDGE_BASE: list[dict[str, Any]] = [
    {
        "id": "kb-k8s-imagepullbackoff",
        "title": "Kubernetes / OpenShift: ImagePullBackOff & ErrImagePull",
        "environments": ["Kubernetes", "OpenShift"],
        "keywords": ["imagepullbackoff", "errimagepull", "pull access denied", "manifest unknown", "imagepullsecrets"],
        "root_causes": [
            "Typo in container image repository name or tag (e.g., non-existent version tag).",
            "Private container registry requires authentication (`imagePullSecrets` missing or expired).",
            "Worker node lacks outbound network/DNS access to the container registry or hit Docker Hub rate limits.",
        ],
        "diagnostic_commands": [
            "kubectl describe pod <pod-name> -n <namespace>",
            "kubectl get events -n <namespace> --sort-by='.lastTimestamp'",
            "kubectl get secret -n <namespace>",
        ],
        "resolution": "Verify exact image name/tag in the Deployment spec, configure valid `imagePullSecrets` on the Pod or ServiceAccount, and confirm registry reachability.",
    },
    {
        "id": "kb-k8s-crashloopbackoff",
        "title": "Kubernetes / OpenShift: CrashLoopBackOff",
        "environments": ["Kubernetes", "OpenShift"],
        "keywords": ["crashloopbackoff", "back-off restarting failed container", "oomkilled", "exit code 1", "exit code 137", "liveness probe"],
        "root_causes": [
            "Application process crashes at startup due to missing environment variable, secret, or DB connection failure.",
            "Container exceeded memory limit and was terminated by Linux OOM killer (`OOMKilled` / exit code 137).",
            "Misconfigured livenessProbe failing prematurely before initialization completes.",
        ],
        "diagnostic_commands": [
            "kubectl logs <pod-name> -n <namespace> --previous",
            "kubectl describe pod <pod-name> -n <namespace>",
            "kubectl get pod <pod-name> -n <namespace> -o yaml",
        ],
        "resolution": "Inspect `--previous` container logs for stack traces, verify ConfigMaps/Secrets, increase memory limits if OOMKilled, or tune `initialDelaySeconds` on probes.",
    },
    {
        "id": "kb-k8s-scheduling",
        "title": "Kubernetes / OpenShift: Pod FailedScheduling (Pending State)",
        "environments": ["Kubernetes", "OpenShift"],
        "keywords": ["failedscheduling", "insufficient cpu", "insufficient memory", "untolerated taint", "nodeaffinity", "unbound immediate persistentvolumeclaims", "pending"],
        "root_causes": [
            "Cluster nodes lack sufficient allocatable CPU or memory requested by the pod.",
            "Nodes carry taints (`node-role.kubernetes.io/control-plane` or custom taints) without matching pod tolerations.",
            "Pod references a `nodeSelector`, `nodeAffinity`, or unbound `PersistentVolumeClaim` that cannot be satisfied.",
        ],
        "diagnostic_commands": [
            "kubectl describe pod <pod-name> -n <namespace>",
            "kubectl describe nodes",
            "kubectl get pvc -n <namespace>",
        ],
        "resolution": "Right-size pod CPU/memory requests, add required tolerations or fix node labels, verify StorageClass provisioner for PVCs, or scale the node pool.",
    },
    {
        "id": "kb-docker-daemon",
        "title": "Docker: Cannot Connect to the Docker Daemon",
        "environments": ["Docker", "Linux"],
        "keywords": ["cannot connect to the docker daemon", "docker.sock", "is the docker daemon running", "dockerd"],
        "root_causes": [
            "The `docker` (`dockerd`) systemd service or Docker Desktop engine is stopped.",
            "Current Linux user lacks permission on `/var/run/docker.sock` (not in `docker` group).",
            "`DOCKER_HOST` environment variable points to an unreachable socket or TCP endpoint.",
        ],
        "diagnostic_commands": [
            "systemctl status docker --no-pager",
            "ls -l /var/run/docker.sock",
            "id",
        ],
        "resolution": "Start the Docker service (`sudo systemctl start docker` with human approval), or add your user to the `docker` group and refresh group membership.",
    },
    {
        "id": "kb-linux-permission-denied",
        "title": "Linux / Containers: Permission Denied (EACCES / SELinux / OpenShift SCC)",
        "environments": ["Linux", "Docker", "Kubernetes", "OpenShift"],
        "keywords": ["permission denied", "eacces", "operation not permitted", "securitycontextconstraints", "selinux", "chmod", "non-root"],
        "root_causes": [
            "Missing execute (`+x`) or read/write bits on a script, binary, socket, or mounted volume.",
            "SSH private key has overly open permissions (must be `0600`).",
            "In OpenShift/Kubernetes, container runs as arbitrary non-root UID blocked from writing to root-owned paths.",
        ],
        "diagnostic_commands": [
            "ls -la <target-path>",
            "id && groups",
            "namei -l <target-path>",
        ],
        "resolution": "Grant least-privilege ownership/permissions (`chmod 750` or `chmod 600` for SSH keys, never `chmod 777`) or configure `fsGroup` / group-writable directories for OpenShift arbitrary UIDs.",
    },
    {
        "id": "kb-linux-disk-space",
        "title": "Linux: No Space Left on Device (ENOSPC & Inode Exhaustion)",
        "environments": ["Linux", "Docker", "Kubernetes"],
        "keywords": ["no space left on device", "enospc", "disk pressure", "disk-pressure", "inodes", "filesystem full", "100%"],
        "root_causes": [
            "Partition block capacity reached 100% due to unrotated logs (`/var/log`), core dumps, or container image layers (`/var/lib/docker`).",
            "Filesystem ran out of free inodes (`df -i` at 100%) from millions of tiny cache/session files even when gigabytes appear free.",
            "Deleted large log file is still held open by a running process (`lsof +L1`).",
        ],
        "diagnostic_commands": [
            "df -hT",
            "df -i",
            "du -xh --max-depth=2 /var 2>/dev/null | sort -hr | head -n 15",
        ],
        "resolution": "Identify largest directories or open deleted descriptors, rotate/truncate bloated logs safely, configure `logrotate`, and prune unused container artifacts after human approval.",
    },
    {
        "id": "kb-systemd-failed",
        "title": "Linux: Failed Systemd Service Unit",
        "environments": ["Linux"],
        "keywords": ["systemd", "active: failed", "status=203/exec", "status=1/failure", "failed to start", "journalctl"],
        "root_causes": [
            "`status=203/EXEC`: `ExecStart` binary path does not exist, lacks `+x` permission, or script is missing a valid `#!/usr/bin/env ...` shebang.",
            "Service configuration file syntax error or port already bound by another process (`EADDRINUSE`).",
            "Missing `EnvironmentFile` or working directory specified in the unit file.",
        ],
        "diagnostic_commands": [
            "systemctl status <service-name> --no-pager",
            "journalctl -xeu <service-name> -n 50 --no-pager",
            "systemd-analyze verify /etc/systemd/system/<service-name>.service",
        ],
        "resolution": "Check `journalctl -xeu` for exact exit reason, fix `ExecStart` path/permissions or config syntax, then run `systemctl daemon-reload` and restart with human approval.",
    },
    {
        "id": "kb-nginx-config",
        "title": "Nginx: Configuration Syntax & Upstream 502 Errors",
        "environments": ["Linux", "Docker", "Kubernetes"],
        "keywords": ["nginx", "[emerg]", "unknown directive", "unexpected \"}\"", "502 bad gateway", "address already in use", "nginx.conf"],
        "root_causes": [
            "Missing semicolon `;` or mismatched curly braces `{}` in `/etc/nginx/nginx.conf` or `/etc/nginx/conf.d/*.conf`.",
            "`proxy_pass` upstream backend is down or listening on `127.0.0.1` inside a separate container namespace.",
            "Duplicate `listen 80 default_server` directive or port conflict.",
        ],
        "diagnostic_commands": [
            "nginx -t",
            "ss -tulpn | grep -E ':80|:443'",
            "tail -n 40 /var/log/nginx/error.log",
        ],
        "resolution": "Validate syntax with `nginx -t` (noting exact file and line number), fix the directive/semicolon or upstream target, and reload Nginx only after `nginx -t` succeeds.",
    },
]


def search_troubleshooting_kb(query: str, environment: str = "") -> dict[str, Any]:
    """Search the curated DevOps troubleshooting runbook KB and past resolved SQLite incidents.

    Args:
        query: Error message, symptom, or keyword (e.g., 'ImagePullBackOff', 'No space left on device', 'nginx [emerg]').
        environment: Optional target platform filter ('Linux', 'Docker', 'Kubernetes', or 'OpenShift').

    Returns:
        Dictionary containing ranked runbook matches and relevant past user incidents from SQLite memory.
    """
    q_lower = (query or "").lower()
    tokens = [tok for tok in re.findall(r"[a-z0-9_\-\[\]/]{2,}", q_lower) if len(tok) >= 2]
    env_lower = (environment or "").strip().lower()

    matches: list[tuple[int, dict[str, Any]]] = []
    for entry in DEVOPS_KNOWLEDGE_BASE:
        score = 0
        if env_lower and any(env_lower == e.lower() for e in entry["environments"]):
            score += 2
        for kw in entry["keywords"]:
            if kw in q_lower:
                score += 6
        haystack = (
            entry["title"].lower()
            + " "
            + " ".join(entry["keywords"])
            + " "
            + " ".join(entry["root_causes"]).lower()
        )
        for tok in tokens:
            if tok in haystack:
                score += 1
        if score > 0:
            matches.append((score, entry))

    matches.sort(key=lambda item: item[0], reverse=True)
    top_kb = [item[1] for item in matches[:3]]

    past_incidents = GLOBAL_MEMORY.long_term.search_incidents(
        query=query,
        environment=environment or None,
        limit=3,
    )

    return {
        "query": query,
        "environment": environment or "any",
        "kb_matches": top_kb,
        "past_memory_incidents": past_incidents,
        "match_count": len(top_kb),
    }
