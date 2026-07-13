# Limitation Note

This project is an IFRS 9-style educational risk model built for portfolio demonstration. It uses transparent proxy assumptions and public or derived data. It is not a production provisioning engine, audited accounting model, regulatory submission or bank-approved impairment framework.

## Primary Limitation

The primary limitation is that genuine SICR cannot be measured from the available snapshot. The disclosed proxy assigns **48.30%** of accounts to Stage 2, exceeding the illustrative 25% red threshold. This should be interpreted as evidence that the proxy staging rule is too broad for production use, not as an observed portfolio deterioration rate.

## Material Limitations

- No date-aligned reporting-date delinquency/status snapshot.
- No genuine current PD or longitudinal SICR evidence.
- Stage 3 cannot be measured in the primary layer; terminal `bad_flag` is validation-only.
- Reporting-date EAD is reconstructed from contractual fields and assumes scheduled payments.
- LGD is a P3/P6 portfolio proxy, not workout or downturn LGD.
- Contractual interest rate is used as an EIR proxy.
- Macro multipliers are governed scenario assumptions, not a fitted satellite model.
- The movement output is an assumption-change bridge, not an IFRS 7 period roll-forward.
