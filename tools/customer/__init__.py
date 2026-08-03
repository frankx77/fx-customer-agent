# -*- coding: utf-8 -*-
"""customer 域：service（业务）+ tool（工具定义）。"""
from .service import get_customer_profile
from .tool import CUSTOMER_TOOLS

__all__ = ["get_customer_profile", "CUSTOMER_TOOLS"]
