# NEXORA ERP — Three-shop training pilot (M2A.3)

A separate, local two-shop practice ERP. No FastAPI. Django 5.2, Django REST Framework, PostgreSQL, HTML/CSS/JavaScript, OR-Tools CP-SAT. It uses fictional products and opening balances. No NAVYA confidential data or existing executive dashboard database is included. All invoices are explicitly training receipts, no real payments or GST/e-invoice integration. Do not deploy this training build publicly.

## Upgrade from Milestone 2A.1 (existing project)

Use the standalone NEXORA_Three_Shop_Update.py utility against the existing M2A.1 source folder while the server is stopped. See docs/THREE_SHOP_PILOT.md for the exact upgrade, browser profiles, account setup and demo test. It preserves the existing virtual environment and secret, updates only verified source files, backs up replaced source files and refuses conflicts. Running start_windows.bat then takes a PostgreSQL backup, applies migrations and configures the three operational practice shops once. No real data, actual payment or accounting ledger.

## Upgrade from Django Milestone 1 (existing users)

1. Stop the old ERP server with **Ctrl+C** in its terminal. Do not run M1 and M2 against the same database concurrently.
2. Extract this ZIP into a **new folder**, keep the previous source folder. Open the inner `nexora-django-erp` folder in VS Code. Do not copy or delete the original database or `.venv`.
3. In PowerShell run `.\start_windows.bat` (if in the outer folder, run `cd .\nexora-django-erp` first).
4. Press Enter for PostgreSQL port 5432 if that is your original port, and enter your **existing NEXORA database role password**. Do not create another database or reset credentials if the connection fails; stop and resolve the connection instead.
5. On the first upgrade, the launcher makes and catalog-checks a PostgreSQL custom-format archive in `%USERPROFILE%\.nexora_backups\` before migrating. If it cannot find `pg_dump` or `pg_restore`, startup stops before migration. Find your installed PostgreSQL version's bin directory (for example `C:\Program Files\PostgreSQL\16\bin`), then in PowerShell set `$env:NEXORA_PG_BIN = "C:\Program Files\PostgreSQL\16\bin"` using your actual version and retry. Keep the backup private.
6. Open http://127.0.0.1:8020 and sign in using your existing ERP administrator account/password. A re-login may be necessary because the new source folder creates its own Django secret.
7. Choose **Organization master**. Follow [the module test checklist](docs/MODULE_2A_ORGANIZATION.md).

The migration attaches existing pilot branches to a practice company and creates one reference main store per existing branch. It does not move, split or recreate existing stock or sales. Existing branch codes, accounts, product IDs and receipts are retained. New branches are registration-only, not enabled for operations. The migration is intentionally not reversible by running an older migration; for actual rollback use an independently verified pre-upgrade archive in a new database and follow a supervised recovery process. Do not run old code against the upgraded database.

## Windows installation (VS Code) — fresh install only

### 1. Install PostgreSQL once
- Get the interactive Windows installer from https://www.postgresql.org/download/windows/.
- Choose a supported recent PostgreSQL version (16 or later); use the current patch release, not the old 16.2 used in this isolated test environment. Install the PostgreSQL Server and optionally pgAdmin 4. Keep default port 5432 unless it is in use. Set a unique strong password for the installer `postgres` administrator and keep it private. StackBuilder's extra packages are not required.
- Complete installation; ensure the PostgreSQL Windows service is running. You do not need to expose any port to the internet.

### 2. Extract and open the project
- Extract the ZIP and open the **inner `nexora-django-erp` folder** in VS Code; Explorer must show `manage.py`, `requirements.txt`, `start_windows.bat`, and `config`.
- Select **Terminal > New Terminal**. You can run `python --version`; the tested version is Python 3.12. If your Python cannot install the required wheels, install Python 3.12 (64-bit) or select it in VS Code.
- In PowerShell:

```powershell
.\start_windows.bat
```

If the prompt is still in the outer extracted folder, run `cd .\nexora-django-erp` first. This creates a virtual environment and downloads dependencies.

### 3. Connect the database (first start)
- Press Enter for default port 5432 (or enter your actual PostgreSQL port).
- When asked for the **NEXORA database role password**, choose a separate strong password of at least 12 characters. Password entry is hidden; this is normal. You will need the same password on every subsequent launch.
- Since the database does not exist on the first launch, enter `y` to create it. Enter your PostgreSQL installer administrator password (the `postgres` account). The script creates role `nexora_app` (not a superuser) and database `nexora_erp` owned by it, validates the connection, migrates the schema, and seeds fictional data once. It will never drop a database or reset an existing role password. If either exists unexpectedly, stop and inspect it first.
- On subsequent launches, enter the same NEXORA database role password; the administrator password is not needed. No password is written to source or disk by the launcher. Environment variables are only passed to its child Django process.
- When the local development server is running, open **http://127.0.0.1:8020** in Chrome. Create a NEW ERP administrator (e.g. `erp.admin`) and a distinct 12+ character strong login password. This is a third credential, separate from the PostgreSQL installer and database role passwords.
- Keep the terminal open; Ctrl+C stops the ERP web server. PostgreSQL retains records between runs. Run the same batch file the next time. The old ERP on port 8010 and executive app on port 8000 remain separate.

## Modules ready for evaluation
- **Three-shop pilot:** Jubilee, Neyyattinkara, Kothamangalam; 15 standard products, independent branch logins, date-filtered management and shop statements, auto-refresh, CSV and rule-based report generation. Original practice records are preserved. See docs/THREE_SHOP_PILOT.md.
- **Item & SKU master (new):** item/SKU hierarchy, reusable submasters, barcode, unit conversion metadata, expiry/old-day rules, generated reference batch and price snapshots. No operational batch inventory. See the catalog module guide.
- **Organization master (new):** company, branch, and physical-store registration, immutable codes and parent links, active/archive status, search and filters, audit trail, admin-only access. Physical stores have no individual inventory balances. New branches are reference-only until an inventory activation workflow is built. See the module guide.
- Branch overview, catalog with search and category filters, POS, exact server-side currency calculations (integer paise) and quantities (thousandths of UOM), product master, stock, goods receipt, immediate two-branch transfer, receipt history/CSV, full-receipt reversal (no cash refund), application audit, separate administrator and branch-assigned cashier accounts.
- OR-Tools CP-SAT stock planner: user supplies demand forecasts, safety stock, and a transfer capacity for a single SKU. Computes an optimal advisory allocation to reduce unmet target demand while protecting donor stock. No automated movement. Pieces use integer units; KG uses grams. No forecast accuracy or logistics cost model yet.
- NEXORA insights: deterministic authorized stock and sales summary; no model calls. A foundation for a future agent, not a finished LLM agent.

## First workflow
1. Choose Shop A and buy two Chocolate cakes and one Milk bread. Practice total ₹1,345. Verify stock 18→16 PCS and 55→54 PCS respectively. Shop B unchanged.
2. Try 0.375 KG of Tea cake at ₹520/kg (₹195). Test failure with an excessive quantity.
3. Go to Inventory and receive stock with a unique reference; transfer a few units to Shop B with another unique reference. View the ledger.
4. Open Stock planner. On the fresh seeded database, select Chocolate cake: Shop A forecast 10 + safety 2, Shop B forecast 20 + safety 2, transfer capacity 100. A has 18, B has 15. The solver recommends 6 from A to B, leaving 1 piece shortage. If you already billed cake, the output will reflect updated stock instead. This is only advice.
5. Create a cashier restricted to B01; sign out and sign in as that cashier; only that branch is visible. Use administrator account to test all branches again.

## Development structure
```
config/                Django settings, PostgreSQL configuration, URLs, ASGI/WSGI
operations/models.py   Django ORM schema + integrity constraints
operations/migrations/ Versioned database migrations
operations/services.py Transactional business logic and access checks
operations/serializers.py DRF validation
operations/views.py    DRF endpoints and session auth
operations/static/     CSS/JavaScript frontend
operations/templates/  HTML application shell
optimization/          OR-Tools CP-SAT model
intelligence/          Read-only rules / future agent development
operations/tests.py    Automated API, stock, optimizer and concurrency tests
.github/workflows/     PostgreSQL CI on private GitHub once configured
```

## Testing and code management
- Development DB is PostgreSQL by default, with no automatic SQLite fallback. `config.test_settings` is only an explicit in-memory unit-test fallback. In the VS Code terminal after the packages are installed, test without a PostgreSQL test database using `.\.venv\Scripts\python.exe manage.py test --settings=config.test_settings`. One concurrency test skips under SQLite.
- The normal PostgreSQL suite needs a separate authorized test role with CREATE DATABASE permission; do not grant this to the application login. Configure the environment variables listed in `config/settings.py`, use a disposable test server/database, and run `python manage.py test`. The CI workflow uses a disposable PostgreSQL 16 service. See `docs/TEST_RESULTS.md` for actual test coverage.
- See `docs/PRIVATE_GITHUB.md` and `docs/LEARN_AND_CUSTOMIZE.md`. No repository has been remotely created. Never commit operational data, passwords, secret keys, or backups (even to a private repo).

## Before any real branch deployment
Review the database setup, authorized master data, tax rules, product units, payment/refund reconciliation, returns, batches/expiry, transfers in transit, reconciliation, granular permissions, user lifecycle, auditing, fault handling, backups/restore tests, HTTPS, monitoring, approval flows, and load testing. The write service deliberately takes a singleton row lock to make this two-branch prototype safe across concurrent writes; it must be replaced with carefully scoped locks before 60+ branches. The built-in Django development server and first-run setup route are strictly local. Production hosting and business integration are separate workstreams.
