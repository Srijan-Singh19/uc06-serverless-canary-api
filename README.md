# UC06 — Serverless REST API with Weighted Canary Releases & Automated Rollback

**Course:** IT317E — DevOps Engineering  
**Author:** Srijan Singh  
**AWS Region:** Asia Pacific (Mumbai) — `ap-south-1`  
**Live Frontend Visualizer:** `http://uc06-canary-feedback-ui-301811561403.s3-website.ap-south-1.amazonaws.com/index.html?v=12`  
**Live API Gateway Endpoint:** `https://ac8ewwkex4.execute-api.ap-south-1.amazonaws.com/prod/feedback`

---

## 1. Project Overview

**UC06 (Campus Course Feedback Portal)** is a production-grade, zero-downtime serverless REST API built with **AWS SAM (Infrastructure as Code)** that demonstrates **progressive Canary releases**, **blast-radius containment**, **CloudWatch-driven automated self-healing rollback**, and a **zero-key GitHub Actions OIDC CI/CD pipeline**.

Instead of pointing Amazon API Gateway to a mutable `$LATEST` function, traffic is routed through an immutable **`:live` Lambda Alias** using **Weighted Alias Routing (`RoutingConfig`)**. When a new release (`v2.0.0`) is introduced at 20% traffic weight, 80% of users remain safely on the verified baseline (`v1.0.0`). If an anomalous canary build (`v2.0.1-buggy`) triggers HTTP `5xx` errors, a **CloudWatch Metric Alarm** immediately invokes a dedicated **Auto-Rollback Lambda (`CanaryRollbackFunction`)** to reset `AdditionalVersionWeights` to `{}`, restoring 100% baseline availability within 60 seconds.

---

## 2. System Architecture & Self-Healing Canary Flow

```
                        +---------------------------------------+
                        |       GitHub Repository (main)        |
                        |  Bandit SAST + SAM Lint + OIDC Auth   |
                        +-------------------+-------------------+
                                            |
                                    Zero-Key AWS OIDC
                                 (sts:AssumeRoleWithWebIdentity)
                                            v
+-----------------------+       +-----------+-----------+       +-----------------------+
|   S3 Static Website   | HTTPS |  Amazon API Gateway   |       |   Amazon CloudWatch   |
|  Canary Visualizer UI |------>|  Stage: /prod         |       |   CanaryErrorAlarm    |
|  (Traffic Split Bar)  |       |  CORS + Rate Throttle |       |   (5xx Error Metric)  |
+-----------------------+       +-----------+-----------+       +-----------+-----------+
                                            |                               |
                                  Alias: :live (Weighted)            ALARM Trigger (<60s)
                                   /                 \                      |
                        80% Weight/                   \20% Weight           v
                                 v                     v        +-----------------------+
                +----------------+----+   +------------+------+ | CanaryRollbackFunction|
                |  Lambda Version 6   |   |  Lambda Version 7 | |  Updates :live Alias  |
                |  Baseline (v1.0.0)  |   |  Canary (v2.0.0)  | |  Resets Weights -> 0% |
                +----------------+----+   +------------+------+ +-----------------------+
                                  \                   /
                                   \                 /
                                    v               v
                        +---------------------------------------+
                        |           Amazon DynamoDB             |
                        |   Table: uc06-canary-feedback-table   |
                        |   Encryption: AWS KMS SSE + PITR      |
                        +---------------------------------------+
```

---

## 3. Repository Structure

