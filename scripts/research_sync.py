# -*- coding: utf-8 -*-
"""
把研究结论（research_findings.json）渲染成 index.html 里的「研究结论同步」区块。

设计要点：
1. 幂等：每次先删掉旧区块再重新注入。
2. 与 daily_predict.py 共存：daily 注入在 <header class="hero"> 之前，
   本脚本在 daily 之后执行，因此本区块稳定排在「今日预测」下面。
3. 只读 research_findings.json，不改任何选码逻辑。
"""
import io
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
JSON_PATH = os.path.join(HERE, "research_findings.json")
HTML_PATH = os.path.join(ROOT, "index.html")

START = "<!--RESEARCH-START-->"
END = "<!--RESEARCH-END-->"


def _pill(text, cls):
    return '<span class="pill %s">%s</span>' % (cls, text)


def build_block(d):
    core, base, trend, kv, ns = d["core"], d["baseline"], d["trend"], d["kill_verdict"], d["note_structure"]

    win_html = "".join(
        '<tr><td>%s</td><td class="num">%d</td><td class="num">%d</td>'
        '<td class="num"><b>%.2f%%</b></td><td class="num">%.2f 元</td></tr>'
        % (w["name"], w["n"], w["hit"], w["rate"], w["breakeven"])
        for w in d["windows"]
    )
    eff_html = "".join(
        '<tr><td>%d 码</td><td class="num">%.2f%%</td><td class="num">%d 元</td><td class="num">%.4f</td></tr>'
        % (e["codes"], e["rate"], e["cost"], e["eff"])
        for e in ns["efficiency_2026"]
    )
    risk_html = "".join(
        '<tr><td>%s</td><td>%s</td><td>%s</td></tr>'
        % (_pill(r["id"], "bad" if r["level"] == "high" else "warn"), r["what"], r["impact"])
        for r in d["risks"]
    )
    dep_html = "".join(
        '<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (x["what"], x["detail"], x["verdict"])
        for x in d["deprecated"]
    )

    t3, t2, t7 = trend["digit3"], trend["digit2"], trend["digit7"]

    # 俞的方法：重点参考（只同步结论，不改选码）
    yu = d.get("yu_method")
    yu_html = ""
    if yu:
        lm = yu["ladder_7_8_9"]
        bp = lm["by_period"]
        vs_fixed = {"full": lm["vs_fixed_full_pp"], "2020+": lm["vs_fixed_2020plus_pp"],
                    "2026": lm["vs_fixed_2026_pp"]}
        rows = "".join(
            '<tr><td>%s</td><td class="num">%.2f%%</td><td class="num">%.2f 元</td>'
            '<td class="num">%+.2fpp</td></tr>'
            % (lab, bp[lab]["rate"], bp[lab]["avg_cost"], vs_fixed.get(lab, 0.0))
            for lab in ("full", "2020+", "2026") if lab in bp
        )
        big = yu["big3_only"]
        big_rows = "".join(
            '<tr><td>%s</td><td class="num">%d</td><td class="num">%.2f%%</td>'
            '<td class="num">%s</td></tr>'
            % (lab, v["n"], v["rate"],
               ("%.2f%%" % v["base"]) if isinstance(v.get("base"), (int, float)) else "—")
            for lab, v in big["by_period"].items()
        )
        yu_html = (
            '<div class="card"><h3>四、俞的方法 · 重点参考</h3>'
            '<p class="lede">按用户要求把俞的核心方法正式合入研究结论。'
            '这些是出票/择时方式，选码仍固定 01245689，不改任何选码逻辑。</p>'
            '<table><thead><tr><th>阶梯出票（7→8→9 码，中一次回落）</th>'
            '<th class="num">命中率</th><th class="num">均成本</th><th class="num">对固定</th></tr></thead>'
            '<tbody>%s</tbody></table>'
            '<div class="note">全期3期内中一次 <b>%.2f%%</b>、7期内 <b>%.2f%%</b>；'
            '但优势集中在早期，%s。</div>'
            '<table style="margin-top:10px"><thead><tr><th>上期三码全≥5 才买</th>'
            '<th class="num">期数</th><th class="num">命中率</th><th class="num">同期基准</th></tr></thead>'
            '<tbody>%s</tbody></table>'
            '<div class="note">全期 %d 期（占 12.9%%），命中 %.2f%%，回撤约为固定 8 码的 1/9；'
            '属“少买”而非“更准”。</div>'
            '<table style="margin-top:10px"><thead><tr><th>其他俞式条件</th><th class="num">实测</th></tr></thead>'
            '<tbody>'
            '<tr><td>8 码没中转 9 码兜底</td><td class="num">%.2f%%（%d 期）</td></tr>'
            '<tr><td>含 3 时下期带 0/1/2</td><td class="num">%.2f%%</td></tr>'
            '<tr><td>含 0 和 9 时下期无 0</td><td class="num">%.2f%%</td></tr>'
            '<tr><td>含 2（长期）</td><td class="num">%.2f%%</td></tr>'
            '</tbody></table></div>'
            % (rows, lm["cover3"], lm["cover7"], lm["recheck"],
               big_rows, big["full_n"], big["full_rate"],
               yu["fallback9"]["rate"], yu["fallback9"]["n"],
               yu["other"]["含3时下期带012"], yu["other"]["含0和9时下期无0"],
               yu["other"]["含2长期率"])
        )

    # 融合层：四层决策（选码/码数/时机/退出）
    fu = d.get("fusion_layer")
    fu_html = ""
    if fu:
        _lyr = "".join(
            '<tr><td><b>%s</b><br><span style="font-size:11.5px;color:#64748b">%s</span></td>'
            '<td>%s</td></tr>' % (L["title"], L["id"], L["action"])
            for L in fu["layers"]
        )
        _forb = "".join(
            '<tr><td>%s</td><td style="font-size:11.5px;color:#64748b">%s</td></tr>'
            % (F["what"], F["why"]) for F in fu["forbidden"]
        )
        _pos = "".join(
            '<tr><td>%s</td><td class="num">%s</td><td style="font-size:11.5px">%s</td></tr>'
            % (V["what"], V["effect"], V["usable"]) for V in fu["verified_positive"]
        )
        _mask = "".join(
            '<tr><td>%s</td><td class="num">%d 注</td><td class="num">%d 元</td>'
            '<td class="num">%.2f%%</td><td class="num">%+.2f</td><td class="num">%+.2f</td>'
            '<td class="num">%+.2f</td></tr>'
            % (k, v["notes"], v["cost"], v["rate_full"], v["pnl_173"], v["pnl_300"], v["pnl_333"])
            for k, v in fu["layers"][1]["table"].items()
        )
        _be = " / ".join("%s %.1f元" % (k, v)
                         for k, v in fu["layers"][2]["breakeven"].items())
        _ru = "".join(
            '<tr><td>%s</td><td class="num">%+.1f 元</td><td class="num">%.1f%%</td><td>%s</td></tr>'
            % (k, v["mean"], v["loss_prob"],
               "★最优" if v.get("best") else ("✗最差" if v.get("worst") else ""))
            for k, v in fu["layers"][3]["rules"].items()
        )
        fu_html = (
            '<div class="card"><h3>零、1126 融合算法 %s · 四层决策</h3>'
            '<p class="lede">%s。版本 %s，更新于 %s。</p>'
            '<table><thead><tr><th>层</th><th>该怎么做</th></tr></thead><tbody>%s</tbody></table>'
            '<h4 style="margin:16px 0 6px;font-size:13.5px">码数对照（保本线随码数剧变）</h4>'
            '<table><thead><tr><th>方案</th><th class="num">注数</th><th class="num">成本</th>'
            '<th class="num">全期命中</th><th class="num">173元/期</th><th class="num">300元/期</th>'
            '<th class="num">333元/期</th></tr></thead><tbody>%s</tbody></table>'
            '<div class="note">保本所需赔付：%s。'
            '即常规 173 元档在任何年代都亏，必须踩派奖档。</div>'
            '<h4 style="margin:16px 0 6px;font-size:13.5px">退出规则（蒙特卡洛 10000 次，40期派奖窗、300元档）</h4>'
            '<table><thead><tr><th>规则</th><th class="num">平均盈亏</th><th class="num">亏损概率</th><th></th></tr></thead>'
            '<tbody>%s</tbody></table>'
            '<div class="note warn">连未中停手最差（48.2%%），因为它把亏损锁死却不给回本机会。</div>'
            '<h4 style="margin:16px 0 6px;font-size:13.5px">已验证有效（可观察，但不足盈利）</h4>'
            '<table><thead><tr><th>现象</th><th class="num">效果</th><th>可用性</th></tr></thead><tbody>%s</tbody></table>'
            '<h4 style="margin:16px 0 6px;font-size:13.5px">绝对禁止</h4>'
            '<table><thead><tr><th>做法</th><th>实测理由</th></tr></thead><tbody>%s</tbody></table>'
            '<div class="note" style="margin-top:10px;margin-bottom:0;background:#eff6ff;'
            'border-left:3px solid #2563eb"><b>一句话用法：</b>%s</div></div>'
            % (fu["version"], fu["principle"], fu["version"], fu["updated"],
               _lyr, _mask, _be, _ru, _pos, _forb, fu["summary_line"])
        )

    p = []
    p.append(START)
    p.append('<div class="wrap" style="padding-top:16px">')
    p.append('<section id="research">')
    p.append('<h2><span class="n">◎</span>研究结论同步 · 选码方向不变（自动更新）</h2>')
    p.append(
        '<p class="lede">本区块由研究流水线自动生成，数据止于第 %s 期（共 %d 期）。只同步结论，不改选码逻辑。'
        '选码固定 <b class="mono">%s</b>（杀 %s），%d 注 / %d 元。%s。</p>'
        % (d["data_end_issue"], d["data_periods"], core["select"], core["kill"],
           core["notes"], core["cost_per_period"], d["data_audit"]["note"])
    )

    if fu_html:
        p.append(fu_html)


    # 一
    p.append('<div class="card"><h3>一、当前该怎么做</h3>')
    p.append('<table><thead><tr><th>项目</th><th>结论</th></tr></thead><tbody>')
    p.append(
        '<tr style="background:#f0fdf6"><td><b>选码</b></td><td>维持 <b class="mono">%s</b>，%d 注，%d 元／期。'
        '<b>不加注、不换码、不倍投。</b></td></tr>'
        % (core["select"], core["notes"], core["cost_per_period"])
    )
    p.append(
        '<tr><td><b>杀号</b></td><td>继续杀 <b class="mono">%s</b>。2026 年杀码对排名 <b>%s</b>（%.2f%%），'
        '近 100 期排名 <b>%s</b>（%.2f%%）。</td></tr>'
        % (core["kill"], kv["kill37_rank_2026"], kv["kill37_rate_2026"],
           kv["kill37_rank_last100"], kv["kill37_rate_last100"])
    )
    p.append('<tr><td><b>换码验证</b></td><td>%s</td></tr>' % kv["switch_test"])
    p.append('<tr><td><b>注数效率</b></td><td>%s</td></tr>' % ns["verdict"])
    p.append('<tr><td><b>数据地基</b></td><td>%s</td></tr>' % d["data_audit"]["note"])
    p.append('</tbody></table></div>')

    # 二
    p.append('<div class="card"><h3>二、各时间窗口命中与保本</h3>')
    p.append('<table><thead><tr><th>窗口</th><th class="num">期数</th><th class="num">命中</th>'
             '<th class="num">命中率</th><th class="num">保本单注</th></tr></thead><tbody>')
    p.append(win_html)
    p.append('</tbody></table>')
    p.append(
        '<div class="note" style="margin-top:10px;margin-bottom:0">全期基准 <b>%.2f%%</b>（%d/%d），'
        '保本单注 <b>%.2f 元</b>。命中率随时间上升，保本线同步下移；最近 100 期样本小（45.00%%），'
        '仅作对照不作定论。</div></div>'
        % (base["full_rate"], base["full_hit"], base["full_den"], d["breakeven_full"])
    )

    # 三
    p.append('<div class="card"><h3>三、命中率为什么在上升</h3>')
    p.append('<table><thead><tr><th>指标</th><th class="num">早期</th><th class="num">近年</th>'
             '<th>说明</th></tr></thead><tbody>')
    p.append(
        '<tr><td>组六中 8 码占比</td><td class="num">%.2f%%</td><td class="num">%.2f%%</td>'
        '<td>台阶发生在 %s 年，非单年拉高（2020-2025 为 %.2f%%）</td></tr>'
        % (trend["share8_early"], trend["share8_recent"], trend["share8_step_year"],
           trend["share8_2020_2025"])
    )
    p.append(
        '<tr><td>数字 3 出现率</td><td class="num">%.2f%%</td><td class="num">%.2f%%</td>'
        '<td>持续走冷；8 码不含 3，故命中率上升</td></tr>' % (t3["early"], t3["y2026"])
    )
    p.append(
        '<tr><td>数字 2 出现率</td><td class="num">%.2f%%</td><td class="num">%.2f%%</td>'
        '<td>持续走热；8 码含 2</td></tr>' % (t2["early"], t2["y2026"])
    )
    p.append(
        '<tr><td>数字 7 出现率</td><td class="num">%.2f%%</td><td class="num">%.2f%%</td>'
        '<td>2026 全年 %.2f%%，近 50 期仅 %.2f%%</td></tr>'
        % (t7["early"], t7["y2026"], t7["y2026"], t7["last50"])
    )
    p.append('</tbody></table>')
    p.append('<div class="note" style="margin-top:10px;margin-bottom:0">%s。</div></div>' % trend["cause"])

    if yu_html:
        p.append(yu_html)

    # 五
    p.append('<div class="card"><h3>五、需要盯的风险</h3>')
    p.append('<table><thead><tr><th>级别</th><th>现象</th><th>影响</th></tr></thead><tbody>')
    p.append(risk_html)
    p.append('</tbody></table></div>')

    # 六
    p.append('<div class="card"><h3>六、已验证不可用（别再试）</h3>')
    p.append('<table><thead><tr><th>方向</th><th>实测</th><th>结论</th></tr></thead><tbody>')
    p.append(dep_html)
    p.append('</tbody></table>')
    p.append(
        '<div class="note warn" style="margin-top:10px;margin-bottom:0">共 %d 条研究结论入库，'
        '其中「可升级为生产方案」<b>%d 条</b>。本页所有数字均经独立复算，'
        '与子任务报数不一致时一律以复算为准。</div></div>'
        % (d.get("finding_count", 72), d["gates"]["verified_ok"])
    )

    p.append('</section></div>')
    p.append(END)
    return "\n".join(p)


