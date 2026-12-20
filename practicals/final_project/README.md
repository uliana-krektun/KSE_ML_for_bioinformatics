# Molecular subtypes, MGMT status and prognosis in IDH-wildtype glioblastoma

Temozolomide (TMZ) added to radiotherapy is the standard first-line chemotherapy for glioblastoma,
yet survival varies widely and resistance is common. The main biomarker of TMZ response is
methylation of the *MGMT* promoter. This project asks what can be learned about glioblastoma
from tumour transcriptomes and routine clinical data, and how far each answer can be trusted
biologically.

Three complementary approaches are applied to the same preprocessed data:

| | Approach | Task type | Question |
|---|---|---|---|
| A | Molecular subtypes | unsupervised learning | Which tumour groups does the transcriptome define, and are they biology or sampling artefacts? |
| B | MGMT status from expression | classification | Can the key TMZ biomarker be recovered when the methylation assay is missing? |
| C | Prognosis | classification | How well is death within 12 months predicted, and does expression add to clinical variables? |

Every approach is evaluated in an independent cohort, and every notebook ends with a section on
**biological validity** and **practical use**.

---

## Data

| Cohort | Role | Data | Patients after preprocessing |
|---|---|---|---|
| TCGA-GBM | development | Affymetrix U133A expression (gene-level log2 RMA), age, sex, Karnofsky score, year of diagnosis, therapy class, MGMT promoter methylation, IDH1 / G-CIMP, overall survival | 448 adults with IDH-wildtype primary glioblastoma |
| GLASS (non-TCGA cases) | external validation | RNA-seq (TPM), MGMT methylation, IDH status, DNA-based tumour purity, overall survival | IDH-wildtype samples from 113 patients (104 primary tumours) |

All files are public and are downloaded automatically by notebook 01 from the cBioPortal DataHub
(studies `gbm_tcga_pub2013`, `gbm_tcga`, `difg_glass`; ~200 MB).

## Repository structure

```text
.
├── 01_data_preprocessing.ipynb          download, QC, cohort definition, harmonisation
├── 02_approach_A_subtypes.ipynb         PCA / t-SNE / UMAP, k-means vs hierarchical, marker annotation, survival, transfer to GLASS
├── 03_approach_B_mgmt_classifier.ipynb  single gene vs L1 logistic vs random forest vs XGBoost, nested CV, external test, imputation
├── 04_approach_C_prognosis.ipynb        12-month death: clinical logistic, L1 logistic, random forest, XGBoost, external test
├── figures/                             all figures, written by the notebooks
├── data/raw/, data/processed/           created by the notebooks (not versioned)
├── requirements.txt
└── README.md
```

## How to run

```bash
python -m venv .venv
source .venv/bin/activate          
pip install -r requirements.txt
jupyter lab
```

Run the notebooks in order (01 → 04); each one reads the tables written by the previous ones.
The whole pipeline runs on a laptop CPU in a few minutes. All randomness uses `RANDOM_STATE = 42`.

---

## Preprocessing (notebook 01)

- **Missing values**: all text codes (`[Not Available]`, `[Discrepancy]`, …) counted, then converted.
- **Identifiers and duplicates**: one primary-tumour array per patient; duplicated gene symbols averaged.
- **Array QC**: per-array similarity to the cohort; 18 clearly separated arrays removed after checking
  that they are a technical (site/batch) and not a biological (normal-brain-rich) group.
- **Impossible values**: Karnofsky score 0 set to missing; survival time ≤ 0 excluded.
- **Disease definition (WHO 2021)**: adult, primary, IDH-wildtype / non-G-CIMP, no prior lower-grade glioma.
- **Batch**: tissue-source-site effect quantified (η² of principal components). Site drives PC1,
  subtype drives PC2–PC5, and overall subtype explains slightly more variance (≈ 8 % vs ≈ 6 %).
  The effect is not removed, because site is confounded with diagnosis year and treatment;
  external validation in GLASS is used instead.
- **Informative missingness**: KPS missingness is associated with shorter survival and MGMT
  missingness with earlier diagnosis — handled by in-fold imputation with indicators and by
  predicting MGMT (approach B) instead of filling a constant.
- **Leakage control**: TCGA patients removed from GLASS; post-treatment variables (treatment received,
  dose, cycles, duration) excluded from the prognostic models; selection, scaling, imputation and
  tuning fitted inside cross-validation folds.
- **Cross-platform harmonisation**: 8 594 shared genes; mean-expression ranks agree across platforms
  (Spearman ρ = 0.78); within-cohort z-scores used only for external tests.

## Results

| | Main result | Biological validity | Use |
|---|---|---|---|
| **A** | k = 3 stable groups (subsampling ARI 0.84): proneural-, classical-, mesenchymal-like. Applied to GLASS by nearest centroid, the marker profile is reproduced (r = 0.93). Purity differs between the groups in GLASS (p < 10⁻⁹), lowest in the mesenchymal-like group. | Groups carry canonical programmes (EGFR/NES, CHI3L1/CD44/RELB, PDGFRA/OLIG2/DLL3). Part of the mesenchymal signal comes from microglia/macrophages, not tumour cells. 12-month mortality differs little between groups (45–52 %). | Stratification, sample-purity flag. |
| **B** | Nested CV ROC-AUC: single gene *MGMT* 0.82, L1 logistic 0.82, XGBoost 0.78, random forest 0.67. External GLASS AUC: 0.76 / 0.78 / 0.74 / 0.65 (primary tumours: 0.79 / 0.83 / 0.82 / 0.71). *MGMT* has the largest weight in the sparse model; performance holds within every subtype. | Direct mechanism: promoter methylation silences *MGMT*. The transcriptome adds little over the gene itself. | Imputing MGMT probability in research cohorts (used in C); consistency check of assay results. Not a clinical test. |
| **C** | CV ROC-AUC for death within 12 months: clinical logistic 0.71, L1 clinical + genes 0.69, random forest 0.68, XGBoost 0.65, genes only 0.60. External GLASS: age 0.75, genes only 0.42. Clinical risk tertiles: 30 % / 48 % / 69 % observed early death. | Established factors dominate (age, KPS). Expression adds no information beyond clinical variables and does not transfer. | Clinical risk score for stratification; strong argument against unvalidated expression signatures. |

## Overall conclusions

1. Clinical variables and *MGMT* expression carry most of the usable signal; transcriptome-wide
   models rarely add to them once evaluated honestly and externally.
2. The transcriptome is most useful for describing **tumour biology and composition** (programmes,
   microenvironment, purity) and for **recovering a missing biomarker**, less so for predicting
   survival.
3. Simple, well-regularised linear models were as good as or better than tree ensembles (random forest, XGBoost) on every
   task: with a few hundred patients and thousands of genes, flexibility mostly adds variance.

## Main limitations

- Observational data; unmeasured factors (extent of resection, comorbidity, salvage therapy).
- Different platforms (array vs RNA-seq) and selection bias in GLASS (patients who reached
  re-operation; only 8 early deaths among primary tumours).
- Bulk expression mixes tumour and non-tumour cells; one biopsy samples one region of the tumour.
- The binary 12-month outcome excludes patients censored early and ignores how long survivors live.