| File / Path | Purpose |
| :--- | :--- |
| `template.yaml` | AWS SAM Infrastructure-as-Code template defining API Gateway (`/prod`), Lambda (`Handler`), `:live` Alias, KMS-encrypted DynamoDB table, `CanaryErrorAlarm`, and `CanaryRollbackFunction`. |
| `src/app.py` | Core CRUD REST API (`GET`, `POST`, `DELETE`) for student feedback in DynamoDB; injects `X-App-Version` response headers and supports controlled fault injection (`SIMULATE_ERROR=true`). |
| `frontend/index.html` & `frontend/app.js` | S3-hosted interactive dashboard with paced load-bursting (`20` / `50` requests) and real-time `v1.0.0` vs `v2.0.0` vs `5xx` traffic split visualization. |
| `.github/workflows/ci-cd.yml` | Zero-secret CI/CD pipeline using GitHub OIDC (`aws-actions/configure-aws-credentials@v4`), `Bandit` SAST security scanning, `sam validate --lint`, `sam build`, and `sam deploy`. |

---

## 4. Canary Release & Automated Rollback Runbook

### Step A: Shift 20% Live Traffic to Canary (`v2.0.0` — Version 7)
```powershell
aws lambda update-alias \
  --function-name uc06-canary-feedback-Handler \
  --name live \
  --function-version 6 \
  --routing-config 'AdditionalVersionWeights={"7"=0.2}' \
  --region ap-south-1
```

### Step B: Fault Injection & Blast-Radius Containment (`v2.0.1-buggy` — Version 8)
```powershell
aws lambda update-alias \
  --function-name uc06-canary-feedback-Handler \
  --name live \
  --function-version 6 \
  --routing-config 'AdditionalVersionWeights={"8"=0.2}' \
  --region ap-south-1
```
* **Observed Behavior:** ~80% of traffic continues succeeding on `v1.0.0` while ~20% fails with HTTP `500`. Within 60 seconds, `CanaryErrorAlarm` transitions to `ALARM` and triggers `CanaryRollbackFunction`, clearing `AdditionalVersionWeights` back to `{}`.

### Step C: Verify Post-Rollback Alias State
```powershell
aws lambda get-alias \
  --function-name uc06-canary-feedback-Handler \
  --name live \
  --region ap-south-1
```

---

## 5. Monthly AWS Cost Estimation (`ap-south-1`)

Estimated for a university-scale workload (**100,000 API requests/month**, 128 MB Lambda at 120 ms average execution, 1 GB DynamoDB storage, 1 GB S3 static hosting, and 1 CloudWatch Metric Alarm):

| AWS Service | Usage & Tier Details | Monthly Cost (USD) |
| :--- | :--- | :--- |
| **AWS Lambda** (`Handler` + `Rollback`) | 100K requests + 1,200 GB-s (covered under Always Free 1M reqs + 400K GB-s) | **$0.00** |
| **Amazon API Gateway (REST API)** | 100,000 requests @ $3.50 per million (first 12 months Free Tier: 1M reqs) | **$0.00** ($0.35 post-Free Tier) |
| **Amazon DynamoDB (On-Demand)** | 100K reads/writes + <1 GB storage (Always Free: 25 GB + 25 WCU/RCU) | **$0.00** |
| **Amazon S3 (Static Website)** | <50 MB frontend assets + 100K GET requests | **$0.01** |
| **Amazon CloudWatch** | 1 Standard Metric Alarm (`CanaryErrorAlarm`) + basic logs | **$0.10** |
| **Total Estimated Monthly Cost** | **Serverless Pay-Per-Use Architecture (Zero Idle Compute)** | **~$0.11 / month** |

---

## 6. Security & Well-Architected Highlights

* **Zero-Secret CI/CD (`OIDC`):** GitHub Actions authenticates to AWS IAM via OpenID Connect (`token.actions.githubusercontent.com`) with a repository-scoped trust policy—eliminating static `AWS_ACCESS_KEY_ID` credentials.
* **Shift-Left SAST:** Every push runs `Bandit` static security analysis (`bandit -r src/ -ll`) and `cfn-lint` via `sam validate --lint` prior to deployment.
* **Encryption & Least Privilege:** DynamoDB enforces server-side encryption (SSE) with AWS KMS, API Gateway enforces HTTPS/TLS, and Lambda execution roles use scoped `DynamoDBCrudPolicy` permissions.