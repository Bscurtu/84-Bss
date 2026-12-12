"""02 · procs — procesos, pipes y señales."""
import os
import signal
import subprocess
import time

from ..core import exercise
from ..pty_session import CTRL_C, CTRL_D, CTRL_Z, PtySession, children

EXEC_PATH = ["system", "popen", "execvp", "execlp", "execvpe", "posix_spawnp", "wordexp"]


@exercise("ex00", "family", path="ex00")
def ex00(t):
    t.makefile_flags()
    b = t.make(binary="family")
    p = t.run([b, "3"], timeout=10)
    t.expect("`family 3` termina con rc 0", p, rc=0)
    t.ok("espera a los hijos (dura unos 3 s)", 2.5 < p.elapsed < 6, f"duró {p.elapsed:.1f}s")
    t.ok("una línea por hijo y una por terminación (≥ 6 líneas)", len(p.stdout.strip().splitlines()) >= 6,
         p.stdout)


@exercise("ex01", "run", path="ex01", weight=2)
def ex01(t):
    t.makefile_flags()
    b = t.make(binary="run")
    t.forbidden(b, EXEC_PATH)
    t.expect("`run true` → 0", t.run([b, "true"]), rc=0)

    t.expect("`run sh -c 'exit 42'` → 42", t.run([b, "sh", "-c", "exit 42"]), rc=42)
    t.expect("argumentos y stdout del hijo", t.run([b, "echo", "a", "b c"]), out_contains="a b c", rc=0)
    noexec = t.tmpfile("noexec.sh", "#!/bin/sh\necho no\n", 0o644)
    t.expect("sin permisos de ejecución → 126", t.run([b, noexec]), rc=126)
    rel = t.tmpfile("bin/miprog", "#!/bin/sh\necho relativo\n", 0o755)
    t.expect("ruta relativa con /", t.run([b, "./bin/miprog"]), out_contains="relativo", rc=0)
    env = dict(os.environ, PATH=os.path.dirname(rel) + ":/usr/bin:/bin")
    t.expect("resolución por PATH propio", t.run([b, "miprog"], env=env), out_contains="relativo", rc=0)
    env = dict(os.environ, PATH="/nada:/tampoco")
    t.expect("PATH sin el comando → 127", t.run([b, "ls"], env=env), rc=127)
    p = t.run([b, "sh", "-c", "kill -9 $$"])
    t.expect("muerte por SIGKILL → 137", p, rc=137)
    t.ok("informa de la señal 9", "9" in p.stdout + p.stderr and "ill" in (p.stdout + p.stderr), p.stdout + p.stderr)
    p = t.run([b, "sh", "-c", "kill -SEGV $$"])
    t.expect("muerte por SIGSEGV → 139", p, rc=139)
    t.valgrind("run false", [b, "false"])


@exercise("ex02", "pipeline", path="ex02", weight=3)
def ex02(t):
    t.makefile_flags()
    b = t.make(binary="pipeline")
    t.forbidden(b, EXEC_PATH)
    f = t.tmpfile("datos", "".join(f"{i % 7} linea\n" for i in range(5000)))
    ref = subprocess.run(f"cat {f} | sort | uniq -c | sort -rn", shell=True, capture_output=True).stdout
    t.expect("pipeline de 4", t.run([b, f"cat {f}", "sort", "uniq -c", "sort -rn"]), out=ref, rc=0)
    t.expect("un solo comando", t.run([b, "echo hola"]), out="hola\n", rc=0)
    p = t.run([b, "yes", "head -n 1"], timeout=5)
    t.expect("`yes | head -n 1` termina", p, out="y\n")
    p = t.run(f"'{b}' 'cat /dev/urandom' 'head -c 10000000' 'wc -c'", shell=True, timeout=15)
    t.ok("10 MB a través de 3 procesos", p.stdout.strip() == "10000000", p.stdout + p.stderr)
    p = t.run([b] + ["echo hola"] + ["cat"] * 300, timeout=20)
    t.expect("301 procesos encadenados", p, out="hola\n", rc=0)
    p = t.run([b, "ls /proc/self/fd"])
    fds = p.stdout.split()
    t.ok("el hijo no hereda fds de más", len(fds) <= 4, "fds abiertos en el hijo: " + " ".join(fds))
    p = t.run([b, "echo a", "cat", "ls /proc/self/fd"])
    fds = p.stdout.split()
    t.ok("último de 3 sin extremos de pipe sobrantes", len(fds) <= 4, " ".join(fds))
    t.expect("estado del último: `true | false` → 1", t.run([b, "true", "false"]), rc=1)
    t.expect("estado del último: `false | true` → 0", t.run([b, "false", "true"]), rc=0)
    t.expect("comando inexistente en medio", t.run([b, "echo x", "noexiste_84", "cat"]), rc=0)
    p = t.run(f"'{b}' 'head -c 300000 /dev/zero' 'wc -c'", shell=True, timeout=5)
    t.ok("más de 64 KiB por el pipe sin bloquearse", p.stdout.strip() == "300000" and not p.timed_out,
         p.stdout)
    t.valgrind("pipeline 3", [b, "echo hola", "cat", "wc -l"])


