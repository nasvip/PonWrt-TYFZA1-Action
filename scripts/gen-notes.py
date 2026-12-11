#!/usr/bin/env python3
"""gen-notes.py —— 把上游提交列表翻成一份给小白看的中文 Release 说明（纯 stdlib）

用法:
    python3 gen-notes.py --compare cmp.json --inspect inspect.txt --itb xxx.itb \
        --tag build-20261211-0321-d745e5a6 \
        --release-title "TYFZA1 2.5G 固件 · 2026年12月11日 03:21（北京时间） · 版本 r0-d745e5a" \
        --repo-url https://github.com/nasvip/xxx --out notes.md

输入:
    --compare   GitHub compare API 的 JSON（ahead_by / commits[]）；空文件或 {} 表示没有历史对比
    --inspect   构建产物实测数据（key=value；含 packages_in_image / devices / rtw89 固件版本 / pe_firmware）
    --itb       固件本体，用来算大小与 sha256（可选）

输出: 固定五节的中文说明
    1) 一句话总结  2) 分类变更列表  3) 要不要刷  4) 这个包是什么  5) 刷机前提醒
"""
import argparse
import hashlib
import json
import os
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
CAT_ICON = {c: i for c, i, _ in CATS}

# 关键词 → 分类（兜底用；先按 RULES 精确匹配，命中不了的再按关键词归类）
CAT_KEYWORDS = {
    "wifi": ["rtw89", "mac80211", "8192xb", "8852", "wifi", " ps ", "power"],
    "wired": ["ni:", "wfo", "pe ", "pe-", "offload", "dma", "tx_sg", "qos", "dpi"],
    "led": ["gpio", "led", "button", "debounce", "thermal", "irq"],
    "storage": ["mtd", "nand", "spinand", "dts", "dtb", "image"],
}

# 具体改动 → 一句中文（按顺序匹配，先具体后笼统；分类目录里的顺序 = 输出顺序）
RULES = [
    # 其他机型（本机型无影响）
    ("other", ["pt1500", "pt1570"],
     "新增或调整另一款机型（PT1500 系列）的硬件支持，对本机型 TYFZA1 没有影响"),
    # 指示灯/按键/温度（具体在前）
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
     "修正无线卸载固件（PE）体积超出硬件预留空间的问题，编译器版本一变就会链接失败"),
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

# 类别 → 出现这类改动时，建议刷机的症状
SYMPTOM = {
    "wifi": "Wi-Fi 掉线、连不上、速率异常",
    "wired": "有线上传下载卡顿，或者硬件转发出错后网口不恢复",
    "led": "指示灯、按键、温度显示不对",
    "storage": "分区异常、刷机失败",
    "other": "上面没提到的其他异常",
}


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
        elif line.endswith(".bin") or ".bin " in line:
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
                return cat, None
    return "other", None


def first_line(msg):
    return msg.strip().splitlines()[0].strip() if msg.strip() else "(无标题)"


