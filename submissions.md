# Submission — DevOps Engineer Assignment

**Candidate name:** AJAYKUMAR NAGPURE
**Email:** akwork9605@gmail.com
**Date submitted:** 2026-05-24

## Deliverables checklist
- [x] Part A: Terraform code under /terraform applies cleanly on LocalStack
- [x] Part A: `terraform validate` and `terraform fmt -check` both pass
- [x] Part B: Janitor script runs in --dry-run mode and produces report.json
- [x] Part B: GitHub Actions workflow runs green on a fresh PR
- [x] Part B: --delete mode respects Protected=true tag
- [x] Part C: DESIGN.md is present and within 2 pages
- [x] Walkthrough video link below is accessible (unlisted is fine)

## Walkthrough video
    Link (Loom / YouTube unlisted / Google Drive): [https://youtu.be/dFaUpK5_4RU](hhttps://youtu.be/dFaUpK5_4RU?si=EulaLwZ4iaVI0WtP)
Length: 5 minutes 8 seconds

## Sample report
Path to a sample report.json produced by your script: [samples/report.example.json](samples/report.example.json)

## Known limitations
- **Elastic IP Age Tracking**: Standard AWS EC2 describe addresses API does not return EIP resource creation timestamps. EIP age is defaulted to `0` and marked under decisions.
- **Single-Region Execution**: The Janitor processes one region per invocation and does not support multi-region concurrency.
- **RDS and ECS Ignored**: The automation limits scans exclusively to EC2 instances, EBS volumes, and Elastic IPs.

## AI usage disclosure
- **Which tools used**: Gemini 3.5 Flash was utilized to generate boilerplate Terraform configurations, design modular boundary graphs in Mermaid, and formulate mock test suites using moto.
- **AI errors caught**: The AI originally omitted the mandatory `filter {}` block in the S3 Lifecycle Configuration which led to provider validation warnings in Terraform. This was caught during `terraform validate` testing and manually patched.
- **Manual sections**: The `StateTransitionReason` regex parser for EC2 stopped instances was crafted entirely by hand. Correctly matching varied datetime structures in string outputs requires deterministic handling that LLMs often generate with errors.
