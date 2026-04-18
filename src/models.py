# -*- coding: utf-8 -*-
"""
数据模型：病案首页与病程记录结构定义
"""
import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import List, Optional, Union

import pandas as pd


class NoteType(Enum):
    """病程记录类型枚举"""
    FIRST = "首次病程"       # 首次病程记录
    DAILY = "日常病程"        # 日常病程记录
    SUPERVISOR = "上级医师查房"  # 上级医师查房记录


@dataclass
class DiagnosisInfo:
    """诊断信息（ICD编码+诊断名称）"""
    name: str           # 诊断名称（纯中文/英文）
    icd_code: Optional[str] = None  # ICD-10编码，如 K35.9

    def __repr__(self):
        if self.icd_code:
            return f"{self.name} {self.icd_code}"
        return self.name


@dataclass
class FrontPageRecord:
    """病案首页记录"""
    patient_id: str           # 患者ID
    hospital_id: str          # 住院号
    admit_date: datetime      # 入院日期
    discharge_date: datetime  # 出院日期
    main_diagnosis: DiagnosisInfo  # 主要诊断
    other_diagnoses: List[DiagnosisInfo] = field(default_factory=list)  # 其他诊断列表

    @property
    def diagnosis_list(self) -> List[DiagnosisInfo]:
        """返回包含主诊断和其他诊断的完整列表"""
        return [self.main_diagnosis] + self.other_diagnoses


@dataclass
class ProgressNoteRecord:
    """病程记录"""
    patient_id: str           # 患者ID
    hospital_id: str          # 住院号
    record_date: datetime     # 记录日期
    note_type: NoteType       # 记录类型
    paragraphs: List[str] = field(default_factory=list)  # 段落文本列表
    paragraph_types: List[str] = field(default_factory=list)  # 每段类型：'CURRENT' 或 'HISTORY'

    def add_paragraph(self, text: str, ptype: str = "CURRENT"):
        """添加段落，自动设置类型"""
        self.paragraphs.append(text)
        self.paragraph_types.append(ptype)


