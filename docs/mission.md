# Mission: Test Sculta and Build a Verified Agentic 3D-Printing DFM Skill

You are helping me evaluate **Sculta** (`https://github.com/wrong-nebula/sculta`) as an agentic CAD engine for functional 3D printing, and build a reusable, verification-backed Agent Skill (`SKILL.md` + `references/` + `scripts/` + `evals/`) that adapts best-in-class Design for Manufacturing (DFM) practices to Sculta-Pipe.

## Target Configuration
- **Printer:** Original Prusa MINI+ (owner confirmed). Build volume 180 × 180 × 180 mm.
- **Nozzle and layers:** Original factory 0.4 mm nozzle. The `0.15mm QUALITY @MINI` preset uses a 0.20 mm first layer and 0.15 mm thereafter.
- **Material:** PETG (`Prusa PETG @MINI`), matching the last local selection.
- **Processes:** FDM/FFF filament printing only for v1. Secondary processes are other manufacturing methods such as SLA resin or SLS powder printing. Treat those as background in later research.
- **Local slicer:** PrusaSlicer 2.9.6 at `/Applications/Original Prusa Drivers/PrusaSlicer.app/Contents/MacOS/PrusaSlicer`. See the [Phase 0 audit](phase0-sculta-audit.md) for the tested invocation.
- **Agent harness:** Codex.
- **External checks:** Python managed with `uv`.

## Operating Rules (Strict)
1. **Work in gated phases.** At the end of each phase, present a concise evidence-backed summary (commands run, pass/fail outcomes, artifacts created, open gaps) and **STOP for my approval** before starting the next phase.
2. **Never guess Sculta syntax or CLI flags.** Always verify against the installed binary (`sculta spec`, `sculta --help`, and upstream repo source).
3. **Prefer deterministic checks over prose rules.** Whenever a DFM constraint (watertightness, wall thickness, overhangs, floating islands, part clashes, clearance gaps, Z-layer quantization) can be checked mathematically on the compiled geometry, enforce it in code or native Sculta commands rather than relying on LLM self-review.
4. **No silent dimension hallucinations.** Every real-world fastener, insert, bearing, or hardware cutout must come from a standard table, a reference STEP/mesh, or an explicit user measurement.
5. **Preserve reproducibility.** Keep all test scripts, rendered previews, exported `.3mf` files, and JSON lint/inspect outputs in organized workspace folders (`probes/`, `skill/`, `evals/`).

---

## Phase 0: Environment Setup & Ground-Truth Audit
**Goal:** Establish a working local Sculta toolchain and map exactly what Sculta already supports natively vs. where gaps exist.

1. Read `https://raw.githubusercontent.com/wrong-nebula/sculta/main/docs/agent-setup.md` and install or verify Sculta (prefer native binary or local cargo build if Rust is installed; otherwise `npx -y sculta-3d`). Record exact version (`sculta --version`).
2. Clone `https://github.com/wrong-nebula/sculta` into a read-only reference directory (`vendor/sculta`) so we can inspect its actual source rather than relying on summaries.
3. Inspect and summarize:
   - Upstream `SKILL.md`, `AGENTS.md`, and `sculta spec` (plus `sculta spec --topic` subtopics).
   - Native CLI and MCP validation capabilities: `sculta eval --strict --critique`, `sculta inspect`, and `sculta lint --json` (capture exact JSON output schemas).
   - The `crates/sculta-print` crate (`src/dfm.rs`, `src/profiles.rs`, and any CLI entrypoints or feature flags): document exactly what DFM audits, overhang checks, orientation checks, and printer profiles already exist in Rust, and whether they are exposed in the default CLI/MCP binary or require building with specific flags.
   - Export fidelity for `.3mf`, `.stl`, and `.step` (specifically verifying `units("mm")` behavior and multi-part `--scene` export behavior).

**Deliverable:** `docs/phase0-sculta-audit.md` mapping Sculta's verified native capabilities, exact CLI/MCP commands, JSON schemas, and any missing pieces in `sculta-print`.
**GATE:** Stop and present findings before Phase 1.

---

## Phase 1: Sculta-Pipe DFM Stress-Testing (Baseline, Before Writing Any Skill)
**Goal:** Empirically test whether Sculta-Pipe can cleanly express real 3D-printing geometries without hitting boolean, shelling, or unit bugs.

