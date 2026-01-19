import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Any
from decimal import Decimal
import json

class FeatureEngine:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.features_config = config.get("features", [])
        self.params = config.get("params", {})
        self.weights = config.get("weights", {})

    def analyze_account(self, account_no: str, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Analyze a single account's transactions dataframe.
        Returns a dict with:
        - feature_tags: List[str]
        - feature_hits: List[Dict] (details)
        - total_score: float
        - hit_summary: str
        """
        if df.empty:
            return {
                "feature_tags": [],
                "feature_hits": [],
                "total_score": 0,
                "hit_summary": "No transactions found."
            }

        df['trans_time'] = pd.to_datetime(df['trans_time'])
        df = df.sort_values('trans_time')
        
        feature_hits = []
        feature_tags = []
        total_score = 0
        
        # --- A) Usage Status Features ---
        
        # 1. Recent Active (N days)
        if "active_recent" in self.features_config:
            days = self.params.get("active_recent_days", 30)
            last_tx_time = df['trans_time'].max()
            now = datetime.now() # Or use task run time? Assume now for simplicity or max batch time
            # Ideally relative to max date in dataset to avoid "old data" issue
            # Let's use max date in dataset as "reference now" if dataset is old
            ref_date = df['trans_time'].max()
            
            if (ref_date - last_tx_time).days <= days:
                score = self.weights.get("active_recent", 10)
                feature_hits.append({
                    "feature_code": "active_recent",
                    "feature_name": "近期活跃",
                    "hit_reason": f"Last transaction on {last_tx_time}, within {days} days.",
                    "severity": "INFO",
                    "score": score,
                    "evidence_tx_ids": [] # Can list last tx id
                })
                feature_tags.append("active_recent")
                total_score += score

        # 2. High Frequency Active (N days >= K txs)
        if "active_high_freq" in self.features_config:
            days = self.params.get("active_high_freq_days", 30)
            min_count = self.params.get("active_high_freq_count", 100)
            
            ref_date = df['trans_time'].max()
            start_date = ref_date - timedelta(days=days)
            recent_txs = df[df['trans_time'] >= start_date]
            
            if len(recent_txs) >= min_count:
                score = self.weights.get("active_high_freq", 20)
                feature_hits.append({
                    "feature_code": "active_high_freq",
                    "feature_name": "高频活跃",
                    "hit_reason": f"{len(recent_txs)} transactions in last {days} days (>= {min_count}).",
                    "severity": "INFO",
                    "score": score,
                    "evidence_tx_ids": recent_txs['id'].tolist()[:5] # limit evidence
                })
                feature_tags.append("active_high_freq")
                total_score += score

        # 3. Continuous Active (Last M months)
        if "active_continuous" in self.features_config:
            months = self.params.get("active_continuous_months", 3)
            # Group by Year-Month
            df['ym'] = df['trans_time'].dt.to_period('M')
            unique_months = df['ym'].nunique()
            # This is a simple check: distinct months count. 
            # A strict check would verify consecutive months ending at ref_date.
            # Let's do simple check for now: coverage
            if unique_months >= months:
                score = self.weights.get("active_continuous", 15)
                feature_hits.append({
                    "feature_code": "active_continuous",
                    "feature_name": "持续活跃",
                    "hit_reason": f"Transactions found in {unique_months} distinct months.",
                    "severity": "INFO",
                    "score": score,
                    "evidence_tx_ids": []
                })
                feature_tags.append("active_continuous")
                total_score += score

        # --- B) Risk / Abnormal Features ---

        # 4. Quick In Quick Out (Fast In/Out)
        # Logic: Large amount IN followed by OUT within short time T, retaining small balance.
        # Simplification: Find IN txs, look for OUT txs > X% of IN amount within T minutes.
        if "risk_fast_in_out" in self.features_config:
            time_window_mins = self.params.get("fast_in_out_mins", 60)
            ratio = self.params.get("fast_in_out_ratio", 0.9) # Out >= 90% of In
            
            # This requires iterating or complex join. 
            # Simple iter:
            suspicious_txs = []
            
            # Filter large amounts only?
            min_amt = self.params.get("fast_in_out_min_amount", 10000)
            
            in_txs = df[(df['loan_flag'] == 'IN') & (df['amount'] >= min_amt)].sort_values('trans_time')
            out_txs = df[(df['loan_flag'] == 'OUT') & (df['amount'] >= min_amt)].sort_values('trans_time')
            
            for _, in_row in in_txs.iterrows():
                # Find outs after in_row within window
                window_end = in_row['trans_time'] + timedelta(minutes=time_window_mins)
                matched_outs = out_txs[
                    (out_txs['trans_time'] > in_row['trans_time']) & 
                    (out_txs['trans_time'] <= window_end)
                ]
                
                # Check sum of outs? Or single out? "Fast In Fast Out" usually means matching amounts.
                # Let's check sum of outs.
                out_sum = matched_outs['amount'].sum()
                if out_sum >= in_row['amount'] * Decimal(str(ratio)):
                    suspicious_txs.append(in_row['id'])
                    suspicious_txs.extend(matched_outs['id'].tolist())
            
            if suspicious_txs:
                score = self.weights.get("risk_fast_in_out", 50)
                feature_hits.append({
                    "feature_code": "risk_fast_in_out",
                    "feature_name": "快进快出",
                    "hit_reason": f"Detected funds IN and immediately OUT within {time_window_mins} mins.",
                    "severity": "HIGH",
                    "score": score,
                    "evidence_tx_ids": list(set(suspicious_txs))[:10]
                })
                feature_tags.append("risk_fast_in_out")
                total_score += score

        # 5. Whole In Scattered Out (Integer In, Small Out)
        # Logic: 1 big IN, many small OUTs? Or Integer amount IN? 
        # "整进散出": Round amount IN, many small OUTs.
        if "risk_whole_in_scattered_out" in self.features_config:
            # Check for round number INs (e.g. 10000, 50000)
            # And multiple OUTs afterwards.
            pass # Implementation complex, skip for MVP or simplify
            
            # Simplified: Check ratio of Round Number INs
            round_in_txs = df[(df['loan_flag'] == 'IN') & (df['amount'] % 1000 == 0) & (df['amount'] > 0)]
            if len(round_in_txs) > 0 and len(df[df['loan_flag'] == 'OUT']) > len(round_in_txs) * 3:
                 score = self.weights.get("risk_whole_in_scattered_out", 30)
                 feature_hits.append({
                    "feature_code": "risk_whole_in_scattered_out",
                    "feature_name": "整进散出",
                    "hit_reason": f"High ratio of round-number INs followed by frequent OUTs.",
                    "severity": "MEDIUM",
                    "score": score,
                    "evidence_tx_ids": round_in_txs['id'].tolist()[:5]
                })
                 feature_tags.append("risk_whole_in_scattered_out")
                 total_score += score

        # 6. Night/All-day Trading
        if "risk_allday_trading" in self.features_config:
            # Check txs between 00:00 and 06:00
            night_txs = df[df['trans_time'].dt.hour.isin([0, 1, 2, 3, 4, 5])]
            if len(night_txs) >= self.params.get("night_trading_count", 3):
                score = self.weights.get("risk_allday_trading", 40)
                feature_hits.append({
                    "feature_code": "risk_allday_trading",
                    "feature_name": "全天候/夜间交易",
                    "hit_reason": f"Found {len(night_txs)} transactions during 00:00-06:00.",
                    "severity": "MEDIUM",
                    "score": score,
                    "evidence_tx_ids": night_txs['id'].tolist()[:5]
                })
                feature_tags.append("risk_allday_trading")
                total_score += score

        summary = "; ".join([h['hit_reason'] for h in feature_hits])
        
        return {
            "feature_tags": feature_tags,
            "feature_hits": feature_hits,
            "total_score": total_score,
            "hit_summary": summary
        }

def get_default_config():
    return {
        "features": [
            "active_recent", "active_high_freq", "active_continuous", 
            "risk_fast_in_out", "risk_whole_in_scattered_out", "risk_allday_trading"
        ],
        "params": {
            "active_recent_days": 30,
            "active_high_freq_days": 30,
            "active_high_freq_count": 50,
            "active_continuous_months": 3,
            "fast_in_out_mins": 60,
            "fast_in_out_ratio": 0.9,
            "fast_in_out_min_amount": 10000,
            "night_trading_count": 3
        },
        "weights": {
            "active_recent": 10,
            "active_high_freq": 20,
            "active_continuous": 15,
            "risk_fast_in_out": 50,
            "risk_whole_in_scattered_out": 30,
            "risk_allday_trading": 40
        }
    }
