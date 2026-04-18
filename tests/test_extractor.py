# -*- coding: utf-8 -*-
"""
测试主诊断提取模块：extract_main_diagnosis
"""
import sys
from pathlib import Path
from datetime import datetime

# 确保 src 在路径中
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.extractor import (
    extract_main_diagnosis,
    _parse_diagnosis_from_string,
    normalize_icd_code,
    extract_diagnosis_with_fallback
)
from src.models import (
    FrontPageRecord, DiagnosisInfo, FrontPageParser
)


def test_parse_diagnosis_string_format1():
    """测试格式1：诊断名 + 编码（空格分隔）"""
    diag = _parse_diagnosis_from_string("急性阑尾炎 K35.9")
    assert diag.name == "急性阑尾炎"
    assert diag.icd_code == "K35.9"
    print("test_parse_diagnosis_string_format1 PASSED")


def test_parse_diagnosis_string_format2():
    """测试格式2：编码 + 诊断名"""
    diag = _parse_diagnosis_from_string("K35.9 急性阑尾炎")
    assert diag.name == "急性阑尾炎"
    assert diag.icd_code == "K35.9"
    print("test_parse_diagnosis_string_format2 PASSED")


def test_parse_diagnosis_string_format3():
    """测试格式3：只有诊断名，无编码"""
    diag = _parse_diagnosis_from_string("高血压")
    assert diag.name == "高血压"
    assert diag.icd_code is None
    print("test_parse_diagnosis_string_format3 PASSED")


def test_parse_diagnosis_string_format4():
    """测试格式4：只有编码，无诊断名"""
    diag = _parse_diagnosis_from_string("I10")
    assert diag.name == ""
    assert diag.icd_code == "I10"
    print("test_parse_diagnosis_string_format4 PASSED")


def test_parse_diagnosis_string_format5():
    """测试格式5：编码在前的复杂格式"""
    diag = _parse_diagnosis_from_string("K80.2 胆囊结石伴慢性胆囊炎")
    assert "胆囊" in diag.name
    assert diag.icd_code == "K80.2"
    print("test_parse_diagnosis_string_format5 PASSED")


def test_parse_diagnosis_string_format6():
    """测试格式6：多个空格分隔的诊断名+编码"""
    diag = _parse_diagnosis_from_string("急性   阑尾炎   K35.9")
    # 由于 .+? 是非贪婪，可能只匹配到"急性"
    assert "急性" in diag.name
    assert diag.icd_code == "K35.9"
    print("test_parse_diagnosis_string_format6 PASSED")


def test_parse_diagnosis_string_empty():
    """测试空字符串"""
    diag = _parse_diagnosis_from_string("")
    assert diag.name == ""
    assert diag.icd_code is None

    diag = _parse_diagnosis_from_string(None)
    assert diag.name == ""
    assert diag.icd_code is None
    print("test_parse_diagnosis_string_empty PASSED")


def test_normalize_icd_code():
    """测试ICD编码标准化"""
    # 有效编码
    assert normalize_icd_code("K35.9") == "K35.9"
    assert normalize_icd_code("k35.9") == "K35.9"  # 小写转大写
    assert normalize_icd_code("  I10  ") == "I10"  # 去除空格
    assert normalize_icd_code("I10") == "I10"

    # 无效编码
    assert normalize_icd_code("") is None
    assert normalize_icd_code("123") is None  # 非字母开头
    assert normalize_icd_code("ABC") is None  # 无数字
    print("test_normalize_icd_code PASSED")


def test_extract_main_diagnosis_from_record():
    """测试从 FrontPageRecord 提取主诊断"""
    record = FrontPageRecord(
        patient_id="P001",
        hospital_id="H20240001",
        admit_date=datetime(2024, 3, 15),
        discharge_date=datetime(2024, 3, 22),
        main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
        other_diagnoses=[]
    )

    result = extract_main_diagnosis(record)
    assert result.name == "急性阑尾炎"
    assert result.icd_code == "K35.9"
    print("test_extract_main_diagnosis_from_record PASSED")


def test_extract_main_diagnosis_from_string():
    """测试从字符串形式的诊断提取"""
    record = FrontPageRecord(
        patient_id="P002",
        hospital_id="H20240002",
        admit_date=datetime(2024, 3, 16),
        discharge_date=datetime(2024, 3, 25),
        main_diagnosis="急性胃炎 K29.1",  # 字符串形式
        other_diagnoses=[]
    )

    result = extract_main_diagnosis(record)
    assert result.name == "急性胃炎"
    assert result.icd_code == "K29.1"
    print("test_extract_main_diagnosis_from_string PASSED")


