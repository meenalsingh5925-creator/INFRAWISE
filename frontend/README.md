# INFRAWISE — Frontend

The INFRAWISE frontend is an interactive electricity infrastructure intelligence dashboard built with Next.js, React, TypeScript, and Tailwind CSS.

It communicates with the INFRAWISE FastAPI backend to present electricity analytics, grid reliability indicators, forecasting results, regional intelligence, risk assessments, and research outputs.

## Technology Stack

- Next.js 16
- React 19
- TypeScript
- Tailwind CSS 4
- REST API integration

## Dashboard Modules

| Page | Function |
|---|---|
| Home | Platform overview and key intelligence |
| Grid Intelligence | Generation, demand, and supply analytics |
| Geospatial Insights | Regional infrastructure intelligence |
| Outage Analytics | Electricity reliability and disruption analysis |
| Risk Assessment | Regional risk indicators and prioritisation |
| Forecasting | Electricity forecasting outputs |
| Research Reports | Analytical reports and research findings |

## Project Structure

```text
frontend/
├── public/
├── src/
│   └── app/
│       ├── page.tsx
│       ├── layout.tsx
│       ├── globals.css
│       ├── grid-intelligence/
│       ├── geospatial-insights/
│       ├── outage-analytics/
│       ├── risk-assessment/
│       ├── forecasting/
│       └── research-reports/
├── package.json
├── package-lock.json
├── next.config.ts
├── tsconfig.json
└── .env.local
```

## Prerequisites

- Node.js and npm
- INFRAWISE backend configured and running
- Access to the backend API

## Installation

Navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

## Environment Configuration

Create or update `.env.local`:

```env
INFRAWISE_API_BASE_URL=http://127.0.0.1:8000
```

This specifies the local FastAPI backend URL.

For production, configure the environment variable with the deployed backend URL.

## Development

Start the Next.js development server:

```bash
npm run dev
```

Open:

`http://localhost:3000`

## Production Build

Compile the frontend:

```bash
npm run build
```

Start the production server:

```bash
npm run start
```

## Backend Integration

The frontend consumes REST endpoints exposed by the INFRAWISE FastAPI backend.

Local backend documentation:

`http://127.0.0.1:8000/api/docs`

Start the backend separately before using dashboard features that depend on its API responses.

## Design Objectives

- Dark, research-oriented visual interface
- Clear analytical hierarchy and readable charts
- Modular dashboard pages
- Consistent navigation
- Responsive layouts
- Transparent presentation of data availability and analytical limitations

## Deployment

The frontend is designed for production deployment on platforms supporting Next.js, including Vercel.

Configure `INFRAWISE_API_BASE_URL` in the deployment environment and ensure the backend allows requests from the deployed frontend origin.

---

**INFRAWISE — Turning Electricity Data into Infrastructure Intelligence.**