def _zombies(pid):
    return [c for c, st in children(pid) if st == "Z"]


@exercise("ex03", "sigtour", path="ex03", weight=3)
def ex03(t):
    t.makefile_flags()
    b = t.make(binary="sigtour")
    p = subprocess.Popen([b], stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=t.tmp)
    t.defer(lambda: p.kill())
    time.sleep(0.5)
    t.require("arranca y sigue vivo", p.poll() is None, "terminó al arrancar")
    p.send_signal(signal.SIGINT)
    time.sleep(0.3)
    t.ok("sobrevive a un SIGINT", p.poll() is None, "murió con un SIGINT")
    for _ in range(300):
        p.send_signal(signal.SIGUSR1)
    time.sleep(0.5)
    t.ok("sobrevive a una ráfaga de 300 SIGUSR1", p.poll() is None, "murió")
    time.sleep(2.5)
    p.send_signal(signal.SIGINT)
    time.sleep(0.2)
    t.ok("2 SIGINT separados más de 2 s no lo terminan", p.poll() is None, "terminó")
    time.sleep(8)
    t.ok("lanza hijos y no deja zombis (tras 11 s)", p.poll() is None and not _zombies(p.pid),
         f"zombis: {_zombies(p.pid)}")
    for _ in range(3):
        p.send_signal(signal.SIGINT)
        time.sleep(0.1)
    try:
        p.wait(3)
    except subprocess.TimeoutExpired:
        pass
    t.ok("3 SIGINT en menos de 2 s lo terminan", p.poll() is not None, "sigue vivo")
    out = p.stdout.read().decode(errors="replace")
    t.ok("imprime los contadores con SIGUSR1", "interrump" in out.lower() or out.strip(), out[-300:])
    q = subprocess.Popen([b], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=t.tmp)
    t.defer(lambda: q.kill())
    time.sleep(0.5)
    q.send_signal(signal.SIGTERM)
    try:
        rc = q.wait(3)
    except subprocess.TimeoutExpired:
        rc = None
    t.ok("SIGTERM: salida limpia con código 0", rc == 0, f"rc={rc}")
    t.doc("NOTES.md", 800, "async-signal-safety, SA_RESTART y sigsuspend")


@exercise("ex04", "pgdemo", path="ex04", weight=3)
def ex04(t):
    t.makefile_flags()
    b = t.make(binary="pgdemo")
    s = PtySession([b, "cat"], cwd=t.tmp)
    t.defer(s.close)
    s.line("eco1")
    t.ok("`pgdemo cat` funciona en una terminal", s.expect("eco1\r\neco1", 3), s.text())
    s.send(CTRL_Z)
    time.sleep(0.5)
    t.ok("Ctrl+Z detiene a cat pero pgdemo sigue vivo", s.alive(), s.text())
    cats = [c for c, st in children(s.pid) if st == "T"]
    t.ok("el hijo está en estado detenido (T)", bool(cats), str(children(s.pid)))
    s.consume()
    s.line("")
    time.sleep(0.4)
    s.line("eco2")
    t.ok("Enter reanuda el hijo con la terminal", s.expect("eco2\r\neco2", 3), s.text())
    s.send(CTRL_D)
    rc = s.wait(3)
    s2 = PtySession([b, "sleep", "30"], cwd=t.tmp)
    t.defer(s2.close)
    time.sleep(0.5)
    s2.send(CTRL_C)
    rc = s2.wait(3)
    t.ok("Ctrl+C mata al hijo; pgdemo sale con 130", rc == 130, f"rc={rc}")
    t.doc("NOTES.md", 500, "sesión, terminal de control y foreground group")
