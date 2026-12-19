"""Exercise compiler cache isolation with real translated programs."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import os
import shutil
import subprocess as sp

FXX = Path(__file__).resolve().parents[2]


def expect(condition, detail):
    if not condition:
        raise ValueError(detail)


def same_time(file, old, new):
    before = file.read_bytes()
    stamp = file.stat()
    expect(len(old) == len(new) and before.count(old) == 1, file.name)
    file.write_bytes(before.replace(old, new))
    os.utime(file, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    expect(file.stat().st_size == stamp.st_size and file.stat().st_mtime_ns == stamp.st_mtime_ns, "timestamps")


def exercise(d):
    tree = d / "來源 one"
    copy = d / "source two"
    bank = d / "共用 cache"
    bank.mkdir()
    tree.mkdir()
    for name in ("src", "stdlib", "tools/lsp"):
        shutil.copytree(FXX/name, tree/name, ignore=shutil.ignore_patterns("__pycache__", "build", "*.mod", "*.o"))
    shutil.copy2(FXX/"fpp", tree/"fpp")
    shutil.copytree(tree, copy)
    legacy = b"#!/bin/sh\necho 'unexpected flat cache access' >&2\nexit 99\n"
    for name in ("fplus", "repl", "fpp-package", "language-server"):
        (bank/name).write_bytes(legacy)
        (bank/name).chmod(0o700)
    caller = d / "compiler wrapper"
    log = d / "builds"
    real = shutil.which(os.environ.get("FC","gfortran"))
    expect(real, "Fortran compiler required")
    caller.write_text("""#!/bin/sh
set -eu
for word in "$@";do
  case "$word" in
    */src/tree.f90) echo front >>"$TEST_BUILDS";;
    -fsyntax-only)
      case "${TEST_SYNTAX:-}" in
        warning) echo 'test-only compiler warning' >&2;;
        reject) echo 'test-only compiler error' >&2;exit 17;;
      esac;;
  esac
done
exec "$TEST_FC" "$@"
""")
    caller.chmod(0o700)
    env = {**os.environ, "FPLUS_BUILD_DIR": str(bank), "FC": str(caller),
           "TEST_FC": real, "TEST_BUILDS": str(log), "FPP_FRONT_CHECKS": "1"}
    bad = d/"unknown.fplus"
    bad.write_text("print(never_defined)\n")
    valid = d/"valid.fplus"
    valid.write_text("for i: i64 in range(i64(9007199254740993),i64(9007199254740996)):\n    print(i)\n")

    def run(*args, root=tree, status=0, changes=None):
        reply = sp.run([root/"fpp", *args], cwd=d, env={**env, **(changes or {})},
                       capture_output=True, text=True, timeout=300)
        if status == 0:
            expect(reply.returncode == 0, (args, reply.stderr[-800:]))
            return reply.stdout
        expect(reply.returncode > 0 and "unexpected flat cache" not in reply.stderr, (args, reply.stderr))
        return reply.stderr

    def path(root=tree, role="fplus"):
        result = Path(run("compiler-path", role, root=root).rstrip("\n"))
        expect(result.is_relative_to(bank/"tools-v2") and result.is_file() and not result.is_symlink(), role)
        digest = result.with_suffix(".sha256").read_text().strip()
        expect(hashlib.sha256(result.read_bytes()).hexdigest() == digest, role)
        return result

    def concurrent():
        with ThreadPoolExecutor(max_workers=10) as pool:
            paths = list(pool.map(lambda _: path(), range(10)))
        expect(len(set(paths)) == 1, "concurrent tools")
        return paths[0]

    first = concurrent()
    expect(log.read_text().splitlines() == ["front"], "duplicate compiler builds")
    expect(path(copy) == first, "identical inputs")
    expect([int(s) for s in run("run",valid,"--cpu","--deny-unsafe").split()] ==
           list(range(2**53+1,2**53+4)), "checked i64")
    print("PASS ten concurrent cold requests, one real compiler build, 1.3 flat file unused", flush=True)

    original = b"undefined variable "
    alternate = b"undefined argument "
    changed = copy/"src/container_parser.inc"
    same_time(changed,original,alternate)
    second = path(copy)
    expect(first != second, "source change missed")
    def check(i):
        a = i % 2 == 0
        diagnostic = run("check",bad,root=tree if a else copy,status=1)
        expect((original if a else alternate).decode() + "never_defined" in diagnostic, diagnostic)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(check, range(32)))
    same_time(changed,alternate,original)
    expect(path(copy)==first and len(log.read_text().splitlines())==2, "same-time rollback")
    print("PASS changed include at identical size and time, 32 alternating checks, rollback hit", flush=True)

    first.write_bytes(legacy)
    expect(concurrent()==first and first.read_bytes()!=legacy, "repair failed")
    expect(len(log.read_text().splitlines())==3, "repair count")
    first.with_suffix(".sha256").unlink()
    expect(path()==first and len(log.read_text().splitlines())==4, "receipt repair")
    print("PASS ten concurrent repair requests, one rebuild, missing checksum repaired", flush=True)

    # Both runs must invoke the checker if it warned or failed previously.
    for _ in range(2):
        failure=run("check",valid,"--cache","--stats",status=1,changes={"TEST_SYNTAX":"reject"})
        expect("test-only compiler error" in failure and "syntax miss" in failure, "error was cached")
        p=sp.run([tree/"fpp","check",valid,"--cache","--stats"],cwd=d,
                 env={**env,"TEST_SYNTAX":"warning"},text=True,capture_output=True,timeout=90)
        expect(p.returncode==0 and "test-only compiler warning" in p.stderr and "syntax miss" in p.stderr,
               "warning was suppressed")
    print("PASS warned and failed syntax passes were never reused",flush=True)
    salted=Path(run("compiler-path", changes={"FPP_TOOL_SALT":"other-toolchain"}).strip())
    expect(salted != first and path()==first,"custom compiler identity")
    print("PASS explicit toolchain identity change and return to the original cache",flush=True)

    victim=d/"unrelated"
    victim.write_bytes(b"keep")
    first.unlink()
    first.symlink_to(victim)
    expect("unexpected host cache entry" in run("compiler-path", status=1), "link accepted")
    expect(victim.read_bytes()==b"keep", "unexpected write")
    first.unlink()
    expect("FPP_FRONT_CHECKS" in run("compiler-path",status=1,changes={"FPP_FRONT_CHECKS":"2"}), "bad flags")
    expect("usage:" in run("compiler-path","other",status=1), "bad role")
    print("PASS link refusal, unchanged unrelated file, unsupported flags and tool names", flush=True)

    for role in ("repl","fpp-package"):
        tool=path(role=role)
        expect(path(role=role)==tool and tool.name==role, role)
    service=Path(run("lsp","--build-only").strip())
    expect(service.name=="language-server" and service.is_relative_to(bank/"tools-v2"), "language server")
    expect(run("lsp","--build-only").strip()==str(service), "server hit")
    for name in ("fplus","repl","fpp-package","language-server"):
        expect((bank/name).read_bytes()==legacy, "legacy cache modified")
    print("PASS compiler, REPL, package resolver and language server coexist with all four legacy files")


if __name__ == "__main__":
    from cache_modes import exercise as check_modes
    with TemporaryDirectory(prefix="Fpp host cache ") as tmp:
        exercise(Path(tmp))
    with TemporaryDirectory(prefix="Fpp 檢查 [a] ") as tmp:
        check_modes(Path(tmp))
