L7 Informatics Internship - Expense Tracker

A full-stack Python application for tracking personal expenses, setting budgets, and splitting costs with groups.

## Features
- **Dashboard:** Visual charts and monthly summaries.
- **Budgets:** Set monthly limits with custom alert thresholds.
- **Groups:** Splitwise-style expense sharing.
- **Reports:** Exportable CSV reports and trend analysis.
- **Tech Stack:** Python (Flask), MongoDB, Docker, HTML/CSS/JS.

How to Run

Option 1: Using Docker (Recommended)
1. Ensure Docker Desktop is running.
2. Open terminal in the project root.
3. Run: `docker-compose up --build`
4. Access the app at `http://localhost:5000`

Option 2: Local Python Setup
1. Install MongoDB and ensure it is running on port 27017.
2. Install dependencies: `pip install -r requirements.txt`
3. Run the app: `python app.py`

Test Steps (Validation)
Follow these steps to validate the application functionality:

1. Registration: Go to `/register`, create a user "testuser".
2. Set Budget: Navigate to "Set Budget". Select "Food", Month "Current", Amount "$1000", Alert Threshold "10%".
3. Log Expense: Go to "Add Expense". Add $950 for "Food".
4. Verify Alert: You should see a yellow warning banner: "Only 5.0% of your Food budget left!".
5. Group Split: - Create a group "Roommates" with another registered user.
   - Add a $100 expense to this group.
   - Go to "Groups" -> "View" to see the split calculation ($50 owed).
6. Reports: Go to "Reports" and click "Export Report" to download the CSV.

## Design Decisions
- **Database:** Used MongoDB to handle flexible schema for expenses and group metadata.
- **Architecture:** Followed MVC pattern (Models in DB, Views in Templates, Controller in app.py).
