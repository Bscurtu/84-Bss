"""Sesiones en un pseudoterminal real para probar señales de teclado y job control.

Ctrl+C, Ctrl+Z y Ctrl+\\ solo generan señales a través de la disciplina de línea de
una terminal, así que hay que lanzar el programa en un PTY, no con pipes.
"""
import errno
import os
import pty
import select
import signal
import time

CTRL_C, CTRL_Z, CTRL_D, CTRL_BSL = b"\x03", b"\x1a", b"\x04", b"\x1c"


class PtySession:
    def __init__(self, argv, cwd=None, env=None, cols=120):
        env = dict(env or os.environ)
        env.setdefault("TERM", "xterm")
        self.pid, self.fd = pty.fork()
        if self.pid == 0:                       # hijo: ya es líder de sesión con el PTY como terminal
            try:
                if cwd:
                    os.chdir(cwd)
                os.execvpe(argv[0], argv, env)
            finally:
                os._exit(127)
        self.buf = b""
        self.status = None

    def send(self, data):
        if isinstance(data, str):
            data = data.encode()
        os.write(self.fd, data)
        if data in (CTRL_C, CTRL_Z, CTRL_D, CTRL_BSL):
            # Las teclas de control vacían la cola de entrada de la terminal: si escribimos el
            # siguiente comando demasiado pronto, se pierde o lo lee el proceso que va a morir.
            time.sleep(0.4)

    def line(self, s):
        self.send(s + "\r")

    def _read(self, timeout):
        r, _, _ = select.select([self.fd], [], [], timeout)
        if not r:
            return False
        try:
            chunk = os.read(self.fd, 65536)
        except OSError as e:
            if e.errno == errno.EIO:            # el otro extremo se cerró
                return None
            raise
        if not chunk:
            return None
        self.buf += chunk
        return True

    def expect(self, needle, timeout=5.0):
        """Espera a que `needle` aparezca en la salida. Devuelve True/False."""
        if isinstance(needle, str):
            needle = needle.encode()
        end = time.monotonic() + timeout
        while needle not in self.buf:
            left = end - time.monotonic()
            if left <= 0:
                return False
            if self._read(left) is None:
                return needle in self.buf
        return True

    def consume(self):
        out, self.buf = self.buf, b""
        return out

    def drain(self, t=0.3):
        end = time.monotonic() + t
        while time.monotonic() < end:
            if self._read(max(0, end - time.monotonic())) is None:
                break
        return self.buf

    def alive(self):
        if self.status is not None:
            return False
        pid, st = os.waitpid(self.pid, os.WNOHANG)
        if pid == 0:
            return True
        self.status = st
        return False

    def wait(self, timeout=5.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.drain(0.05)
            if not self.alive():
                return self.exitcode()
        return None

    def exitcode(self):
        if self.status is None:
            return None
        if os.WIFEXITED(self.status):
            return os.WEXITSTATUS(self.status)
        return -os.WTERMSIG(self.status)

    def close(self):
        if self.alive():
            try:
                os.killpg(os.getpgid(self.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            try:
                os.kill(self.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                os.waitpid(self.pid, 0)
            except ChildProcessError:
                pass
        try:
            os.close(self.fd)
        except OSError:
            pass

    def text(self):
        return self.buf.decode(errors="replace")


def children(pid):
    """PIDs hijos directos de `pid` y su estado (de /proc)."""
    out = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open(f"/proc/{d}/stat") as f:
                s = f.read()
        except OSError:
            continue
        rest = s[s.rfind(")") + 2:].split()
        if int(rest[1]) == pid:
            out.append((int(d), rest[0]))
    return out
