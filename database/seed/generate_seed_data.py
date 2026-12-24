#!/usr/bin/env python3
"""
Seed data generator for the Garments Production & Defect Tracker database
(Revision 3 schema, 23 tables).

Writes two files next to this script:
    01_lookup_data.sql   small reference tables
    02_bulk_data.sql     workers, orders, production, defects, QC, shipments, audit

Usage:   python3 generate_seed_data.py
Needs:   Python 3.8+ (standard library only)

The generator is deterministic (fixed random seed), so re-running it
produces identical files. Every row is built to satisfy the schema's CHECK
constraints AND the business rules that the triggers will enforce later
(capacity per line/date/shift, output dates inside the assignment dates,
defective pieces <= output, FINAL PASS before shipping, no negative stock...).

The dataset "today" is 2026-11-30, matching the sample screens in the frontend.
"""
import datetime as dt
import math
import os
import random
from collections import defaultdict

random.seed(2026)
HERE = os.path.dirname(os.path.abspath(__file__))
D = dt.date
TODAY = D(2026, 11, 30)
# bcrypt hash of the demo password  Password@123  (all demo accounts share it)
PASSWORD_HASH = "$2b$10$gpmY41sC/DNJNjjzX/lsbuiJ1qY.Qyz4BnMF3K9uArYyrf4pdFHQu"


# ----------------------------------------------------------------------------
# SQL helpers
# ----------------------------------------------------------------------------
class Raw(str):
    """A value written into the SQL exactly as given (used for decimals)."""


def sql_val(v):
    if v is None:
        return "NULL"
    if isinstance(v, Raw):
        return str(v)
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return f"{v:.2f}"
    if isinstance(v, dt.datetime):
        return "'" + v.strftime("%Y-%m-%d %H:%M:%S") + "'"
    if isinstance(v, dt.date):
        return "'" + v.isoformat() + "'"
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def insert(table, cols, rows, batch=40):
    out = []
    for i in range(0, len(rows), batch):
        chunk = rows[i:i + batch]
        vals = ",\n".join("  (" + ", ".join(sql_val(v) for v in r) + ")" for r in chunk)
        out.append(f"INSERT INTO {table} ({', '.join(cols)}) VALUES\n{vals};\n")
    return "\n".join(out)


def money(x):
    return Raw(f"{x:.2f}")


def d4(x):
    return Raw(f"{x:.4f}")


def daterange(a, b):
    d = a
    while d <= b:
        yield d
        d += dt.timedelta(days=1)


def workdays(a, b):
    """Working days: every day except Friday (weekly holiday)."""
    return [d for d in daterange(a, b) if d.weekday() != 4]


def r5(x):
    return int(round(x / 5.0) * 5)


# ----------------------------------------------------------------------------
# 01  LOOKUP DATA
# ----------------------------------------------------------------------------
ROLES = ["ADMIN", "PRODUCTION_MANAGER", "LINE_SUPERVISOR", "QC_INSPECTOR"]

SHIFTS = [  # id, name, start, end, break_minutes
    (1, "Morning", "06:00:00", "14:00:00", 30),
    (2, "Evening", "14:00:00", "22:00:00", 30),
    (3, "Night", "22:00:00", "06:00:00", 30),
]
SHIFT_END_HOUR = {1: 14, 2: 22, 3: 6}

DESIGNATIONS = [  # id, title, grade
    (1, "Line Chief", "A"), (2, "Production Supervisor", "A"),
    (3, "Senior Operator", "A"), (4, "Operator", "B"),
    (5, "Junior Operator", "C"), (6, "Helper", "C"),
    (7, "Cutting Master", "A"), (8, "Cutter", "B"),
    (9, "Pressman", "B"), (10, "Finishing Operator", "B"),
    (11, "Packer", "C"), (12, "QC Inspector", "A"),
    (13, "Quality Supervisor", "A"), (14, "Mechanic", "B"),
    (15, "Store Keeper", "B"),
]
DESIG_WAGE = {1: 22500, 2: 26000, 3: 15800, 4: 13400, 5: 11500, 6: 11000, 7: 24000,
              8: 16500, 9: 13000, 10: 13500, 11: 11200, 12: 18000, 13: 25000,
              14: 17500, 15: 15000}

DEFECT_TYPES = [  # id, name, severity
    (1, "Open Seam", "MAJOR"), (2, "Broken Stitch", "MAJOR"),
    (3, "Oil Stain", "MINOR"), (4, "Loose Thread", "MINOR"),
    (5, "Wrong Size Label", "CRITICAL"), (6, "Hole / Fabric Tear", "CRITICAL"),
    (7, "Color Mismatch", "MAJOR"), (8, "Skipped Stitch", "MAJOR"),
    (9, "Puckering", "MINOR"), (10, "Uneven Hem", "MINOR"),
    (11, "Needle Mark", "MAJOR"), (12, "Missing Button", "MAJOR"),
    (13, "Broken Zipper", "CRITICAL"), (14, "Shade Variation", "MINOR"),
    (15, "Wrong Measurement", "CRITICAL"),
]
DEFECT_DESC = {
    1: ["Seam failure on left sleeve", "Side seam open near hem", "Shoulder seam open"],
    2: ["Broken stitches along hem", "Stitch break at collar join"],
    3: ["Spot cleaned on line", "Machine oil mark on front panel"],
    4: ["Loose threads at cuff", "Untrimmed thread ends"],
    5: ["Mislabelled batch M as L", "Size label does not match size"],
    6: ["Small hole in front panel", "Fabric tear near pocket"],
    7: ["Panel colour differs from approved shade"],
    8: ["Skipped stitches on hem", "Skipped stitches at waistband"],
    9: ["Puckering along side seam", "Puckering at collar"],
    10: ["Hem uneven by more than 5 mm"],
    11: ["Needle holes visible on fabric"],
    12: ["Button missing at placket"],
    13: ["Zipper stuck on test", "Zipper teeth broken"],
    14: ["Shade difference between sleeve and body"],
    15: ["Chest width out of tolerance", "Length short by 2 cm"],
}
LOCATIONS = ["Collar", "Sleeve", "Hem", "Pocket", "Neckline", "Side seam", "Cuff",
             "Waistband", "Front panel", "Back panel", "Shoulder"]

BUYERS = [  # id, name, country, email, phone
    (1, "Northwind Apparel", "Germany", "orders@northwind.example", "+49 30 555 0101"),
    (2, "Fashion Hub", "Bangladesh", "buy@fashionhub.example", "+880 1711 000000"),
    (3, "Urban Threads", "USA", "sourcing@urban.example", "+1 212 555 0148"),
    (4, "Bella Moda", "Italy", "orders@bellamoda.example", "+39 02 555 0112"),
    (5, "Nordic Outfitters", "Sweden", "buying@nordic.example", "+46 8 555 0190"),
    (6, "Dhaka Fashion Ltd", "Bangladesh", "purchase@dhakafashion.example", "+880 1811 223344"),
    (7, "Maple Leaf Clothing", "Canada", "sourcing@mapleleaf.example", "+1 416 555 0177"),
    (8, "Blue Harbor Apparel", "USA", "orders@blueharbor.example", None),
    (9, "Tokyo Street Wear", "Japan", "buy@tokyostreet.example", "+81 3 5555 0123"),
    (10, "Iberia Textiles", "Spain", "compras@iberia.example", "+34 91 555 0166"),
    (11, "Atlas Garments", "United Kingdom", "orders@atlas.example", "+44 20 7946 0101"),
    (12, "Chittagong Exports", "Bangladesh", "info@ctgexports.example", None),
    (13, "Alpine Sports", "Switzerland", "orders@alpinesports.example", "+41 44 555 0145"),
    (14, "Sunrise Kidswear", "Netherlands", "buying@sunrise.example", "+31 20 555 0133"),
    (15, "Metro Basics", "France", "achats@metrobasics.example", "+33 1 5555 0188"),
]
BUYER_CURRENCY = {"Germany": "EUR", "Italy": "EUR", "Sweden": "EUR", "Spain": "EUR",
                  "Netherlands": "EUR", "France": "EUR", "United Kingdom": "GBP"}

