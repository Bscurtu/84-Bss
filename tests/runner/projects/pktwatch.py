"""06 · pktwatch — eBPF. Requiere root, BTF, clang y bpftool."""
import glob
import json
import os
import re
import signal
import subprocess
import sys
import time

from ..core import Skip, exercise, run

UDP_SENDER = r"""
import socket, sys, time
fam = socket.AF_INET6 if sys.argv[1] == "6" else socket.AF_INET
host = "::1" if fam == socket.AF_INET6 else "127.0.0.1"
rx = socket.socket(fam, socket.SOCK_DGRAM); rx.bind((host, 0)); rx.setblocking(False)
tx = socket.socket(fam, socket.SOCK_DGRAM)
end = time.time() + float(sys.argv[2])
while time.time() < end:
    tx.sendto(b"u" * 1000, rx.getsockname()[:2])
    try:
        while True: rx.recv(2000)
    except BlockingIOError: pass
    time.sleep(0.002)
"""

TCP_SENDER = r"""
import socket, sys, threading, time
srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
def sink():
    c, _ = srv.accept()
    while c.recv(65536): pass
threading.Thread(target=sink, daemon=True).start()
cli = socket.create_connection(srv.getsockname())
end = time.time() + float(sys.argv[1])
while time.time() < end:
    cli.sendall(b"t" * 65536)
    time.sleep(0.005)
"""


def _env_ok():
    if os.geteuid() != 0:
        raise Skip("requiere root (sudo)")
    if not os.path.exists("/sys/kernel/btf/vmlinux"):
        raise Skip("el kernel no expone BTF (/sys/kernel/btf/vmlinux)")


def _prog_count():
    p = run(["bpftool", "-j", "prog", "list"], timeout=10)
    try:
        return len(json.loads(p.stdout or "[]"))
    except json.JSONDecodeError:
        return -1


def _build(t, binary):
    _env_ok()
    t.files_exist("Makefile")
    b = t.make(binary=binary, check_relink=False, timeout=300)
    srcs = glob.glob(t.path("*.bpf.c")) + glob.glob(t.path("**", "*.bpf.c"), recursive=True)
    t.require("hay al menos un programa *.bpf.c", bool(srcs), "no se encuentra ningún *.bpf.c")
    code = "".join(open(s, errors="replace").read() for s in set(srcs))
    t.ok("no usa BCC", "bcc/" not in code and "BPF(text" not in code, "se detecta BCC")
    return b, code


def _run_for(t, cmd, secs, during=None):
    """Lanza `cmd`, espera a que cargue, ejecuta `during()`, y lo para con SIGINT."""
    before = _prog_count()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=t.tmp)
    t.defer(lambda: p.kill())
    time.sleep(1.5)
    alive = p.poll() is None
    extra = during() if during and alive else None
    time.sleep(secs)
    p.send_signal(signal.SIGINT)
    try:
        out, err = p.communicate(timeout=5)
        clean_exit = True
    except subprocess.TimeoutExpired:
        p.kill()
        out, err = p.communicate()
        clean_exit = False
    time.sleep(0.3)
    after = _prog_count()
    return alive, out.decode(errors="replace"), err.decode(errors="replace"), clean_exit, before == after, extra


@exercise("ex00", "execsnoop", path="ex00", weight=2, tools=("clang", "bpftool"))
def ex00(t):
    b, code = _build(t, "execsnoop")
    t.ok("usa un ring buffer", "RINGBUF" in code, "no aparece BPF_MAP_TYPE_RINGBUF")
    marker = t.tmpfile("mouli_exec_marker_84", "#!/bin/sh\ntrue\n", 0o755)

    def during():
        for _ in range(3):
            subprocess.run([marker])
            time.sleep(0.2)

    alive, out, err, clean, unloaded, _ = _run_for(t, [b], 1.5, during)
    t.require("arranca y carga el programa BPF", alive, err[-1500:])
    t.ok("captura el execve del binario de prueba", "mouli_exec_marker_84" in out, out[-800:])
    line = next((ln for ln in out.splitlines() if "mouli_exec_marker_84" in ln), "")
    t.ok("la línea incluye PID y PPID", len(re.findall(r"\b\d+\b", line)) >= 2, line)
    t.ok("Ctrl+C termina limpiamente", clean, "no terminó en 5 s tras SIGINT")
    t.ok("no deja programas BPF cargados", unloaded, "el número de programas cambió")


