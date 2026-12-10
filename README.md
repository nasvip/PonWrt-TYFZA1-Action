# PonWrt-TYFZA1-Action

天邑 TYFZA1（2.5G，FPGA 版）的 ImmortalWrt 固件**自动编译仓**。上游有提交就自动编，产物发到 Releases。

> ⚠️ **这不是官方固件。** 编译源码来自社区项目（见下方"来源"），本仓只做自动化编译。刷机风险自负。

## 只编一个机型

| 项 | 值 |
|---|---|
| 设备树 | `tianyi,tyfza1-2p5g`（**FPGA 版**，不带 `-asic`） |
| 编译目标 | `tianyi_tyfza1_2p5g` |
| 不编 | `tianyi_tyfza1_2p5g_asic`、`tianyi_tyfza1_4ge`、`tianyi_tyfza1_4ge_asic`、`youhua_pt1500_*`、`youhua_pt1570_*` |

**刷之前请自己确认机型**：

```sh
cat /proc/device-tree/model          # 应为 Tianyi TYFZA1 2.5G
tr -d '\0' < /proc/device-tree/compatible   # 应含 tianyi,tyfza1-2p5g，且不含 -asic
```

机型不对（尤其把 `_asic` 的包刷到 FPGA 机器上）会出现 LED/按键错乱、FTTR 口不工作。

## 怎么用

1. Releases 里下最新的 `*tianyi_tyfza1_2p5g*squashfs-sysupgrade.itb` 和 `SHA256SUMS.txt`。
2. 校验：`sha256sum -c SHA256SUMS.txt`。
3. 刷机（在光猫上）：

```sh
scp immortalwrt-*-tianyi_tyfza1_2p5g-squashfs-sysupgrade.itb root@10.0.0.1:/tmp/
sysupgrade -T /tmp/immortalwrt-*.itb      # 只校验元数据与机型，不写盘
sysupgrade -b /tmp/cfg-$(date +%s).tar.gz # 先备份配置
sysupgrade /tmp/immortalwrt-*.itb         # 保留配置升级
```

- **同一套系统内升级**：`sysupgrade`（保留 `/etc/config`）。
- **OpenWrt ↔ ImmortalWrt 互刷**：必须 `sysupgrade -n`（清配置），否则起不来。
- 升级后 `/www`、`/usr` 里手工放的东西（如第三方主题）**不保留**，需要重装。

## 救砖

U-Boot 恢复页：`http://192.168.0.1`，**必须插 1GE 千兆口**（2.5G 口在 U-Boot 里不通）。救不回来时走串口 BL2 XModem。

## 来源

- 系统源码：`crysister/rtl9617c-immortalwrt`（master）
- 软件包源：`crysister/rtl9617c-packages`（main，已包含在 feeds.conf.default 里）
- 底层与免拆刷机三件套：`lyq1996` 的 `rtl9617c-openwrt`（refactor）/ `-uboot` / `-migration-tools` / `-factory`
- 社区：RTL9617C 玩家 QQ 群 1135293003

本仓只含三样东西：workflow、`.config` 种子、这份 README。**不含任何设备唯一信息**（MAC / PON SN / FPGA 密钥 / 宽带账号 / 原厂备份都不在这里，也不会放）。

## License

编译产物遵循上游 GPL-2.0。本仓的 workflow 与配置文件同样以 GPL-2.0 提供。