STYLES = [  # id, code, name, garment_type, smv, base_price
    (1, "ST-101", "Polo Shirt", "Shirt", 8.50, 4.50),
    (2, "ST-204", "Denim Jacket", "Jacket", 24.00, 11.20),
    (3, "ST-309", "Fleece Hoodie", "Hoodie", 14.50, 8.75),
    (4, "ST-412", "Chino Trouser", "Trouser", 16.00, 7.40),
    (5, "ST-115", "Basic T-Shirt", "T-Shirt", 5.20, 2.80),
    (6, "ST-122", "Long Sleeve Tee", "T-Shirt", 6.40, 3.40),
    (7, "ST-230", "Cargo Shorts", "Shorts", 12.00, 5.90),
    (8, "ST-245", "Denim Jeans", "Trouser", 22.50, 10.40),
    (9, "ST-318", "Zip Hoodie", "Hoodie", 17.00, 9.60),
    (10, "ST-327", "Track Pants", "Trouser", 11.50, 5.20),
    (11, "ST-150", "Oxford Shirt", "Shirt", 14.00, 6.80),
    (12, "ST-160", "Pique Polo Shirt", "Shirt", 9.20, 4.90),
    (13, "ST-420", "Slim Chino", "Trouser", 17.50, 8.10),
    (14, "ST-510", "Puffer Vest", "Jacket", 19.00, 12.50),
    (15, "ST-520", "Rain Jacket", "Jacket", 26.00, 14.30),
]
STYLE_SMV = {s[0]: s[4] for s in STYLES}

LINE_CAP = [500, 520, 480, 450, 550, 600, 500, 520, 480, 560, 500, 540, 600, 450, 520]
LINES = []  # id, name, capacity, location, status
for i in range(15):
    LINES.append((i + 1, f"Line {i + 1}", LINE_CAP[i],
                  "Floor A" if i < 5 else ("Floor B" if i < 10 else "Floor C"),
                  "INACTIVE" if i + 1 == 15 else "ACTIVE"))
CAP = {l[0]: l[2] for l in LINES}

SUPPLIERS = [
    (1, "Meghna Textile Mills", "+880 2 5555 0101", "Bangladesh"),
    (2, "Padma Fabrics Ltd", "+880 2 5555 0102", "Bangladesh"),
    (3, "Shanghai Denim Works", "+86 21 5555 0103", "China"),
    (4, "Guangzhou Trims Co.", "+86 20 5555 0104", "China"),
    (5, "Ludhiana Knit Fabrics", "+91 161 555 0105", "India"),
    (6, "Istanbul Twill House", "+90 212 555 0106", "Turkey"),
    (7, "Karnaphuli Threads", "+880 31 555 0107", "Bangladesh"),
    (8, "YKK Zippers Dhaka", "+880 2 5555 0108", "Bangladesh"),
    (9, "Surat Label Printers", "+91 261 555 0109", "India"),
    (10, "Sialkot Packaging", "+92 52 555 0110", "Pakistan"),
    (11, "Hanoi Interlining", "+84 24 5555 0111", "Vietnam"),
    (12, "Tongi Button Factory", "+880 2 5555 0112", "Bangladesh"),
    (13, "Colombo Elastic Ltd", "+94 11 555 0113", "Sri Lanka"),
    (14, "Narayanganj Yarn Mills", "+880 2 5555 0114", "Bangladesh"),
    (15, "Dhaka Carton House", "+880 2 5555 0115", "Bangladesh"),
]

MATERIALS = [  # id, code, name, unit, reorder_level, unit_cost
    (1, "COT-JER-180", "Cotton Jersey 180gsm", "KG", 300, 5.20),
    (2, "PIQ-220", "Cotton Pique 220gsm", "KG", 250, 5.90),
    (3, "DEN-12", "Denim 12oz", "METER", 800, 3.10),
    (4, "FLE-280", "Brushed Fleece 280gsm", "KG", 300, 6.40),
    (5, "TWL-CHN", "Cotton Twill", "METER", 800, 2.70),
    (6, "THR-WHT", "Polyester Thread White", "CONE", 100, 1.10),
    (7, "THR-NVY", "Polyester Thread Navy", "CONE", 100, 1.10),
    (8, "BTN-15", "Shirt Button 15mm", "PCS", 5000, 0.02),
    (9, "ZIP-MTL", "Metal Zipper", "PCS", 2000, 0.18),
    (10, "LBL-MAIN", "Woven Main Label", "PCS", 5000, 0.03),
    (11, "LBL-CARE", "Care Label", "PCS", 5000, 0.02),
    (12, "PLY-BAG", "Poly Bag", "PCS", 5000, 0.02),
    (13, "HNG-TAG", "Hang Tag", "PCS", 3000, 0.03),
    (14, "INT-FUS", "Fusible Interlining", "METER", 300, 0.90),
    (15, "ELS-30", "Elastic Band 30mm", "METER", 500, 0.35),
]
MAT_COST = {m[0]: m[5] for m in MATERIALS}

BOM = {  # style_id -> [(material_id, qty_per_piece)]
    1: [(2, .28), (6, .015), (8, 3), (10, 1), (12, 1)],
    2: [(3, 1.8), (7, .03), (8, 6), (10, 1), (11, 1), (14, .3)],
    3: [(4, .55), (6, .02), (10, 1), (12, 1), (15, .4)],
    4: [(5, 1.4), (6, .025), (8, 2), (9, 1), (10, 1)],
    5: [(1, .22), (6, .01), (10, 1), (12, 1)],
    6: [(1, .28), (6, .012), (10, 1), (12, 1)],
    7: [(5, .9), (6, .022), (8, 4), (9, 1), (10, 1)],
    8: [(3, 1.6), (7, .03), (8, 5), (9, 1), (10, 1)],
    9: [(4, .6), (6, .02), (9, 1), (10, 1), (15, .4)],
    10: [(1, .5), (6, .02), (10, 1), (15, 1.1)],
    11: [(5, 1.3), (6, .02), (8, 8), (14, .2), (10, 1), (13, 1)],
    12: [(2, .3), (6, .015), (8, 3), (10, 1)],
    13: [(5, 1.5), (6, .025), (8, 2), (9, 1), (10, 1)],
    14: [(5, .9), (7, .03), (9, 1), (10, 1), (12, 1)],
    15: [(5, 1.9), (7, .035), (9, 1), (10, 1), (12, 1)],
}

