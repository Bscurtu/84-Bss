"""05 · ringdev — character device driver. Solo en VM y como root."""
import errno
import fcntl
import glob
import os
import re
import select
import signal
import subprocess
import time

from ..core import exercise, run
from ..kernel import (build_module, checkpatch, ensure_unloaded, guard, insmod, kernel_clean, loaded, mark,
                      modinfo_checks, modname, rmmod)

DEV = "/dev/ringdev"

EFAULT_HELPER = r"""
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>
int main(void)
{
    int fd = open("/dev/ringdev", O_RDWR | O_NONBLOCK);
    if (fd < 0) { perror("open"); return 10; }
    int bad = 0;
    errno = 0;
    if (write(fd, (void *)1, 16) != -1 || errno != EFAULT) bad |= 1;
    if (write(fd, "abcdefgh", 8) != 8) bad |= 2;
    errno = 0;
    if (read(fd, (void *)1, 8) != -1 || errno != EFAULT) bad |= 4;
    errno = 0;
    if (read(fd, (void *)0xffffffff81000000UL, 8) != -1 || errno != EFAULT) bad |= 8;
    printf("%d\n", bad);
    return bad;
}
"""


def _num(s):
    m = re.search(r"\d+", s)
    return int(m.group(0)) if m else None


def _wait_dev(timeout=5):
    subprocess.run(["udevadm", "settle"], capture_output=True)
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if os.path.exists(DEV):
            return True
        time.sleep(0.1)
    return False


def _open(flags=os.O_RDWR | os.O_NONBLOCK):
    return os.open(DEV, flags)


def _drain(fd):
    total = b""
    while True:
        try:
            chunk = os.read(fd, 65536)
        except BlockingIOError:
            return total
        if not chunk:
            return total
        total += chunk


class Ctx:
    def __init__(self, t):
        self.t = t
        self.drv = t.path("driver")
        self.tools = t.path("tools")
        self.ko = None
        self.name = None
        self.rdctl = os.path.join(self.tools, "rdctl")

    def setup(self):
        t = self.t
        guard(t)
        self.ko = build_module(t, self.drv)[0]
        self.name = modname(self.ko)
        ensure_unloaded(self.name)
        t.files_exist("include/ringdev.h", "tools/Makefile")
        p = t.run(["make", "-C", self.tools], cwd=self.tools, timeout=180, merge=True)
        t.require("las herramientas de user space compilan", p.rc == 0, p.stdout[-2000:])
        for tool in ("rdctl", "rdstress", "rdpoll"):
            t.ok(f"tools/{tool}", os.access(os.path.join(self.tools, tool), os.X_OK), "no existe")

    def load(self, *params):
        ensure_unloaded(self.name)
        p = insmod(self.t, self.ko, *params)
        if p.rc != 0:
            self.t.fail("insmod " + " ".join(params), p.stderr)
        self.t.defer(lambda: ensure_unloaded(self.name))
        self.t.require(f"aparece {DEV}", _wait_dev(), "udev no ha creado el nodo")

    def ctl(self, *args):
        return self.t.run([self.rdctl, *args], timeout=10)


@exercise("ex00", "registro y parámetros", weight=2)
def ex00(t):
    c = Ctx(t)
    c.setup()
    modinfo_checks(t, c.ko)
    checkpatch(t, glob.glob(os.path.join(c.drv, "*.c")))
    t.ok("regla de udev entregada", os.path.isfile(t.path("tools", "99-ringdev.rules")), "falta tools/99-ringdev.rules")
    m = mark()
    for bad in ("bufsize=10", "bufsize=63", "bufsize=2000000"):
        p = insmod(t, c.ko, bad)
        t.ok(f"{bad} rechazado", p.rc != 0 and not loaded(c.name), p.stderr)
        ensure_unloaded(c.name)
    c.load()
    t.ok("`rdctl size` = 4096 por defecto", _num(c.ctl("size").stdout) == 4096, c.ctl("size").stdout)
    fd = _open()
    p = rmmod(t, c.name)
    t.ok("rmmod rechazado con el dispositivo abierto", p.rc != 0 and loaded(c.name), "¡se descargó!")
    os.close(fd)
    t.expect("rmmod tras cerrar", rmmod(t, c.name), rc=0)
    t.ok(f"{DEV} desaparece al descargar", not os.path.exists(DEV) or not _wait_dev(0.1), "sigue existiendo")
    kernel_clean(t, m)


