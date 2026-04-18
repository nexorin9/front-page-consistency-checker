# -*- coding: utf-8 -*-
"""
测试数据模型：FrontPageParser 和 ProgressNoteParser
"""
import sys
from pathlib import Path
from datetime import datetime

# 确保 src 在路径中
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.models import (
    FrontPageParser, ProgressNoteParser,
    DiagnosisInfo, FrontPageRecord, ProgressNoteRecord, NoteType
)


def test_diagnosis_info():
    """测试 DiagnosisInfo 数据类"""
    # 测试带编码的诊断
    diag1 = DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9")
    assert diag1.name == "急性阑尾炎"
    assert diag1.icd_code == "K35.9"
    assert "K35.9" in repr(diag1)

    # 测试不带编码的诊断
    diag2 = DiagnosisInfo(name="高血压")
    assert diag2.name == "高血压"
    assert diag2.icd_code is None

    print("test_diagnosis_info PASSED")


def test_frontpage_parser_from_csv():
    """测试 FrontPageParser 从 CSV 读取"""
    parser = FrontPageParser()
    csv_path = Path(__file__).parent.parent / "data" / "sample_frontpage.csv"

    records = parser.parse_csv(csv_path)

    # 验证返回记录数量
    assert len(records) > 0, f"应该读取到数据，实际读取到 {len(records)} 条"

    # 验证第一条记录
    first = records[0]
    assert isinstance(first, FrontPageRecord)
    assert first.patient_id == "P001"
    assert first.hospital_id == "H20240001"
    assert first.main_diagnosis.name == "急性阑尾炎"
    assert first.main_diagnosis.icd_code == "K35.9"

    # 验证日期解析
    assert first.admit_date.year == 2024
    assert first.admit_date.month == 3
    assert first.admit_date.day == 15

    print(f"test_frontpage_parser_from_csv PASSED: 读取到 {len(records)} 条记录")


def test_frontpage_parser_diagnosis_format():
    """测试不同诊断格式的解析"""
    parser = FrontPageParser()

    # 格式1: 诊断名 + 编码（空格分隔）
    diag1 = parser._parse_diagnosis_string("急性阑尾炎 K35.9")
    assert diag1.name == "急性阑尾炎"
    assert diag1.icd_code == "K35.9"

    # 格式2: 编码 + 诊断名
    diag2 = parser._parse_diagnosis_string("K35.9 急性阑尾炎")
    assert diag2.name == "急性阑尾炎"
    assert diag2.icd_code == "K35.9"

    # 格式3: 只有编码
    diag3 = parser._parse_diagnosis_string("I10")
    assert diag3.name == ""
    assert diag3.icd_code == "I10"

    # 格式4: 只有诊断名
    diag4 = parser._parse_diagnosis_string("高血压")
    assert diag4.name == "高血压"
    assert diag4.icd_code is None

    # 格式5: 编码在前的复杂格式
    diag5 = parser._parse_diagnosis_string("K80.2 胆囊结石伴慢性胆囊炎")
    assert "胆囊" in diag5.name
    assert diag5.icd_code == "K80.2"

    print("test_frontpage_parser_diagnosis_format PASSED")


def test_frontpage_record_diagnosis_list():
    """测试 FrontPageRecord 的 diagnosis_list 属性"""
    parser = FrontPageParser()
    csv_path = Path(__file__).parent.parent / "data" / "sample_frontpage.csv"
    records = parser.parse_csv(csv_path)

    # P001 有主诊断 + 2个其他诊断
    p001 = records[0]
    assert len(p001.diagnosis_list) == 3  # 主诊断 + 2个其他诊断

    # P002 无其他诊断
    p002 = records[1]
    assert len(p002.diagnosis_list) == 1
    assert p002.main_diagnosis.name == "急性胃炎"

    print("test_frontpage_record_diagnosis_list PASSED")


def test_parse_date():
    """测试日期解析"""
    parser = FrontPageParser()

    # 标准格式
    d1 = parser._parse_date("2024-03-15")
    assert d1.year == 2024 and d1.month == 3 and d1.day == 15

    # 斜杠格式
    d2 = parser._parse_date("2024/03/15")
    assert d2.year == 2024 and d2.month == 3 and d2.day == 15

    # 紧凑格式
    d3 = parser._parse_date("20240315")
    assert d3.year == 2024 and d3.month == 3 and d3.day == 15

    print("test_parse_date PASSED")


