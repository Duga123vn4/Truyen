# -*- coding: utf-8 -*-
"""
Hệ thống định vị đường dẫn thư mục trung tâm của Novel AI Suite.
"""
from pathlib import Path

# Thư mục tools/
TOOLS_DIR = Path(__file__).resolve().parent.parent.parent

# Thư mục gốc Workspace (d:\Novel)
WORKSPACE_DIR = TOOLS_DIR.parent

# Thư mục chứa các bộ truyện
PROJECTS_DIR = WORKSPACE_DIR / "projects"

# Thư mục Web Reader & Diff Studio
WEB_DIR = WORKSPACE_DIR / "web"

# File cấu hình AI
CONFIG_FILE = TOOLS_DIR / "ai_config.json"

# Thư mục Prompts chuyên biệt
PROMPTS_DIR = TOOLS_DIR / "prompts"
MASTER_STYLE_GUIDE_FILE = PROMPTS_DIR / "master_style_guide.md"
TRANSLATOR_PROMPT_FILE = PROMPTS_DIR / "translator_system.md"