@exercise("ex01", "lectura y escritura", weight=4)
def ex01(t):
    c = Ctx(t)
    c.setup()
    m = mark()
    c.load()
    fd = _open()
    t.defer(lambda: os.close(fd))
    os.write(fd, b"hola\n")
    t.ok("escribir y leer", _drain(fd) == b"hola\n", "contenido distinto")
    try:
        os.read(fd, 10)
        t.ko("read vacío con O_NONBLOCK → EAGAIN", "no devolvió EAGAIN")
    except BlockingIOError:
        t.ok("read vacío con O_NONBLOCK → EAGAIN", True)
    total = 0
    while True:
        try:
            n = os.write(fd, b"z" * 1000)
        except BlockingIOError:
            break
        total += n
        if total > 10000:
            break
    t.ok("llenado con O_NONBLOCK hasta EAGAIN: 4096 bytes", total == 4096, f"se escribieron {total}")
    t.ok("`rdctl used` = 4096", _num(c.ctl("used").stdout) == 4096, c.ctl("used").stdout)
    t.expect("`rdctl clear`", c.ctl("clear"), rc=0)
    t.ok("buffer vacío tras clear", _num(c.ctl("used").stdout) == 0, c.ctl("used").stdout)
    os.write(fd, b"a" * 4000)
    try:
        os.write(fd, b"b" * 200)
        t.ko("escritura ≤ 256 bytes que no cabe → EAGAIN (atómica)", "se escribió parcialmente")
    except BlockingIOError:
        t.ok("escritura ≤ 256 bytes que no cabe → EAGAIN (atómica)", True)
    try:
        n = os.write(fd, b"c" * 1000)
    except BlockingIOError:
        n = -1
    t.ok("escritura grande que no cabe → parcial (96 bytes)", n == 96, f"devolvió {n}")
    data = _drain(fd)
    t.ok("los datos salen en orden (FIFO)", data == b"a" * 4000 + b"c" * 96, f"{len(data)} bytes")
    p = subprocess.Popen(["cat", DEV], stdout=subprocess.PIPE)
    t.defer(lambda: p.kill())
    time.sleep(0.4)
    t.ok("cat bloquea con el buffer vacío", p.poll() is None, "cat terminó")
    os.write(fd, b"despierta\n")
    r, _, _ = select.select([p.stdout], [], [], 2)
    line = p.stdout.readline() if r else b""
    t.ok("el lector bloqueado despierta al escribir", line == b"despierta\n", repr(line))
    t0 = time.monotonic()
    p.send_signal(signal.SIGINT)
    try:
        p.wait(2)
    except subprocess.TimeoutExpired:
        pass
    t.ok("una señal interrumpe la lectura bloqueada", p.poll() is not None and time.monotonic() - t0 < 2,
         "cat sigue bloqueado tras SIGINT")
    os.write(fd, b"x" * 4096)
    dd = subprocess.Popen(["dd", f"of={DEV}", "bs=1000", "count=20", "if=/dev/zero"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t.defer(lambda: dd.kill())
    time.sleep(0.5)
    t.ok("el escritor bloquea con el buffer lleno", dd.poll() is None, "dd terminó sin bloquear")
    got = 0
    end = time.monotonic() + 10
    while got < 24096 and time.monotonic() < end:
        got += len(_drain(fd))
        time.sleep(0.01)
    try:
        dd.wait(3)
    except subprocess.TimeoutExpired:
        pass
    t.ok("los lectores desbloquean al escritor", dd.poll() == 0 and got == 24096, f"leídos {got}, dd rc={dd.poll()}")
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        t.ko("lseek no permitido", "lseek no falló")
    except OSError as e:
        t.ok("lseek no permitido (ESPIPE)", e.errno == errno.ESPIPE, os.strerror(e.errno))
    try:
        fcntl.ioctl(fd, 0x6B00DEAD, 0)
        t.ko("ioctl desconocido → ENOTTY", "no falló")
    except OSError as e:
        t.ok("ioctl desconocido → ENOTTY", e.errno == errno.ENOTTY, os.strerror(e.errno))
    src = t.tmpfile("efault.c", EFAULT_HELPER)
    exe = os.path.join(t.tmp, "efault")
    run(["cc", "-o", exe, src], timeout=60)
    _drain(fd)
    p = t.run([exe])
    t.expect("punteros inválidos de user space → EFAULT (sin oops)", p, rc=0)
    kernel_clean(t, m)


@exercise("ex02", "poll e ioctl", weight=3)
def ex02(t):
    c = Ctx(t)
    c.setup()
    m = mark()
    c.load()
    fd = _open()
    t.defer(lambda: os.close(fd))
    po = select.poll()
    po.register(fd, select.POLLIN | select.POLLOUT)

    def ev():
        return dict(po.poll(200)).get(fd, 0)

    e = ev()
    t.ok("vacío: POLLOUT y no POLLIN", e & select.POLLOUT and not e & select.POLLIN, hex(e))
    os.write(fd, b"q" * 10)
    e = ev()
    t.ok("con datos: POLLIN y POLLOUT", e & select.POLLIN and e & select.POLLOUT, hex(e))
    os.write(fd, b"q" * 4086)
    e = ev()
    t.ok("lleno: POLLIN y no POLLOUT", e & select.POLLIN and not e & select.POLLOUT, hex(e))
    _drain(fd)
    t.expect("`rdctl resize 8192`", c.ctl("resize", "8192"), rc=0)
    t.ok("`rdctl size` = 8192", _num(c.ctl("size").stdout) == 8192, c.ctl("size").stdout)
    os.write(fd, b"r" * 6000)
    p = c.ctl("resize", "4096")
    t.ok("resize más pequeño que los datos → error (EBUSY)", p.rc != 0, p.stdout + p.stderr)
    t.expect("resize que conserva los datos", c.ctl("resize", "16384"), rc=0)
    t.ok("los datos sobreviven al resize", _drain(fd) == b"r" * 6000, "datos perdidos o alterados")
    p = t.run(["setpriv", "--reuid=65534", "--regid=65534", "--clear-groups", c.rdctl, "resize", "4096"])
    t.ok("resize sin CAP_SYS_ADMIN → rechazado", p.rc != 0, "un usuario sin privilegios pudo redimensionar")
    rp = subprocess.Popen([os.path.join(c.tools, "rdpoll")], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    t.defer(lambda: rp.kill())
    time.sleep(0.3)
    os.write(fd, b"desde-dev\n")
    rp.stdin.write(b"desde-stdin\n")
    rp.stdin.flush()
    time.sleep(0.6)
    rp.stdin.close()
    try:
        out = rp.communicate(timeout=3)[0]
    except subprocess.TimeoutExpired:
        rp.kill()
        out = rp.communicate()[0]
    t.ok("rdpoll atiende al dispositivo y a stdin a la vez", b"desde-dev" in out and b"desde-stdin" in out,
         out.decode(errors="replace"))
    kernel_clean(t, m)


@exercise("ex03", "concurrencia (rdstress)", weight=5)
def ex03(t):
    c = Ctx(t)
    c.setup()
    m = mark()
    c.load()
    stress = os.path.join(c.tools, "rdstress")
    secs = os.environ.get("MOULI_STRESS_SECS", "20")
    p = t.run([stress, "-w", "8", "-r", "8", "-s", secs], timeout=int(secs) + 60)
    t.expect(f"rdstress -w 8 -r 8 -s {secs}", p, rc=0)
    t.ok("… informa 0 corruptos, perdidos y duplicados", p.rc == 0 and not p.timed_out, p.stdout[-800:])
    c.ctl("clear")
    stop = time.monotonic() + int(secs)
    st = subprocess.Popen([stress, "-w", "4", "-r", "4", "-s", secs], stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT)
    t.defer(lambda: st.kill())
    sizes = ["8192", "65536", "16384", "131072"]
    i = 0
    while time.monotonic() < stop:
        subprocess.run([c.rdctl, "resize", sizes[i % len(sizes)]], capture_output=True)
        i += 1
        time.sleep(0.05)
    try:
        out = st.communicate(timeout=60)[0]
    except subprocess.TimeoutExpired:
        st.kill()
        out = st.communicate()[0]
    t.ok(f"rdstress con {i} resizes concurrentes", st.returncode == 0, out.decode(errors="replace")[-800:])
    kernel_clean(t, m, "log del kernel limpio (sin KASAN, lockdep ni warnings)")
    t.manual("si el kernel no tiene KASAN y lockdep, repetir en el kernel de depuración")