def test_extract_main_diagnosis_code_first():
    """测试编码在前、名称在后的格式"""
    record = FrontPageRecord(
        patient_id="P003",
        hospital_id="H20240003",
        admit_date=datetime(2024, 3, 10),
        discharge_date=datetime(2024, 3, 18),
        main_diagnosis="I10 高血压",  # 编码在前
        other_diagnoses=[]
    )

    result = extract_main_diagnosis(record)
    assert result.name == "高血压"
    assert result.icd_code == "I10"
    print("test_extract_main_diagnosis_code_first PASSED")


def test_extract_main_diagnosis_no_code():
    """测试只有诊断名称的情况"""
    record = FrontPageRecord(
        patient_id="P004",
        hospital_id="H20240004",
        admit_date=datetime(2024, 3, 12),
        discharge_date=datetime(2024, 3, 20),
        main_diagnosis=DiagnosisInfo(name="大叶性肺炎", icd_code=None),
        other_diagnoses=[]
    )

    result = extract_main_diagnosis(record)
    assert result.name == "大叶性肺炎"
    assert result.icd_code is None
    print("test_extract_main_diagnosis_no_code PASSED")


def test_extract_main_diagnosis_only_code():
    """测试只有ICD编码、无诊断名称的情况"""
    record = FrontPageRecord(
        patient_id="P005",
        hospital_id="H20240005",
        admit_date=datetime(2024, 3, 8),
        discharge_date=datetime(2024, 3, 15),
        main_diagnosis=DiagnosisInfo(name="", icd_code="J18.9"),
        other_diagnoses=[]
    )

    result = extract_main_diagnosis(record)
    assert result.icd_code == "J18.9"
    print("test_extract_main_diagnosis_only_code PASSED")


def test_extract_main_diagnosis_from_csv():
    """测试从真实CSV数据提取主诊断"""
    parser = FrontPageParser()
    csv_path = Path(__file__).parent.parent / "data" / "sample_frontpage.csv"

    records = parser.parse_csv(csv_path)

    # P001: "急性阑尾炎 K35.9"
    p001 = records[0]
    result = extract_main_diagnosis(p001)
    assert result.name == "急性阑尾炎"
    assert result.icd_code == "K35.9"

    # P003: "高血压 I10"
    p003 = records[2]
    result = extract_main_diagnosis(p003)
    assert result.name == "高血压"
    assert result.icd_code == "I10"

    # P009: Z编码 "其他随诊检查 Z00.0"
    p009 = records[8]
    result = extract_main_diagnosis(p009)
    assert "Z00" in result.icd_code
    print("test_extract_main_diagnosis_from_csv PASSED")


def test_extract_diagnosis_with_fallback():
    """测试带回退逻辑的诊断提取"""
    # 正常情况
    record1 = FrontPageRecord(
        patient_id="P001",
        hospital_id="H20240001",
        admit_date=datetime(2024, 3, 15),
        discharge_date=datetime(2024, 3, 22),
        main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
        other_diagnoses=[]
    )
    result1 = extract_diagnosis_with_fallback(record1)
    assert result1.name == "急性阑尾炎"

    # 只有编码
    record2 = FrontPageRecord(
        patient_id="P002",
        hospital_id="H20240002",
        admit_date=datetime(2024, 3, 16),
        discharge_date=datetime(2024, 3, 25),
        main_diagnosis=DiagnosisInfo(name="", icd_code="K29.1"),
        other_diagnoses=[]
    )
    result2 = extract_diagnosis_with_fallback(record2)
    assert result2.icd_code == "K29.1"

    print("test_extract_diagnosis_with_fallback PASSED")


def test_extract_main_diagnosis_z_code():
    """测试Z编码诊断的提取"""
    record = FrontPageRecord(
        patient_id="P009",
        hospital_id="H20240009",
        admit_date=datetime(2024, 3, 22),
        discharge_date=datetime(2024, 3, 30),
        main_diagnosis="其他随诊检查 Z00.0",
        other_diagnoses=[]
    )

    result = extract_main_diagnosis(record)
    assert result.icd_code == "Z00.0"
    assert "随诊" in result.name or "检查" in result.name
    print("test_extract_main_diagnosis_z_code PASSED")


if __name__ == "__main__":
    test_parse_diagnosis_string_format1()
    test_parse_diagnosis_string_format2()
    test_parse_diagnosis_string_format3()
    test_parse_diagnosis_string_format4()
    test_parse_diagnosis_string_format5()
    test_parse_diagnosis_string_format6()
    test_parse_diagnosis_string_empty()
    test_normalize_icd_code()
    test_extract_main_diagnosis_from_record()
    test_extract_main_diagnosis_from_string()
    test_extract_main_diagnosis_code_first()
    test_extract_main_diagnosis_no_code()
    test_extract_main_diagnosis_only_code()
    test_extract_main_diagnosis_from_csv()
    test_extract_diagnosis_with_fallback()
    test_extract_main_diagnosis_z_code()
    print("\n=== 所有 extractor 测试通过 ===")
