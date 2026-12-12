"""Utilidades para evaluar módulos del kernel con seguridad (solo dentro de una VM)."""
import glob
import os
import re
import time
import uuid

from .core import Skip, have, run

BAD_KERNEL = re.compile(r"(BUG:|WARNING:|Oops|general protection fault|KASAN|UBSAN|"
                        r"possible circular locking|possible recursive locking|"
                        r"inconsistent lock state|unreferenced object|Call Trace:)")


def guard(t):
    """Se niega a cargar módulos fuera de una VM salvo que se pase --allow-host."""
    if os.geteuid() != 0:
        raise Skip("requiere root (sudo)")
    if getattr(t.opts, "allow_host", False):
        return
    virt = run(["systemd-detect-virt"], timeout=5).stdout.strip() if have("systemd-detect-virt") else ""
    if virt in ("", "none"):
        raise Skip("no parece una máquina virtual: usa una VM o pasa --allow-host bajo tu responsabilidad")


def kdir():
    return os.environ.get("KDIR", f"/lib/modules/{os.uname().release}/build")


def mark():
    """Escribe una marca única en el log del kernel y la devuelve."""
    m = f"mouli-mark-{uuid.uuid4().hex[:10]}"
    try:
        with open("/dev/kmsg", "w") as f:
            f.write(m + "\n")
    except OSError:
        pass
    time.sleep(0.05)
    return m


def dmesg_since(m):
    out = run(["dmesg"], timeout=10).stdout
    i = out.rfind(m)
    return out[i + len(m):] if i >= 0 else out[-20000:]


def loaded(name):
    try:
        with open("/proc/modules") as f:
            return any(line.split()[0] == name for line in f)
    except OSError:
        return False


def modname(ko):
    return os.path.basename(ko)[:-3].replace("-", "_")


def insmod(t, ko, *params):
    return t.run(["insmod", ko, *params], timeout=20)


def rmmod(t, name):
    return t.run(["rmmod", name], timeout=20)


def ensure_unloaded(name):
    if loaded(name):
        run(["rmmod", name], timeout=20)


def build_module(t, d=None):
    d = d or t.dir
    if not os.path.isdir(kdir()):
        raise Skip(f"no hay cabeceras del kernel en {kdir()} (instala linux-headers-$(uname -r))")
    run(["make", "-C", d, "clean"], timeout=60)
    p = t.run(["make", "-C", d], cwd=d, timeout=600, merge=True)
    if p.rc != 0:
        t.fail("el módulo compila", p.stdout[-3000:])
    warnings = [line for line in p.stdout.splitlines() if "warning:" in line]
    t.ok("el módulo compila sin warnings", not warnings, "\n".join(warnings[:15]))
    kos = sorted(glob.glob(os.path.join(d, "*.ko")))
    t.require("se genera un .ko", bool(kos), "no aparece ningún .ko")
    return kos


def modinfo_checks(t, ko):
    info = run(["modinfo", ko], timeout=10).stdout
    lic = re.search(r"^license:\s*(.+)$", info, re.M)
    t.ok("MODULE_LICENSE GPL", bool(lic) and "GPL" in lic.group(1), info)
    t.ok("MODULE_AUTHOR", re.search(r"^author:", info, re.M) is not None, "falta")
    t.ok("MODULE_DESCRIPTION", re.search(r"^description:", info, re.M) is not None, "falta")


def checkpatch(t, files):
    cp = os.environ.get("CHECKPATCH") or os.path.join(kdir(), "scripts", "checkpatch.pl")
    if not os.path.isfile(cp):
        return t.warn("checkpatch.pl", f"no encontrado en {cp}; exporta CHECKPATCH=/ruta/a/checkpatch.pl")
    files = [f for f in files if os.path.isfile(f)]
    if not files:
        return t.ko("checkpatch.pl", "no hay ficheros .c que revisar")
    p = t.run(["perl", cp, "--no-tree", "--terse", "-f", *files], timeout=120)
    issues = [line for line in p.stdout.splitlines() if re.search(r"(ERROR|WARNING):", line)]
    return t.ok("checkpatch.pl sin errores ni warnings", not issues, "\n".join(issues[:25]))


def kernel_clean(t, m, label="log del kernel limpio"):
    log = dmesg_since(m)
    hits = [line for line in log.splitlines() if BAD_KERNEL.search(line)]
    return t.ok(label, not hits, "\n".join(hits[:20]))
