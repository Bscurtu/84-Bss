"""04 · ring0 — primer módulo del kernel. Solo en VM y como root."""
import glob
import os
import re
import subprocess
import time

from ..core import exercise
from ..kernel import (build_module, checkpatch, dmesg_since, ensure_unloaded, guard, insmod, kernel_clean,
                      loaded, mark, modinfo_checks, modname, rmmod)


@exercise("ex00", "lab", path="ex00")
def ex00(t):
    t.doc("ENV.md", 400, "ciclo de trabajo en la VM")
    t.manual("demostración: restaurar snapshot, compilar, cargar y ver el log en menos de un minuto")


@exercise("ex01", "hello", path="ex01", weight=2)
def ex01(t):
    guard(t)
    ko = build_module(t)[0]
    name = modname(ko)
    ensure_unloaded(name)
    modinfo_checks(t, ko)
    checkpatch(t, glob.glob(t.path("*.c")))
    m = mark()
    t.expect("insmod", insmod(t, ko), rc=0)
    t.ok("aparece en /proc/modules", loaded(name), "no aparece")
    log = dmesg_since(m)
    pid_shown = re.search(r"\b\d{2,7}\b", log) is not None and "insmod" in log
    t.ok("el log muestra el PID y el nombre del proceso que carga (insmod)", pid_shown, log[-500:])
    m2 = mark()
    t.expect("rmmod", rmmod(t, name), rc=0)
    t.ok("se despide al descargarse", dmesg_since(m2).strip() != "", "no imprime nada al descargarse")
    n = int(os.environ.get("MOULI_LOOPS", "300"))
    fails = 0
    for _ in range(n):
        a = subprocess.run(["insmod", ko], capture_output=True)
        b = subprocess.run(["rmmod", name], capture_output=True)
        fails += (a.returncode != 0) + (b.returncode != 0)
    t.ok(f"{n} ciclos insmod/rmmod sin errores", fails == 0, f"{fails} fallos")
    kernel_clean(t, m)


@exercise("ex02", "params", path="ex02", weight=2)
def ex02(t):
    guard(t)
    ko = build_module(t)[0]
    name = modname(ko)
    ensure_unloaded(name)
    modinfo_checks(t, ko)
    checkpatch(t, glob.glob(t.path("*.c")))
    info = subprocess.run(["modinfo", ko], capture_output=True, text=True).stdout
    t.ok("parámetros documentados (MODULE_PARM_DESC)", "parm:" in info and "count" in info and "who" in info,
         info)
    m = mark()
    t.expect("carga con valores por defecto", insmod(t, ko), rc=0)
    log = dmesg_since(m)
    t.ok("3 saludos «hola, mundo» por defecto", log.count("hola, mundo") == 3, log[-500:])
    sysfs = f"/sys/module/{name}/parameters/count"
    t.ok("`count` visible en sysfs", os.path.exists(sysfs), f"no existe {sysfs}")
    if os.path.exists(sysfs):
        mode = os.stat(sysfs).st_mode & 0o777
        t.ok("`count` escribible solo por root (0644 o 0600)", mode in (0o644, 0o600), oct(mode))
    rmmod(t, name)
    m = mark()
    t.expect("carga con count=2 who=bs", insmod(t, ko, "count=2", "who=bs"), rc=0)
    t.ok("2 saludos «hola, bs»", dmesg_since(m).count("hola, bs") == 2, dmesg_since(m)[-400:])
    rmmod(t, name)
    for bad in ("count=0", "count=101", "count=500", "count=-3"):
        p = insmod(t, ko, bad)
        t.ok(f"{bad} rechazado", p.rc != 0 and not loaded(name), p.stderr)
        ensure_unloaded(name)
    kernel_clean(t, m)


@exercise("ex03", "procstat", path="ex03", weight=3)
def ex03(t):
    guard(t)
    ko = build_module(t)[0]
    name = modname(ko)
    ensure_unloaded(name)
    checkpatch(t, glob.glob(t.path("*.c")))
    m = mark()
    t.expect("insmod", insmod(t, ko), rc=0)
    t.defer(lambda: ensure_unloaded(name))
    path = "/proc/ring0_stats"
    t.require("existe /proc/ring0_stats", os.path.exists(path), "no existe")
    txt = open(path).read()
    for key in ("loaded_at_jiffies", "seconds_loaded", "reads", "last_reader"):
        t.ok(f"campo `{key}`", key in txt, txt)

    def field(s, key):
        mm = re.search(rf"{key}:\s*(\d+)", s)
        return int(mm.group(1)) if mm else None

    r1 = field(open(path).read(), "reads")
    time.sleep(2.1)
    s2 = open(path).read()
    r2 = field(s2, "reads")
    t.ok("`reads` se incrementa", r1 is not None and r2 is not None and r2 > r1, f"{r1} → {r2}")
    t.ok("`seconds_loaded` avanza", (field(s2, "seconds_loaded") or 0) >= 2, s2)
    p = subprocess.run(["cat", path], capture_output=True, text=True)
    t.ok("`last_reader` muestra el proceso lector (cat)", "cat" in p.stdout, p.stdout)
    before = field(open(path).read(), "reads")
    procs = [subprocess.Popen(["sh", "-c", f"for i in $(seq 250); do cat {path} > /dev/null; done"])
             for _ in range(8)]
    for pr in procs:
        pr.wait(120)
    after = field(open(path).read(), "reads")
    diff = (after or 0) - (before or 0)
    t.ok("2000 lecturas concurrentes contadas exactamente", after is not None and before is not None
         and diff in (2000, 2001), f"esperado +2000 (±1 por la propia lectura), obtenido +{diff}")
    holder = subprocess.Popen(["sh", "-c", f"exec 3< {path}; sleep 3"])
    time.sleep(0.3)
    rmmod(t, name)
    holder.wait(10)
    ensure_unloaded(name)
    t.ok("el fichero desaparece al descargar", not os.path.exists(path), "sigue existiendo")
    kernel_clean(t, m)


@exercise("ex04", "oops", path="ex04", weight=1)
def ex04(t):
    t.files_exist("OOPS.md")
    c_files = glob.glob(t.path("*.c"))
    t.ok("buggy.c entregado", bool(c_files), "no hay .c")
    t.doc("OOPS.md", 800, "oops (RIP, call trace, taint)")
    t.manual("el evaluado localiza la línea exacta del fallo con gdb/addr2line delante del evaluador")
    t.manual("el runner NO carga buggy.ko: la prueba se hace a mano en una VM con snapshot")