class FrontPageParser:
    """首页数据解析器"""

    SUPPORTED_FORMATS = ["csv", "excel", "json"]

    def __init__(self):
        pass

    def parse_file(self, filepath: Union[str, Path]) -> List[FrontPageRecord]:
        """根据文件扩展名自动选择解析方式"""
        filepath = Path(filepath)
        suffix = filepath.suffix.lower()

        if suffix == ".csv":
            return self.parse_csv(filepath)
        elif suffix in [".xlsx", ".xls"]:
            return self.parse_excel(filepath)
        elif suffix == ".json":
            return self.parse_json(filepath)
        else:
            raise ValueError(f"不支持的文件格式: {suffix}，支持的格式: {self.SUPPORTED_FORMATS}")

    def parse_csv(self, filepath: Union[str, Path]) -> List[FrontPageRecord]:
        """从CSV文件解析首页数据"""
        df = pd.read_csv(filepath)
        return self._parse_dataframe(df)

    def parse_excel(self, filepath: Union[str, Path]) -> List[FrontPageRecord]:
        """从Excel文件解析首页数据"""
        df = pd.read_excel(filepath)
        return self._parse_dataframe(df)

    def parse_json(self, filepath: Union[str, Path]) -> List[FrontPageRecord]:
        """从JSON文件解析首页数据"""
        import json
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        records = []
        for item in data:
            record = self._parse_dict(item)
            if record:
                records.append(record)
        return records

    def _parse_dataframe(self, df: pd.DataFrame) -> List[FrontPageRecord]:
        """从DataFrame解析首页数据"""
        records = []
        for _, row in df.iterrows():
            record = self._parse_dict(row.to_dict())
            if record:
                records.append(record)
        return records

    def _parse_dict(self, data: dict) -> Optional[FrontPageRecord]:
        """从字典解析单条首页记录"""
        try:
            # 解析主诊断
            main_diag_data = data.get("main_diagnosis", {})
            if isinstance(main_diag_data, str):
                # 如果是字符串，尝试分离ICD编码和诊断名
                main_diag = self._parse_diagnosis_string(main_diag_data)
            else:
                main_diag = DiagnosisInfo(
                    name=main_diag_data.get("name", main_diag_data.get("诊断名称", "")),
                    icd_code=main_diag_data.get("icd_code", main_diag_data.get("ICD编码"))
                )

            # 解析其他诊断列表
            other_diags = []
            other_diag_data = data.get("other_diagnoses", data.get("其他诊断", []))
            if isinstance(other_diag_data, str):
                # 逗号分隔的字符串
                for diag_str in other_diag_data.split(","):
                    diag_str = diag_str.strip()
                    if diag_str:
                        other_diags.append(self._parse_diagnosis_string(diag_str))
            elif isinstance(other_diag_data, list):
                for diag in other_diag_data:
                    if isinstance(diag, str):
                        other_diags.append(self._parse_diagnosis_string(diag))
                    else:
                        other_diags.append(DiagnosisInfo(
                            name=diag.get("name", diag.get("诊断名称", "")),
                            icd_code=diag.get("icd_code", diag.get("ICD编码"))
                        ))

            # 解析日期
            admit_date = self._parse_date(data.get("admit_date", data.get("入院日期")))
            discharge_date = self._parse_date(data.get("discharge_date", data.get("出院日期")))

            return FrontPageRecord(
                patient_id=str(data.get("patient_id", data.get("患者ID", ""))),
                hospital_id=str(data.get("hospital_id", data.get("住院号", ""))),
                admit_date=admit_date,
                discharge_date=discharge_date,
                main_diagnosis=main_diag,
                other_diagnoses=other_diags
            )
        except Exception as e:
            print(f"解析首页记录失败: {e}, 数据: {data}")
            return None

    def _parse_diagnosis_string(self, diag_str: str) -> DiagnosisInfo:
        """从字符串解析诊断信息，分离ICD编码和诊断名"""
        import re
        diag_str = diag_str.strip()

        # 先检查是否是纯ICD编码（无名称）
        pure_icd_pattern = r'^[A-Z]\d+\.?\d*$'
        if re.match(pure_icd_pattern, diag_str):
            return DiagnosisInfo(name="", icd_code=diag_str)

        # 匹配ICD编码+名称模式：编码在前（如 "急性阑尾炎 K35.9"）
        pattern1 = r'^([A-Z]\d+\.?\d*)\s+(.+)$'
        match1 = re.match(pattern1, diag_str)
        if match1:
            return DiagnosisInfo(name=match1.group(2).strip(), icd_code=match1.group(1))

        # 匹配名称+编码模式（如 "K35.9 急性阑尾炎"）
        pattern2 = r'^(.+?)\s+([A-Z]\d+\.?\d*)$'
        match2 = re.match(pattern2, diag_str)
        if match2:
            return DiagnosisInfo(name=match2.group(1).strip(), icd_code=match2.group(2))

        # 没有编码，只有诊断名
        return DiagnosisInfo(name=diag_str)

    def _parse_date(self, date_value) -> datetime:
        """解析日期，支持多种格式"""
        if isinstance(date_value, datetime):
            return date_value
        if isinstance(date_value, str):
            # 尝试多种日期格式
            formats = [
                "%Y-%m-%d",
                "%Y/%m/%d",
                "%Y%m%d",
                "%d/%m/%Y",
                "%d-%m-%Y"
            ]
            for fmt in formats:
                try:
                    return datetime.strptime(date_value, fmt)
                except ValueError:
                    continue
        return datetime.now()


