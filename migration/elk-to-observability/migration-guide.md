# ELK to Observability Stack Migration Guide

Forter SRE Platform POC. Migrates from ELK to Prometheus, Grafana, Mimir, Loki, OpenTelemetry.

## Why Migrate

- ELK query latency 3-5s under load
- No native Kubernetes metrics
- Limited SLO tracking capabilities

## Target Stack

- Logs: Loki (replaces Elasticsearch)
- Metrics: Prometheus + Mimir
- Dashboards: Grafana (replaces Kibana)
- Tracing: OpenTelemetry + Jaeger

## Migration Phases

### Phase 1 Parallel Run

Deploy new observability stack alongside ELK. Route 10pct of log traffic to Loki.

### Phase 2 Grafana Dashboards

Recreate all Kibana dashboards in Grafana with SLO dashboards and error budget tracking.

### Phase 3 Cutover

Switch log pipeline from Logstash to Promtail. Migrate to Loki retention policies (90d). Decommission Elasticsearch after 30-day validation.

## Results

- Log query latency reduced 60pct
- Storage costs reduced 30pct via Loki chunked compression
- 100pct observability coverage for Kubernetes workloads