# app_users: 1 admin, 2-3 managers, 4-11 supervisors of lines 1-8, 12-15 QC inspectors
USERS = [(1, "admin", PASSWORD_HASH, 1, None, True),
         (2, "manager1", PASSWORD_HASH, 2, None, True),
         (3, "manager2", PASSWORD_HASH, 2, None, True)]
for ln in range(1, 9):
    USERS.append((3 + ln, f"sup_line{ln}", PASSWORD_HASH, 3, ln, True))
for k in range(1, 5):
    USERS.append((11 + k, f"qc_inspector{k}", PASSWORD_HASH, 4, None, True))
QC_USERS = [12, 13, 14, 15]


def recorder_for_line(line):
    return 3 + line if line <= 8 else random.choice([2, 3])


def build_lookup_sql():
    p = ["-- =====================================================================",
         "-- 01_lookup_data.sql  -  small reference tables",
         "-- Run AFTER database/schema.sql and BEFORE 02_bulk_data.sql.",
         "-- Demo accounts: every user's password is  Password@123",
         "-- (stored as a bcrypt hash).",
         "-- Generated by generate_seed_data.py - edit the script, not this file.",
         "-- =====================================================================",
         "", "USE garments_tracker;", "", "START TRANSACTION;", ""]
    p.append("-- roles")
    p.append(insert("roles", ["role_id", "role_name"], [(i + 1, n) for i, n in enumerate(ROLES)]))
    p.append("-- shifts (the Night shift ends after midnight)")
    p.append(insert("shifts", ["shift_id", "shift_name", "start_time", "end_time", "break_minutes"], SHIFTS))
    p.append("-- designations")
    p.append(insert("designations", ["designation_id", "title", "skill_grade"], DESIGNATIONS))
    p.append("-- defect_types")
    p.append(insert("defect_types", ["defect_type_id", "defect_name", "severity"], DEFECT_TYPES))
    p.append("-- buyers")
    p.append(insert("buyers", ["buyer_id", "buyer_name", "country", "email", "phone"], BUYERS))
    p.append("-- styles")
    p.append(insert("styles", ["style_id", "style_code", "style_name", "garment_type", "smv"],
                    [(s[0], s[1], s[2], s[3], money(s[4])) for s in STYLES]))
    p.append("-- production_lines")
    p.append(insert("production_lines", ["line_id", "line_name", "capacity_per_shift", "location", "status"], LINES))
    p.append("-- suppliers")
    p.append(insert("suppliers", ["supplier_id", "supplier_name", "contact_phone", "country"], SUPPLIERS))
    p.append("-- materials")
    p.append(insert("materials", ["material_id", "material_code", "material_name", "unit", "reorder_level"],
                    [(m[0], m[1], m[2], m[3], money(m[4])) for m in MATERIALS]))
    p.append("-- app_users")
    p.append(insert("app_users", ["user_id", "username", "password_hash", "role_id", "line_id", "active"], USERS))
    p.append("COMMIT;\n")
    return "\n".join(p)


# ----------------------------------------------------------------------------
# 02  BULK DATA
# ----------------------------------------------------------------------------
# ---------- workers ----------------------------------------------------------
MALE = ["Rahim", "Karim", "Jamal", "Hasan", "Imran", "Faruk", "Shafiq", "Rafiq", "Monir", "Sohel",
        "Anwar", "Babul", "Kamal", "Nasir", "Salim", "Tarek", "Mizan", "Rubel", "Sumon", "Alamgir",
        "Habib", "Jahid", "Masud", "Noman", "Parvez", "Rony", "Shahin", "Tanvir", "Zahid", "Liton"]
FEMALE = ["Salma", "Nasrin", "Rina", "Shirin", "Fatema", "Rokeya", "Jesmin", "Morjina", "Parveen",
          "Sufia", "Taslima", "Halima", "Mousumi", "Nargis", "Rehana", "Shapla", "Laila", "Monira",
          "Shahana", "Rubina", "Sathi", "Mitu", "Sumi", "Popy", "Ruma"]
LAST = ["Uddin", "Akter", "Mia", "Begum", "Hossain", "Khatun", "Islam", "Ahmed", "Rahman", "Sarker",
        "Chowdhury", "Das", "Mondal", "Sheikh", "Biswas", "Khan", "Ali", "Talukder", "Roy", "Molla"]

FIXED_WORKERS = [  # id, name, designation, home_line, user, wage, status
    (1, "Rahim Uddin", 1, 1, 4, 22500.00, "ACTIVE"),
    (2, "Salma Akter", 3, 1, None, 15800.00, "ACTIVE"),
    (3, "Karim Mia", 4, 2, None, 13400.00, "ACTIVE"),
    (4, "Nasrin Begum", 6, 3, None, 11000.00, "INACTIVE"),
]


def build_workers():
    used = {w[1] for w in FIXED_WORKERS}
    allnames = [f"{a} {b}" for a in MALE + FEMALE for b in LAST]
    random.shuffle(allnames)
    names = iter(n for n in allnames if n not in used)
    spec = []  # (designation, home_line, user)
    spec += [(1, k - 3, k) for k in range(5, 12)]            # ids 5-11: line chiefs, lines 2-8
    spec += [(12, None, u) for u in QC_USERS]                # ids 12-15: QC inspectors
    spec += [(2, None, None), (14, 5, None), (15, None, None), (13, None, None), (7, None, None),
             (8, None, None), (8, None, None), (9, None, None), (10, None, None), (10, None, None),
             (11, None, None), (11, None, None)]             # ids 16-27
    sew = [3] * 8 + [4] * 14 + [5] * 4 + [6] * 7             # ids 28-60 (33 sewing workers)
    random.shuffle(sew)
    for i, des in enumerate(sew):
        spec.append((des, 1 + (i % 12) if i < 31 else 13, None))
    rows = list(FIXED_WORKERS)
    inactive_extra = {33, 47}
    for idx, (des, line, user) in enumerate(spec):
        wid = 5 + idx
        wage = r5(DESIG_WAGE[des] * random.uniform(0.95, 1.10))
        status = "INACTIVE" if wid in inactive_extra else "ACTIVE"
        rows.append((wid, next(names), des, line, user, float(wage), status))
    assert len(rows) == 60, len(rows)
    out = []
    for wid, name, des, line, user, wage, status in rows:
        senior = des in (1, 2, 13, 7)
        jd = D(2018, 1, 1) + dt.timedelta(days=random.randint(0, 1200 if senior else 3100))
        if wid <= 4:
            jd = [D(2019, 3, 4), D(2021, 6, 12), D(2022, 2, 20), D(2023, 8, 1)][wid - 1]
        out.append((wid, f"WRK-{wid:03d}", name, des, line, user, money(wage), jd, status))
    return out


# ---------- orders / items ---------------------------------------------------
COLORS = ["Navy", "Black", "White", "Charcoal", "Indigo", "Olive", "Maroon", "Sky Blue",
          "Grey Melange", "Khaki", "Red", "Forest Green"]
SIZES = ["XS", "S", "M", "L", "XL", "XXL", "3XL"]

