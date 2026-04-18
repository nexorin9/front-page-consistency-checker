# -*- coding: utf-8 -*-
"""
测试 formatter 模块：Ledger输出格式化
"""
import csv
import io
import json
from datetime import datetime

import pytest

from src.engine import ConsistencyResult, ConsistencyChecker
from src.formatter import (
    format_ledger,
    format_ledger_csv,
    format_ledger_json,
    to_ledger_dataframe,
    format_summary,
    _format_diagnosis,
    _format_date,
    _get_check_suggestion
)
from src.models import DiagnosisInfo


class TestFormatDiagnosis:
    """测试诊断信息格式化"""

    def test_format_with_icd(self):
        diag = DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9")
        result = _format_diagnosis(diag)
        assert result == "急性阑尾炎 K35.9"

    def test_format_without_icd(self):
        diag = DiagnosisInfo(name="急性阑尾炎")
        result = _format_diagnosis(diag)
        assert result == "急性阑尾炎"

    def test_format_empty(self):
        diag = DiagnosisInfo(name="")
        result = _format_diagnosis(diag)
        assert result == ""


class TestFormatDate:
    """测试日期格式化"""

    def test_format_valid_date(self):
        dt = datetime(2024, 3, 15)
        result = _format_date(dt)
        assert result == "2024-03-15"

    def test_format_none_date(self):
        result = _format_date(None)
        assert result == ""


class TestCheckSuggestion:
    """测试核查建议生成"""

    def test_suggestion_has_evidence(self):
        result = ConsistencyResult(
            patient_id="P001",
            hospital_id="H001",
            admit_date=datetime(2024, 3, 1),
            main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
            result="有依据",
            hit_keywords=["阑尾", "右下腹"]
        )
        assert _get_check_suggestion(result) == "通过"

    def test_suggestion_suspicious(self):
        result = ConsistencyResult(
            patient_id="P001",
            hospital_id="H001",
            admit_date=datetime(2024, 3, 1),
            main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
            result="可疑无依据",
            hit_keywords=[]
        )
        assert _get_check_suggestion(result) == "需人工核查：病程7天内未见诊断依据"

    def test_suggestion_skipped(self):
        result = ConsistencyResult(
            patient_id="P001",
            hospital_id="H001",
            admit_date=datetime(2024, 3, 1),
            main_diagnosis=DiagnosisInfo(name="Z03.9", icd_code="Z03.9"),
            result="非疾病诊断-跳过",
            skip_reason="Z编码或非疾病诊断"
        )
        assert _get_check_suggestion(result) == "跳过：Z编码或非疾病诊断"


class TestFormatLedger:
    """测试Ledger表格输出"""

    def test_format_empty_results(self):
        result = format_ledger([])
        assert result == "无检测结果"

    def test_format_single_result_with_evidence(self):
        results = [
            ConsistencyResult(
                patient_id="P001",
                hospital_id="H001",
                admit_date=datetime(2024, 3, 1),
                main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
                result="有依据",
                hit_keywords=["阑尾", "右下腹"],
                note_dates=[datetime(2024, 3, 2)]
            )
        ]
        output = format_ledger(results)
        assert "P001" in output
        assert "H001" in output
        assert "急性阑尾炎" in output
        assert "有依据" in output
        assert "通过" in output

    def test_format_single_result_suspicious(self):
        results = [
            ConsistencyResult(
                patient_id="P002",
                hospital_id="H002",
                admit_date=datetime(2024, 3, 5),
                main_diagnosis=DiagnosisInfo(name="急性胃炎"),
                result="可疑无依据",
                hit_keywords=[]
            )
        ]
        output = format_ledger(results)
        assert "P002" in output
        assert "可疑无依据" in output
        assert "需人工核查" in output

    def test_format_multiple_results(self):
        results = [
            ConsistencyResult(
                patient_id="P001",
                hospital_id="H001",
                admit_date=datetime(2024, 3, 1),
                main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
                result="有依据",
                hit_keywords=["阑尾"]
            ),
            ConsistencyResult(
                patient_id="P002",
                hospital_id="H002",
                admit_date=datetime(2024, 3, 5),
                main_diagnosis=DiagnosisInfo(name="急性胃炎"),
                result="可疑无依据"
            )
        ]
        output = format_ledger(results)
        assert "P001" in output
        assert "P002" in output