# ---------------------------------------------------------------- 主流程
def build(compare_path, inspect_path, itb_path, tag, title, repo_url, prev_sha):
    info = parse_inspect(inspect_path)
    size, sha = itb_facts(itb_path)

    commits = []
    try:
        data = json.loads(read_text(compare_path) or "{}")
    except ValueError:
        data = {}
    ahead = data.get("ahead_by")
    for c in data.get("commits", []) or []:
        msg = (c.get("commit") or {}).get("message", "")
        commits.append({"sha": (c.get("sha") or "")[:8], "msg": first_line(msg)})

    if not commits:
        ahead = 0 if ahead is None else ahead

    # 归类
    buckets = {c: [] for c, _, _ in CATS}
    for c in commits:
        cat, text = classify(c["msg"])
        if text is None:
            text = "同类改动（原文保留）：%s" % c["msg"]
        buckets[cat].append({"sha": c["sha"], "text": text, "raw": c["msg"]})

    out = []
    out.append("# %s" % (title or "TYFZA1 2.5G 固件更新"))
    out.append("")

    # 1) 一句话总结
    out.append("## 一句话总结")
    out.append("")
    if commits:
        cats_hit = [CAT_NAME[c] for c, _, _ in CATS if buckets[c]]
        out.append("这次一共 **%d 个改动**，方向是：%s。" % (len(commits), "、".join(cats_hit)))
    else:
        out.append("这是这一版固件的首次记录，没有可对比的上一个版本。")
    out.append("")

    # 2) 分类变更列表
    out.append("## 这次改了什么")
    out.append("")
    if not commits:
        out.append("没有可以列出的上游改动（首次构建或上游提交未取到）。")
        out.append("")
    else:
        for cat, icon, name in CATS:
            items = buckets[cat]
            if not items:
                continue
            out.append("### %s %s（%d 项）" % (icon, name, len(items)))
            out.append("")
            for it in items:
                out.append("- %s" % it["text"])
                if not it["text"].startswith("同类改动"):
                    out.append("  <sub>`%s` %s</sub>" % (it["sha"], it["raw"]))
            out.append("")

    # 3) 要不要刷
    out.append("## 要不要刷")
    out.append("")
    used = [c for c, _, _ in CATS if buckets[c]]
    hot = [c for c in used if c in ("wifi", "wired")]
    if hot:
        out.append("**建议刷。** 这一版动了 %s，属于会影响上网体验的改动。" % "、".join(CAT_NAME[c] for c in hot))
        out.append("")
        out.append("如果你现在正遇到：%s，那更应该刷。" % "；".join(SYMPTOM[c] for c in hot))
        out.append("")
        out.append("如果现在用着一切正常、没有上面的症状，可以不刷，等下一版一起。")
    elif commits:
        out.append("**可以不用刷。** 这一版没有动 Wi-Fi 和有线转发，只改了 %s。" % "、".join(CAT_NAME[c] for c in used))
        out.append("")
        out.append("除非你正好遇到：%s。" % "；".join(SYMPTOM[c] for c in used))
    else:
        out.append("**首次构建，按需要刷。** 装机的第一个版本，没有新旧对比。")
    out.append("")

    # 4) 这个包是什么
    out.append("## 这个包是什么")
    out.append("")
    out.append("| 项 | 值 |")
    out.append("|---|---|")
    out.append("| 机型 | 天邑 TYFZA1 **2.5G（FPGA 版）** — 设备树 `%s` |" % info.get("devices", "?"))
    out.append("| 不能刷的机型 | `_asic` 版、`4ge` 版一律不能刷（设备树不同，会丢功能甚至变砖） |")
    out.append("| 文件 | `immortalwrt-<平台>-generic-tianyi_tyfza1_2p5g-squashfs-sysupgrade.itb` |")
    out.append("| 大小 | %s |" % human_size(size))
    out.append("| sha256 | `%s` |" % (sha or "见 SHA256SUMS.txt"))
    out.append("| 包数量 | %s 个 |" % info.get("packages_in_image", "?"))
    out.append("| 内核 | %s |" % info.get("kernel", "?"))
    if info.get("fw"):
        out.append("| 无线固件 | %s |" % "、".join(info["fw"]))
    if info.get("pe_firmware"):
        out.append("| 硬件转发固件（PE） | %s，sha256 `%s` |" % (
            info.get("pe_firmware"), (info.get("pe_firmware_sha256") or "")[:16] + "…"))
    if tag:
        out.append("| 版本标签 | `%s` |" % tag)
    if prev_sha:
        out.append("| 对比基准 | 上一版上游 `%s` |" % prev_sha[:8])
    out.append("")

    # 5) 刷机前提醒
    out.append("## 刷机前提醒")
    out.append("")
    out.append("1. **刷之前先备份配置**：`sysupgrade -b /tmp/cfg-$(date +%Y%m%d-%H%M).tar.gz`，把生成的 tar.gz 拉到电脑上存好。")
    out.append("2. **先只校验、不写盘**：`sysupgrade -T <itb>`，这一步会检查镜像和你这台机器的机型是否对得上；报不匹配就立刻停手。")
    out.append("3. **同一套系统升级**（ImmortalWrt → ImmortalWrt）：`sysupgrade <itb>`，界面刷机时**勾「保留设置」**。")
    out.append("4. **OpenWrt 与 ImmortalWrt 互刷**：必须 `sysupgrade -n`（清配置），不要勾保留设置。")
    out.append("5. **主题会消失**：升级只保留 `/etc/config`，`/www` 下手装的第三方主题会被抹掉，需要自己重装。")
    out.append("6. **能刷回去**：上一版的 `itb` 留着（Releases 历史里都有），刷坏了可以用 U-Boot 恢复页刷回上一版。")
    out.append("")
    out.append("---")
    out.append("")
    out.append("*本说明由 `scripts/gen-notes.py` 根据上游提交自动生成；提交原文用等宽小字附在每条下方，便于核对。*")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compare", default="")
    ap.add_argument("--inspect", default="")
    ap.add_argument("--itb", default="")
    ap.add_argument("--tag", default="")
    ap.add_argument("--release-title", default="")
    ap.add_argument("--repo-url", default="")
    ap.add_argument("--prev-sha", default="")
    ap.add_argument("--out", default="notes.md")
    a = ap.parse_args()
    md = build(a.compare, a.inspect, a.itb, a.tag, a.release_title, a.repo_url, a.prev_sha)
    open(a.out, "w", encoding="utf-8").write(md + "\n")
    sys.stdout.write(md + "\n")
    sys.stderr.write("\n[gen-notes] 已写入 %s（%d 字节）\n" % (a.out, len(md.encode())))


if __name__ == "__main__":
    main()
