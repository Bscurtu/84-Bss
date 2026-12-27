# 84-Bss — From User Space to Ring 0

A hands-on Linux systems programming track composed of **7 progressive projects**: from raw POSIX syscalls without `stdio` to Linux kernel modules, eBPF instrumentation, and an `unsafe`-free HTTP server in Rust.

Each module follows its specification in [`subject/en/`](./subject/en) (English) and [`subject/es/`](./subject/es) (Spanish), accompanied by technical notes (`NOTES.md`), benchmarks (`BENCH.md`), and an automated test suite.

---

## Roadmap & Progress

| # | Project | Phase | Key Concepts | Status |
|---|---|---|---|---|
| 01 | [`01-rawio`](./01-rawio) | 1 · POSIX | Syscalls (`open`, `read`, `write`, `lseek`, `lstat`), file descriptors, partial writes, `strace`, buffering | ✅ Tested and ready |
| 02 | [`02-procs`](./02-procs) | 1 · POSIX | `fork`, `execve`, `wait4`, `PATH` resolution, pipelines, signals (`sigaction`), process groups | ⚠️ Happy finished |
| 03 | `03-psh` | 1 · POSIX | Full POSIX shell: parser, pipelines, redirections, signals, job control (`tcsetpgrp`) | ⏳ Planned |
| 04 | `04-ring0` | 2 · Kernel | VM workflow, first LKM, module parameters, `/proc`, kernel oops analysis | ⏳ Planned |
| 05 | `05-ringdev` | 2 · Kernel | Character device driver, `copy_to_user`, concurrency, wait queues, `poll`, `ioctl` | ⏳ Planned |
| 06 | `06-pktwatch` | 3 · eBPF | `libbpf`, CO-RE, kprobes/fentry, BPF maps, verifier, per-process network accounting | ⏳ Planned |
| 07 | `07-rhttpd` | 3 · Rust | Ownership, concurrency, robust HTTP parser, `#![forbid(unsafe_code)]`, fuzzing & hardening | ⏳ Planned |

* `Happy finished` means that all the test are OK, but some edge cases can be added and code improved

---

## Implemented Projects

### `01-rawio` — Syscalls, File Descriptors & Filesystem
Minimal reimplementations of classic Unix utilities in pure C **without `stdio.h`**:
- **`ex00` (`NOTES.md`)**: `strace`-based analysis of process startup (`execve`, `brk`, `mmap`, `mprotect`, `openat`, terminal vs. file buffering).
- **`ex01` (`mcat`)**: Concatenates files and `stdin` (`-`) while properly handling partial writes and `EINTR`.
- **`ex02` (`mcp` + `BENCH.md`)**: Copies regular files preserving permissions, rejects same-file / hard-link copies (`st_dev` + `st_ino`), cleans up on failure, and benchmarks buffer sizes (64 B to 1 MiB) using `strace -c`.
- **`ex03` (`mtail`)**: Reverse block-by-block reading with `lseek` for instant lookup on multi-GiB files, plus a circular buffer fallback for non-seekable streams (pipes).
- **`ex04` (`mls`)**: Directory listing with `-a` and `-l` matching `LC_ALL=C ls -l` (special permission bits `s/S/t/T`, symlinks via `lstat`/`readlink`, aligned columns, sorting, and 1 KiB block totals).

### `02-procs` — Processes, Pipes & Signals
- **`ex00` (`family`)**: Spawning and reaping child processes with `fork` and `waitpid`, plus zombie/subreaper analysis.
- **`ex01` (`run`)**: Manual `PATH` resolution, `execve`, exit/signal status decoding, and resource usage via `wait4`.
- **`ex02` (`pipeline`)**: Chaining N commands with `pipe` and `dup2`.
- **`ex03` (`sigtour`)**: Signal handler with `sigaction`
- **`ex04` (`pgdemo`)**: Simple job control, with terminal ownership between father and child.

---

## Building & Testing

Each exercise provides its own `Makefile`:

```sh
cd 01-rawio/ex01 && make
```

I have recently added to this repository an automated verification suite in [`tests/`](./tests/README.md) (Python 3.8+, standard library only) that compiles with strict flags, checks for forbidden symbols via `nm`, diffs outputs against GNU reference utilities, and runs Valgrind (`--track-fds=yes`):

> **Note on AI usage:** The automated test harness in `tests/` was scaffolded with AI assistance and then reviewed and extended with additional edge cases. All project implementations, notes, and benchmarks are written manually. Also the subjects where mostly created, translated and reviewed with use of AI.

```sh
./tests/run --list              # list projects and exercises
./tests/run rawio -v            # run 01-rawio with verbose output
./tests/run procs --only ex01   # run a specific exercise
./tests/run fase1               # run all Phase 1 projects
```

---

## Environment ##

- **Phase 1 (POSIX):** WSL2 in Windows 11, with `gcc`/`clang`, `make`, `valgrind`, `strace`.
- **Phase 2 (Kernel):** Dedicated VM (QEMU/KVM, VirtualBox, or UTM) with kernel headers (to be decided).
- **Phase 3 (eBPF / Rust):** Linux kernel ≥ 5.15 with BTF enabled, `clang`, `llvm`, `libbpf-dev`, `bpftool`, and `rustup`.

## What is OFS folder? ##
While doing these projects I noticed that, while they are deep and interesting, I'm missing related topics. The main one is C-Make, and thats the excuse of doing the folder.
I will be adding parts every time one comes up.
PD: OFS -> Out oF Scope (just because OOS is not as cool).

### Index: ###
>1. CMake
>2. Linux kernel coding style
>3. Improve in binary operations
>4. Page faults and, can coding differently change how many the program suffers?

### Why Cmake ###
CMake is a tool to generate the "building" files for more platforms. It can work in lots of platforms to ensure your code is protable, and as this comment states:
``CMake itself also provides some nice features like dependency detection, library interface management, or integration with CTest, CDash and CPack.``

### Linux Kernel coding style ###
In these proyects I've used my own coding style, I feel confortable with it but I will try to add standard features to make it more readable and easier to understand. There seems to be some disagrement in the coding styles:
> **From: kernel newbies:**
>First off, I'd suggest printing out a copy of the GNU coding standards, and NOT read it. Burn them, it's a great symbolic gesture.

## Gitattributes ##
Just after uploading pgdemo I looked to github, to see how the repo looked. I have seen before that GitHub stated the repo as mainly Python. I did not care, but after seeing it today and a little search was done, I discovered that you can just set folders and also specific files to not be detected: \
Source: https://github.com/orgs/community/discussions/23333 & https://dev.to/katkelly/changing-your-repo-s-language-in-github-5gjo
So I added this: `tests/** linguist-vendored` to de .gitattributes, I hope it works, I have never used it before.