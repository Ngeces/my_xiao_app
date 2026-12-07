# Bluetooth 6.0 Channel Sounding & I/Q Dataset Collector — Seeed XIAO nRF54L15

Bluetooth Low Energy (BLE 6.0) **Channel Sounding (Phase-Based Ranging / PBR)** firmware and Python I/Q dataset recorder for the **Seeed Studio XIAO nRF54L15**, built on **nRF Connect SDK v3.4.0** (Zephyr v4.4.0).

This repository outputs both real-time physical distance estimates (`IFFT` and `Phase Slope`) and raw per-step **I/Q + Tone Quality** measurements in the exact CSV format of the [Zenodo 17347695 (*Bluetooth Channel Sounding IQ Dataset Across Diverse Scenarios*)](https://zenodo.org/records/17347695) benchmark dataset.

---

## Repository Structure

| Path                                | Description                                                                                                                                                                                                           |
| ----------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `channel_sounding_ras_initiator/` | BLE 6.0 Channel Sounding Initiator (RAS Ranging Requestor) configured for **Pure PBR Mode 2** (`channel_map_repetition = 3`, ~160 steps across 72 channels) with live `[DIST]` and `IQ_CSV:` UART output. |
| `collect_iq_dataset.py`           | Python serial recorder that captures `IQ_CSV:` lines into Zenodo 17347695-compatible `.csv` files and logs ground-truth labels in `dataset/mapping.csv`.                                                        |
| `src/main.c`, `prj.conf`        | Simple standalone BLE GATT peripheral test app (`XIAO-TEST`).                                                                                                                                                       |

---

## Requirements

### Hardware

- **2× Seeed Studio XIAO nRF54L15** boards:
  - **Board #1 (Reflector):** Runs the Nordic `channel_sounding_ras_reflector` sample (adapted for XIAO nRF54L15 RF antenna switch).
  - **Board #2 (Initiator):** Runs `channel_sounding_ras_initiator/` from this repository and connects via USB-C to your computer for serial data capture.
- USB-C data cables.

### Software

- **nRF Connect SDK v3.4.0** (`west` + Zephyr SDK toolchain)
- **OpenOCD 0.12.0+** (used by `west flash` over the XIAO's onboard CMSIS-DAPv2 interface; disconnect other XIAO boards while flashing since OpenOCD does not filter CMSIS-DAP serials by `--dev-id`)
- **Python 3.10+** with `pyserial` (already pre-installed in the nRF Connect SDK toolchain Python)

> **Note on XIAO nRF54L15 OpenOCD RRAM flashing:** Both `CMakeLists.txt` files include an `app_set_runner_args` post-load hook (`mww 0x5004b008 1`) that commits the nRF54L15 RRAM controller's 16-byte write buffer before OpenOCD resets the MCU, preventing boot-time `BusFault` crashes caused by uncommitted trailing `.data` bytes.

---

## 1. Build & Flash the Channel Sounding Firmware

Open an **nRF Connect SDK terminal** (or export your NCS toolchain paths on macOS/Linux):

```bash
# Example environment setup on macOS (adjust toolchain hash if different)
TC=/opt/nordic/ncs/toolchains/ccc010f809
export PATH="$TC/bin:$TC/opt/bin:$TC/opt/nanopb/generator-bin:$TC/nrfutil/bin:$TC/opt/zephyr-sdk/gnu/arm-zephyr-eabi/bin:/opt/homebrew/bin:$PATH"
export ZEPHYR_TOOLCHAIN_VARIANT=zephyr/gnu
export ZEPHYR_SDK_INSTALL_DIR="$TC/opt/zephyr-sdk"
export ZEPHYR_BASE=/opt/nordic/ncs/v3.4.0/zephyr
```

### Step A — Flash Board #1 (Reflector)

Connect **only** the Reflector XIAO nRF54L15 board and flash the RAS Reflector firmware (e.g., from your `Seeed-Xiao-nRF54L15` workspace or Nordic's `ras_reflector` sample with `GPIO2.3 = HIGH`, `GPIO2.5 = LOW` for the onboard antenna):

```bash
west build -b xiao_nrf54l15/nrf54l15/cpuapp Seeed-Xiao-nRF54L15/bluetooth/channel_sounding_ras_reflector -d build_reflector
west flash -d build_reflector
```

Once flashed, keep the Reflector board powered on (via a USB power adapter, power bank, or second computer).

### Step B — Build & Flash Board #2 (Initiator)

Connect **only** the Initiator XIAO nRF54L15 board to your computer, then build and flash `channel_sounding_ras_initiator`:

```bash
cd channel_sounding_ras_initiator
west build --pristine -b xiao_nrf54l15/nrf54l15/cpuapp
west flash
```

---

## 2. View Live Distance & Serial Output

Open a serial monitor on the Initiator's USB port at **115200 baud** (for example, VS Code Serial Monitor or `screen /dev/cu.usbmodem* 115200`) and press the **Reset** button on the Initiator board.

Once connected to the Reflector, the Initiator LED turns on and streams ~2.5 measurements/second:

```text
[DIST] seq=42 steps=160 IFFT=1.04m Phase=1.18m (raw_ifft=1.04m raw_phase=1.21m)
IQ_CSV:0;0;30;0;-127;128;199;16,0;0;67;0;-150;-110;-92;178,...
```

- **`IFFT`**: 5-sample median-filtered IFFT distance in meters (**recommended primary indoor estimator** — resolves the first-arriving line-of-sight peak in multipath rooms).
- **`Phase`**: 5-sample median-filtered phase-slope distance in meters.
- **`IQ_CSV:`**: Full per-step PBR I/Q and tone-quality payload for the procedure.

---

## 3. Record Zenodo-Compatible I/Q Datasets (`collect_iq_dataset.py`)

> **Important:** Close or click **Stop Monitoring / Disconnect** in VS Code's Serial Monitor first so the USB serial port (`/dev/cu.usbmodem*`) is not busy.

From the repository root (`my_xiao_app/`), run `collect_iq_dataset.py`:

```bash
# Using the nRF Connect SDK Python (includes pyserial out of the box):
/opt/nordic/ncs/toolchains/ccc010f809/opt/python@3.12/bin/python3.12 collect_iq_dataset.py \
    --distance 1.0 \
    --scenario LOS \
    --samples 50
```

Or if `pyserial` is installed in your active Python environment (`pip install pyserial`):

```bash
python3 collect_iq_dataset.py --distance 2.5 --scenario NLOS --samples 100
```

### CLI Options

| Flag                   | Default    | Description                                                                                                                 |
| ---------------------- | ---------- | --------------------------------------------------------------------------------------------------------------------------- |
| `--distance`, `-d` | `None`   | Ground-truth distance in meters (e.g. `1.0`, `2.5`), logged to `dataset/mapping.csv` and used in the output filename. |
| `--scenario`, `-s` | `LOS`    | Scenario subfolder/label (e.g. `LOS`, `NLOS`, `orient_45`).                                                           |
| `--samples`, `-n`  | `20`     | Number of CS procedures (CSV rows) to capture.                                                                              |
| `--output`, `-o`   | Auto       | Explicit output CSV path (overrides `dataset/<scenario>/cs_iq_<dist>_<timestamp>.csv`).                                   |
| `--port`, `-p`     | Auto       | Serial port path (auto-detects `/dev/cu.usbmodem*` on macOS if omitted).                                                  |
| `--baud`, `-b`     | `115200` | UART baud rate.                                                                                                             |
| `--min-steps`        | `72`     | Minimum valid PBR steps required to accept a row.                                                                           |

### Output CSV Format (Zenodo 17347695 Schema)

- **Generated dataset file:** `dataset/<scenario>/cs_iq_<distance>_<timestamp>.csv`
  - **No header row** (drop-in compatible with Zenodo 17347695 loaders).
  - **1 row = 1 Channel Sounding procedure** (~160 comma-separated Mode-2 PBR steps across BLE CS channels `2..76`).
  - **Each step = 8 semicolon-separated integers:**
    ```text
    initiator_quality;reflector_quality;channel;antenna;initiator_I;initiator_Q;reflector_I;reflector_Q
    ```

    - `initiator_quality` / `reflector_quality`: Tone Quality Indicator (`0` = High, `1` = Medium, `2` = Low, `3` = Unavailable)
    - `channel`: Physical BLE Channel Sounding channel index (`2`–`76`, 72 valid channels)
    - `antenna`: Antenna path index (`0` for single-antenna XIAO nRF54L15)
    - `initiator_I`, `initiator_Q`, `reflector_I`, `reflector_Q`: Signed 12-bit Phase Correction Term (PCT) I/Q samples (`[-2048, 2047]`)
- **Ground-truth index file:** `dataset/mapping.csv`
  - Appends one metadata row per recording session (`file,scenario,true_distance_m,num_measurements,mean_ifft_m,mean_phase_slope_m,recorded_at`).

---

## 4. (Optional) Build & Test the Basic BLE GATT App

To build and flash the root `XIAO-TEST` GATT server (`src/main.c`) instead:

```bash
cd /Users/emmanuelcs/zephyr-projects/my_xiao_app
west build --pristine -b xiao_nrf54l15/nrf54l15/cpuapp
west flash
```

Scan for **`XIAO-TEST`** using the **nRF Connect for Mobile** app to read (`"Hello from XIAO!"`) or write UTF-8 strings to its custom 128-bit GATT characteristic.
