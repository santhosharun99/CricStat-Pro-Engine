# CricStat Pro Engine

Cricket analytics engine built on ball-by-ball data from every men's international and major T20 league match: player deep dives, head-to-head duels, full match scorecards, live scores, and a natural-language "ask the database" agent.

![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?style=flat&logo=duckdb&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat&logo=postgresql&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=flat&logo=streamlit&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-000000?style=flat&logo=nextdotjs&logoColor=white)

## Features

- **Player Deep Dive:** overview, phase-wise scoring (powerplay / middle / death), venue splits and weaknesses by bowling type.
- **Head-to-Head:** batter vs bowler duel breakdown across formats.
- **Match Scorecards:** innings-by-innings archive for any match in the database.
- **Live Scores:** live match feed via the Cricbuzz API on RapidAPI.
- **Ask CricStat (agent):** FastAPI endpoint (`api.py`) that turns a plain-English question into SQL with an LLM (Llama 3.3 70B on Groq), runs it, auto-fixes common SQL errors, and answers only from the query result. Next.js chat front end in `web/`.

## How it works

1. `ingest_pro.py` / `setup_duckdb.py` parse Cricsheet JSON match files (Tests, ODIs, T20Is, IPL, World Cups and more) in parallel.
2. Deliveries, matches and player metadata go into DuckDB (`cricstat.duckdb`) for local analysis, or Postgres (Supabase) for the hosted version.
3. `dashboard.py` / `app_enhanced.py` are the Streamlit apps on top.

## Run

```bash
pip install -r requirements.txt
cp .env.example .env        # fill in your own keys
streamlit run app_enhanced.py
```

## Data

Ball-by-ball match data from [Cricsheet](https://cricsheet.org/downloads/) (Open Data Commons Attribution License); player identities from the [Cricsheet people register](https://cricsheet.org/register/). Live scores from the [Cricbuzz API on RapidAPI](https://rapidapi.com/cricketapilive/api/cricbuzz-cricket).