# frontend item ids that must stay fixed
FIXED_ITEM_IDS = {(1, "Navy", "M"): 1, (1, "Navy", "L"): 2, (2, "Indigo", "L"): 3, (3, "Charcoal", "XL"): 4}

FIXED_ORDERS = [
    dict(id=1, code="ORD-1042", buyer=1, odate=D(2026, 10, 28), deadline=D(2026, 12, 10), cur="USD",
         price=4.50, status="IN_PROGRESS", items=[(1, "Navy", "M", 2500), (1, "Navy", "L", 2500)]),
    dict(id=2, code="ORD-1038", buyer=2, odate=D(2026, 10, 12), deadline=D(2026, 11, 28), cur="USD",
         price=11.20, status="COMPLETED",
         items=[(2, "Indigo", "S", 500), (2, "Indigo", "M", 1000), (2, "Indigo", "L", 1000), (2, "Indigo", "XL", 500)]),
    dict(id=3, code="ORD-1045", buyer=3, odate=D(2026, 11, 18), deadline=D(2026, 12, 30), cur="EUR",
         price=8.75, status="PENDING",
         items=[(3, "Charcoal", "M", 2000), (3, "Charcoal", "L", 3000), (3, "Charcoal", "XL", 3000)]),
    dict(id=4, code="ORD-1031", buyer=1, odate=D(2026, 10, 5), deadline=D(2026, 11, 15), cur="USD",
         price=7.40, status="CANCELLED",
         items=[(4, "Khaki", "S", 500), (4, "Khaki", "M", 1000), (4, "Khaki", "L", 750), (4, "Khaki", "XL", 250)]),
]
OTHER_CODES = [1002, 1005, 1007, 1009, 1011, 1013, 1015, 1017, 1019, 1020, 1022, 1024, 1026,
               1027, 1029, 1030, 1033, 1034, 1035, 1036, 1037, 1039, 1040, 1041, 1043, 1044]


def gen_items(style_ids, total):
    """Style x colour x size breakdown whose quantities add up to about `total`."""
    combos = []
    multi = len(style_ids) > 1
    for sid in style_ids:
        cols = random.sample(COLORS, random.randint(1, 2) if not multi else 1)
        sz = sorted(random.sample(SIZES[1:6], random.randint(3, 4) if not multi else random.randint(2, 3)),
                    key=SIZES.index)
        for c in cols:
            for s in sz:
                combos.append((sid, c, s))
    per = max(100, int(round(total / len(combos) / 50.0)) * 50)
    return [(sid, c, s, per) for sid, c, s in combos]


def build_orders():
    orders = [dict(o) for o in FIXED_ORDERS]
    statuses = ["COMPLETED"] * 9 + ["IN_PROGRESS"] * 8 + ["PENDING"] * 6 + ["CANCELLED"] * 3
    random.shuffle(statuses)
    for i, code in enumerate(sorted(OTHER_CODES)):
        st = statuses[i]
        n_styles = 1 if random.random() < 0.75 else 2
        sids = random.sample(range(1, 16), n_styles)
        total = {"COMPLETED": random.randint(12, 32) * 100, "IN_PROGRESS": random.randint(20, 60) * 100,
                 "PENDING": random.randint(20, 90) * 100, "CANCELLED": random.randint(15, 40) * 100}[st]
        items = gen_items(sids, total)
        buyer = random.randint(1, 15)
        country = BUYERS[buyer - 1][2]
        cur = BUYER_CURRENCY.get(country, "USD")
        price = round(sum(STYLES[s - 1][5] for s in sids) / len(sids) * random.uniform(0.92, 1.15) / 0.05) * 0.05
        orders.append(dict(id=5 + i, code=f"ORD-{code}", buyer=buyer, cur=cur, price=round(price, 2),
                           status=st, items=items, odate=None, deadline=None))
    return orders


# ---------- scheduling -------------------------------------------------------
def split_exact(total, lo, hi):
    if total <= 0:
        return []
    if total <= hi:
        return [total]
    parts, rem = [], total
    while rem > hi:
        c = r5(random.randint(lo, hi))
        parts.append(c)
        rem -= c
    if rem > 0:
        parts.append(rem)
    return parts


