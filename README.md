# QueueLess

Thank you for visiting! QueueLess is a virtual token and queue management website for small businesses such as clinics, salons and repair centres.
Customers take a digital token from their phone and see their position and waiting time. Business owners run the queue from one dashboard.

> **Project status: ongoing.** This project is still under development and some changes are still being made. Some features, files and instructions may change over time. Thank you for your patience, and your feedback is always welcome.
>
> **Database:** QueueLess now runs on **PostgreSQL** by default. SQLite is still supported for a quick first run, and MySQL support is temporary.

## Features
- Customer and business owner accounts
- One token per customer per business, numbered fresh every day
- Live position and waiting time (the page checks for updates every 5 seconds)
- Business dashboard: open, pause or close the queue, call the next customer, mark completed, skipped or absent
- Email alerts when a customer's turn is near
- Optional SMS alerts (off by default)
- Contact us page and a site owner control page

## Tech used
| Part | Technology |
| --- | --- |
| Backend | Python, Django |
| Frontend | Django HTML templates, our own CSS, plain JavaScript |
| Database | PostgreSQL (default), SQLite or MySQL |
| Email | SMTP through Django |
| SMS | Fast2SMS (optional) |

## Folder structure
```
manage.py          starts the project
requirements.txt   Python packages needed
.env.example       example settings (copy it to .env)
queueless/         project settings and main urls
core/              models, views, forms, urls, notifications, tests
templates/         all HTML pages
static/            css and js
```

## Run it on Windows

1. Install Python 3.11 or newer from python.org (tick "Add Python to PATH").
2. Open PowerShell in the project folder and create a virtual environment:
   ```
   python -m venv venv
   venv\Scripts\activate
   ```
3. Install the packages:
   ```
   pip install -r requirements.txt
   ```
4. Install PostgreSQL 14 or newer (the Windows installer from postgresql.org is fine), then create a database and a user for QueueLess:
   ```
   psql -U postgres -c "CREATE ROLE queueless LOGIN PASSWORD 'your-password' CREATEDB;"
   psql -U postgres -c "CREATE DATABASE queueless OWNER queueless ENCODING 'UTF8' TEMPLATE template0;"
   ```
   The role needs `CREATEDB` so the tests can build their own test database.
5. Copy the settings file and fill in the database values:
   ```
   copy .env.example .env
   ```
6. Create the database tables:
   ```
   python manage.py migrate
   ```
7. (Optional) Add demo businesses and customers:
   ```
   python manage.py seed_demo
   ```
8. (Optional) Create an admin account (it can open the site control page and `/admin/`):
   ```
   python manage.py createsuperuser
   ```
9. Start the website:
   ```
   python manage.py runserver
   ```
   Open http://127.0.0.1:8000 in your browser.

## Settings (.env file)

All settings are kept in a file named `.env`. It holds private details such as passwords, so it is never uploaded to GitHub. Please use `.env.example` as a template and fill in your own values.

### Use PostgreSQL (default)
```
DB_ENGINE=postgresql
DB_NAME=queueless
DB_USER=queueless
DB_PASSWORD=your-postgresql-password
DB_HOST=127.0.0.1
DB_PORT=5432
```
The driver is `psycopg` (version 3), already listed in `requirements.txt`.

### Use SQLite instead
Leave `DB_ENGINE=sqlite` and the project uses the `db.sqlite3` file in the project folder. Nothing else to install.

### Use MySQL instead (temporary)
Please note that MySQL support is temporary, as PostgreSQL is now the main database. To use MySQL for now, create a database named `queueless` in MySQL, then set:
```
DB_ENGINE=mysql
DB_NAME=queueless
DB_USER=root
DB_PASSWORD=your-password
DB_HOST=127.0.0.1
DB_PORT=3306
```

### Send real emails
If `EMAIL_HOST` is empty, emails are printed in the terminal. For Gmail, use an App Password:
```
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=youraddress@gmail.com
EMAIL_HOST_PASSWORD=your-16-character-app-password
```

### SMS (optional)
Real SMS needs paid Fast2SMS credits and Indian DLT registration. Set `SMS_ENABLED=True` and `FAST2SMS_API_KEY`.

## Run the tests
```
python manage.py test
```

## Owner
Abhi
