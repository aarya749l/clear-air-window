# Clear Air Window — Winter Smog Outdoor & Practice Planner

**Built for WeMakeDevs × AWS Winter Hacks (Bharat Builds Tour, Dec 17–20, 2026)**

Clear Air Window helps campus sports captains, runners, and families pick the safest **ground** and **2-hour time slot** during Indian winter smog spells—especially when air-quality monitoring data is patchy.

## The Hard Problem We Solve
Comparing two grounds by raw AQI is misleading during winter inversions:
- **Ground A** might show AQI **142** from a monitoring station **0.6 km away** updated **8 minutes ago**.
- **Ground B** might show AQI **118** from a station **9.4 km away** that last reported **4.5 hours ago** (before evening traffic and thermal inversion).

Clear Air Window computes a **Spatial-Temporal Confidence Score** using exponential distance decay and freshness decay, plus a **Winter Inversion Uncertainty Penalty** (6–9 AM and 7–11 PM IST), to calculate an **Effective (Risk-Adjusted) AQI** and recommend the safest high-confidence ground and 2-hour window.

## Architecture & AWS Services Used
```mermaid
flowchart LR
    U[Web Dashboard UI] --> APIGW[Amazon API Gateway]
    APIGW --> L[AWS Lambda / FastAPI + Mangum]
    L --> OM[Open-Meteo Air Quality API]
    L --> DDB[(Amazon DynamoDB Snapshot Cache)]
    L --> SA[AWS Strands Agents SDK]
    EB[Amazon EventBridge 30m Rule] --> L
```

- **AWS Strands Agents SDK (`strands-agents`)**: Powers the natural-language Practice Planner Agent with custom `@tool` functions (`rank_grounds_for_city`, `get_hourly_clear_windows`, `compare_station_confidence`). Supports Amazon Bedrock or Groq/OpenAI-compatible models, with a deterministic fallback.
- **AWS SAM (`template.yaml`) + AWS Lambda + API Gateway**: Serverless deployment template packaging the FastAPI backend via Mangum.
- **Amazon DynamoDB (`boto3`)**: Caches station AQI snapshots with TTL (`expires_at`) and supports both AWS Cloud DynamoDB and local **LocalStack** (`AWS_ENDPOINT_URL=http://localhost:4566`).
- **Amazon EventBridge**: Scheduled 30-minute refresh trigger defined in `template.yaml`.

## Quick Start (Local — Runs in 60 Seconds)

### 1. Create a virtual environment & install dependencies
```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r backend/requirements.txt
```

### 2. (Optional) Configure AI & AWS environment variables
Copy `.env.example` to `.env`:
- To use **AWS Strands Agents with Amazon Bedrock**: configure AWS CLI (`aws configure`) with Bedrock access.
- To use **AWS Strands Agents with Groq** (free/fast): set `GROQ_API_KEY=your_key`.
- To use **LocalStack DynamoDB** locally: set `AWS_ENDPOINT_URL=http://localhost:4566` and `DYNAMODB_TABLE=ClearAirSnapshots`.
- Works out-of-the-box with zero keys using live Open-Meteo data + deterministic Strands tool fallback!

### 3. Run the app
```bash
cd backend
uvicorn main:app --reload --port 8000
```
Open **http://localhost:8000** in your browser.

## Deploy to AWS Cloud (Optional — Requires AWS Console Account + SAM CLI)
```bash
sam build
sam deploy --guided
```

## AI Coding Tools Disclosure
Built with assistance from **Gemini** for architecture design, scaffolding, and UI prototyping; customized, tested, and verified by the author during Winter Hacks (Dec 20, 2026).
