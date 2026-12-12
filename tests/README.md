# Test Suite · 84 Bss

Automated test harness for the **84 Bss** projects. It compiles each exercise, checks for forbidden symbols, compares outputs against reference tools (`cat`, `tail`, `ls`, `bash --posix`…), tests signals and job control inside a real pseudoterminal (PTY), loads kernel modules inside a VM, and stress-tests the HTTP server with hostile requests.

Uses Python 3.8+ and the standard library only—works locally, inside a VM, and in GitHub Actions.

> **Note on AI usage:** The initial scaffold of this test suite was generated with AI assistance and later reviewed, refined, and extended with additional edge cases. All project implementations, notes, and benchmarks in this repository are written manually.

## Usage

```sh
./tests/run                     # list projects and exercises
./tests/run rawio               # evaluate a project
./tests/run psh -v              # show every check in detail
./tests/run procs --only ex02,ex03
./tests/run fase1               # groups: fase1, fase2, fase3, all
./tests/run all --strict        # stop on the first KO
sudo ./tests/run ringdev        # phase 2: inside a VM and as root
```

Each run writes a full trace to `traces/<project>.trace` with every command executed, its exit code, duration, and failure details. The terminal summary shows the first cause of each KO.

| Option | Effect |
|---|---|
| `-v` | Show every check and failure details |
| `--strict` | Stop on the first KO exercise; remaining ones are marked "not graded" |
| `--only ex01,ex03` | Run only the specified exercises |
| `--path PATH` | Evaluate a project outside its default path |
| `--repo PATH` | Repository root (auto-detected by default) |
| `--allow-host` | Allow loading kernel modules outside a VM (**do not use on host**) |

Environment variables: `MOULI_FAST=1` (skip the 16 s slowloris test), `MOULI_LOOPS` (`insmod`/`rmmod` cycles, default 300), `MOULI_STRESS_SECS` (`rdstress` duration, default 20), `KDIR` (kernel headers path), and `CHECKPATCH` (path to `checkpatch.pl`).

## Results

- **OK**: all checks for the exercise passed.
- **KO**: at least one check failed. The first failure is shown on screen; all details are logged in the trace.
- **SKIP**: the environment cannot evaluate it (missing tool, not root, or not inside a VM). Excluded from the score.
- **MANUAL**: items requiring human review (explaining a kernel oops, defending a `NOTES.md`).

Exit status is `0` only if every evaluated exercise is OK, so it integrates directly with CI.

## What It Checks

| Project | Key Checks |
|---|---|
| `rawio` | Makefile flags, relink, forbidden `stdio`/`qsort` symbols (via `nm`), exact diff against `cat`/`tail`/`ls`, partial writes, 20 MiB files, `mtail` on a 16 GiB sparse file in < 0.5 s, multi-block output (> 4096 B), hard links, permissions, Valgrind with `--track-fds` (including error paths) |
| `procs` | Exit codes 126/127/128+n, `PATH` resolution, forbidden `exec*p`, 301-process pipelines, leaked FDs, `yes \| head`, bursts of 300 signals, zombies, Ctrl+Z / Ctrl+C in a PTY |
| `psh` | 60 cases compared against `bash --posix` (stdout, exit code, stderr), same corpus under ASan/UBSan, Ctrl+C / Ctrl+\\ / Ctrl+D in a PTY, `&`, Ctrl+Z, `jobs`, `bg`, `fg`, "Done", `termios` restoration |
| `ring0` | Warning-free build, `checkpatch.pl`, `modinfo`, 300 `insmod`/`rmmod` cycles, out-of-range parameters rejected, 2,000 concurrent `/proc` reads, clean kernel log |
| `ringdev` | Device node created by udev, `rmmod` while open, `EAGAIN`, atomicity ≤ 256 bytes, partial writes, blocking readers/writers, signals, `poll`, `ESPIPE`, `ENOTTY`, `EFAULT`, resize with/without `CAP_SYS_ADMIN`, concurrent `rdstress`, KASAN/lockdep |
| `pktwatch` | No BCC, CO-RE, `const volatile`, `udpv6_sendmsg`, real TCP / UDPv4 / UDPv6 process attribution, `-p` filter, `--packets`, clean BPF teardown on exit |
| `rhttpd` | `fmt`, `clippy -D warnings`, ≥ 40 tests, `forbid(unsafe_code)`, status codes 400/403/404/405/414/431/505, path traversal, pipelining, byte-by-byte requests, keep-alive, 100 concurrent clients, bounded memory, slowloris, graceful shutdown |

## Adding or Modifying Tests

Each project is a module under `tests/runner/projects/`. An exercise is a decorated function:

```python
@exercise("ex05", "my_exercise", path="ex05", weight=2)
def ex05(t):
    b = t.make(binary="prog")                       # make fclean + make + relink check
    t.forbidden(b, ["printf"])                      # imported symbols check
    t.expect("basic case", t.run([b, "x"]), out="x\n", rc=0)
    t.ok("custom condition", 2 + 2 == 4, "failure detail")
    t.valgrind("no leaks", [b, "x"])
    t.manual("item for peer review")
```

## Safety

Phase 2 exercises refuse to run if `systemd-detect-virt` does not detect a virtual machine.
The runner **never** loads `buggy.ko` (`ring0` ex04): that test is performed manually inside a VM with a snapshot.
