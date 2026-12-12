"""84 Bss · test runner

    ./tests/run rawio              evalúa un proyecto
    ./tests/run fase1 -v           evalúa una fase con detalle
    ./tests/run psh --only ex01    solo algunos ejercicios
    ./tests/run all --strict       para en el primer KO
"""
import argparse
import importlib
import os
import sys

from . import core
from .core import BOLD, DIM, KO, OK

PROJECTS = {
    "rawio": "01-rawio",
    "procs": "02-procs",
    "psh": "phase1-posix/03-psh",
    "ring0": "phase2-kernel/04-ring0",
    "ringdev": "phase2-kernel/05-ringdev",
    "pktwatch": "phase3-modern/06-pktwatch",
    "rhttpd": "phase3-modern/07-rhttpd",
}
GROUPS = {
    "fase1": ["rawio", "procs", "psh"],
    "fase2": ["ring0", "ringdev"],
    "fase3": ["pktwatch", "rhttpd"],
    "all": list(PROJECTS),
}

BANNER = r"""
   ___  _ _     ___
  ( _ )| | |   | _ ) ___ ___    test runner
  / _ \|_  _|  | _ \(_-<(_-<    from user space to Ring 0
  \___/  |_|   |___//__//__/
"""


def find_repo(start):
    d = os.path.abspath(start)
    markers = ("01-rawio", "02-procs", "phase1-posix", "phase2-kernel", "phase3-modern")
    while True:
        if os.path.isdir(os.path.join(d, "tests")) and any(
            os.path.isdir(os.path.join(d, p)) for p in markers
        ):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return os.path.abspath(start)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tests/run", description="Suite de tests de 84 Bss",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("targets", nargs="*", help="proyectos o grupos: " + ", ".join(list(PROJECTS) + list(GROUPS)))
    ap.add_argument("-v", "--verbose", action="store_true", help="muestra cada comprobación")
    ap.add_argument("--strict", action="store_true", help="para en el primer ejercicio KO (modo piscina)")
    ap.add_argument("--only", help="ejercicios concretos, separados por comas (ex01,ex03)")
    ap.add_argument("--repo", help="raíz del repositorio (por defecto se detecta)")
    ap.add_argument("--path", help="ruta del proyecto (solo con un proyecto)")
    ap.add_argument("--trace-dir", default=None, help="dónde guardar las trazas (por defecto ./traces)")
    ap.add_argument("--allow-host", action="store_true",
                    help="permite cargar módulos fuera de una VM (¡no lo hagas!)")
    ap.add_argument("--list", action="store_true", help="lista proyectos y ejercicios")
    opts = ap.parse_args(argv)
    opts.only = set(opts.only.split(",")) if opts.only else None

    for name in PROJECTS:
        importlib.import_module(f".projects.{name}", __package__)

    if opts.list or not opts.targets:
        print(BOLD(BANNER))
        for name, rel in PROJECTS.items():
            exs = core.REGISTRY.get(name, [])
            print(f"  {BOLD(name):<20} {DIM(rel)}")
            for e in exs:
                flags = " [root]" if e.needs_root else ""
                print(DIM(f"      {e.id}  {e.name}  (peso {e.weight}){flags}"))
        print(DIM("\n  Grupos: " + ", ".join(GROUPS)))
        return 0

    names = []
    for tgt in opts.targets:
        if tgt in GROUPS:
            names += GROUPS[tgt]
        elif tgt in PROJECTS:
            names.append(tgt)
        else:
            ap.error(f"proyecto desconocido: {tgt}")
    if opts.path and len(names) != 1:
        ap.error("--path solo se puede usar con un proyecto")

    repo = os.path.abspath(opts.repo) if opts.repo else find_repo(os.getcwd())
    opts.trace_dir = os.path.abspath(opts.trace_dir or os.path.join(repo, "traces"))
    print(BOLD(BANNER))
    all_ok = True
    summary = []
    for name in dict.fromkeys(names):
        pdir = os.path.abspath(opts.path) if opts.path else os.path.join(repo, PROJECTS[name])
        if not os.path.isdir(pdir):
            print(BOLD(f"\n▌ {name}") + "  " + KO("no encontrado") + DIM(f"  {pdir}"))
            summary.append((name, None))
            all_ok = False
            continue
        score, results = core.grade(name, pdir, opts)
        summary.append((name, score))
        all_ok &= all(r.status in ("ok", "skip") for r in results)
    if len(summary) > 1:
        print(BOLD("\n▌ Resumen"))
        for name, score in summary:
            s = "sin evaluar" if score is None else f"{score}/100"
            col = OK if score == 100 else KO
            print(f"  {name:<12} {col(s)}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
