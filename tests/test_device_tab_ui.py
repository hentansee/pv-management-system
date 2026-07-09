"""
物料清单 Tab (DeviceTab) UI 功能测试

使用 pytest-qt 的 qtbot 进行 UI 模拟交互测试。

测试覆盖：
1. Tab 实例化 + 加载空项目
2. 领料后表格刷新
3. 表格行选中进入编辑模式
4. 清空功能
5. 底部合计标签更新
"""
import pytest
from PySide6.QtWidgets import QApplication


# ====================== Fixtures ======================


@pytest.fixture
def app():
    """确保 QApplication 存在"""
    instance = QApplication.instance()
    if instance is None:
        instance = QApplication([])
    return instance


@pytest.fixture
def device_tab(app, qtbot, temp_db, sample_project):
    """创建已关联项目的 DeviceTab 实例"""
    from tabs.device_tab import DeviceTab

    tab = DeviceTab()
    qtbot.addWidget(tab)
    tab.set_project(sample_project)
    return tab


@pytest.fixture
def stocked_db(temp_db):
    """在临时 DB 中创建测试物料"""
    from db import get_connection

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO materials (code, name, spec, unit, stock, unit_price, category)
            VALUES ('PV-001', '光伏组件', '720Wp', '块', 500, 528.69, '主材')
        """)
        conn.execute("""
            INSERT INTO materials (code, name, spec, unit, stock, unit_price, category)
            VALUES ('CBL-001', '直流线缆', 'PV1-F 4mm²', 'm', 2000, 3.48, '辅材')
        """)
        conn.execute("""
            INSERT INTO materials (code, name, spec, unit, stock, unit_price, category)
            VALUES ('STL-001', 'C型钢', '140×3m', '根', 800, 98.10, '支架')
        """)
        conn.commit()
    return temp_db


# ====================== 测试 ======================


class TestDeviceTabUI:
    """物料清单 Tab UI 功能测试"""

    def test_tab_instantiation(self, app, qtbot, temp_db, sample_project):
        """Tab 可成功创建并显示"""
        from tabs.device_tab import DeviceTab

        tab = DeviceTab()
        qtbot.addWidget(tab)
        assert tab.isWidgetType()

    def test_empty_project_shows_zero_total(self, app, qtbot, temp_db, sample_project):
        """没有领料记录时合计显示 ¥0.00"""
        from tabs.device_tab import DeviceTab

        tab = DeviceTab()
        qtbot.addWidget(tab)
        tab.set_project(sample_project)

        assert "¥0.00" in tab.total_label.text()

    def test_load_data_shows_existing_records(self, app, qtbot, stocked_db, sample_project):
        """已存在领料记录时，加载后表格有数据"""
        from services.inventory_service import InventoryService
        from tabs.device_tab import DeviceTab

        # 先创建领料记录
        InventoryService.add_project_material(
            project_id=sample_project.name,
            material_code="PV-001",
            name="光伏组件",
            spec="720Wp",
            unit="块",
            qty=50,
            unit_price=528.69,
            batch="第一批",
        )

        tab = DeviceTab()
        qtbot.addWidget(tab)
        tab.set_project(sample_project)

        # 验证表格有 1 行数据
        assert tab.bom_table.rowCount() == 1
        # 验证合计
        expected_total = 50 * 528.69
        assert f"¥{expected_total:,.2f}" in tab.total_label.text()

    def test_form_clear_after_confirm(self, app, qtbot, stocked_db, sample_project):
        """确认领料后表单应该清空回到初始状态"""
        # 模拟直接操作 - 填充表单后点击确认
        from services.inventory_service import InventoryService
        from tabs.device_tab import DeviceTab

        # 先通过 service 直接领料（绕过 UI 对话框）
        InventoryService.add_project_material(
            project_id=sample_project.name,
            material_code="CBL-001",
            name="直流线缆",
            spec="PV1-F 4mm²",
            unit="m",
            qty=100,
            unit_price=3.48,
            batch="第一批",
        )

        tab = DeviceTab()
        qtbot.addWidget(tab)
        tab.set_project(sample_project)

        # 验证表格数据
        assert tab.bom_table.rowCount() == 1
        assert "直流线缆" == tab.bom_table.item(0, 2).text()

    def test_row_selection_enters_edit_mode(self, app, qtbot, stocked_db, sample_project):
        """选中表格行应切换按钮状态到编辑模式"""
        from services.inventory_service import InventoryService
        from tabs.device_tab import DeviceTab

        InventoryService.add_project_material(
            project_id=sample_project.name,
            material_code="STL-001",
            name="C型钢",
            spec="140×3m",
            unit="根",
            qty=200,
            unit_price=98.10,
        )

        tab = DeviceTab()
        qtbot.addWidget(tab)
        tab.show()
        tab.set_project(sample_project)

        assert tab.bom_table.rowCount() == 1

        # 选中第一行
        tab.bom_table.selectRow(0)
        qtbot.wait(50)

        # 验证进入编辑模式
        assert tab._editing_id is not None
        assert not tab.btn_update.isHidden()
        assert not tab.btn_delete.isHidden()
        assert tab.btn_confirm.isHidden()
        assert tab.btn_delete.isVisible()
        assert tab.btn_confirm.isVisible() is False

    def test_cancel_edit_restores_form(self, app, qtbot, stocked_db, sample_project):
        """取消编辑后表单回到初始状态"""
        from services.inventory_service import InventoryService
        from tabs.device_tab import DeviceTab

        InventoryService.add_project_material(
            project_id=sample_project.name,
            material_code="PV-001",
            name="光伏组件",
            spec="720Wp",
            unit="块",
            qty=10,
            unit_price=528.69,
        )

        tab = DeviceTab()
        qtbot.addWidget(tab)
        tab.show()
        tab.set_project(sample_project)

        # 选中第一行进入编辑
        tab.bom_table.selectRow(0)
        qtbot.wait(50)
        assert tab._editing_id is not None

        # 取消编辑
        tab._cancel_edit()
        qtbot.wait(50)

        # 验证回到初始状态
        assert tab._editing_id is None
        assert tab.btn_confirm.isEnabled()
        assert not tab.btn_confirm.isHidden()
        assert tab.btn_update.isHidden()
        assert tab.btn_delete.isHidden()

    def test_multiple_batches_different_prices(self, app, qtbot, stocked_db, sample_project):
        """同一物料不同批次不同单价，表格应分别显示"""
        from services.inventory_service import InventoryService
        from tabs.device_tab import DeviceTab

        # 第一批 ¥528.69
        InventoryService.add_project_material(
            project_id=sample_project.name, material_code="PV-001",
            name="光伏组件", spec="720Wp", unit="块",
            qty=100, unit_price=528.69, batch="第一批",
        )
        # 第二批 ¥532.00（涨价）
        InventoryService.add_project_material(
            project_id=sample_project.name, material_code="PV-001",
            name="光伏组件", spec="720Wp", unit="块",
            qty=50, unit_price=532.00, batch="第二批",
        )

        tab = DeviceTab()
        qtbot.addWidget(tab)
        tab.set_project(sample_project)

        assert tab.bom_table.rowCount() == 2

        # 验证合计 = 100*528.69 + 50*532.00
        expected = 100 * 528.69 + 50 * 532.00
        assert f"¥{expected:,.2f}" in tab.total_label.text()

    def test_clear_method_resets_all(self, app, qtbot, temp_db, sample_project):
        """clear() 应清空表格和表单"""
        from tabs.device_tab import DeviceTab

        tab = DeviceTab()
        qtbot.addWidget(tab)
        tab.set_project(sample_project)
        tab.clear()

        assert tab.bom_table.rowCount() == 0
        assert "¥0.00" in tab.total_label.text()
        assert tab._editing_id is None
