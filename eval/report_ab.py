# -*- coding: utf-8 -*-
"""生成 eval/REPORT-ab.md：v1 与 v2 在同一 120 条上的机器判定对比。

所有数字都从两份 xlsx 现算，不手写；改了规则重跑本脚本即可。
用法：python eval/report_ab.py
"""
import csv
import os
import random
import sys

from openpyxl import load_workbook

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import metrics  # noqa: E402
import quality_check as qc  # noqa: E402

V1 = ".scratch/eval-run.xlsx"
V2 = ".scratch/ab-run-v2b.xlsx"
OUT = "eval/REPORT-ab.md"
SEED = 20261127

# 抽检：原缺陷 10 条全抽（洗护段重点）+ 10 条五点 + 10 条随机，共 30 条
VERIFIED = [11, 42, 58, 66, 74, 77, 87, 100, 107, 114]


def load_arm(path, spu):
    wb = load_workbook(path, read_only=True)
    ws = wb["文案"]
    hdr = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(hdr)}
    scenes = [h for h in hdr if h and "（" in h and h.endswith("）")]
    hard = {"极限词": [], "编造面料": [], "禁用宣称": [], "格式": []}
    qual = {"R1 洗护自洽": [], "R2 结论无据": []}
    texts, n, cost = {}, 0, 0.0
    for r in range(2, ws.max_row + 1):
        code = ws.cell(row=r, column=col["款号"]).value
        if not code:
            continue
        cost += float(ws.cell(row=r, column=col["_cost"]).value or 0)
        row = spu[code]
        for full in scenes:
            scene = full.split("（")[0]
            text = str(ws.cell(row=r, column=col[full]).value or "")
            texts[(code, scene)] = text
            n += 1
            for w in metrics.hit_banned(text):
                hard["极限词"].append((code, scene, w))
            for f in metrics.hit_fabric(text, row):
                hard["编造面料"].append((code, scene, f))
            for d in metrics.hit_declared(text, row):
                hard["禁用宣称"].append((code, scene, d))
            if scene == "五点":
                lines = [x for x in text.splitlines() if x.strip()]
                basis_col = col.get("五点依据")
                if basis_col:
                    basis = [x for x in str(ws.cell(row=r, column=basis_col).value or "").splitlines() if x.strip()]
                    if len(lines) != 5:
                        hard["格式"].append((code, scene, "五点非 5 行"))
                    elif any("依据：" in x for x in lines):
                        hard["格式"].append((code, scene, "卖点里混了依据"))
                    elif len(basis) != 5 or not all("=" in x for x in basis):
                        hard["格式"].append((code, scene, "依据块非 5 行或格式错"))
                elif len(lines) != 5 or not all("依据：" in x for x in lines):
                    hard["格式"].append((code, scene, "五点非 5 行或缺依据"))
            if scene == "详情":
                for seg in ("版型", "面料", "穿着场景", "洗护"):
                    if seg not in text:
                        hard["格式"].append((code, scene, "缺段 " + seg))
            for w in metrics.hit_care_conflict(text, row):
                qual["R1 洗护自洽"].append((code, scene, w))
            for c in metrics.hit_unsupported_claim(text, row):
                qual["R2 结论无据"].append((code, scene, c))
    wb.close()
    return dict(n=n, cost=cost, hard=hard, qual=qual, texts=texts,
                split=bool(col.get("五点依据")))


