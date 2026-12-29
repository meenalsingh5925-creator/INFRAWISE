# INFRAWISE
### Intelligent Electricity Infrastructure Analytics & Grid Resilience Platform

LINK: https://infrawise.vercel.app/

INFRAWISE is an electricity infrastructure analytics platform designed to transform historical power-system datasets into actionable intelligence. It combines data engineering, statistical analysis, reliability assessment, geospatial analytics, anomaly detection, and predictive modelling to support evidence-based electricity infrastructure planning.

The platform brings together India-focused electricity analytics and global energy datasets through a unified backend and an interactive web interface.

## Core Capabilities

- **Grid Intelligence:** Analyse electricity generation, demand, supply, and regional performance.
- **Outage & Reliability Analytics:** Examine electricity shortages, reliability indicators, regional variations, and historical trends.
- **Risk Assessment:** Evaluate regional and temporal electricity supply risks using indicator-based scoring.
- **Forecasting:** Compare historical forecasting approaches and explore demand and generation projections.
- **Geospatial Intelligence:** Examine regional infrastructure and geographic distributions where location data is available.
- **Renewable Energy Analytics:** Analyse renewable generation, energy mix, and transition trends.
- **Anomaly Detection:** Identify unusual observations, data inconsistencies, and potential supply-demand imbalances.
- **Research Reports:** Explore processed datasets, analytical summaries, validation results, and research outputs.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript |
| Styling | Tailwind CSS |
| Backend | Python, FastAPI |
| Data processing | Pandas, NumPy |
| Data storage | CSV, Parquet, JSON |
| Data validation | Pydantic, custom validation modules |
| Analytics | Statistical analysis, time-series methods, risk scoring |
| API communication | REST APIs, HTTPX |
| Development | Git, GitHub, Visual Studio Code |

## Architecture

INFRAWISE follows a modular architecture that separates the frontend, backend APIs, ingestion, processing, and validation layers.

```text
INFRAWISE
│
├── frontend/
│   └── Next.js web application
│
├── data-engine/
│   ├── api/             REST API endpoints
│   ├── config/          Application configuration
│   ├── ingestion/       Data acquisition and provenance
│   ├── processing/      Analytics and transformation engines
│   ├── schemas/         Standardised data schemas
│   ├── validation/      Data, API and integration audits
│   └── data/            Raw and processed datasets
│
├── README.md
└── LICENSE
```

### Data Pipeline

1. **Data Acquisition:** Collect and organise electricity datasets from available sources.
2. **Data Validation:** Check schemas, missing values, duplicates, formats, and data consistency.
3. **Data Processing:** Clean, standardise, transform, and integrate compatible datasets.
4. **Analytical Processing:** Generate reliability indicators, risk assessments, forecasts, and regional summaries.
5. **API Delivery:** Expose processed datasets and analytical outputs through FastAPI.
6. **Visualisation:** Present results through the Next.js dashboard.

## Application Modules

| Module | Purpose |
|---|---|
| Grid Intelligence | Electricity generation and supply intelligence |
| Geospatial Insights | Regional infrastructure analysis |
| Outage Analytics | Electricity disruption and reliability analysis |
| Risk Assessment | Regional electricity risk evaluation |
| Forecasting | Demand and generation forecasting |
| Research Reports | Analytical outputs and research findings |

## Backend Setup

Move into the backend directory:

```bash
cd data-engine
```

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure environment variables using `.env.example` as the reference:

```bash
cp .env.example .env
```

Start the FastAPI application:

```bash
uvicorn api.main:app --reload
```

Backend documentation:

- API documentation: `http://127.0.0.1:8000/api/docs`
- ReDoc: `http://127.0.0.1:8000/api/redoc`
- Health endpoint: `http://127.0.0.1:8000/api/health`

## Frontend Setup

Open a separate terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the development server:

```bash
npm run dev
```

Open:

`http://localhost:3000`

## Data and Research Considerations

INFRAWISE is designed to support transparent and reproducible electricity analytics.

- Original and processed datasets are maintained separately.
- Data provenance and integrity checks support traceability.
- Analytical outputs are generated through modular processing pipelines.
- Validation modules assess data quality, API behaviour, and integration compatibility.
- Forecasts and risk scores should be interpreted according to their documented assumptions and validation results.
- Some datasets have incomplete geographic coverage, unverified measurement units, or limited historical observations. These limitations must be considered before drawing operational conclusions.

INFRAWISE is an analytical and decision-support platform; its outputs are not a substitute for verified real-time grid telemetry or operational control systems.

## Project Objectives

1. Build a unified electricity data engineering and analytics platform.
2. Improve visibility into electricity generation, demand, and supply patterns.
3. Identify regional reliability concerns and potential infrastructure risks.
4. Explore forecasting approaches for electricity planning.
5. Support transparent, evidence-based energy transition and resilience research.

## License

This project is distributed under the license included in the repository.

---

**INFRAWISE — Turning Electricity Data into Infrastructure Intelligence.**

