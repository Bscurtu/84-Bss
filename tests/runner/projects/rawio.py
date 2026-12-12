"""01 · rawio — syscalls y ficheros."""
import hashlib
import os
import re
import stat
import time

from ..core import exercise

STDIO = ["printf", "fprintf", "dprintf", "puts", "fputs", "putchar", "fputc", "putc", "fopen", "fclose",
         "fread", "fwrite", "fgets", "fgetc", "getc", "getchar", "scanf", "fscanf", "fflush", "setvbuf",
         "fdopen", "freopen", "getline", "getdelim", "perror", "vprintf", "vfprintf"]
NO_SNPRINTF = STDIO + ["snprintf", "sprintf", "vsnprintf"]


def _fstype(path):
    """Tipo de sistema de ficheros que contiene `path` (según /proc/mounts)."""
    best, kind = "", "?"
    try:
        real = os.path.realpath(path)
        with open("/proc/mounts") as f:
            for line in f:
                parts = line.split()
                mnt = parts[1].replace("\\040", " ")
                if (real == mnt or real.startswith(mnt.rstrip("/") + "/")) and len(mnt) > len(best):
                    best, kind = mnt, parts[2]
    except OSError:
        pass
    return f"{kind} en {best or '?'}"


def _read(path):
    """Lee un fichero creado por el alumno sin dejar que una excepción tumbe el runner."""
    try:
        with open(path, "rb") as f:
            return f.read(), ""
    except OSError as e:
        mode = ""
        try:
            mode = f" (permisos {oct(stat.S_IMODE(os.stat(path).st_mode))})"
        except OSError:
            pass
        return None, f"no se puede leer {os.path.basename(path)}: {e.strerror}{mode}"


def lines(n, prefix="línea"):
    return "".join(f"{prefix} {i}\n" for i in range(1, n + 1))


@exercise("ex00", "strace_diary", path="ex00")
def ex00(t):
    t.doc("NOTES.md", 800, "contenido de NOTES.md")


@exercise("ex01", "mcat", path="ex01", weight=2)
def ex01(t):
    t.makefile_flags()
    b = t.make(binary="mcat")
    t.forbidden(b, NO_SNPRINTF)
    a = t.tmpfile("a.txt", "hola\nmundo\n")
    bb = t.tmpfile("b.txt", "sin salto final")
    empty = t.tmpfile("vacio", "")
    binf = t.tmpfile("bin.dat", bytes(range(256)) * 64)
    t.expect("un fichero", t.run([b, a]), out="hola\nmundo\n", rc=0)
    t.expect("varios ficheros", t.run([b, a, bb, a]), out="hola\nmundo\nsin salto finalhola\nmundo\n", rc=0)
    t.expect("fichero vacío", t.run([b, empty]), out="", rc=0)
    t.expect("datos binarios intactos", t.run([b, binf]), out=bytes(range(256)) * 64, rc=0)
    t.expect("stdin sin argumentos", t.run([b], input="desde stdin\n"), out="desde stdin\n", rc=0)
    t.expect("argumento `-`", t.run([b, a, "-", bb], input="X\n"), out="hola\nmundo\nX\nsin salto final", rc=0)
    p = t.run([b, "no_existe", a])
    t.expect("fichero inexistente: error, continúa, rc 1", p, out="hola\nmundo\n", rc=1,
             err_contains="No such file or directory")
    t.ok("mensaje de error con el nombre del fichero", "no_existe" in p.stderr, p.stderr)
    t.ok("mensaje de error termina con salto de línea", p.stderr.endswith("\n"), repr(p.stderr))
    d = os.path.join(t.tmp, "dir")
    os.mkdir(d)
    t.expect("directorio como argumento: error, rc 1", t.run([b, d]), rc=1, err_contains="directory")
    big = t.tmpfile("big", os.urandom(1 << 20) * 20)
    p = t.run(f"'{b}' '{big}' | sha256sum", shell=True, timeout=20)
    exp = hashlib.sha256(open(big, "rb").read()).hexdigest()
    t.ok("fichero de 20 MiB idéntico", p.stdout.startswith(exp), p.stdout)
    p = t.run(f"'{b}' '{big}' '{big}' '{big}' | head -c 1 > /dev/null", shell=True, timeout=5)
    t.ok("`mcat big | head -c 1` termina enseguida", not p.timed_out and p.elapsed < 3,
         f"tardó {p.elapsed:.1f}s")
    p = t.run(f"'{b}' '{big}' | (sleep 0.3; head -c 5000000 > /dev/null)", shell=True, timeout=20)
    t.ok("escrituras parciales hacia un pipe lento", not p.timed_out, "timeout")
    t.valgrind("mcat con fichero, stdin y error", [b, a, "-", "no_existe"], input="x\n")


