# -*- coding: utf-8 -*-
"""
收益测算服务 — ProfitService

从 profit_tab.py 提取的业务逻辑层，纯计算不依赖 QWidget。
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ProfitResult:
    """收益测算结果"""
    # 通用字段
    gen_kwh: float = 0.0          # 年发电量（度）
    maintain_cost: float = 0.0    # 年运维成本（元）
    net_profit: float = 0.0       # 年净收益（元）
    payback_years: float = 0.0    # 投资回收期（年）
    total_n_year: float = 0.0     # 总收益（元）
    project_years: int = 0

    # 全额上网独有
    grid_price: float = 0.0       # 上网电价
    total_money: float = 0.0      # 年发电收益

    # 自发自用独有
    self_use_gen: float = 0.0
    grid_gen: float = 0.0
    charge_money_total: float = 0.0
    grid_money: float = 0.0
    owner_save_money: float = 0.0
    return_surplus: bool = False
    surplus_note: str = ""
    self_rate: float = 0.0
    charge_price: float = 0.0
    owner_grid_price: float = 0.0

    # 模式标识
    mode: str = "全额上网"  # "全额上网" | "自发自用+余电上网"

    # 系统效率明细
    pr_value: float = 0.85          # 实际使用的综合PR
    inv_efficiency: float = 0.0     # 逆变器效率
    pr_note: str = ""               # PR说明


class ProfitService:
    """收益测算业务逻辑"""

    @staticmethod
    def calculate(
        kw: float,
        sun_hours: float,
        invest_wan: float,
        maintain_rate: float,
        project_years: int,
        mode_index: int,
        # 全额上网参数
        grid_price_full: float = 0.0,
        # 自发自用参数
        charge_price_self: float = 0.0,
        grid_price_self: float = 0.0,
        self_use_rate: float = 0.0,
        owner_grid_price: float = 0.0,
        return_surplus: bool = True,
        # 系统效率参数（可选）
        pr: float = 0.85,
        inv_efficiency: float = 0.0,
    ) -> ProfitResult:
        """
        计算光伏收益。

        Args:
            kw: 装机容量 (kW)
            sun_hours: 年均日照小时数
            invest_wan: 总投资（万元）
            maintain_rate: 运维费率 (0~1)
            project_years: 项目年限
            mode_index: 0=全额上网, 1=自发自用
            pr: 系统综合效率(Performance Ratio)，默认0.85
            inv_efficiency: 逆变器效率（0~1），如提供则参与PR计算
        """
        # 如果有逆变器效率数据，用它替换固定PR中的逆变器损耗部分
        actual_pr = pr
        pr_note = f"系统综合效率 PR={pr:.2f}"
        if inv_efficiency > 0:
            # 默认PR 0.85的构成：逆变器0.98 × 其他0.87
            # 用实际逆变器效率替换默认的0.98
            base_other = pr / 0.98  # 反推出非逆变器部分的效率
            actual_pr = round(base_other * inv_efficiency, 4)
            pr_note = (f"系统综合效率 PR={actual_pr:.3f} "
                       f"(逆变器{inv_efficiency*100:.1f}% × 线路温度等{base_other:.3f})")
            actual_pr = min(actual_pr, 0.95)  # 上限保护

        gen = kw * sun_hours * actual_pr  # 年发电量
        invest = invest_wan * 10000

        result = ProfitResult(
            gen_kwh=gen,
            project_years=project_years,
            pr_value=actual_pr,
            inv_efficiency=inv_efficiency,
            pr_note=pr_note,
        )

        if mode_index == 0:
            # ── 全额上网 ──
            total_money = gen * grid_price_full
            maintain_cost = total_money * maintain_rate
            net_profit = total_money - maintain_cost
            payback = round(invest / net_profit, 1) if net_profit > 0 else 0

            total_n_year = 0
            for year in range(project_years):
                year_gen = gen * (0.995 ** year)
                total_n_year += year_gen * grid_price_full * (1 - maintain_rate)

            result.grid_price = grid_price_full
            result.total_money = total_money
            result.maintain_cost = maintain_cost
            result.net_profit = net_profit
            result.payback_years = payback
            result.total_n_year = total_n_year
            result.mode = "全额上网"

        else:
            # ── 自发自用+余电上网 ──
            self_rate_val = self_use_rate / 100.0
            self_use_gen = gen * self_rate_val
            grid_gen = gen * (1 - self_rate_val)

            charge_money_total = gen * charge_price_self
            grid_money = grid_gen * grid_price_self

            if return_surplus:
                total_money = charge_money_total
                owner_save = (self_use_gen * owner_grid_price) - (gen * charge_price_self) + grid_money
                surplus_note = "余电收益返还业主"
            else:
                total_money = charge_money_total + grid_money
                owner_save = (self_use_gen * owner_grid_price) - (gen * charge_price_self)
                surplus_note = "余电收益归项目"

            maintain_cost = total_money * maintain_rate
            net_profit = total_money - maintain_cost
            payback = round(invest / net_profit, 1) if net_profit > 0 else 0

            total_n_year = 0
            for year in range(project_years):
                year_gen = gen * (0.995 ** year)
                year_charge_total = year_gen * charge_price_self
                year_grid = year_gen * (1 - self_rate_val) * grid_price_self
                if return_surplus:
                    total_n_year += year_charge_total * (1 - maintain_rate)
                else:
                    total_n_year += (year_charge_total + year_grid) * (1 - maintain_rate)

            result.self_use_gen = self_use_gen
            result.grid_gen = grid_gen
            result.charge_money_total = charge_money_total
            result.grid_money = grid_money
            result.owner_save_money = owner_save
            result.return_surplus = return_surplus
            result.surplus_note = surplus_note
            result.self_rate = self_use_rate
            result.charge_price = charge_price_self
            result.owner_grid_price = owner_grid_price
            result.grid_price = grid_price_self
            result.total_money = total_money
            result.maintain_cost = maintain_cost
            result.net_profit = net_profit
            result.payback_years = payback
            result.total_n_year = total_n_year
            result.mode = "自发自用+余电上网"

        return result

    @staticmethod
    def format_to_html(result: ProfitResult) -> str:
        """将 ProfitResult 渲染为 HTML 展示文本"""
        if result.mode == "全额上网":
            return f"""<div style='line-height: 1.8;'>
