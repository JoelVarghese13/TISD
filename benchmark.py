import time
import subprocess
import requests
import os
import sys

API                  = "http://localhost:3000/api/telemetry"
WAIT_SECONDS_AFTER_RUN = 2


# ---------------- UTILS ----------------

def wait_for_backend(retries=15, delay=1):
    """
    Wait until Node.js backend is reachable.
    """
    for _ in range(retries):
        try:
            r = requests.get(API, timeout=2)
            if r.status_code == 200:
                return
        except requests.exceptions.RequestException:
            print("Waiting for backend...")
            time.sleep(delay)
    raise RuntimeError("Backend not reachable at http://localhost:3000")


def snapshot_energy():
    """
    Read system accumulated energy (Wh).
    """
    r    = requests.get(API, timeout=2)
    data = r.json()
    return data["system"]["energy_wh"]


def verify_file(path):
    """
    Ensure benchmark target exists.
    """
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Required file not found: {path}")


# ---------------- BENCHMARK ----------------

def run_algorithm(script_name, label):
    verify_file(script_name)

    print(f"\nRunning {label} ({script_name})")

    energy_before = snapshot_energy()

    result = subprocess.run(
        ["python", script_name],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        shell=False
    )

    if result.returncode != 0:
        raise RuntimeError(f"{label} failed to execute")

    # Wait for sensor.py to complete its next sample cycle
    # before taking the after-snapshot.
    time.sleep(WAIT_SECONDS_AFTER_RUN)

    energy_after = snapshot_energy()
    energy_used  = energy_after - energy_before

    print(f"{label} energy: {energy_used:.6f} Wh")
    return energy_used


# ---------------- MAIN ----------------

if __name__ == "__main__":
    print("=== GreenStack Algorithm Energy Benchmark ===")
    print("CPU: Intel Core i3-1115G4 | TDP: 15W | Carbon intensity: 716 g/kWh")

    wait_for_backend()

    try:
        energy_a = run_algorithm("algo_a.py", "Algorithm A")
        energy_b = run_algorithm("algo_b.py", "Algorithm B")
    except Exception as e:
        print(f"\nERROR: {e}")
        sys.exit(1)

    if energy_a <= 0 or energy_b <= 0:
        print("\nWARNING: Non-positive energy detected. Increase workload size.")
        sys.exit(1)

    ratio    = energy_b / energy_a
    saving   = (1 - ratio) * 100

    print("\n=== RESULT ===")
    print(f"Algorithm A energy: {energy_a:.6f} Wh")
    print(f"Algorithm B energy: {energy_b:.6f} Wh")
    print(f"Energy ratio (B / A): {ratio:.4f}x")
    print(f"Algorithm B is {saving:.1f}% more energy efficient than Algorithm A")