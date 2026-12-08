-- =====================================================================
-- Garments Production & Defect Tracker
-- Relational schema (tables only) - Revision 3
-- Works on MySQL 8.0.16+ or MariaDB 10.2.1+ (older versions ignore CHECK)
-- Views, triggers, roles and extra indexes are added in separate scripts.
-- =====================================================================

DROP DATABASE IF EXISTS garments_tracker;
CREATE DATABASE garments_tracker
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;
USE garments_tracker;

-- =====================================================================
-- MODULE A - MASTER DATA
-- =====================================================================

CREATE TABLE buyers (
    buyer_id    INT AUTO_INCREMENT PRIMARY KEY,
    buyer_name  VARCHAR(100) NOT NULL UNIQUE,
    country     VARCHAR(60)  NOT NULL,
    email       VARCHAR(120) UNIQUE,
    phone       VARCHAR(20),
    created_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE styles (
    style_id      INT AUTO_INCREMENT PRIMARY KEY,
    style_code    VARCHAR(40)  NOT NULL UNIQUE,
    style_name    VARCHAR(100) NOT NULL,
    garment_type  VARCHAR(40)  NOT NULL,           -- Shirt, Trouser, Jacket ...
    smv           DECIMAL(6,2) NOT NULL,           -- standard minutes per piece
    CONSTRAINT ck_styles_smv CHECK (smv > 0)
) ENGINE=InnoDB;

CREATE TABLE production_lines (
    line_id             INT AUTO_INCREMENT PRIMARY KEY,
    line_name           VARCHAR(50)  NOT NULL UNIQUE,
    capacity_per_shift  INT          NOT NULL,
    location            VARCHAR(100),
    status              VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE',
    CONSTRAINT ck_lines_capacity CHECK (capacity_per_shift > 0),
    CONSTRAINT ck_lines_status   CHECK (status IN ('ACTIVE','INACTIVE'))
) ENGINE=InnoDB;

CREATE TABLE shifts (
    shift_id       INT AUTO_INCREMENT PRIMARY KEY,
    shift_name     VARCHAR(30) NOT NULL UNIQUE,
    start_time     TIME        NOT NULL,
    end_time       TIME        NOT NULL,             -- may be earlier than start_time (night shift)
    break_minutes  INT         NOT NULL DEFAULT 0,
    CONSTRAINT ck_shifts_break CHECK (break_minutes >= 0)
) ENGINE=InnoDB;

CREATE TABLE designations (
    designation_id  INT AUTO_INCREMENT PRIMARY KEY,
    title           VARCHAR(50) NOT NULL UNIQUE,     -- Operator, Helper, Line Chief ...
    skill_grade     CHAR(1)     NOT NULL,
    CONSTRAINT ck_designations_grade CHECK (skill_grade IN ('A','B','C'))
) ENGINE=InnoDB;

CREATE TABLE defect_types (
    defect_type_id  INT AUTO_INCREMENT PRIMARY KEY,
    defect_name     VARCHAR(80) NOT NULL UNIQUE,     -- Open Seam, Broken Stitch ...
    severity        VARCHAR(10) NOT NULL,
    CONSTRAINT ck_defect_types_severity CHECK (severity IN ('MINOR','MAJOR','CRITICAL'))
) ENGINE=InnoDB;

-- =====================================================================
-- MODULE B - PEOPLE AND ACCESS
-- =====================================================================

CREATE TABLE roles (
    role_id    INT AUTO_INCREMENT PRIMARY KEY,
    role_name  VARCHAR(30) NOT NULL UNIQUE           -- ADMIN, PRODUCTION_MANAGER, LINE_SUPERVISOR, QC_INSPECTOR
) ENGINE=InnoDB;

CREATE TABLE app_users (
    user_id        INT AUTO_INCREMENT PRIMARY KEY,
    username       VARCHAR(50)  NOT NULL UNIQUE,
    password_hash  VARCHAR(255) NOT NULL,            -- BCrypt hash, never plain text
    role_id        INT          NOT NULL,
    line_id        INT          NULL,                -- authorization scope for supervisors
    active         BOOLEAN      NOT NULL DEFAULT TRUE,
    CONSTRAINT fk_users_role FOREIGN KEY (role_id) REFERENCES roles(role_id),
    CONSTRAINT fk_users_line FOREIGN KEY (line_id) REFERENCES production_lines(line_id)
) ENGINE=InnoDB;

CREATE TABLE workers (
    worker_id       INT AUTO_INCREMENT PRIMARY KEY,
    worker_code     VARCHAR(20)   NOT NULL UNIQUE,
    worker_name     VARCHAR(100)  NOT NULL,
    designation_id  INT           NOT NULL,
    home_line_id    INT           NULL,              -- usual line; the line worked per day is in worker_shift_assignments
    user_id         INT           NULL UNIQUE,       -- optional 1:1 link to a login account
    wage            DECIMAL(10,2) NOT NULL,          -- sensitive column
    joining_date    DATE          NOT NULL,
    status          VARCHAR(20)   NOT NULL DEFAULT 'ACTIVE',
    CONSTRAINT fk_workers_designation FOREIGN KEY (designation_id) REFERENCES designations(designation_id),
    CONSTRAINT fk_workers_line        FOREIGN KEY (home_line_id)   REFERENCES production_lines(line_id),
    CONSTRAINT fk_workers_user        FOREIGN KEY (user_id)        REFERENCES app_users(user_id),
    CONSTRAINT ck_workers_wage   CHECK (wage >= 0),
    CONSTRAINT ck_workers_status CHECK (status IN ('ACTIVE','INACTIVE'))
) ENGINE=InnoDB;

-- Junction table: workers <-> shifts (many-to-many), one row per worker, shift and date
CREATE TABLE worker_shift_assignments (
    assignment_id      INT AUTO_INCREMENT PRIMARY KEY,
    worker_id          INT          NOT NULL,
    shift_id           INT          NOT NULL,
    line_id            INT          NOT NULL,        -- line actually worked that day
    work_date          DATE         NOT NULL,
    attendance_status  VARCHAR(10)  NOT NULL DEFAULT 'PRESENT',
    overtime_hours     DECIMAL(4,2) NOT NULL DEFAULT 0,
    created_at         TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_wsa_worker FOREIGN KEY (worker_id) REFERENCES workers(worker_id),
    CONSTRAINT fk_wsa_shift  FOREIGN KEY (shift_id)  REFERENCES shifts(shift_id),
    CONSTRAINT fk_wsa_line   FOREIGN KEY (line_id)   REFERENCES production_lines(line_id),
    CONSTRAINT uq_wsa_worker_date_shift UNIQUE (worker_id, work_date, shift_id),
    CONSTRAINT ck_wsa_attendance CHECK (attendance_status IN ('PRESENT','ABSENT','LEAVE')),
    CONSTRAINT ck_wsa_overtime   CHECK (overtime_hours >= 0)
) ENGINE=InnoDB;

-- =====================================================================
-- MODULE C - ORDERS AND PLANNING
-- =====================================================================

CREATE TABLE orders (
    order_id    INT AUTO_INCREMENT PRIMARY KEY,
    order_code  VARCHAR(40)   NOT NULL UNIQUE,
    buyer_id    INT           NOT NULL,
    order_date  DATE          NOT NULL,
    deadline    DATE          NOT NULL,
    currency    CHAR(3)       NOT NULL DEFAULT 'USD',
    unit_price  DECIMAL(10,2) NOT NULL,
    status      VARCHAR(30)   NOT NULL DEFAULT 'PENDING',
    CONSTRAINT fk_orders_buyer FOREIGN KEY (buyer_id) REFERENCES buyers(buyer_id),
    CONSTRAINT ck_orders_dates  CHECK (deadline >= order_date),
    CONSTRAINT ck_orders_price  CHECK (unit_price >= 0),
    CONSTRAINT ck_orders_status CHECK (status IN ('PENDING','IN_PROGRESS','COMPLETED','CANCELLED'))
) ENGINE=InnoDB;

-- Junction table: orders <-> styles (many-to-many), carries colour, size and quantity
CREATE TABLE order_items (
    item_id   INT AUTO_INCREMENT PRIMARY KEY,
    order_id  INT         NOT NULL,
    style_id  INT         NOT NULL,
    color     VARCHAR(30) NOT NULL,
    size      VARCHAR(5)  NOT NULL,
    quantity  INT         NOT NULL,
    CONSTRAINT fk_items_order FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
    CONSTRAINT fk_items_style FOREIGN KEY (style_id) REFERENCES styles(style_id),
    CONSTRAINT uq_items_order_style_color_size UNIQUE (order_id, style_id, color, size),
    CONSTRAINT ck_items_size     CHECK (size IN ('XS','S','M','L','XL','XXL','3XL')),
    CONSTRAINT ck_items_quantity CHECK (quantity > 0)
) ENGINE=InnoDB;

-- Junction table: orders <-> production_lines (many-to-many), carries dates and targets
CREATE TABLE line_assignments (
    assignment_id    INT AUTO_INCREMENT PRIMARY KEY,
    order_id         INT       NOT NULL,
    line_id          INT       NOT NULL,
    start_date       DATE      NOT NULL,
    end_date         DATE      NOT NULL,
    operators        INT       NOT NULL,
    target_per_hour  INT       NOT NULL,
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_la_order FOREIGN KEY (order_id) REFERENCES orders(order_id),
    CONSTRAINT fk_la_line  FOREIGN KEY (line_id)  REFERENCES production_lines(line_id),
    CONSTRAINT uq_la_order_line_start UNIQUE (order_id, line_id, start_date),
    CONSTRAINT ck_la_dates     CHECK (end_date >= start_date),
    CONSTRAINT ck_la_operators CHECK (operators > 0),
    CONSTRAINT ck_la_target    CHECK (target_per_hour > 0)
) ENGINE=InnoDB;

-- =====================================================================
-- MODULE E - MATERIALS (optional; placed here because later tables
-- such as material_transactions reference orders and styles)
-- =====================================================================

CREATE TABLE suppliers (
    supplier_id    INT AUTO_INCREMENT PRIMARY KEY,
    supplier_name  VARCHAR(100) NOT NULL UNIQUE,
    contact_phone  VARCHAR(20),
    country        VARCHAR(60)  NOT NULL
) ENGINE=InnoDB;

CREATE TABLE materials (
    material_id    INT AUTO_INCREMENT PRIMARY KEY,
    material_code  VARCHAR(30)   NOT NULL UNIQUE,
    material_name  VARCHAR(100)  NOT NULL,
    unit           VARCHAR(10)   NOT NULL,
    reorder_level  DECIMAL(10,2) NOT NULL DEFAULT 0,
    CONSTRAINT ck_materials_unit    CHECK (unit IN ('METER','KG','PCS','CONE')),
    CONSTRAINT ck_materials_reorder CHECK (reorder_level >= 0)
) ENGINE=InnoDB;

-- Junction table: styles <-> materials (bill of materials)
CREATE TABLE style_materials (
    style_id       INT          NOT NULL,
    material_id    INT          NOT NULL,
    qty_per_piece  DECIMAL(8,4) NOT NULL,
    PRIMARY KEY (style_id, material_id),
    CONSTRAINT fk_sm_style    FOREIGN KEY (style_id)    REFERENCES styles(style_id),
    CONSTRAINT fk_sm_material FOREIGN KEY (material_id) REFERENCES materials(material_id),
    CONSTRAINT ck_sm_qty CHECK (qty_per_piece > 0)
) ENGINE=InnoDB;

CREATE TABLE material_transactions (
    txn_id       INT AUTO_INCREMENT PRIMARY KEY,
    material_id  INT           NOT NULL,
    supplier_id  INT           NULL,                 -- only for RECEIVE
    order_id     INT           NULL,                 -- only for ISSUE
    txn_type     VARCHAR(10)   NOT NULL,
    quantity     DECIMAL(10,2) NOT NULL,
    unit_cost    DECIMAL(10,2) NULL,
    txn_date     DATE          NOT NULL,
    recorded_by  INT           NOT NULL,
    CONSTRAINT fk_mt_material FOREIGN KEY (material_id) REFERENCES materials(material_id),
    CONSTRAINT fk_mt_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id),
    CONSTRAINT fk_mt_order    FOREIGN KEY (order_id)    REFERENCES orders(order_id),
    CONSTRAINT fk_mt_user     FOREIGN KEY (recorded_by) REFERENCES app_users(user_id),
    CONSTRAINT ck_mt_type     CHECK (txn_type IN ('RECEIVE','ISSUE','RETURN')),
    CONSTRAINT ck_mt_quantity CHECK (quantity > 0),
    CONSTRAINT ck_mt_cost     CHECK (unit_cost IS NULL OR unit_cost >= 0)
) ENGINE=InnoDB;

