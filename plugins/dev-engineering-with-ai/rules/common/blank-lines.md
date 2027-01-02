# Blank lines separate the steps of a function

These rules hold in any language. The example is in Python.

```python
def refund_order(order_id: str, amount: Decimal) -> Refund | None:
    if amount <= 0:
        return None

    order = orders.find_order(order_id)
    if order is None:
        return None

    if order.is_refunded:
        return order.refund

    refund = payments.send_refund(order.payment_id, amount)
    orders.save_refund(order.id, refund)
    return refund
```

- One blank line between logical steps: guards, reading input, the main work, building the result.
- A value and the check on it are one step: no blank line between `order = …` and `if order is None`.
- A blank line after a multi-line `if`, loop or `try` block when more code follows.
- No blank line inside a step, and none at the start or the end of a block. A function of three or four
  lines needs none.
- Four or more steps is a hint to extract a function, not only to add blank lines.
- Applies to functions you write or change. Never reformat the ones you do not touch.
