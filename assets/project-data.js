window.PORTFOLIO_PROJECTS = {
  "4": {
    number: "04",
    status: "Completed | Analytical controls validated",
    statusClass: "complete",
    accent: "#6955a0",
    category: "Financial Risk Modeling",
    title: "IFRS 9-Style ECL & Stress Testing",
    thesis: "A transparent impairment and stress framework that converts account-level PD, LGD, EAD and contractual terms into evidence-constrained 12-month ECL and a separately disclosed lifetime sensitivity.",
    tags: ["IFRS 9-style", "ECL", "PD/LGD/EAD", "Staging", "Stress testing", "Scenario weighting", "Excel/Python reconciliation", "Risk committee"],
    metrics: [
      { value: "186,566", label: "Eligible proxy accounts" },
      { value: "1.179B", label: "Current EAD-proxy units" },
      { value: "118.65M", label: "Probability-weighted ECL-proxy units" },
      { value: "+53.85%", label: "Downside uplift vs base" },
      { value: "156/156", label: "Self-validation checks passed" }
    ],
    business: {
      question: "How does expected credit loss change across risk stages, contractual horizons and macro scenarios, and which assumptions drive the movement?",
      context: "Public data does not include observed reporting-date SICR, Stage 3 or servicing balances. The analysis therefore limits ECL and stress conclusions to the available evidence.",
      output: "Two separated ECL views, account-level cash-shortfall logic, scenario stress, sensitivity, reverse stress, concentration, bridges, a formula-audited Excel model and a risk committee memo."
    },
    dataLayers: [
      { meta: "Common population", title: "186,566 positive balance proxies", text: "Deterministic overlap between policy accounts from the Risk System Rule Implementation project and enriched accepted-loan terms; positive balance does not prove active servicing." },
      { meta: "View A", title: "Evidence-constrained 12-month ECL", text: "All eligible accounts remain on a 12-month horizon because reliable current SICR and Stage 3 indicators are unavailable." },
      { meta: "View B", title: "Proxy-staged lifetime sensitivity", text: "D/E grade or origination PD >= 20% creates a disclosed Stage 2 watchlist proxy for management sensitivity only." },
      { meta: "Scenario context", title: "Macro-informed parameter multipliers", text: "Upside, base and downside are probability weighted; severe stress is separate. No fitted macro satellite model is claimed." }
    ],
    formulas: [
      { name: "Monthly hazard", expression: "h_month = 1 - (1 - PD_12m)^(1/12)", meaning: "Converts annual PD into a monthly default hazard.", use: "Builds term-structured marginal default probability." },
      { name: "Marginal PD", expression: "Marginal PD_m = Survival_(m-1) x h_month", meaning: "Allocates default risk to each future month without double counting.", use: "Stage 1 up to 12 months; Stage 2 over remaining life." },
      { name: "Discounted ECL", expression: "ECL = SUM(Marginal PD_m x LGD_m x EAD_m x DiscountFactor_m)", meaning: "Calculates probability-weighted discounted cash shortfall at account level.", use: "Core impairment engine." },
      { name: "Scenario-weighted ECL", expression: "Weighted ECL = 15% Upside + 60% Base + 25% Downside", meaning: "Combines plausible scenario views while keeping severe stress outside the weighted allowance sensitivity.", use: "Management scenario assessment." },
      { name: "Stage 3 fallback", expression: "ECL_Stage3 = EAD - discounted recoveries; fallback EAD x LGD", meaning: "Defines the method while acknowledging primary Stage 3 is not assessable.", use: "Synthetic control cases only in this project." }
    ],
    process: [
      { title: "Lock methodology before calculation", text: "Define reporting date, population, PD basis, stage hierarchy, EAD/LGD/EIR assumptions and stop controls.", evidence: "Methodology definition controls: 11/11 passed" },
      { title: "Reconcile the eligible population", text: "Bridge policy accounts from the Risk System Rule Implementation project to enriched contractual fields and retain positive reporting-date balance proxies.", evidence: "186,566 accounts" },
      { title: "Build PD term structure and stage views", text: "Calculate monthly marginal PD and separate View A 12-month evidence from View B lifetime proxy sensitivity.", evidence: "Stage 1/2 account-level outputs" },
      { title: "Estimate LGD, EAD and discounting", text: "Apply frozen FICO-based LGD proxies, contractual-balance EAD and observed rate as EIR proxy.", evidence: "1.179B EAD-proxy units" },
      { title: "Run scenarios and sensitivities", text: "Calculate upside, base, downside, severe stress, 15 sensitivities and reverse-stress thresholds.", evidence: "+53.85% downside; +152.34% severe" },
      { title: "Explain movements and concentrations", text: "Produce same-population bridges from policy inputs to ECL outputs and rank term, purpose and grade concentrations.", evidence: "60-month term = 65.42% of ECL" },
      { title: "Audit formulas and governance", text: "Reconcile 5,000 stratified Excel formula rows to Python, run negative tests and prepare independent-review evidence.", evidence: "156/156 self-validation" }
    ],
    resultTables: [
      {
        title: "Scenario ECL",
        note: "Severe stress is a tail scenario and has zero probability weight in the probability-weighted view.",
        headers: ["Scenario", "Total ECL", "ECL rate", "Uplift vs base"],
        rows: [
          ["Upside", "78.35M ECL-proxy units", "6.65%", "-27.83%"],
          ["Base", "108.57M ECL-proxy units", "9.21%", "0.00%"],
          ["Downside", "167.03M ECL-proxy units", "14.17%", "+53.85%"],
          ["Severe", "273.95M ECL-proxy units", "23.24%", "+152.34%"],
          ["Probability weighted", "118.65M ECL-proxy units", "10.07%", "+9.29%"]
        ]
      },
      {
        title: "Stage contribution in View B",
        note: "Stage 2 is a watchlist proxy, not observed SICR. Stage 3 is not assessable from the primary data.",
        headers: ["Stage", "Accounts", "Account share", "Weighted ECL", "ECL share"],
        rows: [
          ["Stage 1", "96,455", "51.70%", "31.84M ECL-proxy units", "26.83%"],
          ["Stage 2 proxy", "90,111", "48.30%", "86.81M ECL-proxy units", "73.17%"],
          ["Stage 3", "0", "Not assessable", "0 ECL-proxy units", "Not assessable"]
        ]
      },
      {
        title: "Management risk-appetite view",
        note: "Thresholds are illustrative portfolio governance rules, not regulatory limits.",
        headers: ["Indicator", "Actual", "Status", "Senior interpretation"],
        rows: [
          ["Weighted ECL vs base budget", "+9.29%", "GREEN", "Inside illustrative 10% budget"],
          ["Stage 2 proxy share", "48.30%", "RED", "Broad watchlist proxy drives lifetime view"],
          ["Downside uplift", "+53.85%", "RED", "Scenario buffer and concentration review"],
          ["Severe uplift", "+152.34%", "RED", "Tail vulnerability"],
          ["Top segment concentration", "65.42%", "RED", "60-month term concentration"]
        ]
      }
    ],
    alerts: [
      { tone: "red", text: "Stage 2 proxy share and downside/severe ECL sensitivity breach illustrative appetite thresholds." },
      { tone: "red", text: "The 60-month term segment contributes 65.42% of weighted ECL and requires concentration/policy review." },
      { tone: "amber", text: "EAD is reconstructed from contractual terms and must be replaced by observed servicing balances for production use." },
      { tone: "info", text: "Primary Stage 3 is not zero risk; it is not assessable because a valid reporting-date indicator is absent." }
    ],
    decision: {
      finding: "Lifetime horizon and the broad Stage 2 proxy add 31.2M ECL-proxy units versus the evidence-constrained 12-month view. Downside and term concentration are material, but the result cannot be treated as an accounting allowance.",
      recommendation: "Use the framework for sensitivity, data-gap prioritization and risk committee discussion. Acquire longitudinal PD/DPD, observed balances, recoveries and valid Stage 3 evidence before production provisioning."
    },
    charts: [
      { src: "assets/images/p4-scenario-ecl.png", alt: "ECL totals across upside base downside and severe scenarios", caption: "Scenario ECL: downside and severe stress show material nonlinear loss sensitivity." },
      { src: "assets/images/p4-ecl-stage.png", alt: "Expected credit loss split by Stage 1 and Stage 2 proxy", caption: "Stage contribution: 48.30% proxy Stage 2 accounts produce 73.17% of weighted ECL." },
      { src: "assets/images/p4-concentration.png", alt: "Expected credit loss concentration by portfolio segment", caption: "Concentration: 60-month loans dominate the weighted ECL view." }
    ],
    validation: {
      headline: "Methodology, formula reconciliation, scenario and clean-package controls passed; independent organisational sign-off remains outside scope.",
      cards: [
        { title: "Methodology gate", text: "11 of 11 pre-engine controls passed." },
        { title: "Self-validation", text: "156 of 156 checks passed with no critical failures." },
        { title: "Formula audit", text: "Excel and Python reconciled on a deterministic stratified 5,000-account sample." },
        { title: "Negative controls", text: "10 of 10 detector tests passed; these are detector-unit tests, not corrupted-input end-to-end tests." }
      ]
    },
    limitations: [
      "This is an independent IFRS 9-style analytical framework, not an audited accounting allowance or production provisioning engine.",
      "No date-aligned current PD, monthly DPD history, valid reporting-date Stage 3 signal or observed servicing balance is available.",
      "View B Stage 2 is a high-risk/watchlist proxy and must not be represented as observed SICR.",
      "Macro scenarios are parameter stresses informed by macro context, not a fitted causal satellite model.",
      "Independent review evidence is prepared, but independent validation and organisational sign-off have not been performed."
    ],
    employerValues: [
      { title: "Impairment mechanics", text: "Monthly marginal PD, lifetime horizon, LGD/EAD and discounting logic are implemented and reconciled." },
      { title: "Stress interpretation", text: "Base, weighted, downside, severe and reverse-stress views are separated for decision use." },
      { title: "Accounting-risk judgment", text: "Analytical sensitivity is distinguished from an accounting provision, with missing evidence stated explicitly." }
    ],
    artifacts: [
      { label: "IFRS 9 ECL & Stress Testing README", type: "MD", href: "evidence/project-4/README.md", detail: "Run modes, results and critical limitation" },
      { label: "Executive project summary", type: "MD", href: "evidence/project-4/recruiter_summary.md", detail: "Concise business and risk summary" },
      { label: "Risk committee memo", type: "MD", href: "evidence/project-4/risk_committee_memo.md", detail: "Conclusions and actions" },
      { label: "Validation report", type: "MD", href: "evidence/project-4/validation_report.md", detail: "156/156 result and scope" },
      { label: "Scenario ECL summary", type: "CSV", href: "evidence/project-4/scenario_ecl_summary.csv", detail: "Scenario-level totals and rates" }
    ],
    next: { href: "#artifacts", label: "Evidence pack", title: "Supporting evidence" }
  }
};
