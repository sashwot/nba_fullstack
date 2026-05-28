# Jashnix — Full Stack Sports Prediction App

Jashnix is a React + FastAPI + MySQL + XGBoost app for NBA and college football predictions, confidence checks, data quality audits, and matchup history.

## Project Structure

```
nba_fullstack/
├── backend/
│   ├── main.py                  # FastAPI app entry
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── .env.example             # copy to .env and fill in
│   ├── core/
│   │   ├── config.py            # settings / env vars
│   │   ├── database.py          # SQLAlchemy + MySQL
│   │   └── auth.py              # JWT auth utilities
│   ├── models/
│   │   ├── user.py              # User table
│   │   └── prediction.py        # Prediction table
│   ├── schemas/
│   │   ├── user.py              # Pydantic schemas
│   │   └── prediction.py
│   ├── routers/
│   │   ├── auth.py              # /api/auth/*
│   │   └── predictions.py       # /api/predictions/*
│   ├── sports/
│   │   └── nba/
│   │       ├── train_model.py    # NBA data fetch + XGBoost training
│   │       └── combined_model.py # NBA ensemble model
│   ├── train_model.py           # wrapper for sports/nba/train_model.py
│   ├── combined_model.py        # wrapper for sports/nba/combined_model.py
│   └── nba_model/               # ← copy from nba_predictor_saas
│       ├── xgb_model.pkl
│       ├── feature_cols.pkl
│       ├── feature_ranges.pkl
│       └── schema.json
├── frontend/
│   ├── src/
│   │   ├── api/client.js        # Axios + interceptors
│   │   ├── hooks/useAuth.js     # Zustand auth store
│   │   ├── components/Layout.jsx
│   │   └── pages/
│   │       ├── Login.jsx
│   │       ├── Register.jsx
│   │       ├── Dashboard.jsx
│   │       ├── Predict.jsx
│   │       └── History.jsx
│   ├── Dockerfile
│   └── nginx.conf
├── AWS/
│   ├── cloudformation/         # scalable ECS/Fargate + RDS deployment
│   ├── scripts/                # deploy/build helper scripts
│   └── README.md               # AWS deployment runbook
├── Azure/
│   ├── bicep/                  # scalable Container Apps + MySQL deployment
│   ├── scripts/                # deploy/build helper scripts
│   └── README.md               # Azure deployment runbook
└── docker-compose.yml
```

Future sports should follow the same shape under `backend/sports/<sport>/`.
For example, MLB model/data code can live in `backend/sports/mlb/` without
mixing baseball-specific features into the NBA model files.

## Quick Start (Local Dev)

### 1. MySQL
```bash
# Option A: Docker
docker run -d --name nba_mysql \
  -e MYSQL_ROOT_PASSWORD=NbaPredictor@123 \
  -e MYSQL_DATABASE=nba_predictor \
  -p 3306:3306 mysql:8.0

# Option B: local MySQL
mysql -u root -p -e "CREATE DATABASE nba_predictor;"
```

### 2. Backend
```bash
cd backend

# copy model files from nba_predictor_saas
cp -r ../nba_predictor_saas/nba_model ./nba_model

# env
cp .env.example .env
# edit .env with your DB credentials

# install + run
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

## Full Stack with Docker
```bash
# Start the app
cd /Users/sashwotkoirala/Desktop/nba_fullstack
docker compose up -d --build
# frontend → http://localhost:5173
# backend  → http://localhost:8000/docs
# Stop the app
docker compose stop

# copy model files first
cp -r nba_predictor_saas/nba_model backend/nba_model

docker-compose up --build
# frontend → http://localhost:5173
# backend  → http://localhost:8000/docs
```

## Scalable AWS Deployment

AWS deployment files live in `AWS/`.

The scalable deployment uses:

- ECS Fargate for frontend and backend services
- Application Load Balancer routing `/api/*` to FastAPI
- ECR for Docker images
- RDS MySQL for the database
- Secrets Manager for database and JWT secrets
- ECS Service Auto Scaling

Start with:

```bash
bash AWS/scripts/deploy-base.sh
bash AWS/scripts/build-and-push.sh
bash AWS/scripts/deploy-app.sh
```

See `AWS/README.md` for the full step-by-step deployment flow.

## Scalable Azure Deployment

Azure deployment files live in `Azure/`.

The scalable deployment uses:

- Azure Container Apps for frontend and backend services
- Azure Container Registry for Docker images
- Azure Database for MySQL Flexible Server
- Log Analytics for app logs
- Container Apps autoscaling

Start with:

```bash
bash Azure/scripts/deploy-base.sh
bash Azure/scripts/build-and-push.sh
bash Azure/scripts/deploy-app.sh
```

See `Azure/README.md` for the full step-by-step deployment flow.

For Azure student subscriptions where managed MySQL is blocked, the scalable demo path is Azure Container Apps plus an external MySQL-compatible database:

```bash
bash Azure/scripts/deploy-base-external-db.sh
bash Azure/scripts/build-and-push.sh
bash Azure/scripts/deploy-app-external-db.sh
```

For a simpler non-scalable demo with MySQL in Docker, use:

```bash
bash Azure/scripts/deploy-base-docker-mysql.sh
bash Azure/scripts/build-and-push.sh
bash Azure/scripts/deploy-app-docker-mysql.sh
```

## API Endpoints

| Method | Endpoint                    | Auth | Description             |
|--------|-----------------------------|------|-------------------------|
| POST   | /api/auth/register          | No   | Create account          |
| POST   | /api/auth/login             | No   | Login, get JWT          |
| GET    | /api/users/me               | Yes  | Current user profile    |
| POST   | /api/predictions/predict    | Yes  | Run prediction, save    |
| GET    | /api/predictions/history    | Yes  | Paginated history       |
| GET    | /api/predictions/stats      | Yes  | User stats              |
| DELETE | /api/predictions/{id}       | Yes  | Delete a prediction     |

## MySQL Schema (auto-created)

```sql
CREATE TABLE users (
  id INT PRIMARY KEY AUTO_INCREMENT,
  email VARCHAR(255) UNIQUE NOT NULL,
  username VARCHAR(100) UNIQUE NOT NULL,
  hashed_pw VARCHAR(255) NOT NULL,
  is_active BOOLEAN DEFAULT TRUE,
  is_admin BOOLEAN DEFAULT FALSE,
  created_at DATETIME,
  updated_at DATETIME
);

CREATE TABLE predictions (
  id INT PRIMARY KEY AUTO_INCREMENT,
  user_id INT REFERENCES users(id),
  home_team VARCHAR(100),
  away_team VARCHAR(100),
  home_win_probability FLOAT,
  away_win_probability FLOAT,
  predicted_winner VARCHAR(100),
  confidence VARCHAR(20),
  input_features JSON,
  model_version VARCHAR(20),
  created_at DATETIME
);
```
