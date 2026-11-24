import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "report-html"
EXAMPLE = json.loads((SKILL / "assets" / "example-report.json").read_text(encoding="utf-8"))

CHART = {"type": "chart", "kind": "bar", "title": "점수", "labels": ["가", "나", "다"],
         "series": [{"name": "1차", "values": [3, 12.5, 1284]}]}

FLOWCHART = {"type": "diagram", "kind": "flowchart", "title": "로그인", "nodes": [
    {"id": "s", "label": "시작", "shape": "start"}, {"id": "q", "label": "비밀번호가 맞나?", "shape": "decision"},
    {"id": "ok", "label": "첫 화면으로 간다", "shape": "end"}, {"id": "retry", "label": "<다시> 입력한다"}],
    "edges": [{"from": "s", "to": "q"}, {"from": "q", "to": "ok", "label": "예"},
              {"from": "q", "to": "retry", "label": "아니오"}, {"from": "retry", "to": "q"}]}

STUDY = {
    "kind": "study",
    "title": "스택과 큐",
    "authors": ["홍길동"],
    "date": "2026-11-24",
    "summary": "스택은 나중에 넣은 것이 먼저 나온다.",
    "chapters": [
        {"role": "scope", "blocks": [{"type": "text", "text": "3주차 범위[^w3]"}]},
        {"role": "concepts", "blocks": [{"type": "terms", "items": [{"term": "스택", "desc": "LIFO"}]}]},
        {"role": "check", "blocks": [{"type": "check", "items": [{"q": "큐는?", "a": "FIFO"}]}]},
    ],
    "sources": [
        {"id": "w3", "title": "3주차 학습 자료", "note": "12쪽"},
        {"id": "extra", "title": "인용하지 않은 자료", "url": "https://example.com/a?b=1&c=2"},
    ],
}


