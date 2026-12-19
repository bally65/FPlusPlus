"""Exercise the offline CUDA kit with host-only inputs and negative controls."""
from pathlib import Path
import os
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from vision import DEMO, TESTS, prepare

sys.path.insert(0, str(DEMO))
import portable


def rejects(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("invalid record was accepted")


def test(d):
    inputs = d / "modules"
    copies = [d / "first", d / "second"]
    source = TESTS / "vision.py"
    subprocess = [sys.executable, "-B"]
    sp.run([*subprocess, source, "--ptx", inputs], cwd=d, check=True, timeout=330, stdout=sp.DEVNULL)
    archives = []
    for dest in copies:
        sp.run([*subprocess, DEMO/"make_kit.py", inputs, dest], cwd=d, check=True, timeout=90)
        archives.append(dest/"FPlusPlus-CUDA-1.4.0.zip")
    assert archives[0].read_bytes() == archives[1].read_bytes()
    # Only extract our own freshly created archive with the expected paths.
    root = d / archives[0].stem
    with ZipFile(archives[0]) as z:
        expected = {root.name + "/" + item for item in portable.files() | {"MANIFEST.sha256"}}
        assert set(z.namelist()) == expected and len(z.infolist()) == len(expected)
        z.extractall(d)
    sp.run([*subprocess, root/"run.py", "--check"], cwd=d, check=True, timeout=150)
    kernel = root / "ptx/sm_80/layer2.ptx"
    before = kernel.read_bytes()
    kernel.write_bytes(before+b"\n")
    rejects(lambda: portable.check_sources(root))
    kernel.write_bytes(before)
    for target in portable.TARGETS:
        parsed = portable.parse_device(f"DRIVER_API 12000\nTARGET sm_{target}\nDEVICE test fixture\n")
        assert parsed["target"] == f"sm_{target}"
    rejects(lambda: portable.parse_device("DRIVER_API 12000\nTARGET sm_01\nDEVICE test fixture\n"))
    rejects(lambda: portable.parse_device("DRIVER_API 12000\nTARGET sm_80\nDEVICE \n"))
    # Bind the real application to the host conformance fixture only in this temporary directory.
    prepare(d)
    flags = [os.getenv("FC", "gfortran"), "-O2", "-std=f2018", "-ffp-contract=off",
             "-fno-fast-math", "-fcheck=all", "-DFPP_CPU_TRACE", "-DFPP_CUDA_PROFILE",
             "-J", d, "-I", d]
    sp.run([*flags, TESTS/"host_driver.f90", root/"vision/compare.F90", d/"driver.o",
            *(d/f"layer{i}.o" for i in range(1, 4)), "-o", d/"host-check"], cwd=d, check=True, timeout=160)
    output = sp.check_output([d/"host-check", root/"ptx/sm_80"], cwd=d, timeout=120,
                             env={**os.environ, "FPP_CUDA_ROTATION": "3"}, text=True)
    assert len(portable.parse_samples(output, 3, native=False)) == 10
    rejects(lambda: portable.parse_samples(output, 3))
    rejects(lambda: portable.parse_samples(output, 2, native=False))
    for marker in ("HOST_CLOCK", "CLASSES", "SLICE", "TOTAL", "PASS optional hidden"):
        corrupted = output.replace(marker, "MISSING", 1)
        rejects(lambda: portable.parse_samples(corrupted, 3, native=False))
    print("PASS reproducible portable kit, host-only profile and 10 negative controls including host rejection")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with TemporaryDirectory(prefix="Fpp kit ") as tmp:
        test(Path(tmp))
