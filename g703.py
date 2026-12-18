# SPDX-License-Identifier: GPL-2.0-or-later
"""读写 Logitech G703 HERO 的板载配置（回报率、DPI）。传输、扇区读写和 CRC 由 Solaar 提供。"""
import argparse
import sys
from pathlib import Path
from unittest.mock import MagicMock

HERE = Path(__file__).resolve().parent
LAST = HERE / "last.hex"  # 每次写入前的配置，供 restore 使用
for m in ("gi", "gi.repository", "gi.repository.GLib"):  # Solaar 的界面依赖，命令行用不到
    sys.modules[m] = MagicMock()
sys.path.insert(0, str(HERE / ".deps/solaar/lib"))

from logitech_receiver import common  # noqa: E402
from logitech_receiver.hidpp20 import OnboardProfiles  # noqa: E402
from logitech_receiver.hidpp20_constants import SupportedFeature  # noqa: E402
from solaar import cli  # noqa: E402

SIZE = 255
RATES = {1000: 1, 500: 2, 250: 4, 125: 8}  # Hz -> 上报间隔 ms


def crc(body):
    return common.int2bytes(common.crc16(body), 2)


def valid(data):
    return len(data) == SIZE and crc(data[:-2]) == data[-2:]


def request(dev, function, *params):
    reply = dev.feature_request(SupportedFeature.ONBOARD_PROFILES, function, *params)
    if reply is None:
        sys.exit("鼠标没有响应，动一下鼠标再试")
    return reply


def connect(need_active=True):
    devices = list(cli._receivers_and_devices())
    dev = next((d for d in cli._find_device(devices, "g703") if d.ping()), None) if devices else None
    if not dev:
        sys.exit("没找到在线的 G703，动一下鼠标再试")
    info = request(dev, 0x00)
    if "hero" not in dev.name.lower() or info[0] != 1 or info[1] != 4 or int.from_bytes(info[7:9], "big") != SIZE:
        sys.exit(f"不支持的型号或配置格式：{dev.name}")
    if request(dev, 0x20)[0] != 1:
        sys.exit("鼠标不在板载模式（可能被其他驱动接管），已停止")
    if not need_active:
        return dev, None
    sector = int.from_bytes(request(dev, 0x40)[:2], "big")
    if not 1 <= sector <= info[3]:
        sys.exit(f"当前启用的不是可写配置（扇区 {sector:#06x}），已停止")
    return dev, sector


def read(dev, sector):
    return bytes(OnboardProfiles.read_sector(dev, sector, SIZE))


def dpi_list(data):
    return [d for d in (int.from_bytes(data[i : i + 2], "little") for i in range(3, 13, 2)) if d not in (0, 0xFFFF)]


def describe(data):
    dpi = dpi_list(data)
    rate = next((hz for hz, ms in RATES.items() if ms == data[0]), f"未知({data[0]})")
    default = dpi[data[1]] if data[1] < len(dpi) else "未知"
    return f"回报率 {rate} Hz，DPI {dpi}，默认 {default}"


def patch(data, rate, dpi, default):
    b = bytearray(data[:-2])
    if rate:
        b[0] = RATES[rate]
    b[1] = dpi.index(default)
    if b[2] >= len(dpi):
        b[2] = 0
    for i in range(5):
        b[3 + 2 * i : 5 + 2 * i] = (dpi[i] if i < len(dpi) else 0).to_bytes(2, "little")
    return bytes(b) + crc(bytes(b))


def write(dev, sector, data):
    for _ in range(3):
        try:
            OnboardProfiles.write_sector(dev, sector, data)
            if read(dev, sector) == data:
                return
        except Exception as e:
            print(f"写入出错：{e!r}", file=sys.stderr)
    sys.exit("写入未通过回读核对。重新连接鼠标后运行 ./g703 restore")


def activate(dev, sector):
    request(dev, 0x30, sector >> 8, sector & 0xFF)  # 让鼠标重新载入配置


def main():
    ap = argparse.ArgumentParser(prog="g703", description="读写 G703 HERO 板载配置")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show", help="显示当前配置")
    s = sub.add_parser("set", help="修改回报率和 DPI")
    s.add_argument("--rate", type=int, choices=RATES, help="Hz")
    s.add_argument("--dpi", help="1 到 5 档，逗号分隔")
    s.add_argument("--default", type=int, help="默认 DPI，必须是其中一档")
    s.add_argument("--dry-run", action="store_true", help="只显示改动，不写入")
    s.epilog = "没写的选项保持当前值"
    sub.add_parser("restore", help="恢复到上一次写入前的配置")
    a = ap.parse_args()

    dpi = None
    if a.cmd == "set" and not (a.rate or a.dpi or a.default):
        ap.error("至少写一个选项：--rate、--dpi、--default")
    if a.cmd == "set" and a.dpi:
        try:
            dpi = [int(x) for x in a.dpi.split(",")]
        except ValueError:
            ap.error("--dpi 要写成 1200,1600 这样的数字")
        if not 1 <= len(dpi) <= 5 or any(d < 100 or d > 25600 or d % 50 for d in dpi):
            ap.error("DPI 要 1 到 5 档，每档 100~25600 且是 50 的倍数")

    dev, sector = connect(need_active=a.cmd != "restore")
    if a.cmd == "restore":
        if not LAST.exists():
            sys.exit("没有 last.hex，无法恢复")
        saved_sector, saved = LAST.read_text().split()
        sector, new = int(saved_sector), bytes.fromhex(saved)
        if not 1 <= sector <= 5 or not valid(new):
            sys.exit("last.hex 损坏，无法恢复")
    cur = read(dev, sector)
    print("当前：", describe(cur))
    if a.cmd == "show":
        return
    if a.cmd == "restore":
        pass
    else:
        if not valid(cur):
            sys.exit("当前配置校验失败，已停止（可试 ./g703 restore）")
        old = dpi_list(cur)
        dpi = dpi or old
        default = a.default or (old[cur[1]] if cur[1] < len(old) else None)
        if default not in dpi:
            sys.exit(f"默认 DPI {default} 不在 {dpi} 里，请用 --default 指定其中一档")
        new = patch(cur, a.rate, dpi, default)
    print("目标：", describe(new))
    if new == cur:
        print("没有变化，不写入")
        return
    if a.cmd == "set" and a.dry_run:
        return
    if a.cmd == "set":
        LAST.write_text(f"{sector} {cur.hex()}\n")
    write(dev, sector, new)
    print("已写入，回读核对一致")
    activate(dev, sector)


if __name__ == "__main__":
    main()
