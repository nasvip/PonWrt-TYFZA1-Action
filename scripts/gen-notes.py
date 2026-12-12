#!/usr/bin/env python3
"""gen-notes.py —— 把上游提交翻成一份给小白看的中文 Release 说明（纯 stdlib）

用法:
    python3 gen-notes.py --compare cmp.json --inspect inspect.txt --itb xxx.itb \
        --tag build-20261211-0153-d745e5a6 \
        --release-title "TYFZA1 2.5G 固件 · 2026/12/11 01:53 · 版本 r0-d745e5a6" \
        --out notes.md

硬规则:
  * 正文只写中文，不附英文提交原文、不写技术附录。
    只保留必要的技术值：文件名、sha256、内核配置项、命令、tag。
  * 不写「要不要刷」之类的建议 —— 刷不刷由用户自己判断。
  * 四节固定顺序：一句话总结 / 这次改了什么 / 这个包是什么 / 刷机前提醒。

输入:
    --compare      GitHub compare API 返回的 JSON；空文件或 {} 表示没有历史对比
    --inspect      构建产物实测数据（key=value，含 packages_in_image / kernel / rtw89 固件 / pe_firmware）
    --itb          固件本体，用来算大小与 sha256（可选）
    --tag          版本标签
    --release-title Release 标题（同一句作为正文 H1）
    --prev-sha     上一版上游 sha（只用于「对比基准」一行）
    --cur-sha      本版上游 sha
    --compare-error 取 compare 失败时 gh 的报错原文（只用来判一个中文原因，绝不写进正文）
"""
import argparse
import hashlib
import json
import os
import re
import sys

# ---------------------------------------------------------------- 分类定义
CATS = [
    ("wifi", "📶", "Wi-Fi 无线"),
    ("wired", "⚡", "有线加速与转发"),
    ("led", "💡", "指示灯 / 按键 / 温度"),
    ("storage", "💾", "存储与其他硬件"),
    ("other", "🔧", "其他修复"),
]
CAT_NAME = {c: n for c, _, n in CATS}

# 关键词 → 分类（RULES 没命中时兜底用）
CAT_KEYWORDS = {
    "wifi": ["rtw89", "mac80211", "8192xb", "8852", "wifi", "power"],
    "wired": ["ni:", "wfo", "offload", "dma", "tx_sg", "qos", "dpi", "pe-"],
    "led": ["gpio", "led", "button", "debounce", "thermal", "irq"],
    "storage": ["mtd", "nand", "spinand", "dts", "dtb", "image"],
}

# 具体改动 → 一句中文（按顺序匹配，先具体后笼统）
RULES = [
    # 其他机型（对本机型无影响）
    ("other", ["pt1500", "pt1570"],
     "新增或调整另一款机型（PT1500 系列）的硬件支持，对本机型 TYFZA1 没有影响"),
    # 指示灯 / 按键 / 温度
    ("led", ["turn off ap gpio led", "led before power-off"],
     "关闭无线时先把指示灯关掉，避免关机后灯一直亮着"),
    ("led", ["leds, buttons, debounce"],
     "修正本机型的 Wi-Fi 指示灯、按键去抖与温度校准"),
    ("led", ["gpio", "irq"],
     "修正 GPIO 中断的处理方式，按键与指示灯响应更可靠"),
    ("led", ["debounce"],
     "修正按键去抖，减少误触"),
    ("led", ["button"],
     "修正按键功能"),
    ("led", ["thermal"],
     "修正温度读取与校准，温度显示更准"),
    ("led", ["led"],
     "修正指示灯行为"),
    # Wi-Fi 无线
    ("wifi", ["mailbox", "pe code"],
     "修正无线卸载固件（PE）体积超出硬件预留空间的问题"),
    ("wifi", ["tx power limit", "ap-fw"],
     "修正无线固件（AP-FW）的发射功率限制失效问题"),
    ("wifi", ["tx power"],
     "修正部分国家码下无线发射功率不正确的问题"),
    ("wifi", ["release_buffered_frames", "eosp"],
     "改进无线省电与唤醒流程，减少设备休眠后响应变慢"),
    ("wifi", ["quiesce"],
     "修正关闭无线时的竞争问题，减少关 Wi-Fi 时的异常"),
    ("wifi", ["rtw89"],
     "更新 rtw89 无线驱动"),
    ("wifi", ["mac80211"],
     "更新无线子系统（mac80211）"),
    # 有线加速与转发
    ("wired", ["dma_lso"],
     "修正千兆/2.5G 网口大包发送（DMA LSO）的排序与整机复位问题，减少高速下载时的卡顿"),
    ("wired", ["tx_sg"],
     "默认关闭多描述符发送（tx_sg）并规避硬件缺陷，提升高负载下的稳定性"),
    ("wired", ["aft reset", "wfo vp recovery"],
     "修正硬件转发（WFO）出错后不能自动恢复的问题，掉流后能自己回来"),
    ("wired", ["wfo"],
     "改进硬件转发（WFO）稳定性"),
    ("wired", ["offload"],
     "更新硬件转发卸载（offload）相关代码"),
    ("wired", ["qos"],
     "更新硬件 QoS（限速与排队）"),
    ("wired", ["dpi"],
     "更新 DPI（流量识别）"),
    # 存储与其他硬件
    ("storage", ["xincun", "xcsp2aapk"],
     "新增对芯存（XinCun）XCSP2AAPK-IT 闪存芯片的支持"),
    ("storage", ["spinand", "nand"],
     "新增或修正 NAND 闪存芯片支持"),
    ("storage", ["unsquashfs"],
     "镜像里加入 unsquashfs 工具，方便自己解包排查"),
    ("storage", ["mtd"],
     "修正 flash 分区读写"),
    ("storage", ["dts", "dtb"],
     "更新设备树（硬件描述文件）"),
    ("storage", ["image"],
     "调整镜像打包内容"),
]

