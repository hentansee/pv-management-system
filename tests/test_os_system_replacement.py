# -*- coding: utf-8 -*-
"""
Phase 1.2: os.system → subprocess.run / shutil 替换测试
pv_designer 已剥离为独立项目，此模块全部标记为跳过
"""

import os
import sys
import tempfile
import shutil
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    True,
    reason="pv_designer 已剥离为独立项目"
)

# 将被测模块路径加入 sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "pv_designer" / "pv_designer"))


# ============================================================
# 测试 1: 文件中不再包含 os.system 调用
# ============================================================
class TestOsSystemRemoved:
    """验证 annotation_tool.py 中 os.system 调用已被彻底移除"""

    ANNOTATION_TOOL_PATH = (
        PROJECT_ROOT / "pv_designer" / "pv_designer" / "annotation_tool.py"
    )

    def test_no_os_system_in_file(self):
        """确认 annotation_tool.py 中无 os.system() 调用"""
        content = self.ANNOTATION_TOOL_PATH.read_text(encoding="utf-8")
        # 使用简单的字符串匹配，排除 import os 中的 "os"
        lines = content.split("\n")
        os_system_lines = [
            i + 1
            for i, line in enumerate(lines)
            if "os.system" in line and not line.strip().startswith("#")
        ]
        assert len(os_system_lines) == 0, (
            f"annotation_tool.py 仍包含 os.system 调用，行号: {os_system_lines}"
        )

    def test_shutil_imported(self):
        """确认 shutil 已导入"""
        content = self.ANNOTATION_TOOL_PATH.read_text(encoding="utf-8")
        assert "import shutil" in content, "annotation_tool.py 缺少 import shutil"

    def test_shutil_copy2_present(self):
        """确认文件中使用了 shutil.copy2"""
        content = self.ANNOTATION_TOOL_PATH.read_text(encoding="utf-8")
        assert "shutil.copy2" in content, (
            "annotation_tool.py 中未找到 shutil.copy2 调用"
        )


# ============================================================
# 测试 2: 功能验证 — export_to_yolo 正确复制文件
# ============================================================
class TestExportToYoloFunctionality:
    """验证 export_to_yolo 在替换后功能正常"""

    @pytest.fixture
    def temp_dataset(self, tmp_path):
        """创建临时数据集目录结构，包含伪造图片和标注"""
        import cv2
        import numpy as np

        data_dir = tmp_path / "dataset"
        images_dir = data_dir / "images"
        labels_dir = data_dir / "labels"
        images_dir.mkdir(parents=True, exist_ok=True)
        labels_dir.mkdir(parents=True, exist_ok=True)

        # 创建 3 张测试图片
        for i in range(3):
            img = np.zeros((100, 100, 3), dtype=np.uint8)
            img[:, :] = (i * 80, 100, 200)
            img_path = images_dir / f"test_{i}.jpg"
            cv2.imwrite(str(img_path), img)

            # 创建对应的标注 JSON
            import json

            label_data = {
                "objects": [
                    {
                        "class": "chimney",
                        "bbox": [10, 10, 50, 50],
                        "yolo_format": [0, 0.3, 0.3, 0.5, 0.5],
                    }
                ]
            }
            label_path = labels_dir / f"test_{i}.json"
            with open(label_path, "w", encoding="utf-8") as f:
                json.dump(label_data, f)

        return str(data_dir)

    def test_export_creates_yolo_structure(self, temp_dataset):
        """测试导出后创建正确的 YOLO 目录结构"""
        from annotation_tool import AnnotationTool

        tool = AnnotationTool(data_dir=temp_dataset)
        tool.export_to_yolo(train_ratio=0.7)

        yolo_dir = Path(temp_dataset) / "yolo_dataset"
        assert yolo_dir.exists(), "yolo_dataset 目录未创建"
        assert (yolo_dir / "images" / "train").exists()
        assert (yolo_dir / "images" / "val").exists()
        assert (yolo_dir / "labels" / "train").exists()
        assert (yolo_dir / "labels" / "val").exists()
        assert (yolo_dir / "train.txt").exists()
        assert (yolo_dir / "val.txt").exists()

    def test_export_copies_images_correctly(self, temp_dataset):
        """测试导出后图片被正确复制到 YOLO 目录"""
        from annotation_tool import AnnotationTool

        tool = AnnotationTool(data_dir=temp_dataset)
        tool.export_to_yolo(train_ratio=0.7)

        yolo_dir = Path(temp_dataset) / "yolo_dataset"
        train_images = list((yolo_dir / "images" / "train").glob("*.jpg"))
        val_images = list((yolo_dir / "images" / "val").glob("*.jpg"))

        total = len(train_images) + len(val_images)
        assert total == 3, f"应有 3 张图片被复制，实际: {total}"

    def test_export_creates_yolo_labels(self, temp_dataset):
        """测试导出生成了 YOLO 格式标签文件"""
        from annotation_tool import AnnotationTool

        tool = AnnotationTool(data_dir=temp_dataset)
        tool.export_to_yolo(train_ratio=0.7)

        yolo_dir = Path(temp_dataset) / "yolo_dataset"
        train_labels = list((yolo_dir / "labels" / "train").glob("*.txt"))
        val_labels = list((yolo_dir / "labels" / "val").glob("*.txt"))

        total = len(train_labels) + len(val_labels)
        assert total == 3, f"应有 3 个标签文件，实际: {total}"

    def test_export_data_yaml_created(self, temp_dataset):
        """测试 data.yaml 文件被创建"""
        from annotation_tool import AnnotationTool

        tool = AnnotationTool(data_dir=temp_dataset)
        tool.export_to_yolo(train_ratio=0.7)

        yolo_dir = Path(temp_dataset) / "yolo_dataset"
        data_yaml = yolo_dir / "data.yaml"
        assert data_yaml.exists(), "data.yaml 未创建"


