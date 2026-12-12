"""07 · rhttpd — servidor HTTP/1.1 en Rust."""
import os
import re
import signal
import socket
import subprocess
import threading
import time

from ..core import exercise

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

ALLOWED_DEPS = {"signal-hook"}


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _www(t):
    t.tmpfile("www/index.html", "<h1>84 Bss</h1>\n")
    t.tmpfile("www/estilo.css", "body{color:teal}\n")
    t.tmpfile("www/app.js", "console.log(84)\n")
    t.tmpfile("www/datos.json", '{"a":1}\n')
    t.tmpfile("www/con espacio.txt", "espacio\n")
    t.tmpfile("www/sub/index.html", "sub\n")
    os.makedirs(os.path.join(t.tmp, "www", "sinindex"), exist_ok=True)
    t.tmpfile("www/grande.bin", os.urandom(1 << 20) * 64)
    t.tmpfile("secreto.txt", "NO-DEBERIAS-VER-ESTO\n")
    return os.path.join(t.tmp, "www")


class Server:
    def __init__(self, t, binary, threads=4):
        self.port = _free_port()
        self.root = _www(t)
        self.p = subprocess.Popen([binary, "--root", self.root, "--port", str(self.port),
                                   "--threads", str(threads)],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, cwd=t.tmp)
        t.defer(self.kill)
        end = time.monotonic() + 8
        self.up = False
        while time.monotonic() < end and self.p.poll() is None:
            try:
                socket.create_connection(("127.0.0.1", self.port), 0.2).close()
                self.up = True
                break
            except OSError:
                time.sleep(0.1)

    def alive(self):
        return self.p.poll() is None

    def kill(self):
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait()

    def raw(self, data, timeout=3, chunks=None, delay=0.0, half_close=True):
        """Envía bytes en crudo y devuelve todo lo recibido hasta que el servidor cierra o hay timeout."""
        s = socket.create_connection(("127.0.0.1", self.port), timeout)
        s.settimeout(timeout)
        try:
            if chunks:
                for i in range(0, len(data), chunks):
                    s.sendall(data[i:i + chunks])
                    time.sleep(delay)
            else:
                s.sendall(data)
            if half_close:
                s.shutdown(socket.SHUT_WR)
            buf = b""
            while True:
                try:
                    chunk = s.recv(65536)
                except (socket.timeout, ConnectionResetError):
                    break
                if not chunk:
                    break
                buf += chunk
            return buf
        finally:
            s.close()

    def get(self, path, method="GET", version="HTTP/1.1", headers="Host: x\r\nConnection: close\r\n"):
        return self.raw(f"{method} {path} {version}\r\n{headers}\r\n".encode())


def status(resp):
    m = re.match(rb"HTTP/1\.[01] (\d{3})", resp)
    return int(m.group(1)) if m else None


def header(resp, name):
    head = resp.split(b"\r\n\r\n", 1)[0].decode(errors="replace")
    m = re.search(rf"^{name}:\s*(.+?)\s*$", head, re.M | re.I)
    return m.group(1) if m else None


def body(resp):
    return resp.split(b"\r\n\r\n", 1)[1] if b"\r\n\r\n" in resp else b""


def _build(t):
    t.need_tool("cargo")
    t.files_exist("Cargo.toml")
    p = t.run(["cargo", "build", "--release"], cwd=t.dir, timeout=900, merge=True)
    if p.rc != 0:
        t.fail("cargo build --release", p.stdout[-3000:])
    t.ok("cargo build --release", True)
    b = t.path("target", "release", "rhttpd")
    t.require("genera target/release/rhttpd", os.access(b, os.X_OK), "no existe el binario")
    return b


