# Safe reruns of ECL and sensitivity reports

The published v1.2.2 outputs are frozen evidence. Validate changes in a disposable checkout or copy with its own local `data/`, `outputs/`, and `reports/` paths. Do not point those paths at the evidence checkout or copy scratch outputs back into it. Use only inputs authorized for that run.

## Reviewer quick validation is not read-only

To inspect the frozen evidence without rewriting it, read the existing [validation summary](VALIDATION_SUMMARY.md) and [validation report](validation/validation_report.md) without running step 07.

The quick-validation command in [Data Access and Rebuild Modes](DATA_ACCESS.md) checks existing account outputs without recalculating ECL, but step 07 writes validation reports and checklists. A successful run also rewrites summary documents; by default it writes ZIPs to the checkout's sibling `_final_deliverables` directory. Run it only from a disposable copy in its **own parent directory**, with no links back into the evidence checkout. `PROJECT4_SKIP_PACKAGE=1` skips ZIP creation and checks, not report writes. Do not treat a package-skip run as ZIP validation.

## Rebuild and run the reports

For a core rebuild, follow [Data Access and Rebuild Modes](DATA_ACCESS.md) for steps 01–03. Stop if any step fails. For the scenario and sensitivity stages, use the same run directory, the same Python environment, and the freshly generated step 03 inputs.

**Bash or PowerShell 7+:**

```shell
python scripts/04_calculate_ecl_scenarios.py && python scripts/05_build_sensitivity_movement_and_benchmarks.py
```

**Windows PowerShell 5.1** does not support the pipeline-chain operator. Check [the native command exit code](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipeline_chain_operators) explicitly:

```powershell
python scripts/04_calculate_ecl_scenarios.py
if ($LASTEXITCODE -ne 0) { throw "Step 04 failed; do not run step 05." }
python scripts/05_build_sensitivity_movement_and_benchmarks.py
if ($LASTEXITCODE -ne 0) { throw "Step 05 failed; do not use its reports." }
```

Step 04 can reject invalid input before writing a new account-level file. If a prior file exists at that path, step 05 can still read it and print `PASS`; that is not evidence the new run succeeded. Leave old results intact and do not run step 05 after any nonzero exit from step 04. Step 05 can also leave a partial report if it fails after writing earlier files. A file on disk is not evidence that either step completed. Do not run step 07, publish, or package after a failed step.