def run(script, *args, skill=SKILL):
    return subprocess.run([sys.executable, str(skill / "scripts" / script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8")


def build(tmp_path, data, skill=SKILL):
    src, out = tmp_path / "report.json", tmp_path / "out.html"
    src.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return run("build.py", src, out, skill=skill), out


def test_example_is_current_and_verifies(tmp_path):
    result, out = build(tmp_path, EXAMPLE)
    assert result.returncode == 0, result.stdout + result.stderr
    assert out.read_text(encoding="utf-8") == (SKILL / "assets" / "example.html").read_text(encoding="utf-8")
    assert run("verify.py", out).returncode == 0


def test_skill_folder_works_alone(tmp_path):
    alone = tmp_path / "copied"
    shutil.copytree(SKILL, alone)
    result, out = build(tmp_path, STUDY, skill=alone)
    assert result.returncode == 0, result.stdout + result.stderr
    assert run("verify.py", out, skill=alone).returncode == 0


def test_every_source_is_listed_and_cited_ones_link(tmp_path):
    result, out = build(tmp_path, STUDY)
    page = out.read_text(encoding="utf-8")
    assert 'id="src-w3"' in page and 'id="src-extra"' in page
    assert '<a href="#src-w3" aria-label="출처 1">[1]</a>' in page
    assert "https://example.com/a?b=1&amp;c=2" in page
    assert "extra" in result.stdout


def test_markup_in_content_is_escaped(tmp_path):
    data = copy.deepcopy(STUDY)
    data["title"] = "<script>alert(1)</script>"
    data["chapters"][0]["blocks"][0]["text"] = '</section><img src=x onerror="a()"> <!--__TOC__-->'
    result, out = build(tmp_path, data)
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0, result.stdout
    assert "<script>alert(1)" not in page and "<img src=x" not in page
    assert run("verify.py", out).returncode == 0


@pytest.mark.parametrize("change, message", [
    (lambda d: d["chapters"].pop(2), "필수 챕터 check"),
    (lambda d: d["chapters"].reverse(), "앞에 와야 한다"),
    (lambda d: d["chapters"].insert(0, d["chapters"][0]), "하나만 쓴다"),
    (lambda d: d["chapters"][0].update(role="goal"), "chapters[0].role"),
    (lambda d: d["chapters"][0]["blocks"].append({"type": "text", "text": "[^none]"}), "[^none]"),
    (lambda d: d.update(sources=[]), "출처가 하나 이상"),
    (lambda d: d["sources"][1].update(url="javascript:alert(1)"), "sources[1].url"),
    (lambda d: d["chapters"][1]["blocks"].append({"type": "table", "columns": ["a", "b"], "rows": [["1"]]}), "칸 수"),
    (lambda d: d["chapters"][1]["blocks"].append({"type": "image", "src": "none.png", "alt": "그림"}), "이미지 파일이 없다"),
    (lambda d: d.update(kind="memo"), "kind"),
    (lambda d: d["chapters"][0]["blocks"].append({"type": "text", "text": "[^kim.2024]"}), "[^kim.2024]"),
    (lambda d: d["chapters"][0].update(role=["scope"]), "chapters[0].role"),
    (lambda d: d["chapters"][1]["blocks"].append({"type": "callout", "tone": ["key"], "text": "a"}), "tone"),
    (lambda d: d["chapters"][1]["blocks"].append({"type": "table", "columns": ["a"], "rows": [[None]]}), "문자열이나 숫자"),
    (lambda d: d["chapters"][1]["blocks"].append({**CHART, "series": [{"name": "a", "values": [1, "2", 3]}]}), "values[1]"),
    (lambda d: d["chapters"][1]["blocks"].append({**CHART, "series": [{"name": "a", "values": [1, 2]}]}), "개수가 같은"),
    (lambda d: d["chapters"][1]["blocks"].append({**CHART, "kind": "pie"}), "bar, line"),
    (lambda d: d["chapters"][1]["blocks"].append({**CHART, "series": [{"name": "a", "values": [1, -2, 3]}]}), "0 이상"),
    (lambda d: d["chapters"][1]["blocks"].append({**CHART, "series": [CHART["series"][0]] * 5}), "4개까지"),
    (lambda d: d["chapters"][1]["blocks"].append({"type": "diagram", "kind": "flow", "steps": [{"label": "a"}]}), "2개에서 8개"),
    (lambda d: d["chapters"][1]["blocks"].append({**CHART, "series": [{"name": "a", "values": [1e-320, 0, 0]}]}), "0.000001 이상"),
    (lambda d: d["chapters"][1]["blocks"].append({**CHART, "series": [{"name": "a", "values": [10 ** 400, 0, 0]}]}), "1,000조 이하"),
    (lambda d: d["chapters"][1]["blocks"].append({**CHART, "labels": ["가", "가", "다"]}), "항목 이름이 겹친다"),
    (lambda d: d["chapters"][1]["blocks"].append({**FLOWCHART, "edges": FLOWCHART["edges"][:2]}), "2개 이상"),
    (lambda d: d["chapters"][1]["blocks"].append({**FLOWCHART, "edges": FLOWCHART["edges"] + [{"from": "q", "to": "none"}]}), "서로 다른 id"),
    (lambda d: d["chapters"][1]["blocks"].append({**FLOWCHART, "edges": [{"from": "s", "to": "q"}, {"from": "q", "to": "ok"}, {"from": "q", "to": "retry", "label": "아니오"}]}), "edges[1].label"),
    (lambda d: d["chapters"][1]["blocks"].append({"type": "diagram", "kind": "tree", "root": {"children": []}}), "root.label"),
    (lambda d: d["chapters"][1]["blocks"].append({"type": "diagram", "kind": "timeline", "items": [{"label": "a"}]}), "when"),
])
def test_invalid_report_is_rejected_without_output(tmp_path, change, message):
    data = copy.deepcopy(STUDY)
    change(data)
    result, out = build(tmp_path, data)
    assert result.returncode == 1
    assert message in result.stdout
    assert not out.exists()


def test_operators_and_css_in_text_survive(tmp_path):
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"] += [
        {"type": "text", "text": "2**10 = 1024, 3**2 = 9 그리고 **굵게**는 된다"},
        {"type": "code", "text": '@import url("a.css");\nbackground:url(https://example.com/a.png)'},
    ]
    result, out = build(tmp_path, data)
    page = out.read_text(encoding="utf-8")
    assert "2**10 = 1024, 3**2 = 9" in page and "<strong>굵게</strong>는" in page
    assert run("verify.py", out).returncode == 0


def test_image_is_embedded(tmp_path):
    (tmp_path / "fig.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"/>', encoding="utf-8")
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"].append({"type": "image", "src": "fig.svg", "alt": "그림", "caption": "설명"})
    result, out = build(tmp_path, data)
    assert result.returncode == 0, result.stdout
    assert '<img src="data:image/svg+xml;base64,' in out.read_text(encoding="utf-8")
    assert run("verify.py", out).returncode == 0


def test_chart_keeps_every_value_and_scales_bars(tmp_path):
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"] += [
        {**CHART, "unit": "점", "highlight": "다"},
        {**CHART, "kind": "line", "series": [{"name": "1차", "values": [3, 12.5, 1284]}, {"name": "2차", "values": [-5, 0, 40]}]},
    ]
    result, out = build(tmp_path, data)
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0, result.stdout
    assert page.count("<td>1,284</td>") == 2 and "<td>12.5</td>" in page and "<td>-5</td>" in page
    assert 'class="s1" style="--f:1.0000"' in page and page.count('class="mute"') == 2
    assert page.count('<polyline class="line') == 2 and '<ul class="legend for-line">' in page
    assert run("verify.py", out).returncode == 0


def test_diagrams_render_every_node(tmp_path):
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"] += [
        {"type": "diagram", "kind": "flow", "steps": [{"label": "하나"}, {"label": "둘", "desc": "<b>설명</b>"}]},
        {"type": "diagram", "kind": "tree", "root": {"label": "뿌리", "children": [{"label": "가지", "children": [{"label": "잎"}]}]}},
        {"type": "diagram", "kind": "timeline", "items": [{"when": "3월", "label": "시작", "status": "done"}, {"when": "6월", "label": "끝"}]},
    ]
    result, out = build(tmp_path, data)
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0, result.stdout
    for word in ("하나", "둘", "뿌리", "가지", "잎", "시작", "끝", "&lt;b&gt;설명&lt;/b&gt;"):
        assert word in page
    assert '<li class="done">' in page and '<ol class="flow row"' in page
    assert run("verify.py", out).returncode == 0


def test_small_values_and_deep_tree_edges(tmp_path):
    data = copy.deepcopy(STUDY)
    leaf = {"label": "넷", "children": []}
    data["chapters"][1]["blocks"] += [
        {**CHART, "kind": "line", "highlight": None, "series": [{"name": "가", "values": [0.001, 0.002, -0.0035]}]},
        {**CHART, "labels": [" 가 ", "나", "다"], "highlight": " 가 ", "series": [{"values": [1234567.89, 2, 3]}]},
        {"type": "diagram", "kind": "tree", "root": {"label": "하나", "children": [{"label": "둘", "children": [{"label": "셋", "children": [leaf]}]}]}},
    ]
    del data["chapters"][1]["blocks"][-3]["highlight"]
    result, out = build(tmp_path, data)
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0, result.stdout
    assert "<td>0.001</td>" in page and "<td>-0.0035</td>" in page and "<td>1,234,567.89</td>" in page
    assert page.count('class="mute"') == 2 and "넷" in page


def test_flowchart_draws_every_node_and_edge_including_loops(tmp_path):
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"] += [FLOWCHART, FLOWCHART]
    result, out = build(tmp_path, data)
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0, result.stdout
    assert page.count('<path class="edge"') == 8 and page.count("<polygon") == 2
    assert page.count('class="node-label"') == 8 and "&lt;다시&gt; 입력한다" in page
    assert 'id="fc1"' in page and 'id="fc2"' in page and "url(#fc2)" in page
    assert "다시&gt; 입력한다 다음 비밀번호가 맞나?" in page
    assert run("verify.py", out).returncode == 0


def test_flowchart_starts_at_start_node_and_separates_branch_labels(tmp_path):
    data = copy.deepcopy(STUDY)
    shuffled = {**FLOWCHART, "nodes": FLOWCHART["nodes"][::-1]}
    three = {"type": "diagram", "kind": "flowchart", "nodes": [
        {"id": "q", "label": "어느 쪽?", "shape": "decision"}, {"id": "a", "label": "가"}, {"id": "b", "label": "나"}, {"id": "c", "label": "다"}],
        "edges": [{"from": "q", "to": "a", "label": "하나"}, {"from": "q", "to": "b", "label": "둘"}, {"from": "q", "to": "c", "label": "셋"}]}
    data["chapters"][1]["blocks"] += [FLOWCHART, shuffled, three,
                                      {**CHART, "kind": "line", "series": [{"name": "가", "values": [0, 0, 0]}]}]
    result, out = build(tmp_path, data)
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0, result.stdout
    import re
    charts = re.findall(r'<div class="flowchart.*?</svg>', page, re.S)
    rects = [re.findall(r'<rect class="node (\w+)" x="[\d.]+" y="([\d.]+)"', c) for c in charts]
    assert all(min(r, key=lambda t: float(t[1]))[0] == "start" for r in rects[:2])
    spots = re.findall(r'<text class="edge-label" x="([\d.-]+)" y="([\d.-]+)"', charts[2])
    assert len(set(spots)) == 3
    assert ">-1<" not in page.split('class="plot')[-1].split("</svg>")[0]


@pytest.mark.parametrize("name", ["research", "study"])
def test_qa_fixtures_build_and_verify(tmp_path, name):
    out = tmp_path / "out.html"
    result = run("build.py", SKILL / "assets" / "qa" / (name + ".json"), out)
    assert result.returncode == 0, result.stdout
    assert run("verify.py", out).returncode == 0


def test_start_node_stays_on_top_when_a_loop_returns_to_it(tmp_path):
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"].append({"type": "diagram", "kind": "flowchart", "nodes": [
        {"id": "x", "label": "다른 입구"}, {"id": "s", "label": "시작", "shape": "start"}, {"id": "a", "label": "가"}, {"id": "b", "label": "나"}],
        "edges": [{"from": "s", "to": "a"}, {"from": "a", "to": "b"}, {"from": "b", "to": "s"}, {"from": "x", "to": "b"}]})
    data["chapters"][1]["blocks"].append({**CHART, "kind": "line", "series": [{"name": "가", "values": [0.000001, 0.000005, 0.000009]}]})
    result, out = build(tmp_path, data)
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0, result.stdout
    import re
    ys = {kind: float(y) for kind, y in re.findall(r'<rect class="node (\w+)" x="[\d.]+" y="([\d.]+)"', page)}
    assert ys["start"] == 0.0
    ticks = re.findall(r'<text class="tick" x="\d+" y="[\d.]+" text-anchor="end">([^<]+)</text>', page)
    assert len(set(ticks)) == len(ticks) and "0.000003" not in ticks


def test_loop_from_the_last_row_stays_inside_the_flowchart(tmp_path):
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"].append({"type": "diagram", "kind": "flowchart", "nodes": [
        {"id": "s", "label": "시작", "shape": "start"}, {"id": "a", "label": "가"}, {"id": "b", "label": "나"}],
        "edges": [{"from": "s", "to": "a"}, {"from": "a", "to": "b"}, {"from": "b", "to": "a"}]})
    result, out = build(tmp_path, data)
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0, result.stdout
    import re
    x, y, w, h = map(float, re.search(r'<svg viewBox="([-\d. ]+)" style="--w', page).group(1).split())
    loop = re.findall(r'<path class="edge" d="(M[^"]*H[^"]*V[^"]*H[^"]*)"', page)[-1]
    assert max(float(v) for v in re.findall(r"V([\d.]+)", loop)) <= y + h
