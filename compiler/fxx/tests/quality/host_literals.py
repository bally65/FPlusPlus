"""Check identical source generation and bit-accurate literal round trips across hosts."""
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess as sp
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[4]
COMPILER = ROOT / "compiler/fxx"
SRC = COMPILER / "src"
FLAGS = ["-O1", "-ffp-contract=off", "-fno-fast-math"]
ENV = {**os.environ, "FPLUS_RUNTIME": str(SRC / "runtime"), "FPLUS_STDLIB": str(COMPILER / "stdlib")}


def run(cmd, directory):
    sp.run(cmd, cwd=directory, env=ENV, check=True, timeout=360)


def generate(folder):
    gen = random.Random(995874)
    source = []
    data = {}
    for bits, fmt, scale in [(32, ">f", 23), (64, ">d", 52)]:
        max_exp = (1 << (bits - scale - 1)) - 1
        sign = 1 << (bits - 1)
        edge = [0, 1, (1 << scale) - 1, 1 << scale, (max_exp << scale) - 1]
        patterns = [q | flag for flag in (0, sign) for q in edge]
        while len(patterns) < 1024:
            k = gen.getrandbits(bits)
            if ((k >> scale) & max_exp) != max_exp:
                patterns.append(k)
        for j in range(0, len(patterns), 32):
            path = f"literal{bits}_{j}.csv"
            values = [n.to_bytes(bits // 8, "big") for n in patterns[j:j+32]]
            numbers = [format(struct.unpack(fmt, raw)[0], ".17e") for raw in values]
            if bits == 64:
                numbers = ["f64(" + s + ")" for s in numbers]
            source.append('save_csv("' + path + '",[' + ",".join(numbers) + "])")
            data[path] = (fmt, values)
    file = folder / "values.fplus"
    file.write_text("\n".join(source) + "\n")
    return file, data


def verify(d):
    file, data = generate(d)
    corpus = [file] + [COMPILER / "tests/v14" / (name + ".fplus") for name in
                       ("axis", "control", "tensors", "fields", "tensor_paths", "integers", "recursive", "range64")]
    first = {}
    for kind, compiler in [("gnu", os.getenv("GFORTRAN", "gfortran")), ("llvm", os.getenv("FLANG", "flang"))]:
        if not shutil.which(compiler):
            raise RuntimeError("missing " + compiler)
        folder = d / kind
        folder.mkdir()
        frontend = folder / "front"
        run([compiler, *FLAGS, "-I", SRC, *(SRC / (s + ".f90") for s in
             ("tree", "parser", "lower", "llvm", "main")), "-o", frontend], folder)
        for src in corpus:
            output = folder / (src.stem + ".f90")
            run([frontend, src, "cpu", output, folder / "unused"], folder)
            code = output.read_bytes()
            if first.setdefault(src, code) != code:
                raise ValueError("host source differs for " + src.name)
        driver = folder / "test"
        run([compiler, *FLAGS, folder / "values.f90", "-o", driver], folder)
        run([driver], folder)
        count = 0
        for name, (fmt, values) in data.items():
            text = (folder / name).read_text().replace(",", " ").split()
            for i, (obtained, expected) in enumerate(zip(text, values, strict=True)):
                if struct.pack(fmt, float(obtained)) != expected:
                    raise ValueError((kind, name, i, obtained, expected.hex()))
                count += 1
        print("PASS", kind, count, "finite literal bit patterns including signed zeros and subnormals", flush=True)
    print("PASS", len(corpus), "identical GNU and LLVM host translations")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="F++ compiler literals ") as path:
        verify(Path(path))
