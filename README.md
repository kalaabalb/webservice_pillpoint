# PillPoint

**PillPoint: A RESTful Web Service for Locating Available Medicines in Ethiopian Pharmacies** is a University Web Services assignment by Abrham Chernet, Bilal Worku, Solomon Temesgen, Kalaab Alebachew, Nathan Tibebu, and Mahider Samuel.

The project uses Django, Django REST Framework, SQLite, django-cors-headers, and a plain HTML/CSS/JavaScript client. The code is kept direct and suitable for explaining in a class presentation.

## Windows setup

Open Command Prompt in the project folder (the folder containing `manage.py`):

```bat
py -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.txt
python manage.py makemigrations core
python manage.py migrate
python manage.py test core
python manage.py runserver
```

Open `client/index.html` in a browser while the server is running. The client calls `http://127.0.0.1:8000/api`.

## API endpoints

All endpoints accept and return JSON. Django REST Framework also provides a browsable API.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET, POST | `/api/pharmacies/` | List pharmacies or create one |
| GET, PUT, PATCH, DELETE | `/api/pharmacies/{id}/` | Read, replace, update, or delete a pharmacy |
| GET, POST | `/api/medicines/` | List medicines or create one |
| GET, PUT, PATCH, DELETE | `/api/medicines/{id}/` | Read, replace, update, or delete a medicine |
| GET, POST | `/api/stock/` | List stock or create a stock record |
| GET, PUT, PATCH, DELETE | `/api/stock/{id}/` | Read, replace, update, or delete a stock record |
| GET | `/api/search/?medicine=paracetamol&city=Addis%20Ababa` | Find available matching stock, cheapest first; city is optional |

The search requires a non-empty `medicine` parameter (HTTP 400 otherwise) and only returns stock with quantity above zero. Successful reads/updates return 200, creates return 201, deletes return 204, invalid data returns 400, and missing detail records return 404.

Example stock JSON input:

```json
{"pharmacy": 1, "medicine": 1, "quantity": 20, "price": "35.00"}
```

## Database design

- **Pharmacy** stores name, city, address, and phone.
- **Medicine** stores name, strength, and an optional description. The name-strength pair is unique.
- **Stock** links one pharmacy to one medicine and stores quantity, positive price, and the last update time. Each pharmacy-medicine pair is unique; deleting either parent deletes its stock rows.

The SQLite database is `db.sqlite3`, created locally by migrations and excluded from Git.
