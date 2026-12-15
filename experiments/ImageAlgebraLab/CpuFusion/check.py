"""Build only the standalone lab tests. No product dependencies."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
SUITES = [HERE.parent / f"phase{i}_{i+9}" / "test.cpp" for i in range(295, 356, 10)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--bench", type=Path, help="also run 4K/8K, saving a new CSV")
    args = parser.parse_args()
    if args.sanitize and args.bench:
        parser.error("run sanitizers and timing separately")
    flags = ["-std=c++17", "-ffp-contract=off", "-Wall", "-Wextra", "-Werror", "-fopenmp"]
    if args.sanitize:
        flags += ["-O1", "-g", "-fsanitize=address,undefined",
                  "-fno-sanitize-recover=all", "-fno-omit-frame-pointer", "-no-pie"]
    else:
        flags += ["-O3", "-march=native"]
    env = dict(os.environ, OMP_WAIT_POLICY="PASSIVE", OMP_DYNAMIC="FALSE")
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "test"

        def build(src):
            print(src.parent.name, src.name, flush=True)
            subprocess.run([env.get("CXX", "g++"), *flags, src, "-o", exe], check=True, env=env)

        for source in [*SUITES, HERE / "example.cpp", HERE / "audit_test.cpp"]:
            build(source)
            subprocess.run([exe], check=True, env=env)
        if args.bench:
            folder = SUITES[-1].parent
            build(folder / "bench.cpp")
            with args.bench.open("x") as out:
                subprocess.run([exe], stdout=out, check=True, env=env)
            import sys
            subprocess.run([sys.executable, folder / "report.py", args.bench], check=True)


if __name__ == "__main__":
    main()
