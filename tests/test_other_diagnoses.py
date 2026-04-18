# -*- coding: utf-8 -*-
"""
测试首页其他诊断一致性检测
"""
import pytest
from datetime import datetime

from src.models import FrontPageRecord, ProgressNoteRecord, DiagnosisInfo, NoteType, FrontPageParser, ProgressNoteParser
from src.engine import ConsistencyChecker


class TestOtherDiagnosesConsistency:
    """测试其他诊断一致性检测"""

    def _make_frontpage(self, patient_id, hospital_id, main_diag, other_diags=None):
        """创建首页记录"""
        if other_diags is None:
            other_diags = []
        return FrontPageRecord(
            patient_id=patient_id,
            hospital_id=hospital_id,
            admit_date=datetime(2024, 3, 15),
            discharge_date=datetime(2024, 3, 22),
            main_diagnosis=main_diag,
            other_diagnoses=other_diags
        )

    def _make_progress_note(self, patient_id, hospital_id, record_date, note_type, paragraphs, paragraph_types=None):
        """创建病程记录"""
        if paragraph_types is None:
            paragraph_types = ["CURRENT"] * len(paragraphs)
        return ProgressNoteRecord(
            patient_id=patient_id,
            hospital_id=hospital_id,
            record_date=record_date,
            note_type=note_type,
            paragraphs=paragraphs,
            paragraph_types=paragraph_types
        )

    def test_check_all_diagnoses_returns_main_plus_others(self):
        """检测结果应包含主诊断和其他诊断结果"""
        checker = ConsistencyChecker(time_window_days=7)

        frontpage = self._make_frontpage(
            patient_id="P001",
            hospital_id="H001",
            main_diag=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
            other_diags=[
                DiagnosisInfo(name="单纯性阑尾炎", icd_code="K35.9"),
                DiagnosisInfo(name="高血压", icd_code="I10"),
            ]
        )

        progress_notes = [
            self._make_progress_note(
                patient_id="P001",
                hospital_id="H001",
                record_date=datetime(2024, 3, 15),
                note_type=NoteType.FIRST,
                paragraphs=["患者因转移性右下腹痛8小时入院", "右下腹麦氏点压痛阳性"],
                paragraph_types=["CURRENT", "CURRENT"]
            )
        ]

        result = checker.check_all_diagnoses_consistency(frontpage, progress_notes)

        # 验证主诊断结果存在
        assert result.main_diagnosis.name == "急性阑尾炎"
        # 验证其他诊断结果存在（应为2个）
        assert len(result.other_diagnosis_results) == 2

    def test_other_diagnosis_with_evidence(self):
        """其他诊断有病程依据时应判定为有依据"""
        checker = ConsistencyChecker(time_window_days=7)

        frontpage = self._make_frontpage(
            patient_id="P002",
            hospital_id="H002",
            main_diag=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
            other_diags=[
                DiagnosisInfo(name="高血压", icd_code="I10"),
            ]
        )

        # 病程中有高血压相关描述（在7天内）
        progress_notes = [
            self._make_progress_note(
                patient_id="P002",
                hospital_id="H002",
                record_date=datetime(2024, 3, 15),
                note_type=NoteType.FIRST,
                paragraphs=["患者因转移性右下腹痛8小时入院", "既往高血压病史10年，BP160/100mmHg"],
                paragraph_types=["CURRENT", "HISTORY"]  # 既往史不算依据
            )
        ]

        result = checker.check_all_diagnoses_consistency(frontpage, progress_notes)

        # 其他诊断为高血压，且有关键词但出现在既往史中，应该为可疑无依据
        other_result = result.other_diagnosis_results[0]
        assert other_result.result == "可疑无依据"

    def test_other_diagnosis_suspicious_no_evidence(self):
        """其他诊断无病程依据时应判定为可疑无依据"""
        checker = ConsistencyChecker(time_window_days=7)

        frontpage = self._make_frontpage(
            patient_id="P003",
            hospital_id="H003",
            main_diag=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
            other_diags=[
                DiagnosisInfo(name="急性胃炎", icd_code="K29.1"),
            ]
        )

        # 病程中没有胃炎相关关键词
        progress_notes = [
            self._make_progress_note(
                patient_id="P003",
                hospital_id="H003",
                record_date=datetime(2024, 3, 15),
                note_type=NoteType.FIRST,
                paragraphs=["患者因转移性右下腹痛8小时入院", "右下腹麦氏点压痛阳性"],
                paragraph_types=["CURRENT", "CURRENT"]
            )
        ]

        result = checker.check_all_diagnoses_consistency(frontpage, progress_notes)

        # 其他诊断为急性胃炎，无关键词命中，应为可疑无依据
        other_result = result.other_diagnosis_results[0]
        assert other_result.main_diagnosis.name == "急性胃炎"
        assert other_result.result == "可疑无依据"

    def test_other_diagnosis_zcode_skipped(self):
        """其他诊断为Z编码时应跳过"""
        checker = ConsistencyChecker(time_window_days=7)

        frontpage = self._make_frontpage(
            patient_id="P004",
            hospital_id="H004",
            main_diag=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
            other_diags=[
                DiagnosisInfo(name="其他随诊检查", icd_code="Z00.0"),
            ]
        )

        progress_notes = [
            self._make_progress_note(
                patient_id="P004",
                hospital_id="H004",
                record_date=datetime(2024, 3, 15),
                note_type=NoteType.FIRST,
                paragraphs=["患者因转移性右下腹痛8小时入院"],
                paragraph_types=["CURRENT"]
            )
        ]

        result = checker.check_all_diagnoses_consistency(frontpage, progress_notes)

        other_result = result.other_diagnosis_results[0]
        assert other_result.result == "非疾病诊断-跳过"

    def test_no_other_diagnoses(self):
        """没有其他诊断时，other_diagnosis_results应为空"""
        checker = ConsistencyChecker(time_window_days=7)

        frontpage = self._make_frontpage(
            patient_id="P005",
            hospital_id="H005",
            main_diag=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
            other_diags=[]
        )

        progress_notes = [
            self._make_progress_note(
                patient_id="P005",
                hospital_id="H005",
                record_date=datetime(2024, 3, 15),
                note_type=NoteType.FIRST,
                paragraphs=["患者因转移性右下腹痛8小时入院", "右下腹麦氏点压痛阳性"],
                paragraph_types=["CURRENT", "CURRENT"]
            )
        ]

        result = checker.check_all_diagnoses_consistency(frontpage, progress_notes)

        assert len(result.other_diagnosis_results) == 0

    def test_more_than_three_other_diagnoses(self):
        """只检测前3个其他诊断"""
        checker = ConsistencyChecker(time_window_days=7)

        frontpage = self._make_frontpage(
            patient_id="P006",
            hospital_id="H006",
            main_diag=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
            other_diags=[
                DiagnosisInfo(name="诊断1", icd_code="A01"),
                DiagnosisInfo(name="诊断2", icd_code="A02"),
                DiagnosisInfo(name="诊断3", icd_code="A03"),
                DiagnosisInfo(name="诊断4", icd_code="A04"),  # 不应被检测
                DiagnosisInfo(name="诊断5", icd_code="A05"),  # 不应被检测
            ]
        )

        progress_notes = [
            self._make_progress_note(
                patient_id="P006",
                hospital_id="H006",
                record_date=datetime(2024, 3, 15),
                note_type=NoteType.FIRST,
                paragraphs=["患者因腹痛入院"],
                paragraph_types=["CURRENT"]
            )
        ]

        result = checker.check_all_diagnoses_consistency(frontpage, progress_notes)

        # 只检测前3个其他诊断
        assert len(result.other_diagnosis_results) == 3
        assert result.other_diagnosis_results[0].main_diagnosis.name == "诊断1"
        assert result.other_diagnosis_results[1].main_diagnosis.name == "诊断2"
        assert result.other_diagnosis_results[2].main_diagnosis.name == "诊断3"

    def test_other_diagnosis_current_vs_history(self):
        """其他诊断关键词出现在当前病史段落vs既往史段落"""
        checker = ConsistencyChecker(time_window_days=7)

        frontpage = self._make_frontpage(
            patient_id="P007",
            hospital_id="H007",
            main_diag=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
            other_diags=[
                DiagnosisInfo(name="高血压", icd_code="I10"),
            ]
        )

        # 高血压关键词"头痛"出现在CURRENT段落（非既往史）
        progress_notes = [
            self._make_progress_note(
                patient_id="P007",
                hospital_id="H007",
                record_date=datetime(2024, 3, 15),
                note_type=NoteType.FIRST,
                paragraphs=[
                    "患者因转移性右下腹痛8小时入院",
                    "BP180/100mmHg，伴头痛头晕"
                ],
                paragraph_types=["CURRENT", "CURRENT"]
            )
        ]

        result = checker.check_all_diagnoses_consistency(frontpage, progress_notes)

        other_result = result.other_diagnosis_results[0]
        # 关键词"头痛"出现在CURRENT段落，应有依据
        assert other_result.result == "有依据"
        assert "头痛" in other_result.hit_keywords

    def test_batch_with_all_diagnoses(self):
        """批量检测使用all diagnoses模式"""
        checker = ConsistencyChecker(time_window_days=7)

        frontpage_list = [
            self._make_frontpage(
                patient_id="P101",
                hospital_id="H101",
                main_diag=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
                other_diags=[DiagnosisInfo(name="高血压", icd_code="I10")]
            ),
            self._make_frontpage(
                patient_id="P102",
                hospital_id="H102",
                main_diag=DiagnosisInfo(name="急性胃炎", icd_code="K29.1"),
                other_diags=[]
            ),
        ]

        progress_notes_dict = {
            "P101": [
                self._make_progress_note(
                    patient_id="P101", hospital_id="H101",
                    record_date=datetime(2024, 3, 15),
                    note_type=NoteType.FIRST,
                    paragraphs=["患者因转移性右下腹痛8小时入院", "右下腹麦氏点压痛阳性"],
                    paragraph_types=["CURRENT", "CURRENT"]
                )
            ],
            "P102": [
                self._make_progress_note(
                    patient_id="P102", hospital_id="H102",
                    record_date=datetime(2024, 3, 16),
                    note_type=NoteType.FIRST,
                    paragraphs=["患者因上腹部饱胀不适3天入院", "无恶心呕吐"],
                    paragraph_types=["CURRENT", "CURRENT"]
                )
            ]
        }

        results = []
        for fp in frontpage_list:
            result = checker.check_all_diagnoses_consistency(
                fp, progress_notes_dict.get(fp.patient_id, [])
            )
            results.append(result)

        assert len(results) == 2
        # P101有1个其他诊断
        assert len(results[0].other_diagnosis_results) == 1
        # P102无其他诊断
        assert len(results[1].other_diagnosis_results) == 0
