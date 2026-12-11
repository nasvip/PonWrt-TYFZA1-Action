# PonWrt-TYFZA1-Action — 天邑 TYFZA1 2.5G（FPGA 版）ImmortalWrt 固件自动编译仓

用 **GitHub Actions** 给天邑 TYFZA1 2.5G（**RTL9617C，FPGA 版**）自动编 ImmortalWrt 固件。
**不 fork 上游源码**、不在本仓存源码：每次构建现场 clone 上游，套一份 `.config` 种子，编完发到 Releases。

> ## ⚠️ 风险提示（先读这段）
>
> - 这是**非官方固件**，由社区源码在本仓的 CI 上编译，**没有任何官方支持**。
> - **刷机有变砖风险，一切后果自负。** 刷之前请先确认自己会用 U-Boot 恢复页 / 串口救砖。
> - **严禁把本仓产物刷到 `asic` 版或 `4ge` 版机器上。** 设备树不同：轻则 LED、按键错位，重则 FTTR/PON 起不来。
> - 本仓**不含任何设备唯一信息**（MAC、PON SN、FPGA 密钥、宽带账号、原厂备份都不在这里，也永远不会放）。

---

## 目录

1. [这是干什么的](#1-这是干什么的)
2. [上游来源](#2-上游来源)
3. [仓库结构](#3-仓库结构)
4. [怎么跑](#4-怎么跑)
5. [产物](#5-产物)
6. [编译环境](#6-编译环境)
7. [刷前必查三项](#7-刷前必查三项)
8. [刷机与回滚](#8-刷机与回滚)
9. [风险与免责](#9-风险与免责)
10. [许可与致谢](#10-许可与致谢)
11. [Roadmap](#11-roadmap)

---

## 1. 这是干什么的

- **干什么**：给「天邑 TYFZA1 2.5G（FPGA 版）」这一台机器，自动编 ImmortalWrt 固件。
- **怎么干**：GitHub Actions 每 6 小时检查一次上游有没有新提交；有变化就现场 clone 上游 → `feeds update/install` → 套 `.config` → `make -j4` → 验收 → 发 Release。
- **不 fork**：本仓**不放源码**，只放「怎么编」的说明书（workflow + `.config` + 这份 README）。上游更新，我们下一次构建自动跟上。
- **不含第三方主题**：镜像里只有上游自带的 LuCI 主题，想要别的主题刷完自己装。
- **只编一个机型**：`tianyi_tyfza1_2p5g`（FPGA 版）。不编 `_asic`、不编 `4ge`、不编其他品牌机型。

| 项 | 值 |
|---|---|
| 设备树 compatible | `tianyi,tyfza1-2p5g`（**FPGA 版**，不带 `-asic`） |
| 编译目标 DEVICE | `tianyi_tyfza1_2p5g` |
| 芯片平台 | RTL9617C（aarch64） |
| 明确不编 | `tianyi_tyfza1_2p5g_asic`、`tianyi_tyfza1_4ge`、`tianyi_tyfza1_4ge_asic`、`youhua_pt1500_*`、`youhua_pt1570_*` |

---

## 2. 上游来源

**这一节是重点：所有代码都来自上游，本仓只负责「编」。**

### 2.1 系统源码（我们用这个编）

| 项目 | 分支 | 用途 |
|---|---|---|
| [crysister/rtl9617c-immortalwrt](https://github.com/crysister/rtl9617c-immortalwrt) | `master` | **系统主源码**。TYFZA1 的设备树、驱动、默认配置都在这里；本仓每次构建 `git clone --depth 1 -b master` 它 |

### 2.2 软件包源（feeds 里自动包含）

| 项目 | 分支 | 用途 |
|---|---|---|
| [crysister/rtl9617c-packages](https://github.com/crysister/rtl9617c-packages) | `main` | **本机型专属软件包**：PON 控制、PE 协处理器 offload、WFO 无线卸载、FTTR 组件等。已写进上游的 `feeds.conf.default`，`feeds update -a` 时自动拉到最新 `main` |

### 2.3 同作者的 OpenWrt 路线（本仓不用，仅供对照）

| 项目 | 分支 | 用途 |
|---|---|---|
| [lyq1996/rtl9617c-openwrt](https://github.com/lyq1996/rtl9617c-openwrt) | `refactor` | 同一个作者的 **OpenWrt 版**（不是 ImmortalWrt）。**本仓不编这个**，只是留个对照：想在 OpenWrt 与 ImmortalWrt 之间换系统时看它 |

### 2.4 刷机三件套（免拆 / 救砖用）

| 项目 | 用途 |
|---|---|
| [lyq1996/rtl9617c-uboot](https://github.com/lyq1996/rtl9617c-uboot) | U-Boot / BL2 相关，免拆刷写与救砖的基础 |
| [lyq1996/rtl9617c-migration-tools](https://github.com/lyq1996/rtl9617c-migration-tools) | 迁移/刷写工具（原厂 → 第三方系统的过渡） |
| [lyq1996/rtl9617c-factory](https://github.com/lyq1996/rtl9617c-factory) | 原厂固件/工厂模式相关 |

> 三件套**不是**编译依赖，构建流程里不用它们；只在你要动手刷机、或者救砖时才会用到。

### 2.5 社区与文档

| 来源 | 说明 |
|---|---|
| [恩山论坛上游总帖](https://www.right.com.cn/forum/thread-8500456-1-1.html) | 作者发布帖：机型说明、刷机步骤、已知问题、更新记录都在这里。**遇到问题先看帖** |
| QQ 群 `1135293003` | 帖子里公布的 RTL9617C 玩家交流群 |
| [huladabang/luci-theme-maofan](https://github.com/huladabang/luci-theme-maofan) | 第三方 LuCI 主题（可自行安装）。**本固件不含任何第三方主题**，需要的话刷完自己装 |

### 2.6 许可说明

- 上述上游项目均为 **GPL-2.0**（其中引用的 FTTR 组件为 **Apache-2.0 / GPL-2.0** 双许可）。
- 本仓**只包含** workflow、`.config` 种子、文档，**不含上游源码**；编译产物按上游许可（GPL-2.0）分发。

---

## 3. 仓库结构

```
.
├── .github/
│   └── workflows/
│       ├── build.yml                     # 全量构建：检测 → 编译 → 验收 → 发 Release
│       └── smoke-wfo.yml                 # 单包验证：只编 PE 固件，约 1 分钟
├── configs/
│   └── tianyi_tyfza1_2p5g.config         # .config 种子（只选这一个机型，包清单对齐现役）
├── scripts/
│   └── gen-notes.py                      # 把上游提交翻成中文 Release 说明（纯 stdlib）
└── README.md                             # 你正在看的这份
```

| 文件 | 作用 | 改它会发生什么 |
|---|---|---|
| `.github/workflows/build.yml` | 定义整个构建流程（触发条件、依赖安装、编译、验收、发布） | 下一次构建立即生效 |
| `.github/workflows/smoke-wfo.yml` | 只编 PE 固件，2 分钟验证编译器版本对不对（不跑全量） | 下次手动触发时生效 |
| `configs/tianyi_tyfza1_2p5g.config` | 内核/包选择。构建时 `cp` 成 `.config` 再 `make defconfig` 展开 | 包增减、驱动开关都改这里 |
| `scripts/gen-notes.py` | 读上游 compare JSON + 构建实测数据，生成中文 Release 说明 | 下次发 Release 时生效 |
| `README.md` | 文档 | 无副作用 |

**刻意不放在仓里的东西**：源码、`bin/` 产物、`dl/` 缓存、任何设备唯一信息（MAC/PON SN/FPGA 密钥/宽带账号/原厂备份）。

---

## 4. 怎么跑

### 4.1 手动触发

GitHub 页面：**Actions → build-tyfza1 → Run workflow**

| 参数 | 类型 | 默认 | 含义 |
|---|---|---|---|
| `force` | boolean | `false` | `false`：走变更检测，上游没变就不编（省时间）；`true`：**忽略变更检测，强制编一次** |

命令行等价（REST API）：

```sh
# 正常跑（会被变更检测拦）
curl -X POST \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/nasvip/PonWrt-TYFZA1-Action/actions/workflows/build.yml/dispatches \
  -d '{"ref":"main","inputs":{"force":"false"}}'

# 强制跑（不管上游有没有变）
curl -X POST \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/nasvip/PonWrt-TYFZA1-Action/actions/workflows/build.yml/dispatches \
  -d '{"ref":"main","inputs":{"force":"true"}}'
```

> `curl` 返回 **204** 才算排上了队列（没有 body）。之后用 `GET /repos/{owner}/{repo}/actions/runs` 看状态。

### 4.2 定时触发

```yaml
schedule:
  - cron: '17 */6 * * *'   # 每 6 小时，UTC 第 17 分钟 → 北京时间 08:17 / 14:17 / 20:17 / 02:17
```

> GitHub 的 cron **永远按 UTC**，且高峰期可能延迟几分钟到几十分钟。

### 4.3 变更检测规则（`check` job）

编一次全量固件要几小时，所以先花几秒判断「要不要编」：

| 比对项 | 来源 | 记录位置 |
|---|---|---|
| 系统源码 HEAD | `git ls-remote <upstream> refs/heads/master` | 仓根的 `last-built.txt` → `upstream=<sha>` |
| 软件包源 HEAD | `git ls-remote <packages> refs/heads/main` | 仓根的 `last-built.txt` → `packages=<sha>` |

判定：

- `force=true` → **编**。
- 任一 sha 与 `last-built.txt` 不一致（含「首次构建，文件不存在」）→ **编**。
- 两个 sha 都没变 → **跳过**（`build` job 不启动，几十秒结束）。
- 构建成功后，最后一个 step 会把本次的 sha **回写** `last-built.txt` 并 `git push` 回 `main`。

> 同一个 workflow 有并发锁 `concurrency: build-tyfza1`，`cancel-in-progress: false`：同一时间只跑一个，后来的**排队**，不会互相打断。

---

## 5. 产物

构建成功后，产物在两处：

### 5.1 GitHub Release（长期保存）

- **Tag 格式**：`build-YYYYMMDD-HHMM-<上游 sha 前8位>`（**北京时间**）。例：`build-20261211-0153-d745e5a6`
- **标题**：`TYFZA1 2.5G 固件 · YYYY/MM/DD HH:MM · 版本 r0-<上游 sha 前8位>`
- **说明正文**：由 `scripts/gen-notes.py` 用「上一版 sha … 本版 sha」的 GitHub compare 结果自动生成中文说明（分：一句话总结 / 分类改动 / 要不要刷 / 这个包是什么 / 刷机前提醒）
- **附件**：

| 文件 | 说明 |
|---|---|
| `*squashfs-sysupgrade.itb` | **要刷的就是这个** |
| `*.manifest` | 包清单（每行一个包名+版本） |
| `SHA256SUMS.txt` | 校验和 |
| `inspect.txt` | 拆包摘要：build_tag / upstream sha / packages sha / 包数 / 设备 ID / 无线固件版本 |

下载地址形如：`https://github.com/nasvip/PonWrt-TYFZA1-Action/releases`

### 5.2 Actions Artifact（30 天）

每次构建都会留一份 `tyfza1-<upstream_sha>` 的 artifact，含 `itb / manifest / inspect.txt / SHA256SUMS.txt / build.log`。
适合排查失败构建：**`build.log` 就是完整编译日志**。

---

## 6. 编译环境

| 项 | 值 |
|---|---|
| Runner | **`ubuntu-24.04`（钉死）**，自带 clang 18.1.3；4 vCPU / 16 GB RAM |
| 磁盘 | 标称 14 GB，编译前会 `rm -rf` 掉 dotnet / android SDK / ghc / CodeQL / boost 等预装大件，腾出约 25–30 GB |
| 单 job 硬上限 | 6 小时（360 分钟），workflow 设 `timeout-minutes: 335`，留 25 分钟收尾 |
| 并发 | `make -j4`（对应 4 vCPU / 16 GB） |
| 预期耗时 | **实测约 1.5 小时**（两次完整构建：1 小时 23 分、1 小时 33 分；无缓存、`-j4`）。后续还有压缩空间（`dl/` 缓存、ccache） |

### 6.1 为什么额外装这些依赖

`ubuntu-latest` 的默认环境不够编这个机型，workflow 里显式补了：

```sh
sudo apt-get install -y build-essential clang lld llvm gcc-multilib g++-multilib \
  bison flex gawk gettext git libncurses-dev libssl-dev \
  python3 python3-ply python3-pyelftools rsync unzip cpio \
  zstd subversion swig texinfo time xsltproc zlib1g-dev \
  device-tree-compiler libelf-dev ecj fastjar re2c uglifyjs \
  upx-ucl bc kmod libelf-dev jq
```

| 依赖 | 为谁准备 |
|---|---|
| `clang` / `lld` / `llvm` / `llvm-objcopy` | **PE 协处理器 offload、PE radio 固件**：目标代码是 **MIPS32**，宿主编译器要能产出 MIPS 目标，靠 clang/LLD 交叉 |
| `rustup` + `aarch64-unknown-linux-musl` | **`pon-omcid`、`openwrt-fttr`** 等 Rust 组件：目标是 aarch64 + musl 静态链 |
| `libncurses-dev` | `make menuconfig` / `make defconfig` 的 TUI 依赖，CI 里展开 `.config` 必须有 |
| `python3-ply` / `python3-pyelftools` | 内核构建脚本、`dtb`/`elf` 处理 |
| `jq` | 验收步骤读 `profiles.json` |
| `upx-ucl` / `ecj` / `fastjar` | 部分包（jar/压缩）的构建依赖 |

> Rust 用 `rustup toolchain install stable --profile minimal`，只装必要组件，省时间。

---

## 7. 刷前必查三项

**每一项都必须对上，否则别刷。**

### 7.1 设备树 compatible 必须是 `tianyi,tyfza1-2p5g`

在**目标机器**上（原厂系统或现有 OpenWrt 都可以）：

```sh
cat /proc/device-tree/model                        # 期望：Tianyi TYFZA1 2.5G
tr -d '\0' < /proc/device-tree/compatible; echo    # 期望：含 tianyi,tyfza1-2p5g 且不含 -asic
```

- 含 `-asic` → 你手上是 **ASIC 版**，**不要刷本仓产物**，仓库产物是给 FPGA 版的。
- 是 `4ge`（千兆口）版本 → 同样不要刷。

### 7.2 rtw89 AP 固件必须 ≥ 0.27.112

无线 AP 固件版本太低会出现掉线、速率异常。机器上直接读 blob 头（与 CI 验收同一套判定）：

```sh
for f in /lib/firmware/rtw89/*.bin; do
  python3 - "$f" <<'PY'
import struct, sys
b = open(sys.argv[1], 'rb').read(64)
v = struct.unpack('>I', b[4:8])[0]
print(sys.argv[1], '%d.%d.%d.%d' % (v >> 24 & 255, v >> 16 & 255, v >> 8 & 255, v & 255))
PY
done
```

期望全部满足 `0.27.>=112`。CI 里的验收规则是：`0.27.(11[2-9]|[2-9][0-9][0-9])`。
版本低的机器，**先升级 AP 固件再刷系统**。

### 7.3 包数不缩水（现役基线 **223** 包）

固件「看着能开机、其实少了一堆包」是最常见的坑。CI 里的守卫是 **manifest 包数 ≥ 220**，并且必须包含这几个关键包：

```
rtl8852ce-ap-firmware   rtl8192xbe-ap-firmware   pe-offload 固件
pon-control             pon                      pe（协处理器）
```

刷前在现有系统上数一下（ImmortalWrt 用过 `opkg` 和 `apk` 两代，两个都列出来）：

```sh
opkg list-installed | wc -l     # 老版包管理
apk list --installed | wc -l    # ImmortalWrt 24.10+ / apk 版
```

明显低于 220 → 说明镜像不对，别刷。

---

## 8. 刷机与回滚

### 8.1 刷之前先备份

```sh
# 备份当前配置（/etc/config、/etc/passwd、证书、密钥等）
sysupgrade -b /tmp/cfg-$(date +%Y%m%d-%H%M).tar.gz
scp root@10.0.0.1:/tmp/cfg-*.tar.gz ./     # 拉到本机留一份
```

### 8.2 上传 + 只校验（不写盘）

```sh
scp immortalwrt-*-tianyi_tyfza1_2p5g-squashfs-sysupgrade.itb root@10.0.0.1:/tmp/
ssh root@10.0.0.1
sha256sum -c SHA256SUMS.txt     # 跟 Release 里的 SHA256SUMS.txt 对一下
sysupgrade -T /tmp/immortalwrt-*.itb    # 只校验镜像元数据与机型，不写盘
```

`sysupgrade -T` 会读出镜像里的 board 信息跟本机比对；**这一步报「镜像机型与设备不匹配」就立刻停手**。

### 8.3 开刷

```sh
# 同一套系统内升级（ImmortalWrt → ImmortalWrt）：保留配置
sysupgrade /tmp/immortalwrt-*.itb

# 跨系统互刷（OpenWrt ↔ ImmortalWrt）：必须 -n，清配置
sysupgrade -n /tmp/immortalwrt-*.itb
```

| 场景 | 命令 | 配置 |
|---|---|---|
| 老 ImmortalWrt → 新 ImmortalWrt | `sysupgrade <itb>` | **保留** `/etc/config` |
| OpenWrt → ImmortalWrt（或反向） | `sysupgrade -n <itb>` | **清空**，等于恢复出厂 |

> 跨系统不清配置，基本必崩（两边的 UCI 默认值、包清单、`/etc/init.d` 差异太大）。

### 8.4 第三方主题会消失

`sysupgrade` **只保留 `/etc/config`**，`/www`、`/usr/share/luci` 里手工装的东西全部回滚到镜像自带内容。

- **本固件不含第三方主题**。装过主题的话，刷完要自己重装一遍，否则 LuCI 白屏或回退默认主题。
- 主题装完清一次缓存：`rm -rf /tmp/luci-*; /etc/init.d/uhttpd restart`。

### 8.5 刷坏了怎么救

1. **U-Boot 恢复页**：网线插 **1GE 千兆口**（**2.5G 口在 U-Boot 下不通**，这是最容易踩的坑），本机设 `192.168.0.2/24`，浏览器开 `http://192.168.0.1`，上传 `.itb` 刷回。
2. **串口 BL2 XModem**：U-Boot 也起不来时用串口，走 BL2 的 XModem 传固件。需要 USB-TTL 与拆机。
3. **刷回旧固件**：家里最省事的回滚方式就是**留着上一版 `.itb`**，恢复页直接刷回去。本仓的 Release 里每一版都留着，翻历史页找上一版即可。

---

## 9. 风险与免责

- **非官方固件。** 源码来自社区项目（见第 2 节），官方不支持、不保修。
- **刷机风险自负。** 变砖、丢配置、掉 PON、掉 FTTR，都由操作者承担。
- **严禁刷错机型。** 本仓只编 `tianyi_tyfza1_2p5g`（FPGA 版）：
  - 刷到 `_asic` 版 → 设备树不同，**LED / 按键错位、FTTR 起不来**；
  - 刷到 `_4ge` 版 → 网口配置不同，可能直接没网；
  - 刷到其他品牌机型 → 基本必砖。
- **本仓不含任何设备唯一信息。** MAC、PON SN、FPGA 密钥、宽带账号、原厂备份都不在本仓；构建产物里也不含（固件是通用镜像，配置在首启生成）。
- **CI 是别人的算力。** 构建跑在 GitHub 托管 runner 上，代码会 clone 到 GitHub 的机器；不要在 workflow 里塞任何私密信息。

---

## 10. 许可与致谢

- 上游源码与编译产物：**GPL-2.0**（引用的 FTTR 组件 Apache-2.0 / GPL-2.0）。
- 本仓的 workflow 与文档：同样以 **GPL-2.0** 提供。
- 致谢：
  - **crysister** —— 系统源码与机型软件包（本仓的构建基础）
  - **lyq1996** —— OpenWrt 路线、U-Boot / 迁移工具 / 工厂固件
  - **LazuliKao**、**LeoooChen** —— 相关驱动与工具的上游工作
  - **huladabang** —— 第三方 LuCI 主题
  - 恩山论坛与 QQ 群里的各位玩家 —— 踩坑记录与验证

---

## 11. Roadmap

| 状态 | 项 | 说明 |
|---|---|---|
| ✅ | 单机型自动编译基线 | 检测 → 编译 → 四项验收 → 发 Release 全链路 |
| ✅ | 变更检测（上游 master + packages main 双 sha） | 记录在 `last-built.txt`，无变化不编 |
| ✅ | PE 固件工具链钉 clang-18 | clang 19+ 编出来会把 PE 代码撑过 mailbox，链接期断言失败；构建期显式断言 18 版存在 |
| ✅ | 失败包日志留档 | `make BUILD_LOG=1` + `if: failure()` 转储 `logs/`，并进 artifact |
| ✅ | 耗时/体积基线 | 首次完整构建 **1 小时 33 分**；itb **24.25 MiB（25,428,246 字节）** |
| ⏳ | 构建缓存（`dl/` + ccache） | 缩短重复构建时间，需实测收益再决定 |
