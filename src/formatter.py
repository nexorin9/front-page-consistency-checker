# -*- coding: utf-8 -*-
"""
Ledger输出格式化：将一致性检测结果格式化为多种输出格式
"""
import csv
import io
import json
from datetime import datetime
from typing import List

import pandas as pd

from .engine import ConsistencyResult


def _format_diagnosis(diagnosis) -> str:
    """格式化诊断信息为字符串"""
    if diagnosis.icd_code:
        return f"{diagnosis.name} {diagnosis.icd_code}"
    return diagnosis.name


def _format_date(dt: datetime) -> str:
    """格式化日期为字符串"""
    if dt:
        return dt.strftime("%Y-%m-%d")
    return ""


def _format_dates(dates: List[datetime]) -> str:
    """格式化日期列表为字符串"""
    if not dates:
        return ""
    return "; ".join([d.strftime("%Y-%m-%d") for d in dates])


def _get_check_suggestion(result: ConsistencyResult) -> str:
    """根据检测结果生成核查建议"""
    if result.result == "有依据":
        return "通过"
    elif result.result == "非疾病诊断-跳过":
        return f"跳过：{result.skip_reason or '非疾病诊断'}"
    elif result.result == "可疑无依据":
        return "需人工核查：病程7天内未见诊断依据"
    else:
        return "未知状态"


def _format_other_diagnoses_row(other_results: List["ConsistencyResult"]) -> str:
    """格式化其他诊断列表为单行摘要字符串"""
    if not other_results:
        return "-"
    parts = []
    for r in other_results:
        diag_name = r.main_diagnosis.name
        if len(diag_name) > 10:
            diag_name = diag_name[:8] + ".."
        parts.append(f"{diag_name}:{r.result}")
    return "; ".join(parts)


def format_ledger(results: List[ConsistencyResult]) -> str:
    """
    将检测结果格式化为CLI表格输出

    Args:
        results: 一致性检测结果列表

    Returns:
        格式化的表格字符串
    """
    if not results:
        return "无检测结果"

    # 表头
    header = (
        f"{'患者ID':<10} {'住院号':<12} {'入院日期':<12} {'主诊断':<22} "
        f"{'判定结果':<14} {'其他诊断':<30} {'命中关键词':<18} {'病程日期':<18} {'核查建议':<16}"
    )
    separator = "=" * len(header)

    lines = [separator, header, separator]

    for r in results:
        diagnosis_str = _format_diagnosis(r.main_diagnosis)
        # 截断过长的诊断名称
        if len(diagnosis_str) > 21:
            diagnosis_str = diagnosis_str[:19] + ".."

        other_diag_str = _format_other_diagnoses_row(r.other_diagnosis_results)
        if len(other_diag_str) > 29:
            other_diag_str = other_diag_str[:27] + ".."

        keywords_str = ", ".join(r.hit_keywords) if r.hit_keywords else "-"
        if len(keywords_str) > 17:
            keywords_str = keywords_str[:15] + ".."

        note_dates_str = _format_dates(r.note_dates)
        if len(note_dates_str) > 17:
            note_dates_str = note_dates_str[:15] + ".."

        suggestion = _get_check_suggestion(r)
        if len(suggestion) > 15:
            suggestion = suggestion[:13] + ".."

        line = (
            f"{r.patient_id:<10} {r.hospital_id:<12} "
            f"{_format_date(r.admit_date):<12} {diagnosis_str:<22} "
            f"{r.result:<14} {other_diag_str:<30} "
            f"{keywords_str:<18} {note_dates_str:<18} {suggestion:<16}"
        )
        lines.append(line)

    lines.append(separator)
    return "\n".join(lines)


