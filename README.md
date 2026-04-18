# 病案首页诊断依据一致性核查工具

## 项目简介

病案首页诊断依据一致性核查——比对病案首页主要诊断与病程记录文本，枚举「首页写了诊断但病程7天内未见支撑依据」的可疑案例，输出 Ledger 式清单供病案科和医务科核查整改，防止医保以「诊断无依据」拒付。

**核心特点**：
- 纯规则引擎，无 LLM 幻觉风险
- 支持 CLI 和 Web 两种使用方式
- 自带 100+ ICD 诊断关键词映射
- 输出标准 Ledger 格式，便于打印和存档

## 技术栈

- Python 3.10+
- pandas + jieba（数据处理与中文分词）
- Click（CLI 界面）
- Flask（Web 服务）

## 安装

```bash
pip install -e .
```

## 使用方法

### CLI 模式

```bash
# 检查单批数据
python -m src.cli check data/sample_frontpage.csv data/sample_progress_notes.csv --format table

# 输出 CSV 格式
python -m src.cli check data/sample_frontpage.csv data/sample_progress_notes.csv --format csv -o results.csv
```

### Web 模式

```bash
python -m src.cli serve --port 5000
```

然后在浏览器打开 http://localhost:5000，上传首页文件和病程记录文件即可。

## 数据格式

### 病案首页（CSV/JSON）

| 字段 | 说明 |
|------|------|
| patient_id | 患者ID |
| hospital_id | 住院号 |
| admit_date | 入院日期 |
| discharge_date | 出院日期 |
| main_diagnosis | 主诊断（含ICD编码，如"急性阑尾炎 K35.9"） |
| other_diagnoses | 其他诊断（JSON数组格式） |

### 病程记录（CSV/JSON）

| 字段 | 说明 |
|------|------|
| patient_id | 患者ID |
| hospital_id | 住院号 |
| record_date | 记录日期 |
| note_type | 记录类型（FIRST/DAILY/SUPERVISOR） |
| paragraphs | 段落文本（JSON数组） |

## 结果解读

Ledger 输出每行包含：

- **患者ID / 住院号**：定位患者
- **入院日期**：确认时间窗口
- **主诊断**：首页填写的诊断
- **判定结果**：有依据 / 可疑无依据 / 非疾病诊断-跳过
- **命中关键词**：病程中匹配到的关键词
- **病程日期**：匹配到的病程记录日期
- **核查建议**：建议人工复核的具体方向

## 项目结构

```
front-page-consistency-checker/
├── src/                  # 源代码
│   ├── models.py         # 数据模型
│   ├── extractor.py      # 主诊断解析
│   ├── keyword_map.py    # 关键词映射
│   ├── searcher.py       # 病程检索
│   ├── engine.py         # 一致性检测引擎
│   ├── formatter.py      # Ledger格式化
│   ├── cli.py            # CLI接口
│   └── web.py            # Flask Web
├── data/                 # 示例数据
│   ├── sample_frontpage.csv
│   ├── sample_progress_notes.csv
│   ├── sample_dataset.json
│   └── keyword_map.json  # 可扩展的关键词映射
├── templates/            # Web模板
├── static/               # 静态资源
├── tests/                # 单元测试
└── README.md
```

## 详细使用手册

### 1. CLI 使用

#### 基本检查
```bash
# 检查数据（表格输出）
python -m src.cli check data/sample_frontpage.csv data/sample_progress_notes.csv

# 指定输出格式（csv/json/table）
python -m src.cli check data/sample_frontpage.csv data/sample_progress_notes.csv --format csv -o results.csv

# 设置时间窗口（默认7天）
python -m src.cli check data/sample_frontpage.csv data/sample_progress_notes.csv --time-window 14

# 检测主诊断+其他诊断
python -m src.cli check data/sample_frontpage.csv data/sample_progress_notes.csv --all-diagnoses
```

#### 启动 Web 服务
```bash
python -m src.cli serve --port 5000
```

### 2. Web 使用

1. 打开 http://localhost:5000
2. 上传首页文件（CSV 或 JSON 格式）
3. 上传病程记录文件
4. 设置时间窗口（默认7天）
5. 点击「开始核查」或「API模式」
6. 查看结果，可导出 CSV

#### 历史记录查询
- 在 Web 页面下方可按患者ID或日期范围查询历史检测记录
- 支持导出为 CSV

### 3. 数据格式说明

