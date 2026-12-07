#!/usr/bin/env python3
"""
Record Bluetooth 6.0 Channel Sounding PBR I/Q + Quality measurements from
Seeed XIAO nRF54L15 into CSV files matching the exact Zenodo 17347695 schema:
  https://zenodo.org/records/17347695

Each CSV row = 1 CS procedure (~160 Mode-2 PBR steps, comma-separated).
Each step = 8 semicolon-separated integers:
  initiator_quality;reflector_quality;channel;antenna;initiator_I;initiator_Q;reflector_I;reflector_Q

Example usage (using NCS toolchain Python which already includes pyserial):
  /opt/nordic/ncs/toolchains/ccc010f809/opt/python@3.12/bin/python3.12 collect_iq_dataset.py \
      --distance 1.0 --scenario LOS --samples 50
"""

import argparse
import csv
import datetime as dt
import glob
import os
import re
import statistics
import sys

try:
    import serial
except ImportError:
    print(
        "Error: pyserial is not installed in this Python interpreter.\n"
        "Run with your nRF Connect SDK Python instead:\n"
        "  /opt/nordic/ncs/toolchains/ccc010f809/opt/python@3.12/bin/python3.12 collect_iq_dataset.py ...",
        file=sys.stderr,
    )
    sys.exit(1)

STEP_RE = re.compile(r"^[0-3];[0-3];\d+;\d+;-?\d+;-?\d+;-?\d+;-?\d+$")
DIST_RE = re.compile(
    r"\[DIST\]\s+seq=(\d+)\s+steps=(\d+)\s+IFFT=([0-9.nanNAN]+)m\s+Phase=([0-9.nanNAN]+)m"
)


def autodetect_port() -> str:
    candidates = sorted(glob.glob("/dev/cu.usbmodem*"))
    if not candidates:
        raise RuntimeError(
            "No /dev/cu.usbmodem* port found. Plug in the Initiator XIAO nRF54L15 or pass --port."
        )
    if len(candidates) > 1:
        print(f"[INFO] Multiple USB modem ports found {candidates}; using {candidates[0]}")
    return candidates[0]


def parse_and_validate_iq_row(raw_payload: str, min_steps: int):
    steps = [s.strip() for s in raw_payload.strip().split(",") if s.strip()]
    if len(steps) < min_steps:
        return None, f"too few steps ({len(steps)} < {min_steps})"
    hq_count = 0
    channels = set()
    for step in steps:
        if not STEP_RE.match(step):
            return None, f"malformed step token: {step[:32]!r}"
        parts = step.split(";")
        iq_init, iq_refl, ch = int(parts[0]), int(parts[1]), int(parts[2])
        if iq_init == 0 and iq_refl == 0:
            hq_count += 1
        channels.add(ch)
    return (",".join(steps), len(steps), hq_count, len(channels)), None


