"""
EventBus 单元测试
测试：信号发送/接收、多订阅者、断开连接、无 parent 回调残留
"""
import pytest
from PySide6.QtCore import QObject
from event_bus import EventBus


@pytest.fixture(autouse=True)
def reset_event_bus():
    """每个测试前重置 EventBus 实例状态"""
    EventBus._instance = None


class TestEventBusSingleton:
    """单例模式测试"""

    def test_instance_creates_singleton(self):
        bus1 = EventBus.instance()
        bus2 = EventBus.instance()
        assert bus1 is bus2

    def test_instance_after_reset(self):
        EventBus._instance = None
        bus = EventBus.instance()
        assert bus is not None
        assert isinstance(bus, EventBus)


class TestSignalEmitReceive:
    """信号发送与接收测试"""

    def test_save_data_requested_signal(self):
        bus = EventBus.instance()
        received = []

        def handler():
            received.append(True)

        bus.save_data_requested.connect(handler)
        bus.save_data_requested.emit()
        assert len(received) == 1
        assert received[0] is True

    def test_project_list_refresh_needed(self):
        bus = EventBus.instance()
        received = []

        def handler():
            received.append(True)

        bus.project_list_refresh_needed.connect(handler)
        bus.project_list_refresh_needed.emit()
        assert len(received) == 1

    def test_status_message_signal_with_params(self):
        bus = EventBus.instance()
        received = []

        def handler(msg, timeout):
            received.append((msg, timeout))

        bus.status_message.connect(handler)
        bus.status_message.emit("保存成功", 2000)
        assert len(received) == 1
        assert received[0] == ("保存成功", 2000)

    def test_status_clear_signal(self):
        bus = EventBus.instance()
        received = []

        def handler():
            received.append(True)

        bus.status_clear.connect(handler)
        bus.status_clear.emit()
        assert len(received) == 1

    def test_export_requested_signal_with_type(self):
        bus = EventBus.instance()
        received = []

        def handler(export_type):
            received.append(export_type)

        bus.export_requested.connect(handler)
        bus.export_requested.emit("full_report")
        assert received == ["full_report"]

    def test_sync_device_from_tankan_signal(self):
        bus = EventBus.instance()
        received = []

        def handler(silent):
            received.append(silent)

        bus.sync_device_from_tankan.connect(handler)
        bus.sync_device_from_tankan.emit(True)
        assert received == [True]

    def test_update_tankan_mode_needed_signal(self):
        bus = EventBus.instance()
        received = []

        def handler():
            received.append(True)

        bus.update_tankan_mode_needed.connect(handler)
        bus.update_tankan_mode_needed.emit()
        assert len(received) == 1

    def test_export_statistics_report_requested(self):
        bus = EventBus.instance()
        received = []

        def handler():
            received.append(True)

        bus.export_statistics_report_requested.connect(handler)
        bus.export_statistics_report_requested.emit()
        assert len(received) == 1

    def test_cache_clear_requested(self):
        bus = EventBus.instance()
        received = []

        def handler():
            received.append(True)

        bus.cache_clear_requested.connect(handler)
        bus.cache_clear_requested.emit()
        assert len(received) == 1


class TestMultiSubscriber:
    """多订阅者测试"""

    def test_multiple_subscribers_all_receive(self):
        bus = EventBus.instance()
        received_a = []
        received_b = []

        def handler_a():
            received_a.append("A")

        def handler_b():
            received_b.append("B")

        bus.save_data_requested.connect(handler_a)
        bus.save_data_requested.connect(handler_b)
        bus.save_data_requested.emit()

        assert received_a == ["A"]
        assert received_b == ["B"]

    def test_multiple_subscribers_with_params(self):
        bus = EventBus.instance()
        results = []

        def handler_1(msg, timeout):
            results.append(("1", msg, timeout))

        def handler_2(msg, timeout):
            results.append(("2", msg, timeout))

        bus.status_message.connect(handler_1)
        bus.status_message.connect(handler_2)
        bus.status_message.emit("测试消息", 1000)

        assert len(results) == 2
        assert ("1", "测试消息", 1000) in results
        assert ("2", "测试消息", 1000) in results


