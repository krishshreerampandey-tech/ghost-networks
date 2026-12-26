# Mismatch model (CA)

n = 145,924 clinicians in both NPPES and Medicare. Logistic regression, robust (HC1) SEs, ZIP3 fixed effects.

- Raw address-mismatch rate: BH 59.2% vs other 48.1% (gap +11.1%)
- **Adjusted BH effect: +12.9% points** (95% CI +12.1% to +13.6%)
- Pseudo R²: 0.048

| term | odds ratio | 95% CI | p |
|---|---|---|---|
| bh | 1.744 | 1.687–1.802 | 1.6e-240 |
| telehealth | 0.598 | 0.584–0.613 | 0.0 |
| solo | 0.679 | 0.659–0.701 | 5.2e-136 |
| yrs_since_update | 1.047 | 1.044–1.049 | 3.6e-305 |
| yrs_since_npi | 0.969 | 0.967–0.971 | 1.4e-227 |
| n_sites | 0.906 | 0.902–0.911 | 0.0 |