-- =====================================================================
-- MODULE D - PRODUCTION AND QUALITY
-- =====================================================================

CREATE TABLE daily_output (
    output_id      INT AUTO_INCREMENT PRIMARY KEY,
    assignment_id  INT       NOT NULL,               -- gives the line and the order
    order_item_id  INT       NOT NULL,               -- gives style, colour and size
    shift_id       INT       NOT NULL,
    production_date DATE     NOT NULL,
    output_qty     INT       NOT NULL,
    inspected_qty  INT       NOT NULL DEFAULT 0,     -- DHU denominator
    recorded_by    INT       NOT NULL,
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_output_assignment FOREIGN KEY (assignment_id) REFERENCES line_assignments(assignment_id),
    CONSTRAINT fk_output_item       FOREIGN KEY (order_item_id) REFERENCES order_items(item_id),
    CONSTRAINT fk_output_shift      FOREIGN KEY (shift_id)      REFERENCES shifts(shift_id),
    CONSTRAINT fk_output_user       FOREIGN KEY (recorded_by)   REFERENCES app_users(user_id),
    CONSTRAINT uq_output_entry UNIQUE (assignment_id, order_item_id, shift_id, production_date),
    CONSTRAINT ck_output_qty       CHECK (output_qty > 0),
    CONSTRAINT ck_output_inspected CHECK (inspected_qty >= 0 AND inspected_qty <= output_qty)
) ENGINE=InnoDB;

