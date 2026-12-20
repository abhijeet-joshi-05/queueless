# QueueLess — Virtual Token & Queue Management System

## 1. What this is
A website where small businesses (clinics, salons, repair centres, service centres) give customers a
digital token instead of a paper slip. The customer sees their token number, how many people are ahead
and how long they will wait — from their phone, without standing in line.

- **Type:** Web application (Django)
- **Status:** In progress
- **Owner:** Abhi

## 2. Goal
Let a customer join a queue from anywhere and come back only when their turn is near, and let the
business run its queue from one simple dashboard.

## 3. Who it is for
| Role | What they do |
| --- | --- |
| Customer | Registers, picks a business, takes a token, tracks position and waiting time, cancels, sees history, turns on notifications |
| Business owner / staff | Sets up the business, sets average service time, opens / pauses / closes the queue, calls the next customer, marks completed / skipped / absent, sees daily stats |

## 4. Pages and features
| Page | Purpose | Status |
| --- | --- | --- |
| Home | What QueueLess does, links to register / log in | Planned |
| Business list | Browse businesses with queue status | Planned |
| Business detail | Business info, queue status, "Get token" button | Planned |
| Customer register / login | Create account and sign in | Planned |
| Business register / login | Create account and business profile | Planned |
| Customer dashboard | Active token, position, waiting time, cancel, history, notifications | Planned |
| Business dashboard | Queue controls, waiting list, current token, action buttons, daily stats | Planned |
| Business profile | Edit business details and average service time | Planned |

Main features: unique token per business per day, live position and waiting time (polling every 5
seconds), email alerts at the 60-minute and 20-minute marks, optional SMS (off by default).

## 5. Look and feel
- **Style:** Clean, professional dashboard look
- **Framework:** none. Our own CSS in `static/css/style.css` (responsive, works on phones)
- **Colours:** green palette (6 variables at the top of `style.css`) with status badges (waiting, serving, completed, cancelled, skipped, absent)
- **Fonts:** System font stack (Segoe UI on Windows)
- **Icons:** Bootstrap Icons font (icons only, no layout code)

## 6. Tech
- **Frontend:** HTML (Django templates), our own CSS, plain JavaScript (`static/js/site.js` for the phone menu and closing messages)
- **Backend:** Python Django (Django ORM, built-in authentication)
- **Database:** PostgreSQL (default), SQLite for quick local testing. No other engine is supported; an unknown `DB_ENGINE` stops the project with an error.
- **Email:** SMTP through Django
- **Optional SMS:** Fast2SMS API
- **Code style:** simple `for` loops, small functions, plain-English comments — easy to explain in a presentation

## 7. File structure
```
manage.py
requirements.txt
.env.example
README.md
queueless/          project settings and main urls
queue/              models, views, forms, urls, admin, notifications, tests, seed_demo command
templates/          all HTML pages
static/             css, js, service worker
plan/               build plan
```

## 8. Decisions log
| Date | Decision | Why |
| --- | --- | --- |
| 2026-11-18 | Project started as a website | User's choice |
| 2026-11-21 | Django + Bootstrap 5, no React | Beginner friendly, easy to explain |
| 2026-11-29 | Bootstrap removed, replaced by our own simple CSS | User had never used Bootstrap and must explain every line |
| 2026-11-21 | Polling every 5 seconds instead of WebSockets | Simpler, as required |
| 2026-11-21 | SQLite by default, MySQL through `.env` | Lets the project run before MySQL is installed |
| 2026-12-20 | MySQL support removed; PostgreSQL (default) and SQLite only | PostgreSQL is the main database, so the temporary MySQL path and PyMySQL were dropped; an unknown `DB_ENGINE` now raises `ImproperlyConfigured` instead of falling back to SQLite |
| 2026-11-21 | SMS off by default | Needs paid credits and DLT registration |

## 9. Next steps
1. Approve the plan in `plan/queueless-plan.md`
2. Build stages 1–9
3. Run the tests and the demo data
4. Follow the README to run it on Windows

---
_Last updated: 20 December 2026_
