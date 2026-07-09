<p align="center">
  <img src="豆包.ico" width="64" height="64" alt="logo">
</p>

<h1 align="center">☀️ 光伏智云管理系统</h1>

<p align="center">
  <b>专业的光伏电站全流程管理桌面应用</b><br>
  户用全额上网 / 工商业双模式
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT License"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.10%2B-brightgreen.svg" alt="Python 3.10+"></a>
  <a href="https://doc.qt.io/qtforpython-6/"><img src="https://img.shields.io/badge/GUI-PySide6-green.svg" alt="PySide6"></a>
</p>

---

## 📋 功能概览

| 模块 | 功能 |
|------|------|
| **项目管理** | 户用 / 工商业双模式，多场地支持 |
| **踏勘设计** | 矩形/梯形/四边形场地，自动组件排布测算 |
| **设备物料** | 设备型号库（组件/逆变器/电缆）+ 中央库存管理 |
| **付款管理** | 工程付款 / 居间人付款 / 杂项付款，多批次 |
| **成本总览** | 材料费 + 付款汇总，Excel 一键导出 |
| **资料管理** | 14 类文件分类存储，拖拽上传 |
| **导出报表** | Word / PDF / Excel / ZIP 归档 |
| **AI 能力** | YOLOv8 屋顶检测 + SAM 屋顶分割（可选） |

## 🚀 快速开始

```bash
# 1. 克隆
git clone https://github.com/澄观新能源/pv-management-system.git
cd pv-management-system

# 2. 安装依赖
pip install -r requirements.txt

# 3. 启动
python launcher.py
```

首次启动会自动创建数据库并初始化表结构。

## 🏗️ 软件架构

```
UI (tabs/) → Services (services/) → DB (db/)
                     ↗
    EventBus / CacheManager ────────
```

- **UI 层**: 10 个功能页签，懒加载，Mixin 组合模式
- **服务层**: 封装业务逻辑，深模块（小接口大实现）
- **数据层**: SQLite 直接操作，无 ORM
- **跨切层**: 事件总线 + LRU 缓存

## 📦 技术栈

| 组件 | 技术 |
|------|------|
| 语言 | Python 3.10+ |
| 框架 | PySide6 (Qt6) |
| 数据库 | SQLite (单连接 + WAL) |
| 导出 | python-docx, openpyxl, reportlab |
| AI | YOLOv8, SAM (可选) |
| 测试 | pytest + coverage |

## 🧪 运行测试

```bash
pip install pytest pytest-cov
pytest --no-cov
```

## 📖 文档

- [CONTEXT.md](CONTEXT.md) — 领域术语 & 架构决策
- [docs/adr/](docs/adr/) — 架构决策记录
- [CODING_STANDARDS.md](docs/CODING_STANDARDS.md) — 代码规范

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📄 许可证

[MIT](LICENSE) © 澄观新能源