@exercise("ex02", "mcp", path="ex02", weight=2)
def ex02(t):
    t.makefile_flags()
    b = t.make(binary="mcp")
    t.forbidden(b, STDIO)
    data = os.urandom(3 * 1024 * 1024 + 17)
    src = t.tmpfile("src.bin", data, 0o754)
    dst = os.path.join(t.tmp, "dst.bin")
    t.expect("copia básica", t.run([b, src, dst]), rc=0)
    got, err = _read(dst)
    t.ok("contenido idéntico", got == data, err or "el contenido difiere")
    if os.path.exists(dst):
        sm, dm = stat.S_IMODE(os.stat(src).st_mode), stat.S_IMODE(os.stat(dst).st_mode)
        um = os.umask(0)
        os.umask(um)
        t.ok("permisos preservados (0754)", dm == 0o754,
             f"origen {oct(sm)}, destino {oct(dm)}, umask {oct(um)}, uid {os.getuid()}\n"
             f"directorio: {t.tmp} ({_fstype(t.tmp)})")
    old = t.tmpfile("existente", b"x" * (8 * 1024 * 1024))
    t.expect("sobrescribir un destino más grande", t.run([b, src, old]), rc=0)
    t.ok("destino truncado", os.path.getsize(old) == len(data), f"tamaño {os.path.getsize(old)}")
    for size in ("1", "4096", "1048576"):
        d = os.path.join(t.tmp, f"d{size}")
        small = src if size != "1" else t.tmpfile("small", data[:5000])
        t.expect(f"-b {size}", t.run([b, "-b", size, small, d], timeout=30), rc=0)
        got, err = _read(d)
        t.ok(f"-b {size}: contenido correcto", got == open(small, "rb").read(), err or "difiere")
    same = t.tmpfile("same.txt", "no me borres\n")
    t.expect("origen = destino: rechazado", t.run([b, same, same]), rc=(1, 2))
    link = os.path.join(t.tmp, "hard")
    os.link(same, link)
    t.expect("hard link al mismo fichero: rechazado", t.run([b, same, link]), rc=(1, 2))
    got, err = _read(same)
    t.ok("el fichero sigue intacto", got == b"no me borres\n", err or "¡el fichero se ha corrompido!")
    t.expect("origen inexistente", t.run([b, "nope", os.path.join(t.tmp, "z")]), rc=(1, 2),
             err_contains="No such file")
    t.expect("destino en directorio inexistente", t.run([b, src, "/no/existe/x"]), rc=(1, 2))
    p_args = t.run([b, src])
    t.ok("error de argumentos va a stderr (no stdout)", p_args.rc != 0 and p_args.stdout == "" and bool(p_args.stderr),
         f"rc={p_args.rc}, stdout={p_args.stdout!r}, stderr={p_args.stderr!r}")
    t.expect("5 argumentos sin -b: rechazado", t.run([b, src, dst, "extra1", "extra2"]), rc=(1, 2))
    t.valgrind("mcp", [b, src, os.path.join(t.tmp, "vg")])
    t.valgrind("mcp error mismo fichero (sin fuga de fd)", [b, same, same])
    t.valgrind("mcp error destino inválido (sin fuga de fd)", [b, src, "/no/existe/x"])
    t.doc("BENCH.md", 400, "benchmark")


