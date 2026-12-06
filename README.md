# Job Application Tracker Portal

A beginner-friendly full-stack project for tracking job applications, stages, follow-up tasks, recruiter contacts, documents, notes, JD keywords and job-search analytics.

## Technology
- Python + Flask backend
- SQLite database (created automatically)
- HTML, Bootstrap 5 and custom CSS
- Chart.js for analytics
- Werkzeug password hashing and secure file names

## Requirements
- Windows 10/11
- Python 3.10 or newer (Python 3.13 is supported)
- VS Code (recommended)

## Run on Windows PowerShell

1. Extract `Job-Application-Tracker-Portal.zip`.
2. Open the extracted `Job-Application-Tracker-Portal` folder in VS Code.
3. Open **Terminal → New Terminal**. Confirm the terminal is inside the project folder.
4. Create a virtual environment:

```powershell
py -3.13 -m venv venv
```

If Python 3.13 is not installed, use `py -m venv venv`.

5. Activate it:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\venv\Scripts\Activate.ps1
```

6. Install dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

7. Start the application:

```powershell
python app.py
```

8. Open this address in your browser:

`http://127.0.0.1:5000`

9. Register a new account and start adding applications.

The SQLite database file `job_tracker.db` is automatically created in the project root on first run. Keep the terminal running while using the portal. Press `Ctrl + C` to stop the server.

## Exact project structure

```text
Job-Application-Tracker-Portal/
│   app.py
│   requirements.txt
│   README.md
│   .gitignore
│
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── applications.html
│   ├── application_form.html
│   ├── application_detail.html
│   ├── contacts.html
│   ├── reports.html
│   └── import.html
│
├── static/
│   ├── style.css
│   └── sample_applications.csv
│
└── uploads/
    └── .gitkeep
```

## Features
- Registration, login and logout
- Add, edit, delete, search and filter applications
- Pipeline stages: SAVED, APPLIED, OA, SCREEN, TECH, HM, OFFER, REJECT, WITHDRAWN, ACCEPTED
- Per-application tasks and due dates
- Company/recruiter contacts
- Per-application notes
- Resume, cover letter and portfolio uploads (10 MB maximum)
- Download uploaded documents
- JD keyword extraction from a built-in technical skill dictionary
- Dashboard statistics and stage analytics
- CSV import and export

## CSV import format
Required columns: `company`, `role_title`

Optional columns: `location`, `source`, `url`, `stage`

A sample file is available at `static/sample_applications.csv`.

## Important notes
- This is a local educational/demo application, not a deployed production service.
- Uploaded documents and SQLite data are stored locally in the project folder.
- Use your own strong `SECRET_KEY` before deployment. Do not expose the Flask debug server to the public internet.
- The app uses a basic keyword dictionary; it is not an AI model and does not parse resume files to calculate an ATS score.
- Reminder due dates are stored and shown in the dashboard/application page. This starter version does not send email, desktop or background notifications.
- Bootstrap and Chart.js are loaded from public CDNs, so those parts need an internet connection.

## Suggested screenshots for GitHub
1. `01-login-page.png` — login screen
2. `02-dashboard.png` — dashboard with statistics
3. `03-applications-list.png` — applications table
4. `04-application-details.png` — tasks, notes and documents
5. `05-keyword-analysis.png` — extracted JD keywords
6. `06-contacts.png` — contact manager
7. `07-analytics.png` — charts and pipeline report
8. `08-csv-import.png` — CSV import page

## License
MIT
