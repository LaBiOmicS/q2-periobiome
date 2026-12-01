"""Post hoc analyses added after the internal pre-submission review.

    python -I post_review.py <results_dir>

None of these analyses is in the analysis plan; they are reported as post
hoc (docs/VALIDATION.md, deviations 8-10). They reuse the per-sample tables
of collect.py and the estimators of stats.py, and write:

    post_review_clinical_within.tsv   Q6 restricted to periodontitis
    post_review_meta_no_exploratory.tsv
                                      Q1/Q2 pooled without the two primary
                                      cohorts seen in the exploratory runs
    post_review_786436_subjects.tsv   PRJNA786436 aggregated per patient
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats as sps

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stats as st  # noqa: E402
from common import (CLASSIFIERS, CLINICAL, COMPARATOR, MEASURES,  # noqa: E402
                    load_cohorts, load_samples)

results = sys.argv[1]
tables = os.path.join(results, "tables")
cohorts = load_cohorts()
# Primary cohorts that were part of the exploratory runs done before the
# analysis plan (docs/ANALYSIS_PLAN.md, preamble).
EXPLORATORY_PRIMARY = ["SRP075100", "PRJNA863881"]


def save(df, name):
    df.to_csv(os.path.join(tables, name), sep="\t", index=False,
              float_format="%.6g")
    return df


def add_q(df, family_cols=("classifier",)):
    df = df.copy()
    df["q"] = np.nan
    for _, idx in df.groupby(list(family_cols)).groups.items():
        df.loc[idx, "q"] = st.bh(df.loc[idx, "p"].to_numpy())
    return df


# ------------------------------------------- Q6 within periodontitis only
rows = []
for c in cohorts[cohorts["clinical"] != "no"].itertuples():
    for clf in CLASSIFIERS:
        df = load_samples(results, c.cohort, clf)
        if df is None:
            continue
        df = df[(df["time"] == "baseline") & (df["status"] == "periodontitis")]
        unit = df["unit"].where(df["unit"].fillna("") != "", df["subject"])
        per = df.assign(unit=unit).groupby("unit")[MEASURES + CLINICAL].mean()
        for var in CLINICAL:
            if per[var].notna().sum() < 10 or per[var].nunique() < 2:
                continue
            for m in MEASURES:
                d = per[[m, var]].dropna()
                rho, p = sps.spearmanr(d[m], d[var])
                rows.append({"cohort": c.cohort, "classifier": clf,
                             "unit": "site" if c.cohort == "PRJNA786436"
                             else "subject",
                             "clinical": var, "measure": m, "n": len(d),
                             "rho": rho, "p": p})
save(add_q(pd.DataFrame(rows)), "post_review_clinical_within.tsv")

# ------------------- Q1/Q2 without the exploratory primary cohorts
disc = pd.read_csv(os.path.join(tables, "discrimination.tsv"), sep="\t")
delong = pd.read_csv(os.path.join(tables, "delong.tsv"), sep="\t")
keep = (disc["meta"] == "primary") & ~disc["cohort"].isin(EXPLORATORY_PRIMARY)
rows = []
for (clf, m), g in disc[keep].groupby(["classifier", "measure"]):
    v = g["se_hanley_mcneil"] ** 2
    for label, res in [("REML+HKSJ", st.random_effects(g["auc"], v)),
                       ("REML+HKSJ, logit",
                        st.random_effects_logit(g["auc"], v))]:
        rows.append({"analysis": "AUC", "classifier": clf, "measure": m,
                     "model": label, "k": len(g),
                     "cohorts": ";".join(g["cohort"]),
                     **{k: res[k] for k in ["estimate", "ci_low", "ci_high",
                                            "p", "i2", "pi_low",
                                            "pi_high"]}})
dk = delong[(delong["meta"] == "primary")
            & ~delong["cohort"].isin(EXPLORATORY_PRIMARY)
            & (delong["se"] > 0)]
for (clf, m), g in dk.groupby(["classifier", "measure"]):
    res = st.random_effects(g["difference"], g["se"] ** 2)
    rows.append({"analysis": "delta AUC vs " + COMPARATOR, "classifier": clf,
                 "measure": m, "model": "REML+HKSJ", "k": len(g),
                 "cohorts": ";".join(g["cohort"]),
                 **{k: res[k] for k in ["estimate", "ci_low", "ci_high", "p",
                                        "i2", "pi_low", "pi_high"]}})
save(pd.DataFrame(rows), "post_review_meta_no_exploratory.tsv")

# ------------------------------- PRJNA786436 aggregated per patient
rows = []
for clf in CLASSIFIERS:
    df = load_samples(results, "PRJNA786436", clf)
    # therapy: mean of the patient's sites at each time point
    per = df.groupby(["subject", "time"])[MEASURES].mean()
    b, f = per.xs("baseline", level="time"), per.xs("3m", level="time")
    for m in MEASURES:
        d = (f[m] - b[m]).dropna()
        rows.append({"classifier": clf, "analysis": "therapy, 3m - baseline",
                     "measure": m, "n_patients": len(d),
                     "median": d.median(), "n_decreased": int((d < 0).sum()),
                     "p_exact": sps.wilcoxon(d, method="exact").pvalue})
    # prognosis: non-responding minus good-response sites within a patient
    base = df[df["time"] == "baseline"]
    per = base.groupby(["subject", "response"])[MEASURES].mean()
    nr, gr = per.xs("NR", level="response"), per.xs("GR", level="response")
    for m in MEASURES:
        d = (nr[m] - gr[m]).dropna()
        rows.append({"classifier": clf,
                     "analysis": "baseline, NR - GR sites within patient",
                     "measure": m, "n_patients": len(d),
                     "median": d.median(), "n_decreased": int((d < 0).sum()),
                     "p_exact": sps.wilcoxon(d, method="exact").pvalue})
save(pd.DataFrame(rows), "post_review_786436_subjects.tsv")
print("post-review tables written to", tables)
