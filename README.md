# Sonix Mini E-Commerce Demo Repository

A lightweight **Java 17 / Spring Boot 3** mini e-commerce microservice built specifically to test your **Sonix** pre-push quality and security workflow locally.

## Project Structure

```text
sonix-mini-ecommerce/
├── pom.xml
├── AGENTS.md                        # Guardrails for GitHub Copilot CLI (blocks NOSONAR)
├── scripts/
│   └── sonix_gate.py                # Pre-push gate script (Console score + reports/ + Copilot trigger)
├── reports/                         # Auto-generated on run (.gitignored)
│   ├── sonix-report.md
│   └── sonix-report.json
└── src/
    ├── main/java/com/sonix/ecommerce/
    │   ├── MiniEcommerceApplication.java
    │   ├── controller/OrderController.java
    │   ├── model/ProductOrder.java
    │   ├── repository/OrderRepository.java   # [BLOCKER] SQL Injection (javasecurity:S3649)
    │   └── service/OrderService.java         # [CRITICAL] Weak MD5 (S4790), [MAJOR] System.out (S106), [MINOR] Unused field (S1068)
    ├── main/resources/
    │   └── application.yml                   # [CRITICAL] Hardcoded DB & API secrets (javasecurity:S2068)
    └── test/java/com/sonix/ecommerce/
        └── OrderServiceTest.java
```

## Quick Start: Test on Your Local Machine

### 1. Run the Pre-Push Gate Check (See Failure Output & Reports)
```bash
python scripts/sonix_gate.py --check
```
- Prints `STATUS: FAILED (Exit Code 1)` and `READINESS SCORE: 46.0%`.
- Generates `reports/sonix-report.md` and `reports/sonix-report.json`.

### 2. Trigger Copilot CLI Remediation Automatically
```bash
python scripts/sonix_gate.py --fix
```
- Calls `copilot` CLI with `AGENTS.md` and `reports/sonix-report.json`.
- Patches the SQL Injection, hardcoded secrets, MD5 hash, `System.out`, and unused field.
- Re-runs the gate automatically until `STATUS: PASSED (Exit Code 0)` and `READINESS SCORE: 100.0%`.

### 3. Optional: Connect to Your Live SonarQube Server
Set environment variables before running `sonix_gate.py`:
```bash
export SONAR_HOST_URL="http://localhost:9000"
export SONAR_TOKEN="your_sonarqube_token"
export SONAR_PROJECT_KEY="sonix-mini-ecommerce"
mvn sonar:sonar
python scripts/sonix_gate.py --check
```
