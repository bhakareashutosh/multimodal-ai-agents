"""Deterministic generator for realistic workshop screenshots, spoken WAV audio, PDF runbooks, and configs.

All generated files are 100% synthetic, original, and MIT-licensed for workshop use.
"""

from __future__ import annotations

import math
from pathlib import Path
import platform
import struct
import subprocess
import wave

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

SAMPLE_DIR = Path(__file__).resolve().parent
SCREENSHOTS_DIR = SAMPLE_DIR / "screenshots"
AUDIO_DIR = SAMPLE_DIR / "audio"
DOCUMENTS_DIR = SAMPLE_DIR / "documents"


def _load_mono_font(size: int = 16) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/cascadiamono.ttf",
        "C:/Windows/Fonts/cour.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _render_terminal_screenshot(
    output_path: Path,
    window_title: str,
    lines: list[tuple[str, str]],
    width: int = 1080,
    height: int = 600,
) -> None:
    """Render a realistic dark-mode developer terminal screenshot."""
    img = Image.new("RGB", (width, height), (13, 17, 23))
    draw = ImageDraw.Draw(img)

    # Window border & header bar
    draw.rounded_rectangle([(12, 12), (width - 12, height - 12)], radius=12, fill=(22, 27, 34), outline=(48, 54, 61), width=2)
    draw.rounded_rectangle([(14, 14), (width - 14, 54)], radius=10, fill=(33, 38, 45))
    draw.rectangle([(14, 40), (width - 14, 54)], fill=(33, 38, 45))

    # Traffic-light dots
    draw.ellipse([(28, 26), (42, 40)], fill=(255, 95, 86))
    draw.ellipse([(50, 26), (64, 40)], fill=(255, 189, 46))
    draw.ellipse([(72, 26), (86, 40)], fill=(39, 201, 63))

    title_font = _load_mono_font(15)
    body_font = _load_mono_font(16)
    draw.text((110, 25), window_title, fill=(201, 209, 217), font=title_font)

    palette = {
        "prompt": (88, 166, 255),
        "text": (230, 237, 243),
        "muted": (139, 148, 158),
        "error": (255, 123, 114),
        "warn": (210, 153, 34),
        "ok": (63, 185, 80),
    }

    y = 74
    for color_key, content in lines:
        draw.text((34, y), content, fill=palette.get(color_key, palette["text"]), font=body_font)
        y += 26

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="PNG", optimize=True)


def _render_architecture_diagram(output_path: Path) -> None:
    """Render a clean cloud microservices diagram for UI/diagram recognition exercises."""
    width, height = 1080, 560
    img = Image.new("RGB", (width, height), (15, 23, 42))
    draw = ImageDraw.Draw(img)
    title_font = _load_mono_font(18)
    box_font = _load_mono_font(15)

    draw.text((36, 28), "ACME Cloud-Native Order Platform — Architecture & Health View", fill=(226, 232, 240), font=title_font)

    boxes = [
        ((50, 210, 220, 310), "HTTPS Clients\nPort 443", (30, 41, 59), (56, 189, 248)),
        ((290, 210, 480, 310), "Nginx Ingress\n Proxy :80/:443", (30, 41, 59), (56, 189, 248)),
        ((550, 95, 760, 195), "auth-service\n2/2 Running", (20, 83, 45), (74, 222, 128)),
        ((550, 215, 760, 315), "payment-api\n0/1 ImagePullBackOff", (127, 29, 29), (248, 113, 113)),
        ((550, 335, 760, 435), "order-worker\n2/2 Running", (20, 83, 45), (74, 222, 128)),
        ((840, 155, 1030, 255), "PostgreSQL 16\nPrimary :5432", (30, 41, 59), (167, 139, 250)),
        ((840, 295, 1030, 395), "Redis Cache\nCluster :6379", (30, 41, 59), (251, 191, 36)),
    ]

    for (x1, y1, x2, y2), label, fill_c, border_c in boxes:
        draw.rounded_rectangle([(x1, y1), (x2, y2)], radius=10, fill=fill_c, outline=border_c, width=3)
        draw.multiline_text((x1 + 16, y1 + 26), label, fill=(241, 245, 249), font=box_font, spacing=8)

    arrows = [
        ((220, 260), (290, 260)),
        ((480, 240), (550, 145)),
        ((480, 260), (550, 265)),
        ((480, 280), (550, 385)),
        ((760, 255), (840, 205)),
        ((760, 375), (840, 345)),
    ]
    for (sx, sy), (ex, ey) in arrows:
        draw.line([(sx, sy), (ex, ey)], fill=(148, 163, 184), width=3)
        draw.ellipse([(ex - 5, ey - 5), (ex + 5, ey + 5)], fill=(226, 232, 240))

    draw.text(
        (36, 495),
        "Alert Banner: payment-api deployment degraded — failed to pull image ghcr.io/acme-lab/payment-api:v2.4.9-typo",
        fill=(248, 113, 113),
        font=box_font,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="PNG", optimize=True)


