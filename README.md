# OfficeHours

An appointment booking system for scheduling academic office hours with faculty members at Umm Al-Qura University.
Built for the Project Management course (Term 1447/1448 H).

## Features

1. **Accounts and roles**: students and faculty register with a university email (`@uqu.edu.sa`) and log in. Passwords are stored hashed.
2. **Faculty slot management**: faculty members add office-hour slots (date, time, location), see which slots are booked and by whom, and delete slots. Overlapping slots are rejected.
3. **Student booking**: students browse free slots, filter by faculty member, book a slot with a reason for the visit, and cancel their bookings. A database constraint stops two students from booking the same slot.

**Out of scope (future version):** email / SMS reminders before the appointment.

## Tech stack

- Python 3 + Flask (backend)
- SQLite (database)
- HTML, CSS, Jinja2 templates (frontend)

## How to run

```bash
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000

The database file `officehours.db` is created automatically on first run with demo data.

| Demo account | Email | Password |
|---|---|---|
| Student | faisal@uqu.edu.sa | 123456 |
| Faculty | ahmed@uqu.edu.sa | 123456 |
| Faculty | sara@uqu.edu.sa | 123456 |

To reset the demo data, delete `officehours.db` and run the app again.

## Database schema

| Table | Columns |
|---|---|
| users | id, full_name, email (unique), password (hashed), role (student/faculty), department |
| slots | id, faculty_id → users, slot_date, start_time, end_time, location |
| bookings | id, slot_id → slots (unique), student_id → users, reason, created_at |

## Project structure

```
OfficeHours/
├── app.py              # routes, database, business rules
├── requirements.txt
├── static/style.css
└── templates/
    ├── base.html
    ├── login.html
    ├── register.html
    ├── student.html
    └── faculty.html
```
