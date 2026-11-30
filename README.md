# Wafra (وفرة)

Wafra is a mobile marketplace that connects farmers and buyers in Saudi Arabia and supports agricultural planning with demand forecasting. It was developed as a graduation project in the Information Systems Department at King Saud University.

## Features

**Farmers**
- Manage farm produce and crops, chosen from a predefined crop catalog
- View monthly category-level and annual crop-level demand forecasts
- Receive harvest recommendations with a suggested selling window, an expected demand index, and a confidence score
- Check whether current weather at the farm's location is suitable for field work
- Receive and respond to buyer order requests, and create sales agreements

**Buyers**
- Browse farms by region and view available produce by category
- Send order requests to farmers
- View sales agreements and rate farms

**Admins**
- Upload datasets, which are validated and passed to the forecasting pipelines
- Add crop care instructions

## Tech stack

| Layer | Technology |
|---|---|
| Mobile app | Expo, React Native, TypeScript |
| Backend | Django (Python) |
| Database | PostgreSQL (Neon) |
| Forecasting | pandas, statsmodels, scikit-learn, XGBoost, Prophet |
| Weather data | Open-Meteo API |

## Repository structure

```
backend/
  accounts/        User accounts, authentication, and account recovery
  forecasting/     Data models, forecasting pipelines, harvest recommendations,
                   weather feature, API views, and tests
  wafra_backend/   Django project settings and URL configuration
  requirements.txt
frontend/          Expo React Native application
docs/              Feature documentation
```

## Getting started

### Backend

Requires Python 3.

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux
pip install -r requirements.txt
```

Create a `.env` file in `backend/` with the following variables:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string |
| `SECRET_KEY` | Django secret key |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `MAIL_FROM` | Email settings for account recovery codes |

Then apply the migrations and start the server:

```bash
python manage.py migrate
python manage.py runserver
```

### Mobile app

Requires Node.js.

```bash
cd frontend
npm install
```

By default, the app connects to the backend at `http://localhost:8000/api`. To run the app on a phone with Expo Go, create a `frontend/.env` file that points to your computer's IP address instead, and start the backend with `python manage.py runserver 0.0.0.0:8000`:

```
EXPO_PUBLIC_API_URL=http://YOUR-COMPUTER-IP:8000/api
```

Then start the app:

```bash
npx expo start
```

Open the app in Expo Go on a phone, or in an Android or iOS emulator.

## Running the tests

The automated tests run against a PostgreSQL database. Use a separate development or test database, never the production one.

```bash
cd backend
python manage.py test <module> --keepdb -v 1
```

For example, `python manage.py test forecasting.test_weather_rules --keepdb -v 1`.

## Datasets

Forecasting uses two public datasets:
- **Annual Crop Request Dataset:** yearly request counts for individual crops
- **Monthly Category-Level Sales Dataset:** monthly sales quantities for produce categories

Dataset preparation, model selection, and evaluation are described in Chapter 5 of the project report.

## Team

- Deem, team leader
- Hatoon
- Norah
- Sarah
- Aryam

Supervisor: Dr. Asma Alzyadi
