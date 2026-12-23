"""Small transaction helpers for reservation stock accounting."""
from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from .models import Reservation, Stock, StockHistory
from .stock_history import record_stock_change

OPEN_STATUSES = (Reservation.Status.PENDING, Reservation.Status.CONFIRMED)


def expire_due_reservations(now=None):
    """Mark expired open reservations and release their reserved quantities once."""
    now = now or timezone.now()
    ids = list(Reservation.objects.filter(status__in=OPEN_STATUSES, expires_at__lte=now).values_list("id", flat=True))
    expired_count = 0
    for reservation_id in ids:
        with transaction.atomic():
            reservation = Reservation.objects.select_for_update().filter(pk=reservation_id, status__in=OPEN_STATUSES, expires_at__lte=now).first()
            if reservation is None:
                continue
            changed = Reservation.objects.filter(pk=reservation.pk, status__in=OPEN_STATUSES).update(status=Reservation.Status.EXPIRED, updated_at=now)
            if changed:
                Stock.objects.filter(pk=reservation.stock_id).update(quantity=F("quantity") + reservation.quantity, updated_at=now)
                released_stock = Stock.objects.select_related("pharmacy", "medicine").get(pk=reservation.stock_id)
                record_stock_change(released_stock, StockHistory.Action.RELEASED)
                expired_count += 1
    return expired_count


def reservation_expiry_time(now=None):
    now = now or timezone.now()
    minutes = int(getattr(settings, "RESERVATION_LIFETIME_MINUTES", 120))
    from datetime import timedelta
    return now + timedelta(minutes=minutes)