@exercise("ex03", "mtail", path="ex03", weight=2)
def ex03(t):
    t.makefile_flags()
    b = t.make(binary="mtail")
    t.forbidden(b, STDIO)
    cases = {
        "f100": lines(100), "f5": lines(5), "nofinal": lines(20) + "última sin salto",
        "vacio": "", "solo_saltos": "\n" * 30, "una": "una sola línea\n",
    }
    for name, content in cases.items():
        f = t.tmpfile(name, content)
        for n in (None, "1", "3", "15"):
            args = [b] + (["-n", n] if n else []) + [f]
            ref = t.run(["tail"] + (["-n", n] if n else []) + [f])
            t.expect(f"{name} {'-n ' + n if n else '(10 por defecto)'}", t.run(args), out=ref.out, rc=0)
    p = t.run(f"seq 100000 | '{b}' -n 2", shell=True)
    t.expect("stdin no seekable (`seq 100000 | mtail -n 2`)", p, out="99999\n100000\n")
    t.expect("stdin sin -n (10 por defecto)", t.run([b], input=lines(25)),
             out="".join(f"línea {i}\n" for i in range(16, 26)), rc=0)
    t.expect("stdin con pocas líneas", t.run([b, "-n", "5"], input="a\nb\n"), out="a\nb\n", rc=0)
    big_lines = t.tmpfile("f2000", lines(2000))
    ref_big = t.run(["tail", "-n", "1000", big_lines])
    t.expect("salida > 4096 bytes (`mtail -n 1000`)", t.run([b, "-n", "1000", big_lines]),
             out=ref_big.out, rc=0)
    t.expect("`-n 0` no imprime nada", t.run([b, "-n", "0", big_lines]), out="", rc=0)
    sparse = os.path.join(t.tmp, "sparse")
    with open(sparse, "wb") as f:
        f.truncate(16 << 30)
        f.seek(0, 2)
        f.write(b"\n" + lines(12).encode())
    p = t.run([b, "-n", "3", sparse], timeout=10)
    t.expect("fichero de 16 GiB (disperso)", p, out="línea 10\nlínea 11\nlínea 12\n", rc=0)
    t.ok("… responde al instante (no lee el fichero entero)", p.elapsed < 0.5, f"tardó {p.elapsed:.2f}s")
    t.expect("fichero inexistente", t.run([b, "nope"]), rc=1, err_contains="No such file")
    t.valgrind("mtail fichero", [b, "-n", "4", t.path("Makefile")])
    t.valgrind("mtail stdin", [b, "-n", "4"], input=lines(1000))


def _no_xattr_marks(out):
    """Para directorios del sistema: ignora el marcador de ACL/SELinux (+ y .) y el hueco que `ls`
    reserva para él en todas las líneas. El ancho exacto de la columna de enlaces se prueba aparte
    (ex04, «columna de enlaces»), en directorios controlados."""
    return re.sub(rb"(?m)^([-dlcbpsD][-rwxsStT]{9})[.+ ] *(\d)", rb"\1 \2", out)


