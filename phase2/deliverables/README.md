# Phase 2 deliverables (Section 5.4 of the project brief)

| # | Deliverable | Where | Status |
|---|---|---|---|
| 1 | Notebook with all code and outputs | `../dlp-project-phase2.ipynb` | Done. The "📝 fill in" cells now hold the observations, which were derived from the notebook's own outputs. |
| 2 | Report (IEEE two-column, max 4 pages) | `report/main.tex` + `report/figures/` | Upload the `report/` folder to Overleaf and compile with pdfLaTeX. Then fill in the red placeholders and check that it fits in 4 pages. |
| 3 | Streamlit app: source code and link | `streamlit_app/` | The code is extracted from the notebook. Copy `model/` from the Kaggle output, deploy, then add the link and a screenshot to the report. |
| 4 | Contribution statement | `contribution_statement.md` | Draft: replace the [Member A/B] fields. |
| 5 | Viva | — | Both members must be able to explain every part of the code. |

## Still to do by hand

1. Download `streamlit_app.zip` (or `/kaggle/working/streamlit_app/model/`) from the Kaggle run. Put `head.pt`, `scaler.npz` and `config.json` into `streamlit_app/model/`.
2. Push `streamlit_app/` to its own GitHub repository and deploy it on share.streamlit.io.
3. Upload `demo_test_episode.csv` (Kaggle output) to the app and take a screenshot. Save it as `report/figures/app_screenshot.png`, then swap the placeholder box in `main.tex` for the commented `\includegraphics` line.
4. In `main.tex`, replace the red placeholders: partner name, roll numbers and the app URL.
5. If the PDF runs past 4 pages, drop the autoencoder figure or the label-budget figure first.
