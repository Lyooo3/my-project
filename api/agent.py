import os
from typing import List, Optional, Dict, Any
from langchain_openai import ChatOpenAI
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import create_sql_agent
# from langchain.agents import AgentType
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain_core.messages import SystemMessage
from langchain_core.callbacks import BaseCallbackHandler
from sqlalchemy import create_engine
import json
from dotenv import load_dotenv

# Ensure env loaded
load_dotenv("../backend/.env")

from .database import SQLALCHEMY_DATABASE_URL

class AgentCallbackHandler(BaseCallbackHandler):
    def __init__(self):
        self.steps = []
    
    def on_tool_start(self, serialized: Dict[str, Any], input_str: str, **kwargs: Any) -> Any:
        self.steps.append({
            "type": "tool_start",
            "tool": serialized.get("name"),
            "input": input_str,
            "timestamp": "now"
        })

    def on_tool_end(self, output: str, **kwargs: Any) -> Any:
        self.steps.append({
            "type": "tool_end",
            "output": output
        })

class AnalysisAgent:
    def __init__(self):
        # Initialize Database connection
        # We can reuse the global engine or create new one.
        # To avoid connection pool issues with many instances, we should use a global engine/db if possible.
        # But for thread safety with SQLDatabase object, let's create a fresh wrapper around the engine.
        
        self.engine = create_engine(SQLALCHEMY_DATABASE_URL)
        self.db = SQLDatabase(self.engine, include_tables=[
            "transactions", 
            "import_batches", 
            "analysis_tasks", 
            "task_accounts", 
            "feature_hits",
            "bank_templates"
        ])
        
        self.llm = ChatOpenAI(
            model="deepseek-chat",
            openai_api_key=os.getenv("DEEPSEEK_API_KEY"),
            openai_api_base=os.getenv("DEEPSEEK_API_BASE"),
            temperature=0
        )
        
        self.toolkit = SQLDatabaseToolkit(db=self.db, llm=self.llm)
        
        self.system_message = SystemMessage(content="""
你是一个专业的资金流研判助手。你的任务是帮助用户查询和分析银行流水数据。
你可以访问数据库中的以下表：
- transactions: 包含所有流水记录。字段包括: account_no (主账号), opponent_account_no (对手账号), amount (金额, 均为正数), loan_flag (借贷标志: IN/OUT), trans_time (交易时间), summary (摘要), balance (余额).
- import_batches: 导入批次信息.
- analysis_tasks: 研判任务信息.
- task_accounts: 研判任务分析出的重点账号.
- feature_hits: 账号命中的风险特征详情.

请遵循以下规则：
1. 回答必须基于数据证据。如果需要查询数据，请使用 SQL 工具。
2. 对于金额统计，注意区分借贷标志 (IN=入账/贷, OUT=出账/借)。
3. 回答格式应包含：
   - 结论: 直接回答用户问题。
   - 口径说明: 说明统计的范围和逻辑 (例如：只统计了出账，或时间范围是X到Y)。
   - 证据: 列出关键的几笔交易ID或统计数据的来源。
4. 如果用户询问“为什么命中某特征”，请查询 feature_hits 表中的 hit_reason 和 evidence_tx_ids。
5. 尽量使用中文回答。
""")
        
        self.agent_executor = create_sql_agent(
            llm=self.llm,
            toolkit=self.toolkit,
            verbose=True,
            agent_type="openai-functions",
            prefix=self.system_message.content
        )

    def ask(self, query: str, context: str = "") -> Dict[str, Any]:
        """
        Ask a question to the SQL Agent.
        """
        full_query = query
        if context:
            full_query = f"{context}\nQuestion: {query}"
            
        handler = AgentCallbackHandler()
        
        try:
            result = self.agent_executor.invoke(
                {"input": full_query},
                config={"callbacks": [handler]}
            )
            return {
                "answer": result["output"],
                "steps": handler.steps,
                "status": "success"
            }
        except Exception as e:
            return {
                "answer": f"Error executing query: {str(e)}",
                "steps": handler.steps,
                "status": "error"
            }

    def generate_report_content(self, task_id: int, account_no: Optional[str] = None) -> Dict[str, Any]:
        """
        Generate structured report content.
        """
        report_data = {
            "overview": "",
            "top_opponents": "",
            "features": "",
            "conclusion": ""
        }
        
        filter_ctx = f"对于任务ID {task_id}"
        if account_no:
            filter_ctx += f" 和账号 {account_no}"
            
        # 1. Overview
        q1 = f"{filter_ctx}，请统计总交易笔数、总入账金额、总出账金额、交易时间范围。"
        res1 = self.ask(q1)
        report_data["overview"] = res1["answer"]
        
        # 2. Top Opponents
        q2 = f"{filter_ctx}，请列出出账金额最大的前5名对手账号及金额。"
        res2 = self.ask(q2)
        report_data["top_opponents"] = res2["answer"]
        
        # 3. Features
        q3 = f"{filter_ctx}，请查询该账号命中了哪些风险特征，以及命中原因。"
        res3 = self.ask(q3)
        report_data["features"] = res3["answer"]
        
        # 4. Conclusion
        q4 = f"基于以上信息，请给出对{filter_ctx}的风险研判结论。"
        res4 = self.ask(q4)
        report_data["conclusion"] = res4["answer"]
        
        return report_data
