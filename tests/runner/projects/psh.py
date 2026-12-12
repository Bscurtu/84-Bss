"""03 · psh — la shell. Compara contra `bash --posix` y prueba señales y job control en un PTY."""
import os
import re
import time

from ..core import exercise, run
from ..pty_session import CTRL_BSL, CTRL_C, CTRL_D, CTRL_Z, PtySession

FORBIDDEN = ["system", "popen", "execvp", "execlp", "execvpe", "posix_spawnp", "wordexp", "glob"]

# (nombre, script). El script se envía por stdin a psh y a bash --posix; se comparan stdout y código
# de salida, y que ambos escriban (o no) algo en stderr.
CASES = [
    ("echo simple", "echo hola"),
    ("echo -n", "echo -n hola"),
    ("espacios entre argumentos", "echo   a    b   c"),
    ("comillas dobles conservan espacios", 'echo "a   b"   c'),
    ("comillas simples: sin expansión", "echo 'a $HOME' \"$HOME\""),
    ("variable inexistente", 'echo "$NOEXISTE84"x'),
    ("${VAR}", 'echo "${HOME}x"'),
    ("$ suelto", 'echo $ "$" a$'),
    ("concatenación de comillas", "printf '[%s]\\n' \"a\"'b'c"),
    ("argumentos vacíos", "printf '[%s]\\n' \"\" ''"),
    ("comillas dentro de comillas", "echo \"'hola'\" '\"adios\"'"),
    ("word splitting", 'export A="x   y"; printf \'[%s]\\n\' $A "$A"'),
    ("word splitting con espacios en los bordes", 'export A="  a  b  "; printf \'[%s]\\n\' $A'),
    ("export + unset", 'export A=1; unset A; echo "[$A]"'),
    ("export al entorno de los hijos", "export PSH_T=84; env | grep '^PSH_T='"),
    ("$? tras éxito", "true; echo $?"),
    ("$? tras fallo", "false; echo $?"),
    ("$? de comando externo", "ls /noexiste84 2>/dev/null; echo $?"),
    ("comando no encontrado → 127", "noexistecmd_84; echo $?"),
    ("sin permiso de ejecución → 126", "./noexec.sh; echo $?"),
    ("script con shebang", "./ok.sh"),
    ("ruta absoluta", "/bin/echo hola"),
    ("$$ es un número", "test $$ -gt 0 && echo ok"),
    ("; secuencia", "echo a; echo b ; echo c"),
    ("redirección >", "echo hola > f1; cat f1"),
    ("redirección >>", "echo a > f1; echo b >> f1; cat f1"),
    ("redirección <", "cat < entrada.txt"),
    ("redirección < al principio", "< entrada.txt cat"),
    ("< inexistente", "cat < noexiste84; echo $?"),
    ("> a directorio inexistente", "echo hola > /no/existe/84; echo $?"),
    ("redirecciones en cadena", "echo x > o1 > o2; cat o1; echo --; cat o2"),
    ("2>", "ls /noexiste84 2> err; wc -l < err"),
    ("redirección entre argumentos", "echo a > f2 b c; cat f2"),
    ("heredoc con expansión", "cat << EOF\nhola $HOME\nEOF"),
    ("heredoc sin expansión", "cat << 'EOF'\nhola $HOME\nEOF"),
    ("heredoc en pipeline", "cat << EOF | wc -l\na\nb\nc\nEOF"),
    ("dos heredocs", "cat << A << B\nprimero\nA\nsegundo\nB"),
    ("pipe simple", "cat entrada.txt | grep b"),
    ("pipe largo", "cat entrada.txt | grep -v z | sort -r | head -n 2 | wc -l"),
    ("yes | head", "yes | head -n 3"),
    ("estado del último", "echo a | false; echo $?"),
    ("estado del último (2)", "false | true; echo $?"),
    ("error en mitad del pipe", "cat noexiste84 | echo hola; echo $?"),
    ("redirección dentro de pipe", "echo hola | cat > f3; cat f3"),
    ("cd absoluto", "cd /usr; pwd"),
    ("cd sin argumentos va a HOME", "cd; pwd"),
    ("cd a inexistente", "cd /noexiste84; echo $?"),
    ("cd - y OLDPWD", "cd /usr; cd /tmp; cd - > /dev/null; pwd"),
    ("cd actualiza PWD", "cd /usr; echo $PWD"),
    ("cd en un pipe no cambia el directorio", "cd /usr | cat; pwd"),
    ("exit con código", "exit 42"),
    ("exit módulo 256", "exit 300"),
    ("exit con argumento no numérico", "exit abc"),
    ("exit corta el script", "echo a; exit 3; echo b"),
    ("background no bloquea", "echo bg & sleep 0.3; echo fg"),
    ("muerte por señal → 128+n", "sh -c 'kill -SEGV $$'; echo $?"),
    ("error de sintaxis: | |", "echo antes\nls | | wc"),
    ("error de sintaxis: | al principio", "| ls"),
    ("error de sintaxis: > sin fichero", "echo hola >"),
    ("error de sintaxis: comilla sin cerrar", 'echo "abierta'),
    ("línea vacía y espacios", "\n   \necho ok"),
]


