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

### Architecture Overview

```mermaid
flowchart TB
    subgraph CICD["Zero-Key CI/CD Pipeline (GitHub Actions)"]
        GH["GitHub Repository (main)<br/>Srijan-Singh19/uc06-serverless-canary-api"]
        SAST["Bandit SAST Scan &<br/>SAM Template Lint (cfn-lint)"]
        OIDC["AWS IAM OIDC Provider<br/>(sts:AssumeRoleWithWebIdentity)<br/>GitHubActionsCanaryDeployRole"]
        SAM["AWS SAM Build & Deploy<br/>Stack: uc06-canary-feedback (ap-south-1)"]

        GH --> SAST --> OIDC --> SAM
    end

    subgraph Client["Client & Observability Layer"]
        S3["Amazon S3 Static Website<br/>Canary Traffic Visualizer UI<br/>(Traffic Split Progress Bar)"]
    end

    subgraph AWS["AWS Serverless Production Architecture (ap-south-1)"]
        APIGW["Amazon API Gateway (REST API)<br/>Stage: /prod/feedback<br/>CORS + Rate Throttling"]
        ALIAS(("Lambda Alias: :live<br/>Weighted RoutingConfig"))

        V6["Lambda Version 6<br/>Baseline: v1.0.0<br/>(Stable Production)"]
        V7["Lambda Version 7<br/>Canary: v2.0.0<br/>(New Feature Release)"]
        V8["Lambda Version 8<br/>Buggy Canary: v2.0.1-buggy<br/>(SIMULATE_ERROR=true)"]

        DDB[("Amazon DynamoDB<br/>uc06-canary-feedback-table<br/>AWS KMS SSE + PITR")]

        CW["Amazon CloudWatch Alarm<br/>CanaryErrorAlarm<br/>(Monitors 5xx Error Spike)"]
        RB["Auto-Rollback Lambda<br/>CanaryRollbackFunction<br/>(Resets Weights to 0%)"]
    end

    SAM -. "Deploys IaC Resources" .-> APIGW
    SAM -. "Deploys Functions & Alarm" .-> V6

    S3 -- "HTTPS GET / POST / DELETE<br/>(Reads X-App-Version Header)" --> APIGW
    APIGW -- "Invokes Immutable Alias" --> ALIAS

    ALIAS -- "80% Traffic Weight" --> V6
    ALIAS -- "20% Traffic Weight" --> V7
    ALIAS -. "20% Fault Test" .-> V8

    V6 -- "Read / Write Feedback" --> DDB
    V7 -- "Read / Write Feedback" --> DDB
    V8 -- "Returns HTTP 500" --> APIGW

    APIGW -- "Emits 5XXError Metric" --> CW
    CW -- "ALARM State (<60s)" --> RB
    RB -- "lambda:UpdateAlias<br/>(AdditionalVersionWeights = {})" --> ALIAS

    classDef cicdStyle fill:#1e293b,stroke:#38bdf8,stroke-width:2px,color:#f8fafc;
    classDef baselineStyle fill:#0c4a6e,stroke:#38bdf8,stroke-width:2px,color:#f0f9ff;
    classDef canaryStyle fill:#78350f,stroke:#fbbf24,stroke-width:2px,color:#fffbeb;
    classDef errorStyle fill:#7f1d1d,stroke:#f87171,stroke-width:2px,color:#fef2f2;
    classDef dataStyle fill:#064e3b,stroke:#34d399,stroke-width:2px,color:#ecfdf5;

    class GH,SAST,OIDC,SAM cicdStyle;
    class V6,ALIAS,APIGW,S3 baselineStyle;
    class V7 canaryStyle;
    class V8,CW,RB errorStyle;
    class DDB dataStyle;
```
### Self-Healing Canary Rollback Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Admin as DevOps Engineer / Portal
    participant APIGW as API Gateway (/prod)
    participant Alias as Lambda Alias (:live)
    participant V6 as Version 6 (v1.0.0)
    participant V8 as Version 8 (v2.0.1-buggy)
    participant CW as CloudWatch Alarm
    participant RB as CanaryRollbackFunction

    Admin->>Alias: Update routing weights (80% V6 / 20% V8)
    loop Paced Traffic Burst (50 Requests)
        Admin->>APIGW: GET /prod/feedback
        APIGW->>Alias: Invoke :live
        alt 80% Baseline Traffic
            Alias->>V6: Route request
            V6-->>Admin: HTTP 200 OK (X-App-Version: v1.0.0)
        else 20% Canary Traffic
            Alias->>V8: Route request
            V8-->>APIGW: HTTP 500 Internal Server Error
            APIGW-->>Admin: HTTP 500 Error (Blast Radius Contained)
        end
    end

    APIGW->>CW: Publish 5XXError Metric Spike
    CW->>CW: Threshold Breached -> Transition to ALARM (<60s)
    CW->>RB: Trigger Automated Rollback Event
    RB->>Alias: UpdateAlias(FunctionVersion="6", AdditionalVersionWeights={})
    Note over Alias,V6: 100% Traffic Automatically Restored to v1.0.0
```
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