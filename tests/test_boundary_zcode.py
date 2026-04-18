# -*- coding: utf-8 -*-
"""
边界情况测试：主诊断为Z编码或非疾病诊断的识别与跳过
"""
import pytest
from datetime import datetime

from src.engine import ConsistencyChecker, ConsistencyResult
from src.keyword_map import is_z_code_diagnosis, Z_CODE_PREFIXES
from src.models import FrontPageRecord, ProgressNoteRecord, DiagnosisInfo


class TestZCodeDetection:
    """测试Z编码诊断的识别"""

    def test_is_z_code_with_prefix_z(self):
        """测试以Z开头的ICD编码"""
        assert is_z_code_diagnosis("健康检查", "Z00.0") is True
        assert is_z_code_diagnosis("随诊检查", "Z09.0") is True
        assert is_z_code_diagnosis("其他随诊检查", "Z00.1") is True

    def test_is_z_code_with_prefix_z_only(self):
        """测试仅以Z开头的编码"""
        assert is_z_code_diagnosis("其他诊断", "Z") is True
        assert is_z_code_diagnosis("筛查", "Z11") is True

    def test_is_z_code_by_name_only(self):
        """测试仅通过诊断名称识别Z编码"""
        assert is_z_code_diagnosis("其他随诊检查") is True
        assert is_z_code_diagnosis("无阳性发现") is True
        assert is_z_code_diagnosis("健康检查") is True
        assert is_z_code_diagnosis("正常分娩") is True

    def test_is_not_z_code_regular_diagnosis(self):
        """测试常规疾病诊断不是Z编码"""
        assert is_z_code_diagnosis("急性阑尾炎", "K35.9") is False
        assert is_z_code_diagnosis("肺炎", "J18.9") is False
        assert is_z_code_diagnosis("高血压", "I10.0") is False
        assert is_z_code_diagnosis("2型糖尿病", "E11.9") is False

    def test_z_code_prefixes_complete(self):
        """测试Z编码前缀列表完整性"""
        expected_prefixes = ['Z', 'Z00', 'Z01', 'Z08', 'Z09', 'Z10', 'Z11', 'Z12',
                           'Z13', 'Z20', 'Z22', 'Z23', 'Z30', 'Z40', 'Z50', 'Z70',
                           'Z80', 'Z90']
        assert Z_CODE_PREFIXES == expected_prefixes


class TestZCodeConsistencyChecker:
    """测试检测器对Z编码的处理"""

    def _create_frontpage(self, patient_id, diagnosis_name, icd_code):
        """创建首页记录的辅助函数"""
        return FrontPageRecord(
            patient_id=patient_id,
            hospital_id="H001",
            admit_date=datetime(2024, 1, 1),
            discharge_date=datetime(2024, 1, 7),
            main_diagnosis=DiagnosisInfo(name=diagnosis_name, icd_code=icd_code),
            other_diagnoses=[]
        )

    def test_z_code_diagnosis_skipped(self):
        """测试Z编码诊断被正确跳过"""
        frontpage = self._create_frontpage("P001", "其他随诊检查", "Z00.0")
        progress_notes = [
            ProgressNoteRecord(
                patient_id="P001",
                hospital_id="H001",
                record_date=datetime(2024, 1, 2),
                note_type="FIRST",
                paragraphs=["首次病程记录"],
                paragraph_types=["CURRENT"]
            )
        ]

        checker = ConsistencyChecker()
        result = checker.check_main_diagnosis_consistency(frontpage, progress_notes)

        assert result.result == "非疾病诊断-跳过"
        assert result.skip_reason == "Z编码或非疾病诊断"
        assert result.hit_keywords == []

    def test_z_code_with_various_prefixes(self):
        """测试各种Z编码前缀都被正确跳过"""
        z_codes = [
            ("Z00.0", "健康检查"),
            ("Z01.0", "其他检查"),
            ("Z08.0", "随诊检查"),
            ("Z09.0", "其他随诊"),
        ]

        checker = ConsistencyChecker()
        for icd, name in z_codes:
            frontpage = self._create_frontpage("P001", name, icd)
            result = checker.check_main_diagnosis_consistency(frontpage, [])
            assert result.result == "非疾病诊断-跳过", f"Failed for {icd}: {name}"

    def test_non_z_code_diagnosis_processed(self):
        """测试非Z编码诊断正常处理"""
        frontpage = self._create_frontpage("P001", "急性阑尾炎", "K35.9")
        progress_notes = [
            ProgressNoteRecord(
                patient_id="P001",
                hospital_id="H001",
                record_date=datetime(2024, 1, 2),
                note_type="FIRST",
                paragraphs=["患者右下腹痛", "查体麦氏点压痛"],
                paragraph_types=["CURRENT"]
            )
        ]

        checker = ConsistencyChecker()
        result = checker.check_main_diagnosis_consistency(frontpage, progress_notes)

        assert result.result == "有依据"
        assert "阑尾" in result.hit_keywords or "压痛" in result.hit_keywords

    def test_skip_reason_preserved_in_batch(self):
        """测试批量检测中跳过原因被保留"""
        frontpages = [
            self._create_frontpage("P001", "健康检查", "Z00.0"),
            self._create_frontpage("P002", "急性阑尾炎", "K35.9"),
        ]

        checker = ConsistencyChecker()
        results = checker.check_batch(frontpages, {})

        assert results[0].result == "非疾病诊断-跳过"
        assert results[0].skip_reason == "Z编码或非疾病诊断"
        assert results[1].result == "可疑无依据"  # 没有病程记录


class TestZCodeInFormatter:
    """测试格式化器对Z编码结果的输出"""

    def test_skip_suggestion_format(self):
        """测试跳过建议的格式化"""
        result = ConsistencyResult(
            patient_id="P001",
            hospital_id="H001",
            admit_date=datetime(2024, 1, 1),
            main_diagnosis=DiagnosisInfo(name="健康检查", icd_code="Z00.0"),
            result="非疾病诊断-跳过",
            skip_reason="Z编码或非疾病诊断"
        )

        from src.formatter import _get_check_suggestion
        suggestion = _get_check_suggestion(result)
        assert "跳过" in suggestion
        assert "Z编码" in suggestion

    def test_summary_counts_skipped(self):
        """测试统计摘要正确计数跳过项"""
        results = [
            ConsistencyResult(
                patient_id="P001",
                hospital_id="H001",
                admit_date=datetime(2024, 1, 1),
                main_diagnosis=DiagnosisInfo(name="健康检查", icd_code="Z00.0"),
                result="非疾病诊断-跳过"
            ),
            ConsistencyResult(
                patient_id="P002",
                hospital_id="H001",
                admit_date=datetime(2024, 1, 1),
                main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
                result="有依据"
            ),
        ]

        from src.formatter import format_summary
        summary = format_summary(results)
        assert "非疾病诊断（跳过）：1" in summary
        assert "有依据（通过）：1" in summary
