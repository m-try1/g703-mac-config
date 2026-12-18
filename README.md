# g703-mac-config

在 macOS 上读写 Logitech G703 HERO 的板载配置（回报率、DPI），不需要 G HUB，也没有常驻进程。
配置存在鼠标里，换电脑也有效。

*Read and write the onboard profile (report rate, DPI) of a Logitech G703 HERO on macOS, without G HUB.*

## 用法

需要 macOS、git、Xcode Command Line Tools、Python 3。

```bash
./setup.sh                 # 首次运行：下载并构建依赖到 .deps/
./g703 show                # 显示当前配置
./g703 set --rate 500 --dpi 1200,1600 --default 1600
./g703 set --rate 1000     # 没写的选项保持当前值
./g703 set --rate 1000 --dry-run   # 只看会改什么，不写入
./g703 restore             # 恢复到上一次写入前的配置
```

- 运行前先动一下鼠标把它唤醒，并退出 G HUB、OpenLogi 等会占用鼠标的软件。写入时建议插线。
- 写入前会把当时的配置存到 `last.hex`（只留最近一次），写完逐字节读回核对。
- 只改回报率和 DPI，按键、灯光等保持原样。

## 适用范围

只在一只 G703 HERO（固件 22.02，Lightspeed 接收器）上测过。型号或配置格式不符时会拒绝运行。
写鼠标闪存有风险，自行承担。

## 原理

HID++ 2.0 的 `0x8100`（Onboard Profiles）功能。传输、扇区读写和 CRC 来自
[Solaar](https://github.com/pwr-Solaar/Solaar)，USB 访问来自 [hidapi](https://github.com/libusb/hidapi)，版本锁定在 `setup.sh`。
本工具只改配置里需要的字节。没有用 Solaar 自带的 `profiles` 导入功能，因为它没能原样还原这只鼠标的配置。

## 许可证

GPL-2.0-or-later，与 Solaar 一致。与 Logitech 无关。