<h3 style='color: #1a237e; margin-bottom: 10px;'>📊 全额上网收益分析（{result.project_years}年）</h3>
<table style='width: 100%; border-collapse: collapse; table-layout: fixed; word-wrap: break-word;'>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd;'><b>🔹 年发电量</b></td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'><span style='font-size: 18px; color: #1976d2; font-weight: bold;'>{result.gen_kwh:,.0f}</span> 度/年</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd;'><b>🔹 上网电价</b></td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'>{result.grid_price:.3f} 元/度</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd;'><b>🔹 系统效率</b></td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'><span style='color: #555;'>{result.pr_note}</span></td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd;'><b>🔹 年发电收益</b></td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'><span style='font-size: 18px; color: #388e3c; font-weight: bold;'>{result.total_money:,.0f}</span> 元/年</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd;'><b>🔹 年运维成本</b></td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'>-{result.maintain_cost:,.0f} 元/年</td></tr>
<tr style='background: #e8f5e9;'><td style='padding: 10px;'><b>✅ 年净收益</b></td><td style='padding: 10px; text-align: right;'><span style='font-size: 20px; color: #2e7d32; font-weight: bold;'>{result.net_profit:,.0f}</span> 元/年</td></tr>
<tr style='background: #fff3e0;'><td style='padding: 10px;'><b>⏱️ 投资回收期</b></td><td style='padding: 10px; text-align: right;'><span style='font-size: 20px; color: #e65100; font-weight: bold;'>{result.payback_years}</span> 年</td></tr>
<tr style='background: #e3f2fd;'><td style='padding: 10px;'><b>💰 {result.project_years}年总收益(估算)</b></td><td style='padding: 10px; text-align: right;'><span style='font-size: 18px; color: #1565c0; font-weight: bold;'>{result.total_n_year:,.0f}</span> 元</td></tr>
</table>
<p style='margin-top: 10px; color: #666; font-size: 12px;'>* 年发电量 = 装机容量 × 日照小时数 × 系统效率(PR)<br>* {result.project_years}年总收益已考虑光伏组件每年0.5%的衰减率</p>
</div>"""

        # 自发自用+余电上网
        return f"""<div style='line-height: 1.8;'>
