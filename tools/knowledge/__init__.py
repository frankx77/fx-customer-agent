# -*- coding: utf-8 -*-
"""knowledge 域：service（业务）+ tool（工具定义）。"""
from .service import search_knowledge
from .tool import KNOWLEDGE_TOOLS

__all__ = ["search_knowledge", "KNOWLEDGE_TOOLS"]