def append_mapping_entry(
    mapping_path: str,
    csv_rel_path: str,
    scenario: str,
    true_distance_m: float | None,
    num_rows: int,
    ifft_vals: list[float],
    phase_vals: list[float],
) -> None:
    os.makedirs(os.path.dirname(mapping_path) or ".", exist_ok=True)
    file_exists = os.path.exists(mapping_path)
    mean_ifft = f"{statistics.mean(ifft_vals):.4f}" if ifft_vals else ""
    mean_phase = f"{statistics.mean(phase_vals):.4f}" if phase_vals else ""
    dist_str = f"{true_distance_m:.3f}" if true_distance_m is not None else ""

    with open(mapping_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(
                [
                    "file",
                    "scenario",
                    "true_distance_m",
                    "num_measurements",
                    "mean_ifft_m",
                    "mean_phase_slope_m",
                    "recorded_at",
                ]
            )
        writer.writerow(
            [
                csv_rel_path,
                scenario,
                dist_str,
                num_rows,
                mean_ifft,
                mean_phase,
                dt.datetime.now().isoformat(timespec="seconds"),
            ]
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Capture Zenodo 17347695-compatible BLE Channel Sounding I/Q CSV datasets."
    )
    parser.add_argument("--port", "-p", help="Serial port (auto-detects /dev/cu.usbmodem* if omitted)")
    parser.add_argument("--baud", "-b", type=int, default=115200, help="Baud rate (default: 115200)")
    parser.add_argument(
        "--samples", "-n", type=int, default=20, help="Number of CS procedure rows to record (default: 20)"
    )
    parser.add_argument(
        "--distance", "-d", type=float, default=None, help="Ground-truth distance in meters (e.g. 1.5)"
    )
    parser.add_argument(
        "--scenario", "-s", default="LOS", help="Scenario folder/tag, e.g. LOS, NLOS, orient_45 (default: LOS)"
    )
    parser.add_argument(
        "--output", "-o", default=None, help="Explicit output CSV path (overrides automatic dataset/<scenario>/... path)"
    )
    parser.add_argument(
        "--min-steps", type=int, default=72, help="Minimum valid Mode-2 PBR steps required per row (default: 72)"
    )
    args = parser.parse_args()

    port = args.port or autodetect_port()

    if args.output:
        out_path = args.output
    else:
        ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        dist_tag = f"{args.distance:.2f}m" if args.distance is not None else "unlabeled"
        out_path = os.path.join("dataset", args.scenario, f"cs_iq_{dist_tag}_{ts}.csv")

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    mapping_path = os.path.join("dataset", "mapping.csv")

    print(f"[INFO] Opening {port} @ {args.baud} baud")
    print(f"[INFO] Saving {args.samples} measurements to: {out_path}")
    print("       (Note: disconnect VS Code Serial Monitor first if the port is busy)\n")

    last_ifft = None
    last_phase = None
    ifft_history: list[float] = []
    phase_history: list[float] = []
    recorded = 0

    try:
        with serial.Serial(port, args.baud, timeout=1.0) as ser, open(
            out_path, "w", encoding="utf-8"
        ) as out_f:
            while recorded < args.samples:
                raw_line = ser.readline()
                if not raw_line:
                    continue
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line:
                    continue

                if "IQ_CSV:" in line:
                    # Extract everything after IQ_CSV: in case any prefix preceded it
                    payload = line.split("IQ_CSV:", 1)[1]
                    parsed, err = parse_and_validate_iq_row(payload, args.min_steps)
                    if err:
                        print(f"[SKIP] Ignored incomplete/corrupted IQ_CSV row: {err}")
                        continue

                    clean_row, n_steps, n_hq, n_ch = parsed
                    out_f.write(clean_row + "\n")
                    out_f.flush()
                    recorded += 1

                    dist_info = ""
                    if last_ifft is not None and last_phase is not None:
                        dist_info = f" | IFFT={last_ifft:.2f}m Phase={last_phase:.2f}m"
                        if args.distance is not None:
                            err_m = last_ifft - args.distance
                            dist_info += f" (IFFT err={err_m:+.2f}m)"

                    print(
                        f"[{recorded:3d}/{args.samples}] steps={n_steps} "
                        f"(HQ={n_hq}/{n_steps}, ch={n_ch}/72){dist_info}"
                    )
                else:
                    m = DIST_RE.search(line)
                    if m:
                        try:
                            v_ifft = float(m.group(3))
                            v_phase = float(m.group(4))
                            if v_ifft == v_ifft:  # not NaN
                                last_ifft = v_ifft
                                ifft_history.append(v_ifft)
                            if v_phase == v_phase:
                                last_phase = v_phase
                                phase_history.append(v_phase)
                        except ValueError:
                            pass
                    else:
                        print(f"  [BOARD] {line}")
    except serial.SerialException as exc:
        print(f"\n[ERROR] Could not open {port}: {exc}", file=sys.stderr)
        print("Close any open VS Code Serial Monitor on that port and try again.", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print(f"\n[INTERRUPTED] Stopped early with {recorded} measurements saved.")

    if recorded > 0:
        append_mapping_entry(
            mapping_path=mapping_path,
            csv_rel_path=out_path,
            scenario=args.scenario,
            true_distance_m=args.distance,
            num_rows=recorded,
            ifft_vals=ifft_history,
            phase_vals=phase_history,
        )
        print(f"\n[DONE] Saved {recorded} Zenodo-format I/Q rows to {out_path}")
        print(f"[DONE] Logged metadata entry in {mapping_path}")
        if ifft_history:
            print(
                f"[STATS] On-chip IFFT mean={statistics.mean(ifft_history):.2f}m "
                f"median={statistics.median(ifft_history):.2f}m"
            )


if __name__ == "__main__":
    main()
