"""Build bounded, attributed derivatives of two public simulated datasets.

The inputs are local files. No downloads or patient records are accepted. The
fixed hashes identify the reviewed source versions. Ultrasound reconstruction
requires numpy, scipy and h5py in the separate build environment.
"""
import argparse
import hashlib
from pathlib import Path
import struct

FECG_HEADER_SHA = "5bc735173d4e0d7d4f929b92a930e77560668b92103bbb1801811ca97bac59d2"
FECG_DATA_SHA = "921ada12cae75f06c95ee37838c49a48d6e5d99de7300c8fd571223a99cd28fe"
ULTRASOUND_SHA = "3ebe82034346e349c67d965d219fbf282cab3a7893e209d6e669b7bddfaaa171"


def checked(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Source checksum mismatch: " + path.name)
    return data


def fetal_ecg(header, signal):
    text = checked(header, FECG_HEADER_SHA).decode("ascii").splitlines()
    if text[0].split()[1:] != ["34", "250", "75000"] or any(
        line.split()[1:3] != ["16", "3000(0)/nu"] for line in text[1:35]
    ):
        raise ValueError("Unexpected FECGSYNDB header")
    data = checked(signal, FECG_DATA_SHA)
    if len(data) != 75000 * 34 * 2:
        raise ValueError("Unexpected FECGSYNDB signal length")
    # Two abdominal projections of the fetal component, first five seconds.
    result = bytearray()
    for frame in range(1250):
        for value in struct.unpack_from("<hh", data, frame * 34 * 2):
            result.extend(struct.pack("<f", value / 3000))
    return bytes(result)


def ultrasound(path):
    checked(path, ULTRASOUND_SHA)
    import h5py
    import numpy as np
    from scipy.signal import hilbert

    with h5py.File(path, "r") as f:
        raw = f["data/raw_data"][0, :, :, :, 0].astype(np.float64)
        scan = f["scan"]
        geometry = scan["probe_geometry"][()][:, [0, 2]].astype(np.float64)
        delays = scan["t0_delays"][()].astype(np.float64)
        active = scan["tx_apodizations"][()] > 0
        initial = scan["initial_times"][()].astype(np.float64)
        rate, speed = float(scan["sampling_frequency"][()]), float(scan["sound_speed"][()])
        pulse = scan["waveforms_two_way/waveform_000"][()]
    if raw.shape != (3, 2048, 80) or rate != 12_500_000 or speed != 1540:
        raise ValueError("Unexpected ultrasound geometry")
    # Coherent delay-and-sum with a rectangular receive aperture. The source
    # stores its pulse at 250 MHz. No lens correction is applied.
    pulse_peak = 2 * int(np.argmax(pulse)) / 250_000_000
    analytic = hilbert(raw, axis=1)
    x = np.arange(-70, 71, dtype=np.float64) * .0005
    z = np.arange(10, 191, dtype=np.float64) * .0005
    xx, zz = np.meshgrid(x, z)
    points = np.column_stack((xx.ravel(), zz.ravel()))
    envelope = np.zeros(len(points), dtype=np.float64)
    elements = np.arange(80)[None, :]
    for start in range(0, len(points), 256):
        p = points[start:start + 256]
        travel = np.linalg.norm(p[:, None, :] - geometry[None, :, :], axis=2) / speed
        aperture = np.abs(p[:, None, 0] - geometry[None, :, 0]) <= p[:, None, 1] / 3
        summed = np.zeros(len(p), dtype=np.complex128)
        for tx in range(3):
            tx_time = np.min(np.where(active[tx], travel + delays[tx], np.inf), axis=1)
            index = (tx_time[:, None] + travel + pulse_peak - initial[tx]) * rate
            lower = np.floor(index).astype(np.int64)
            valid = (lower >= 0) & (lower < raw.shape[1] - 1) & aperture
            lower = np.clip(lower, 0, raw.shape[1] - 2)
            fraction = index - lower
            values = analytic[tx, lower, elements] * (1 - fraction) + analytic[tx, lower + 1, elements] * fraction
            summed += np.sum(np.where(valid, values, 0), axis=1)
        envelope[start:start + len(p)] = np.abs(summed)
    if not np.all(np.isfinite(envelope)) or envelope.max() <= 0:
        raise ValueError("Invalid reconstructed envelope")
    # Display intensity is relative, log-compressed over 50 dB.
    db = 20 * np.log10(np.maximum(envelope / envelope.max(), 1e-12))
    image = np.rint(np.clip((db + 50) / 50, 0, 1) * 4095).astype("<u2")
    return image.tobytes()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fecg-header", type=Path, required=True)
    parser.add_argument("--fecg-data", type=Path, required=True)
    parser.add_argument("--ultrasound", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    outputs = {
        "fecgsyn-abdominal.f32le": fetal_ecg(args.fecg_header, args.fecg_data),
        "cirs-ultrasound.u16le": ultrasound(args.ultrasound),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in outputs.items():
        (args.output / name).write_bytes(data)
        print(name, len(data), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
