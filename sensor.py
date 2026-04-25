import psutil
import time
import json
import os
from tempfile import NamedTemporaryFile

# ---------------- CONFIG ----------------
CARBON_INTENSITY = 700       # gCO2 per kWh
SAMPLE_INTERVAL = 1.0        # seconds
OUTPUT_FILE = "telemetry.json"
EMA_ALPHA = 0.3              # smoothing factor
# --------------------------------------


def ema(prev, current, alpha=EMA_ALPHA):
    if prev is None:
        return current
    return alpha * current + (1 - alpha) * prev


def get_cpu_tdp():
    cores = psutil.cpu_count(logical=False) or 4
    return 15 + cores * 5     # conservative laptop estimate


def estimate_system_power():
    cpu_util = psutil.cpu_percent(interval=None) / 100.0
    freq = psutil.cpu_freq()

    freq_ratio = 1.0
    if freq and freq.max and freq.max > 0:
        freq_ratio = freq.current / freq.max

    TDP = get_cpu_tdp()
    P_idle = 0.2 * TDP
    P_dynamic = (TDP - P_idle) * cpu_util * (freq_ratio ** 2)

    return P_idle + P_dynamic


def get_total_cpu_time():
    return sum(psutil.cpu_times())


def collect_process_cpu_times():
    proc = {}
    for p in psutil.process_iter(['pid', 'name', 'cpu_times']):
        try:
            proc[p.pid] = {
                "name": p.info['name'],
                "cpu_time": sum(p.info['cpu_times'])
            }
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return proc


def atomic_write(data, filename):
    with NamedTemporaryFile("w", delete=False) as tf:
        json.dump(data, tf, indent=2)
        tempname = tf.name
    os.replace(tempname, filename)


# ---------------- STATE ----------------
prev_proc = collect_process_cpu_times()
prev_total_cpu = get_total_cpu_time()

ema_system_power = None
ema_process_power = {}

energy_wh = 0.0
process_energy = {}

last_time = time.time()

# ---------------- MAIN LOOP ----------------
while True:
    time.sleep(SAMPLE_INTERVAL)

    # --- Time delta ---
    now = time.time()
    dt = now - last_time
    last_time = now

    # --- System power (EMA smoothed) ---
    raw_power = estimate_system_power()
    ema_system_power = ema(ema_system_power, raw_power)
    system_power_w = ema_system_power

    # --- Energy accumulation ---
    energy_wh += system_power_w * dt / 3600

    # --- CPU deltas ---
    total_cpu_now = get_total_cpu_time()
    delta_total_cpu = total_cpu_now - prev_total_cpu
    current_proc = collect_process_cpu_times()

    aggregated = {}

    for pid, info in current_proc.items():
        prev_time = prev_proc.get(pid, {}).get("cpu_time", info["cpu_time"])
        delta_cpu = info["cpu_time"] - prev_time

        if delta_cpu <= 0 or delta_total_cpu <= 0:
            continue

        share = delta_cpu / delta_total_cpu
        proc_power = system_power_w * share

        name = info["name"] or "unknown"

        # EMA per process (by name)
        prev_ema = ema_process_power.get(name)
        proc_power = ema(prev_ema, proc_power)
        ema_process_power[name] = proc_power

        aggregated.setdefault(name, 0.0)
        aggregated[name] += proc_power

        process_energy.setdefault(name, 0.0)
        process_energy[name] += proc_power * dt / 3600

    # --- Output formatting ---
    processes = []
    for name, power in aggregated.items():
        processes.append({
            "name": name,
            "power_w": round(power, 3),
            "energy_wh": round(process_energy.get(name, 0.0), 6),
            "co2_gps": round((power / 1000) * CARBON_INTENSITY / 3600, 6)
        })

    processes.sort(key=lambda x: x["power_w"], reverse=True)

    payload = {
        "timestamp": now,
        "system": {
            "power_w": round(system_power_w, 2),
            "energy_wh": round(energy_wh, 6),
            "co2_gps": round((system_power_w / 1000) * CARBON_INTENSITY / 3600, 6)
        },
        "processes": processes[:10]
    }

    atomic_write(payload, OUTPUT_FILE)

    prev_proc = current_proc
    prev_total_cpu = total_cpu_now
