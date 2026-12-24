# Garments Production & Defect Tracker

A garments-factory management system that records buyers, styles, purchase orders, production lines, workers and their shifts, daily sewing output, defects, quality inspections and shipments. Supervisors enter output and defects, managers monitor orders and reports, QC inspectors run AQL inspections, and admins manage the system.

Built as a **Database Management Systems (DBMS) lab mini project**. The database is the project's foundation, and the backend and screens are built on it.

> **Status:** in development. The relational schema (23 tables) and the frontend UI are complete. The Django backend is next.

## Tech Stack

| Layer | Technology |
|---|---|
| Database | MySQL 8.0.16+ or MariaDB 10.2.1+ (CHECK constraints are enforced from these versions) |
| Frontend | HTML, CSS and vanilla JavaScript |
| Backend | Django (planned) |
| Tools | phpMyAdmin / MySQL Workbench, Git |

## Features

- **Order management:** purchase orders with style × colour × size breakdowns, so one order can contain several styles.
- **Production tracking:** daily sewing output per order item, line and shift, with a per-line capacity limit.
- **Defect tracking:** defects classified by type and severity, with the affected garments, location and rework action.
- **Quality control:** inline, endline and final AQL inspections, where the PASS/HOLD result is derived from the defect counts.
- **Workforce and shift roster:** workers can work many shifts, and each day's line is recorded per assignment.
- **Shipments:** partial and multi-order consignments, released only after a final inspection passes.
- **Role-based screens:** Admin, Production Manager, Line Supervisor and QC Inspector see different menus. Wages are hidden from supervisors.
- **Audit log:** important events, such as high defect counts and order status changes, are recorded.

## Database Overview

23 tables in 6 modules, normalized to 3NF. Totals (order quantity, defects, stock) are computed in views, never stored.

| Module | Tables |
|---|---|
| A. Master data | `buyers`, `styles`, `production_lines`, `shifts`, `designations`, `defect_types` |
| B. People and access | `roles`, `app_users`, `workers`, `worker_shift_assignments` |
| C. Orders and planning | `orders`, `order_items`, `line_assignments` |
| D. Production and quality | `daily_output`, `defects`, `qc_inspections` |
| E. Materials (optional) | `suppliers`, `materials`, `style_materials`, `material_transactions` |
| F. Shipping and audit | `shipments`, `shipment_items`, `audit_log` |

**Key relationships**

- Five many-to-many relationships, each resolved by a junction table that carries its own attributes: workers–shifts (`worker_shift_assignments`), orders–lines (`line_assignments`), orders–styles (`order_items`), styles–materials (`style_materials`) and orders–shipments (`shipment_items`).
- One optional one-to-one link between a login account and a worker record (`workers.user_id`).
- All other relationships are one-to-many.

The ER diagram is in [`documentation/`](documentation/) (`garments_production_tracker.png`, with the editable Workbench file `garments_tracker.mwb`).

## Project Structure

```
garments-production-defect-tracker/
├── backend/             Django backend (planned)
├── database/
│   └── schema.sql       23 tables, constraints and keys
├── documentation/       ER diagram and design files
├── frontend/            HTML, CSS and JavaScript screens
│   ├── index.html       Sign-in page
│   ├── dashboard.html   Output, DHU and order overview
│   ├── daily-output.html
│   ├── defect-log.html
│   ├── qc-inspections.html
│   ├── orders.html
│   ├── workers.html
│   ├── roster.html
│   ├── shipments.html
│   ├── buyers.html
│   ├── reports.html
│   ├── app.js           Menu, dialogs, search, order-item rows, form checks
│   └── *.css            tokens, layout, forms and charts
├── LICENSE
└── README.md
```

## Getting Started

### 1. Create the database

Requires MySQL 8.0.16+ or MariaDB 10.2.1+.

```bash
mysql -u root -p < database/schema.sql
```

Or in phpMyAdmin, open the **Import** tab and select `database/schema.sql`.

The script drops and recreates the `garments_tracker` database, so running it again resets everything.

To confirm the constraints were created, run:

```sql
SELECT COUNT(*) FROM information_schema.CHECK_CONSTRAINTS
WHERE CONSTRAINT_SCHEMA = 'garments_tracker';   -- expected: 39
```

### 2. View the frontend

The frontend is static. Open `frontend/index.html` in a browser. The sign-in page currently uses a placeholder login (`admin` / `admin`) and the screens show sample data. They will connect to the Django backend later.

## User Roles

| Role | Typical screens |
|---|---|
| Admin | Everything, including workers' wages |
| Production Manager | Orders, buyers, shipments, reports |
| Line Supervisor | Daily output and defect log (no access to wages) |
| QC Inspector | QC inspections and defect log |

## Roadmap

- [x] Relational schema (23 tables, 32 foreign keys, 39 CHECK constraints)
- [x] ER diagram
- [x] Frontend screens aligned with the schema
- [ ] Sample data (15+ rows in main tables, 120+ in the largest)
- [ ] Views (including a supervisor view without wages)
- [ ] Triggers (capacity limit, defect validation, audit log, shipment release, AQL result)
- [ ] Database roles with `GRANT` / `REVOKE`
- [ ] Indexes with `EXPLAIN` before and after
- [ ] Required SQL query set (joins, subqueries, `GROUP BY`, `HAVING`, `ORDER BY`)
- [ ] Django backend and connection to the frontend
- [ ] Report and demo

## Team

**Team Alpha**

| Name |
|---|
| Abrar Khan |
| Nayemul Hasan |
| Abdul Al Romim |

## Contributing

Work on a feature branch and open a pull request into `main`. Keep one SQL file per topic (`triggers.sql`, `views.sql`, `roles.sql`, `indexes.sql`, `queries.sql`) in `database/`, and never commit real passwords or `.env` files.

## License

Released under the [MIT License](LICENSE).