Create a `probes/` directory and author, execute (`--strict --critique`), render (`--view quad`), inspect, and export (`.3mf`) minimal test scripts for these 7 DFM stress cases:
1. **Unit & Export Sanity:** A 40 x 20 x 10 mm calibration block using `units("mm")` exported as `.3mf` and `.stl`. Verify bounding-box dimensions in millimeters via `sculta inspect` (and a quick mesh check) so scale bugs are ruled out.
2. **Zero-Support Gravity Primitives:**
   - Horizontal M4 through-hole rendered as a **teardrop** (45-degree roof) vs. circular hole.
   - Downward-facing counterbore with a **sacrificial bridge / sequential-bridge** recess or 45-degree cone.
   - Bed-facing outer edge with a **45-degree bottom chamfer** (instead of a bottom fillet).
3. **Fastener Geometry:**
   - M3 heat-set insert boss (proper OD/ID, lead-in chamfer, blind depth clearance) with gussets.
   - Captive M3 hex nut trap (side-slotted or top-drop with clearance).
   - Self-tapping screw pilot boss (0.8x nominal diameter rule).
4. **Snap-Fit Cantilever & Wall Shelling:**
   - A small enclosure base + snap-fit lid or clip, testing `shell()`, fillets/chamfers, and whether multi-part lists require `union([...])` to avoid silently dropped parts.
5. **Multi-Part Assembly & Contact Graph:**
   - Two mating parts in one script exported with `--scene`, testing `sculta lint --json` contact graph output for: (a) intentional 0.30 mm clearance gap, (b) touching coplanar faces, and (c) intentional 0.50 mm overlap clash. Document whether `sculta lint` distinguishes clearance from interference accurately.
6. **Print-in-Place (PIP) Mechanism:**
   - A single-piece print-in-place knuckle hinge (knuckles + captive pin + cone/taper clearances) with a **0.5 mm x 45-degree bottom chamfer** keeping moving clearances off layer 1, and Z clearances authored as integer multiples of layer height (e.g., 2 regular layers = 0.30 mm). Test whether Sculta keeps the moving sub-bodies cleanly separated in the exported `.3mf` and whether boolean operations trigger `SCULTA_BOOLEAN_APPROXIMATE`.
7. **Known Edge-Case Probes:**
   - Test dense curved cuts (e.g., knurled/toothed profiles or gears), `text3d()` embossed/debossed labels (checking case behavior), and `extrude2d()` with inner holes.

**Deliverable:** `docs/phase1-stress-test-report.md` with pass/fail status, workarounds for every Sculta-Pipe quirk discovered, and rendered PNGs/3MFs in `probes/`.
**GATE:** Stop and review which failure modes are engine limitations vs. solvable via Sculta-Pipe idioms.

---

## Phase 2: Harvest & Distill External DFM Skills into a Sculta Architecture
**Goal:** Extract the strongest domain knowledge from proven open-source 3D-printing skills without copying engine-specific bloat (like OpenSCAD/BOSL2 syntax).

Clone or inspect these reference repositories into `vendor/references/` (read-only):
- `https://github.com/kayaman/skills` (specifically `3d-printing/SKILL.md`: FDM/SLA/SLS process rules, zero-support geometry doctrine, fastener decision trees, material/adhesive traps, calibration loop).
- `https://github.com/wilsonwaters/3d-printing` (printer profiles, `pattern-fasteners.md`, snap-fits/living hinges/gears, `verify-model.py` clash checks, A/B eval benchmark structure).
- `https://github.com/pthompson8594/openscad-skill` (ISO/ASME hardware math, commercial screw-length picker, thread engagement & bottoming-out checks, kinematic travel-table collision sweeps, declarative clearance assertions).

Synthesize a **Gap & Mapping Matrix** (`docs/phase2-dfm-architecture.md`) assigning every DFM rule to one of three enforcement layers:
- **Layer 1 - Native Sculta Enforcement:** Rules already enforced by `sculta eval --strict`, `sculta lint --json`, `sculta inspect`, or `sculta-print`.
- **Layer 2 - External Deterministic Verifier (`scripts/verify_print.py`):** Rules Sculta does not yet check natively, specifically evaluating whether we need code checks for:
  - Face-level overhang angle audit (e.g., greater than 45 degrees from vertical, reporting worst overhang area and coordinates) and unsupported floating islands / blind-hole ceilings.
  - Bed adhesion / tipping stability ratio (first-layer contact footprint vs. center of mass / height).
  - Print-in-place specific checks: layer-1 clearance fusion check (detecting narrow gaps at Z = 0), Z-gap layer-height quantization check, and radial (per-side) clearance verification.
  - Multi-part pairwise clash depth & minimum clearance measurement (plus articulated/kinematic pose sweeps by re-evaluating parameterized angle/slide variables in Sculta).
  - Protected hardware interface regression checks (ensuring bores/bosses did not drift when a body is resized).
  - Optional local slicer dry-run (if a slicer CLI is available) for actual print time, filament grams, and support-volume check.