def _fixture(t):
    t.tmpfile("entrada.txt", "abc\nbcd\ncde\nxyz\nbbb\n")
    t.tmpfile("noexec.sh", "#!/bin/sh\necho no\n", 0o644)
    t.tmpfile("ok.sh", "#!/bin/sh\necho desde script $1\nexit 7\n", 0o755)
    os.makedirs(os.path.join(t.tmp, "home"), exist_ok=True)


def _env(t):
    return dict(os.environ, LC_ALL="C", HOME=os.path.join(t.tmp, "home"), PATH="/usr/bin:/bin")


def _compare(t, binary, cases, prefix=""):
    env = _env(t)
    bad = 0
    for name, script in cases:
        for f in ("f1", "f2", "f3", "o1", "o2", "err"):
            try:
                os.unlink(os.path.join(t.tmp, f))
            except FileNotFoundError:
                pass
        ref = run(["bash", "--posix"], input=script + "\n", cwd=t.tmp, env=env, timeout=10)
        got = t.run([binary], input=script + "\n", env=env, timeout=10)
        problems = []
        if got.timed_out:
            problems.append("timeout")
        if got.rc is not None and got.rc < 0:
            problems.append(f"psh murió por la señal {-got.rc}")
        if got.out != ref.out:
            problems.append(f"stdout\n  bash: {ref.out!r}\n  psh:  {got.out!r}")
        if got.rc != ref.rc and not got.timed_out:
            problems.append(f"código de salida: bash {ref.rc}, psh {got.rc}")
        if bool(ref.err.strip()) != bool(got.err.strip()):
            problems.append(f"stderr: bash {'escribe' if ref.err.strip() else 'no escribe'}, "
                            f"psh {'escribe' if got.err.strip() else 'no escribe'} ({got.stderr[:200]!r})")
        if b"AddressSanitizer" in got.err or b"runtime error:" in got.err:
            problems.append("informe de sanitizer:\n" + got.stderr[:1500])
        if not t.ok(f"{prefix}{name}", not problems, f"script: {script!r}\n" + "\n".join(problems)):
            bad += 1
    return bad


def _build(t):
    t.makefile_flags(("-Wall", "-Wextra", "-Werror"))
    b = t.make(binary="psh")
    t.forbidden(b, FORBIDDEN)
    return b


@exercise("ex00", "estructura y compilación", weight=1)
def ex00(t):
    _build(t)
    txt = open(t.path("Makefile"), errors="replace").read()
    t.ok("regla `asan` en el Makefile", re.search(r"^asan\s*:", txt, re.M) is not None, "no encontrada")
    t.ok("regla `test` en el Makefile", re.search(r"^test\s*:", txt, re.M) is not None, "no encontrada")
    srcs = " ".join(sorted(os.listdir(t.path("src")))) if os.path.isdir(t.path("src")) else ""
    t.ok("arquitectura lexer / parser / ejecutor reconocible en src/",
         all(k in srcs for k in ("lex", "pars", "exec")), "ficheros en src/: " + (srcs or "(no hay src/)"))
    t.manual("revisión del diseño: el AST se construye entero antes de ejecutar")


