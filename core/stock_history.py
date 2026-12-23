from .models import StockHistory


def record_stock_change(stock, action, actor=None):
    return StockHistory.objects.create(
        stock=stock,
        pharmacy=stock.pharmacy,
        medicine=stock.medicine,
        pharmacy_name=stock.pharmacy.name,
        medicine_name=stock.medicine.name,
        medicine_strength=stock.medicine.strength,
        action=action,
        quantity_after=stock.quantity,
        price_after=stock.price,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
    )
