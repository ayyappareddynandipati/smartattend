# SmartAttend: Face Recognition Attendance System

Marks a whole classroom's attendance from one webcam frame by recognising multiple faces at once, with dashboards for Admin, Faculty and Students.

[![CI](https://github.com/ayyappareddynandipati/smartattend/actions/workflows/ci.yml/badge.svg)](https://github.com/ayyappareddynandipati/smartattend/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-7-646CFF?logo=vite&logoColor=white)
![MUI](https://img.shields.io/badge/MUI-7-007FFF?logo=mui&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-YuNet%20%2B%20SFace-5C3EE8?logo=opencv&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?logo=postgresql&logoColor=white)

**Live demo:** [smartattend-mu.vercel.app](https://smartattend-mu.vercel.app) · **API docs:** [smartattend-api-7563.onrender.com/docs](https://smartattend-api-7563.onrender.com/docs)

> The backend runs on Render's free plan. If the site is slow to respond at first, the server is waking up; give it about a minute.

<!-- TODO: record a 20–30 s GIF of a Faculty session recognising faces and save it as docs/demo.gif, then uncomment: -->
<!-- ![SmartAttend demo](docs/demo.gif) -->

| Admin dashboard | Faculty live session | Student dashboard |
|---|---|---|
| TODO: `docs/screenshots/admin-dashboard.png` | TODO: `docs/screenshots/faculty-session.png` | TODO: `docs/screenshots/student-dashboard.png` |

## Problem → Solution

- **Problem:** Roll calls in large classes waste time and allow proxy attendance, and biometric devices need extra hardware.
- **Solution:** Faculty point an ordinary webcam at the class. SmartAttend detects every face, matches each one to enrolled students in that section, and logs them as present with a confidence score.
- **Result:** Attendance is recorded per session, students can see their own records, and Faculty can download CSV/Excel reports.

## Features

- **Multi-face recognition:** OpenCV's YuNet finds every face and SFace turns each one into a 128-number embedding. Faces are matched to students by cosine similarity, one student per face, in about 0.1–0.4 s per class photo on a CPU. See [How it works](docs/HOW_IT_WORKS.md).
- **Safe matching:** faces under 48 px need a stricter score and show *"Too far - move closer"* instead of risking a wrong student being marked present.
- **Face enrolment:** Admin enrols students by webcam capture or image upload; the largest face in each image is used.
- **Role-based access:** JWT login; Admin, Faculty and Student dashboards behind role-protected routes; new users must change their password on first login.
- **Attendance sessions:** a student detected several times in one session is logged once; completing a session returns present and absent lists.
- **Reports:** download a session's attendance as CSV or Excel.
- **E-mail notifications:** students are e-mailed when marked present, and absent students when a session is completed (SMTP, optional).

## Tech Stack

| Layer | Technologies |
|---|---|
| Frontend | React 19, Vite 7, Material UI 7, React Router 7, Axios, react-webcam |
| Backend | Python 3.11, FastAPI, Uvicorn, SQLAlchemy, PostgreSQL (Neon) or SQLite locally |
| Auth | JWT (python-jose), PBKDF2-SHA256 password hashing (passlib) |
| Face recognition | OpenCV DNN: YuNet detector + SFace recognizer (ONNX, CPU only, no TensorFlow), NumPy |
| Reports & e-mail | pandas, openpyxl, smtplib |
| Quality | pytest, Vitest, React Testing Library, ruff, ESLint, Prettier, GitHub Actions |

## Architecture

```mermaid
flowchart LR
    subgraph Browser["React + Vite"]
        UI["Admin / Faculty / Student dashboards"]
        Cam["Webcam capture"]
    end

    subgraph API["FastAPI backend"]
        Auth["/auth, /users"]
        Mgmt["/sections, /students"]
        Att["/attendance"]
        Face["Face service: YuNet detect → SFace embed → cosine similarity"]
        Mail["E-mail service (SMTP)"]
    end

    DB[("Postgres / SQLite: users, sections, students, embeddings, attendance_logs")]

    UI -- "JWT via Axios" --> Auth
    UI --> Mgmt
    Cam -- "frame" --> Att
    Mgmt -- "enrol images" --> Face
    Att --> Face
    Auth --> DB
    Mgmt --> DB
    Att --> DB
    Att -- "present / absent" --> Mail
```

## API Endpoints

Interactive docs are at `/docs` when the backend is running.

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/auth/token` | Public | Log in (form data) and get a JWT |
| POST | `/users/` | Admin | Create a user |
| GET | `/users/` | Admin | List users |
| DELETE | `/users/{user_id}` | Admin | Delete a user (not yourself) |
| POST | `/users/change-password` | Logged in | Change own password |
| POST | `/users/{user_id}/reset-password` | Admin | Reset a user's password |
| POST | `/sections/` | Admin | Create a section |
| GET | `/sections/` | Logged in | List sections |
| GET | `/sections/{section_id}` | Logged in | Get a section |
| PUT | `/sections/{section_id}` | Admin | Update a section |
| DELETE | `/sections/{section_id}` | Admin | Delete a section with no students |
| POST | `/students/` | Admin | Add a student and create their login (username and initial password = roll number) |
| GET | `/students/` | Logged in | List students with enrolment status |
| PUT | `/students/{student_id}` | Admin | Update a student |
| DELETE | `/students/{student_id}` | Admin | Delete a student and their login |
| POST | `/students/{student_id}/enroll` | Admin | Upload face images to enrol |
| POST | `/attendance/recognize` | Faculty, Admin | Recognise faces in a frame and mark attendance |
| GET | `/attendance/logs/{session_id}` | Faculty, Admin | Attendance log for a session |
| GET | `/attendance/export/{session_id}?format=csv\|excel` | Faculty, Admin | Download a session report |
| GET | `/attendance/my-logs` | Student | Own attendance history |
| POST | `/attendance/session/{session_id}/complete` | Faculty, Admin | Complete a session and e-mail absentees |

## Getting Started

**Prerequisites:** Python 3.11, Node.js 20+, Git

```bash
git clone https://github.com/ayyappareddynandipati/smartattend.git
cd smartattend
```

**1. Backend**

```bash
cd backend
python -m venv venv
source venv/bin/activate              # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                  # Windows: copy .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # paste the output as SECRET_KEY in .env

python app/create_initial_data.py     # creates tables and the first admin
uvicorn app.main:app --reload --port 8000
```

`backend/.env.example`:

| Variable | Needed? | What it does |
|---|---|---|
| `SECRET_KEY` | Yes | Signs login tokens |
| `DATABASE_URL` | For hosting | Postgres URL (e.g. Neon). Empty = local SQLite file |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | For hosting | First admin account. Empty password = local default `admin123` |
| `CORS_ORIGINS` | For hosting | Frontend URL(s), comma-separated |
| `FACE_MATCH_THRESHOLD` | No | Match score needed (default 0.363). Raise it if you see wrong matches |
| `SMTP_*` | No | E-mail settings. Without them, e-mails are written to the server log |

**2. Frontend** (new terminal)

```bash
cd Frontend
npm install
npm run dev
```

Open http://localhost:5173 and log in with the local default admin `admin` / `admin123`, created by `create_initial_data.py`. You'll be asked to change the password on first login. To use a different backend URL, set `VITE_API_URL` (see `Frontend/.env.example`).

## How It Works

1. **Enrol:** the admin uploads 3–5 photos of a student. The largest face in each photo is turned into a 128-number *embedding* and saved. The photo itself isn't stored.
2. **Detect:** during a session, each webcam frame goes to the backend, where **YuNet** finds every face and its 5 landmarks (eyes, nose, mouth corners).
3. **Recognise:** each face is straightened using the landmarks, cropped to 112×112 and turned into an embedding by **SFace**.
4. **Match:** each face is compared with every enrolled student in the section by cosine similarity, in one matrix operation. Pairs are accepted from the best score down, one student per face, above 0.363 (or 0.5 for faces under 48 px).
5. **Log:** matched students are marked Present once per session. *Complete session* lists the absentees and can e-mail them.

On the test photos the new pipeline found 61 faces (the old DeepFace version found 50), identified 74% of them correctly in a degraded copy (old: 42%) with **0 wrong matches**, and runs in 0.1–0.4 s per photo instead of 7–15 s. Full details and limits: **[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md)**.

## Testing

```bash
# Backend: 44 pytest tests (auth, roles, users, sections, students, attendance, matching, real face models)
cd backend
pip install -r requirements-test.txt
ruff check .
pytest -q
python scripts/evaluate_faces.py      # accuracy check on the photos in test/

# Frontend: 12 Vitest + React Testing Library tests (Login, PrivateRoute, session storage)
cd Frontend
npm run lint
npm test
```

Backend tests use an in-memory SQLite database. Most stub the face service, and `test_face_service.py` runs the real YuNet + SFace models on a photo from `test/`. CI runs all of this, plus Prettier and `npm run build`, on every push and pull request.

## Deployment (free)

| Part | Host | Free tier notes |
|---|---|---|
| Frontend | **Vercel** | Static React build over HTTPS, which the webcam needs |
| Backend | **Render** free web service | 512 MB RAM; this backend peaks at about 250 MB. Sleeps after 15 min idle, and the first request then takes about a minute |
| Database | **Neon** free Postgres | 1 GB storage; data survives backend restarts |

**1. Database: Neon**
1. Sign up at [neon.com](https://neon.com) and create a project (pick the region closest to your Render region).
2. Copy the **connection string** (`postgresql://...neon.tech/neondb?sslmode=require`).

**2. Backend: Render**
1. On [render.com](https://render.com), choose **New → Blueprint** and connect this repo. Render reads [`render.yaml`](render.yaml).
2. When asked, paste `DATABASE_URL` (from Neon), choose an `ADMIN_PASSWORD`, and set `CORS_ORIGINS` to your Vercel URL (you can fill this in after step 3 and redeploy). `SECRET_KEY` is generated for you.
3. Deploy, then open `https://<your-service>.onrender.com/docs` to check it's running.

To set it up by hand instead: **New → Web Service**, Root Directory `backend`, Build Command `pip install -r requirements.txt && python app/create_initial_data.py`, Start Command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, and the same environment variables plus `PYTHON_VERSION=3.11.9`.

**3. Frontend: Vercel**
1. On [vercel.com](https://vercel.com), choose **Add New → Project** and import this repo.
2. Set **Root Directory** to `Frontend` (Vercel detects Vite), and add the environment variable `VITE_API_URL=https://<your-service>.onrender.com`.
3. Deploy. `Frontend/vercel.json` already rewrites all routes to `index.html`, so refreshing `/admin` or `/faculty` works.
4. Put the Vercel URL in this README's **Live demo** line, in the repo's **About → Website** field, and in Render's `CORS_ORIGINS`.

> Before a demo, open the backend URL once so Render wakes it up.

<!-- TODO: after deploying, create a demo faculty account with demo-only credentials and list it here. -->

## Folder Structure

```
smartattend/
├── .github/workflows/ci.yml   # Lint, test and build on push / PR
├── backend/
│   ├── app/
│   │   ├── api/               # auth, users, sections, students, attendance, deps
│   │   ├── core/              # config (.env), database, security (JWT, hashing)
│   │   ├── models/            # SQLAlchemy models
│   │   ├── ml_models/         # YuNet + SFace ONNX models
│   │   ├── services/          # face_recognition.py, embeddings.py, email_service.py
│   │   ├── create_initial_data.py
│   │   ├── init_db.py
│   │   └── main.py            # FastAPI app, CORS, routers
│   ├── scripts/               # evaluate_faces.py accuracy check
│   ├── tests/                 # pytest suite
│   ├── .env.example
│   ├── requirements.txt
│   ├── requirements-test.txt
│   └── ruff.toml
├── Frontend/
│   ├── src/
│   │   ├── __tests__/         # Vitest + RTL tests
│   │   ├── api/               # Axios client with JWT interceptor
│   │   ├── components/        # layout, common UI, PrivateRoute, ChangePassword
│   │   ├── context/           # AuthContext (multi-role sessions)
│   │   ├── pages/             # Login, Admin, Faculty, Student dashboards
│   │   ├── styles/
│   │   └── utils/             # sessionManager.js
│   ├── .env.example
│   ├── vercel.json
│   └── package.json
├── docs/HOW_IT_WORKS.md       # Pipeline, matching rules, accuracy results
├── render.yaml                # Render Blueprint for the backend
├── test/                      # Sample group photos for the accuracy check
├── PRD                        # Product requirements document
└── LICENSE
```

## Future Improvements

- **Self-service password reset:** add an e-mailed OTP or reset link (for now, admins reset passwords).
- **Faculty-section mapping:** let faculty run sessions only for the sections they teach.
- **Liveness detection:** prevent attendance being marked from a photo of a student.
- **Code-splitting:** the production bundle is over 500 kB; lazy-load the dashboards.

## Author

**Ayyappa Reddy Nandipati**, Full Stack Developer · ServiceNow CSA & CAD
[Portfolio](https://ayyappareddy.vercel.app) · [LinkedIn](https://www.linkedin.com/in/ayyappareddyn) · [ayyappareddynandipati@gmail.com](mailto:ayyappareddynandipati@gmail.com)

Licensed under the [MIT License](LICENSE).