#### 病案首页（CSV 格式）
```csv
patient_id,hospital_id,admit_date,discharge_date,main_diagnosis,other_diagnoses
P001,H001,2024-01-01,2024-01-05,"急性阑尾炎 K35.9","[""单纯性阑尾炎"",""急性化脓性阑尾炎""]"
P002,H002,2024-01-02,2024-01-08,"急性胃炎 K29.1","[""慢性浅表性胃炎""]"
```

#### 病程记录（CSV 格式）
```csv
patient_id,hospital_id,record_date,note_type,paragraphs,paragraph_types
P001,H001,2024-01-01,FIRST,"[""患者因转移性右下腹痛2小时入院，..."",""入院后急诊行阑尾切除术...""]","[""CURRENT"",""CURRENT""]"
P002,H002,2024-01-02,DAILY,"[""今日查房，患者诉上腹部不适...""]","[""CURRENT""]"
```

注意：
- `paragraph_types` 可选，用于标记段落是"当前病史"(CURRENT)还是"既往史"(HISTORY)
- 既往史段落中的关键词不会作为诊断依据

#### JSON 格式示例
```json
// 首页
{
  "patient_id": "P001",
  "hospital_id": "H001",
  "admit_date": "2024-01-01",
  "discharge_date": "2024-01-05",
  "main_diagnosis": "急性阑尾炎 K35.9",
  "other_diagnoses": ["单纯性阑尾炎"]
}

// 病程记录
{
  "patient_id": "P001",
  "hospital_id": "H001",
  "record_date": "2024-01-01",
  "note_type": "FIRST",
  "paragraphs": ["患者因转移性右下腹痛2小时入院...", "入院后急诊行阑尾切除术..."],
  "paragraph_types": ["CURRENT", "CURRENT"]
}
```

### 4. 关键词映射扩展

工具自带 117 个 ICD 编码的关键词映射，涵盖 17 个系统分类。

#### 自定义扩展关键词映射

编辑 `data/keyword_map.json` 文件：
```json
{
  "meta": {
    "version": "1.0",
    "description": "诊断关键词映射表 - 可由用户自定义扩充",
    "last_updated": "2026-04-18"
  },
  "diagnoses": {
    "K35.0": {
      "name": "急性阑尾炎",
      "keywords": ["急性", "阑尾炎", "右下腹", "麦氏点", "腹膜刺激", "压痛", "反跳痛"],
      "system": "消化系统"
    }
    // 添加更多诊断...
  }
}
```

#### 通过代码加载外部映射
```python
from src.keyword_map import load_keyword_map, get_keywords_for_diagnosis

# 加载外部映射文件
external_map = load_keyword_map("data/keyword_map.json")
if external_map:
    print("成功加载自定义关键词映射")
```

### 5. 判定逻辑说明

1. **Z编码跳过**：主诊断为 Z 编码（如"其他随诊检查"）时，标记为"非疾病诊断-跳过"
2. **关键词检索**：首页主诊断 → 查关键词映射 → 在病程7天内检索
3. **既往史过滤**：仅当前病史(CURRENT)段落中的关键词命中算作依据
4. **判定结果**：
   - 找到 ≥1 个关键词 → 有依据
   - 未找到 → 可疑无依据

### 6. 常见问题 FAQ

**Q: 为什么有些诊断被标记为"非疾病诊断-跳过"？**
A: 当主诊断是 Z 编码（如"其他随诊检查"、"无阳性发现"等）时，无法通过关键词判断病程依据，属于正常跳过。

**Q: 如何处理只有 ICD 编码没有诊断名称的数据？**
A: 系统支持纯 ICD 编码格式（如"K35.9"），会自动通过 ICD 编码查表获取对应关键词。

**Q: 病程记录中的"既往史"段落会被算作依据吗？**
A: 不会。系统会过滤掉 HISTORY 类型的段落，避免将既往病史误作为本次住院的诊断依据。

**Q: 如何扩充关键词映射？**
A: 编辑 `data/keyword_map.json` 文件添加新的 ICD 编码和关键词即可。也可调用 `load_keyword_map()` 函数加载外部映射文件。

### 7. Docker 部署

#### 使用 Dockerfile 构建镜像
```bash
docker build -t front-page-consistency-checker .
```

#### 使用 docker-compose 运行
```bash
# 启动服务
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

#### 直接运行容器
```bash
# 运行容器（端口5000）
docker run -d -p 5000:5000 -v $(pwd)/data:/app/data front-page-consistency-checker
```

Docker 环境下数据目录通过 `./data:/app/data` 挂载，便于上传和导出文件。

## 适用场景

- 病案科首页质量控制
- 医务科医保拒付预防
- 等级评审材料准备
- 飞行检查自查

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