# 命中不了任何规则时的中文兜底（不写英文原文）
FALLBACK_TEXT = "其他底层修正，与本机型日常使用无直接关系"


# ---------------------------------------------------------------- 工具
def read_text(path):
    if not path or not os.path.exists(path):
        return ""
    return open(path, encoding="utf-8", errors="replace").read()


def parse_inspect(path):
    info = {"fw": []}
    for line in read_text(path).splitlines():
        line = line.strip()
        if not line:
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            info[k.strip()] = v.strip()
        elif ".bin" in line:
            info["fw"].append(line)
    return info


def itb_facts(path):
    if not path or not os.path.exists(path):
        return None, None
    h = hashlib.sha256()
    size = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            size += len(b)
            h.update(b)
    return size, h.hexdigest()


def human_size(n):
    if n is None:
        return "未知"
    return "%s 字节（%.2f MiB）" % (format(n, ","), n / 1048576.0)


def classify(msg):
    low = msg.lower()
    for cat, kws, text in RULES:
        for kw in kws:
            if kw in low:
                return cat, text
    for cat, kws in CAT_KEYWORDS.items():
        for kw in kws:
            if kw in low:
                return cat, FALLBACK_TEXT
    return "other", FALLBACK_TEXT


def first_line(msg):
    return msg.strip().splitlines()[0].strip() if msg.strip() else ""


def cmp_err_cn(err):
    """把 gh 的英文报错归成一句中文原因；正文不出现英文原文。"""
    e = (err or "").strip()
    if not e:
        return ""
    low = e.lower()
    if "rate limit" in low or "secondary rate" in low:
        return "GitHub 接口本次被限流"
    if "404" in e or "not found" in low or "no common ancestor" in low:
        return "这两个版本在 GitHub 上没法直接对比，可能上游历史被改写"
    if "401" in e or "bad credentials" in low:
        return "GitHub 令牌无效"
    if "403" in e:
        return "GitHub 接口拒绝访问"
    if "timeout" in low or "timed out" in low:
        return "连 GitHub 接口超时"
    return "查 GitHub 接口时出错"


