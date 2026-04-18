# -*- coding: utf-8 -*-
"""
生成大规模示例数据集（100条记录）用于性能测试
"""
import json
import random
from datetime import datetime, timedelta


# 常见诊断及其关键词
DIAGNOSES = [
    ("急性阑尾炎", "K35.9", ["阑尾", "右下腹", "麦氏点", "压痛", "腹膜刺激征"]),
    ("急性胃炎", "K29.1", ["胃", "上腹", "饱胀", "恶心", "呕吐"]),
    ("高血压", "I10", ["血压", "高血压", "收缩压", "舒张压"]),
    ("胆囊结石", "K80.2", ["胆囊", "结石", "胆绞痛", "黄疸"]),
    ("社区获得性肺炎", "J18.9", ["肺炎", "咳嗽", "发热", "肺部阴影"]),
    ("急性心肌梗死", "I21.9", ["心肌", "梗死", "胸痛", "心电图", "肌钙蛋白"]),
    ("脑梗死", "I63.9", ["脑梗", "偏瘫", "言语不清", "CT"]),
    ("结肠癌", "C18.9", ["结肠", "癌", "便血", "肠镜"]),
    ("急性支气管炎", "J20.9", ["支气管", "咳嗽", "咳痰", "发热"]),
    ("腔隙性脑梗死", "I63.8", ["腔隙", "脑梗", "头晕", "CT"]),
    ("胃食管反流病", "K21.0", ["反流", "烧心", "胸骨后", "胃酸"]),
    ("急性胆囊炎", "K81.0", ["胆囊", "压痛", "墨菲征", "发热"]),
    ("泌尿系结石", "N20.9", ["结石", "腰痛", "血尿", "肾绞痛"]),
    ("腰椎间盘突出", "M51.2", ["腰椎", "间盘", "突出", "腰痛", "下肢麻木"]),
    ("带状疱疹", "B02.9", ["疱疹", "皮疹", "疼痛", "带状"]),
    ("糖尿病酮症酸中毒", "E10.1", ["糖尿病", "酮症", "酸中毒", "血糖", "意识障碍"]),
    ("急性胰腺炎", "K85.9", ["胰腺", "腹痛", "淀粉酶", "脂肪酶"]),
    ("肺栓塞", "I26.9", ["肺栓塞", "胸痛", "呼吸困难", "D-二聚体"]),
    ("腹股沟疝", "K40.9", ["疝", "腹股沟", "可复性", "嵌顿"]),
    ("痔", "K64.9", ["痔", "便血", "脱出", "肛门"]),
]

Z_CODES = [
    ("其他随诊检查", "Z00.0", []),
    ("无阳性发现", "Z03.9", []),
    ("住院期间某种情况", "Z98.8", []),
]

NOTE_TEMPLATES_WITH_KEYWORDS = [
    ("患者因{症状}入院", "查体：{阳性体征}", "既往史：{既往史}"),
    ("患者诉{主诉}", "入院后给予{治疗}治疗", "目前患者{情况}"),
]

HISTORY_MARKERS = ["既往史：", "病史：", "曾于", "以往", "平素体健，否认"]


def generate_patient_record(patient_num, base_date):
    """生成单条患者记录（含首页+病程）"""
    patient_id = f"P{patient_num:04d}"
    hospital_id = f"H2024{patient_num:05d}"

    # 随机选择诊断（90%常见诊断，10% Z编码）
    if random.random() < 0.1:
        diag_name, diag_code, keywords = random.choice(Z_CODES)
        is_zcode = True
    else:
        diag_name, diag_code, keywords = random.choice(DIAGNOSES)
        is_zcode = False

    admit_date = base_date + timedelta(days=random.randint(0, 30))
    discharge_date = admit_date + timedelta(days=random.randint(5, 14))

    # 生成病程记录
    progress_notes = []
    note_date = admit_date

    # 首次病程（必有）
    if is_zcode:
        paragraphs = [
            f"患者因常规检查入院",
            f"查体无明显异常",
            ""
        ]
        paragraph_types = ["CURRENT", "CURRENT", "HISTORY"]
    else:
        kw = random.choice(keywords)
        paragraphs = [
            f"患者因{kw}入院",
            f"查体：{kw}阳性",
            f"既往史：平素体健"
        ]
        paragraph_types = ["CURRENT", "CURRENT", "HISTORY"]

    progress_notes.append({
        "patient_id": patient_id,
        "hospital_id": hospital_id,
        "record_date": note_date.strftime("%Y-%m-%d"),
        "note_type": "首次病程",
        "paragraphs": paragraphs,
        "paragraph_types": paragraph_types
    })

    # 日常病程（2-5条）
    num_daily = random.randint(2, 5)
    for i in range(num_daily):
        note_date = admit_date + timedelta(days=i + 1)
        if is_zcode:
            paragraphs = [f"患者一般情况可，继续观察"]
        else:
            kw = random.choice(keywords)
            paragraphs = [f"患者诉症状减轻，{kw}不明显"]

        progress_notes.append({
            "patient_id": patient_id,
            "hospital_id": hospital_id,
            "record_date": note_date.strftime("%Y-%m-%d"),
            "note_type": "日常病程",
            "paragraphs": paragraphs,
            "paragraph_types": ["CURRENT"]
        })

    return {
        "patient_id": patient_id,
        "hospital_id": hospital_id,
        "admit_date": admit_date.strftime("%Y-%m-%d"),
        "discharge_date": discharge_date.strftime("%Y-%m-%d"),
        "main_diagnosis": f"{diag_name} {diag_code}",
        "other_diagnoses": [],
        "progress_notes": progress_notes
    }


def generate_large_dataset(num_records=100):
    """生成大规模数据集"""
    base_date = datetime(2024, 1, 1)
    records = []

    for i in range(1, num_records + 1):
        record = generate_patient_record(i, base_date)
        records.append(record)

    return records


if __name__ == "__main__":
    records = generate_large_dataset(100)

    output_path = "large_sample_dataset.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    print(f"生成了 {len(records)} 条记录，保存到 {output_path}")

    # 统计
    zcode_count = sum(1 for r in records if r["main_diagnosis"].startswith(("Z", "无", "其他")))
    print(f"Z编码/非疾病诊断: {zcode_count}")
    print(f"普通诊断: {len(records) - zcode_count}")