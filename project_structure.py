"""STEP 1 of the guide: creates the empty AgriCashew project skeleton.
Run it once in an empty folder: python project_structure.py"""

from pathlib import Path

# Project Structure
PROJECT_NAME = "AgriCashew_Application"

folders = [
    "templates/farmer",
    "templates/buyer",
    "static/css",
    "static/images",
    "database",
]

files = [
    "README.md",
    ".gitignore",
    ".env",
    "requirements.txt",
    "app.py",
    "utils.py",
    "database/__init__.py",
    "database/connection.py",
    "database/tables.py",
    "database/AuthDB.py",
    "database/FarmerDB.py",
    "database/BuyerDB.py",
    "database/utilsDB.py",
    "static/css/style.css",
    "templates/base.html",
    "templates/_macros.html",
    "templates/_orchard.html",
    "templates/home.html",
    "templates/role.html",
    "templates/register.html",
    "templates/login.html",
    "templates/farmer/dashboard.html",
    "templates/buyer/dashboard.html",
]

# Create project root
root = Path(PROJECT_NAME)
root.mkdir(exist_ok=True)

# Create folders
for folder in folders:
    (root / folder).mkdir(parents=True, exist_ok=True)

# Create empty files - existing files are never overwritten
for file in files:
    path = root / file
    path.parent.mkdir(parents=True, exist_ok=True)

    if not path.exists():
        path.touch()

print(
    f"Project Structure Created Successfully: {root.resolve()}"
)