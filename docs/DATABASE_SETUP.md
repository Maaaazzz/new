# ProofOps AI – MySQL Database Setup Guide

## 1. Prerequisites
- MySQL Server 8.0+ running locally or on a managed host.

## 2. Create Database and Schema
Run the relational schema script located at [mysql_schema.sql](file:///c:/Users/hafsa/OneDrive/Desktop/new/backend/database/mysql_schema.sql):

```sql
SOURCE backend/database/mysql_schema.sql;
```

Or from a terminal:
```bash
mysql -u root -p < backend/database/mysql_schema.sql
```

## 3. Create Application Database User
```sql
CREATE USER IF NOT EXISTS 'proofops'@'localhost' IDENTIFIED BY 'proofops_secret';
GRANT ALL PRIVILEGES ON proofops_ai.* TO 'proofops'@'localhost';
FLUSH PRIVILEGES;
```

## 4. Configure Backend Connection
Copy `backend/.env.example` to `backend/.env` and set:
```env
DATABASE_URL=mysql+pymysql://proofops:proofops_secret@127.0.0.1:3306/proofops_ai?charset=utf8mb4
```

> **Local Development Note**: If MySQL is not installed yet on a developer workstation, setting `DATABASE_URL=sqlite:///./proofops_local.db` allows running the FastAPI server and full pytest suite with zero external database setup. Production deployments must use MySQL 8.0+.

## 5. Seed Sample Multi-Industry Data (Optional)
```bash
cd backend
.venv\Scripts\python.exe seed_data.py
```