def _mls_fixture(t):
    root = os.path.join(t.tmp, "tree")
    os.makedirs(os.path.join(root, "dir"))
    os.makedirs(os.path.join(root, ".oculto_dir"))
    for name, mode in (("fichero.txt", 0o644), ("script.sh", 0o755), ("suid", 0o4755), ("sgid", 0o2750),
                       ("sticky_dir", None), ("solo_lectura", 0o400), ("Mayus", 0o644), (".oculto", 0o600),
                       ("raro", 0o4644)):
        p = os.path.join(root, name)
        if mode is None:
            os.mkdir(p)
            os.chmod(p, 0o1777)
        else:
            with open(p, "w") as f:
                f.write(name * 37)
            os.chmod(p, mode)
    os.symlink("fichero.txt", os.path.join(root, "enlace"))
    os.symlink("/no/existe", os.path.join(root, "roto"))
    big = os.path.join(root, "grande.bin")
    with open(big, "wb") as f:
        f.write(b"\0" * 123457)
    old = os.path.join(root, "viejo")
    with open(old, "w") as f:
        f.write("viejo")
    os.utime(old, (1583150400, 1583150400))          # marzo de 2020
    fut = os.path.join(root, "futuro")
    with open(fut, "w") as f:
        f.write("futuro")
    os.utime(fut, (time.time() + 86400 * 400,) * 2)
    return root


@exercise("ex04", "mls", path="ex04", weight=3)
def ex04(t):
    t.makefile_flags()
    b = t.make(binary="mls")
    t.forbidden(b, STDIO)
    root = _mls_fixture(t)
    env = dict(os.environ, LC_ALL="C", TZ=os.environ.get("TZ", "UTC"))
    for flags in ([], ["-a"], ["-l"], ["-la"], ["-l", "-a"]):
        ref = t.run(["ls"] + flags + [root], env=env)
        got = t.run([b] + flags + [root], env=env)
        label = "mls " + " ".join(flags) if flags else "mls (sin opciones)"
        t.expect(label, got, out=ref.out, rc=0)
    # En directorios del sistema, ls marca con '+' (ACL/xattr) o '.' (contexto SELinux) los permisos.
    # Detectarlo exige listxattr/getxattr, que no están permitidos: se normaliza a un espacio.
    ref = t.run(["ls", "-l", "/usr/bin"], env=env, timeout=20)
    got = t.run([b, "-l", "/usr/bin"], env=env, timeout=20)
    ref.out, got.out = _no_xattr_marks(ref.out), _no_xattr_marks(got.out)
    t.expect("mls -l /usr/bin (sin contar marca ACL ni ancho de enlaces)", got, out=ref.out, rc=0)
    ref = t.run(["ls", "-la", "/dev"], env=env)
    got = t.run([b, "-la", "/dev"], env=env)
    ref.out, got.out = _no_xattr_marks(ref.out), _no_xattr_marks(got.out)
    if got.out != ref.out:
        t.warn("mls -la /dev (dispositivos: major, minor)", "difiere de ls; no es obligatorio pero mola")
    else:
        t.ok("mls -la /dev (dispositivos)", True)
    for n in (9, 10, 99, 100, 999, 1000):
        d = os.path.join(t.tmp, f"enlaces{n}")
        os.mkdir(d)
        base = os.path.join(d, "f")
        open(base, "w").close()
        open(os.path.join(d, "solo"), "w").close()     # 1 enlace: obliga a rellenar la columna
        try:
            for i in range(1, n):
                os.link(base, os.path.join(d, f"l{i}"))
        except OSError as e:
            t.warn(f"columna de enlaces: 1 enlace junto a {n}", f"no se pueden crear hard links aquí: {e.strerror}")
            break
        ref = t.run(["ls", "-l", d], env=env)
        t.expect(f"columna de enlaces: 1 enlace junto a {n}", t.run([b, "-l", d], env=env),
                 out=ref.out, rc=0)
    dash_dir = os.path.join(t.tmp, "my-alpha")
    os.mkdir(dash_dir)
    open(os.path.join(dash_dir, "solo_aqui.txt"), "w").close()
    ref_dash = t.run(["ls", dash_dir], env=env)
    t.expect("ruta con guion y letras a/l (`my-alpha`)", t.run([b, dash_dir], env=env), out=ref_dash.out, rc=0)
    t.expect("directorio inexistente", t.run([b, "/no/existe"], env=env), rc=(1, 2), err_contains="No such file")
    t.valgrind("mls -la", [b, "-la", root])