@exercise("ex01", "comportamiento frente a bash --posix", weight=6, tools=("bash",))
def ex01(t):
    b = _build(t)
    _fixture(t)
    _compare(t, b, CASES)
    p = t.run([b], input="ls /proc/self/fd\n", env=_env(t))
    fds = p.stdout.split()
    t.ok("los hijos no heredan fds de más", 0 < len(fds) <= 4, "fds en el hijo: " + " ".join(fds))
    p = t.run([b], input="echo a | ls /proc/self/fd | cat\n", env=_env(t))
    fds = p.stdout.split()
    t.ok("… tampoco dentro de un pipeline", 0 < len(fds) <= 4, " ".join(fds))
    t.valgrind("script variado (modo no interactivo)", [b],
               input="echo a | cat | wc -l\ncat << EOF\nx $HOME\nEOF\nexport A=1\nunset A\ncd /\nnoexiste84\n",
               fds=True)


@exercise("ex02", "build con sanitizers", weight=2, tools=("bash",))
def ex02(t):
    _fixture(t)
    t.make("asan")
    b = t.path("psh")
    bad = _compare(t, b, CASES, prefix="[asan] ")
    t.ok("ningún informe de ASan/UBSan en todo el corpus", bad == 0, f"{bad} casos con problemas")
    run(["make", "-C", t.dir, "re"], timeout=180)


def _sync(s, tag, timeout=4):
    """Escribe un echo con comillas y espera la salida *ya sin comillas*: así sabemos que psh
    ejecutó el comando, no que la terminal repitió lo que tecleamos."""
    a, b = tag[:3], tag[3:]
    s.line(f'echo __{a}""{b}__')
    return s.expect(f"__{tag}__", timeout)


@exercise("ex03", "señales en modo interactivo", weight=3)
def ex03(t):
    b = _build(t)
    s = PtySession([b], cwd=t.tmp, env=_env(t))
    t.defer(s.close)
    t.require("arranca en una terminal y ejecuta comandos", _sync(s, "INICIO"), s.text()[-500:])
    time.sleep(0.3)
    s.send(CTRL_C)
    time.sleep(0.3)
    t.ok("Ctrl+C en el prompt no mata la shell", s.alive())
    s.line('echo "rc=$?"')
    t.ok("… y deja $? a 130", s.expect("rc=130", 3), s.text()[-300:])
    s.send(b"\x1c")
    time.sleep(0.3)
    t.ok("Ctrl+\\ en el prompt no hace nada", s.alive() and _sync(s, "QUITOK"), s.text()[-300:])
    s.send(CTRL_Z)
    time.sleep(0.3)
    t.ok("Ctrl+Z en el prompt no detiene la shell", s.alive() and _sync(s, "TSTPOK"), s.text()[-300:])
    s.consume()
    s.line("sleep 30")
    time.sleep(0.6)
    t0 = time.monotonic()
    s.send(CTRL_C)
    s.line('echo "rc=$?"')
    t.ok("Ctrl+C mata el programa en foreground", s.expect("rc=130", 4) and time.monotonic() - t0 < 4,
         s.text()[-300:])
    t.ok("… y la shell sigue viva", s.alive())
    s.consume()
    s.line("cat")
    time.sleep(0.5)
    s.send(CTRL_BSL)
    s.line('echo "rc=$?"')
    t.ok("Ctrl+\\ sobre cat → rc 131", s.expect("rc=131", 4), s.text()[-300:])
    t.ok("… muestra «Quit»", "Quit" in s.text(), s.text()[-300:])
    s.consume()
    s.line("cat")
    time.sleep(0.4)
    s.line("linea")
    s.send(CTRL_D)
    t.ok("Ctrl+D dentro de cat termina cat, no la shell", _sync(s, "CTRLD1") and s.alive(), s.text()[-300:])
    time.sleep(0.4)                     # deja que la shell vuelva a leer del prompt
    s.send(CTRL_D)
    rc = s.wait(4)
    t.ok("Ctrl+D en el prompt sale de la shell", rc is not None, "la shell sigue viva")


