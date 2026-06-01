"""
hardware.py – GPU/VRAM/RAM/CPU-Erkennung und Tier-Bestimmung.

Unterstützt NVIDIA (pynvml), Apple Silicon (sysctl) und CPU-Only-Fallback.
AMD/ROCm: Fallback auf CPU-Only, bis rocm-smi integriert wird.
"""

from __future__ import annotations

import platform
import subprocess
from dataclasses import dataclass, field


@dataclass
class HardwareInfo:
    gpu_vendor: str = "none"       # "nvidia" | "apple" | "amd" | "none"
    gpu_name: str = ""
    vram_total_mb: int = 0
    vram_free_mb: int = 0
    ram_total_mb: int = 0
    ram_available_mb: int = 0
    cpu_cores: int = 1
    cpu_name: str = ""
    tier: str = "low"              # "low" | "mid" | "high"
    warnings: list[str] = field(default_factory=list)


def _detect_nvidia() -> tuple[str, int, int] | None:
    """Gibt (gpu_name, vram_total_mb, vram_free_mb) zurück oder None."""
    try:
        import pynvml
        pynvml.nvmlInit()
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        name = pynvml.nvmlDeviceGetName(handle)
        if isinstance(name, bytes):
            name = name.decode()
        mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
        pynvml.nvmlShutdown()
        return name, mem.total // (1024 * 1024), mem.free // (1024 * 1024)
    except Exception:
        return None


def _detect_apple_silicon() -> tuple[str, int, int] | None:
    """Gibt (chip_name, unified_memory_mb, unified_memory_mb) zurück oder None."""
    if platform.system() != "Darwin":
        return None
    try:
        chip = subprocess.check_output(
            ["sysctl", "-n", "machdep.cpu.brand_string"], text=True
        ).strip()
        if "Apple" not in chip:
            return None
        mem_bytes = int(
            subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip()
        )
        mem_mb = mem_bytes // (1024 * 1024)
        # Bei Apple Silicon = Unified Memory; als VRAM verwenden
        return chip, mem_mb, mem_mb
    except Exception:
        return None


def _determine_tier(vram_mb: int) -> str:
    # Schwelle bei 7.5 GB statt exakt 8 GB, um Karten mit nominell
    # 8 GB (z. B. RTX 5060 Ti mit 8151 MB) korrekt als Mid einzustufen.
    vram_gb = vram_mb / 1024
    if vram_gb >= 24:
        return "high"
    if vram_gb >= 7.5:
        return "mid"
    return "low"


def get_hardware_info() -> HardwareInfo:
    """Ermittelt Hardware und gibt ein HardwareInfo-Objekt zurück."""
    import psutil

    info = HardwareInfo()

    # RAM / CPU
    vm = psutil.virtual_memory()
    info.ram_total_mb = vm.total // (1024 * 1024)
    info.ram_available_mb = vm.available // (1024 * 1024)
    info.cpu_cores = psutil.cpu_count(logical=False) or psutil.cpu_count() or 1
    info.cpu_name = platform.processor() or "Unbekannt"

    # GPU-Erkennung: NVIDIA → Apple → Fallback
    nvidia = _detect_nvidia()
    if nvidia:
        info.gpu_vendor = "nvidia"
        info.gpu_name, info.vram_total_mb, info.vram_free_mb = nvidia
    else:
        apple = _detect_apple_silicon()
        if apple:
            info.gpu_vendor = "apple"
            info.gpu_name, info.vram_total_mb, info.vram_free_mb = apple
        else:
            info.gpu_vendor = "none"
            info.gpu_name = "Keine dedizierte GPU erkannt"
            info.warnings.append(
                "Keine GPU gefunden – Inferenz läuft auf CPU (langsam)."
            )

    info.tier = _determine_tier(info.vram_total_mb)

    # Warnungen
    vram_gb = info.vram_total_mb / 1024
    if info.tier == "mid" and vram_gb < 10:
        info.warnings.append(
            "VRAM knapp für Mid-Tier – KV-Cache könnte auf RAM ausgelagert werden."
        )

    return info
