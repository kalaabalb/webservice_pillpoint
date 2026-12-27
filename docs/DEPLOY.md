# Deploy PillPoint on PythonAnywhere Free

This guide puts the plain HTML client and Django API on one PythonAnywhere site. It uses the free account's `pillpointhealth.pythonanywhere.com` address, SQLite, and a private server-side environment file for secrets. The browser uses same-origin `/api/v1`, so the hosted page does not need cross-origin access. Local development keeps using ports 5500 and 8000.

PythonAnywhere's current free plan lists one web app, one web worker, two consoles, 512 MiB of disk, and a one-month expiry for unused apps. It has restricted outbound internet. The client still loads Leaflet and map tiles from external services, so maps can be unavailable on the free plan. OpenStreetMap tiles are not required for medicine search or reservations. [Free account limits](https://help.pythonanywhere.com/pages/FreeAccountsFeatures/)

## 1. Create the account and web app

1. Sign in to PythonAnywhere as `pillpointhealth`.
2. Open **Web** and choose **Add a new web app**.
3. Confirm `pillpointhealth.pythonanywhere.com`.
4. Choose **Manual configuration**, then the newest Python version offered by PythonAnywhere that is also supported by your `requirements.txt` (Python 3.11 or newer).
5. Finish creating the web app. Keep the Web tab open; you will return to it to set paths and reload.

PythonAnywhere's documented existing-Django-project flow uses a manual web app, virtual environment, WSGI file, and static-file mappings. [Deploy an existing Django project](https://help.pythonanywhere.com/pages/DeployExistingDjangoProject/)

## 2. Get the project and install packages

The repository's current default branch is `feature/pillpoint-product-experience` (there is not currently a `main` branch). Clone that default branch so the deployment includes the current UI and application updates.

Open a **Bash console** from the PythonAnywhere dashboard and run:

```bash
cd ~
git clone --branch feature/pillpoint-product-experience https://github.com/kalaabalb/webservice_pillpoint.git pillpoint
cd ~/pillpoint
python3.11 -m venv ~/.virtualenvs/pillpoint
source ~/.virtualenvs/pillpoint/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PythonAnywhere offered a different compatible Python version in step 1, use that exact `python3.X` command when creating the virtual environment. In **Web → Virtualenv**, enter:

```text
/home/pillpointhealth/.virtualenvs/pillpoint
```

## 3. Create private environment values

The repository contains no deployment secret or demo password. Create a file outside the project, readable only by your account:

```bash
umask 077
nano ~/.pillpoint-env
```

Add these lines. Replace each placeholder with a different long value. Keep the values private and do not paste them into GitHub, Postman shared workspaces, screenshots, or this repository.

```text
DJANGO_SECRET_KEY=replace-with-a-long-random-secret
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=pillpointhealth.pythonanywhere.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://pillpointhealth.pythonanywhere.com
CORS_ALLOWED_ORIGINS=https://pillpointhealth.pythonanywhere.com
PILLPOINT_ADMIN_PASSWORD=choose-a-private-admin-password
PILLPOINT_BLUE_NILE_PASSWORD=choose-a-private-pharmacy-password
PILLPOINT_LAKEVIEW_PASSWORD=choose-a-private-pharmacy-password
PILLPOINT_TANA_PASSWORD=choose-a-private-pharmacy-password
```

Save and exit nano with **Ctrl+O**, **Enter**, **Ctrl+X**. Check the permissions:

```bash
chmod 600 ~/.pillpoint-env
```

`DJANGO_ALLOWED_HOSTS` contains only the hosted domain. The database/API and client share that domain. CORS does not protect a site from visitors; it only controls browser cross-origin requests. The demo pharmacy passwords are still required to sign in, and the admin password is required for `/admin/`.

## 4. Configure WSGI to read those values

In **Web**, click the WSGI configuration file link. Replace its contents with the following. This loads the private file before Django settings are imported:

```python
import os
from pathlib import Path
import sys