@exercise("ex00", "calidad del código", weight=2, tools=("cargo",))
def ex00(t):
    _build(t)
    p = t.run(["cargo", "fmt", "--check"], cwd=t.dir, timeout=120)
    t.ok("cargo fmt --check", p.rc == 0, p.stdout[-1500:] + p.stderr[-500:])
    p = t.run(["cargo", "clippy", "--all-targets", "--", "-D", "warnings"], cwd=t.dir, timeout=900, merge=True)
    t.ok("cargo clippy -D warnings", p.rc == 0, p.stdout[-2500:])
    p = t.run(["cargo", "test", "--release"], cwd=t.dir, timeout=900, merge=True)
    t.ok("cargo test", p.rc == 0, p.stdout[-2500:])
    n = sum(int(x) for x in re.findall(r"test result: \w+\. (\d+) passed", p.stdout))
    t.ok("al menos 40 tests", n >= 40, f"{n} tests")
    roots = [t.path("src", f) for f in ("main.rs", "lib.rs") if os.path.isfile(t.path("src", f))]
    t.ok("#![forbid(unsafe_code)] en la raíz del crate",
         any("#![forbid(unsafe_code)]" in open(r).read() for r in roots), "no aparece")
    unsafe = []
    for dp, _, fs in os.walk(t.path("src")):
        for f in fs:
            if f.endswith(".rs") and re.search(r"\bunsafe\b(?!_code)", open(os.path.join(dp, f)).read()):
                unsafe.append(f)
    t.ok("sin bloques `unsafe`", not unsafe, ", ".join(unsafe))
    deps = set()
    txt = open(t.path("Cargo.toml"), "rb").read()
    if tomllib:
        deps = set(tomllib.loads(txt.decode()).get("dependencies", {}).keys())
    else:
        sec = re.search(rb"\[dependencies\](.*?)(\n\[|\Z)", txt, re.S)
        deps = set(re.findall(r"^([\w-]+)\s*=", sec.group(1).decode(), re.M)) if sec else set()
    t.ok("dependencias permitidas (solo signal-hook)", deps <= ALLOWED_DEPS, ", ".join(sorted(deps - ALLOWED_DEPS)))
    unwraps = []
    for dp, _, fs in os.walk(t.path("src")):
        for f in fs:
            if f.endswith(".rs"):
                src = open(os.path.join(dp, f)).read().split("#[cfg(test)]")[0]
                unwraps += [f"{f}: {ln.strip()}" for ln in src.splitlines() if re.search(r"\.(unwrap|expect)\(", ln)]
    t.ok("pocos unwrap/expect fuera de los tests (≤ 5)", len(unwraps) <= 5, "\n".join(unwraps[:20]))
    t.manual("cada unwrap/expect restante está justificado")


@exercise("ex01", "HTTP básico", weight=4, tools=("cargo",))
def ex01(t):
    b = _build(t)
    s = Server(t, b)
    t.require("el servidor arranca y escucha", s.up, s.p.stderr.read(2000).decode(errors="replace") if s.p.poll() is not None else "no responde")
    r = s.get("/")
    t.ok("GET / → 200 + index.html", status(r) == 200 and body(r) == b"<h1>84 Bss</h1>\n", r[:400])
    t.ok("Content-Type text/html", (header(r, "Content-Type") or "").startswith("text/html"), header(r, "Content-Type"))
    t.ok("Content-Length correcto", header(r, "Content-Length") == "16", header(r, "Content-Length"))
    t.ok("cabecera Date", header(r, "Date") is not None, r[:300])
    for path, ctype in (("/estilo.css", "text/css"), ("/app.js", "javascript"), ("/datos.json", "application/json")):
        r = s.get(path)
        t.ok(f"Content-Type de {path}", status(r) == 200 and ctype in (header(r, "Content-Type") or ""),
             header(r, "Content-Type"))
    r = s.get("/", method="HEAD")
    t.ok("HEAD: cabeceras sin cuerpo", status(r) == 200 and body(r) == b"" and header(r, "Content-Length") == "16",
         r[:300])
    r = s.get("/", method="POST")
    t.ok("POST → 405 con Allow", status(r) == 405 and header(r, "Allow") is not None, r[:300])
    t.ok("inexistente → 404", status(s.get("/no-existe-84")) == 404)
    t.ok("directorio con index.html", status(s.get("/sub/")) == 200)
    t.ok("directorio sin index → 403", status(s.get("/sinindex/")) == 403)
    r = s.get("/con%20espacio.txt")
    t.ok("percent-encoding en la ruta", status(r) == 200 and body(r) == b"espacio\n", r[:300])
    t.ok("byte nulo en la ruta → 400", status(s.get("/index.html%00.txt")) in (400, 404))
    t.ok("HTTP/1.1 sin Host → 400", status(s.get("/", headers="Connection: close\r\n")) == 400)
    t.ok("HTTP/1.0 sin Host → 200", status(s.get("/", version="HTTP/1.0", headers="")) == 200)
    t.ok("HTTP/2.0 → 505", status(s.get("/", version="HTTP/2.0")) == 505)
    t.ok("línea de petición > 8 KiB → 414", status(s.get("/" + "a" * 9000)) == 414)
    many = "".join(f"X-H{i}: v\r\n" for i in range(100))
    t.ok("100 cabeceras → 431", status(s.get("/", headers="Host: x\r\n" + many)) == 431)
    t.ok("petición malformada → 400", status(s.raw(b"ESTO NO ES HTTP\r\n\r\n")) == 400)
    t.ok("el servidor sigue vivo", s.alive())


