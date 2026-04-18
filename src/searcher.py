# -*- coding: utf-8 -*-
"""
病程文本检索模块：在病程记录段落中检索与主诊断相关的关键词
"""
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Set, Tuple, Dict

import jieba

# 预编译的正则表达式模式（用于中文分词后的匹配）
# 使用 re.compile 缓存编译结果，避免重复编译


@dataclass
class MatchResult:
    """关键词匹配结果"""
    diagnosis_name: str          # 诊断名称
    keyword: str                # 匹配的关键词
    position: str               # 匹配位置描述（如 "段落1, 字符位置10"）
    paragraph_summary: str       # 匹配段落的摘要（前后各20字）
    note_date: datetime         # 病程日期
    note_type: str              # 病程类型


# 预编译的正则模式缓存
_compiled_patterns: Dict[Tuple[str, str], re.Pattern] = {}


def _get_compiled_pattern(keyword: str, para_text: str) -> re.Pattern:
    """
    获取预编译的正则表达式模式
    使用缓存避免重复编译相同的模式
    """
    cache_key = (keyword, type(para_text).__name__)
    if cache_key not in _compiled_patterns:
        # 转义特殊字符， 构建单词边界匹配模式（适用于中英文混合）
        escaped = re.escape(keyword)
        # 对于中文，不使用词边界而是直接匹配
        pattern = re.compile(escaped, re.IGNORECASE)
        _compiled_patterns[cache_key] = pattern
    return _compiled_patterns[cache_key]


def _find_keyword_positions(para_upper: str, keywords_upper: Set[str]) -> List[Tuple[str, int]]:
    """
    高效查找段落中所有关键词的位置
    使用预编译正则表达式和集合操作优化性能

    Returns:
        [(keyword, position), ...] 关键词及其位置列表
    """
    matches = []
    for kw in keywords_upper:
        pattern = _get_compiled_pattern(kw, para_upper)
        for match in pattern.finditer(para_upper):
            matches.append((kw, match.start()))
    return matches


def search_in_paragraphs(paragraphs: List[str], keywords: Set[str], paragraph_types: Optional[List[str]] = None) -> List[MatchResult]:
    """
    在病程段落中检索关键词

    Args:
        paragraphs: 段落文本列表
        keywords: 要检索的关键词集合
        paragraph_types: 每段类型列表（'CURRENT' 或 'HISTORY'），可选

    Returns:
        匹配结果列表
    """
    results = []
    if not keywords:
        return results

    # 预转换关键词为大写（避免重复转换）
    keywords_upper = {kw.upper(): kw for kw in keywords}

    for para_idx, para in enumerate(paragraphs):
        # 如果提供了段落类型且该段为既往史，则跳过
        if paragraph_types and para_idx < len(paragraph_types):
            if paragraph_types[para_idx] == "HISTORY":
                continue

        para_upper = para.upper()
        para_len = len(para)

        # 使用优化的位置查找
        positions = _find_keyword_positions(para_upper, keywords_upper)

        for kw_upper, kw_pos in positions:
            kw = keywords_upper[kw_upper]
            start = max(0, kw_pos - 20)
            end = min(para_len, kw_pos + len(kw) + 20)
            summary = para[start:end]

            results.append(MatchResult(
                diagnosis_name="",
                keyword=kw,
                position=f"段落{para_idx + 1}, 字符位置{kw_pos}",
                paragraph_summary=("..." + summary + "...") if start > 0 or end < para_len else summary,
                note_date=datetime.now(),
                note_type=""
            ))

    return results


def search_keywords_in_notes(
    progress_notes,
    keywords: Set[str],
    time_window_days: int = 7,
    admit_date: Optional[datetime] = None
) -> List[MatchResult]:
    """
    在病程记录列表中检索关键词

    Args:
        progress_notes: 病程记录列表（ProgressNoteRecord列表）
        keywords: 要检索的关键词集合
        time_window_days: 时间窗口（天），默认7天
        admit_date: 入院日期，用于过滤仅检查入院后N天内的病程

    Returns:
        匹配结果列表
    """
    results = []

    for note in progress_notes:
        # 如果提供了入院日期，只检查入院后time_window_days天内的病程
        if admit_date:
            days_diff = (note.record_date - admit_date).days
            if days_diff < 0 or days_diff > time_window_days:
                continue

        # 在段落中检索
        para_results = search_in_paragraphs(
            note.paragraphs,
            keywords,
            note.paragraph_types if hasattr(note, 'paragraph_types') else None
        )

        for res in para_results:
            res.diagnosis_name = ""
            res.note_date = note.record_date
            res.note_type = note.note_type.value if hasattr(note.note_type, 'value') else str(note.note_type)

        results.extend(para_results)

    return results
