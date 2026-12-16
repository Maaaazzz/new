-- ProofOps AI - Universal Work Quality Verification Platform
-- MySQL 8.0+ Relational Database Schema

CREATE DATABASE IF NOT EXISTS proofops_ai
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE proofops_ai;

-- 1. Companies
CREATE TABLE IF NOT EXISTS companies (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    industry_focus VARCHAR(150) NULL,
    address VARCHAR(500) NULL,
    contact_email VARCHAR(200) NOT NULL,
    contact_phone VARCHAR(50) NULL,
    subscription_tier VARCHAR(50) NOT NULL DEFAULT 'enterprise',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_companies_name (name)
) ENGINE=InnoDB;

-- 2. Roles
CREATE TABLE IF NOT EXISTS roles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    description VARCHAR(255) NULL
) ENGINE=InnoDB;

INSERT IGNORE INTO roles (id, name, description) VALUES
(1, 'admin', 'Company Administrator with full configuration and oversight rights'),
(2, 'technician', 'Field Technician / Employee performing work and submitting evidence'),
(3, 'supervisor', 'Supervisor / Quality Inspector reviewing evidence and approving work');

-- 3. Departments
CREATE TABLE IF NOT EXISTS departments (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    name VARCHAR(150) NOT NULL,
    description VARCHAR(500) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    UNIQUE KEY uq_dept_company_name (company_id, name),
    INDEX idx_dept_company (company_id)
) ENGINE=InnoDB;

-- 4. Users
CREATE TABLE IF NOT EXISTS users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    department_id BIGINT NULL,
    role_id INT NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(200) NOT NULL UNIQUE,
    phone VARCHAR(50) NULL,
    password_hash VARCHAR(255) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    reset_token VARCHAR(255) NULL,
    reset_token_expires_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL,
    FOREIGN KEY (role_id) REFERENCES roles(id),
    INDEX idx_users_company (company_id),
    INDEX idx_users_role (role_id)
) ENGINE=InnoDB;

-- 5. Refresh Tokens (for secure token rotation and logout revocation)
CREATE TABLE IF NOT EXISTS refresh_tokens (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    token_hash VARCHAR(128) NOT NULL UNIQUE,
    expires_at DATETIME NOT NULL,
    revoked BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_refresh_user (user_id)
) ENGINE=InnoDB;

-- 6. Universal Work Categories
CREATE TABLE IF NOT EXISTS work_categories (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    department_id BIGINT NULL,
    name VARCHAR(200) NOT NULL,
    industry VARCHAR(150) NOT NULL,
    work_type VARCHAR(150) NOT NULL,
    description TEXT NULL,
    default_asset_name VARCHAR(200) NULL,
    default_asset_code_prefix VARCHAR(50) NULL,
    work_instructions TEXT NULL,
    required_photos_json JSON NULL,
    required_measurements_json JSON NULL,
    applicable_standards_json JSON NULL,
    expected_results TEXT NULL,
    acceptable_ranges_json JSON NULL,
    required_sensors_json JSON NULL,
    scoring_weights_json JSON NULL,
    acceptance_criteria_json JSON NULL,
    min_acceptable_score DECIMAL(5,2) NOT NULL DEFAULT 75.00,
    supervisor_approval_required BOOLEAN NOT NULL DEFAULT TRUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_by BIGINT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_cat_company (company_id),
    INDEX idx_cat_industry (industry)
) ENGINE=InnoDB;

-- 7. Assets and Equipment
CREATE TABLE IF NOT EXISTS assets (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    department_id BIGINT NULL,
    work_category_id BIGINT NULL,
    asset_code VARCHAR(100) NOT NULL,
    name VARCHAR(200) NOT NULL,
    manufacturer VARCHAR(150) NULL,
    model_number VARCHAR(150) NULL,
    location VARCHAR(255) NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'active',
    metadata_json JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL,
    FOREIGN KEY (work_category_id) REFERENCES work_categories(id) ON DELETE SET NULL,
    UNIQUE KEY uq_asset_company_code (company_id, asset_code),
    INDEX idx_assets_company (company_id)
) ENGINE=InnoDB;

