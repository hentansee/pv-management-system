# -*- coding: utf-8 -*-
"""
收益测算服务测试 — test_profit_service.py

测试覆盖：
1. 全额上网模式计算
2. 自发自用+余电上网模式计算
3. PR 系统效率计算
4. 边缘条件（零值、负值、大数值）
5. HTML 格式化输出
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.profit_service import ProfitService, ProfitResult


# ====================== 1. 全额上网模式 ======================

class TestFullGridMode:
    """全额上网模式测试"""

    def test_basic_calculation(self):
        """基础计算"""
        r = ProfitService.calculate(
            kw=50.0,
            sun_hours=1200,
            invest_wan=25.0,
            maintain_rate=0.02,
            project_years=25,
            mode_index=0,
            grid_price_full=0.394,
        )
        assert r.mode == "全额上网"
        assert r.gen_kwh > 0
        assert r.total_money > 0
        assert r.maintain_cost > 0
        assert r.net_profit > 0
        assert r.payback_years > 0
        assert r.total_n_year > 0

    def test_known_values(self):
        """验证已知计算结果的正确性"""
        kw = 50.0
        sun_hours = 1200
        pr = 0.85
        gen = kw * sun_hours * pr  # 51000
        grid_price = 0.394
        invest = 25.0 * 10000  # 250000
        maintain_rate = 0.02

        r = ProfitService.calculate(
            kw=kw, sun_hours=sun_hours, invest_wan=25.0,
            maintain_rate=maintain_rate, project_years=25,
            mode_index=0, grid_price_full=grid_price,
        )

        assert r.gen_kwh == pytest.approx(gen, rel=1e-9)
        assert r.total_money == pytest.approx(gen * grid_price, rel=1e-9)
        assert r.net_profit == pytest.approx(gen * grid_price * (1 - maintain_rate), rel=1e-9)
        assert r.payback_years == pytest.approx(round(invest / (gen * grid_price * (1 - maintain_rate)), 1), rel=1e-9)

    def test_custom_pr(self):
        """自定义 PR 值"""
        r = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.394,
            pr=0.80,
        )
        expected_gen = 50.0 * 1200 * 0.80
        assert r.gen_kwh == pytest.approx(expected_gen, rel=1e-9)

    def test_with_inv_efficiency(self):
        """带逆变器效率参数"""
        r = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.394,
            pr=0.85, inv_efficiency=0.97,
        )
        # PR = (0.85 / 0.98) * 0.97 ≈ 0.8418
        expected_pr = (0.85 / 0.98) * 0.97
        assert r.pr_value == pytest.approx(expected_pr, rel=0.001)
        assert "逆变器" in r.pr_note


# ====================== 2. 自发自用模式 ======================

class TestSelfConsumptionMode:
    """自发自用+余电上网模式测试"""

    def test_basic_without_surplus_return(self):
        """不返还余电"""
        r = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=1,
            charge_price_self=0.6,
            grid_price_self=0.394,
            self_use_rate=70.0,
            grid_price_full=0.394,
            owner_grid_price=0.6,
            return_surplus=False,
        )
        assert r.mode == "自发自用+余电上网"
        assert r.self_use_gen > 0
        assert r.grid_gen > 0
        assert r.charge_money_total > 0
        assert r.grid_money > 0  # 余电归项目
        assert "余电收益归项目" in r.surplus_note

    def test_with_surplus_return_to_owner(self):
        """余电收益返还业主"""
        r = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=1,
            charge_price_self=0.6,
            grid_price_self=0.394,
            self_use_rate=70.0,
            grid_price_full=0.394,
            owner_grid_price=0.6,
            return_surplus=True,
        )
        assert r.mode == "自发自用+余电上网"
        assert "余电收益返还业主" in r.surplus_note

    def test_self_use_rate_boundaries(self):
        """自用比例边界"""
        # 100% 自用
        r100 = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=1, charge_price_self=0.6,
            grid_price_self=0.394, self_use_rate=100.0,
            grid_price_full=0.394, owner_grid_price=0.6,
        )
        assert r100.grid_gen == 0.0  # 无余电

        # 0% 自用（全部上网）
        r0 = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=1, charge_price_self=0.6,
            grid_price_self=0.394, self_use_rate=0.0,
            grid_price_full=0.394, owner_grid_price=0.6,
        )
        assert r0.self_use_gen == 0.0  # 无自用


# ====================== 3. PR 系统效率测试 ======================

class TestPREfficiency:
    """PR 系统效率测试"""

    def test_default_pr(self):
        r = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.394,
        )
        assert r.pr_value == 0.85

    def test_inv_efficiency_improves_pr(self):
        """逆变器效率 > 0.98 时 PR 应提高"""
        r = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.394,
            pr=0.85, inv_efficiency=0.99,
        )
        # PR = (0.85/0.98) * 0.99 ≈ 0.8587
        assert r.pr_value > 0.85

    def test_inv_efficiency_worsens_pr(self):
        """逆变器效率 < 0.98 时 PR 应降低"""
        r = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.394,
            pr=0.85, inv_efficiency=0.94,
        )
        # PR = (0.85/0.98) * 0.94 ≈ 0.8153
        assert r.pr_value < 0.85

    def test_pr_capped_at_095(self):
        """PR 不应超过 0.95"""
        r = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.394,
            pr=0.85, inv_efficiency=1.0,
        )
        assert r.pr_value <= 0.95

    def test_inv_efficiency_zero(self):
        """inv_efficiency=0 不使用自定义逆变器效率"""
        r = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.394,
            pr=0.85, inv_efficiency=0.0,
        )
        assert r.pr_value == 0.85  # 未改变


# ====================== 4. 边缘条件 ======================

class TestEdgeCases:
    """边缘条件测试"""

    def test_zero_kw(self):
        """装机容量为 0"""
        r = ProfitService.calculate(
            kw=0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.394,
        )
        assert r.gen_kwh == 0.0
        assert r.total_money == 0.0
        assert r.net_profit == 0.0
        assert r.payback_years == 0.0

    def test_negative_invest(self):
        """负投资应产生负回收期（或0）"""
        r = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=-1.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.394,
        )
        # 投资为负时 net_profit 为正，payback 为负值
        assert r.payback_years <= 0

    def test_very_large_kw(self):
        """大装机容量"""
        r = ProfitService.calculate(
            kw=10000.0, sun_hours=1200, invest_wan=5000.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.394,
        )
        assert r.gen_kwh > 0
        assert r.total_money > 0
        assert r.payback_years > 0

    def test_sub_one_kw(self):
        """小于 1 kW 装机"""
        r = ProfitService.calculate(
            kw=0.5, sun_hours=1200, invest_wan=0.3,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.394,
        )
        assert r.gen_kwh > 0
        assert isinstance(r.payback_years, (int, float))


# ====================== 5. ProfitResult 模型 ======================

class TestProfitResult:
    """ProfitResult 数据模型测试"""

    def test_default_values(self):
        r = ProfitResult()
        assert r.gen_kwh == 0.0
        assert r.payback_years == 0.0
        assert r.pr_value == 0.85
        assert r.mode == "全额上网"

    def test_full_grid_defaults(self):
        r = ProfitResult()
        assert r.grid_price == 0.0
        assert r.total_money == 0.0

    def test_self_consumption_defaults(self):
        r = ProfitResult()
        assert r.self_use_gen == 0.0
        assert r.self_rate == 0.0
        assert r.return_surplus is False

    def test_custom_values(self):
        r = ProfitResult(
            gen_kwh=51000.0,
            net_profit=19671.24,
            payback_years=12.7,
            total_n_year=350000.0,
            pr_value=0.85,
            mode="全额上网",
        )
        assert r.gen_kwh == 51000.0
        assert r.net_profit == 19671.24
        assert r.payback_years == 12.7


# ====================== 6. HTML 格式化 ======================

class TestFormatToHTML:
    """HTML 输出测试"""

    def test_full_grid_html(self):
        r = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.394,
        )
        html = ProfitService.format_to_html(r)
        assert "全额上网" in html
        assert "年净收益" in html
        assert "投资回收期" in html

    def test_self_consumption_html(self):
        r = ProfitService.calculate(
            kw=50.0, sun_hours=1200, invest_wan=25.0,
            maintain_rate=0.02, project_years=25,
            mode_index=1, charge_price_self=0.6,
            grid_price_self=0.394, self_use_rate=70.0,
            grid_price_full=0.394, owner_grid_price=0.6,
        )
        html = ProfitService.format_to_html(r)
        assert "自发自用" in html
        assert "发电分配" in html
        assert "业主收益" in html
