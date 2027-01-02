"""Run in the x64 VS environment. Keep binaries and measurements outside source."""
from collections import defaultdict
from pathlib import Path
from statistics import median
import argparse
import subprocess
from resident_shaders import build_pack

lab = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path)
parser.add_argument("--ldc", default="ldc2")
parser.add_argument("--dxc", default="dxc")
args = parser.parse_args()
folder = args.output.resolve()
folder.mkdir(parents=True, exist_ok=True)
build_pack(folder, args.dxc)
source = (lab.parents[1]/"Artifact/include/Render/ThickLineShaders.ixx").read_text(encoding="utf-8")
for stage in ("vs", "ps"):
    code = source.split("g_thickLine"+stage.upper()+' = R"HLSL(', 1)[1].split(')HLSL"', 1)[0]
    path = folder/("primitive."+stage+".hlsl")
    path.write_text(code, encoding="utf-8")
    subprocess.run([args.dxc, "-T", stage+"_6_0", "-E", "main", str(path),
                    "-Fo", "primitive."+stage], cwd=folder, check=True)
subprocess.run([args.ldc, "-O2", "-singleobj", "-J.", "-I="+str(lab),
                "-d-version=DX", "-of=displaycheck.exe", *[lab/(name+".d") for name in
                ("dx", "compute", "texdx", "residentdx", "graphicsdx", "native_device", "texture_upload", "displaycheck")],
                "d3d12.lib", "dxgi.lib"], cwd=folder, check=True)
subprocess.run([folder/"displaycheck.exe"], cwd=folder, check=True)
subprocess.run([args.ldc, "-O2", "-singleobj", "-J.", "-I="+str(lab),
                "-of=residentbench.exe", *[lab/(name+".d") for name in
                ("dx", "compute", "texdx", "residentdx", "residentbench")],
                "d3d12.lib"], cwd=folder, check=True)
result = subprocess.run([folder/"residentbench.exe"], cwd=folder, check=True,
                        stdout=subprocess.PIPE, text=True)
(folder/"native-batch.log").write_text(result.stdout, encoding="utf-8")
samples = defaultdict(list)
for line in result.stdout.splitlines():
    fields = line.split()
    if fields and fields[-1] == "verified":
        samples[" ".join(fields[:4])].append(float(fields[5].split("=")[1]))
if len(samples) != 12 or any(len(values) != 3 for values in samples.values()):
    raise RuntimeError("Incomplete playback sweep")
for name, values in samples.items():
    print(name, "median ms", median(values))