# ============================================================
# 测试 3: 异常处理
# ============================================================
class TestExceptionHandling:
    """验证替换后的异常处理行为"""

    @pytest.fixture
    def empty_dataset(self, tmp_path):
        """创建空的 dataset 目录（无图片）"""
        data_dir = tmp_path / "empty_dataset"
        (data_dir / "images").mkdir(parents=True, exist_ok=True)
        (data_dir / "labels").mkdir(parents=True, exist_ok=True)
        return str(data_dir)

    def test_export_with_no_images(self, empty_dataset):
        """空数据集导出不应崩溃"""
        from annotation_tool import AnnotationTool

        tool = AnnotationTool(data_dir=empty_dataset)
        # 应正常完成，不抛异常
        tool.export_to_yolo(train_ratio=0.8)

        yolo_dir = Path(empty_dataset) / "yolo_dataset"
        assert yolo_dir.exists()

    @pytest.fixture
    def dataset_missing_image(self, tmp_path):
        """创建包含不存在图片引用的数据集"""
        import cv2
        import numpy as np

        data_dir = tmp_path / "bad_dataset"
        (data_dir / "images").mkdir(parents=True, exist_ok=True)
        (data_dir / "labels").mkdir(parents=True, exist_ok=True)

        # 创建标注但图片不存在
        import json

        label_data = {
            "objects": [
                {
                    "class": "chimney",
                    "bbox": [10, 10, 50, 50],
                    "yolo_format": [0, 0.3, 0.3, 0.5, 0.5],
                }
            ]
        }
        # 先创建一个存在的图片，然后创建标注指向不存在的图片
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        img_path = data_dir / "images" / "exists.jpg"
        cv2.imwrite(str(img_path), img)

        label_path = data_dir / "labels" / "exists.json"
        with open(label_path, "w", encoding="utf-8") as f:
            json.dump(label_data, f)

        return str(data_dir)

    def test_export_with_existing_image_works(self, dataset_missing_image):
        """包含存在图片的数据集导出正常"""
        from annotation_tool import AnnotationTool

        tool = AnnotationTool(data_dir=dataset_missing_image)
        tool.export_to_yolo(train_ratio=0.8)

        yolo_dir = Path(dataset_missing_image) / "yolo_dataset"
        assert yolo_dir.exists()


# ============================================================
# 测试 4: 安全性验证
# ============================================================
class TestSecurityVerification:
    """验证替换方案的安全性"""

    ANNOTATION_TOOL_PATH = (
        PROJECT_ROOT / "pv_designer" / "pv_designer" / "annotation_tool.py"
    )

    def test_no_shell_injection_vector(self):
        """验证不存在通过字符串拼接执行任意命令的风险"""
        content = self.ANNOTATION_TOOL_PATH.read_text(encoding="utf-8")
        # 确保没有 f-string 拼接到 os.system 或 subprocess with shell=True
        assert 'os.system(' not in content, "仍存在 os.system 调用"
        # subprocess.run 如果用了 shell=True 也是不安全的
        # 这里检查：如果用了 subprocess，不应 shell=True
        if "subprocess" in content:
            import re

            # 检查 subprocess.run/call/Popen 是否用了 shell=True
            # 注意：这只是一个近似检测
            shell_true_pattern = re.compile(
                r'subprocess\.\w+\s*\([^)]*shell\s*=\s*True'
            )
            assert not shell_true_pattern.search(content), (
                "subprocess 使用了 shell=True，存在注入风险"
            )

    def test_shutil_copy_is_platform_safe(self):
        """验证 shutil.copy2 是安全的跨平台方案"""
        # shutil.copy2 是 Python 标准库，不涉及 shell 调用
        content = self.ANNOTATION_TOOL_PATH.read_text(encoding="utf-8")
        assert 'shutil.copy2' in content, (
            "应使用 shutil.copy2 代替 os.system('copy ...')"
        )
