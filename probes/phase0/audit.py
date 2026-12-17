"""Replay the native Sculta 0.4.7 audit with the local MINI presets."""
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZipFile

os.chdir(Path(__file__).resolve().parent)
SCULTA = Path("../../vendor/bin/sculta")
SLICER = "/Applications/Original Prusa Drivers/PrusaSlicer.app/Contents/MacOS/PrusaSlicer"


def run(*args, stdin=None):
    return subprocess.run(args, input=stdin, stdout=subprocess.PIPE, text=True, check=True).stdout


def record(name, data):
    Path(name + ".json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    return data


def observe(name, *args):
    return record(name, json.loads(run(SCULTA, *args)))


assert run(SCULTA, "--version").strip() == "sculta 0.4.7"
for topic in ("deform", "curves", "uv", "normals", "remesh", "scene"):
    assert run(SCULTA, "spec", "--topic", topic).startswith("Sculta-Pipe")

smoke = run(SCULTA, "eval", "--strict", "--out", "flange.glb", "--render", "flange.png",
            "--draw", "flange.svg", "flange.sculta")
Path("flange.txt").write_text(smoke)
for token in ("WT=ok", "NM=0", "B=0", "g=5", "loops=6", "planes(6)", "cylinders(5)"):
    assert token in smoke, token
features = observe("flange-inspect", "inspect", "--unit", "mm", "--json", "flange.glb")["features"]
assert all(abs(x - y) < 1e-5 for x, y in zip(features["size"], (40, 20, 4), strict=True))
assert len(features["cylinders"]) == 5

for stem, count, lo, hi in [
    ("pair", 2, [-6, -4, 0], [13, 4, 3]),
    ("last", 1, [7, -2, 0], [13, 2, 3]),
]:
    outputs = ",".join(stem + ext for ext in (".3mf", ".stl", ".step"))
    flags = ["--scene"] if count == 2 else []
    result = observe("eval" if flags else "last-eval", "eval", "--strict", "--critique",
                     "--json", *flags, "--out", outputs, "pair.sculta")
    assert result["ok"] and not result["boolean_approximate"]
    assert set(result["parts"]) == {"left", "right"}
    mesh = observe("inspect" if flags else "last-inspect", "inspect", "--json",
                   "--unit", "mm", stem + ".stl")["invariants"]
    assert mesh["watertight"] and mesh["components"] == count
    assert mesh["bbox_min"] == lo and mesh["bbox_max"] == hi
    with ZipFile(stem + ".3mf") as archive:
        model = ElementTree.fromstring(archive.read("3D/3dmodel.model"))
    assert model.get("unit") == "millimeter"
    assert len(model.findall(".//{*}object")) == len(model.findall(".//{*}item")) == count
    points = model.findall(".//{*}vertex")
    for axis, a, b in zip("xyz", lo, hi):
        coords = [float(v.get(axis)) for v in points]
        assert (min(coords), max(coords)) == (a, b)
    step = Path(stem + ".step").read_text()
    assert "SI_UNIT(.MILLI.,.METRE.)" in step and step.count("MANIFOLD_SOLID_BREP(") == count
    vertices = re.findall(r"VERTEX_POINT\('[^']*',#(\d+)\)", step)
    coords = dict(re.findall(r"#(\d+)=CARTESIAN_POINT\('',\(([^)]*)\)\)", step))
    axes = zip(*(list(map(float, coords[v].split(","))) for v in vertices))
    assert [(min(c), max(c)) for c in axes] == list(zip(lo, hi))

for ext in ("3mf", "step"):
    rejected = subprocess.run([SCULTA, "inspect", "--json", "pair." + ext],
                              capture_output=True, text=True)
    error = record("unsupported-" + ext, json.loads(rejected.stdout))
    assert rejected.returncode == 1 and error["ok"] is False

lint = observe("lint", "lint", "--json", "--profile", "print", "--report-disjoint", "pair.sculta")
assert lint["contacts"] == [dict(a="left", b="right", kind="Disjoint", min_distance=1)]
warn = observe("warning", "lint", "--json", "--contact-tolerance", "1.2", "pair.sculta")
assert not warn["clean"] and warn["contacts"][0]["kind"] == "NearGap"

calls = [("initialize", {}), ("tools/list", {})]
for tool, args in [
    ("eval", dict(code=Path("pair.sculta").read_text(), strict=True)),
    ("inspect", dict(part="left")), ("inspect", dict(lint=True)),
    ("tx", dict(action="checkpoint", tag="pair")),
    ("export", dict(scene=True, path="mcp.3mf")),
]:
    calls.append(("tools/call", dict(name=tool, arguments=args)))
requests = [dict(jsonrpc="2.0", id=i, method=m, params=p) for i, (m, p) in enumerate(calls, 1)]
responses = run(SCULTA.with_name("sculta-mcp"), "--root", str(Path.cwd()),
                stdin="".join(json.dumps(r) + "\n" for r in requests))
replies = record("mcp", [json.loads(line) for line in responses.splitlines()])
assert len(replies) == len(requests)
for reply in replies:
    assert "error" not in reply and not reply["result"].get("isError"), reply
assert Path("mcp.3mf").read_bytes() == Path("pair.3mf").read_bytes()

with TemporaryDirectory() as tmp:
    config, output = Path(tmp, "resolved.ini"), Path(tmp, "pair.gcode")
    run(SLICER, "--printer-profile", "Original Prusa MINI & MINI+",
        "--print-profile", "0.15mm QUALITY @MINI", "--material-profile", "Prusa PETG @MINI",
        "--center", "90,90", "--save", config, "--export-gcode", "--output", output, "pair.3mf")
    values = dict(line.split(" = ", 1) for line in config.read_text().splitlines() if " = " in line)
    keys = ("printer_settings_id", "filament_settings_id", "print_settings_id", "bed_shape",
            "max_print_height", "filament_type", "nozzle_diameter", "first_layer_height", "layer_height")
    record("slicer", {k: values[k].strip('"') for k in keys})
    assert [values[k] for k in keys[-4:]] == ["PETG", "0.4", "0.2", "0.15"]
    assert output.stat().st_size > 0
print("PASS: native CLI, exports, lint, MCP and MINI PETG dry slice")
