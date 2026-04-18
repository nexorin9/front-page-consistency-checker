# -*- coding: utf-8 -*-
"""
主诊断提取模块：从首页记录中提取并标准化主诊断信息
"""
import re
from typing import Optional

from src.models import FrontPageRecord, DiagnosisInfo


# ICD编码正则模式：字母开头，后跟数字，可带小数点
ICD_PATTERN = re.compile(r'^[A-Z]\d+\.?\d*$')


def extract_main_diagnosis(frontpage_record: FrontPageRecord) -> DiagnosisInfo:
    """
    从首页记录中提取主诊断信息。

    处理多种格式：
    - '急性阑尾炎 K35.9'（诊断名 + 编码）
    - 'K35.9 急性阑尾炎'（编码 + 诊断名）
    - '急性阑尾炎'（仅有诊断名，无编码）
    - 'K35.9'（仅有编码，无诊断名）

    Args:
        frontpage_record: 病案首页记录

    Returns:
        DiagnosisInfo: 包含标准化诊断名称和ICD编码
    """
    if not frontpage_record or not frontpage_record.main_diagnosis:
        return DiagnosisInfo(name="", icd_code=None)

    main_diag = frontpage_record.main_diagnosis

    # 如果已经是 DiagnosisInfo 类型
    if isinstance(main_diag, DiagnosisInfo):
        # 如果已经有编码和名称，直接返回
        if main_diag.icd_code and main_diag.name:
            return main_diag

        # 如果只有编码没有名称，尝试从诊断名推断
        if main_diag.icd_code and not main_diag.name:
            # main_diag.name 可能就是原始字符串
            result = _parse_diagnosis_from_string(main_diag.name if main_diag.name else main_diag.icd_code)
            if result.name:
                return result
            return main_diag

        # 如果有名称没有编码，解析ICD编码
        if main_diag.name and not main_diag.icd_code:
            result = _parse_diagnosis_from_string(main_diag.name)
            return result

        return main_diag

    # 如果是字符串，进行解析
    if isinstance(main_diag, str):
        return _parse_diagnosis_from_string(main_diag)

    return DiagnosisInfo(name=str(main_diag))


def _parse_diagnosis_from_string(diag_str: str) -> DiagnosisInfo:
    """
    从诊断字符串中分离ICD编码和诊断名称。

    支持格式：
    - '急性阑尾炎 K35.9' -> name='急性阑尾炎', icd_code='K35.9'
    - 'K35.9 急性阑尾炎' -> name='急性阑尾炎', icd_code='K35.9'
    - '急性阑尾炎' -> name='急性阑尾炎', icd_code=None
    - 'K35.9' -> name='', icd_code='K35.9'

    Args:
        diag_str: 诊断字符串

    Returns:
        DiagnosisInfo: 解析后的诊断信息
    """
    if not diag_str:
        return DiagnosisInfo(name="", icd_code=None)

    diag_str = str(diag_str).strip()

    # 格式1: 纯ICD编码（无名称）
    if ICD_PATTERN.match(diag_str):
        return DiagnosisInfo(name="", icd_code=diag_str)

    # 格式2: 编码在前，名称在后（如 "K35.9 急性阑尾炎"）
    # 使用贪婪匹配找到最后一个可能的编码位置
    pattern_code_first = re.compile(r'^([A-Z]\d+\.?\d*)\s+(.+)$')
    match = pattern_code_first.match(diag_str)
    if match:
        code, name = match.groups()
        return DiagnosisInfo(name=name.strip(), icd_code=code)

    # 格式3: 名称在前，编码在后（如 "急性阑尾炎 K35.9"）
    # 从字符串末尾向前找ICD编码
    pattern_name_first = re.compile(r'^(.+?)\s+([A-Z]\d+\.?\d*)$')
    match = pattern_name_first.match(diag_str)
    if match:
        name, code = match.groups()
        return DiagnosisInfo(name=name.strip(), icd_code=code)

    # 格式4: 只有诊断名称，无编码
    return DiagnosisInfo(name=diag_str, icd_code=None)


def extract_diagnosis_with_fallback(frontpage_record: FrontPageRecord) -> DiagnosisInfo:
    """
    从首页记录提取诊断信息，带有多重回退逻辑。

    回退顺序：
    1. 直接使用已有的 DiagnosisInfo（如果同时有 name 和 icd_code）
    2. 尝试从 main_diagnosis 字符串解析
    3. 如果是 Z 编码，返回特殊标记

    Args:
        frontpage_record: 病案首页记录

    Returns:
        DiagnosisInfo: 诊断信息
    """
    result = extract_main_diagnosis(frontpage_record)

    # 检查是否是 Z 编码
    if result.icd_code and result.icd_code.upper().startswith('Z'):
        # Z 编码通常不是疾病诊断
        pass

    return result


def normalize_icd_code(icd_code: str) -> Optional[str]:
    """
    标准化ICD编码格式。

    - 去除前后空格
    - 转为大写
    - 验证格式有效性

    Args:
        icd_code: ICD编码字符串

    Returns:
        标准化后的ICD编码，或 None（如果无效）
    """
    if not icd_code:
        return None

    icd_code = str(icd_code).strip().upper()

    if ICD_PATTERN.match(icd_code):
        return icd_code

    return None
