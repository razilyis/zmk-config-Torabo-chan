"""Build all Torabo-chan targets in one initialized west workspace."""
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]


def build(workspace, keymap, output, target):
    name = target["artifact-name"]
    shield = target["shield"]
    directory = workspace / name
    cmd = ["west", "build", "-p", "always", "-s", str((workspace / "zmk/app").resolve()), "-d", str(directory),
           "-b", target["board"]]
    if target.get("snippet"):
        cmd.extend(["-S", target["snippet"]])
    cmd.extend(["--", f"-DZMK_CONFIG={workspace / 'config'}",
                f"-DZMK_EXTRA_MODULES={ROOT}", f"-DSHIELD={shield}"])
    reset = shield == "settings_reset"
    if not reset:
        cmd.append(f"-DKEYMAP_FILE={keymap}")
    cmd.extend(shlex.split(target.get("cmake-args", "")))
    subprocess.run(cmd, cwd=workspace, check=True)

    zephyr = directory / "zephyr"
    config = set((zephyr / ".config").read_text().splitlines())
    diagnostic = name == "torabo-chan-diagnostics"
    expected = {"ZMK_SETTINGS_RESET_ON_START": reset, "TORABO_DIAGNOSTICS": diagnostic,
                "ZW3021": not reset, "ZW3021_BLE_RPC": not reset,
                "ZW3021_BLE_RPC_ACTIVE_PROFILE": not reset, "ZW3021_SERIAL_RPC": not reset}
    for option, enabled in expected.items():
        if (f"CONFIG_{option}=y" in config) != enabled:
            raise RuntimeError(f"{name}: unexpected CONFIG_{option}")
    if not reset and "CONFIG_BT_EXT_ADV_MAX_ADV_SET=2" not in config:
        raise RuntimeError(f"{name}: expected two advertising sets")
    if not reset and not diagnostic:
        shutil.copyfile(zephyr / ".config", output / "build.config.txt")
        shutil.copyfile(zephyr / "zephyr.dts", output / "build.dts.txt")
    shutil.copyfile(zephyr / "zmk.uf2", output / (name + ".uf2"))


if __name__ == "__main__":
    workspace, keymap, output = [Path(arg).resolve() for arg in sys.argv[1:]]
    output.mkdir(parents=True, exist_ok=True)
    for target in yaml.safe_load((ROOT / "build.yaml").read_text())["include"]:
        build(workspace, keymap, output, target)
