# HCM Lite — Saylani Hackathon Starter

AI-assisted Human Capital Management web app for Admin, HR and Employees.

## Requirements
- Python 3.9+
- Internet connection for installing packages

## Run
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
Open the local URL shown by Streamlit (usually http://localhost:8501).

## First login
- Username: `admin`
- Password: `admin123`

Change the starter password before using this app with real employee data. This is a hackathon/demo starter, not a production HR/payroll system.

## Included modules
- Role-based login (Admin, HR, Employee)
- Employee directory and registration
- Web check-in/check-out
- Leave requests and HR approval/rejection
- Basic payroll draft and CSV export
- Dashboards and attendance chart
- Organization settings
- Announcements
- Audit log
- Basic data-backed assistant demo

## Important limitations
- Passwords use a simple SHA-256 demo hash; production must use bcrypt/Argon2.
- No JWT/API separation, advanced server-side authorization, password reset, PDF payslips, CSV employee import, full payroll tax engine, or live LLM tool-calling is included yet.
- Camera + GPS attendance is not included.
- Payroll calculation is a simplified draft calculation and should not be used for real salary disbursement.
- The database is created automatically as `hcm_lite.db` beside `app.py`.

## Project structure
```
HCM_Lite_Hackathon_Project/
├── app.py
├── requirements.txt
├── .env.example
├── README.md
└── .gitignore
```
#DEPLOYED LINK
-STREAMLIT: https://hcm-lite-hr-management-system.streamlit.app/
