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


def run(script, *args, skill=SKILL, env=None):
    return subprocess.run([sys.executable, str(skill / "scripts" / script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", env=env)


def build(tmp_path, data, skill=SKILL, bake=False, env=None):
    """bake=False면 브라우저가 있는 환경에서도 Mermaid를 내장해 결과가 같게 한다."""
    src, out = tmp_path / "report.json", tmp_path / "out.html"
    src.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return run("build.py", src, out, *([] if bake else ["--no-bake"]), skill=skill, env=env), out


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


@pytest.mark.parametrize("name", ["research", "study", "fit"])
def test_qa_fixtures_build_and_verify(tmp_path, name):
    out = tmp_path / "out.html"
    result = run("build.py", SKILL / "assets" / "qa" / (name + ".json"), out, "--no-bake")
    assert result.returncode == 0, result.stdout
    assert run("verify.py", out).returncode == 0


COMPONENT = {"type": "diagram", "kind": "component", "groups": [{"id": "app", "label": "앱"}, {"id": "ui", "label": "화면", "parent": "app"}],
             "nodes": [{"id": "u", "label": "사용자", "shape": "actor"}, {"id": "a", "label": "등록", "group": "ui"},
                       {"id": "d", "label": "저장소", "shape": "db", "group": "app"}],
             "edges": [{"from": "u", "to": "a"}, {"from": "a", "to": "d", "label": "저장", "dashed": True}]}
SEQUENCE = {"type": "diagram", "kind": "sequence", "participants": [{"id": "a", "label": "화면"}, {"id": "b", "label": "서버"}],
            "messages": [{"from": "a", "to": "b", "text": "요청: 값; 포함"}, {"from": "b", "to": "a", "text": "응답", "kind": "reply"},
                         {"kind": "note", "over": ["a", "b"], "text": "끝"}]}


def mermaid_sources(page):
    import html as html_lib
    import re
    return [html_lib.unescape(src) for src in re.findall(r'<pre class="mermaid">(.*?)</pre>', page, re.S)]


def test_mermaid_source_is_generated_from_nodes_and_edges(tmp_path):
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"] += [FLOWCHART, COMPONENT, SEQUENCE]
    result, out = build(tmp_path, data)
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0, result.stdout
    flow, comp, seq = mermaid_sources(page)
    assert flow.splitlines()[0] == "flowchart TD" and 'n0(["시작"]):::term' in flow and "):::done" in flow and 'n1{{"비밀번호가 맞나?"}}:::ask' in flow
    assert 'n1 -->|"아니오"| n3' in flow and "n3 --> n1" in flow and '"#lt;다시#gt; 입력한다"' in flow
    assert comp.splitlines()[0] == "flowchart LR" and 'subgraph g0["앱"]' in comp and 'subgraph g1["화면"]' in comp
    assert comp.count("end") == 2 and 'n2[("저장소")]:::store' in comp and 'n1 -.->|"저장"| n2' in comp
    assert seq.splitlines()[:3] == ["sequenceDiagram", "  participant p0 as 화면", "  participant p1 as 서버"]
    assert "  p0->>p1: 요청#58; 값#59; 포함" in seq and "  p1-->>p0: 응답" in seq and "  Note over p0,p1: wrap: 끝" in seq
    assert "다시&gt; 입력한다 다음 비밀번호가 맞나?" in page and "화면가 서버에게" in page
    assert page.count('role="img" aria-label="로그인"') == 1 and 'aria-label="시퀀스 다이어그램"' in page
    assert run("verify.py", out).returncode == 0


def test_mermaid_is_embedded_only_when_a_diagram_needs_it(tmp_path):
    plain, out = build(tmp_path, STUDY)
    assert "data-mermaid" not in out.read_text(encoding="utf-8") and out.stat().st_size < 200_000
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"].append(SEQUENCE)
    result, out = build(tmp_path, data)
    page = out.read_text(encoding="utf-8")
    assert page.count('<script data-mermaid="') == 1 and out.stat().st_size > 2_000_000
    assert "<script src" not in page and run("verify.py", out).returncode == 0


@pytest.mark.parametrize("block, message", [
    ({**COMPONENT, "groups": [{"id": "app", "label": "앱", "parent": "ui"}, {"id": "ui", "label": "화면", "parent": "app"}]}, "서로를 품을 수 없다"),
    ({**COMPONENT, "nodes": COMPONENT["nodes"] + [{"id": "z", "label": "없는 묶음", "group": "none"}]}, "nodes(z).group"),
    ({**COMPONENT, "direction": "RL"}, "direction"),
    ({**SEQUENCE, "participants": [{"id": "a", "label": "화면"}]}, "2명에서 8명"),
    ({**SEQUENCE, "messages": [{"from": "a", "to": "c", "text": "x"}]}, "participants에 있는 id"),
    ({**SEQUENCE, "messages": [{"kind": "note", "over": ["a", "b", "a"], "text": "x"}]}, "한두 개"),
    ({**FLOWCHART, "kind": "mindmap"}, "flow, flowchart, component, sequence, tree, timeline"),
    ({**COMPONENT, "edges": [{"from": "u", "to": "a", "dashed": "false"}]}, "true 또는 false"),
    ({**SEQUENCE, "numbered": "no"}, "numbered"),
    ({**COMPONENT, "groups": COMPONENT["groups"] + [{"id": "empty", "label": "빈 묶음"}]}, "하나 이상 들어 있어야"),
    ({**COMPONENT, "groups": [{"id": "app", "label": "가" * 31}, COMPONENT["groups"][1]]}, "30자까지"),
])
def test_invalid_mermaid_diagrams_are_rejected(tmp_path, block, message):
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"].append(block)
    result, out = build(tmp_path, data)
    assert result.returncode == 1 and message in result.stdout and not out.exists()


def test_text_that_looks_like_mermaid_syntax_stays_literal(tmp_path):
    data = copy.deepcopy(STUDY)
    risky = {**SEQUENCE, "participants": [{"id": "a", "label": "진행 100%% 완료"}, {"id": "b", "label": "A & B"}],
             "messages": [{"from": "a", "to": "b", "text": "%%{init: {}}%% &lt;b&gt;"}]}
    data["chapters"][1]["blocks"].append(risky)
    result, out = build(tmp_path, data)
    assert result.returncode == 0, result.stdout
    src = mermaid_sources(out.read_text(encoding="utf-8"))[0]
    assert "%%" not in src and "&" not in src
    assert "participant p0 as 진행 100#37;#37; 완료" in src and "participant p1 as A #38; B" in src


def test_line_chart_axis_for_flat_and_tiny_values(tmp_path):
    import re
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"] += [
        {**CHART, "kind": "line", "series": [{"name": "가", "values": [0, 0, 0]}]},
        {**CHART, "kind": "line", "series": [{"name": "가", "values": [0.000001, 0.000005, 0.000009]}]},
    ]
    result, out = build(tmp_path, data)
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0, result.stdout
    flat, tiny = [re.findall(r'<text class="tick" x="\d+" y="[\d.]+" text-anchor="end">([^<]+)</text>', svg)
                  for svg in re.findall(r'<div class="plot.*?</svg>', page, re.S)]
    assert "-1" not in flat and min(float(t) for t in flat) == 0
    assert len(set(tiny)) == len(tiny) and "0.000003" not in tiny


def test_verify_reports_encoding_problems(tmp_path):
    result, out = build(tmp_path, STUDY)
    good = run("verify.py", out, tmp_path / "report.json")
    assert good.returncode == 0 and "인코딩 UTF-8 확인" in good.stdout

    page = out.read_text(encoding="utf-8")
    cases = {
        "cp949.html": (page.encode("cp949", "replace"), "UTF-8이 아니다"),
        "replaced.html": (page.replace("스택은", "스\ufffd은").encode("utf-8"), "깨진 글자(U+FFFD)"),
        "mojibake.html": (page.replace("스택은 나중에", "스택은 나중에".encode("utf-8").decode("latin-1") * 2).encode("utf-8"), "인코딩이 꼬인 흔적"),
        "cp949-misread.html": (page.replace("스택은 나중에", " ".join(["것이".encode("utf-8").decode("cp949")] * 3)).encode("utf-8"), "인코딩이 꼬인 흔적"),
        "bom.html": (b"\xef\xbb\xbf" + page.encode("utf-8"), "BOM"),
    }
    for name, (raw, message) in cases.items():
        (tmp_path / name).write_bytes(raw)
        bad = run("verify.py", tmp_path / name)
        assert bad.returncode == 1 and message in bad.stdout, (name, bad.stdout)

    (tmp_path / "cp949.json").write_bytes(json.dumps(STUDY, ensure_ascii=False).encode("cp949"))
    bad = run("verify.py", out, tmp_path / "cp949.json")
    assert bad.returncode == 1 and "cp949.json: UTF-8이 아니다" in bad.stdout and "U+FFFD" not in bad.stdout


    # 멀쩡한 라틴 글자와 문장 부호는 꼬인 인코딩으로 보지 않는다
    (tmp_path / "latin.html").write_bytes(page.replace("스택은 나중에", "café’s „Café“ “4×” é\u00a0: " * 3).encode("utf-8"))
    assert run("verify.py", tmp_path / "latin.html").returncode == 0
    # BOM이 있는 report.json은 build.py가 받으므로 여기서도 받는다
    (tmp_path / "bom.json").write_bytes(b"\xef\xbb\xbf" + json.dumps(STUDY, ensure_ascii=False).encode("utf-8"))
    assert run("verify.py", out, tmp_path / "bom.json").returncode == 0


def test_build_rejects_replacement_characters(tmp_path):
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"].append({"type": "table", "columns": ["가"], "rows": [["깨진 \ufffd 글자"]]})
    result, out = build(tmp_path, data)
    assert result.returncode == 1 and "깨진 글자(U+FFFD)" in result.stdout and not out.exists()


def with_drawings():
    data = copy.deepcopy(STUDY)
    data["chapters"][1]["blocks"] += [FLOWCHART, COMPONENT, SEQUENCE, SEQUENCE]
    return data


def test_drawings_are_baked_when_a_browser_is_available(tmp_path):
    pytest.importorskip("playwright")
    result, out = build(tmp_path, with_drawings(), bake=True)
    if "미리 그리지 못한 이유" in result.stdout:
        pytest.skip("브라우저가 없다")
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0 and "4개를 미리 그려 넣었다" in result.stdout, result.stdout
    assert "data-mermaid=" not in page and '<pre class="mermaid">' not in page and "<noscript><ol" not in page
    assert page.count('<div class="mm-wide"><svg') == 4 == page.count('<div class="mm-narrow"><svg')
    assert out.stat().st_size < 600_000 and "letter-spacing:" + load_bake().SLACK not in page
    # 그림마다 반복되는 스타일은 한 번만: 순서도류와 시퀀스 두 종류
    import re
    sheet = re.search(r'<style data-mermaid-baked="4">(.*?)</style>', page, re.S).group(1)
    assert set(re.findall(r"\.mm-k\d+", sheet)) == {".mm-k1", ".mm-k2"} and "<style>" not in page.split("<main")[1]
    assert run("verify.py", out).returncode == 0
    (tmp_path / "again").mkdir()
    _, second = build(tmp_path / "again", with_drawings(), bake=True)
    assert second.read_text(encoding="utf-8") == page


def test_build_embeds_mermaid_when_no_browser(tmp_path):
    import os
    fake = tmp_path / "fake" / "playwright"
    fake.mkdir(parents=True)
    (fake / "__init__.py").write_text("raise ImportError('no playwright here')\n", encoding="utf-8")
    result, out = build(tmp_path, with_drawings(), bake=True, env={**os.environ, "PYTHONPATH": str(fake.parent)})
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0 and "Mermaid를 내장했다" in result.stdout and "playwright가 설치되어 있지 않다" in result.stdout
    assert page.count('<script data-mermaid="') == 1 and page.count('<pre class="mermaid">') == 4
    assert run("verify.py", out).returncode == 0
    # 그리다가 예상하지 못한 오류가 나도 문서는 나온다
    (fake / "__init__.py").write_text("", encoding="utf-8")
    (fake / "sync_api.py").write_text("def sync_playwright():\n    raise RuntimeError('browser crashed')\n", encoding="utf-8")
    result, out = build(tmp_path, with_drawings(), bake=True, env={**os.environ, "PYTHONPATH": str(fake.parent)})
    assert result.returncode == 0 and "미리 그리다 멈췄다: browser crashed" in result.stdout, result.stdout
    assert out.read_text(encoding="utf-8").count('<pre class="mermaid">') == 4


def load_bake():
    sys.path.insert(0, str(SKILL / "scripts"))
    try:
        import bake
    finally:
        sys.path.pop(0)
    return bake


def test_baked_drawing_is_tidied():
    bake = load_bake()
    svg = ('<svg id="mermaid-17" class="flowchart" style="--mw: 10px;"><style>#mermaid-17{fill:#333;}'
           '#mermaid-17 .nodeLabel{letter-spacing:%s;}#mermaid-17 .node rect{stroke:red;}</style>'
           '<marker id="mermaid-17_end"></marker><g id="actor0"><path d="M1.23456789 2 L-3.999999,4.5" data-points="abc" '
           'marker-end="url(#mermaid-17_end)"></path><use href="#actor0" aria-labelledby="actor0"></use></g></svg>') % bake.SLACK
    drawing, style = bake.tidy(svg, "mmw3")
    assert style == ".MMK{fill:#333;}.MMK .node rect{stroke:red;}" and "<style>" not in drawing
    assert 'id="mmw3"' in drawing and 'id="mmw3_end"' in drawing and 'url(#mmw3_end)' in drawing
    assert 'id="mmw3-actor0"' in drawing and 'href="#mmw3-actor0" aria-labelledby="mmw3-actor0"' in drawing
    assert 'd="M1.23 2 L-4,4.5"' in drawing and "data-points" not in drawing
    assert bake.with_class(drawing, "mm-k1").startswith('<svg id="mmw3" class="mm-k1 flowchart"')
    assert bake.with_class("<svg id=\"a\"><g></g></svg>", "mm-k2") == '<svg class="mm-k2" id="a"><g></g></svg>'


def test_verify_rejects_broken_baked_drawings(tmp_path):
    result, out = build(tmp_path, STUDY)
    page = out.read_text(encoding="utf-8")
    drawing = ('<div class="mm-wide"><svg id="mmw1"><marker id="mmw1_end"></marker><path marker-end="url(#%s)"></path>%s</svg></div>'
               '<div class="mm-narrow"><svg id="%s"></svg></div>')
    cases = {"겹친 id": (drawing % ("mmw1_end", "", "mmw1"), "id가 겹친다"),
             "없는 화살촉": (drawing % ("gone", "", "mmn1"), "화살촉이 빠진다"),
             "스크립트": (drawing % ("mmw1_end", "<a onclick='x()'></a>", "mmn1"), "스크립트가 있다")}
    for name, (block, message) in cases.items():
        (tmp_path / "bad.html").write_text(page.replace("</main>", block + "</main>", 1), encoding="utf-8")
        bad = run("verify.py", tmp_path / "bad.html")
        assert bad.returncode == 1 and message in bad.stdout, (name, bad.stdout)
    # 화면에 보이는 글자는 스크립트로 보지 않는다
    good = drawing % ("mmw1_end", "<text>javascript: 주소 차단, count once = 1</text>", "mmn1")
    (tmp_path / "good.html").write_text(page.replace("</main>", good + "</main>", 1), encoding="utf-8")
    assert run("verify.py", tmp_path / "good.html").returncode == 0


def test_page_can_be_navigated_without_scripts(tmp_path):
    import re
    result, out = build(tmp_path, STUDY)
    page = out.read_text(encoding="utf-8")
    assert result.returncode == 0, result.stdout
    chapters = len(re.findall(r'<section class="chapter"', page))
    outline = re.search(r'<ol class="outline" id="outline">(.*?)</ol>', page, re.S).group(1)
    assert chapters > 2 and all('href="#ch-%d"' % n in outline for n in range(2, chapters + 1))
    assert re.search(r'<a class="menu" href="#outline">', page) and ".js a.menu{display:none}" in page
    assert "html:not(.js) #btn-menu,html:not(.js) .side-foot,html:not(.js) .pager{display:none}" in page


def test_narrow_direction_is_marked_per_group(tmp_path):
    data = copy.deepcopy(STUDY)
    mixed = {"type": "diagram", "kind": "component", "direction": "TD",
             "groups": [{"id": "x", "label": "이어진 묶음"}, {"id": "y", "label": "이어지지 않은 묶음"}],
             "nodes": [{"id": "u", "label": "사용자"}, {"id": "r", "label": "화면", "group": "x"},
                       {"id": "a", "label": "하나", "group": "y"}, {"id": "b", "label": "둘", "group": "y"}],
             "edges": [{"from": "u", "to": "r"}]}
    data["chapters"][1]["blocks"] += [mixed, {**mixed, "direction": "LR", "edges": []}, {**FLOWCHART, "direction": "LR"}]
    result, out = build(tmp_path, data)
    assert result.returncode == 0, result.stdout
    some, none, flow = mermaid_sources(out.read_text(encoding="utf-8"))
    # 이어진 곳은 위에서 아래로, 이어지지 않은 묶음은 LR이어야 세로로 쌓인다
    assert some.splitlines()[0] == "flowchart TD" and "%% narrow" not in some.split("subgraph g1")[0]
    assert '  subgraph g1["이어지지 않은 묶음"]\n    direction TD\n    %% narrow LR' in some
    assert "%% narrow" not in none
    assert flow.splitlines()[:2] == ["flowchart LR", "%% narrow TD"]


def test_top_bar_offers_menu_and_theme(tmp_path):
    import re
    result, out = build(tmp_path, STUDY)
    page = out.read_text(encoding="utf-8")
    bar = re.search(r'<div class="menu" id="topbar">(.*?)</div>', page, re.S).group(1)
    assert re.search(r'<button type="button" id="btn-menu"[^>]*>메뉴 ', bar) and 'id="btn-theme-top"' in bar
    assert "$('btn-theme').onclick = $('btn-theme-top').onclick" in page
    assert "@media (hover:none) and (pointer:coarse){ .side-foot kbd,.present-bar kbd{display:none} }" in page