CREATE TABLE defects (
    defect_id         INT AUTO_INCREMENT PRIMARY KEY,
    output_id         INT          NOT NULL,
    defect_type_id    INT          NOT NULL,
    defect_qty        INT          NOT NULL,         -- defects found
    defective_pieces  INT          NOT NULL,         -- distinct garments affected
    location          VARCHAR(40),                   -- collar, sleeve, hem ...
    action            VARCHAR(10)  NOT NULL DEFAULT 'REWORK',
    description       VARCHAR(255),
    created_at        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_defects_output FOREIGN KEY (output_id)      REFERENCES daily_output(output_id),
    CONSTRAINT fk_defects_type   FOREIGN KEY (defect_type_id) REFERENCES defect_types(defect_type_id),
    CONSTRAINT ck_defects_qty    CHECK (defect_qty > 0),
    CONSTRAINT ck_defects_pieces CHECK (defective_pieces >= 1 AND defective_pieces <= defect_qty),
    CONSTRAINT ck_defects_action CHECK (action IN ('REWORK','REPAIRED','REJECT'))
) ENGINE=InnoDB;

CREATE TABLE qc_inspections (
    inspection_id    INT AUTO_INCREMENT PRIMARY KEY,
    order_id         INT         NOT NULL,
    line_id          INT         NULL,               -- blank for a final lot check
    inspector_id     INT         NOT NULL,
    inspection_type  VARCHAR(10) NOT NULL,
    inspection_date  DATE        NOT NULL,
    aql_level        VARCHAR(4)  NOT NULL,
    lot_size         INT         NOT NULL,
    sample_size      INT         NOT NULL,
    critical_found   INT         NOT NULL DEFAULT 0,
    major_found      INT         NOT NULL DEFAULT 0,
    minor_found      INT         NOT NULL DEFAULT 0,
    major_accept     INT         NOT NULL,
    minor_accept     INT         NOT NULL,
    result           VARCHAR(10) NOT NULL DEFAULT 'PASS',  -- to be derived by a trigger later
    CONSTRAINT fk_qc_order     FOREIGN KEY (order_id)     REFERENCES orders(order_id),
    CONSTRAINT fk_qc_line      FOREIGN KEY (line_id)      REFERENCES production_lines(line_id),
    CONSTRAINT fk_qc_inspector FOREIGN KEY (inspector_id) REFERENCES app_users(user_id),
    CONSTRAINT ck_qc_type     CHECK (inspection_type IN ('INLINE','ENDLINE','FINAL')),
    CONSTRAINT ck_qc_aql      CHECK (aql_level IN ('1.5','2.5','4.0')),
    CONSTRAINT ck_qc_lot      CHECK (lot_size > 0),
    CONSTRAINT ck_qc_sample   CHECK (sample_size > 0 AND sample_size <= lot_size),
    CONSTRAINT ck_qc_found    CHECK (critical_found >= 0 AND major_found >= 0 AND minor_found >= 0),
    CONSTRAINT ck_qc_accept   CHECK (major_accept >= 0 AND minor_accept >= 0),
    CONSTRAINT ck_qc_result   CHECK (result IN ('PASS','HOLD'))
) ENGINE=InnoDB;