def _senders(secs):
    procs = {
        "udp4": subprocess.Popen([sys.executable, "-c", UDP_SENDER, "4", str(secs)]),
        "udp6": subprocess.Popen([sys.executable, "-c", UDP_SENDER, "6", str(secs)]),
        "tcp": subprocess.Popen([sys.executable, "-c", TCP_SENDER, str(secs)]),
    }
    return procs


def _lines_for(out, pid):
    return [ln for ln in out.splitlines() if re.search(rf"(^|\s){pid}(\s|$)", ln)]


@exercise("ex01", "bytes por proceso", path="pktwatch", weight=5, tools=("clang", "bpftool"))
def ex01(t):
    b, code = _build(t, "pktwatch")
    t.ok("filtro en el kernel con `const volatile`", "const volatile" in code, "no aparece `const volatile`")
    t.ok("usa BPF_CORE_READ (CO-RE)", "BPF_CORE_READ" in code, "no aparece BPF_CORE_READ")
    t.ok("engancha udpv6_sendmsg", "udpv6_sendmsg" in code, "sin udpv6_sendmsg no verás UDP sobre IPv6")
    t.ok("mapa per-CPU", "PERCPU" in code, "no aparece un mapa PERCPU")
    holder = {}

    def during():
        holder.update(_senders(5))
        return holder

    alive, out, err, clean, unloaded, _ = _run_for(t, [b, "-i", "1"], 4, during)
    for p in holder.values():
        t.defer(p.kill)
    t.require("arranca y carga los programas", alive, err[-1500:])
    tcp = _lines_for(out, holder["tcp"].pid)
    u4 = _lines_for(out, holder["udp4"].pid)
    u6 = _lines_for(out, holder["udp6"].pid)
    t.ok("detecta el emisor TCP", any("TCP" in ln for ln in tcp), "\n".join(tcp) or out[-600:])
    t.ok("detecta el emisor UDP/IPv4", any("UDP" in ln for ln in u4), "\n".join(u4) or out[-600:])
    t.ok("detecta el emisor UDP/IPv6", any("UDP" in ln for ln in u6), "\n".join(u6) or out[-600:])
    t.ok("muestra el nombre del proceso (python)", any("python" in ln for ln in tcp + u4 + u6), out[-600:])
    t.ok("Ctrl+C termina limpiamente", clean, "no terminó en 5 s")
    t.ok("no deja programas BPF cargados", unloaded, "el número de programas cambió")
    # Lanzamos los emisores primero para conocer el PID a filtrar.
    senders = _senders(6)
    for s in senders.values():
        t.defer(s.kill)
    alive, out, err, clean, unloaded, _ = _run_for(t, [b, "-i", "1", "-p", str(senders["tcp"].pid)], 3)
    t.ok("`-p PID` muestra ese proceso", bool(_lines_for(out, senders["tcp"].pid)), out[-600:])
    t.ok("`-p PID` oculta los demás", not _lines_for(out, senders["udp4"].pid), out[-600:])


@exercise("ex02", "paquetes (--packets)", path="pktwatch", weight=3, tools=("clang", "bpftool"))
def ex02(t):
    b, _ = _build(t, "pktwatch")
    holder = {}

    def during():
        holder.update(_senders(5))
        return holder

    alive, out, err, clean, unloaded, _ = _run_for(t, [b, "--packets", "-i", "1"], 4, during)
    for p in holder.values():
        t.defer(p.kill)
    t.require("`--packets` arranca", alive, err[-1500:])
    tcp_pid = holder["tcp"].pid if "tcp" in holder else -1
    t.ok("atribuye paquetes TCP al emisor", bool(_lines_for(out, tcp_pid)), out[-600:])
    t.ok("no deja programas BPF cargados", unloaded, "el número de programas cambió")
    t.doc("NOTES.md", 800, "problema de atribución (TSO/GSO, softirq, ACKs)")


@exercise("ex03", "verifier diary", path=".", weight=1)
def ex03(t):
    p = t.path("VERIFIER.md")
    if not os.path.isfile(p):
        p = t.path("pktwatch", "VERIFIER.md")
    t.require("VERIFIER.md entregado", os.path.isfile(p), "no se encuentra VERIFIER.md")
    txt = open(p, errors="replace").read()
    t.ok("documenta al menos 3 rechazos del verificador", len(re.findall(r"(?i)(invalid|R\d+ |unbounded|"
         r"back-edge|out of bounds|invalid mem access|!read_ok)", txt)) >= 3, "pocos logs del verificador")
    t.manual("el evaluado explica por qué el verificador rechaza cada caso")