def generate_screenshots() -> list[Path]:
    created: list[Path] = []

    p1 = SCREENSHOTS_DIR / "01_k8s_imagepullbackoff.png"
    _render_terminal_screenshot(
        p1,
        "student@k8s-lab-vm: ~ (Kubernetes Namespace: payments)",
        [
            ("prompt", "$ kubectl get pods -n payments"),
            ("muted", "NAME                           READY   STATUS             RESTARTS   AGE"),
            ("ok", "auth-api-6b8d7f9c4-m8n2q       1/1     Running            0          18m"),
            ("error", "payment-api-7d9c8b6f4-x2k9p    0/1     ImagePullBackOff   0          3m42s"),
            ("prompt", "$ kubectl describe pod payment-api-7d9c8b6f4-x2k9p -n payments | tail -n 10"),
            ("text", "Events:"),
            ("text", "  Type     Reason     Age                   From               Message"),
            ("muted", "  ----     ------     ----                  ----               -------"),
            ("text", "  Normal   Scheduled  3m42s                 default-scheduler  Assigned payments/payment-api-7d9c8b6f4-x2k9p to node-02"),
            ("text", "  Normal   Pulling    2m15s (x4 over 3m40s) kubelet            Pulling image \"ghcr.io/acme-lab/payment-api:v2.4.9-typo\""),
            ("error", "  Warning  Failed     2m13s (x4 over 3m38s) kubelet            Failed to pull image \"ghcr.io/acme-lab/payment-api:v2.4.9-typo\":"),
            ("error", "           rpc error: code = NotFound desc = failed to pull and unpack image: manifest unknown"),
            ("error", "  Warning  Failed     2m13s (x4 over 3m38s) kubelet            Error: ErrImagePull"),
            ("error", "  Warning  Failed     98s (x6 over 3m37s)   kubelet            Error: ImagePullBackOff"),
        ],
    )
    created.append(p1)

    p2 = SCREENSHOTS_DIR / "02_k8s_crashloopbackoff.png"
    _render_terminal_screenshot(
        p2,
        "student@k8s-lab-vm: ~ (Kubernetes Pod Crash Investigation)",
        [
            ("prompt", "$ kubectl get pods -n analytics"),
            ("muted", "NAME                              READY   STATUS             RESTARTS        AGE"),
            ("error", "metrics-ingestor-5f7b9c8d-q4w8z   0/1     CrashLoopBackOff   5 (48s ago)     6m10s"),
            ("prompt", "$ kubectl describe pod metrics-ingestor-5f7b9c8d-q4w8z -n analytics | grep -A 10 'State:'"),
            ("warn", "    State:          Waiting"),
            ("error", "      Reason:       CrashLoopBackOff"),
            ("text", "    Last State:     Terminated"),
            ("error", "      Reason:       OOMKilled"),
            ("error", "      Exit Code:    137"),
            ("text", "    Ready:          False"),
            ("text", "    Restart Count:  5"),
            ("warn", "    Limits:         cpu: 250m, memory: 128Mi"),
            ("prompt", "$ kubectl logs metrics-ingestor-5f7b9c8d-q4w8z -n analytics --previous"),
            ("text", "INFO  Loading 420MB parquet batch into in-memory dataframe..."),
            ("error", "Killed"),
        ],
    )
    created.append(p2)

    p3 = SCREENSHOTS_DIR / "03_docker_daemon_error.png"
    _render_terminal_screenshot(
        p3,
        "student@linux-docker-lab: ~/app",
        [
            ("prompt", "$ docker build -t workshop-api:v1 ."),
            ("error", "ERROR: Cannot connect to the Docker daemon at unix:///var/run/docker.sock. Is the docker daemon running?"),
            ("prompt", "$ systemctl status docker --no-pager"),
            ("text", "o docker.service - Docker Application Container Engine"),
            ("muted", "     Loaded: loaded (/lib/systemd/system/docker.service; enabled; preset: enabled)"),
            ("error", "     Active: inactive (dead) since Fri 2026-11-27 08:14:22 UTC; 12min ago"),
            ("text", "TriggeredBy: o docker.socket (inactive)"),
            ("prompt", "$ ls -l /var/run/docker.sock ; groups"),
            ("warn", "srw-rw---- 1 root docker 0 Nov 27 08:14 /var/run/docker.sock"),
            ("text", "student adm cdrom sudo dip plugdev"),
        ],
    )
    created.append(p3)

    p4 = SCREENSHOTS_DIR / "04_linux_disk_full.png"
    _render_terminal_screenshot(
        p4,
        "student@ubuntu-prod-node-01: /var/log",
        [
            ("prompt", "$ python3 deploy_release.py"),
            ("error", "OSError: [Errno 28] No space left on device: '/var/tmp/release_bundle.tar.gz'"),
            ("prompt", "$ df -hT"),
            ("muted", "Filesystem     Type   Size  Used Avail Use% Mounted on"),
            ("error", "/dev/nvme0n1p1 ext4    40G   40G     0 100% /"),
            ("ok", "tmpfs          tmpfs  3.9G  4.0M  3.9G   1% /run"),
            ("prompt", "$ du -xh --max-depth=2 /var 2>/dev/null | sort -hr | head -n 5"),
            ("error", "26G     /var/log"),
            ("warn", "11G     /var/lib/docker"),
            ("text", "420M    /var/cache/apt"),
        ],
    )
    created.append(p4)

    p5 = SCREENSHOTS_DIR / "05_nginx_config_emerg.png"
    _render_terminal_screenshot(
        p5,
        "student@edge-proxy-01: /etc/nginx",
        [
            ("prompt", "$ sudo nginx -t"),
            ("error", "nginx: [emerg] unexpected \"}\" in /etc/nginx/conf.d/reverse-proxy.conf:18"),
            ("error", "nginx: configuration file /etc/nginx/nginx.conf test failed"),
            ("prompt", "$ nl -ba /etc/nginx/conf.d/reverse-proxy.conf | sed -n '12,20p'"),
            ("text", "    12  server {"),
            ("text", "    13      listen 80;"),
            ("text", "    14      server_name api.workshop.internal;"),
            ("text", "    15      location / {"),
            ("text", "    16          proxy_pass http://127.0.0.1:8080;"),
            ("warn", "    17          proxy_read_timeout 60s"),
            ("error", "    18      }"),
            ("text", "    19  }"),
        ],
    )
    created.append(p5)

    p6 = SCREENSHOTS_DIR / "06_microservices_architecture.png"
    _render_architecture_diagram(p6)
    created.append(p6)
    return created