def main():
    # ----- workers ------------------------------------------------------
    workers = build_workers()

    # ----- orders and items ----------------------------------------------
    orders = build_orders()
    by_id = {o["id"]: o for o in orders}
    items = []  # dicts
    nxt = 5
    for o in orders:
        o["total"] = sum(i[3] for i in o["items"])
        o["item_rows"] = []
        for sid, color, size, qty in o["items"]:
            key = (o["id"], color, size)
            iid = FIXED_ITEM_IDS.get(key)
            if iid is None:
                iid = nxt
                nxt += 1
            it = dict(id=iid, order=o["id"], style=sid, color=color, size=size, qty=qty)
            items.append(it)
            o["item_rows"].append(it)
    items.sort(key=lambda x: x["id"])

    # ----- line assignments --------------------------------------------------
    occupied = defaultdict(list)
    assignments = []

    def add_assignment(order_id, line, start, end, fixed_id=None):
        a = dict(id=fixed_id, order=order_id, line=line, start=start, end=end)
        assignments.append(a)
        occupied[line].append((start, end))
        by_id[order_id].setdefault("assign", []).append(a)
        return a

    add_assignment(1, 1, D(2026, 11, 20), D(2026, 12, 10), 1)
    add_assignment(1, 2, D(2026, 11, 22), D(2026, 12, 10), 2)
    add_assignment(2, 3, D(2026, 11, 10), D(2026, 11, 28), 3)
    add_assignment(3, 4, D(2026, 12, 1), D(2026, 12, 30), 4)

    def is_free(line, s, e):
        return all(e < os_ - dt.timedelta(days=1) or s > oe + dt.timedelta(days=1) for os_, oe in occupied[line])

    def place_past(length, lo, hi, lines):
        for _ in range(4000):
            line = random.choice(lines)
            latest_start = hi - dt.timedelta(days=length - 1)
            if latest_start < lo:
                return None
            s = lo + dt.timedelta(days=random.randint(0, (latest_start - lo).days))
            e = s + dt.timedelta(days=length - 1)
            if is_free(line, s, e):
                return line, s, e
        return None

    FIXED_SPECIAL_DONE = {1, 2}
    LO_CH, HI_CH = 100, 260

    # production plan per order: chunk list (item, qty)
    for o in orders:
        if o["status"] in ("PENDING", "CANCELLED"):
            o["chunks"] = []
            continue
        o["chunks"] = []
        frac = 1.0 if o["status"] == "COMPLETED" else random.uniform(0.25, 0.85)
        for it in o["item_rows"]:
            target = it["qty"] if frac == 1.0 else int(round(it["qty"] * frac / 10.0) * 10)
            if o["id"] == 1:                         # 72% of 5000 = 3600 (frontend)
                target = 1800
            special = {(1, 1): 420, (1, 2): 440, (2, 3): 380}.get((o["id"], it["id"]), 0)
            target -= special                        # frontend rows #101, #99, #100 are added later
            o["chunks"] += [(it["id"], c) for c in split_exact(target, LO_CH, HI_CH)]
        o["produced_target"] = sum(c for _, c in o["chunks"])

    # in-progress orders first (they must cover TODAY on lines 5-12)
    lines_ip = [5, 6, 7, 8, 9, 10, 11, 12]
    random.shuffle(lines_ip)
    for o in orders:
        if o["status"] != "IN_PROGRESS" or o["id"] == 1:
            continue
        C = len(o["chunks"])
        two = random.random() < 0.5 and C >= 6
        share_a = int(math.ceil(C * (0.6 if two else 1.0)))
        back = int(math.ceil(share_a * 7 / 6 * 1.15)) + 1
        fwd = random.randint(3, 20)
        line = lines_ip.pop()
        s, e = TODAY - dt.timedelta(days=back), TODAY + dt.timedelta(days=fwd)
        assert is_free(line, s, e), (line, s, e)
        add_assignment(o["id"], line, s, e)
        if two:
            rows_b = C - share_a
            length = int(math.ceil(rows_b * 7 / 6 * 1.2)) + 2
            res = place_past(length, D(2026, 8, 20), s - dt.timedelta(days=3), list(range(1, 13)))
            if res:
                add_assignment(o["id"], *res)

    # pending: planned assignments in December for 5 of the 6 other pending orders
    pend = [o for o in orders if o["status"] == "PENDING" and o["id"] != 3]
    for o in pend[:5]:
        length = random.randint(10, 25)
        res = place_past(length, D(2026, 12, 1), D(2026, 12, 31), list(range(1, 14)))
        if res:
            add_assignment(o["id"], *res)

    # completed orders (not ORD-1038): 1-3 blocks each before 2026-11-20
    for o in orders:
        if o["status"] != "COMPLETED" or o["id"] == 2:
            continue
        C = len(o["chunks"])
        n = min(C, random.choices([1, 2, 3], [0.25, 0.45, 0.30])[0])
        per_block = [C // n + (1 if i < C % n else 0) for i in range(n)]
        for rows_i in per_block:
            length = int(math.ceil(rows_i * 7 / 6 * 1.25)) + 2
            res = place_past(length, D(2026, 8, 20), D(2026, 11, 20), list(range(1, 13)))
            assert res, "could not place block"
            add_assignment(o["id"], *res)

    # ----- assignment ids, operators, targets ------------------------------------
    for a in assignments:
        a["style"] = by_id[a["order"]]["item_rows"][0]["style"]
    fixed = [a for a in assignments if a["id"] is not None]
    rest = sorted([a for a in assignments if a["id"] is None], key=lambda x: (x["start"], x["line"]))
    nid = 5
    for a in rest:
        a["id"] = nid
        nid += 1
    assignments.sort(key=lambda x: x["id"])
    asg_rows = []
    for a in assignments:
        smv = STYLE_SMV[a["style"]]
        eff = random.choice([0.55, 0.60, 0.65, 0.70])
        want = CAP[a["line"]] / 7.5 * random.uniform(0.92, 1.05)
        ops = max(8, int(round(want * smv / (60 * eff))))
        a["ops"] = ops
        a["target"] = max(1, int(round(ops * 60 * eff / smv)))
        asg_rows.append((a["id"], a["order"], a["line"], a["start"], a["end"], ops, a["target"],
                         dt.datetime.combine(a["start"] - dt.timedelta(days=random.randint(3, 12)), dt.time(9, 30))))

    # ----- order dates -----------------------------------------------------------
    for o in orders:
        if o["odate"] is not None:
            continue
        asg = o.get("assign", [])
        if o["status"] in ("COMPLETED", "IN_PROGRESS"):
            first = min(a["start"] for a in asg)
            last = max(a["end"] for a in asg)
            o["odate"] = first - dt.timedelta(days=random.randint(10, 25))
            o["deadline"] = last + dt.timedelta(days=random.randint(4, 14))
        elif o["status"] == "PENDING":
            o["odate"] = D(2026, 11, random.randint(1, 28))
            o["deadline"] = D(2026, 12, 20) + dt.timedelta(days=random.randint(0, 40))
        else:
            o["odate"] = D(2026, 9, 1) + dt.timedelta(days=random.randint(0, 45))
            o["deadline"] = o["odate"] + dt.timedelta(days=random.randint(35, 60))

    # ----- daily output rows ------------------------------------------------------
    SPECIAL = [  # id, assignment, item, shift, date, output, inspected, created_at
        (99, 2, 2, 2, D(2026, 11, 29), 440, 420, dt.datetime(2026, 11, 29, 21, 0)),
        (100, 3, 3, 1, D(2026, 11, 26), 380, 350, dt.datetime(2026, 11, 26, 13, 20)),
        (101, 1, 1, 1, D(2026, 11, 30), 420, 400, dt.datetime(2026, 11, 30, 13, 20)),
    ]
    reserved = defaultdict(set)
    for sp in SPECIAL:
        reserved[sp[1]].add(sp[4])

    def pick_shift():
        return random.choices([1, 2, 3], [0.62, 0.28, 0.10])[0]

    def pick_slots(a, n):
        days = [d for d in workdays(a["start"], min(a["end"], TODAY)) if d not in reserved[a["id"]]]
        if n <= len(days):
            chosen = sorted(random.sample(days, n))
            return [(d, pick_shift()) for d in chosen]
        slots = [(d, pick_shift()) for d in days]
        have = set(slots)
        pool = [(d, s) for d in days for s in (1, 2, 3) if (d, s) not in have]
        extra = random.sample(pool, min(n - len(days), len(pool)))
        return sorted(slots + extra)

    gen_rows = []  # dicts
    for o in orders:
        if not o["chunks"]:
            continue
        asg = sorted(o["assign"], key=lambda x: x["start"])
        asg = [a for a in asg if a["start"] <= TODAY]
        caps = [len(workdays(a["start"], min(a["end"], TODAY))) - len(reserved[a["id"]]) for a in asg]
        buckets = [[] for _ in asg]
        for ch in o["chunks"]:
            cands = [i for i in range(len(asg)) if len(buckets[i]) < caps[i]] or \
                    [i for i in range(len(asg)) if len(buckets[i]) < 3 * caps[i]]
            assert cands, f"not enough working days for {o['code']}"
            i = random.choices(cands, [max(caps[i], 1) for i in cands])[0]
            buckets[i].append(ch)
        for a, chunks in zip(asg, buckets):
            if not chunks:
                continue
            chunks.sort(key=lambda c: c[0])
            slots = pick_slots(a, len(chunks))
            for (d, sh), (iid, qty) in zip(slots, chunks):
                insp = qty if random.random() < 0.12 else int(round(qty * random.uniform(0.86, 0.99)))
                end_h = SHIFT_END_HOUR[sh]
                base = dt.datetime.combine(d if sh != 3 else d + dt.timedelta(days=1), dt.time(end_h, 0))
                created = base - dt.timedelta(minutes=random.randint(10, 55))
                gen_rows.append(dict(asg=a["id"], line=a["line"], item=iid, shift=sh, date=d, qty=qty,
                                     insp=insp, created=created, user=recorder_for_line(a["line"])))
    gen_rows.sort(key=lambda r: (r["created"], r["asg"]))
    out_rows = []
    nid = 1
    for r in gen_rows:
        while nid in (99, 100, 101):
            nid += 1
        r["id"] = nid
        nid += 1
        out_rows.append(r)
    asg_line = {a["id"]: a["line"] for a in assignments}
    for sid, aid, iid, sh, d, q_, ins, cr in SPECIAL:
        out_rows.append(dict(id=sid, asg=aid, line=asg_line[aid], item=iid, shift=sh, date=d, qty=q_,
                             insp=ins, created=cr, user=recorder_for_line(asg_line[aid])))
    out_rows.sort(key=lambda r: r["id"])
    outputs_by_id = {r["id"]: r for r in out_rows}

    # ----- defects ----------------------------------------------------------------
    tidx = {t[0]: t for t in DEFECT_TYPES}
    gen_def = []
    for r in out_rows:
        if r["id"] in (99, 100, 101):
            continue
        if random.random() > 0.88:
            continue
        k = random.choices([1, 2, 3], [0.5, 0.35, 0.15])[0]
        for tid in random.sample(range(1, 16), k):
            qty = random.choices([random.randint(1, 4), random.randint(5, 9), random.randint(10, 15)],
                                 [0.62, 0.28, 0.10])[0]
            pieces = max(1, random.randint(int(math.ceil(qty * 0.6)), qty))
            sev = tidx[tid][2]
            act = random.choices(["REWORK", "REPAIRED", "REJECT"],
                                 {"CRITICAL": [0.3, 0.0, 0.7], "MAJOR": [0.6, 0.3, 0.1],
                                  "MINOR": [0.4, 0.55, 0.05]}[sev])[0]
            desc = random.choice(DEFECT_DESC[tid]) if random.random() < 0.75 else None
            gen_def.append(dict(out=r["id"], type=tid, qty=qty, pieces=pieces, loc=random.choice(LOCATIONS),
                                action=act, desc=desc,
                                created=r["created"] + dt.timedelta(minutes=random.randint(5, 90))))
    # keep per-output sum of defective pieces <= output quantity
    tot = defaultdict(int)
    for d_ in gen_def:
        tot[d_["out"]] += d_["pieces"]
        assert tot[d_["out"]] <= outputs_by_id[d_["out"]]["qty"]
    gen_def.sort(key=lambda x: (x["created"], x["out"]))
    defects = []
    nid = 1
    for d_ in gen_def:
        while nid in (56, 57, 58):
            nid += 1
        d_["id"] = nid
        nid += 1
        defects.append(d_)
    defects += [
        dict(id=58, out=101, type=1, qty=9, pieces=7, loc="Sleeve", action="REWORK",
             desc="Seam failure on left sleeve", created=dt.datetime(2026, 11, 30, 13, 40)),
        dict(id=57, out=100, type=3, qty=3, pieces=3, loc="Collar", action="REPAIRED",
             desc="Spot cleaned on line", created=dt.datetime(2026, 11, 26, 13, 50)),
        dict(id=56, out=99, type=5, qty=15, pieces=15, loc="Neckline", action="REJECT",
             desc="Mislabelled batch M as L", created=dt.datetime(2026, 11, 29, 21, 15)),
    ]
    defects.sort(key=lambda x: x["id"])

    # ----- QC inspections -----------------------------------------------------------
    SAMPLE = [(500, 50), (1200, 80), (3200, 125), (10**9, 200)]
    MAJ_AC = {"1.5": {50: 2, 80: 3, 125: 5, 200: 7}, "2.5": {50: 3, 80: 5, 125: 7, 200: 10},
              "4.0": {50: 5, 80: 7, 125: 10, 200: 14}}
    MIN_AC = {"1.5": {50: 3, 80: 5, 125: 7, 200: 10}, "2.5": {50: 5, 80: 7, 125: 10, 200: 14},
              "4.0": {50: 7, 80: 10, 125: 14, 200: 21}}

    def sample_for(lot):
        for lim, n in SAMPLE:
            if lot <= lim:
                return n

    def make_qc(order, line, typ, date, aql, lot, force=None):
        n = sample_for(lot)
        ma, mi = MAJ_AC[aql][n], MIN_AC[aql][n]
        if force == "PASS":
            crit, maj, mnr = 0, random.randint(0, ma), random.randint(0, mi)
        elif force == "HOLD":
            crit, maj, mnr = 0, ma + random.randint(1, 3), random.randint(0, mi)
        else:
            crit = 1 if random.random() < 0.07 else 0
            maj = random.randint(0, ma + 2)
            mnr = random.randint(0, mi + 2)
        res = "HOLD" if (crit > 0 or maj > ma or mnr > mi) else "PASS"
        return dict(order=order, line=line, insp=random.choice(QC_USERS), type=typ, date=date, aql=aql, lot=lot,
                    sample=n, crit=crit, maj=maj, mnr=mnr, maj_ac=ma, min_ac=mi, result=res)

    last_out = defaultdict(lambda: D(2026, 1, 1))
    for r in out_rows:
        oid = [a["order"] for a in assignments if a["id"] == r["asg"]][0]
        last_out[oid] = max(last_out[oid], r["date"])
    completed = [o for o in orders if o["status"] == "COMPLETED"]
    qcs = []
    final_pass = {}
    for o in completed:
        if o["id"] == 2:
            q_ = dict(order=2, line=None, insp=12, type="FINAL", date=D(2026, 11, 28), aql="2.5", lot=3000,
                      sample=125, crit=0, maj=3, mnr=5, maj_ac=7, min_ac=10, result="PASS")
            final_pass[2] = q_
            qcs.append(q_)
            continue
        d_ = last_out[o["id"]] + dt.timedelta(days=random.randint(1, 3))
        if random.random() < 0.25:  # one failed final check, then a re-check that passes
            qcs.append(make_qc(o["id"], None, "FINAL", d_, "2.5", o["total"], "HOLD"))
            d_ += dt.timedelta(days=random.randint(1, 3))
        q_ = make_qc(o["id"], None, "FINAL", d_, random.choice(["2.5", "2.5", "1.5"]), o["total"], "PASS")
        final_pass[o["id"]] = q_
        qcs.append(q_)
    # frontend inline / endline inspections
    qcs.append(dict(order=1, line=2, insp=12, type="INLINE", date=D(2026, 11, 29), aql="1.5", lot=800, sample=50,
                    crit=1, maj=4, mnr=3, maj_ac=2, min_ac=3, result="HOLD"))
    qcs.append(dict(order=1, line=1, insp=13, type="ENDLINE", date=D(2026, 11, 30), aql="2.5", lot=1200, sample=80,
                    crit=0, maj=2, mnr=4, maj_ac=5, min_ac=7, result="PASS"))
    need = 30 - len(qcs)
    prod_asg = [a for a in assignments if a["start"] <= TODAY and by_id[a["order"]]["status"] in
                ("COMPLETED", "IN_PROGRESS") and a["order"] not in (1, 2)]
    for i in range(need):
        a = random.choice(prod_asg)
        d_ = random.choice(workdays(a["start"], min(a["end"], TODAY)))
        typ = "INLINE" if i % 2 == 0 else "ENDLINE"
        qcs.append(make_qc(a["order"], a["line"], typ, d_, random.choice(["1.5", "2.5", "4.0"]),
                           random.randint(4, 15) * 100))
    # ids: frontend rows keep ids 10 (INLINE), 11 (ENDLINE), 12 (FINAL ORD-1038)
    fe = {id(final_pass[2]): 12}
    fe[id(qcs[-need - 2])] = 10
    fe[id(qcs[-need - 1])] = 11
    free_ids = iter(i for i in range(1, 31) if i not in (10, 11, 12))
    others = [q_ for q_ in qcs if id(q_) not in fe]
    others.sort(key=lambda x: x["date"])
    for q_ in qcs:
        q_["id"] = fe.get(id(q_))
    for q_ in others:
        q_["id"] = next(free_ids)
    qcs.sort(key=lambda x: x["id"])
    for q_ in qcs:
        q_["final_pass_id"] = q_["id"]
    final_pass_id = {oid: q_["id"] for oid, q_ in final_pass.items()}

    # ----- shipments ------------------------------------------------------------------
    chunks = []  # (order, qty, ready_date)
    comp_other = [o for o in completed if o["id"] != 2]
    extra3 = random.choice(comp_other)["id"]
    for o in comp_other:
        k = 3 if o["id"] == extra3 else 2
        parts = [r5(o["total"] * f) for f in ([0.5, 0.3] if k == 3 else [random.choice([0.5, 0.6, 0.7])])]
        parts.append(o["total"] - sum(parts))
        for p_ in parts:
            chunks.append((o["id"], p_, final_pass[o["id"]]["date"]))
    assert len(chunks) == 19, len(chunks)
    slots = [[] for _ in range(14)]
    random.shuffle(chunks)
    for ch in chunks:
        cands = [s for s in slots if len(s) < 2 and all(c[0] != ch[0] for c in s)]
        random.choice(cands).append(ch)
    slots = [s for s in slots if s]
    while len(slots) < 14:   # keep exactly 14 non-special shipments
        big = max(slots, key=len)
        slots.append([big.pop()])
    ship_dates = []
    for s in slots:
        ready = max(c[2] for c in s)
        ship_dates.append(min(ready + dt.timedelta(days=random.randint(1, 8)), D(2026, 11, 28)))
    order_ix = sorted(range(len(slots)), key=lambda i: ship_dates[i])
    ship_dates[order_ix[-1]] = D(2026, 11, 30)
    for s, i in zip(slots, range(len(slots))):
        if ship_dates[i] < max(c[2] for c in s):
            ship_dates[i] = max(c[2] for c in s)
    numbers = [n for n in range(1, 16) if n != 14]
    shipments, ship_items = [], []
    for rank, i in enumerate(order_ix):
        sid = numbers[rank]
        qty_total = sum(c[1] for c in slots[i])
        shipments.append((sid, f"SHP-2026-{sid:03d}", ship_dates[i], "SEA" if random.random() < 0.75 else "AIR",
                          max(1, qty_total // 25)))
        for c in slots[i]:
            ship_items.append((sid, c[0], final_pass_id[c[0]], c[1]))
    shipments.append((14, "SHP-2026-014", D(2026, 11, 29), "SEA", 120))
    ship_items.append((14, 2, 12, 3000))
    shipments.sort()
    ship_items.sort()

    # ----- BOM, materials ledger ----------------------------------------------------------
    sm_rows = [(sid, mid, d4(q_)) for sid, lst in BOM.items() for mid, q_ in lst]
    issues = []   # (material, order, qty, date)
    need_by_mat = defaultdict(float)
    first_issue = {}
    for o in orders:
        if o["status"] not in ("COMPLETED", "IN_PROGRESS"):
            continue
        d0 = min(a["start"] for a in o["assign"]) - dt.timedelta(days=2)
        per_style = defaultdict(int)
        for it in o["item_rows"]:
            per_style[it["style"]] += it["qty"]
        agg = defaultdict(float)
        for sid, qty in per_style.items():
            for mid, bq in BOM[sid]:
                agg[mid] += bq * qty
        for mid, q_ in agg.items():
            q_ = round(q_, 2)
            issues.append((mid, o["id"], q_, d0))
            need_by_mat[mid] += q_
            first_issue[mid] = min(first_issue.get(mid, d0), d0)
    txns = []
    for mid in range(1, 16):
        need_total = need_by_mat.get(mid, 500.0)
        d_first = first_issue.get(mid, D(2026, 9, 1)) - dt.timedelta(days=random.randint(3, 10))
        main = round(need_total * 1.25 + 100, 2)
        sup = random.randint(1, 15)
        txns.append((mid, sup, None, "RECEIVE", main, round(MAT_COST[mid] * random.uniform(0.95, 1.08), 2), d_first, 2))
        for _ in range(random.randint(2, 4)):
            extra = round(need_total * random.uniform(0.05, 0.2) + 20, 2)
            d_ = d_first + dt.timedelta(days=random.randint(10, 90))
            txns.append((mid, random.randint(1, 15), None, "RECEIVE", extra,
                         round(MAT_COST[mid] * random.uniform(0.95, 1.08), 2), min(d_, TODAY), 2))
    for mid, oid, q_, d_ in issues:
        txns.append((mid, None, oid, "ISSUE", q_, None, d_, 2))
    for _ in range(12):
        mid = random.randint(1, 15)
        txns.append((mid, None, None, "RETURN", round(random.uniform(5, 40), 2), None,
                     D(2026, 9, 1) + dt.timedelta(days=random.randint(30, 90)), 2))
    txns.sort(key=lambda t: (t[6], 0 if t[3] == "RECEIVE" else 1))
    # make sure stock never goes negative at any point in time
    stock = defaultdict(float)
    for t in txns:
        if t[3] == "ISSUE":
            stock[t[0]] -= t[4]
            assert stock[t[0]] >= 0, ("negative stock", t)
        else:
            stock[t[0]] += t[4]

    # ----- roster ---------------------------------------------------------------------------
    roster = []
    base_shift = {}
    for w in workers:
        base_shift[w[0]] = random.choices([1, 2, 3], [0.55, 0.30, 0.15])[0]
    base_shift.update({1: 1, 2: 1, 3: 2, 4: 2})
    rotates = {w[0] for w in workers if random.random() < 0.25}
    days = [d for d in daterange(D(2026, 11, 24), D(2026, 11, 30)) if d.weekday() != 4]
    FORCED = {(1, D(2026, 11, 30)): ("PRESENT", 1.5), (2, D(2026, 11, 30)): ("PRESENT", 0.0),
              (3, D(2026, 11, 30)): ("LEAVE", 0.0), (4, D(2026, 11, 29)): ("ABSENT", 0.0)}
    for w in workers:
        wid, home, status = w[0], w[4], w[8]
        if status == "INACTIVE" and wid != 4:
            continue
        for d in days:
            if wid == 4 and d > D(2026, 11, 29):
                continue
            sh = base_shift[wid]
            if wid in rotates and d >= D(2026, 11, 28) and wid > 4:
                sh = sh % 3 + 1
            line = home if (home and random.random() < 0.85) else random.randint(1, 12)
            att = random.choices(["PRESENT", "ABSENT", "LEAVE"], [0.90, 0.06, 0.04])[0]
            ot = round(random.choice([0, 0, 0, 0, 1, 1.5, 2, 3]), 2) if att == "PRESENT" else 0.0
            if (wid, d) in FORCED:
                att, ot = FORCED[(wid, d)]
            roster.append((wid, sh, line, d, att, ot))
    roster_rows = [(i + 1, *r, dt.datetime.combine(r[3], dt.time(5, 30)) - dt.timedelta(days=1))
                   for i, r in enumerate(roster)]

    # ----- audit log ----------------------------------------------------------------------------
    audit = []
    type_name = {t[0]: t[1] for t in DEFECT_TYPES}
    for d_ in defects:
        if d_["qty"] >= 5:
            audit.append((outputs_by_id[d_["out"]]["user"], "HIGH_DEFECT", "defects", d_["id"],
                          f"High defect quantity: {d_['qty']} | Type: {type_name[d_['type']]}", d_["created"]))
    for o in orders:
        asg = o.get("assign", [])
        if o["status"] == "PENDING":
            continue
        if o["status"] == "CANCELLED":
            audit.append((2, "ORDER_STATUS", "orders", o["id"], "Status changed: PENDING -> CANCELLED",
                          dt.datetime.combine(o["odate"] + dt.timedelta(days=random.randint(3, 12)), dt.time(11, 0))))
            continue
        start = min(a["start"] for a in asg)
        audit.append((2, "ORDER_STATUS", "orders", o["id"], "Status changed: PENDING -> IN_PROGRESS",
                      dt.datetime.combine(start, dt.time(8, 15))))
        if o["status"] == "COMPLETED":
            audit.append((2, "ORDER_STATUS", "orders", o["id"], "Status changed: IN_PROGRESS -> COMPLETED",
                          dt.datetime.combine(final_pass[o["id"]]["date"], dt.time(17, 0))))
    audit.sort(key=lambda x: x[5])
    audit_rows = [(i + 1, *a) for i, a in enumerate(audit)]

    # ----- write 02_bulk_data.sql --------------------------------------------------------------------
    p = ["-- =====================================================================",
         "-- 02_bulk_data.sql  -  workers, orders, production, quality, shipping",
         "-- Run AFTER schema.sql and 01_lookup_data.sql.",
         "--",
         "-- Load the triggers AFTER this file. audit_log is seeded here with the same",
         "-- rows the triggers will write for this data (HIGH_DEFECT for defect_qty >= 5,",
         "-- ORDER_STATUS for status changes), so loading triggers first would duplicate them.",
         "-- Generated by generate_seed_data.py - edit the script, not this file.",
         "-- =====================================================================",
         "", "USE garments_tracker;", "", "START TRANSACTION;", ""]
    p.append("-- workers")
    p.append(insert("workers", ["worker_id", "worker_code", "worker_name", "designation_id", "home_line_id",
                                "user_id", "wage", "joining_date", "status"], workers))
    p.append("-- orders")
    p.append(insert("orders", ["order_id", "order_code", "buyer_id", "order_date", "deadline", "currency",
                               "unit_price", "status"],
                    [(o["id"], o["code"], o["buyer"], o["odate"], o["deadline"], o["cur"], money(o["price"]),
                      o["status"]) for o in orders]))
    p.append("-- order_items")
    p.append(insert("order_items", ["item_id", "order_id", "style_id", "color", "size", "quantity"],
                    [(i["id"], i["order"], i["style"], i["color"], i["size"], i["qty"]) for i in items]))
    p.append("-- line_assignments")
    p.append(insert("line_assignments", ["assignment_id", "order_id", "line_id", "start_date", "end_date",
                                         "operators", "target_per_hour", "created_at"], asg_rows))
    p.append("-- style_materials (bill of materials)")
    p.append(insert("style_materials", ["style_id", "material_id", "qty_per_piece"], sm_rows))
    p.append("-- worker_shift_assignments (roster, 2026-11-24 to 2026-11-30)")
    p.append(insert("worker_shift_assignments", ["assignment_id", "worker_id", "shift_id", "line_id", "work_date",
                                                 "attendance_status", "overtime_hours", "created_at"],
                    [(r[0], r[1], r[2], r[3], r[4], r[5], Raw(f"{r[6]:.2f}"), r[7]) for r in roster_rows], 60))
    p.append("-- daily_output")
    p.append(insert("daily_output", ["output_id", "assignment_id", "order_item_id", "shift_id", "production_date",
                                     "output_qty", "inspected_qty", "recorded_by", "created_at"],
                    [(r["id"], r["asg"], r["item"], r["shift"], r["date"], r["qty"], r["insp"], r["user"],
                      r["created"]) for r in out_rows], 60))
    p.append("-- defects")
    p.append(insert("defects", ["defect_id", "output_id", "defect_type_id", "defect_qty", "defective_pieces",
                                "location", "action", "description", "created_at"],
                    [(d_["id"], d_["out"], d_["type"], d_["qty"], d_["pieces"], d_["loc"], d_["action"],
                      d_["desc"], d_["created"]) for d_ in defects], 60))
    p.append("-- qc_inspections (result follows the AQL accept limits)")
    p.append(insert("qc_inspections", ["inspection_id", "order_id", "line_id", "inspector_id", "inspection_type",
                                       "inspection_date", "aql_level", "lot_size", "sample_size", "critical_found",
                                       "major_found", "minor_found", "major_accept", "minor_accept", "result"],
                    [(q_["id"], q_["order"], q_["line"], q_["insp"], q_["type"], q_["date"], q_["aql"], q_["lot"],
                      q_["sample"], q_["crit"], q_["maj"], q_["mnr"], q_["maj_ac"], q_["min_ac"], q_["result"])
                     for q_ in qcs]))
    p.append("-- material_transactions")
    p.append(insert("material_transactions", ["txn_id", "material_id", "supplier_id", "order_id", "txn_type",
                                              "quantity", "unit_cost", "txn_date", "recorded_by"],
                    [(i + 1, t[0], t[1], t[2], t[3], money(t[4]), money(t[5]) if t[5] is not None else None,
                      t[6], t[7]) for i, t in enumerate(txns)], 60))
    p.append("-- shipments")
    p.append(insert("shipments", ["shipment_id", "shipment_code", "ship_date", "mode", "carton_count"], shipments))
    p.append("-- shipment_items")
    p.append(insert("shipment_items", ["shipment_id", "order_id", "inspection_id", "shipped_qty"], ship_items))
    p.append("-- audit_log")
    p.append(insert("audit_log", ["log_id", "user_id", "action_type", "table_name", "record_id", "details",
                                  "created_at"], audit_rows, 60))
    p.append("COMMIT;\n")
    with open(os.path.join(HERE, "01_lookup_data.sql"), "w", encoding="utf-8") as f:
        f.write(build_lookup_sql())
    with open(os.path.join(HERE, "02_bulk_data.sql"), "w", encoding="utf-8") as f:
        f.write("\n".join(p))

    print("workers", len(workers), "| orders", len(orders), "| items", len(items),
          "| assignments", len(assignments), "| roster", len(roster_rows))
    print("daily_output", len(out_rows), "| defects", len(defects), "| qc", len(qcs),
          "| txns", len(txns), "| shipments", len(shipments), "| ship_items", len(ship_items),
          "| audit", len(audit_rows))


if __name__ == "__main__":
    main()
