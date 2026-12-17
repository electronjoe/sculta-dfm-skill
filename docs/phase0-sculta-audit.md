# Phase 0 • Sculta 0.4.7 on Apple Silicon

**Result** — The native CLI, MCP server and local PrusaSlicer completed the smoke tests. Sculta can verify geometry and export assemblies. The optional print auditor lacks a MINI profile. A clean native lint result alone cannot certify a MINI print.

## Reproduce the audit

Run `uv run --no-project probes/phase0/audit.py` from the repo root. The [script](../probes/phase0/audit.py) regenerates [evidence](../probes/phase0/) using the Python standard library. Timing fields may vary. The intentional single-part control emits a warning about omitting `--scene`.

- Followed the [setup guide](https://raw.githubusercontent.com/wrong-nebula/sculta/main/docs/agent-setup.md). Neither Sculta nor Cargo was on PATH at initial setup. Node v26.15.0 ran `npx -y sculta-3d --version` successfully (0.4.7), but its WASM help omitted standalone file inspection.
- Used the [native release](https://github.com/wrong-nebula/sculta/releases/tag/v0.4.7) for the audit. Extracted `sculta` and `sculta-mcp` into ignored `vendor/bin/`. Verified `sculta-macos-aarch64.tar.gz` against the release checksum `5dad2c36edd2341759995ee164d1462e0f54d67aeedbf73d1cc2a4467e7ae554`. Both report 0.4.7. No global install, shell edits or Codex configuration changes.
- Cloned [upstream](https://github.com/wrong-nebula/sculta/tree/v0.4.7) into ignored `vendor/sculta/` as an unmodified reference. Checked out tag `v0.4.7` at `72f85d57e766fcaab7cf7d23e638c77cd653566a` because main was already 0.4.8-dev. On a fresh machine restore these two vendor directories before replaying.

## Local PETG preset

PrusaSlicer 2.9.6 reported the [resolved settings](../probes/phase0/slicer.json) for the three presets selected in the local PrusaSlicer.ini. The owner confirmed an Original Prusa MINI+ with the original factory nozzle. Keep the shared `Original Prusa MINI & MINI+` preset for slicing. It specifies a 0.4 mm nozzle and a 180 × 180 × 180 mm build volume. The first layer ends at 0.20 mm. Subsequent layer boundaries follow 0.20 + 0.15 × n mm for fixed layers. Two regular layers span 0.30 mm.

The uncentered test scene failed with “All objects are outside of the print volume.” Centering it succeeded. Replay from `probes/phase0/` with a temporary output directory. No job was sent to a printer.

```sh
d=$(mktemp -d)
"/Applications/Original Prusa Drivers/PrusaSlicer.app/Contents/MacOS/PrusaSlicer" \
  --printer-profile "Original Prusa MINI & MINI+" \
  --print-profile "0.15mm QUALITY @MINI" --material-profile "Prusa PETG @MINI" \
  --center 90,90 --save "$d/resolved.ini" --export-gcode --output "$d/pair.gcode" pair.3mf
```

## Native commands and evidence

From `probes/phase0/`, use the following commands.

```sh
s=../../vendor/bin/sculta
"$s" --version
"$s" --help
"$s" spec
for topic in deform curves uv normals remesh scene; do "$s" spec --topic "$topic"; done
"$s" eval --strict --out flange.glb --render flange.png --draw flange.svg flange.sculta
"$s" inspect --unit mm --json flange.glb
"$s" eval --strict --critique --json --scene --out pair.3mf,pair.stl,pair.step pair.sculta
"$s" eval --strict --critique --json --out last.3mf,last.stl,last.step pair.sculta
"$s" lint --json --profile print --report-disjoint pair.sculta
"$s" lint --json --contact-tolerance 1.2 pair.sculta
"$s" inspect --json --unit mm pair.stl
```

[SKILL.md](https://github.com/wrong-nebula/sculta/blob/v0.4.7/SKILL.md) covers recipes, batched cuts, local helper names, bevel order and strict validation. [AGENTS.md](https://github.com/wrong-nebula/sculta/blob/v0.4.7/AGENTS.md) explains stateful edits, rollback, stale exports and checking invariants. The live spec confirms Z-up, default metres, `units("mm")`, pipes and named parts. Topics cover solidification/deformation, paths and sketch holes, normals/UVs (aliases), remeshing/import and scene groups/instances.

| Test | Observed result |
| --- | --- |
| [Five-hole flange](../probes/phase0/flange.png) | Strict pass, watertight, zero boundary and non-manifold edges, genus 5, six section loops, six planes and five bores. GLB inspection recovered 40 × 20 × 4 mm within 0.00001 mm. |
| [Two boxes](../probes/phase0/pair.sculta) | Both strict runs listed both parts. Only the scene export contained both. Overall size 19 × 8 × 3 mm versus 6 × 4 × 3 mm for the last part. |
| 3MF | Millimeter XML unit, two named objects and two build items with scene, one object and item without. Checked vertex bounds. |
| STL | Unitless coordinates. Explicit mm inspection gave two watertight components totaling 360 mm³ versus one of 72 mm³. No part names. |
| STEP | Millimetre SI declaration, two named manifold solids versus one generic solid. Verified vertex bounds and entity counts. No CAD kernel round trip. |
| File inspection | GLB, OBJ and STL supported per help. Tested 3MF and STEP each returned exit 1 with `{ok:false,error:string}`. |
| Contacts | Default critique omitted the separated pair. Explicit disjoint reporting measured 1 mm. Setting a 1.2 mm tolerance yielded NearGap and GRAZING_GAP with exit **0**. Parse clean, findings and contacts. |

CLI exit codes per help are 0 success, 1 script/I/O/export failure, 2 usage, 3 strict invariant failure. Strict rejects non-manifold meshes and perturbed Booleans. Print lint adjusts relative wall, aspect, degeneracy and contact thresholds. The default print near-gap window is 0.0005 times the pair bounding-box diagonal. It has no MINI or PETG input.

## JSON shapes in this run

See [eval](../probes/phase0/eval.json), [lint](../probes/phase0/lint.json), [warning](../probes/phase0/warning.json), [STL inspect](../probes/phase0/inspect.json) and [GLB inspect](../probes/phase0/flange-inspect.json) for complete payloads. Below, V is a triple of numbers, S a string, N a number, I an integer and B a boolean. Fields grouped with commas share the following type.

```text
eval --strict --critique --json
  ok,boolean_approximate:B  elapsed_ms:N  parts:map<S,Invariants>
  diff,text:S  warnings:S[]  lint:Report
lint --json
  all Report fields at root + boolean_approximate:B  warnings:S[]
Report
  clean:B  findings:{code:S,message:S,part:S,severity:"warn"|"info"}[]
  contacts:{a:S,b:S,kind:"Intersecting"|"FlushContact"|"NearGap"|"Disjoint",min_distance:N}[]
inspect --json
  ok:B  elapsed_ms:N  part,text,unit:S  invariants:Invariants  features:Features
Invariants
  verts,edges,faces,tris,euler,genus,components,non_manifold_edges,non_manifold_verts,
  boundary_edges,degenerate_faces,nan_verts:I
  watertight,consistent_winding:B  signed_volume,volume,surface_area:N
  bbox_min,bbox_max,size:V  tags:map<S,I>
Features
  bbox_min,bbox_max,size,center:V  surface_area:N  symmetry:[B,B,B]
  wall_thickness:null|{min:N,p01:N,median:N,samples:I}
  planes:{orientation:S,normal:V,offset:N,area:N,centroid:V,bbox_min:V,bbox_max:V,span:V,face_count:I}[]
  cylinders:{kind:S,axis_label:S,axis:V,center:V,radius:N,diameter:N,height:N,arc_deg:N,face_count:I}[]
```

The [stdio transcript](../probes/phase0/mcp.json) includes exact tool input schemas and responses. Run `../../vendor/bin/sculta-mcp --root "$PWD"` in the probe directory. The replay sends JSON-RPC initialize, tools/list and tools/call for strict eval with the pair source, inspect by part, inspect with lint=true, tx checkpoint and export with scene=true. All passed. Tool results contain text in `result.content[]` and an `isError` flag. The MCP 3MF matched the CLI scene byte for byte. MCP inspect operates on the live scene. Use CLI JSON for structured checks.

## Optional sculta-print build and source review

The [workspace](https://github.com/wrong-nebula/sculta/blob/v0.4.7/Cargo.toml) excludes this package from default members. The release archive contained only sculta and sculta-mcp. The [print crate](https://github.com/wrong-nebula/sculta/tree/v0.4.7/crates/sculta-print) declares its own version 0.4.2. It requires a separate package build, with no feature switch. The locked release build succeeded with Cargo and rustc 1.86.0. The binary reported 0.4.2. Its FDM profile list returned 14 printers, including only the MK4S, CORE One and XL from Prusa. MCP tools/list confirmed the four tools below. The individual DFM algorithms were reviewed in source. No substitute printer was used to validate the MINI+.

```sh
cargo build --manifest-path vendor/sculta/Cargo.toml --locked --release -p sculta-print --target-dir vendor/build
p=vendor/build/release/sculta-print
"$p" --version
"$p" profiles --tech fdm --json
"$p" --mcp --root "$PWD"
```

[main.rs](https://github.com/wrong-nebula/sculta/blob/v0.4.7/crates/sculta-print/src/main.rs) exposes `check` (optional heatmap), `orient` (optional output), `export` (3MF/STEP/STL/OBJ/GLB, optional orientation) and `profiles`. Check and orient accept `--printer ID --material PETG --unit mm --nozzle 0.4 --layer-height 0.15 --json --detail full --include-faces`. The separate MCP server advertises print_check, print_prep, print_export and print_profiles.

[profiles.rs](https://github.com/wrong-nebula/sculta/blob/v0.4.7/crates/sculta-print/src/profiles.rs) contains 18 printer IDs.

- FDM — bambu_a1_mini, bambu_a1, bambu_p1s, bambu_x1c, bambu_h2d_single, bambu_h2d_dual, prusa_mk4s, prusa_core_one, prusa_xl, voron_24_250, voron_24_300, voron_24_350, creality_k1c, creality_k2_plus
- Other — elegoo_mars_5_ultra, elegoo_saturn_4_ultra, formlabs_form_4, formlabs_fuse_1p

**No Prusa MINI profile.** The default is bambu_p1s. Nozzle and layer overrides leave printer geometry and limits unchanged. The generic PETG entry supplies 45° overhang, 18 mm bridge, 0.84 mm wall and 0.25 mm clearance thresholds. These are software assumptions pending calibration. The crate also has heat insert tables including two M3 variants.

[dfm.rs](https://github.com/wrong-nebula/sculta/blob/v0.4.7/crates/sculta-print/src/dfm.rs) reports pass, warn, fail or skipped for nine checks. The full report includes printable, printer_id, material_id, checks, issues, stats and face_severities. Issues can carry face indices, location, measurement and threshold.

| Check | Scope |
| --- | --- |
| watertight | Mesh validity and manifold invariants |
| build_volume | Usable bounds and printer exclusion zones |
| bed_adhesion | Contact area, projected center of mass in support hull, height relative to minimum hull width |
| bridges | Connected ceilings, support chains, unsupported cantilevers and spans |
| overhangs | Face normals and affected area, excluding bed, bridge and ceiling faces |
| floating_islands | Connectivity and sampled slice support |
| wall_thickness | Sampled opposing surfaces and thin features, optionally skipped |
| clearance | Pairwise scene intersection and distance. Single-mesh pass does not establish moving-body gaps. |
| material_and_swaps | Process, enclosure, nozzle, slots, swap and purge estimates |

For FDM the default angle limit is the lower printer/material limit, measured from vertical. A downward normal with Z below −sin(limit) triggers classification. Critical starts beyond min(limit + 15°, 85°). Below min(layer height × nozzle diameter, 1 mm²) total flagged area passes. Otherwise ≥4 mm² critical area fails and the remaining cases warn.

[orient.rs](https://github.com/wrong-nebula/sculta/blob/v0.4.7/crates/sculta-print/src/orient.rs) tests axes, planar clusters and hull facets with yaw adjustments. Fast scoring considers fit, adhesion, islands, ceilings, overhangs, support volume proxy, height and material changes. It audits the winning orientation again. Load direction remains a design input.

**Open gaps** — MINI-specific limits, first-layer fusion, layer-grid checks, joint travel, penetration depth and protected hardware dimensions remain unverified. Slicing proved preset resolution and toolpath generation only. No physical calibration or Phase 1 stress tests have run.