class TestDisconnect:
    """断开连接测试"""

    def test_disconnect_stops_receiving(self):
        bus = EventBus.instance()
        received = []

        def handler():
            received.append(True)

        bus.save_data_requested.connect(handler)
        bus.save_data_requested.emit()
        assert len(received) == 1

        bus.save_data_requested.disconnect(handler)
        bus.save_data_requested.emit()
        assert len(received) == 1  # 不应再增加

    def test_disconnect_one_subscriber_other_still_receives(self):
        bus = EventBus.instance()
        results_a = []
        results_b = []

        def handler_a():
            results_a.append("A")

        def handler_b():
            results_b.append("B")

        bus.project_list_refresh_needed.connect(handler_a)
        bus.project_list_refresh_needed.connect(handler_b)
        bus.project_list_refresh_needed.emit()
        assert results_a == ["A"]
        assert results_b == ["B"]

        bus.project_list_refresh_needed.disconnect(handler_a)
        bus.project_list_refresh_needed.emit()
        assert results_a == ["A"]  # 保持不变
        assert results_b == ["B", "B"]


class TestSharedData:
    """共享数据信号测试（项目数据通过 projects_updated 传递）"""

    def test_projects_updated_signal(self):
        """projects_updated 信号应正确传递项目列表"""
        bus = EventBus.instance()
        received = []

        def handler(projects):
            received.append(projects)

        bus.projects_updated.connect(handler)
        fake = ["proj_a", "proj_b"]
        bus.projects_updated.emit(fake)
        assert len(received) == 1
        assert received[0] == fake

    def test_projects_updated_multiple_emits(self):
        """多次 emit 应独立传递"""
        bus = EventBus.instance()
        received = []

        def handler(projects):
            received.append(projects)

        bus.projects_updated.connect(handler)
        bus.projects_updated.emit(["a"])
        bus.projects_updated.emit(["b", "c"])
        assert len(received) == 2
        assert received[0] == ["a"]
        assert received[1] == ["b", "c"]


class TestNoParentCallbackResidual:
    """确保 tabs 目录无 parent() 回调残留"""

    def test_no_parent_dot_xxx_in_tabs(self):
        """确保 tabs/ 下所有 .py 文件不再包含 self.parent().xxx() 的回调模式"""
        import os
        import re

        tabs_dir = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "tabs"
        )
        if not os.path.isdir(tabs_dir):
            pytest.skip("tabs 目录不存在")

        pattern = re.compile(r"self\.parent\(\)\.\w+")
        violations = []

        for fname in os.listdir(tabs_dir):
            if not fname.endswith(".py") or fname.startswith("__"):
                continue
            fpath = os.path.join(tabs_dir, fname)
            with open(fpath, "r", encoding="utf-8") as f:
                for lineno, line in enumerate(f, 1):
                    if pattern.search(line):
                        violations.append(f"{fname}:{lineno}: {line.strip()}")

        assert not violations, (
            f"发现 {len(violations)} 处 self.parent().xxx() 残留:\n"
            + "\n".join(violations)
        )

    def test_no_hasattr_parent_in_tabs(self):
        """确保 tabs/ 下不再使用 hasattr(self.parent(), ...) 的回调检查模式"""
        import os
        import re

        tabs_dir = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "tabs"
        )
        if not os.path.isdir(tabs_dir):
            pytest.skip("tabs 目录不存在")

        pattern = re.compile(r"hasattr\(self\.parent\(\),")
        violations = []

        for fname in os.listdir(tabs_dir):
            if not fname.endswith(".py") or fname.startswith("__"):
                continue
            fpath = os.path.join(tabs_dir, fname)
            with open(fpath, "r", encoding="utf-8") as f:
                for lineno, line in enumerate(f, 1):
                    if pattern.search(line):
                        violations.append(f"{fname}:{lineno}: {line.strip()}")

        assert not violations, (
            f"发现 {len(violations)} 处 hasattr(self.parent(), ...) 残留:\n"
            + "\n".join(violations)
        )