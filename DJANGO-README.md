# NetPulse Django

An independent Django implementation of the NetPulse network-monitoring scenario. It uses Django templates, Django's built-in Admin, and a local SQLite database. It does not integrate with any other NetPulse application or database.

## Setup

Python 3.12 or newer is recommended.

In Windows PowerShell, create and activate the virtual environment:

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell prevents script activation, allow scripts for the current process with `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again.

Install dependencies and initialize the database:

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
```

On Linux or macOS, activate the environment with `source .venv/bin/activate`.

## Device model

The `devices.Device` model stores a unique device ID, name, type (Router, Switch, or Server), IP address, status (Online by default, or Offline), location, and creation timestamp.

Example Django ORM usage in the interactive shell:

```powershell
python manage.py shell
```

```python
from devices.models import Device

Device.objects.create(
    device_id="RTR-001",
    device_name="Core Router",
    device_type=Device.DeviceType.ROUTER,
    ip_address="192.168.1.1",
    location="Main Office",
)
Device.objects.filter(status=Device.Status.ONLINE)
```

## Migrations

When the model changes, create and apply migrations:

```powershell
python manage.py makemigrations
python manage.py migrate
```

Check model configuration and migration state:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations devices
```

## Django Admin

Create an administrator interactively; Django prompts for a username, email, and password:

```powershell
python manage.py createsuperuser
```

Start the development server and open `http://127.0.0.1:8085/admin/`:

```powershell
python manage.py runserver 127.0.0.1:8085
```

The Devices admin page supports Django's built-in create, read, update, and delete operations. Its list can be searched by device ID, name, or IP address and filtered by type or status.

## Dashboard and inventory

- `/` shows device, online, offline, and distinct-location totals computed from the database.
- `/devices/` lists devices and supports GET filters: `q` searches the device name, ID, IP address, or location; `device_type` and `status` filter by their available choices.
- The **Add Device** link opens the Django Admin creation form. The dashboard and inventory are read-only; manage records through Admin.

The request follows Django's MTV flow: **browser -> URL -> view -> model/ORM -> SQLite -> template -> browser**. The URL dispatcher routes the request to a view. The view queries the model using Django's ORM, SQLite supplies the data, and a template renders the response HTML.

## Seed devices

Populate the inventory with 15 predefined devices without overwriting existing records:

```powershell
python manage.py seed_devices
```

The command is safe to run again: it uses each unique device ID to create missing entries and leaves existing entries unchanged. On an empty database, it creates 5 routers, 5 switches, and 5 servers across Chennai, Bengaluru, Hyderabad, Coimbatore, and Mumbai: 11 Online and 4 Offline. It reports created, existing, and current total counts. If the database contains learner-created records, the dashboard displays actual database totals and the command preserves those records.

## ORM examples

Run `python manage.py shell` and try:

```python
from devices.models import Device

Device.objects.all()
Device.objects.count()
Device.objects.filter(status=Device.Status.ONLINE)
Device.objects.filter(device_type=Device.DeviceType.ROUTER)
Device.objects.filter(location="Chennai")
Device.objects.filter(device_name__icontains="server")
```

The ORM maps model operations to SQL: `all()` builds a `SELECT`, `count()` returns a `COUNT`, and `filter()` adds `WHERE` conditions. Django executes the SQL against SQLite and returns model objects or scalar counts.

## Verification checklist

- Run the seed command twice. On a fresh database the first run creates 15 records, and the second creates 0; existing learner records remain unchanged.
- Check `/` for the live total, Online, Offline, and location counts.
- On `/devices/`, search by name, ID, IP address, and location; try device type and status filters together and clear them.
- In `/admin/devices/device/`, search by ID, name, or IP, and filter by type and status.
- Confirm **Add Device** opens `/admin/devices/device/add/`.
- Suggested screenshots: dashboard summary cards, inventory with seed rows, filtered inventory, and Django Admin device list/add form.

## Tests

Run the model, admin, dashboard, inventory, and filtering tests:

```powershell
python manage.py test
```
