# Safe reruns of ECL and sensitivity reports

The published v1.2.2 outputs are frozen evidence. Validate changes in a disposable checkout or copy with its own local `data/`, `outputs/`, and `reports/` paths. Do not point those paths at the evidence checkout or copy scratch outputs back into it. Use only inputs authorized for that run.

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

Step 04 can reject invalid input before writing a new account-level file. If a prior file exists at that path, step 05 can still read it and print `PASS`; that is not evidence the new run succeeded. Leave old results intact and do not run step 05 after any nonzero exit from step 04. Do not publish or package a failed run.