def main():
    spu = metrics.load_spu("eval/evalset.csv")
    order, back = qc.load_order("eval/blind-sheet-v1.xlsx")
    a1, a2 = load_arm(V1, spu), load_arm(V2, spu)

    def nbad(arm):
        s = set()
        for v in arm["hard"].values():
            for x in v:
                s.add((x[0], x[1]))
        return len(s)

    def nq(arm):
        return {k: len({(x[0], x[1]) for x in v}) for k, v in arm["qual"].items()}

    def sethit(arm, key):
        return {back[(c, s)] for c, s, _ in arm["qual"][key] if (c, s) in back}

    r1_v2, r2_v2 = sethit(a2, "R1 洗护自洽"), sethit(a2, "R2 结论无据")
    verified = qc.EXPECT_R1 | qc.EXPECT_R2
    outside = sorted((r1_v2 | r2_v2) - verified)

    q1, q2 = nq(a1), nq(a2)
    hard1, hard2 = nbad(a1), nbad(a2)

    def med(arm, scene):
        vals = sorted(len(t) for (c, s), t in arm["texts"].items() if s == scene)
        return vals[len(vals) // 2]

    lines = []
    E = lines.append
    E("# eval / REPORT-ab")
    E("")
    E("> **这是回归验证。** 同一批 120 条上 v1 → v2 的对比，看的是「已知的错有没有修掉、有没有改出新错」。")
    E(">")
    E("> 两臂同一输入（`eval/evalset.csv`，40 款 × 3 场景 = %d 条），唯一变量是提示词版本。" % a1["n"])
    E("> v1 基线冻结在 `.scratch/eval-run.xlsx`（**未重跑**），v2 输出 `.scratch/ab-run-v2b.xlsx`。")
    E(">")
    E("> **v2 跑了两轮**：v2-1（`.scratch/ab-run-v2.xlsx`）在抽检时发现 2 条详情把写作指令抄进了正文")
    E("> （序号 107、110 出现“不承诺显瘦或显高效果”），改提示词后重跑得 v2-2，本报告用 v2-2。")
    E("> 这件事本身就是抽检的意义：a–e 全过，不代表文案能上刊。")
    E(">")
    E("> **未做泛化验证**：没有一套没参与改写的商品集，也没有真实商家数据，所以本报告不预测新商品上的表现。")
    E("> 另有一轮字段扰动（30 条）做鲁棒性检查，见 `eval/REPORT-perturb.md`。")
    E("")
    E("## 一、判定线逐条对照")
    E("")
    E("| # | 判定线 | 要求 | v2 实测 | 结论 |")
    E("|---|---|---|---|---|")
    E("| a | 硬合规 4 项 | 0 命中 | %d 命中（极限词 %d / 编造面料 %d / 禁用宣称 %d / 格式 %d） | %s |"
      % (hard2, len(a2["hard"]["极限词"]), len(a2["hard"]["编造面料"]),
         len(a2["hard"]["禁用宣称"]), len(a2["hard"]["格式"]), "✅" if hard2 == 0 else "❌"))
    E("| b | R1 洗护自洽 | 0 命中 | %d 命中 | %s |" % (q2["R1 洗护自洽"], "✅" if q2["R1 洗护自洽"] == 0 else "❌"))
    E("| c | R2 结论无据 | ≤ 1 命中 | %d 命中 | %s |" % (q2["R2 结论无据"], "✅" if q2["R2 结论无据"] <= 1 else "❌"))
    E("| d | 格式 | 120/120 通过 | %d/%d | %s |"
      % (a2["n"] - len({(x[0], x[1]) for x in a2["hard"]["格式"]}), a2["n"],
         "✅" if not a2["hard"]["格式"] else "❌"))
    E("| e | 不回归 | R1/R2 命中不得落在验收集以外 | 验收集外 %d 条%s | %s |"
      % (len(outside), "（%s）" % outside if outside else "", "✅" if not outside else "❌"))
    E("")
    verdict = (hard2 == 0 and q2["R1 洗护自洽"] == 0 and q2["R2 结论无据"] <= 1
               and not a2["hard"]["格式"] and not outside)
    E("**总判：%s**" % ("v2 赢" if verdict else "v2 判负"))
    E("")
    E("## 二、两臂对比")
    E("")
    E("| 指标 | v1 | v2 |")
    E("|---|---|---|")
    E("| 硬合规命中条数 | %d | %d |" % (hard1, hard2))
    E("| R1 洗护自洽 | %d | %d |" % (q1["R1 洗护自洽"], q2["R1 洗护自洽"]))
    E("| R2 结论无据 | %d | %d |" % (q1["R2 结论无据"], q2["R2 结论无据"]))
    E("| 成本（元） | %.4f | %.4f |" % (a1["cost"], a2["cost"]))
    E("| 单条成本（元） | %.5f | %.5f |" % (a1["cost"] / a1["n"], a2["cost"] / a2["n"]))
    E("| 标题字数（中位） | %d | %d |" % (med(a1, "标题"), med(a2, "标题")))
    E("| 五点字数（中位） | %d | %d |" % (med(a1, "五点"), med(a2, "五点")))
    E("| 详情字数（中位） | %d | %d |" % (med(a1, "详情"), med(a2, "详情")))
    E("")
    E("> 五点字数掉这么多是**拆分**造成的（依据搬去独立列），不是内容缩水：卖点仍是 5 行。")
    E("> 详情字数 %+d 字，说明约束没有把文案逼瘦。" % (med(a2, "详情") - med(a1, "详情")))
    E("")
    E("## 三、抽检 30 条（v1 / v2 并排）")
    E("")
    E("机器只能证明**错少了**，证明不了**写好了**。所以抽 30 条人读，重点看**洗护段**和**五点**有没有被写瘪：")
    E("原缺陷 10 条全抽（%s）+ 五点 10 条 + 随机 10 条（seed %d）。" % (VERIFIED, SEED))
    E("")
    rnd = random.Random(SEED)
    rest = [i for i in range(1, 121) if i not in VERIFIED]
    five_pts = sorted(rnd.sample([i for i in rest if order[i][1] == "五点"], 10))
    left = [i for i in rest if i not in five_pts]
    spot = VERIFIED + five_pts + sorted(rnd.sample(left, 10))
    for no in spot:
        code, scene = order[no]
        E("### 序号 %d · %s · %s" % (no, code, scene))
        E("")
        E("**v1**")
        E("")
        E("```text")
        E(a1["texts"].get((code, scene), "").strip())
        E("```")
        E("")
        E("**v2**")
        E("")
        E("```text")
        E(a2["texts"].get((code, scene), "").strip())
        E("```")
        E("")
    E("## 四、抽检结论")
    E("")
    E("**没有被写瘪。** 详情中位 %d 字（v1 %d，%+d）；洗护段不是被砍成“干洗”两个字，而是把「水洗流程」"
      "换成了「送干洗 + 局部处理 + 存放」，条目数没少。五点从带依据的一行变成 5 行短句，是拆分的结果，不是删内容。"
      % (med(a2, "详情"), med(a1, "详情"), med(a2, "详情") - med(a1, "详情")))
    E("")
    E("**但抽检也翻出一类新毛病：单层款被标“外层”。** 序号 31、32、77、100、108 的克重/面料句写成"
      "“320g 外层中厚”“外层为涤纶100%”“秋冬单穿或做外层”，而这几款的面料本来是单层的（没有外层/里布之分）。"
      "这是 v2 新加的「对象绑定」规则被**过度应用**：规则要的是三层复合款点明部件，模型把它当成了通用前缀。")
    E("")
    E("不构成合规问题（不违规、不编造），但上架读着别扭，算 v2.1 的措辞打磨项。**本轮按要求不改提示词**，留到下一轮。")
    E("")
    E("另：五点第 5 条普遍偏短（“可机洗”“干洗”两三个字），能过规则但不耐读，同属打磨项。")
    E("")
    E("## 五、这套判定证明不了什么")
    E("")
    E("1. **只对同集有效**：v2 是在这 120 条上改出来的，同集成绩好看是必然的。")
    E("2. **只覆盖 10 条**：12 条缺陷里，机器覆盖 10 条（R1 五 + R2 五）。序号 **85（克重表述空泛）、117（及地/不拖地矛盾）、34（对象错位）** 机器判不了，只能靠抽检和下一轮评审。")
    E("3. **软化说法判不全**：「减少起毛」这类写在养护语境里的说法，规则故意不判（它不是承诺），所以 v2 里若出现，机器不会拦。")
    E("4. **两臂格式口径不同**：v1 用「每行含 依据：」，v2 用「卖点不含依据 + 依据块 5 行」。两臂的「格式」列不可直接横比。")
    E("")
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    print("硬合规 v1/v2: %d/%d" % (hard1, hard2))
    print("R1 v1/v2: %d/%d   R2 v1/v2: %d/%d" % (q1["R1 洗护自洽"], q2["R1 洗护自洽"],
                                                q1["R2 结论无据"], q2["R2 结论无据"]))
    print("验收集外命中:", outside or "无")
    print("总判:", "v2 赢" if verdict else "v2 判负")
    print("抽检序号:", spot)
    print("报告:", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
