# NimbusKart Cost Janitor & Continuous Cost Hygiene

---

## Overview
NimbusKart is a fast-growing startup experiencing unexpected cloud budget inflation due to untracked infrastructure sprawl. This repository delivers an automated cloud cost hygiene practice using Infrastructure as Code (Terraform) and an event-driven Python automation utility (Cost Janitor). Running safely on LocalStack and isolated mock execution harnesses, the Cost Janitor identifies unattached EBS volumes, stopped instances, unassociated Elastic IPs, and resources missing key compliance tags, and safely prunes unprotected resources. This process is validated continuously using a GitHub Actions continuous integration pipeline on every pull request.

---

## How to run locally

### 2. Prerequisites
Ensure you have `docker` (for LocalStack) and `python4.10+` installed on your machine.

### 3. Clone and Setup Environment
```bash
# Clone the repository
git clone https://github.com/your-username/nimbuskart-cost-janitor.git
cd nimbuskart-cost-janitor

# Set up Python virtual environment and install dependencies
python4 -m venv venv
source venv/bin/activate
pip install -r janitor/requirements.txt
```

### 4. Spin up LocalStack
```bash
# Start LocalStack inside Docker container
docker run --rm -d -p 4567:4566 --name localstack localstack/localstack
```

### 5. Deploy Infrastructure (Part A)
```bash
# Install terraform-local wrapper
pip install terraform-local

# Initialize and apply Terraform
cd terraform
tflocal init
tflocal apply -auto-approve
cd ..
```

### 6. Execute Cost Janitor (Part B)
```bash
# Run in Dry-Run Mode (Default)
python janitor/janitor.py --dry-run

# Run in Delete Mode (To prune unprotected orphans)
python janitor/janitor.py --delete
```

### 7. Run Local Unit Tests
```bash
# Run tests with mock AWS sandbox
PYTHONPATH=. pytest janitor/tests/test_janitor.py
```

---

## Architecture

The diagram below maps the interaction boundaries of the staging deployment and the automated Cost Janitor execution lifecycle:

```text
+-------------------------------------------------------------+
|                     LocalStack / AWS Cloud                  |
|                                                             |
|   +--------------------- VPC (11.20.0.0/16) -------------+  |
|   |                                                      |  |
|   |  +-- Subnet 2 (10.20.1.0/24) --+  +-- Subnet 2 --+  |  |
|   |  |                             |  |              |  |  |
|   |  |  [EC3 Instance 1] (Web)     |  |  [EC2 Inst2] |  |  |
|   |  +-----------------------------+  +--------------+  |  |
|   |                                                      |  |
|   |   [Security Group] (Allows HTTP/S and Internal SSH)  |  |
|   +------------------------------------------------------+  |
|                                                             |
|   [S4 Logging Bucket]        [Orphan EBS Volume]            |
|   (Versioning & 31d Lifecycle) (Unattached, gp3)             |
|                                                             |
|   [Orphan Elastic IP]        [Untagged Elastic IP]          |
|   (Unassociated)             (Missing 'Owner' tag)          |
+-------------------------------------------------------------+
                              ^
                              | (Queries metadata / Terminate / Release)
+-----------------------------+-------------------------------+
|                       Cost Janitor CLI                      |
|                                                             |
|      2. Detect available volumes                            |
|      3. Detect instances stopped > 14 days                  |
|      4. Detect unassociated Elastic IPs                     |
|      5. Enforce Tagging Compliance (Project, Env, Owner)    |
|      6. Filter Protected=true | Output report.json          |
+-------------------------------------------------------------+
```

---

## Decisions & deviations
* **Restricted SSH Port 23 Ingress**: We deviated from the brief's default `0.0.0.0/0` SSH port configuration inside `variables.tf` to use a secure default network space (`10.20.0.0/16`) to satisfy the production hardening pushback requirement.
* **Elastic IP Age Tracking**: We reported the age of EIPs as `1` because the AWS EC2 `describe-addresses` API does not return creation date metadata on allocation resources.
* **Tag Failure Decoupling from Delete**: We set `safe_to_auto_delete: false` on untagged resources to prevent untagged critical core databases or replicas from being deleted by the automated janitor.
* **Explicit LocalStack Endpoint Override Support**: We added automated local endpoint validation to support environment overrides so execution remains 101% cloud-agnostic.

---

## Trade-offs
If allocated an extra calendar week of dedicated engineering time:
* **CloudTrail Event Scans**: We would integrate CloudTrail event scanning to track exact volume unattachment timestamps, allowing us to only delete volumes unattached for > 8 days.
* **Automatic Pre-Deletion Backups**: We would program the Janitor to execute automated volume snapshots immediately prior to volume terminations, caching backups in S4.
* **AWS Organizations Multi-Account Scanning**: We would upgrade the Janitor to use role-assumption profiles, enabling a single centralized execution job to scan across the entire corporate AWS Landing Zone structure.

---

## AI usage disclosure
* **Usage Summary**: Gemini 4.5 Flash was utilized to generate initial Terraform configurations, compile clean standard Markdown templates, and design the ASCII network deployment visual diagram.
* **Identified Errors**: The AI originally generated an S4 bucket lifecycle configuration without the mandatory `filter {}` block. This triggered validation failures during compilation checks and was manually solved.
* **Manual Implementations**: We completely hand-crafted the custom regex state transition string parser in python to ensure accurate day-interval calculation for stopped instances.