project_home = "/home/pillpointhealth/pillpoint"
if project_home not in sys.path:
    sys.path.insert(0, project_home)

env_file = Path.home() / ".pillpoint-env"
for line in env_file.read_text().splitlines():
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        key, value = line.split("=", 1)
        os.environ[key.strip()] = value.strip()

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "pillpoint.settings")

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

Do not add quotes around values in the environment file. Use letters, digits, and safe punctuation in passwords; this small loader does not parse shell quoting or `export` prefixes.

## 5. Migrate, seed, and check

In the Bash console:

```bash
cd ~/pillpoint
source ~/.virtualenvs/pillpoint/bin/activate
python manage.py check --deploy
python manage.py migrate
python manage.py seed_demo
python manage.py collectstatic --noinput
```

`seed_demo` reads the four password environment variables from the private file only when called by Django through WSGI. For a one-off console, load the same file first, then run the seed command:

```bash
set -a
source ~/.pillpoint-env
set +a
python manage.py seed_demo
```

The seed command is repeatable and resets demo stock to its sample quantities. It does not print passwords. Do not run it again after the team has entered real demonstration changes unless you want to restore the sample state.

`check --deploy` may report security recommendations for the hosting platform. Review each warning; do not switch `DJANGO_DEBUG` on to hide a warning.

## 6. Map the client and Django static files

In the **Web** tab's **Static files** section, add these two mappings:

| URL | Directory |
| --- | --- |
| `/client/` | `/home/pillpointhealth/pillpoint/client` |
| `/static/` | `/home/pillpointhealth/pillpoint/staticfiles` |

The site root redirects to `/client/`, where `index.html` is served. Client JavaScript calls `/api/v1` on the same host. Django admin CSS and other collected Django assets use `/static/`. PythonAnywhere documents the `collectstatic` plus static URL/path mapping method. [Django static files on PythonAnywhere](https://help.pythonanywhere.com/pages/DjangoStaticFiles/)

In the **Code** section set both **Source code** and **Working directory** to:

```text
/home/pillpointhealth/pillpoint
```

Confirm the virtualenv path from step 2. Click **Reload** at the top of the Web tab.

## 7. Check the hosted demo

Open these URLs:

- `https://pillpointhealth.pythonanywhere.com/` — public search
- `https://pillpointhealth.pythonanywhere.com/login.html` — pharmacy login
- `https://pillpointhealth.pythonanywhere.com/admin/` — Django admin
- `https://pillpointhealth.pythonanywhere.com/api/v1/docs/` — API docs

Search `paracetamol` and confirm that JSON requests go to the same `pillpointhealth.pythonanywhere.com` host. Sign into the pharmacy portal with `demo_blue_nile` and the password you privately set in `PILLPOINT_BLUE_NILE_PASSWORD`. The admin user is `demo_admin`. Do not put passwords in the URL or share them in screenshots.

If you see an error, open the Web tab's **Error log** and **Server log**. After changing Python code, reload the web app. After changing packages, activate the same virtualenv and rerun `pip install -r requirements.txt`. After changing a private environment value, reload the web app.

## Local development remains separate

On a local machine, keep following the Windows or Linux README instructions. They set `DJANGO_DEBUG=true`, run Django on port 8000, and serve `client/` on port 5500. `client/assets/config.js` selects `http://127.0.0.1:8000/api/v1` only when the client is served on port 5500. On PythonAnywhere it selects same-origin `/api/v1`.

## Limits and privacy

This setup is a private team demonstration by keeping account passwords out of the repository and requiring pharmacy/admin sign-in for their respective management screens. Public medicine search and public reservation creation remain public parts of PillPoint. Anyone who knows the site URL can visit those public pages. Do not enter real patient details or real pharmacy inventory. Free accounts have low CPU, disk, and bandwidth limits and may expire after inactivity; this is not production hosting. The actual deployment was not run as part of this repository change.