class ProgressNoteParser:
    """病程记录解析器"""

    SUPPORTED_FORMATS = ["csv", "excel", "json"]

    def __init__(self):
        pass

    def parse_file(self, filepath: Union[str, Path]) -> List[ProgressNoteRecord]:
        """根据文件扩展名自动选择解析方式"""
        filepath = Path(filepath)
        suffix = filepath.suffix.lower()

        if suffix == ".csv":
            return self.parse_csv(filepath)
        elif suffix in [".xlsx", ".xls"]:
            return self.parse_excel(filepath)
        elif suffix == ".json":
            return self.parse_json(filepath)
        else:
            raise ValueError(f"不支持的文件格式: {suffix}，支持的格式: {self.SUPPORTED_FORMATS}")

    def parse_csv(self, filepath: Union[str, Path]) -> List[ProgressNoteRecord]:
        """从CSV文件解析病程记录"""
        df = pd.read_csv(filepath)
        return self._parse_dataframe(df)

    def parse_excel(self, filepath: Union[str, Path]) -> List[ProgressNoteRecord]:
        """从Excel文件解析病程记录"""
        df = pd.read_excel(filepath)
        return self._parse_dataframe(df)

    def parse_json(self, filepath: Union[str, Path]) -> List[ProgressNoteRecord]:
        """从JSON文件解析病程记录"""
        import json
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        records = []
        for item in data:
            record = self._parse_dict(item)
            if record:
                records.append(record)
        return records

    def _parse_dataframe(self, df: pd.DataFrame) -> List[ProgressNoteRecord]:
        """从DataFrame解析病程记录"""
        records = []
        for _, row in df.iterrows():
            record = self._parse_dict(row.to_dict())
            if record:
                records.append(record)
        return records

    def _parse_dict(self, data: dict) -> Optional[ProgressNoteRecord]:
        """从字典解析单条病程记录"""
        try:
            # 解析记录类型
            note_type_str = data.get("note_type", data.get("记录类型", "日常病程"))
            note_type = self._parse_note_type(note_type_str)

            # 解析日期
            record_date = self._parse_date(data.get("record_date", data.get("记录日期")))

            # 解析段落
            paragraphs = []
            paragraph_types = []

            para_data = data.get("paragraphs", data.get("段落", []))
            ptype_data = data.get("paragraph_types", data.get("段落类型", []))

            if isinstance(para_data, str):
                # 多个段落用 | 或 \n 分隔
                parts = re.split(r'[|\n]', para_data)
                # 如果 ptype_data 是字符串，也按 | 分隔
                if isinstance(ptype_data, str):
                    ptype_parts = re.split(r'[|\n]', ptype_data)
                else:
                    ptype_parts = []
                for i, part in enumerate(parts):
                    part = part.strip()
                    if part:
                        paragraphs.append(part)
                        # 根据 ptype_data 确定类型
                        if i < len(ptype_parts) and ptype_parts[i].strip():
                            paragraph_types.append(ptype_parts[i].strip().upper())
                        else:
                            paragraph_types.append(self._detect_paragraph_type(part))
            elif isinstance(para_data, list):
                for i, para in enumerate(para_data):
                    paragraphs.append(str(para))
                    if isinstance(ptype_data, list) and i < len(ptype_data):
                        paragraph_types.append(ptype_data[i])
                    else:
                        paragraph_types.append(self._detect_paragraph_type(str(para)))

            return ProgressNoteRecord(
                patient_id=str(data.get("patient_id", data.get("患者ID", ""))),
                hospital_id=str(data.get("hospital_id", data.get("住院号", ""))),
                record_date=record_date,
                note_type=note_type,
                paragraphs=paragraphs,
                paragraph_types=paragraph_types
            )
        except Exception as e:
            print(f"解析病程记录失败: {e}, 数据: {data}")
            return None

    def _parse_note_type(self, type_str: str) -> NoteType:
        """解析记录类型字符串"""
        type_str = str(type_str).strip()
        if "首次" in type_str:
            return NoteType.FIRST
        elif "上级" in type_str or "查房" in type_str:
            return NoteType.SUPERVISOR
        else:
            return NoteType.DAILY

    def _detect_paragraph_type(self, paragraph_text: str) -> str:
        """通过关键词判断段落是'CURRENT'（本次）还是'HISTORY'（既往史）"""
        history_markers = ["既往史", "病史", "曾于", "以往", "往昔", "曾有", "既有"]
        for marker in history_markers:
            if marker in paragraph_text:
                return "HISTORY"
        return "CURRENT"

    def _parse_date(self, date_value) -> datetime:
        """解析日期，支持多种格式"""
        if isinstance(date_value, datetime):
            return date_value
        if isinstance(date_value, str):
            formats = [
                "%Y-%m-%d",
                "%Y/%m/%d",
                "%Y%m%d",
                "%d/%m/%Y",
                "%d-%m-%Y"
            ]
            for fmt in formats:
                try:
                    return datetime.strptime(date_value, fmt)
                except ValueError:
                    continue
        return datetime.now()