def test_progress_note_record():
    """测试 ProgressNoteRecord 数据类"""
    record = ProgressNoteRecord(
        patient_id="P001",
        hospital_id="H20240001",
        record_date=datetime(2024, 3, 15),
        note_type=NoteType.FIRST,
        paragraphs=["患者因转移性右下腹痛8小时入院", "既往有高血压病史10年"],
        paragraph_types=["CURRENT", "HISTORY"]
    )

    assert len(record.paragraphs) == 2
    assert record.paragraph_types[0] == "CURRENT"
    assert record.paragraph_types[1] == "HISTORY"

    # 测试 add_paragraph
    record.add_paragraph("查体：右下腹麦氏点压痛阳性", "CURRENT")
    assert len(record.paragraphs) == 3
    assert record.paragraph_types[2] == "CURRENT"

    print("test_progress_note_record PASSED")


def test_detect_paragraph_type():
    """测试段落类型检测"""
    parser = ProgressNoteParser()

    # 既往史标记
    assert parser._detect_paragraph_type("既往有高血压病史10年") == "HISTORY"
    assert parser._detect_paragraph_type("病史：患者自述...") == "HISTORY"
    assert parser._detect_paragraph_type("曾于2023年行阑尾切除术") == "HISTORY"

    # 当前病史
    assert parser._detect_paragraph_type("患者因转移性右下腹痛8小时入院") == "CURRENT"
    assert parser._detect_paragraph_type("查体：右下腹麦氏点压痛阳性") == "CURRENT"

    print("test_detect_paragraph_type PASSED")


def test_progress_note_parser_from_csv():
    """测试 ProgressNoteParser 从 CSV 读取"""
    parser = ProgressNoteParser()
    csv_path = Path(__file__).parent.parent / "data" / "sample_progress_notes.csv"

    records = parser.parse_csv(csv_path)

    # 验证返回记录数量（14行数据）
    assert len(records) > 0, f"应该读取到数据，实际读取到 {len(records)} 条"

    # 验证第一条记录（P001 首次病程）
    first = records[0]
    assert isinstance(first, ProgressNoteRecord)
    assert first.patient_id == "P001"
    assert first.hospital_id == "H20240001"
    assert first.note_type == NoteType.FIRST
    assert len(first.paragraphs) >= 1
    assert "右下腹" in first.paragraphs[0] or "右下腹" in "|".join(first.paragraphs)

    # 验证第二条记录是日常病程
    second = records[1]
    assert second.note_type == NoteType.DAILY

    # 验证P003的记录
    p003_records = [r for r in records if r.patient_id == "P003"]
    assert len(p003_records) == 3
    # 上级医师查房
    supervisor_record = [r for r in records if r.note_type == NoteType.SUPERVISOR]
    assert len(supervisor_record) >= 1

    print(f"test_progress_note_parser_from_csv PASSED: 读取到 {len(records)} 条记录")


def test_progress_note_paragraph_types():
    """测试病程记录的段落类型识别"""
    parser = ProgressNoteParser()
    csv_path = Path(__file__).parent.parent / "data" / "sample_progress_notes.csv"
    records = parser.parse_csv(csv_path)

    # P001首次病程包含既往史段落
    p001_first = records[0]
    assert "HISTORY" in p001_first.paragraph_types
    assert "CURRENT" in p001_first.paragraph_types

    # P005首次病程有多段，既往史标记在后面
    p005_records = [r for r in records if r.patient_id == "P005"]
    assert len(p005_records) >= 1
    p005_first = p005_records[0]
    assert p005_first.paragraph_types.count("HISTORY") >= 2  # 病史段落

    print("test_progress_note_paragraph_types PASSED")


if __name__ == "__main__":
    test_diagnosis_info()
    test_frontpage_parser_from_csv()
    test_frontpage_parser_diagnosis_format()
    test_frontpage_record_diagnosis_list()
    test_parse_date()
    test_progress_note_record()
    test_detect_paragraph_type()
    test_progress_note_parser_from_csv()
    test_progress_note_paragraph_types()
    print("\n=== 所有测试通过 ===")