-- =====================================================================
-- MODULE F - SHIPPING AND AUDIT
-- =====================================================================

CREATE TABLE shipments (
    shipment_id    INT AUTO_INCREMENT PRIMARY KEY,
    shipment_code  VARCHAR(40) NOT NULL UNIQUE,
    ship_date      DATE        NOT NULL,
    mode           VARCHAR(5)  NOT NULL,
    carton_count   INT         NOT NULL,
    CONSTRAINT ck_shipments_mode    CHECK (mode IN ('SEA','AIR')),
    CONSTRAINT ck_shipments_cartons CHECK (carton_count > 0)
) ENGINE=InnoDB;

-- Junction table: orders <-> shipments (many-to-many), supports partial shipments
CREATE TABLE shipment_items (
    shipment_id    INT NOT NULL,
    order_id       INT NOT NULL,
    inspection_id  INT NOT NULL,                     -- final inspection that released the lot
    shipped_qty    INT NOT NULL,
    PRIMARY KEY (shipment_id, order_id),
    CONSTRAINT fk_si_shipment   FOREIGN KEY (shipment_id)   REFERENCES shipments(shipment_id) ON DELETE CASCADE,
    CONSTRAINT fk_si_order      FOREIGN KEY (order_id)      REFERENCES orders(order_id),
    CONSTRAINT fk_si_inspection FOREIGN KEY (inspection_id) REFERENCES qc_inspections(inspection_id),
    CONSTRAINT ck_si_qty CHECK (shipped_qty > 0)
) ENGINE=InnoDB;

CREATE TABLE audit_log (
    log_id       BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id      INT          NULL,
    action_type  VARCHAR(50)  NOT NULL,
    table_name   VARCHAR(50)  NOT NULL,
    record_id    BIGINT,
    details      TEXT,
    created_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES app_users(user_id)
) ENGINE=InnoDB;

-- End of schema: 23 tables