-- 8. Inspection Standards
CREATE TABLE IF NOT EXISTS inspection_standards (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    work_category_id BIGINT NOT NULL,
    name VARCHAR(200) NOT NULL,
    standard_code VARCHAR(100) NULL,
    description TEXT NULL,
    acceptance_criteria_json JSON NULL,
    mandatory_pass_conditions_json JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (work_category_id) REFERENCES work_categories(id) ON DELETE CASCADE,
    INDEX idx_std_category (work_category_id)
) ENGINE=InnoDB;

-- 9. Checklists
CREATE TABLE IF NOT EXISTS checklists (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    work_category_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    description TEXT NULL,
    version INT NOT NULL DEFAULT 1,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_by BIGINT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (work_category_id) REFERENCES work_categories(id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_chk_company (company_id),
    INDEX idx_chk_cat (work_category_id)
) ENGINE=InnoDB;

-- 10. Checklist Items
CREATE TABLE IF NOT EXISTS checklist_items (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    checklist_id BIGINT NOT NULL,
    item_order INT NOT NULL DEFAULT 1,
    item_name VARCHAR(255) NOT NULL,
    description TEXT NULL,
    item_type ENUM('yes_no','pass_fail','text','numeric','dropdown','image','datetime','notes') NOT NULL,
    is_required BOOLEAN NOT NULL DEFAULT TRUE,
    options_json JSON NULL,
    expected_result VARCHAR(255) NULL,
    min_value DECIMAL(12,4) NULL,
    max_value DECIMAL(12,4) NULL,
    unit VARCHAR(50) NULL,
    acceptance_criteria TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (checklist_id) REFERENCES checklists(id) ON DELETE CASCADE,
    INDEX idx_chk_items_list (checklist_id, item_order)
) ENGINE=InnoDB;

-- 11. Work Orders
CREATE TABLE IF NOT EXISTS work_orders (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    work_order_code VARCHAR(64) NOT NULL UNIQUE,
    company_id BIGINT NOT NULL,
    department_id BIGINT NULL,
    work_category_id BIGINT NOT NULL,
    asset_id BIGINT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT NULL,
    priority ENUM('low','medium','high','critical') NOT NULL DEFAULT 'medium',
    status ENUM(
        'created',
        'assigned',
        'in_progress',
        'evidence_submitted',
        'ai_verification_processing',
        'quality_review_required',
        'approved',
        'rejected',
        'rework_required',
        'completed'
    ) NOT NULL DEFAULT 'created',
    work_instructions TEXT NULL,
    required_evidence_json JSON NULL,
    measurement_requirements_json JSON NULL,
    acceptance_criteria_json JSON NULL,
    start_date DATETIME NULL,
    due_date DATETIME NULL,
    created_by BIGINT NULL,
    assigned_technician_id BIGINT NULL,
    assigned_supervisor_id BIGINT NULL,
    current_round INT NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    completed_at DATETIME NULL,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL,
    FOREIGN KEY (work_category_id) REFERENCES work_categories(id),
    FOREIGN KEY (asset_id) REFERENCES assets(id) ON DELETE SET NULL,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (assigned_technician_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (assigned_supervisor_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_wo_company_status (company_id, status),
    INDEX idx_wo_tech (assigned_technician_id),
    INDEX idx_wo_sup (assigned_supervisor_id)
) ENGINE=InnoDB;

-- 12. Work Assignments
CREATE TABLE IF NOT EXISTS work_assignments (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    work_order_id BIGINT NOT NULL,
    technician_id BIGINT NULL,
    supervisor_id BIGINT NULL,
    assigned_by BIGINT NULL,
    assigned_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    notes TEXT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (technician_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (supervisor_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (assigned_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_assign_wo (work_order_id)
) ENGINE=InnoDB;

-- 13. Checklist Responses
CREATE TABLE IF NOT EXISTS checklist_responses (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    work_order_id BIGINT NOT NULL,
    checklist_item_id BIGINT NOT NULL,
    submitted_by BIGINT NULL,
    response_value TEXT NULL,
    numeric_value DECIMAL(12,4) NULL,
    notes TEXT NULL,
    is_passed BOOLEAN NULL,
    validation_message VARCHAR(500) NULL,
    submission_round INT NOT NULL DEFAULT 1,
    submitted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (checklist_item_id) REFERENCES checklist_items(id) ON DELETE CASCADE,
    FOREIGN KEY (submitted_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_chk_resp_wo (work_order_id, submission_round)
) ENGINE=InnoDB;

-- 14. Evidence Files
CREATE TABLE IF NOT EXISTS evidence_files (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    work_order_id BIGINT NOT NULL,
    company_id BIGINT NOT NULL,
    uploaded_by BIGINT NULL,
    evidence_type ENUM('before','after','during','checklist_item','iot_snapshot') NOT NULL,
    checklist_item_id BIGINT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    file_size_bytes BIGINT NOT NULL,
    sha256_hash VARCHAR(64) NOT NULL,
    perceptual_hash VARCHAR(64) NULL,
    caption VARCHAR(500) NULL,
    captured_at DATETIME NULL,
    location_lat DECIMAL(10,7) NULL,
    location_lng DECIMAL(10,7) NULL,
    submission_round INT NOT NULL DEFAULT 1,
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (uploaded_by) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (checklist_item_id) REFERENCES checklist_items(id) ON DELETE SET NULL,
    INDEX idx_ev_wo (work_order_id),
    INDEX idx_ev_sha (company_id, sha256_hash)
) ENGINE=InnoDB;

-- 15. AI Verification Results
CREATE TABLE IF NOT EXISTS ai_verification_results (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    work_order_id BIGINT NOT NULL,
    company_id BIGINT NOT NULL,
    evidence_file_id BIGINT NULL,
    verification_status ENUM('pass','needs_review','failed_verification','evidence_missing','rework_recommended') NOT NULL,
    analysis_mode VARCHAR(80) NOT NULL,
    is_simulated_vision BOOLEAN NOT NULL DEFAULT FALSE,
    clarity_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    blur_metric DECIMAL(10,2) NULL,
    brightness_metric DECIMAL(6,2) NULL,
    is_duplicate BOOLEAN NOT NULL DEFAULT FALSE,
    duplicate_of_file_id BIGINT NULL,
    is_relevant BOOLEAN NOT NULL DEFAULT TRUE,
    relevance_score DECIMAL(5,2) NULL,
    visual_observations_json JSON NULL,
    potential_defects_json JSON NULL,
    missing_evidence_json JSON NULL,
    before_after_diff_score DECIMAL(5,2) NULL,
    confidence DECIMAL(5,2) NULL,
    verification_reasons_json JSON NULL,
    recommended_action VARCHAR(255) NOT NULL,
    raw_provider_response TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (evidence_file_id) REFERENCES evidence_files(id) ON DELETE SET NULL,
    FOREIGN KEY (duplicate_of_file_id) REFERENCES evidence_files(id) ON DELETE SET NULL,
    INDEX idx_ai_wo (work_order_id)
) ENGINE=InnoDB;

-- 16. IoT Devices
CREATE TABLE IF NOT EXISTS iot_devices (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    work_category_id BIGINT NULL,
    asset_id BIGINT NULL,
    assigned_work_order_id BIGINT NULL,
    device_uid VARCHAR(120) NOT NULL UNIQUE,
    device_name VARCHAR(200) NOT NULL,
    device_type ENUM('esp32','esp32_cam') NOT NULL DEFAULT 'esp32',
    device_token_hash VARCHAR(128) NOT NULL,
    firmware_version VARCHAR(64) NULL,
    ip_address VARCHAR(64) NULL,
    connection_status ENUM('online','offline','connecting','error') NOT NULL DEFAULT 'offline',
    last_seen_at DATETIME NULL,
    config_json JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (work_category_id) REFERENCES work_categories(id) ON DELETE SET NULL,
    FOREIGN KEY (asset_id) REFERENCES assets(id) ON DELETE SET NULL,
    FOREIGN KEY (assigned_work_order_id) REFERENCES work_orders(id) ON DELETE SET NULL,
    INDEX idx_iot_company (company_id),
    INDEX idx_iot_wo (assigned_work_order_id)
) ENGINE=InnoDB;

-- 17. IoT Sensors
CREATE TABLE IF NOT EXISTS iot_sensors (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    device_id BIGINT NOT NULL,
    company_id BIGINT NOT NULL,
    work_category_id BIGINT NULL,
    sensor_key VARCHAR(100) NOT NULL,
    sensor_name VARCHAR(150) NOT NULL,
    sensor_type VARCHAR(100) NOT NULL,
    unit VARCHAR(50) NOT NULL,
    min_acceptable DECIMAL(12,4) NULL,
    max_acceptable DECIMAL(12,4) NULL,
    is_required BOOLEAN NOT NULL DEFAULT TRUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (device_id) REFERENCES iot_devices(id) ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (work_category_id) REFERENCES work_categories(id) ON DELETE SET NULL,
    UNIQUE KEY uq_device_sensor_key (device_id, sensor_key),
    INDEX idx_sensor_company (company_id)
) ENGINE=InnoDB;

-- 18. IoT Readings
CREATE TABLE IF NOT EXISTS iot_readings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    device_id BIGINT NOT NULL,
    sensor_id BIGINT NULL,
    work_order_id BIGINT NULL,
    company_id BIGINT NOT NULL,
    sensor_key VARCHAR(100) NOT NULL,
    sensor_value DECIMAL(14,4) NOT NULL,
    unit VARCHAR(50) NOT NULL,
    is_out_of_range BOOLEAN NOT NULL DEFAULT FALSE,
    alert_message VARCHAR(500) NULL,
    is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
    recorded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (device_id) REFERENCES iot_devices(id) ON DELETE CASCADE,
    FOREIGN KEY (sensor_id) REFERENCES iot_sensors(id) ON DELETE SET NULL,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE SET NULL,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    INDEX idx_readings_wo (work_order_id, recorded_at),
    INDEX idx_readings_device (device_id, recorded_at)
) ENGINE=InnoDB;

-- 19. Quality Scores
CREATE TABLE IF NOT EXISTS quality_scores (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    work_order_id BIGINT NOT NULL,
    company_id BIGINT NOT NULL,
    overall_score DECIMAL(5,2) NULL,
    status_label VARCHAR(150) NOT NULL,
    image_evidence_score DECIMAL(5,2) NULL,
    checklist_score DECIMAL(5,2) NULL,
    visual_quality_score DECIMAL(5,2) NULL,
    measurement_compliance_score DECIMAL(5,2) NULL,
    instruction_compliance_score DECIMAL(5,2) NULL,
    evidence_completeness_score DECIMAL(5,2) NULL,
    component_scores_json JSON NULL,
    failed_criteria_json JSON NULL,
    missing_evidence_json JSON NULL,
    ai_findings_json JSON NULL,
    measurement_findings_json JSON NULL,
    mandatory_override_triggered BOOLEAN NOT NULL DEFAULT FALSE,
    override_reason VARCHAR(500) NULL,
    final_reason TEXT NOT NULL,
    calculated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    INDEX idx_qs_wo (work_order_id)
) ENGINE=InnoDB;

-- 20. Supervisor Reviews
CREATE TABLE IF NOT EXISTS supervisor_reviews (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    work_order_id BIGINT NOT NULL,
    company_id BIGINT NOT NULL,
    supervisor_id BIGINT NULL,
    decision ENUM('approved','rejected','rework_required') NOT NULL,
    comments TEXT NULL,
    rejection_reason TEXT NULL,
    rework_instructions TEXT NULL,
    quality_score_snapshot DECIMAL(5,2) NULL,
    reviewed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (supervisor_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_rev_wo (work_order_id)
) ENGINE=InnoDB;

-- 21. Rework Requests
CREATE TABLE IF NOT EXISTS rework_requests (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    work_order_id BIGINT NOT NULL,
    company_id BIGINT NOT NULL,
    requested_by BIGINT NULL,
    assigned_to BIGINT NULL,
    review_id BIGINT NULL,
    required_corrections TEXT NOT NULL,
    status ENUM('open','in_progress','resubmitted','closed') NOT NULL DEFAULT 'open',
    round_number INT NOT NULL DEFAULT 1,
    requested_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resubmitted_at DATETIME NULL,
    closed_at DATETIME NULL,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (requested_by) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (review_id) REFERENCES supervisor_reviews(id) ON DELETE SET NULL,
    INDEX idx_rework_wo (work_order_id)
) ENGINE=InnoDB;

-- 22. Reports
CREATE TABLE IF NOT EXISTS reports (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    work_order_id BIGINT NOT NULL,
    company_id BIGINT NOT NULL,
    report_code VARCHAR(80) NOT NULL UNIQUE,
    generated_by BIGINT NULL,
    file_path VARCHAR(500) NOT NULL,
    file_size_bytes BIGINT NOT NULL,
    quality_score DECIMAL(5,2) NULL,
    final_decision VARCHAR(80) NULL,
    generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (generated_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_reports_wo (work_order_id)
) ENGINE=InnoDB;

-- 23. Notifications
CREATE TABLE IF NOT EXISTS notifications (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    work_order_id BIGINT NULL,
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    notification_type VARCHAR(60) NOT NULL DEFAULT 'info',
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE SET NULL,
    INDEX idx_notif_user (user_id, is_read)
) ENGINE=InnoDB;

-- 24. Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    user_id BIGINT NULL,
    work_order_id BIGINT NULL,
    action VARCHAR(120) NOT NULL,
    entity_type VARCHAR(80) NOT NULL,
    entity_id BIGINT NULL,
    details_json JSON NULL,
    ip_address VARCHAR(64) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE SET NULL,
    INDEX idx_audit_company (company_id, created_at),
    INDEX idx_audit_wo (work_order_id, created_at)
) ENGINE=InnoDB;

-- 25. Industries (Company-configurable industries)
CREATE TABLE IF NOT EXISTS industries (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    name VARCHAR(150) NOT NULL,
    description VARCHAR(500) NULL,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    UNIQUE KEY uq_industry_company_name (company_id, name),
    INDEX idx_industry_company (company_id)
) ENGINE=InnoDB;

-- 26. Work Order Standalone Measurement Readings
CREATE TABLE IF NOT EXISTS work_order_measurements (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    work_order_id BIGINT NOT NULL,
    company_id BIGINT NOT NULL,
    submitted_by BIGINT NULL,
    measurement_key VARCHAR(100) NOT NULL,
    label VARCHAR(200) NOT NULL,
    measured_value DECIMAL(14,4) NOT NULL,
    unit VARCHAR(50) NOT NULL,
    min_acceptable DECIMAL(14,4) NULL,
    max_acceptable DECIMAL(14,4) NULL,
    is_within_range BOOLEAN NOT NULL DEFAULT TRUE,
    notes TEXT NULL,
    submission_round INT NOT NULL DEFAULT 1,
    recorded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    FOREIGN KEY (submitted_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_wo_meas_wo (work_order_id, submission_round)
) ENGINE=InnoDB;
