# Safe reruns of ECL and sensitivity reports

The published v1.2.2 outputs are frozen evidence. Validate changes in a disposable checkout or copy with its own local `data/`, `outputs/`, and `reports/` paths. Do not point those paths at the evidence checkout or copy scratch outputs back into it. Use only inputs authorized for that run.

## Reviewer quick validation is not read-only

To inspect the frozen evidence without rewriting it, read the existing [validation summary](VALIDATION_SUMMARY.md) and [validation report](validation/validation_report.md) without running step 07. The published 156/156 author self-validation is historical evidence for v1.2.2, not the result or target count for a fresh run. It is not independent sign-off.

The quick-validation command in [Data Access and Rebuild Modes](DATA_ACCESS.md) checks existing account outputs and the existing workbook without recalculating them; it does not establish that both came from a fresh run. Step 07 writes validation reports and checklists. A successful run also rewrites summary documents; by default it writes ZIPs to the checkout's sibling `_final_deliverables` directory. Run it only from a disposable copy in its **own parent directory**, with no links back into the evidence checkout. `PROJECT4_SKIP_PACKAGE=1` skips ZIP creation and checks, not report writes. Do not treat a package-skip run as ZIP validation.

## Rebuild and validate without creating ZIPs

For a core rebuild, follow [Data Access and Rebuild Modes](DATA_ACCESS.md) for steps 01–03. Stop if any step fails. In the same run directory and Python environment, use the fresh step 03 inputs and run **04 → 05 → 06 → 07**, proceeding only after each command exits successfully. Step 06 regenerates the workbook and management reports; use it even if a workbook already exists. Step 07 checks the workbook and its cached comparisons, but those checks alone do not tie a copied workbook to the current step 04/05 outputs.

**Bash:**

```bash
python scripts/04_calculate_ecl_scenarios.py &&
python scripts/05_build_sensitivity_movement_and_benchmarks.py &&
python scripts/06_generate_excel_and_management_reports.py &&
PROJECT4_SKIP_PACKAGE=1 python scripts/07_validate_final_outputs.py
```

**Windows PowerShell (including 5.1):** Run this block as one script, not as separate interactive commands. Check [the native command exit code](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipeline_chain_operators) explicitly:

```powershell
python scripts/04_calculate_ecl_scenarios.py
if ($LASTEXITCODE -ne 0) { throw "Step 04 failed; stop the run." }
python scripts/05_build_sensitivity_movement_and_benchmarks.py
if ($LASTEXITCODE -ne 0) { throw "Step 05 failed; stop the run." }
python scripts/06_generate_excel_and_management_reports.py
if ($LASTEXITCODE -ne 0) { throw "Step 06 failed; do not validate a stale workbook." }
$previousSkipPackage = $env:PROJECT4_SKIP_PACKAGE
try {
    $env:PROJECT4_SKIP_PACKAGE = '1'
    python scripts/07_validate_final_outputs.py
    if ($LASTEXITCODE -ne 0) { throw "Step 07 failed; do not use these results as validation evidence." }
} finally {
    $env:PROJECT4_SKIP_PACKAGE = $previousSkipPackage
}
```

If step 04 fails, an older account-level file can still let step 05 appear to pass. Steps 05 and 06 can leave partial artifacts after failures. Leave frozen evidence intact; do not use file presence, a historical date or an older `PASS` as proof of completion. A successful step 07 and its newly written [validation report](validation/validation_report.md) record technical self-validation of this run only. They do not refresh the published evidence, establish staging approval or independent sign-off, or validate ZIPs when packaging was skipped.