<h3 style='color: #1a237e; margin-bottom: 10px;'>📊 自发自用余电上网收益分析（{result.project_years}年）</h3>
<table style='width: 100%; border-collapse: collapse; table-layout: fixed; word-wrap: break-word;'>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd;' colspan='2'><b>⚡ 发电分配</b></td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd; padding-left: 20px;'>年发电量</td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'><span style='font-size: 16px; color: #1976d2; font-weight: bold;'>{result.gen_kwh:,.0f}</span> 度/年</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd; padding-left: 20px;'>自发自用 ({result.self_rate:.0f}%)</td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'>{result.self_use_gen:,.0f} 度/年</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd; padding-left: 20px;'>余电上网 ({100 - result.self_rate:.0f}%)</td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'>{result.grid_gen:,.0f} 度/年</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd;' colspan='2'><b>💵 项目收益明细（项目单位）— {result.surplus_note}</b></td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd; padding-left: 20px;'>向业主收取电费 ({result.charge_price:.2f}元/度 x {result.gen_kwh:,.0f}度)</td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'><span style='color: #388e3c; font-weight: bold;'>+{result.charge_money_total:,.0f}</span> 元/年</td></tr>""" + (
    f"""<tr><td style='padding: 8px; border-bottom: 1px solid #ddd; padding-left: 20px;'>余电上网收益 ({result.grid_price:.3f}元/度)</td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'><span style='color: #999;'>返还业主 {result.grid_money:,.0f}</span> 元/年</td></tr>"""
    if result.return_surplus else
    f"""<tr><td style='padding: 8px; border-bottom: 1px solid #ddd; padding-left: 20px;'>余电上网收益 ({result.grid_price:.3f}元/度)</td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'><span style='color: #388e3c; font-weight: bold;'>+{result.grid_money:,.0f}</span> 元/年</td></tr>"""
) + f"""
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd; padding-left: 20px;'>年发电总收益</td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'><span style='font-size: 16px; color: #1976d2; font-weight: bold;'>{result.total_money:,.0f}</span> 元/年</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd; padding-left: 20px;'>年运维成本</td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'><span style='color: #d32f2f;'>-{result.maintain_cost:,.0f}</span> 元/年</td></tr>
<tr style='background: #e8f5e9;'><td style='padding: 10px;'><b>✅ 项目年净收益</b></td><td style='padding: 10px; text-align: right;'><span style='font-size: 20px; color: #2e7d32; font-weight: bold;'>{result.net_profit:,.0f}</span> 元/年</td></tr>
<tr style='background: #fff3e0;'><td style='padding: 10px;'><b>⏱️ 投资回收期</b></td><td style='padding: 10px; text-align: right;'><span style='font-size: 20px; color: #e65100; font-weight: bold;'>{result.payback_years}</span> 年</td></tr>
<tr style='background: #e3f2fd;'><td style='padding: 10px;'><b>💰 {result.project_years}年总收益(估算)</b></td><td style='padding: 10px; text-align: right;'><span style='font-size: 18px; color: #1565c0; font-weight: bold;'>{result.total_n_year:,.0f}</span> 元</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd;' colspan='2'><b>👤 业主收益（参考）</b></td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #ddd; padding-left: 20px;'>业主年节省电费</td><td style='padding: 8px; border-bottom: 1px solid #ddd; text-align: right;'><span style='color: #7c3aed; font-weight: bold;'>{result.owner_save_money:,.0f}</span> 元/年</td></tr>
</table>
<p style='margin-top: 10px; color: #666; font-size: 12px;'>* {result.project_years}年总收益已考虑光伏组件每年0.5%的衰减率<br>* {result.surplus_note}</p>
</div>"""
