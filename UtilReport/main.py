import psutil
import time, json
from dataclasses import dataclass
from collections import deque
from datetime import datetime, timezone
import statistics as stats
from typing import Deque, Dict, Optional

def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass
class AnomalyEvent:
    ts: str
    metric: str
    value: float
    z: float
    level: str        
    method: str = "robust_z"

class RollingMAD:
    """
    Rolling robust z-scores via median & MAD with guardrails:
      - mad_floor: avoids huge z on flat series
      - min_history: skip alerts until we have enough context
      - cooldown_s: per-metric quiet period after an alert
    """
    def __init__(self, maxlen: int = 120, warn_z: float = 3.0, crit_z: float = 5.0,
                 cooldown_s: int = 60, mad_floor: float = 1e-3, min_history: int = 30):
        self.maxlen = maxlen
        self.warn_z = warn_z
        self.crit_z = crit_z
        self.cooldown_s = cooldown_s
        self.mad_floor = mad_floor
        self.min_history = min_history
        self.windows: Dict[str, Deque[float]] = {}
        self.last_emit_unix: Dict[str, float] = {}

    def _robust_z(self, values: Deque[float], x: float) -> float:
        if len(values) < self.min_history:
            return 0.0
        med = stats.median(values)
        mad = stats.median(abs(v - med) for v in values)
        mad = max(mad, self.mad_floor)  
        return abs(x - med) / (1.4826 * mad)

    def update(self, ts: str, metric: str, value: float) -> Optional[AnomalyEvent]:
        win = self.windows.setdefault(metric, deque(maxlen=self.maxlen))
        z = self._robust_z(win, value)
        win.append(value)

        now = time.time()
        last = self.last_emit_unix.get(metric, 0.0)
        if now - last < self.cooldown_s:
            return None

        level = "crit" if z >= self.crit_z else ("warn" if z >= self.warn_z else None)
        if level:
            self.last_emit_unix[metric] = now
            return AnomalyEvent(ts=ts, metric=metric, value=float(value), z=float(z), level=level)
        return None


def collection_loop(interval_seconds: float = 5.0, disk_mount: str = "C:\\"):
    det = RollingMAD(  
        maxlen=120, warn_z=3.0, crit_z=5.0,
        cooldown_s=60, mad_floor=1e-3, min_history=30
    )

    anom_out = open("anomalies.ndjson", "a", buffering=1, encoding="utf-8")
    try:
        while True:
            ts = now_utc_iso()

            usage_cpu = psutil.cpu_percent(interval=0.1)
            vm = psutil.virtual_memory()
            stats_cpu = psutil.cpu_stats()._asdict()
            du = psutil.disk_usage(disk_mount)
            usage_network = {k: v._asdict() for k, v in psutil.net_io_counters(pernic=True).items()}

            metrics = {
                "ts": ts,
                "cpu_percent": float(usage_cpu),
                "memory": vm._asdict(),
                "cpu_stats": stats_cpu,
                "disk_usage": du._asdict(),
                "network": usage_network,
            }

          
            cpu_ev = det.update(ts, "cpu_percent", float(usage_cpu))
            mem_ev = det.update(ts, "mem_percent", float(vm.percent))
            for ev in (cpu_ev, mem_ev):
                if ev:
                    line = json.dumps(ev.__dict__, separators=(",", ":"))
                    print(line)               
                    anom_out.write(line + "\n") 

            print(json.dumps(metrics, indent=2))
            time.sleep(interval_seconds)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            anom_out.close()
        except Exception:
            pass

def main():
    collection_loop()

if __name__ == "__main__":
    main()
