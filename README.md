# Manalaroo Digital Muster Book & Factory Management System

## Included in this starter release
- Flask full-stack application with SQLite/PostgreSQL-compatible SQLAlchemy database
- Admin/operator login roles and password hashing
- Initial opening balance seed: 01-12-2026, OL 22,878 kg and BL 4,956 kg
- Daily activity entry for leaf receipts, manufacturing, made tea, fuel, HSD, mandays, shifts and EB units
- Automatic Today, MTD and financial-year YTD summaries
- Date-wise carried-forward own/bought leaf balance calculations
- Daily Muster Book report, print-to-PDF via browser, CSV export
- Audit entries for daily saves and user creation

## Run locally
1. Install Python 3.10 or newer.
2. Extract this ZIP and open a terminal in this folder.
3. Create a virtual environment:
   - Windows: `py -m venv .venv` then `.venv\\Scripts\\activate`
   - macOS/Linux: `python3 -m venv .venv` then `source .venv/bin/activate`
4. Install dependencies: `pip install -r requirements.txt`
5. Copy `.env.example` to `.env` and set a strong `SECRET_KEY`.
6. Run `python app.py`.
7. Open `http://127.0.0.1:5000/admin/initialise` once to create the database and initial admin.
8. Login at `http://127.0.0.1:5000/login`.
   - Initial username: `admin`
   - Initial password: `ChangeMe-2026!`
9. Change the initial admin password before entering real factory data. Do not expose the initialise route on a public server.

## PostgreSQL deployment
Set `DATABASE_URL` in the deployment environment to:
`postgresql+psycopg://USERNAME:PASSWORD@HOST:5432/DATABASE`
Install requirements, run the application behind a production WSGI server (for example Gunicorn), and use HTTPS. Set a strong secret key and `FLASK_DEBUG=0`.

## Important scope notes
This is a working foundation, not yet the complete operational replacement for every physical-register column. The current version includes the core daily-entry and calculation path. Fuel stock, made-tea-by-fuels, detailed productivity, generator meter-difference logic, CTC cut rows, grade stock, total stock, despatches, good-leaf percentages, granular permissions, approval workflow, XLSX and server-generated PDF still need to be implemented and validated against the actual Manalaroo register headings before production use.

## Calculation conventions
- MTD includes first calendar day of selected month through selected date.
- YTD starts on 1 April of the applicable financial year.
- Opening balances are not summed into MTD/YTD.
- Leaf closing = opening + receipts - manufactured green leaf.
- Editing historical entries recalculates the derived balances and summaries from saved records.