@exercise("ex04", "job control", weight=5)
def ex04(t):
    b = _build(t)
    s = PtySession([b], cwd=t.tmp, env=_env(t))
    t.defer(s.close)
    t.require("arranca en una terminal", _sync(s, "INICIO"), s.text()[-500:])
    s.consume()
    s.line("sleep 31 &")
    t.ok("`cmd &` imprime [n] PGID", s.expect(b"[1]", 3)
         and re.search(r"\[1\]\s+\d+", s.text()) is not None, s.text()[-300:])
    t.ok("… y devuelve el prompt al instante", _sync(s, "BGFAST", 2), s.text()[-300:])
    s.consume()
    s.line("sleep 42")
    time.sleep(0.6)
    s.send(CTRL_Z)
    t.ok("Ctrl+Z detiene el job: «Stopped»", s.expect("Stopped", 3), s.text()[-300:])
    t.ok("… y la shell recupera la terminal", _sync(s, "AFTERZ", 3), s.text()[-300:])
    s.consume()
    s.line("jobs")
    t.ok("`jobs` lista ambos jobs", _sync(s, "JOBS1") and "sleep 31" in s.text() and "sleep 42" in s.text(),
         s.text()[-400:])
    t.ok("`jobs` muestra Running y Stopped", "Running" in s.text() and "Stopped" in s.text(), s.text()[-400:])
    s.consume()
    s.line("bg")
    time.sleep(0.4)
    s.line("jobs")
    _sync(s, "JOBS2")
    stopped_left = re.search(r"Stopped.*sleep 42", s.text())
    t.ok("`bg` reanuda el job detenido", stopped_left is None and "sleep 42" in s.text(), s.text()[-400:])
    s.consume()
    s.line("fg %2")
    time.sleep(0.6)
    t.ok("`fg %2` lo trae al foreground (bloquea el prompt)", not _sync(s, "NOPE01", 1.0), s.text()[-300:])
    s.send(CTRL_C)
    t.ok("Ctrl+C mata el job en foreground", s.expect("__NOPE01__", 3) or _sync(s, "AFTERFG", 3),
         s.text()[-300:])
    s.consume()
    s.line("fg")
    time.sleep(0.5)
    s.send(CTRL_C)
    t.ok("`fg` sin argumento trae el job actual", _sync(s, "FGNOARG", 3), s.text()[-300:])
    s.consume()
    s.line("sleep 1 &")
    time.sleep(1.8)
    s.line("")
    t.ok("aviso «Done» al terminar un job en background", s.expect("Done", 3), s.text()[-300:])
    s.consume()
    s.line("stty -g")
    _sync(s, "STTY1")
    before = s.text()
    s.consume()
    s.line("sleep 50")
    time.sleep(0.4)
    s.send(CTRL_Z)
    s.expect("Stopped", 3)
    s.line("stty -g")
    _sync(s, "STTY2")
    after = s.text()
    gb = re.findall(r"[0-9a-f]+(?::[0-9a-f]+){10,}", before)
    ga = re.findall(r"[0-9a-f]+(?::[0-9a-f]+){10,}", after)
    t.ok("atributos de la terminal restaurados tras Ctrl+Z", gb and ga and gb[-1] == ga[-1],
         f"antes: {gb[-1:]} después: {ga[-1:]}")
    t.manual("`vim` + Ctrl+Z + `fg`: la pantalla y el modo de terminal se recuperan")
    t.manual("`./psh &` lanzado desde bash no roba la terminal")