def inject(html_path=HTML_PATH):
    with io.open(JSON_PATH, encoding="utf-8") as f:
        d = json.load(f)
    block = build_block(d)

    with io.open(html_path, "r", encoding="utf-8") as f:
        doc = f.read()

    old_len = len(doc)
    doc = re.sub(
        r'<div class="wrap" style="padding-top:16px">\s*' + re.escape(START) + r".*?" + re.escape(END) + r"\s*</div>\n?",
        "", doc, flags=re.S,
    )
    doc = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", "", doc, flags=re.S)
    removed = old_len - len(doc)

    # 插在「一句话结论」(id="verdict") 之前：今日预测 → 研究结论 → 正文
    anchor = None
    for cand in ('<section id="verdict"', '<header class="hero"'):
        p = doc.find(cand)
        if p >= 0:
            anchor = p
            break
    if anchor is None:
        raise RuntimeError("index.html 中找不到注入点")
    doc = doc[:anchor] + block + "\n" + doc[anchor:]

    if 'href="#research"' not in doc:
        navidx = doc.find('<a href="#daily" class="hot">')
        if navidx >= 0:
            end_a = doc.find("</a>", navidx) + len("</a>")
            doc = doc[:end_a] + '\n<a href="#research" class="hot">◎ 研究结论</a>' + doc[end_a:]

    with io.open(html_path, "w", encoding="utf-8") as f:
        f.write(doc)
    return removed


def main():
    removed = inject()
    print("RESEARCH_SYNC: 已注入研究结论区块（清理旧块 %d 字节）" % removed)


if __name__ == "__main__":
    main()
