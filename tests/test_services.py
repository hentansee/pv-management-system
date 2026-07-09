# -*- coding: utf-8 -*-
"""
业务服务层单元测试

覆盖：
- ProfitService.calculate (全额上网 + 自发自用)
- ProfitService.format_to_html

注意：ProjectService 依赖数据库连接，需在 conftest 中设置临时数据库。
"""

import pytest
from services.profit_service import ProfitService, ProfitResult


class TestProfitServiceFullGrid:
    """全额上网模式收益测算"""

    @pytest.fixture
    def default_kwargs(self):
        return {
            "kw": 10.0,
            "sun_hours": 4.0,
            "invest_wan": 8.0,
            "maintain_rate": 0.02,
            "project_years": 25,
            "mode_index": 0,
            "grid_price_full": 0.3949,
        }

    def test_basic_calculation(self, default_kwargs):
        """基础收益计算验证"""
        result = ProfitService.calculate(**default_kwargs)

        # 年发电量 = 10 * 4 * 0.85 = 34 度
        assert result.gen_kwh == pytest.approx(34.0, rel=0.01)
        # 年发电收益 = 34 * 0.3949 = 13.43
        assert result.total_money == pytest.approx(13.4266, rel=0.01)
        # 运维成本 = 13.43 * 0.02
        assert result.maintain_cost == pytest.approx(0.2685, rel=0.01)
        # 年净收益 = 13.43 - 0.27
        assert result.net_profit == pytest.approx(13.1581, rel=0.01)
        # 投资回收期 = 80000 / 13.16
        assert result.payback_years == pytest.approx(6078.9, rel=0.01)
        # 模式
        assert result.mode == "全额上网"
        assert result.project_years == 25

    def test_inverter_efficiency(self, default_kwargs):
        """逆变器效率影响PR计算"""
        # 加逆变器效率 97%
        result = ProfitService.calculate(**default_kwargs, inv_efficiency=0.97)

        # PR ≈ (0.85/0.98) * 0.97 = 0.8418
        assert result.pr_value == pytest.approx(0.8418, rel=0.001)
        assert "逆变器" in result.pr_note

    def test_zero_invest(self, default_kwargs):
        """零投资场景"""
        kwargs = {**default_kwargs, "invest_wan": 0}
        result = ProfitService.calculate(**kwargs)
        assert result.payback_years == 0

    def test_zero_maintain_rate(self, default_kwargs):
        """零运维费率"""
        kwargs = {**default_kwargs, "maintain_rate": 0}
        result = ProfitService.calculate(**kwargs)
        assert result.maintain_cost == 0
        assert result.net_profit == result.total_money


class TestProfitServiceSelfUse:
    """自发自用+余电上网模式"""

    @pytest.fixture
    def default_kwargs(self):
        return {
            "kw": 10.0,
            "sun_hours": 4.0,
            "invest_wan": 8.0,
            "maintain_rate": 0.02,
            "project_years": 25,
            "mode_index": 1,
            "charge_price_self": 0.6,
            "grid_price_self": 0.3949,
            "self_use_rate": 70.0,
            "owner_grid_price": 0.6,
            "return_surplus": True,
        }

    def test_basic_self_use(self, default_kwargs):
        """基础自发自用计算"""
        result = ProfitService.calculate(**default_kwargs)

        # 年发电量 = 34 度
        assert result.gen_kwh == pytest.approx(34.0, rel=0.01)
        # 自发自用 70% = 23.8 度
        assert result.self_use_gen == pytest.approx(23.8, rel=0.01)
        # 余电上网 30% = 10.2 度
        assert result.grid_gen == pytest.approx(10.2, rel=0.01)
        # 年电费收入 = 34 * 0.6 = 20.4
        assert result.charge_money_total == pytest.approx(20.4, rel=0.01)
        assert result.mode == "自发自用+余电上网"

    def test_return_surplus_false(self, default_kwargs):
        """余电收益归项目"""
        kwargs = {**default_kwargs, "return_surplus": False}
        result = ProfitService.calculate(**kwargs)
        # 总收益 = 电费 + 余电上网
        expected_total = 20.4 + 10.2 * 0.3949
        assert result.total_money == pytest.approx(expected_total, rel=0.01)
        assert "归项目" in result.surplus_note

    def test_zero_self_use(self, default_kwargs):
        """100%余电上网（极端情况）"""
        kwargs = {**default_kwargs, "self_use_rate": 0, "mode_index": 0}
        result = ProfitService.calculate(**kwargs)
        assert result.mode == "全额上网"

    def test_full_self_use(self, default_kwargs):
        """100%自用"""
        kwargs = {**default_kwargs, "self_use_rate": 100}
        result = ProfitService.calculate(**kwargs)
        assert result.self_use_gen == pytest.approx(34.0, rel=0.01)
        assert result.grid_gen == pytest.approx(0, rel=0.01)


