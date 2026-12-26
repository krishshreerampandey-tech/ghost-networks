# Decision log

Every fork in the road gets a short note here: what we chose, what we didn't, and why.
Read these before an interview — they are the answers to "why did you do it that way?"

| # | Decision | Choice | Why |
|---|----------|--------|-----|
| 1 | Language | Python + DuckDB SQL | Most common analyst stack; DuckDB queries a 10GB CSV on a laptop without loading it into memory. |
| 2 | Deliverable | Streamlit dashboard + README write-up | Recruiters can click a live link in 10 seconds; the write-up carries the findings. |
| 3 | Scope | California pilot, then national | Get the full pipeline working end-to-end on a smaller slice before scaling. CA also has a directory-accuracy law (SB 137) for a policy hook. |
| 4 | Data in git | Never commit raw data | Files are huge and public; scripts re-download them, which makes the project reproducible. |
