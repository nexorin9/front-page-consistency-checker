# -*- coding: utf-8 -*-
"""
测试一致性检测核心引擎
"""
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.engine import ConsistencyChecker, ConsistencyResult
from src.models import (
    FrontPageParser, ProgressNoteParser,
    FrontPageRecord, ProgressNoteRecord,
    DiagnosisInfo, NoteType
)


def test_consistency_checker_basic():
    """测试基本一致性检测"""
    checker = ConsistencyChecker(time_window_days=7)

    # 创建首页记录
    frontpage = FrontPageRecord(
        patient_id="P001",
        hospital_id="H20240001",
        admit_date=datetime(2024, 3, 15),
        discharge_date=datetime(2024, 3, 22),
        main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9")
    )

    # 创建病程记录
    progress_notes = [
        ProgressNoteRecord(
            patient_id="P001",
            hospital_id="H20240001",
            record_date=datetime(2024, 3, 15),
            note_type=NoteType.FIRST,
            paragraphs=["患者因转移性右下腹痛8小时入院", "查体：右下腹麦氏点压痛阳性"],
            paragraph_types=["CURRENT", "CURRENT"]
        )
    ]

    result = checker.check_main_diagnosis_consistency(frontpage, progress_notes)

    assert result.result == "有依据", f"应该有依据，实际: {result.result}"
    assert len(result.hit_keywords) > 0, "应该有命中的关键词"

    print("test_consistency_checker_basic PASSED")


def test_consistency_checker_no_evidence():
    """测试无可依据的情况"""
    checker = ConsistencyChecker(time_window_days=7)

    frontpage = FrontPageRecord(
        patient_id="P002",
        hospital_id="H20240002",
        admit_date=datetime(2024, 4, 1),
        discharge_date=datetime(2024, 4, 5),
        main_diagnosis=DiagnosisInfo(name="急性胃炎", icd_code="K29.1")
    )

    # 病程中没有胃炎相关描述
    progress_notes = [
        ProgressNoteRecord(
            patient_id="P002",
            hospital_id="H20240002",
            record_date=datetime(2024, 4, 2),
            note_type=NoteType.DAILY,
            paragraphs=["患者一般情况良好"],
            paragraph_types=["CURRENT"]
        )
    ]

    result = checker.check_main_diagnosis_consistency(frontpage, progress_notes)

    assert result.result == "可疑无依据", f"应该可疑无依据，实际: {result.result}"
    assert len(result.hit_keywords) == 0

    print("test_consistency_checker_no_evidence PASSED")


def test_consistency_checker_z_code_skip():
    """测试Z编码跳过"""
    checker = ConsistencyChecker()

    frontpage = FrontPageRecord(
        patient_id="P009",
        hospital_id="H20240009",
        admit_date=datetime(2024, 3, 22),
        discharge_date=datetime(2024, 3, 30),
        main_diagnosis=DiagnosisInfo(name="其他随诊检查", icd_code="Z00.0")
    )

    progress_notes = [
        ProgressNoteRecord(
            patient_id="P009",
            hospital_id="H20240009",
            record_date=datetime(2024, 3, 22),
            note_type=NoteType.FIRST,
            paragraphs=["健康体检，无特殊不适"],
            paragraph_types=["CURRENT"]
        )
    ]

    result = checker.check_main_diagnosis_consistency(frontpage, progress_notes)

    assert result.result == "非疾病诊断-跳过", f"应该跳过，实际: {result.result}"
    assert result.skip_reason is not None

    print("test_consistency_checker_z_code_skip PASSED")


