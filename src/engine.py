# -*- coding: utf-8 -*-
"""
一致性检测核心引擎：比对首页主诊断与病程检索结果，输出「有依据/可疑无依据」判定
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Set

from .keyword_map import get_keywords_for_diagnosis, is_z_code_diagnosis
from .models import FrontPageRecord, ProgressNoteRecord, DiagnosisInfo
from .searcher import search_keywords_in_notes, MatchResult


@dataclass
class ConsistencyResult:
    """一致性检测结果"""
    patient_id: str
    hospital_id: str
    admit_date: datetime
    main_diagnosis: DiagnosisInfo
    result: str                    # "有依据" / "可疑无依据" / "非疾病诊断-跳过"
    hit_keywords: List[str] = field(default_factory=list)      # 命中的关键词列表
    evidence_summary: str = ""     # 命中的病程段落摘要
    note_dates: List[datetime] = field(default_factory=list)   # 命中的病程日期
    skip_reason: Optional[str] = None  # 跳过原因（当result为"非疾病诊断-跳过"时）
    other_diagnosis_results: List["ConsistencyResult"] = field(default_factory=list)  # 其他诊断检测结果


@dataclass
class ConsistencyChecker:
    """一致性检测器"""

    def __init__(self, time_window_days: int = 7):
        """
        初始化检测器

        Args:
            time_window_days: 病程检索时间窗口（天），默认7天
        """
        self.time_window_days = time_window_days

    def check_main_diagnosis_consistency(
        self,
        frontpage: FrontPageRecord,
        progress_notes: List[ProgressNoteRecord]
    ) -> ConsistencyResult:
        """
        检测单条首页记录的主诊断与病程记录的一致性

        Args:
            frontpage: 首页记录
            progress_notes: 该患者的病程记录列表

        Returns:
            一致性检测结果
        """
        patient_id = frontpage.patient_id
        hospital_id = frontpage.hospital_id
        admit_date = frontpage.admit_date
        main_diag = frontpage.main_diagnosis

        # 1. 检查是否是Z编码（非疾病诊断）
        if is_z_code_diagnosis(main_diag.name, main_diag.icd_code):
            return ConsistencyResult(
                patient_id=patient_id,
                hospital_id=hospital_id,
                admit_date=admit_date,
                main_diagnosis=main_diag,
                result="非疾病诊断-跳过",
                skip_reason="Z编码或非疾病诊断"
            )

        # 2. 获取该诊断应有关键词
        keywords = get_keywords_for_diagnosis(main_diag.name, main_diag.icd_code)

        # 3. 在病程中检索关键词
        match_results = search_keywords_in_notes(
            progress_notes,
            keywords,
            time_window_days=self.time_window_days,
            admit_date=admit_date
        )

        # 4. 判定结果
        if match_results:
            hit_keywords = list(set([r.keyword for r in match_results]))
            evidence_summaries = [r.paragraph_summary for r in match_results]
            evidence_summary = "\n".join(evidence_summaries[:3])  # 最多3条
            note_dates = [r.note_date for r in match_results]

            return ConsistencyResult(
                patient_id=patient_id,
                hospital_id=hospital_id,
                admit_date=admit_date,
                main_diagnosis=main_diag,
                result="有依据",
                hit_keywords=hit_keywords,
                evidence_summary=evidence_summary,
                note_dates=note_dates
            )
        else:
            return ConsistencyResult(
                patient_id=patient_id,
                hospital_id=hospital_id,
                admit_date=admit_date,
                main_diagnosis=main_diag,
                result="可疑无依据",
                hit_keywords=[],
                evidence_summary=""
            )

    def check_batch(
        self,
        frontpage_list: List[FrontPageRecord],
        progress_notes_dict: Dict[str, List[ProgressNoteRecord]]
    ) -> List[ConsistencyResult]:
        """
        批量检测首页记录

        Args:
            frontpage_list: 首页记录列表
            progress_notes_dict: 患者ID -> 病程记录列表的字典

        Returns:
            检测结果列表
        """
        results = []

        for frontpage in frontpage_list:
            patient_id = frontpage.patient_id
            progress_notes = progress_notes_dict.get(patient_id, [])

            result = self.check_main_diagnosis_consistency(frontpage, progress_notes)
            results.append(result)

        return results

    def check_all_diagnoses_consistency(
        self,
        frontpage: FrontPageRecord,
        progress_notes: List[ProgressNoteRecord]
    ) -> ConsistencyResult:
        """
        检测主诊断+其他诊断（前3位）的一致性

        Args:
            frontpage: 首页记录
            progress_notes: 病程记录列表

        Returns:
            主诊断检测结果（包含其他诊断结果）
        """
        # 先检测主诊断
        main_result = self.check_main_diagnosis_consistency(frontpage, progress_notes)

        # 检测其他诊断（前3位）
        other_results = []
        for other_diag in frontpage.other_diagnoses[:3]:
            # 创建仅含其他诊断的临时FrontPageRecord
            from dataclasses import replace
            temp_frontpage = replace(
                frontpage,
                main_diagnosis=other_diag,
                other_diagnoses=[]
            )

            other_result = self.check_main_diagnosis_consistency(temp_frontpage, progress_notes)
            other_results.append(other_result)

        main_result.other_diagnosis_results = other_results
        return main_result