def format_ledger_csv(results: List[ConsistencyResult]) -> str:
    """
    将检测结果格式化为CSV格式

    Args:
        results: 一致性检测结果列表

    Returns:
        CSV格式字符串
    """
    output = io.StringIO()
    fieldnames = [
        "患者ID", "住院号", "入院日期", "主诊断", "ICD编码",
        "判定结果", "其他诊断", "命中关键词", "病程日期", "核查建议"
    ]

    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()

    for r in results:
        other_diag_str = _format_other_diagnoses_row(r.other_diagnosis_results)
        writer.writerow({
            "患者ID": r.patient_id,
            "住院号": r.hospital_id,
            "入院日期": _format_date(r.admit_date),
            "主诊断": r.main_diagnosis.name,
            "ICD编码": r.main_diagnosis.icd_code or "",
            "判定结果": r.result,
            "其他诊断": other_diag_str,
            "命中关键词": "; ".join(r.hit_keywords) if r.hit_keywords else "",
            "病程日期": _format_dates(r.note_dates),
            "核查建议": _get_check_suggestion(r)
        })

    return output.getvalue()


def format_ledger_json(results: List[ConsistencyResult]) -> str:
    """
    将检测结果格式化为JSON格式

    Args:
        results: 一致性检测结果列表

    Returns:
        JSON格式字符串
    """
    ledger_data = []
    for r in results:
        other_diag_list = []
        for other_r in r.other_diagnosis_results:
            other_diag_list.append({
                "diagnosis": other_r.main_diagnosis.name,
                "icd_code": other_r.main_diagnosis.icd_code or "",
                "result": other_r.result,
                "hit_keywords": other_r.hit_keywords,
                "note_dates": [_format_date(d) for d in other_r.note_dates],
                "skip_reason": other_r.skip_reason
            })
        ledger_data.append({
            "patient_id": r.patient_id,
            "hospital_id": r.hospital_id,
            "admit_date": _format_date(r.admit_date),
            "main_diagnosis": r.main_diagnosis.name,
            "icd_code": r.main_diagnosis.icd_code or "",
            "result": r.result,
            "hit_keywords": r.hit_keywords,
            "note_dates": [_format_date(d) for d in r.note_dates],
            "evidence_summary": r.evidence_summary,
            "skip_reason": r.skip_reason,
            "check_suggestion": _get_check_suggestion(r),
            "other_diagnosis_results": other_diag_list
        })

    return json.dumps(ledger_data, ensure_ascii=False, indent=2)


def to_ledger_dataframe(results: List[ConsistencyResult]) -> pd.DataFrame:
    """
    将检测结果转换为pandas DataFrame，方便Web展示

    Args:
        results: 一致性检测结果列表

    Returns:
        包含检测结果的DataFrame
    """
    if not results:
        return pd.DataFrame(columns=[
            "患者ID", "住院号", "入院日期", "主诊断", "ICD编码",
            "判定结果", "其他诊断", "命中关键词", "病程日期", "核查建议"
        ])

    data = []
    for r in results:
        other_diag_str = _format_other_diagnoses_row(r.other_diagnosis_results)
        data.append({
            "患者ID": r.patient_id,
            "住院号": r.hospital_id,
            "入院日期": _format_date(r.admit_date),
            "主诊断": r.main_diagnosis.name,
            "ICD编码": r.main_diagnosis.icd_code or "",
            "判定结果": r.result,
            "其他诊断": other_diag_str,
            "命中关键词": "; ".join(r.hit_keywords) if r.hit_keywords else "",
            "病程日期": _format_dates(r.note_dates),
            "核查建议": _get_check_suggestion(r)
        })

    return pd.DataFrame(data)


def format_summary(results: List[ConsistencyResult]) -> str:
    """
    生成检测统计摘要

    Args:
        results: 一致性检测结果列表

    Returns:
        统计摘要字符串
    """
    if not results:
        return "无检测结果"

    total = len(results)
    has_evidence = sum(1 for r in results if r.result == "有依据")
    suspicious = sum(1 for r in results if r.result == "可疑无依据")
    skipped = sum(1 for r in results if r.result == "非疾病诊断-跳过")

    summary = [
        "=" * 40,
        "检测统计摘要",
        "=" * 40,
        f"总记录数：{total}",
        f"有依据（通过）：{has_evidence}",
        f"可疑无依据（待核查）：{suspicious}",
        f"非疾病诊断（跳过）：{skipped}",
        "=" * 40
    ]

    return "\n".join(summary)