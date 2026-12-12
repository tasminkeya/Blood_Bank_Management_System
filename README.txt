BLOOD BANK MANAGEMENT SYSTEM
HTML + CSS + JavaScript + Python Flask + MySQL

PROJECT LOCATION
Save/extract this folder as:
D:\Blood bank

1. INSTALL REQUIRED PYTHON PACKAGES
Open VS Code Terminal in the project folder and run:
    python -m pip install -r requirements.txt

2. CREATE DATABASE
Open MySQL Workbench and connect to your local MySQL Server.
Open database/bloodbank.sql and execute the whole script (lightning icon).
It creates the bloodbank database and required tables.

3. CONFIGURE MYSQL PASSWORD
Open config.py.
Change:
    "password": "YOUR_MYSQL_PASSWORD",
to the password of your MySQL account (often root).
If your MySQL user is not root, change the user value too.
Do not share your database password.

4. CREATE ADMIN AND STAFF ACCOUNTS
In VS Code Terminal, run:
    python seed_users.py
This creates:
    Admin: admin / admin123
    Staff: staff / staff123
If these usernames already exist, the script leaves them unchanged.

5. RUN WEBSITE
In VS Code Terminal:
    python app.py
Open this address in your browser:
    http://127.0.0.1:5000

DEMO LOGIN
Admin: admin / admin123
Staff: staff / staff123

IMPORTANT
- Keep MySQL Server running while using the website.
- This is a classroom/demo project, not a production blood bank system.
- Change demo passwords before sharing the project.
- The app uses password hashing and parameterized SQL queries.