- **Layer 3 - Sculta-Pipe Authoring Patterns & Decision Trees (Prose + Code Templates):** Rules best taught to the agent at design time (mandatory Turn-1 manufacturing brief, XY load orientation for layer-line strength, fastener selection tree, PIP geometry idioms, and Sculta-Pipe gotcha avoidance).

Also decide explicitly with me whether any Layer 2 checks should live in a lightweight Python script (`uv run scripts/verify_print.py`) vs. extending `crates/sculta-print` in Rust.

**Deliverable:** `docs/phase2-dfm-architecture.md` + proposed directory layout for the skill.
**GATE:** Stop and confirm the architecture and Layer 1/2/3 split before writing code.

---

## Phase 3: Build Reusable Sculta-Pipe Primitives & the Verification Harness
**Goal:** Build and unit-test the deterministic tooling *before* writing `SKILL.md`, so the skill points to battle-tested commands and templates.

1. **Verification Script (`skill/scripts/verify_print.py`):**
   - Wraps `sculta eval --strict`, `sculta lint --json`, and `sculta inspect`, then runs the Layer 2 mesh/geometry checks on the exported `.3mf` / `.stl` against a printer + material profile JSON/YAML.
   - Outputs structured, token-efficient JSON plus a short human-readable PASS/WARN/FAIL report pinning each violation to a part name, bounding region/Z-height, and concrete fix hint.
   - Supports a `--poses` / kinematic sweep mode that evaluates a Sculta script across parameterized joint positions (e.g., `angle = 0`, `angle = 90`, `angle = 180`) and verifies zero unintended overlap and minimum radial clearance at every pose.
2. **Hardware & Tolerance Calculator (`skill/scripts/fastener_calc.py` or lookup tables):**
   - Given a fastener standard (M2, M2.5, M3, M4, M5), joint type (heat-set insert, captive hex nut, self-tapping, clearance pass-through), and stack thickness, outputs exact boss OD, bore ID, depth, counterbore/chamfer dimensions, and nearest commercial screw length (checking both thread engagement and blind-hole bottoming-out).
3. **Verified Sculta-Pipe Snippet Library (`skill/references/sculta-patterns.md`):**
   - Copy-pasteable, strict-mode-tested Sculta-Pipe idioms for: teardrop horizontal holes, sequential-bridge counterbores, bottom bed chamfers, gusseted heat-set bosses, captive nut pockets, chamfered snap-fit hooks (oriented for XY layer strength), and PIP knuckle hinges.
   - Every single snippet MUST be executed through `sculta eval --strict` and `verify_print.py` during Phase 3 to prove it compiles cleanly with zero errors.
4. **Unit Tests (`tests/`):**
   - Create intentionally broken fixtures (floating island, 70-degree overhang, 0.05 mm fused PIP gap at Z=0, intersecting mating parts, meter-scaled part) and prove `verify_print.py` catches every single one, while passing clean fixtures.

**Deliverable:** Working, unit-tested `scripts/` and verified Sculta-Pipe pattern library.
**GATE:** Stop and show test results on clean vs. intentionally broken fixtures before Phase 4.

---

## Phase 4: Author the Modular Sculta DFM Skill
**Goal:** Write a lean, high-signal, progressive-disclosure Agent Skill (`skill/`) following agent-skill best practices (imperative tone, no bloated prose, progressive disclosure via `references/`, clear trigger description).

Build this structure:
- `skill/SKILL.md` (keep compact - target under ~250-350 lines):
  - Frontmatter (`name`, `description` with crisp activation triggers).
  - **Mandatory Turn-1 Manufacturing Brief:** Process (FDM/SLA/SLS), Printer/Nozzle/Layer Height, Material, Primary Load Direction, Hardware Provenance (measured/standard/STEP - never guessed).
  - **Core Workflow Loop:** Brief -> Parameterize (`units("mm")` + top-of-file parameters + load `profile/tolerances.md`) -> Model in Sculta (MCP or CLI) -> Run `verify_print.py` -> Visual sanity check (`--view quad`) -> Export `.3mf` + BOM/print-settings summary.
  - Pointers telling the agent *when* to read each reference file (progressive disclosure).