class TestFormatLedgerCSV:
    """测试CSV格式输出"""

    def test_csv_header(self):
        results = [
            ConsistencyResult(
                patient_id="P001",
                hospital_id="H001",
                admit_date=datetime(2024, 3, 1),
                main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
                result="有依据",
                hit_keywords=["阑尾"]
            )
        ]
        output = format_ledger_csv(results)
        reader = csv.DictReader(io.StringIO(output))
        headers = reader.fieldnames
        assert "患者ID" in headers
        assert "住院号" in headers
        assert "判定结果" in headers
        assert "核查建议" in headers

    def test_csv_content(self):
        results = [
            ConsistencyResult(
                patient_id="P001",
                hospital_id="H001",
                admit_date=datetime(2024, 3, 1),
                main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
                result="有依据",
                hit_keywords=["阑尾", "右下腹"]
            )
        ]
        output = format_ledger_csv(results)
        reader = csv.DictReader(io.StringIO(output))
        row = next(reader)
        assert row["患者ID"] == "P001"
        assert row["住院号"] == "H001"
        assert row["主诊断"] == "急性阑尾炎"
        assert row["ICD编码"] == "K35.9"
        assert "阑尾" in row["命中关键词"]
        assert row["核查建议"] == "通过"


class TestFormatLedgerJSON:
    """测试JSON格式输出"""

    def test_json_structure(self):
        results = [
            ConsistencyResult(
                patient_id="P001",
                hospital_id="H001",
                admit_date=datetime(2024, 3, 1),
                main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
                result="有依据",
                hit_keywords=["阑尾"]
            )
        ]
        output = format_ledger_json(results)
        data = json.loads(output)
        assert len(data) == 1
        assert data[0]["patient_id"] == "P001"
        assert data[0]["main_diagnosis"] == "急性阑尾炎"
        assert data[0]["result"] == "有依据"

    def test_json_empty_results(self):
        output = format_ledger_json([])
        data = json.loads(output)
        assert data == []


class TestToDataFrame:
    """测试DataFrame转换"""

    def test_dataframe_columns(self):
        results = [
            ConsistencyResult(
                patient_id="P001",
                hospital_id="H001",
                admit_date=datetime(2024, 3, 1),
                main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
                result="有依据",
                hit_keywords=["阑尾"]
            )
        ]
        df = to_ledger_dataframe(results)
        expected_columns = ["患者ID", "住院号", "入院日期", "主诊断", "ICD编码",
                           "判定结果", "其他诊断", "命中关键词", "病程日期", "核查建议"]
        assert list(df.columns) == expected_columns

    def test_dataframe_empty(self):
        df = to_ledger_dataframe([])
        assert len(df) == 0
        assert len(df.columns) > 0

    def test_dataframe_content(self):
        results = [
            ConsistencyResult(
                patient_id="P001",
                hospital_id="H001",
                admit_date=datetime(2024, 3, 1),
                main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
                result="有依据",
                hit_keywords=["阑尾", "右下腹"]
            )
        ]
        df = to_ledger_dataframe(results)
        assert df.iloc[0]["患者ID"] == "P001"
        assert df.iloc[0]["主诊断"] == "急性阑尾炎"


class TestFormatSummary:
    """测试统计摘要"""

    def test_summary_all_types(self):
        results = [
            ConsistencyResult(
                patient_id="P001",
                hospital_id="H001",
                admit_date=datetime(2024, 3, 1),
                main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
                result="有依据"
            ),
            ConsistencyResult(
                patient_id="P002",
                hospital_id="H002",
                admit_date=datetime(2024, 3, 2),
                main_diagnosis=DiagnosisInfo(name="急性胃炎"),
                result="可疑无依据"
            ),
            ConsistencyResult(
                patient_id="P003",
                hospital_id="H003",
                admit_date=datetime(2024, 3, 3),
                main_diagnosis=DiagnosisInfo(name="Z03.9", icd_code="Z03.9"),
                result="非疾病诊断-跳过",
                skip_reason="Z编码"
            )
        ]
        summary = format_summary(results)
        assert "总记录数：3" in summary
        assert "有依据（通过）：1" in summary
        assert "可疑无依据（待核查）：1" in summary
        assert "非疾病诊断（跳过）：1" in summary

    def test_summary_empty(self):
        summary = format_summary([])
        assert summary == "无检测结果"