@exercise("ex02", "seguridad: path traversal", weight=3, tools=("cargo",))
def ex02(t):
    b = _build(t)
    s = Server(t, b)
    t.require("el servidor arranca", s.up)
    attacks = ["/../secreto.txt", "/../../../../etc/passwd", "/%2e%2e/secreto.txt", "/%2e%2e%2fsecreto.txt",
               "/sub/../../secreto.txt", "/..%2f..%2fetc%2fpasswd", "//etc/passwd", "/sub/%2e%2e/%2e%2e/secreto.txt",
               "/.%2e/secreto.txt"]
    for a in attacks:
        r = s.get(a)
        leaked = b"NO-DEBERIAS-VER-ESTO" in r or b"root:" in r
        t.ok(f"traversal {a}", not leaked and status(r) in (400, 403, 404), r[:200])
    link = os.path.join(s.root, "atajo")
    os.symlink("/etc", link)
    r = s.get("/atajo/passwd")
    t.ok("enlace simbólico que sale de la raíz", b"root:" not in r and status(r) in (403, 404), r[:200])
    t.ok("el servidor sigue vivo", s.alive())


@exercise("ex03", "conexiones y robustez", weight=4, tools=("cargo",))
def ex03(t):
    b = _build(t)
    s = Server(t, b)
    t.require("el servidor arranca", s.up)
    two = b"GET / HTTP/1.1\r\nHost: x\r\n\r\nGET /estilo.css HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n"
    r = s.raw(two)
    t.ok("pipelining: dos respuestas en orden", r.count(b"HTTP/1.1 200") == 2 and r.find(b"84 Bss") < r.find(b"teal"),
         r[:600])
    r = s.raw(b"GET / HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n", chunks=1, delay=0.002)
    t.ok("petición fragmentada byte a byte", status(r) == 200, r[:200])
    sk = socket.create_connection(("127.0.0.1", s.port), 3)
    sk.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
    time.sleep(0.3)
    first = sk.recv(65536)
    sk.sendall(b"GET /app.js HTTP/1.1\r\nHost: x\r\n\r\n")
    time.sleep(0.3)
    second = sk.recv(65536)
    sk.close()
    t.ok("keep-alive en HTTP/1.1", status(first) == 200 and status(second) == 200, f"{first[:80]!r} / {second[:80]!r}")
    for size in (100_000, 2_000_000):
        try:
            s.raw(os.urandom(size), timeout=3)
        except OSError:
            pass
    t.ok("basura aleatoria no tumba el servidor", s.alive() and status(s.get("/")) == 200)
    results = []

    def worker():
        try:
            results.append(status(s.get("/")))
        except OSError:
            results.append(None)

    ths = [threading.Thread(target=worker) for _ in range(100)]
    for th in ths:
        th.start()
    for th in ths:
        th.join(20)
    t.ok("100 clientes concurrentes", results.count(200) + results.count(503) == 100 and results.count(200) > 50,
         f"200: {results.count(200)}, 503: {results.count(503)}, fallos: {results.count(None)}")
    rss = []

    def big():
        s.raw(b"GET /grande.bin HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n", timeout=30)

    ths = [threading.Thread(target=big) for _ in range(4)]
    for th in ths:
        th.start()
    while any(th.is_alive() for th in ths):
        try:
            with open(f"/proc/{s.p.pid}/status") as f:
                m = re.search(r"VmRSS:\s+(\d+)", f.read())
                rss.append(int(m.group(1)) if m else 0)
        except OSError:
            break
        time.sleep(0.1)
    peak = max(rss or [0]) // 1024
    t.ok("4 descargas de 64 MiB con memoria acotada (< 64 MiB RSS)", peak < 64, f"pico de {peak} MiB")
    if os.environ.get("MOULI_FAST"):
        t.warn("slowloris", "omitido por MOULI_FAST")
    else:
        sk = socket.create_connection(("127.0.0.1", s.port), 20)
        sk.sendall(b"GET / HTTP/1.1\r\n")
        t0 = time.monotonic()
        closed = False
        try:
            sk.settimeout(16)
            while time.monotonic() - t0 < 16:
                sk.sendall(b"X-a: b\r\n")
                time.sleep(4)
                sk.settimeout(0.01)
                try:
                    if sk.recv(4096) == b"":
                        closed = True
                        break
                except socket.timeout:
                    pass
        except (BrokenPipeError, ConnectionResetError):
            closed = True
        sk.close()
        t.ok("slowloris: conexión cerrada por timeout (≈ 10 s)", closed, "la conexión siguió abierta 16 s")
    loader = threading.Thread(target=lambda: [worker() for _ in range(200)])
    loader.start()
    time.sleep(0.3)
    t0 = time.monotonic()
    s.p.send_signal(signal.SIGINT)
    try:
        rc = s.p.wait(6)
    except subprocess.TimeoutExpired:
        rc = None
    loader.join(20)
    t.ok("Ctrl+C bajo carga: apagado ordenado con código 0 en < 5 s", rc == 0 and time.monotonic() - t0 < 5.5,
         f"rc={rc}")
    t.manual("BENCH.md: cifras de wrk/oha y análisis del cuello de botella")