- `skill/references/gravity-and-processes.md` (zero-support doctrine, overhang/bridge/chamfer rules, XY vs. Z anisotropy, FDM vs. SLA/SLS deltas, warp prevention).
- `skill/references/attachments-and-fasteners.md` (fastener decision tree, heat-set/captive-nut/self-tap/snap-fit rules, material/adhesive bans, multi-part splitting with alignment dowels).
- `skill/references/print-in-place.md` (layer-1 chamfer/elevation rules, Z-grid layer-height quantization, radial vs. diametral clearance convention, kinematic sweep protocol, filament clearance offsets).
- `skill/references/sculta-gotchas.md` (every empirical quirk discovered in Phase 1, with exact workarounds).
- `skill/profile/tolerances.md` (printer/filament calibration log template + update protocol after real prints).

Review the finished skill against conciseness, context efficiency, and zero contradictions between prose rules and `verify_print.py`.

**Deliverable:** Complete `skill/` directory ready for installation into my agent harness.
**GATE:** Stop for my review of `SKILL.md` and reference docs before Phase 5.

---

## Phase 5: Blind A/B Evaluation & Physical Calibration Coupon
**Goal:** Prove the skill measurably improves first-pass printability compared to vanilla Sculta, and produce a real calibration print to close the physical feedback loop.

1. **Automated A/B Benchmark (`evals/`):** Run 4 representative functional-print prompts *without* the new skill (using only upstream Sculta `SKILL.md`) and *with* our new skill, scoring both outputs objectively through `verify_print.py`:
   - **Task A (Gravity & Load):** An L-shaped wall/desk load-bearing mount with horizontal M4 bolt holes, counterbores, and ribs (no supports allowed).
   - **Task B (Fasteners & Enclosure):** A two-part vented electronics enclosure (e.g., 60 x 40 x 22 mm PCB cavity with USB-C side cutout) using M3 heat-set inserts in the base and recessed M3 bolts in the lid.
   - **Task C (Print-in-Place):** A print-in-place 180-degree folding hinge or snap-latch box printed flat in one piece with zero supports, verified across 0, 90, and 180-degree poses.
   - **Task D (Protected Interface Scaling):** Take the Task B enclosure and widen the body by 20 mm without changing the M3 insert bores or USB-C cutout dimensions.
2. **Generate Physical Calibration Coupon:** Use the new skill to generate a compact (~15-20 minute print) `.3mf` calibration coupon tailored to my configured nozzle/layer height, containing:
   - Radial clearance gauge (0.15, 0.20, 0.25, 0.30, 0.35, 0.40 mm per-side PIP test tabs/pins).
   - M3 clearance hole, M3 self-tapping pilot, M3 heat-set insert bore, and M3 captive hex nut slot.
   - 45 / 55 / 65-degree overhang test steps and a horizontal teardrop hole.
3. **Feedback Loop Instructions:** Provide the exact measurement checklist I should report back after printing the coupon so you can populate `skill/profile/tolerances.md` with real-world values for my machine.

**Deliverable:** `evals/ab-comparison-report.md` (vanilla Sculta vs. Sculta DFM Skill scores), rendered previews, and `evals/calibration_coupon.3mf`.

---

## Quick Notes Before Running
- **Watch the `sculta-print` crate in Phase 0:** Sculta already has an opt-in `crates/sculta-print` crate (`src/dfm.rs` and `src/profiles.rs`) alongside `sculta lint --json` and `sculta inspect`. Inspect that crate first to avoid reinventing overhang or profile checks that can simply be enabled or extended in Rust.
- **Known v0.4.7 quirks the Phase 1 probes are specifically targeting:** Current Sculta issues include list-of-mesh assignments silently creating zero parts unless wrapped in `union([...])`, `SCULTA_BOOLEAN_APPROXIMATE` strict-mode rejections (exit code 3) on dense curved outlines, `shell()` failing on certain thin gear wall bands, `text3d()` uppercasing lowercase strings, and omitting `--scene` exporting only the last-modified part. Test these up front in Phase 1 so the final `sculta-gotchas.md` is grounded in the exact installed version rather than stale assumptions.
- **Keep `SKILL.md` thin:** Follow the progressive-disclosure pattern used in `kayaman/skills` — keep the core `SKILL.md` lean so local or smaller models do not burn context on SLA resin rules when designing an FDM bracket.
