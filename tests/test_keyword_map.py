# -*- coding: utf-8 -*-
"""
测试诊断关键词映射表
"""
import pytest
from src.keyword_map import (
    DIAGNOSIS_KEYWORD_MAP,
    get_keywords_for_diagnosis,
    build_keyword_map_from_icd,
    is_z_code_diagnosis,
    get_all_icd_codes,
    get_system_categories,
    Z_CODE_PREFIXES,
)


class TestKeywordMap:
    """测试关键词映射表"""

    def test_map_has_30_plus_diagnoses(self):
        """映射表应包含至少30种诊断"""
        assert len(DIAGNOSIS_KEYWORD_MAP) >= 30, f"映射表仅包含 {len(DIAGNOSIS_KEYWORD_MAP)} 种诊断"

    def test_icd_k35_acute_appendicitis(self):
        """ICD K35.9 急性阑尾炎"""
        keywords = get_keywords_for_diagnosis("急性阑尾炎", "K35.9")
        assert "阑尾" in keywords
        assert "右下腹痛" in keywords
        assert "麦氏点" in keywords

    def test_icd_k81_cholecystitis(self):
        """ICD K81.0 胆囊炎"""
        keywords = get_keywords_for_diagnosis("胆囊炎", "K81.0")
        assert "胆囊炎" in keywords
        assert "墨菲征" in keywords

    def test_icd_i21_mi(self):
        """ICD I21.0 急性心肌梗死"""
        keywords = get_keywords_for_diagnosis("急性心肌梗死", "I21.0")
        assert "胸痛" in keywords
        assert "心电图" in keywords
        assert "ST段" in keywords
        assert "肌钙蛋白" in keywords

    def test_icd_j18_pneumonia(self):
        """ICD J18.9 肺炎"""
        keywords = get_keywords_for_diagnosis("肺炎", "J18.9")
        assert "咳嗽" in keywords
        assert "发热" in keywords
        assert "胸片" in keywords

    def test_icd_e11_type2_diabetes(self):
        """ICD E11.9 2型糖尿病"""
        keywords = get_keywords_for_diagnosis("2型糖尿病", "E11.9")
        assert "多饮" in keywords
        assert "血糖升高" in keywords
        assert "二甲双胍" in keywords

    def test_fuzzy_match_by_name(self):
        """模糊匹配：仅通过诊断名称查找"""
        keywords = get_keywords_for_diagnosis("阑尾炎")
        assert len(keywords) > 0
        assert "阑尾" in keywords or "右下腹痛" in keywords

    def test_fuzzy_match_gastritis(self):
        """模糊匹配：急性胃炎"""
        keywords = get_keywords_for_diagnosis("急性胃炎")
        assert len(keywords) > 0

    def test_build_keyword_map_from_icd(self):
        """通过ICD编码构建映射"""
        result = build_keyword_map_from_icd("K35.9")
        assert result is not None
        assert "K35.9" in result

    def test_build_keyword_map_from_icd_no_dot(self):
        """ICD编码不带小数点"""
        result = build_keyword_map_from_icd("K359")
        assert result is not None

    def test_build_keyword_map_from_icd_not_found(self):
        """ICD编码不存在"""
        result = build_keyword_map_from_icd("X99.9")
        assert result is None

    def test_is_z_code_with_prefix(self):
        """Z编码判断"""
        assert is_z_code_diagnosis("Z00.0", None) is True
        assert is_z_code_diagnosis("其他随诊检查", None) is True
        assert is_z_code_diagnosis("无阳性发现", None) is True

    def test_is_z_code_with_icd(self):
        """通过ICD编码判断Z编码"""
        assert is_z_code_diagnosis("健康检查", "Z00.0") is True
        assert is_z_code_diagnosis("诊断名", "Z01.1") is True

    def test_is_not_z_code(self):
        """非Z编码诊断"""
        assert is_z_code_diagnosis("急性阑尾炎", "K35.9") is False
        assert is_z_code_diagnosis("肺炎", "J18.9") is False
        assert is_z_code_diagnosis("高血压", "I10.0") is False

    def test_get_all_icd_codes(self):
        """获取所有ICD编码"""
        codes = get_all_icd_codes()
        assert len(codes) >= 30
        assert "K35.9" in codes
        assert "I21.0" in codes

    def test_get_system_categories(self):
        """获取系统分类"""
        categories = get_system_categories()
        assert "消化系统" in categories
        assert "心血管系统" in categories
        assert len(categories["消化系统"]) > 0

    def test_keyword_map_values_are_sets(self):
        """所有映射值应为集合类型"""
        for icd, keywords in DIAGNOSIS_KEYWORD_MAP.items():
            assert isinstance(keywords, (set, frozenset)), f"{icd} 的关键词不是集合类型"

    def test_appendicitis_keywords_complete(self):
        """阑尾炎关键词应包含典型症状"""
        keywords = get_keywords_for_diagnosis("急性阑尾炎", "K35.9")
        # 必须包含的关键词
        must_have = ["阑尾", "右下腹痛", "麦氏点"]
        for kw in must_have:
            assert kw in keywords, f"阑尾炎关键词缺少 {kw}"

    def test_mi_keywords_complete(self):
        """心肌梗死关键词应包含典型表现"""
        keywords = get_keywords_for_diagnosis("急性心肌梗死", "I21.0")
        must_have = ["胸痛", "心电图", "ST段"]
        for kw in must_have:
            assert kw in keywords, f"心肌梗死关键词缺少 {kw}"

    def test_pneumonia_keywords_complete(self):
        """肺炎关键词应包含典型表现"""
        keywords = get_keywords_for_diagnosis("肺炎", "J18.9")
        must_have = ["咳嗽", "发热", "胸片"]
        for kw in must_have:
            assert kw in keywords, f"肺炎关键词缺少 {kw}"

    def test_z_code_prefixes_complete(self):
        """Z编码前缀列表应包含常见前缀"""
        assert "Z" in Z_CODE_PREFIXES
        assert "Z00" in Z_CODE_PREFIXES
        assert "Z01" in Z_CODE_PREFIXES

    def test_unknown_diagnosis_returns_empty_set(self):
        """未知诊断返回空集合"""
        keywords = get_keywords_for_diagnosis("完全未知的诊断XYZ123")
        # 应该返回空集合或包含空字符串的集合
        assert len(keywords) == 0 or "" in keywords or None in keywords

    def test_diabetes_keywords(self):
        """糖尿病关键词"""
        # 1型糖尿病
        kw1 = get_keywords_for_diagnosis("1型糖尿病", "E10.9")
        assert "胰岛素" in kw1

        # 2型糖尿病
        kw2 = get_keywords_for_diagnosis("2型糖尿病", "E11.9")
        assert "二甲双胍" in kw2
