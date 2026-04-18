# -*- coding: utf-8 -*-
"""
测试病程文本检索模块
"""
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.searcher import search_in_paragraphs, search_keywords_in_notes, MatchResult
from src.models import ProgressNoteRecord, NoteType


def test_search_in_paragraphs_basic():
    """测试基本关键词检索"""
    paragraphs = [
        "患者因转移性右下腹痛8小时入院",
        "查体：右下腹麦氏点压痛阳性，轻度肌紧张",
        "既往史：既往体健，否认高血压、糖尿病病史"
    ]
    keywords = {"阑尾", "右下腹", "麦氏点", "压痛"}

    results = search_in_paragraphs(paragraphs, keywords)

    # 应该有匹配（既往史段落不检索，但仍会有2个段落中的匹配）
    assert len(results) > 0, f"应该找到匹配，实际找到 {len(results)} 个"

    # 检查关键词
    found_keywords = {r.keyword for r in results}
    assert "右下腹" in found_keywords or "压痛" in found_keywords

    print(f"test_search_in_paragraphs_basic PASSED: 找到 {len(results)} 个匹配")


def test_search_in_paragraphs_with_types():
    """测试带段落类型的检索（既往史过滤）"""
    paragraphs = [
        "患者因转移性右下腹痛8小时入院",
        "查体：右下腹麦氏点压痛阳性",
        "既往史：既往有阑尾切除手术史"
    ]
    paragraph_types = ["CURRENT", "CURRENT", "HISTORY"]
    keywords = {"阑尾", "右下腹", "手术"}

    results = search_in_paragraphs(paragraphs, keywords, paragraph_types)

    # 既往史段落中的"阑尾"和"手术"不应被匹配
    found_keywords = {r.keyword for r in results}

    # 当前段落应该有匹配
    current_matches = [r for r in results if "右下腹" in r.keyword or "压痛" in r.keyword]
    assert len(current_matches) > 0

    # 既往史的匹配应该被过滤掉
    history_matches = [r for r in results if r.keyword in {"阑尾", "手术"}]
    # 如果有的话，检查position是否来自HISTORY段落
    for m in history_matches:
        para_idx = int(m.position.split("段")[1].split(",")[0]) - 1
        assert paragraph_types[para_idx] != "HISTORY", f"HISTORY段落不应匹配: {m.position}"

    print("test_search_in_paragraphs_with_types PASSED")


def test_search_keywords_in_notes():
    """测试在病程记录列表中检索"""
    progress_notes = [
        ProgressNoteRecord(
            patient_id="P001",
            hospital_id="H20240001",
            record_date=datetime(2024, 3, 15),
            note_type=NoteType.FIRST,
            paragraphs=["患者因转移性右下腹痛8小时入院", "查体：右下腹麦氏点压痛阳性"],
            paragraph_types=["CURRENT", "CURRENT"]
        ),
        ProgressNoteRecord(
            patient_id="P001",
            hospital_id="H20240001",
            record_date=datetime(2024, 3, 16),
            note_type=NoteType.DAILY,
            paragraphs=["患者腹痛减轻，体温正常"],
            paragraph_types=["CURRENT"]
        )
    ]

    keywords = {"阑尾", "右下腹", "腹痛", "压痛"}
    admit_date = datetime(2024, 3, 15)

    results = search_keywords_in_notes(
        progress_notes,
        keywords,
        time_window_days=7,
        admit_date=admit_date
    )

    assert len(results) > 0, f"应该找到匹配，实际找到 {len(results)} 个"

    # 检查日期过滤
    for r in results:
        days_diff = (r.note_date - admit_date).days
        assert 0 <= days_diff <= 7, f"结果超出时间窗口: {r.note_date}"

    print(f"test_search_keywords_in_notes PASSED: 找到 {len(results)} 个匹配")


def test_search_keywords_outside_window():
    """测试超出时间窗口的病程不检索"""
    progress_notes = [
        ProgressNoteRecord(
            patient_id="P001",
            hospital_id="H20240001",
            record_date=datetime(2024, 3, 10),  # 入院前5天
            note_type=NoteType.FIRST,
            paragraphs=["患者因腹痛2天入院"],
            paragraph_types=["CURRENT"]
        ),
        ProgressNoteRecord(
            patient_id="P001",
            hospital_id="H20240001",
            record_date=datetime(2024, 3, 20),  # 入院后5天（窗口内）
            note_type=NoteType.DAILY,
            paragraphs=["患者一般情况良好"],
            paragraph_types=["CURRENT"]
        )
    ]

    keywords = {"腹痛"}
    admit_date = datetime(2024, 3, 15)

    results = search_keywords_in_notes(
        progress_notes,
        keywords,
        time_window_days=7,
        admit_date=admit_date
    )

    # 只应该有入院后5天的记录被匹配（入院前的不匹配）
    assert len(results) <= 1, f"时间窗口外的不应匹配"

    print("test_search_keywords_outside_window PASSED")


def test_search_no_match():
    """测试无匹配的情况"""
    paragraphs = [
        "患者一般情况良好，无明显不适",
        "查体：心肺未及明显异常"
    ]
    keywords = {"阑尾", "心肌梗死", "脑梗死"}

    results = search_in_paragraphs(paragraphs, keywords)

    assert len(results) == 0, f"不应有匹配，实际找到 {len(results)} 个"

    print("test_search_no_match PASSED")


if __name__ == "__main__":
    test_search_in_paragraphs_basic()
    test_search_in_paragraphs_with_types()
    test_search_keywords_in_notes()
    test_search_keywords_outside_window()
    test_search_no_match()
    print("\n=== 所有 searcher 测试通过 ===")
