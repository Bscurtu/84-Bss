"""Núcleo de la suite de tests de 84 Bss.

Cada proyecto define ejercicios con el decorador @exercise. Cada ejercicio recibe un
Tester (`t`) con el que compila, ejecuta y comprueba. Un ejercicio es OK solo si todas
sus comprobaciones pasan. Las comprobaciones "manual" no puntúan: se listan para la
corrección entre pares.
"""
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback
from dataclasses import dataclass, field

# ───────────────────────────── salida ─────────────────────────────

_TTY = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def c(code, s):
    return f"\033[{code}m{s}\033[0m" if _TTY else s


OK = lambda s: c("32;1", s)       # noqa: E731
KO = lambda s: c("31;1", s)       # noqa: E731
WARN = lambda s: c("33;1", s)     # noqa: E731
DIM = lambda s: c("2", s)         # noqa: E731
BOLD = lambda s: c("1", s)        # noqa: E731


class Abort(Exception):
    """Detiene el ejercicio actual (p. ej., no compila)."""


class Skip(Exception):
    """El ejercicio no puede evaluarse en este entorno (falta una herramienta)."""


@dataclass
class Proc:
    cmd: object
    rc: int
    out: bytes
    err: bytes
    timed_out: bool
    elapsed: float

    @property
    def stdout(self):
        return self.out.decode(errors="replace")

    @property
    def stderr(self):
        return self.err.decode(errors="replace")


def run(cmd, input=None, timeout=10, cwd=None, env=None, shell=False, merge=False):
    """Ejecuta un comando con timeout. Mata el grupo de procesos completo si se cuelga."""
    t0 = time.monotonic()
    p = subprocess.Popen(cmd, cwd=cwd, env=env, shell=shell,
                         stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                         stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT if merge else subprocess.PIPE,
                         start_new_session=True)
    if isinstance(input, str):
        input = input.encode()
    try:
        out, err = p.communicate(input=input, timeout=timeout)
        to = False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        out, err = p.communicate()
        to = True
    return Proc(cmd, p.returncode, out or b"", err or b"", to, time.monotonic() - t0)


def have(tool):
    return shutil.which(tool) is not None


