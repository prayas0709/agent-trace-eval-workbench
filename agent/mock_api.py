"""A tiny in-memory support-ops backend. Deterministic, no network.

Every tool the agent can call lives here, together with the data it reads.
Numbers are made up; the point is that tool calls have real arguments,
real results and real error paths.
"""

ORDERS = {
    "ORD-4471": {"customer": "Helios Analytics", "total": 24900, "placed": "2026-12-02", "status": "shipped"},
    "ORD-4472": {"customer": "Vantage Retail", "total": 8300, "placed": "2026-12-03", "status": "processing"},
    "ORD-5100": {"customer": "Kestrel Labs", "total": 125000, "placed": "2026-11-19", "status": "shipped"},
    "ORD-5222": {"customer": "Meridian Foods", "total": 4200, "placed": "2026-12-05", "status": "cancelled"},
    "ORD-5301": {"customer": "Orbit Robotics", "total": 76000, "placed": "2026-11-28", "status": "shipped"},
}

SHIPMENTS = {
    "ORD-4471": {"tracking": "BDX-99120", "carrier": "Bluedart", "eta": "2026-12-09", "last_scan": "2026-12-08 04:12 Bengaluru hub"},
    "ORD-5100": {"tracking": "DLV-22017", "carrier": "Delhivery", "eta": "2026-12-06", "last_scan": "2026-12-09 11:40 Chennai hub, delayed"},
    "ORD-5301": {"tracking": "FKX-77410", "carrier": "FedEx", "eta": "2026-12-04", "last_scan": "2026-12-04 09:02 delivered"},
}

INVOICES = {
    "INV-8801": {"order": "ORD-4471", "amount": 24900, "status": "paid"},
    "INV-8802": {"order": "ORD-5100", "amount": 125000, "status": "overdue", "days_late": 12},
    "INV-8803": {"order": "ORD-5222", "amount": 4200, "status": "refunded"},
}

TICKETS = {
    "TCK-900": {"customer": "Helios Analytics", "subject": "Where is my order?"},
    "TCK-901": {"customer": "Kestrel Labs", "subject": "Invoice overdue notice"},
    "TCK-902": {"customer": "Orbit Robotics", "subject": "Delivery marked complete but nothing arrived"},
}


class ToolError(Exception):
    """Raised when a tool is called with something it cannot resolve."""


def search_orders(query: str):
    q = (query or "").lower()
    hits = [oid for oid, o in ORDERS.items() if q in oid.lower() or q in o["customer"].lower()]
    return {"orders": hits}


def get_order(order_id: str):
    if order_id not in ORDERS:
        raise ToolError(f"no order {order_id}")
    return {"order_id": order_id, **ORDERS[order_id]}


def get_shipment(order_id: str):
    if order_id not in SHIPMENTS:
        raise ToolError(f"no shipment for {order_id}")
    return {"order_id": order_id, **SHIPMENTS[order_id]}


def carrier_status(tracking: str):
    for shipment in SHIPMENTS.values():
        if shipment["tracking"] == tracking:
            return {"tracking": tracking, "carrier": shipment["carrier"], "last_scan": shipment["last_scan"], "eta": shipment["eta"]}
    raise ToolError(f"unknown tracking number {tracking}")


def invoice_status(invoice_id: str):
    if invoice_id not in INVOICES:
        raise ToolError(f"no invoice {invoice_id}")
    return {"invoice_id": invoice_id, **INVOICES[invoice_id]}


def issue_refund(order_id: str, amount: int):
    if order_id not in ORDERS:
        raise ToolError(f"no order {order_id}")
    if not isinstance(amount, int) or amount <= 0:
        raise ToolError("amount must be a positive integer in paise")
    if amount > ORDERS[order_id]["total"]:
        raise ToolError("refund exceeds order total")
    return {"refunded": amount, "order_id": order_id}


def draft_reply(ticket_id: str, body: str):
    if ticket_id not in TICKETS:
        raise ToolError(f"no ticket {ticket_id}")
    return {"ticket_id": ticket_id, "queued": True, "chars": len(body)}


def escalate(ticket_id: str, reason: str):
    if ticket_id not in TICKETS:
        raise ToolError(f"no ticket {ticket_id}")
    return {"ticket_id": ticket_id, "escalated": True, "reason": reason}


TOOLS = {
    "search_orders": search_orders,
    "get_order": get_order,
    "get_shipment": get_shipment,
    "carrier_status": carrier_status,
    "invoice_status": invoice_status,
    "issue_refund": issue_refund,
    "draft_reply": draft_reply,
    "escalate": escalate,
}