def _synthesize_fallback_wav(output_path: Path, duration_s: float = 3.0) -> None:
    """Pure-Python 16kHz PCM WAV fallback when OS TTS is unavailable (e.g., minimal Linux container)."""
    sample_rate = 16000
    n_samples = int(sample_rate * duration_s)
    frames = bytearray()
    freqs = [261.63, 329.63, 392.00, 523.25]
    for i in range(n_samples):
        t = i / sample_rate
        note_freq = freqs[int(t * 2) % len(freqs)]
        envelope = min(1.0, (n_samples - i) / 2000.0)
        sample = int(8000 * envelope * math.sin(2.0 * math.pi * note_freq * t))
        frames.extend(struct.pack("<h", sample))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))


def _generate_spoken_wav(output_path: Path, text: str) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if platform.system() == "Windows":
        escaped_path = str(output_path).replace("'", "''")
        escaped_text = text.replace("'", "''")
        ps_script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo("
            "16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, "
            "[System.Speech.AudioFormat.AudioChannel]::Mono); "
            f"$s.SetOutputToWaveFile('{escaped_path}', $fmt); "
            f"$s.Speak('{escaped_text}'); "
            "$s.Dispose()"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if res.returncode == 0 and output_path.exists() and output_path.stat().st_size > 1024:
            return
    _synthesize_fallback_wav(output_path)


def generate_audio_samples() -> list[Path]:
    tracks = [
        (
            AUDIO_DIR / "01_kubernetes_crashloop_question.wav",
            (
                "Hi team, our metrics ingestor pod in the analytics namespace keeps entering "
                "CrashLoopBackOff with exit code 137 and reason OOMKilled. Memory limit is currently "
                "set to 128 megabytes. What read-only kubectl commands should I run first, and how do we fix it safely?"
            ),
        ),
        (
            AUDIO_DIR / "02_docker_permission_question.wav",
            (
                "Hello lab assistant, when I run docker build on my Ubuntu virtual machine, I get "
                "permission denied while trying to connect to the Docker daemon socket at var run docker dot sock. "
                "Why is this happening and how can I troubleshoot it without running everything as root?"
            ),
        ),
    ]
    created: list[Path] = []
    for path, script_text in tracks:
        _generate_spoken_wav(path, script_text)
        created.append(path)
    return created


def generate_document_samples() -> list[Path]:
    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    pdf_path = DOCUMENTS_DIR / "kubernetes_production_runbook.pdf"
    doc = SimpleDocTemplate(str(pdf_path), pagesize=letter, title="ACME Kubernetes Production Runbook")
    styles = getSampleStyleSheet()
    h1 = styles["Heading1"]
    h2 = styles["Heading2"]
    body = styles["BodyText"]
    code_style = ParagraphStyle(
        "CodeBlock",
        parent=body,
        fontName="Courier",
        fontSize=9,
        leading=12,
        backColor=colors.HexColor("#F1F5F9"),
        borderPadding=6,
    )

    story = [
        Paragraph("ACME Platform Engineering — Kubernetes Production Runbook (v3.2)", h1),
        Spacer(1, 8),
        Paragraph(
            "This runbook defines baseline service configurations, resource budgets, registry authentication, "
            "and standard operating procedures for diagnosing pod failures in the `payments` and `analytics` namespaces.",
            body,
        ),
        Spacer(1, 10),
        Paragraph("1. Standard Service Configuration Matrix", h2),
    ]

    table_data = [
        ["Service", "Namespace", "Port", "Memory Limit", "Pull Secret", "Liveness Delay"],
        ["auth-api", "payments", "8080", "256Mi", "ghcr-pull-secret", "15s"],
        ["payment-api", "payments", "8443", "512Mi", "ghcr-pull-secret", "30s"],
        ["metrics-ingestor", "analytics", "9090", "1Gi (min 512Mi)", "ghcr-pull-secret", "45s"],
    ]
    tbl = Table(table_data, hAlign="LEFT")
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F8FAFC")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend([tbl, Spacer(1, 14)])

    story.extend(
        [
            Paragraph("2. Diagnosing ImagePullBackOff & ErrImagePull", h2),
            Paragraph(
                "All container images are hosted in `ghcr.io/acme-lab/`. Every Deployment in `payments` MUST "
                "attach `imagePullSecrets: [{name: ghcr-pull-secret}]` and use immutable semantic version tags "
                "(for example `v2.4.9`). Never deploy `:latest` in production.",
                body,
            ),
            Spacer(1, 6),
            Paragraph(
                "Read-only check: kubectl describe pod &lt;pod-name&gt; -n payments",
                code_style,
            ),
            Spacer(1, 12),
            Paragraph("3. Diagnosing CrashLoopBackOff (Exit Code 137 / OOMKilled)", h2),
            Paragraph(
                "Notice: `metrics-ingestor` processes 400MB+ parquet batches in memory. Setting its memory limit "
                "below `512Mi` (for example `128Mi`) will trigger immediate Linux OOMKilled termination (Exit Code 137). "
                "Recommended production memory limit is `1Gi` with `requests.memory: 512Mi`. Modifying Deployment "
                "limits in production requires peer approval via the change-control gate.",
                body,
            ),
        ]
    )
    doc.build(story)
    created.append(pdf_path)

    nginx_conf = DOCUMENTS_DIR / "nginx_reverse_proxy.conf"
    nginx_conf.write_text(
        """# ACME Edge Gateway Configuration — /etc/nginx/conf.d/reverse-proxy.conf
upstream payment_backend {
    # NOTE: payment-api container listens on 8443, verify upstream port!
    server 127.0.0.1:9099 max_fails=3 fail_timeout=10s;
}

server {
    listen 80;
    server_name api.workshop.internal;

    client_max_body_size 10m;

    location / {
        proxy_pass http://payment_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        # BUG: Missing trailing semicolon on line below triggers `nginx: [emerg] unexpected "}"`
        proxy_read_timeout 60s
    }
}
""",
        encoding="utf-8",
    )
    created.append(nginx_conf)

    systemd_log = DOCUMENTS_DIR / "systemd_worker_incident.txt"
    systemd_log.write_text(
        """Incident Log: order-worker.service Failure on ubuntu-prod-node-02
Timestamp: 2026-11-27T08:10:14Z

--- systemctl status order-worker.service ---
● order-worker.service - ACME Background Order Processor
     Loaded: loaded (/etc/systemd/system/order-worker.service; enabled)
     Active: failed (Result: exit-code) since Fri 2026-11-27 08:10:14 UTC; 45s ago
    Process: 9412 ExecStart=/opt/acme/bin/start_worker.sh (code=exited, status=203/EXEC)
   Main PID: 9412 (code=exited, status=203/EXEC)

--- ls -la /opt/acme/bin/start_worker.sh ---
-rw-r--r-- 1 root root 412 Nov 27 08:09 /opt/acme/bin/start_worker.sh

--- head -n 3 /opt/acme/bin/start_worker.sh ---
# Missing #!/usr/bin/env bash shebang on line 1 and missing +x execute bit!
export WORKER_CONCURRENCY=4
exec python3 -m acme_worker.main
""",
        encoding="utf-8",
    )
    created.append(systemd_log)
    return created


def generate_all_samples() -> dict[str, list[str]]:
    screenshots = generate_screenshots()
    audio = generate_audio_samples()
    docs = generate_document_samples()
    return {
        "screenshots": [str(p.name) for p in screenshots],
        "audio": [str(p.name) for p in audio],
        "documents": [str(p.name) for p in docs],
    }


if __name__ == "__main__":
    summary = generate_all_samples()
    print("Generated workshop multimodal sample data:")
    for category, files in summary.items():
        print(f"  {category}: {', '.join(files)}")