class TestProfitResultModel:
    """ProfitResult 数据类行为"""

    def test_default_values(self):
        """默认值验证"""
        r = ProfitResult()
        assert r.gen_kwh == 0.0
        assert r.mode == "全额上网"
        assert r.pr_value == 0.85
        assert r.project_years == 0

    def test_format_html_full_grid(self):
        """全额上网 HTML 包含关键信息"""
        r = ProfitResult(
            gen_kwh=34000.0,
            total_money=13426.6,
            maintain_cost=268.5,
            net_profit=13158.1,
            payback_years=6.1,
            total_n_year=328950.0,
            project_years=25,
            grid_price=0.3949,
            mode="全额上网",
        )
        html = ProfitService.format_to_html(r)
        assert "全额上网" in html
        assert "34,000" in html
        assert "13,158" in html
        assert "6.1" in html

    def test_format_html_self_use(self):
        """自发自用 HTML 包含关键信息"""
        r = ProfitResult(
            gen_kwh=34000.0,
            self_use_gen=23800.0,
            grid_gen=10200.0,
            charge_money_total=20400.0,
            grid_money=4028.0,
            total_money=20400.0,
            maintain_cost=408.0,
            net_profit=19992.0,
            payback_years=4.0,
            total_n_year=499800.0,
            project_years=25,
            grid_price=0.3949,
            charge_price=0.6,
            self_rate=70.0,
            return_surplus=True,
            surplus_note="余电收益返还业主",
            owner_save_money=2380.0,
            owner_grid_price=0.6,
            mode="自发自用+余电上网",
        )
        html = ProfitService.format_to_html(r)
        assert "自发自用" in html
        assert "余电收益返还业主" in html
        assert "23,800" in html
        assert "余电上网" in html


class TestProfitServiceEdgeCases:
    """边界条件测试"""

    def test_very_small_system(self):
        """极小系统（1kW）"""
        result = ProfitService.calculate(
            kw=1.0, sun_hours=3.0, invest_wan=0.5,
            maintain_rate=0.01, project_years=20,
            mode_index=0, grid_price_full=0.3949,
        )
        assert result.gen_kwh > 0
        assert result.net_profit > 0

    def test_very_large_system(self):
        """极大系统（1MW）"""
        result = ProfitService.calculate(
            kw=1000.0, sun_hours=5.0, invest_wan=300.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.3949,
        )
        assert result.gen_kwh == pytest.approx(4250.0, rel=0.01)

    def test_high_pr_bound(self):
        """PR 上限保护（不超过0.95）"""
        result = ProfitService.calculate(
            kw=10.0, sun_hours=4.0, invest_wan=8.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0.3949,
            inv_efficiency=0.99,
        )
        # PR = (0.85/0.98) * 0.99 = 0.8587 → 不超过 0.95
        assert result.pr_value <= 0.95

    def test_grid_price_zero(self):
        """上网电价为0"""
        result = ProfitService.calculate(
            kw=10.0, sun_hours=4.0, invest_wan=8.0,
            maintain_rate=0.02, project_years=25,
            mode_index=0, grid_price_full=0,
        )
        assert result.total_money == 0
        assert result.net_profit <= 0
        assert result.payback_years == 0
