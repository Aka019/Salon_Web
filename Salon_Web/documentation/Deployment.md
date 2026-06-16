# Production Deployment Guide

Author: Sam Walnuts
Date: 2026-06-02

## Purpose
This document explains how to deploy the Moonlight Hair Salon applications to production using cloud infrastructure and secure database connections.

## Recommended architecture
- Host the Flask apps on a managed service or container platform
- Use a cloud database service for MySQL or Azure SQL
- Serve the frontend and API over HTTPS
- Store all sensitive config values as environment variables

## Cloud database options

### Option 1: Azure Database for MySQL
Recommended for compatibility with the existing MySQL-based code.

Steps:
1. Create an Azure Database for MySQL server in the Azure portal.
2. Configure the server with a strong admin username/password.
3. Set the pricing tier, storage, and backup retention.
4. Enable SSL enforcement for the database connection.
5. Create the `PTH_Salon` database and grant the app user access.
6. Add firewall rules to allow your app host IP or VNet to access the server.

Connection string example:
```bash
export DB_HOST=<your_mysql_server>.mysql.database.azure.com
export DB_PORT=3306
export DB_USER=<username>@<your_mysql_server>
export DB_PASSWORD=<strong-password>
export DB_NAME=PTH_Salon
```

### Option 2: Azure SQL Database
If you prefer Azure SQL, the code must be updated to use a compatible driver.

Steps:
1. Create an Azure SQL Database server and database in the Azure portal.
2. Configure a strong admin login and firewall rules.
3. Use Azure Active Directory authentication or SQL authentication.
4. Update the application to use an Azure SQL-compatible driver such as `pyodbc` or `mssql+pyodbc`.

Important notes:
- Azure SQL is not MySQL; SQL syntax and driver behavior may differ.
- Table definitions and parameterized queries must be reviewed before switching.

### Option 3: Other managed MySQL databases
Works with the current code if the provider supports standard MySQL connections.
- AWS RDS for MySQL
- Google Cloud SQL for MySQL
- DigitalOcean Managed Databases

## Flask deployment options

### Option A: Azure App Service
1. Create a Web App for Linux or Windows.
2. Set the startup command for Flask, e.g. `gunicorn Cust:app` or `gunicorn Admin_app:app`.
3. Add environment variables in the App Service configuration.
4. Deploy via GitHub Actions, Azure CLI, or FTP.
5. Enable HTTPS and configure a custom domain.

### Option B: Azure Container Apps / Azure Kubernetes Service
1. Build a Docker image for the Flask app.
2. Push it to Azure Container Registry.
3. Deploy to Azure Container Apps or AKS.
4. Configure environment variables and secrets from Azure Key Vault.

### Option C: Virtual machine / cloud VM
1. Provision a secure VM.
2. Install Python, MySQL client libraries, and a WSGI server like Gunicorn.
3. Use Nginx as a reverse proxy with SSL.
4. Use environment variables for database config.

## Environment variables and secrets
The applications now read DB config from environment variables. For production, set:
- `DB_HOST`
- `DB_PORT`
- `DB_USER`
- `DB_PASSWORD`
- `DB_NAME`
- `FLASK_ENV=production`
- `SECRET_KEY` (if you add Flask session or CSRF features later)

Do not store secrets in source control.

## Secure production checklist
- Use HTTPS for all traffic.
- Do not run the app with Flask's built-in server in production.
- Set `FLASK_ENV=production`.
- Use managed database authentication and SSL/TLS.
- Restrict database access with firewall rules.
- Keep dependencies up to date.
- Enable error logging to a secure store, but never show stack traces to users.

## Deploying both apps
There are two Flask apps in this project: `Customer Application` and `Admin Application`.

Recommended approach:
1. Deploy each app separately if they have different domains or roles.
2. Use separate environment variable values for the same database connection.
3. Consider a shared database instance with separate credentials for each app.

## Operational notes
- If you change operating hours or service durations, update the `Runbook.md` and both app files.
- When using a cloud database, use strong passwords and monitor connection logs.
- If you use Azure SQL, plan a migration from MySQL and test queries carefully before going live.

## Troubleshooting
- Failed DB connection: check environment variables and network/firewall rules.
- Slow response: ensure the database instance is sized correctly and use connection pooling.
- App startup failure: inspect service logs and ensure required packages are installed.

## References
- Azure Database for MySQL: https://learn.microsoft.com/azure/mysql
- Azure SQL Database: https://learn.microsoft.com/azure/azure-sql
- Flask production deployment: https://flask.palletsprojects.com/en/latest/deploying/
