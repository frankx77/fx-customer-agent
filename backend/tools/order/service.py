# -*- coding: utf-8 -*-
"""订单业务层：查询订单 / 申请退款。

数据当前为内存模拟（orders dict），后续阶段 4 迁移到 order MCP Server 时，
可替换为真实 ERP/数据库，对外返回结构不变。
"""
from ..schema import ok, fail

orders = {
    "10001": {
        "status": "已发货",
        "product": "MacBook Pro",
        "can_refund": True,
    },
    "10002": {
        "status": "运输中",
        "product": "iPhone 17",
        "can_refund": False,
    },
}


def query_order(order_id: str) -> dict:
    """查询订单状态，返回标准化结构 {"success": true, "order": {...}}。"""
    order = orders.get(order_id)
    if not order:
        return fail(error="未找到该订单，请确认订单号是否正确。")
    return ok(order=order)


def refund_order(order_id: str) -> dict:
    """申请订单退款，返回标准化结构 {"success": true, "message": "..."}。"""
    order = orders.get(order_id)
    if not order:
        return fail(error="未找到该订单，无法退款。")
    if not order.get("can_refund"):
        return fail(
            error=f"该订单（{order_id}）当前状态为「{order['status']}」，暂不支持退款。"
        )
    return ok(
        message=f"订单 {order_id} 退款成功！商品：{order['product']}，退款金额将原路返回。"
    )
