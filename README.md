# 流水研判智能平台 v1

## 项目简介
支持批量导入银行流水、标准化清洗、研判任务管理及智能问答核查的分析平台。

## 技术栈
- **前端**: Vue3 + TypeScript + Vite + Element Plus + TailwindCSS
- **后端**: FastAPI (Python 3.12+) + Pandas + SQLAlchemy
- **数据库**: MySQL 8.0

## 目录结构
- `src/`: 前端源代码
- `api/`: 后端源代码
- `alembic/`: 数据库迁移脚本
- `uploads/`: 上传文件临时存储

## 快速开始

### 1. 后端环境配置
```bash
# 安装依赖
pip install -r requirements.txt

# 数据库迁移 (初始化表结构)
alembic upgrade head

# 初始化种子数据 (银行模板)
python seed_data.py

# 启动服务
uvicorn api.main:app --reload
```
后端服务地址: `http://localhost:8000`
API文档: `http://localhost:8000/docs`

### 2. 前端环境配置
```bash
# 安装依赖
pnpm install

# 启动开发服务器
pnpm run dev
```
前端访问地址: `http://localhost:5173`

## 模块一：批量导入与标准化
已实现功能：
1. **模板管理**: 支持中行、农行及通用模板配置。
2. **数据上传**: 支持Excel文件上传。
3. **数据校验**:
   - 必填字段检查
   - 日期/金额格式标准化
   - 借贷标志映射 (IN/OUT)
   - 重复数据检测 (基于SHA256哈希: 主账号+时间+金额+借贷+对手+摘要)
4. **入库事务**: 仅当确认后批量写入数据库。
5. **导入报告**: 显示成功、失败、重复行数及明细。

## 模块二：数据中心 (Data Center)
提供全量交易数据的集中管理与查询服务。
- **数据总览**: 查看所有导入的交易明细。
- **多维搜索**: 支持按账号、对方账号、摘要关键词、金额范围、日期范围进行筛选。
- **批次管理**: 查看历史导入记录及状态。

## 数据库设计 (Database Schema)

以下是平台核心数据表的结构定义：

### 1. 数据中心 & 导入模块 (Data Center & Import)

#### bank_templates (银行导入模板)
存储各类银行流水的Excel表头映射规则。
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | Integer | 主键 |
| name | String(100) | 模板名称 (唯一) |
| template_json | JSON | 字段映射配置 |
| created_at | DateTime | 创建时间 |

#### import_batches (导入批次)
记录每一次文件上传和处理的状态。
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | Integer | 主键 |
| batch_name | String(200) | 批次名称/原始文件名 |
| filename | String(255) | 服务器存储路径 |
| template_id | Integer | 关联的模板ID |
| status | String(50) | 状态 (PENDING/VALIDATING/COMPLETED/FAILED) |
| total_rows | Integer | 总行数 |
| success_rows | Integer | 成功行数 |
| fail_rows | Integer | 失败行数 |
| created_at | DateTime | 创建时间 |

#### transactions (核心交易明细)
清洗后的全量交易数据表，归属于数据中心模块。
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | Integer | 主键 |
| batch_id | Integer | 关联批次ID |
| account_no | String(100) | 本方账号 |
| account_name | String(100) | 本方户名 |
| trans_time | DateTime | 交易时间 |
| amount | Float | 交易金额 (绝对值) |
| loan_flag | String(10) | 借贷标志 (IN/OUT) |
| balance | Float | 余额 |
| opponent_account_no | String(100) | 对方账号 |
| opponent_name | String(100) | 对方户名 |
| summary | Text | 摘要/用途 |
| tx_hash | String(64) | 唯一性哈希 (SHA256) |
| created_at | DateTime | 创建时间 |

#### import_logs (导入日志)
记录导入过程中的错误或重复数据详情。
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | Integer | 主键 |
| batch_id | Integer | 关联批次ID |
| row_index | Integer | Excel行号 |
| status | String(50) | 状态 (ERROR/DUPLICATE) |
| message | Text | 错误/提示信息 |
| raw_data | JSON | 原始行数据 |
| created_at | DateTime | 创建时间 |

### 2. 研判分析模块 (Analysis Module)

#### task_config_versions (研判规则配置)
存储研判模型的参数配置版本。
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | Integer | 主键 |
| version_name | String(100) | 版本名称 |
| config_json | JSON | 具体规则配置 |
| created_at | DateTime | 创建时间 |

#### analysis_tasks (研判任务)
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | Integer | 主键 |
| name | String(200) | 任务名称 |
| source_batch_id | Integer | 关联的数据源批次ID |
| config_version_id | Integer | 使用的规则配置ID |
| status | Enum | 状态 (PENDING/RUNNING/COMPLETED/FAILED) |
| created_at | DateTime | 创建时间 |
| completed_at | DateTime | 完成时间 |

#### task_accounts (研判结果-账号维度)
每个任务中被识别出的重点关注账号。
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | Integer | 主键 |
| task_id | Integer | 关联任务ID |
| account_no | String(100) | 账号 |
| total_score | Float | 研判总分 |
| feature_tags | JSON | 命中的特征标签列表 |
| hit_summary | Text | 命中摘要 |
| created_at | DateTime | 创建时间 |

#### feature_hits (研判结果-特征明细)
具体的特征命中记录。
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | Integer | 主键 |
| task_account_id | Integer | 关联结果账号ID |
| feature_code | String(50) | 特征代码 |
| feature_name | String(100) | 特征名称 |
| severity | String(20) | 严重等级 (HIGH/MEDIUM/LOW) |
| hit_reason | Text | 命中原因描述 |
| evidence_tx_ids | JSON | 佐证交易ID列表 |
| created_at | DateTime | 创建时间 |

### 3. 问答与报告 (QA & Report)

#### qa_sessions (智能问答会话)
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | Integer | 主键 |
| task_id | Integer | 关联任务ID |
| account_no | String(100) | 关联账号 (可选) |
| title | String(200) | 会话标题 |
| created_at | DateTime | 创建时间 |

#### qa_messages (问答消息)
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | Integer | 主键 |
| session_id | Integer | 关联会话ID |
| role | String(20) | 角色 (user/ai/system) |
| content | Text | 消息内容 |
| meta_info | JSON | 元数据 (如引用的交易) |
| created_at | DateTime | 创建时间 |

#### reports (研判报告)
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | Integer | 主键 |
| task_id | Integer | 关联任务ID |
| title | String(200) | 报告标题 |
| content_json | JSON | 报告结构化内容 |
| file_path | String(255) | 生成的文件路径 |
| created_at | DateTime | 创建时间 |

#### audit_logs (系统审计)
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | Integer | 主键 |
| action | String(50) | 操作动作 |
| target_type | String(50) | 操作对象类型 |
| target_id | String(100) | 操作对象ID |
| user_id | String(50) | 操作用户 |
| details | JSON | 详情 |
| created_at | DateTime | 时间 |
