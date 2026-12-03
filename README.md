# LifeFlow

**AI-Powered Blood Donation and Inventory Management Information System**
Endterm group project: a working prototype of an information system for a blood centre in Almaty.

##**Group Members**
| 1-Boranov Daniyar |
| 2-Ryskul Daulet |
| 3-Ospanova Zarina |
| 4-Zhakyp Amir |
| 5-Elshibai Ulzhalgas |

## Repository contents
| Path | What it is |
|---|---|
| `index.html`, `data.json` | The web prototype (works on GitHub Pages) |
| `database/lifeflow.db` | SQLite database: 9 tables, 37,000+ records |
| `database/schema.sql` | Table structure (CREATE TABLE) |
| `dataset_csv/` | Every table as a CSV file |
| `sql/business_queries.sql` | 10 SQL queries that answer business questions |
| `sql/sql_results.md` | The result of every query |
| `ai_notebook/LifeFlow_AI_forecast.ipynb` | AI proof of concept: a 7-day blood demand forecast (Poisson regression), with MAE compared to baselines |
| `source_scripts/` | Python scripts that generate the data, run the queries and export data for the app |

## Prototype features
1. **Donor eligibility and booking.** Checks age, weight, height, the interval since the last donation (60 days for men, 90 for women) and a questionnaire.
2. **Donation and lab result.** New units stay in quarantine until the lab test passes.
3. **Inventory.** Units are sorted first-expiring-first-out, with expiry alerts.
4. **Hospital requests.** Compatible units are matched automatically, and a doctor confirms each issue.
5. **Dashboard.** Stock by blood group, 6 KPIs and 2 supported decisions.
6. **AI forecast.** A 7-day demand forecast per blood group and a donor call list that a doctor must approve.
7. **SQL tab.** The 10 queries with their results.

## How to run
- **Website:** go to Settings → Pages → Deploy from a branch → `main` / `(root)`. You can also run `python -m http.server 8000` in this folder and open http://localhost:8000. Opening index.html by double-click will not work, because the page loads data.json.
- **SQL:** open `database/lifeflow.db` in DB Browser for SQLite (free) → Execute SQL → paste a query from `sql/business_queries.sql`.
- **AI notebook:** open `ai_notebook/LifeFlow_AI_forecast.ipynb` in Jupyter or Google Colab (upload `lifeflow.db` next to it). Needs pandas, numpy, scikit-learn and matplotlib.
- **Re-create the data:** in `source_scripts/`, run `python generate_data.py lifeflow.db asis` for the current manual process and `python generate_data.py tobe.db tobe` for LifeFlow's rules.

## Data
All records are **synthetic**, generated for this project from public figures for the Almaty City Blood Centre (28 hospitals, 110–120 transfusions a day, about 1 in 5 donors deferred) and scaled to about 10%. Period: 3 Dec 2024 – 2 Dec 2026.

## Chekpoints
**Part-1** https://canva.link/ra2qv6q1bgi7iby