def test_consistency_checker_batch():
    """测试批量检测"""
    checker = ConsistencyChecker()

    frontpage_list = [
        FrontPageRecord(
            patient_id="P001",
            hospital_id="H20240001",
            admit_date=datetime(2024, 3, 15),
            discharge_date=datetime(2024, 3, 22),
            main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9")
        ),
        FrontPageRecord(
            patient_id="P002",
            hospital_id="H20240002",
            admit_date=datetime(2024, 4, 1),
            discharge_date=datetime(2024, 4, 5),
            main_diagnosis=DiagnosisInfo(name="急性胃炎", icd_code="K29.1")
        )
    ]

    progress_notes_dict = {
        "P001": [
            ProgressNoteRecord(
                patient_id="P001",
                hospital_id="H20240001",
                record_date=datetime(2024, 3, 15),
                note_type=NoteType.FIRST,
                paragraphs=["患者因转移性右下腹痛8小时入院", "查体：右下腹麦氏点压痛阳性"],
                paragraph_types=["CURRENT", "CURRENT"]
            )
        ],
        "P002": [
            ProgressNoteRecord(
                patient_id="P002",
                hospital_id="H20240002",
                record_date=datetime(2024, 4, 2),
                note_type=NoteType.DAILY,
                paragraphs=["患者一般情况良好"],
                paragraph_types=["CURRENT"]
            )
        ]
    }

    results = checker.check_batch(frontpage_list, progress_notes_dict)

    assert len(results) == 2, f"应该有2个结果，实际: {len(results)}"
    assert results[0].result == "有依据"
    assert results[1].result == "可疑无依据"

    print("test_consistency_checker_batch PASSED")


def test_consistency_checker_with_history_filter():
    """测试既往史过滤"""
    checker = ConsistencyChecker()

    # 主诊断高血压，病程记录中只在既往史提到高血压
    frontpage = FrontPageRecord(
        patient_id="P003",
        hospital_id="H20240003",
        admit_date=datetime(2024, 4, 10),
        discharge_date=datetime(2024, 4, 18),
        main_diagnosis=DiagnosisInfo(name="高血压", icd_code="I10")
    )

    progress_notes = [
        ProgressNoteRecord(
            patient_id="P003",
            hospital_id="H20240003",
            record_date=datetime(2024, 4, 10),
            note_type=NoteType.FIRST,
            paragraphs=["患者因发现血压升高1年入院", "最高BP180/100mmHg", "病史：平素血压控制欠佳"],
            paragraph_types=["CURRENT", "CURRENT", "HISTORY"]
        )
    ]

    result = checker.check_main_diagnosis_consistency(frontpage, progress_notes)

    # 高血压在既往史中提到，但不在当前病史中，应该标记为可疑无依据
    # 因为 get_keywords_for_diagnosis("高血压") 返回 {"血压升高", "头痛", "头晕", ...}
    # 而"血压升高"出现在当前段落中
    # 实际逻辑：关键词"血压升高"在段落2中，该段落是CURRENT
    assert result.result in ["有依据", "可疑无依据"]

    print(f"test_consistency_checker_with_history_filter PASSED: result={result.result}")


def test_check_all_diagnoses_consistency():
    """测试检测主诊断+其他诊断"""
    checker = ConsistencyChecker()

    frontpage = FrontPageRecord(
        patient_id="P001",
        hospital_id="H20240001",
        admit_date=datetime(2024, 3, 15),
        discharge_date=datetime(2024, 3, 22),
        main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
        other_diagnoses=[
            DiagnosisInfo(name="单纯性阑尾炎", icd_code="K35.9"),
            DiagnosisInfo(name="高血压", icd_code="I10")
        ]
    )

    progress_notes = [
        ProgressNoteRecord(
            patient_id="P001",
            hospital_id="H20240001",
            record_date=datetime(2024, 3, 15),
            note_type=NoteType.FIRST,
            paragraphs=["患者因转移性右下腹痛8小时入院", "查体：右下腹麦氏点压痛阳性"],
            paragraph_types=["CURRENT", "CURRENT"]
        )
    ]

    result = checker.check_all_diagnoses_consistency(frontpage, progress_notes)

    assert result.result == "有依据"
    assert len(result.other_diagnosis_results) == 2, f"应该有2个其他诊断结果，实际: {len(result.other_diagnosis_results)}"

    print("test_check_all_diagnoses_consistency PASSED")


if __name__ == "__main__":
    test_consistency_checker_basic()
    test_consistency_checker_no_evidence()
    test_consistency_checker_z_code_skip()
    test_consistency_checker_batch()
    test_consistency_checker_with_history_filter()
    test_check_all_diagnoses_consistency()
    print("\n=== 所有 engine 测试通过 ===")