
System Metrics Anomaly Detector
--------------------------------
Collects system metrics (CPU, memory, disk, network) using psutil and 
applies rolling robust z-score anomaly detection (median & MAD). 

Features:
- Periodic sampling of system resource usage
- Rolling anomaly detection with configurable thresholds
- Warn/Crit severity levels with cooldown periods
- Outputs anomalies as newline-delimited JSON (NDJSON)
- Prints full system metrics snapshot for observability

Default anomalies tracked:
- CPU usage (%)
- Memory usage (%)

Logs anomalies to: anomalies.ndjson