def diff_text(expected, got, max_pairs=6):
    """Muestra las primeras líneas que difieren, esperada y obtenida juntas, con la columna marcada."""
    import difflib
    import itertools
    e = expected.decode(errors="replace") if isinstance(expected, bytes) else expected
    g = got.decode(errors="replace") if isinstance(got, bytes) else got
    if len(e) > 4_000_000 or len(g) > 4_000_000:
        return f"  esperada: {short(expected, 200)!r}\n  obtenida: {short(got, 200)!r}"
    el, gl = e.splitlines(), g.splitlines()
    pairs = []
    if len(el) == len(gl) or max(len(el), len(gl)) > 5000:
        for i, (x, y) in enumerate(itertools.zip_longest(el, gl)):
            if x != y:
                pairs.append((i + 1, x, y))
    else:
        sm = difflib.SequenceMatcher(None, el, gl, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                continue
            for k in range(max(i2 - i1, j2 - j1)):
                x = el[i1 + k] if i1 + k < i2 else None
                y = gl[j1 + k] if j1 + k < j2 else None
                pairs.append((i1 + k + 1, x, y))
    if not pairs:                       # mismas líneas pero distinto final (p. ej. falta el último \n)
        why = ("falta" if e.endswith("\n") else "sobra") + " el salto de línea final" if e.endswith("\n") != g.endswith("\n") else "mismas líneas"
        return f"  difieren solo en el final ({why}):\n  esperada termina en {e[-30:]!r}\n  obtenida termina en {g[-30:]!r}"
    out = [f"  {len(pairs)} línea(s) distintas · esperadas {len(el)}, obtenidas {len(gl)}  (⏎ = fin de línea)"]
    for n, x, y in pairs[:max_pairs]:
        out.append(f"  línea {n}:")
        out.append("    ls  : " + ("(no existe)" if x is None else x.replace("\t", "\\t") + "⏎"))
        out.append("    mls : " + ("(no existe)" if y is None else y.replace("\t", "\\t") + "⏎"))
        if x is not None and y is not None:
            k = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
            out.append("          " + " " * k + f"^ primera diferencia: columna {k + 1}")
    if len(pairs) > max_pairs:
        out.append(f"  … y {len(pairs) - max_pairs} más")
    note = ""
    if e.endswith("\n") != g.endswith("\n"):
        note = "\n  ojo: " + ("falta" if e.endswith("\n") else "sobra") + " el salto de línea final"
    return "\n".join(out) + note


def short(b, n=600):
    s = b.decode(errors="replace") if isinstance(b, bytes) else str(b)
    return s if len(s) <= n else s[:n] + f"… [{len(s) - n} caracteres más]"


# ───────────────────────────── modelo ─────────────────────────────

@dataclass
class Check:
    name: str
    status: str            # ok | ko | manual | warn
    detail: str = ""


@dataclass
class ExerciseDef:
    id: str
    name: str
    func: object
    weight: int = 1
    path: str = "."
    needs_root: bool = False
    tools: tuple = ()


@dataclass
class ExerciseResult:
    ex: ExerciseDef
    status: str = "ok"     # ok | ko | skip | notgraded
    checks: list = field(default_factory=list)
    reason: str = ""


REGISTRY = {}


def exercise(id, name, weight=1, path=".", needs_root=False, tools=()):
    """Registra un ejercicio en el proyecto del módulo que lo declara."""
    def deco(f):
        project = f.__module__.rsplit(".", 1)[-1]
        REGISTRY.setdefault(project, []).append(
            ExerciseDef(id, name, f, weight, path, needs_root, tuple(tools)))
        return f
    return deco


# ───────────────────────────── tester ─────────────────────────────

# Símbolos que cualquier binario C enlazado dinámicamente importa sin que el alumno los use.
RUNTIME_SYMBOLS = {
    "__libc_start_main", "__cxa_finalize", "__gmon_start__", "_ITM_deregisterTMCloneTable",
    "_ITM_registerTMCloneTable", "__stack_chk_fail", "__errno_location", "__assert_fail",
    "__ctype_b_loc", "__ctype_toupper_loc", "__ctype_tolower_loc", "_Jv_RegisterClasses",
    "__libc_csu_init", "__libc_csu_fini", "__fprintf_chk", "__printf_chk", "__snprintf_chk",
    "__memcpy_chk", "__memset_chk", "__strcpy_chk", "__vsnprintf_chk", "__sprintf_chk",
    "__read_chk", "__memmove_chk", "__strcat_chk", "__strncpy_chk",
}


class Tester:
    def __init__(self, project_dir, ex, trace, opts):
        self.root = project_dir
        self.ex = ex
        self.dir = os.path.join(project_dir, ex.path)
        self.trace = trace
        self.opts = opts
        self.checks = []
        self.tmp = tempfile.mkdtemp(prefix=f"mouli_{ex.id}_")
        self._cleanup = []

    # ── registro ──
    def _rec(self, name, status, detail=""):
        self.checks.append(Check(name, status, detail))
        mark = {"ok": "OK", "ko": "KO", "manual": "MANUAL", "warn": "WARN"}[status]
        self.trace.write(f"  [{mark}] {name}\n")
        if detail:
            for line in detail.rstrip().splitlines():
                self.trace.write(f"         {line}\n")
        if self.opts.verbose:
            col = {"ok": OK, "ko": KO, "manual": WARN, "warn": WARN}[status]
            print(f"      {col(mark):>6} {name}")
            if detail and status != "ok":
                for line in detail.rstrip().splitlines()[:8]:
                    print(DIM(f"             {line}"))
        return status == "ok"

    def ok(self, name, cond, detail=""):
        return self._rec(name, "ok" if cond else "ko", "" if cond else detail)

    def ko(self, name, detail=""):
        return self._rec(name, "ko", detail)

    def warn(self, name, detail=""):
        return self._rec(name, "warn", detail)

    def manual(self, name, detail=""):
        return self._rec(name, "manual", detail)

    def fail(self, name, detail=""):
        """Registra un KO y aborta el ejercicio."""
        self.ko(name, detail)
        raise Abort(name)

    def require(self, name, cond, detail=""):
        """Como ok(), pero aborta el ejercicio si falla."""
        if not self.ok(name, cond, detail):
            raise Abort(name)

    def defer(self, fn):
        self._cleanup.append(fn)

    def close(self):
        for fn in reversed(self._cleanup):
            try:
                fn()
            except Exception:  # noqa: BLE001 - la limpieza nunca debe tumbar el informe
                pass
        if os.environ.get("MOULI_KEEP"):
            self.trace.write(f"  (ficheros temporales conservados en {self.tmp})\n")
            if self.opts.verbose:
                print(DIM(f"      ficheros temporales conservados en {self.tmp}"))
            return
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ── utilidades ──
    def path(self, *p):
        return os.path.join(self.dir, *p)

    def tmpfile(self, name, data=b"", mode=None):
        p = os.path.join(self.tmp, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data.encode() if isinstance(data, str) else data)
        if mode is not None:
            os.chmod(p, mode)
        return p

    def run(self, cmd, **kw):
        kw.setdefault("cwd", self.tmp)
        p = run(cmd, **kw)
        self.trace.write(f"    $ {cmd if isinstance(cmd, str) else ' '.join(map(str, cmd))}"
                         f"  → rc={p.rc}{' TIMEOUT' if p.timed_out else ''} ({p.elapsed:.2f}s)\n")
        return p

    def need_tool(self, *tools):
        missing = [x for x in tools if not have(x)]
        if missing:
            raise Skip("faltan herramientas: " + ", ".join(missing))

    # ── comprobaciones comunes ──
    def files_exist(self, *names):
        for n in names:
            self.require(f"existe {n}", os.path.exists(self.path(n)), f"no se encuentra {self.path(n)}")

    def doc(self, name, min_chars=300, what="documento"):
        p = self.path(name)
        if not os.path.isfile(p):
            return self.ko(f"{name} entregado", f"falta {p}")
        size = len(open(p, encoding="utf-8", errors="replace").read().strip())
        self.ok(f"{name} con contenido (≥ {min_chars} caracteres)", size >= min_chars, f"solo {size} caracteres")
        self.manual(f"{name}: el evaluado explica el {what} sin leerlo")

    def makefile_flags(self, flags=("-Wall", "-Wextra", "-Werror"), mk="Makefile"):
        p = self.path(mk)
        if not os.path.isfile(p):
            self.fail("Makefile presente", f"falta {p}")
        txt = open(p, errors="replace").read()
        missing = [f for f in flags if f not in txt]
        self.ok("Makefile con " + " ".join(flags), not missing, "no aparecen: " + " ".join(missing))
        for rule in ("all", "clean", "fclean", "re"):
            if not re.search(rf"^{rule}\s*:", txt, re.M):
                self.ko(f"regla `{rule}` en el Makefile", "no encontrada")
        return txt

    def make(self, target=None, binary=None, check_relink=True, timeout=180, mk_dir=None):
        d = mk_dir or self.dir
        if target is None:
            run(["make", "-C", d, "fclean"], timeout=60)
        p = self.run(["make", "-C", d] + ([target] if target else []), timeout=timeout, cwd=d, merge=True)
        if p.rc != 0 or p.timed_out:
            self.fail(f"compila (make{' ' + target if target else ''})", short(p.out, 2000))
        self.ok(f"compila (make{' ' + target if target else ''})", True)
        if binary:
            b = os.path.join(d, binary)
            self.require(f"genera `{binary}`", os.path.isfile(b) and os.access(b, os.X_OK),
                         f"no existe el ejecutable {b}")
            if check_relink and target is None:
                m1 = os.path.getmtime(b)
                time.sleep(1.05)
                run(["make", "-C", d], timeout=timeout)
                self.ok("sin relink (un segundo `make` no recompila)", os.path.getmtime(b) == m1,
                        "el binario se regeneró sin cambios en el código")
            return b
        return None

    def symbols(self, binary):
        p = run(["nm", "-u", "-D", binary], timeout=20)
        if p.rc != 0:
            p = run(["nm", "-u", binary], timeout=20)
        syms = set()
        for line in p.stdout.splitlines():
            parts = line.split()
            if parts:
                syms.add(parts[-1].split("@")[0])
        return syms - RUNTIME_SYMBOLS

    def forbidden(self, binary, forbidden=(), allowed=None):
        """Comprueba funciones prohibidas mirando los símbolos importados (como la moulinette real)."""
        if not have("nm"):
            return self.warn("funciones prohibidas", "nm no disponible: comprobación omitida")
        syms = self.symbols(binary)
        bad = sorted(s for s in syms if s in set(forbidden))
        if allowed is not None:
            bad += sorted(s for s in syms if s not in set(allowed) and s not in bad)
        return self.ok("sin funciones prohibidas", not bad, "usa: " + ", ".join(bad))

    def expect(self, name, p, out=None, rc=None, err_contains=None, out_contains=None,
               timeout_ok=False, err_empty=None):
        problems = []
        if p.timed_out and not timeout_ok:
            problems.append("timeout: el programa no terminó")
        if rc is not None and not p.timed_out:
            rcs = rc if isinstance(rc, (tuple, list, set)) else (rc,)
            if p.rc not in rcs:
                problems.append(f"código de salida {p.rc}, esperado {rc}")
        if out is not None:
            exp = out.encode() if isinstance(out, str) else out
            if p.out != exp:
                problems.append("salida distinta\n" + diff_text(exp, p.out))
        if out_contains is not None and out_contains not in p.stdout:
            problems.append(f"la salida no contiene {out_contains!r}\n  obtenida: {short(p.out, 300)!r}")
        if err_contains is not None and err_contains.lower() not in p.stderr.lower():
            problems.append(f"stderr no contiene {err_contains!r}\n  stderr: {short(p.err, 300)!r}")
        if err_empty and p.err.strip():
            problems.append(f"stderr debería estar vacío: {short(p.err, 300)!r}")
        return self.ok(name, not problems, "\n".join(problems))

    def no_crash(self, name, p):
        if p.rc is not None and p.rc < 0:
            sig = -p.rc
            return self.ko(name, f"el programa murió por la señal {sig} ({signal.Signals(sig).name})")
        if b"AddressSanitizer" in p.err or b"runtime error:" in p.err:
            return self.ko(name, "informe de sanitizer:\n" + short(p.err, 1500))
        return self.ok(name, True)

    def valgrind(self, name, cmd, input=None, timeout=60, fds=True):
        if not have("valgrind"):
            return self.warn(f"valgrind: {name}", "valgrind no instalado: comprobación omitida")
        vg = ["valgrind", "--leak-check=full", "--show-leak-kinds=definite,indirect",
              "--errors-for-leak-kinds=definite,indirect", "--error-exitcode=99"]
        if fds:
            vg.append("--track-fds=yes")
        p = self.run(vg + list(cmd), input=input, timeout=timeout)
        problems = []
        if p.rc == 99:
            problems.append("errores de memoria o fugas")
        m = re.search(r"FILE DESCRIPTORS: (\d+) open(?: \((\d+) std\))?", p.stderr)
        if fds and m and int(m.group(1)) > 3:
            problems.append(f"{m.group(1)} file descriptors abiertos al salir (máximo 3)")
        if p.timed_out:
            problems.append("timeout bajo valgrind")
        return self.ok(f"valgrind: {name}", not problems,
                       "\n".join(problems) + "\n" + short(p.err[-2500:], 2500))


# ───────────────────────────── ejecución ─────────────────────────────

def grade(project, project_dir, opts):
    exs = REGISTRY.get(project, [])
    if opts.only:
        exs = [e for e in exs if e.id in opts.only]
    os.makedirs(opts.trace_dir, exist_ok=True)
    trace_path = os.path.join(opts.trace_dir, f"{project}.trace")
    results = []
    stop = False
    with open(trace_path, "w", encoding="utf-8") as trace:
        trace.write(f"84 Bss · test runner · {project}\n{time.ctime()}\nRuta: {project_dir}\n\n")
        print(BOLD(f"\n▌ {project}") + DIM(f"   {project_dir}"))
        for ex in exs:
            r = ExerciseResult(ex)
            results.append(r)
            label = f"{ex.id} {ex.name}"
            if stop:
                r.status = "notgraded"
                print(f"  {label:<38} {DIM('no evaluado')}")
                trace.write(f"= {label}: no evaluado (modo estricto)\n\n")
                continue
            trace.write(f"= {label}\n")
            if opts.verbose:
                print(f"  {label}")
            t = Tester(project_dir, ex, trace, opts)
            try:
                if ex.needs_root and os.geteuid() != 0:
                    raise Skip("requiere root")
                missing = [x for x in ex.tools if not have(x)]
                if missing:
                    raise Skip("faltan herramientas: " + ", ".join(missing))
                if not os.path.isdir(t.dir):
                    t.fail("directorio del ejercicio", f"no existe {t.dir}")
                ex.func(t)
            except Skip as e:
                r.status, r.reason = "skip", str(e)
            except Abort as e:
                r.status, r.reason = "ko", str(e)
            except Exception:  # noqa: BLE001 - un fallo del test no debe tumbar el runner
                r.status = "ko"
                r.reason = "error interno del test"
                t.ko("error interno del test runner", traceback.format_exc())
            finally:
                t.close()
            r.checks = t.checks
            if r.status == "ok" and any(ch.status == "ko" for ch in r.checks):
                r.status = "ko"
                r.reason = next(ch.name for ch in r.checks if ch.status == "ko")
            trace.write(f"  → {r.status.upper()} {r.reason}\n\n")
            _print_result(label, r, opts)
            if r.status == "ko" and opts.strict:
                stop = True
        score = _score(results)
        trace.write(f"\nNota: {'sin evaluar' if score is None else f'{score}/100'}\n")
    _print_summary(project, results, score, trace_path)
    return score, results


def _print_result(label, r, opts):
    nk = sum(ch.status == "ok" for ch in r.checks)
    nt = sum(ch.status in ("ok", "ko") for ch in r.checks)
    tag = {"ok": OK("OK"), "ko": KO("KO"), "skip": WARN("SKIP")}[r.status]
    extra = f" {DIM(f'{nk}/{nt}')}" if nt else ""
    reason = ""
    if r.status == "ko":
        reason = DIM(f"  ← {r.reason}")
    elif r.status == "skip":
        reason = DIM(f"  ({r.reason})")
    dots = "." * max(2, 38 - len(label))
    if opts.verbose:
        print(f"  {DIM('└')} {tag}{extra}{reason}")
    else:
        print(f"  {label} {DIM(dots)} {tag}{extra}{reason}")


def _score(results):
    graded = [r for r in results if r.status != "skip"]
    total = sum(r.ex.weight for r in graded)
    if not total:
        return None
    return round(100 * sum(r.ex.weight for r in graded if r.status == "ok") / total)


def _print_summary(project, results, score, trace_path):
    manual = [(r.ex.id, ch.name) for r in results for ch in r.checks if ch.status == "manual"]
    skipped = [r for r in results if r.status == "skip"]
    print(f"  {'─' * 46}")
    if score is None:
        shown = WARN("sin evaluar")
    else:
        shown = (OK if score >= 80 else (WARN if score >= 50 else KO))(f"{score}/100")
    print(f"  Nota: {shown}" + (DIM(f"   ({len(skipped)} ejercicio(s) omitidos)") if skipped else ""))
    if manual:
        print(WARN("  Para la corrección entre pares:"))
        for exid, name in manual:
            print(DIM(f"    · {exid}: {name}"))
    print(DIM(f"  Traza completa: {trace_path}"))