# ---------------------------------------------------------------- 主流程
def build(compare_path, inspect_path, itb_path, tag, title, prev_sha, cur_sha="", compare_error=""):
    info = parse_inspect(inspect_path)
    size, sha = itb_facts(itb_path)

    try:
        data = json.loads(read_text(compare_path) or "{}")
    except ValueError:
        data = {}
    commits = []
    for c in data.get("commits", []) or []:
        msg = first_line((c.get("commit") or {}).get("message", ""))
        if msg:
            commits.append(msg)

    prev = (prev_sha or "").strip()
    cur = (cur_sha or "").strip()
    same = bool(prev and cur and (prev.startswith(cur[:8]) or cur.startswith(prev[:8])))
    err_cn = cmp_err_cn(compare_error)

    buckets = {c: [] for c, _, _ in CATS}
    for msg in commits:
        cat, text = classify(msg)
        buckets[cat].append(text)

    out = ["# %s" % (title or "TYFZA1 2.5G 固件更新"), ""]

    # 1) 一句话总结
    out += ["## 一句话总结", ""]
    if commits:
        cats_hit = [CAT_NAME[c] for c, _, _ in CATS if buckets[c]]
        out.append("这一版一共 **%d 处改动**，方向是：%s。" % (len(commits), "、".join(cats_hit)))
    elif same:
        out.append("这一版与上一版编译的是**同一条上游代码**（本次为重建），没有新的上游改动。")
    elif not prev:
        out.append("这是这一版固件的首次记录，没有可对比的上一个版本。")
    else:
        if err_cn:
            out.append("上游代码有变化，但这次没取到改动清单（%s），只列构建信息。" % err_cn)
        else:
            out.append("上游代码有变化，但这次没取到改动清单，只列构建信息。")
    out.append("")

    # 2) 这次改了什么
    out += ["## 这次改了什么", ""]
    if not commits:
        if same:
            out += ["没有新的上游改动（与上一版同源）。", ""]
        elif err_cn:
            out += ["没有可以列出的上游改动（%s）。" % err_cn, ""]
        else:
            out += ["没有可以列出的上游改动。", ""]
    else:
        for cat, icon, name in CATS:
            items = buckets[cat]
            if not items:
                continue
            out.append("### %s %s（%d 项）" % (icon, name, len(items)))
            out.append("")
            # 同一条中文说明可能对应好几个提交，合并成一行并标数量
            seen = {}
            order = []
            for t in items:
                if t in seen:
                    seen[t] += 1
                else:
                    seen[t] = 1
                    order.append(t)
            for t in order:
                if seen[t] > 1:
                    out.append("- %s（同类 %d 处）" % (t, seen[t]))
                else:
                    out.append("- %s" % t)
            out.append("")

    # 3) 这个包是什么
    out += ["## 这个包是什么", "", "| 项 | 值 |", "|---|---|"]
    out.append("| 机型 | 天邑 TYFZA1 **2.5G（FPGA 版）** |")
    out.append("| 不能刷的机型 | `_asic` 版、`4ge` 版（设备树不同，会丢功能） |")
    out.append("| 文件 | `immortalwrt-<平台>-generic-tianyi_tyfza1_2p5g-squashfs-sysupgrade.itb` |")
    out.append("| 大小 | %s |" % human_size(size))
    out.append("| sha256 | `%s` |" % (sha or "见 SHA256SUMS.txt"))
    out.append("| 包数量 | %s 个 |" % info.get("packages_in_image", "?"))
    out.append("| 内核 | `%s` |" % info.get("kernel", "?"))
    if info.get("fw"):
        out.append("| 无线固件 | %s |" % "、".join(info["fw"]))
    if info.get("pe_firmware"):
        pe_num = re.search(r"\d+", info.get("pe_firmware", ""))
        pe_txt = ("%s 字节" % pe_num.group(0)) if pe_num else info.get("pe_firmware")
        out.append("| 硬件转发固件（PE） | %s，sha256 `%s` |" % (
            pe_txt, (info.get("pe_firmware_sha256") or "")[:16] + "…"))
    if tag:
        out.append("| 版本标签 | `%s` |" % tag)
    if same:
        out.append("| 对比基准 | 与上一版相同（同一条上游代码，本次为重建） |")
    elif prev:
        out.append("| 对比基准 | 上一版上游 `%s` |" % prev[:8])
    out.append("")

    # 4) 刷机前提醒（只写事实与操作）
    out += ["## 刷机前提醒", ""]
    out.append("1. **先备份配置**：在机器上执行 `sysupgrade -b /tmp/cfg-$(date +%Y%m%d-%H%M).tar.gz`，把生成的 tar.gz 复制到电脑保存。")
    out.append("2. **先只校验、不写盘**：`sysupgrade -T <itb 文件>`，这一步检查镜像与机器型号是否匹配；提示不匹配就停止。")
    out.append("3. **ImmortalWrt 升 ImmortalWrt**：`sysupgrade <itb 文件>`；在 LuCI 界面刷机时**勾选「保留设置」**。")
    out.append("4. **OpenWrt 与 ImmortalWrt 互刷**：必须用 `sysupgrade -n`（清空配置），不勾保留设置。")
    out.append("5. **主题会消失**：升级只保留 `/etc/config`，`/www` 下手装的第三方主题会被清除，需要重新安装。")
    out.append("6. **可以刷回旧版**：上一版的 itb 留在 Releases 历史里，刷完不合适可用 U-Boot 恢复页刷回。")
    out.append("")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compare", default="")
    ap.add_argument("--inspect", default="")
    ap.add_argument("--itb", default="")
    ap.add_argument("--tag", default="")
    ap.add_argument("--release-title", default="")
    ap.add_argument("--prev-sha", default="")
    ap.add_argument("--cur-sha", default="")
    ap.add_argument("--compare-error", default="")
    ap.add_argument("--out", default="notes.md")
    a = ap.parse_args()
    md = build(a.compare, a.inspect, a.itb, a.tag, a.release_title, a.prev_sha, a.cur_sha,
               a.compare_error)
    open(a.out, "w", encoding="utf-8").write(md + "\n")
    sys.stdout.write(md + "\n")
    sys.stderr.write("\n[gen-notes] 已写入 %s（%d 字节）\n" % (a.out, len(md.encode())))


if __name__ == "__main__":
    main()
