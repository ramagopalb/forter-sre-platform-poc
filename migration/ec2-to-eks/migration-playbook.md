# EC2-to-EKS Migration Playbook

Forter SRE Platform POC. Migrates from EC2 VMs to Kubernetes (EKS).

## Phase 1 Assessment

- Inventory EC2 instances, map dependencies
- Identify stateless microservices for first Kubernetes migration

## Phase 2 EKS Provisioning with Terraform

- Kubernetes 1.29, managed node groups m6i.2xlarge
- Cluster autoscaler min=3 max=30
- IRSA for all service accounts

## Phase 3 Canary Migration

- Deploy manifests to EKS alongside EC2
- Shift traffic 5pct then 50pct then 100pct over 24h
- Monitor error rates and latency in Grafana/Prometheus

## Phase 4 EC2 Decommission

- Stop instances, validate 48h, terminate
- Clean up security groups, AMIs

## Results

- Deployment time 2h to 30min (75pct reduction)
- Cluster utilisation improved 35pct
- MTTR reduced 60pct
- 20+ engineering teams on Kubernetes
