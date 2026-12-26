# Mismatch model (CA)

n = 146,599 clinicians in both NPPES and Medicare. Logistic regression, robust (HC1) SEs, ZIP3 fixed effects.

- Raw address-mismatch rate: BH 59.8% vs other 48.3% (gap +11.5%)
- **Adjusted BH effect: +13.3% points** (95% CI +12.5% to +14.0%)
- Pseudo R²: 0.048

| term | odds ratio | 95% CI | p |
|---|---|---|---|
| bh | 1.773 | 1.716–1.832 | 1.6e-256 |
| telehealth | 0.602 | 0.587–0.616 | 0.0 |
| solo | 0.691 | 0.67–0.712 | 3.2e-126 |
| yrs_since_update | 1.046 | 1.044–1.049 | 7.3e-301 |
| yrs_since_npi | 0.969 | 0.967–0.971 | 1.1e-228 |
| n_sites | 0.905 | 0.9–0.909 | 0.0 |
