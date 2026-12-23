from django.conf import settings
import math
import csv
import io
from decimal import Decimal, InvalidOperation
from difflib import get_close_matches
import secrets
import string
import time
from django.db import IntegrityError, OperationalError, transaction
from django.db.models.deletion import ProtectedError
from django.db.models import F, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.views import APIView
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from .models import Medicine, OpeningHours, Pharmacy, Reservation, Stock, StockHistory
from .reservation_services import OPEN_STATUSES, expire_due_reservations, reservation_expiry_time
from .serializers import MedicineSerializer, PharmacyReservationSerializer, PharmacySerializer, PublicReservationSerializer, ReservationActionSerializer, ReservationCreateSerializer, StockHistorySerializer, StockImportResultSerializer, StockImportUploadSerializer, StockSerializer
from .stock_history import record_stock_change


class FriendlyModelViewSet(viewsets.ModelViewSet):
    """Convert database uniqueness errors into useful HTTP 400 responses."""
    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError as error:
            raise serializers.ValidationError({"non_field_errors": ["This record conflicts with an existing record."]}) from error

    def perform_update(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError as error:
            raise serializers.ValidationError({"non_field_errors": ["This update conflicts with an existing record."]}) from error

    def perform_destroy(self, instance):
        try:
            with transaction.atomic():
                instance.delete()
        except ProtectedError as error:
            raise serializers.ValidationError({
                "detail": "This record has reservation history and cannot be deleted. Keep the record and set its stock quantity to zero."
            }) from error


class IsAdminOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS or bool(request.user and request.user.is_staff)


class PharmacyViewSet(FriendlyModelViewSet):
    queryset = Pharmacy.objects.all().order_by("id")
    serializer_class = PharmacySerializer
    permission_classes = [IsAdminOrReadOnly]


class MedicineViewSet(FriendlyModelViewSet):
    queryset = Medicine.objects.all().order_by("id")
    serializer_class = MedicineSerializer
    permission_classes = [IsAdminOrReadOnly]


class StockViewSet(FriendlyModelViewSet):
    queryset = Stock.objects.select_related("pharmacy", "medicine").prefetch_related("pharmacy__opening_hours").all().order_by("id")
    serializer_class = StockSerializer

    def get_queryset(self):
        rows = super().get_queryset()
        user = self.request.user
        if self.action == "list" and user.is_authenticated and not user.is_staff and hasattr(user, "pharmacy"):
            return rows.filter(pharmacy=user.pharmacy)
        return rows

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.AllowAny()]
        return [StockOwnerOrAdmin()]

    def perform_create(self, serializer):
        if self.request.user.is_staff:
            pharmacy_id = self.request.data.get("pharmacy")
            if not pharmacy_id:
                raise serializers.ValidationError({"pharmacy": ["An admin must provide a pharmacy ID."]})
            try:
                pharmacy = Pharmacy.objects.get(pk=pharmacy_id)
            except (Pharmacy.DoesNotExist, ValueError, TypeError) as error:
                raise serializers.ValidationError({"pharmacy": ["Choose an existing pharmacy."]}) from error
        else:
            pharmacy = self.request.user.pharmacy
        try:
            with transaction.atomic():
                stock = serializer.save(pharmacy=pharmacy, last_confirmed_at=timezone.now())
                record_stock_change(stock, StockHistory.Action.CREATED, self.request.user)
        except IntegrityError as error:
            raise serializers.ValidationError({"non_field_errors": ["This pharmacy already has a stock record for that medicine."]}) from error

    def perform_update(self, serializer):
        try:
            with transaction.atomic():
                stock = serializer.save(last_confirmed_at=timezone.now())
                record_stock_change(stock, StockHistory.Action.UPDATED, self.request.user)
        except IntegrityError as error:
            raise serializers.ValidationError({"non_field_errors": ["This update conflicts with an existing stock record."]}) from error

    def perform_destroy(self, instance):
        try:
            with transaction.atomic():
                record_stock_change(instance, StockHistory.Action.DELETED, self.request.user)
                instance.delete()
        except ProtectedError as error:
            raise serializers.ValidationError({"detail": "Stock with reservation history cannot be deleted. Set its quantity to zero instead."}) from error


class StockOwnerOrAdmin(permissions.BasePermission):
    message = "You can only manage stock belonging to your pharmacy."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.is_staff or hasattr(request.user, "pharmacy")

    def has_object_permission(self, request, view, obj):
        return request.user.is_staff or obj.pharmacy_id == request.user.pharmacy.id


@extend_schema(responses={200: PharmacySerializer, 401: OpenApiResponse(description="A valid pharmacy token is required."), 404: OpenApiResponse(description="Account is not linked to a pharmacy.")})
@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def my_pharmacy(request):
    if not hasattr(request.user, "pharmacy"):
        return Response({"detail": "This account is not linked to a pharmacy."}, status=status.HTTP_404_NOT_FOUND)
    return Response(PharmacySerializer(request.user.pharmacy).data)


@extend_schema(
    parameters=[
        OpenApiParameter("medicine", str, OpenApiParameter.QUERY, required=True, description="Part of the medicine name."),
        OpenApiParameter("city", str, OpenApiParameter.QUERY, required=False, description="Optional city filter."),
        OpenApiParameter("min_price", float, OpenApiParameter.QUERY, required=False, description="Minimum price in ETB."),
        OpenApiParameter("max_price", float, OpenApiParameter.QUERY, required=False, description="Maximum price in ETB."),
        OpenApiParameter("open_now", bool, OpenApiParameter.QUERY, required=False, description="Only pharmacies open at the current local time."),
        OpenApiParameter("sort", str, OpenApiParameter.QUERY, required=False, enum=["price", "-price", "distance"]),
        OpenApiParameter("latitude", float, OpenApiParameter.QUERY, required=False),
        OpenApiParameter("longitude", float, OpenApiParameter.QUERY, required=False),
    ],
    responses={200: StockSerializer(many=True), 400: OpenApiResponse(description="Medicine or valid location parameters are required.")},
)
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def search_medicines(request):
    expire_due_reservations()
    medicine = request.query_params.get("medicine", "").strip()
    city = request.query_params.get("city", "").strip()
    if not medicine:
        return Response({"medicine": ["This query parameter is required."]}, status=status.HTTP_400_BAD_REQUEST)
    medicine_rows = list(Medicine.objects.filter(name__icontains=medicine).order_by("name", "strength"))
    if not medicine_rows:
        names = list(Medicine.objects.order_by().values_list("name", flat=True).distinct())
        close_names = get_close_matches(medicine, names, n=3, cutoff=0.55)
        medicine_rows = list(Medicine.objects.filter(name__in=close_names).order_by("name", "strength"))
    matches = Stock.objects.filter(quantity__gt=0, medicine__in=medicine_rows)
    if city:
        matches = matches.filter(pharmacy__city__icontains=city)
    try:
        minimum = Decimal(request.query_params["min_price"]) if request.query_params.get("min_price") else None
        maximum = Decimal(request.query_params["max_price"]) if request.query_params.get("max_price") else None
        if (minimum is not None and (not minimum.is_finite() or minimum < 0)) or (maximum is not None and (not maximum.is_finite() or maximum < 0)) or (minimum is not None and maximum is not None and minimum > maximum):
            raise InvalidOperation
    except (InvalidOperation, TypeError, ValueError):
        return Response({"price": ["Use non-negative prices and keep the minimum at or below the maximum."]}, status=status.HTTP_400_BAD_REQUEST)
    if minimum is not None:
        matches = matches.filter(price__gte=minimum)
    if maximum is not None:
        matches = matches.filter(price__lte=maximum)
    open_now = request.query_params.get("open_now", "").lower() in ("1", "true", "yes")
    local = timezone.localtime()
    if open_now:
        open_pharmacies = OpeningHours.objects.filter(weekday=local.weekday(), is_closed=False, opens_at__lte=local.time().replace(tzinfo=None), closes_at__gt=local.time().replace(tzinfo=None)).values("pharmacy_id")
        matches = matches.filter(pharmacy_id__in=open_pharmacies)
    direction = request.query_params.get("sort", "price")
    matches = matches.select_related("pharmacy", "medicine").prefetch_related("pharmacy__opening_hours")
    if direction in ("distance", "near"):
        try:
            latitude = float(request.query_params["latitude"])
            longitude = float(request.query_params["longitude"])
            if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            return Response({"location": ["Valid latitude and longitude are required for distance sorting."]}, status=status.HTTP_400_BAD_REQUEST)

        def distance_km(row):
            if row.pharmacy.latitude is None or row.pharmacy.longitude is None:
                return float("inf")
            lat1, lon1, lat2, lon2 = map(math.radians, (latitude, longitude, row.pharmacy.latitude, row.pharmacy.longitude))
            lat_delta, lon_delta = lat2 - lat1, lon2 - lon1
            value = math.sin(lat_delta / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(lon_delta / 2) ** 2
            return 6371 * 2 * math.asin(math.sqrt(value))

        rows = list(matches.order_by("price", "id"))
        rows.sort(key=lambda row: (distance_km(row), row.id))
        results = StockSerializer(rows, many=True).data
        for row, result in zip(rows, results):
            distance = distance_km(row)
            result["distance_km"] = round(distance, 1) if math.isfinite(distance) else None
        return Response(results)
    ordering = "-price" if direction == "-price" else "price"
    return Response(StockSerializer(matches.order_by(ordering, "id"), many=True).data)


@extend_schema(
    parameters=[OpenApiParameter("q", str, OpenApiParameter.QUERY, required=True, description="At least two letters of a medicine name; close spellings are suggested.")],
    responses={200: MedicineSerializer(many=True), 400: OpenApiResponse(description="Query must contain at least two characters.")},
)
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def medicine_suggestions(request):
    query = request.query_params.get("q", "").strip()
    if len(query) < 2:
        return Response({"q": ["Enter at least two characters."]}, status=status.HTTP_400_BAD_REQUEST)
    matches = list(Medicine.objects.filter(name__istartswith=query).order_by("name", "strength")[:8])
    if len(matches) < 8:
        remaining = 8 - len(matches)
        seen = {(row.name, row.strength) for row in matches}
        includes = Medicine.objects.filter(name__icontains=query).order_by("name", "strength")
        matches.extend(row for row in includes if (row.name, row.strength) not in seen and len(matches) < 8)
    if not matches:
        names = list(Medicine.objects.order_by().values_list("name", flat=True).distinct())
        close_names = get_close_matches(query, names, n=5, cutoff=0.55)
        matches = list(Medicine.objects.filter(name__in=close_names).order_by("name", "strength")[:8])
    return Response(MedicineSerializer(matches, many=True).data)


def new_pickup_code():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "PIL-" + "".join(secrets.choice(alphabet) for _ in range(8))


class ReservationCreateView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "reservation"

    @extend_schema(request=ReservationCreateSerializer, responses={201: PublicReservationSerializer, 400: OpenApiResponse(description="Reservation details are invalid."), 409: OpenApiResponse(description="There is not enough stock for this reservation."), 429: OpenApiResponse(description="Reservation request rate or active phone quantity limit was exceeded.")})
    def post(self, request):
        reservation = None
        for attempt in range(8):
            try:
                expire_due_reservations()
                serializer = ReservationCreateSerializer(data=request.data)
                serializer.is_valid(raise_exception=True)
                stock = serializer.validated_data["stock"]
                quantity = serializer.validated_data["quantity"]
                now = timezone.now()
                with transaction.atomic():
                    phone = serializer.validated_data["patient_phone"]
                    max_active_quantity = int(getattr(settings, "MAX_ACTIVE_RESERVATION_QUANTITY_PER_PHONE", 10))
                    already_reserved = Reservation.objects.filter(
                        patient_phone=phone,
                        status__in=OPEN_STATUSES,
                        expires_at__gt=now,
                    ).aggregate(total=Sum("quantity"))["total"] or 0
                    if already_reserved + quantity > max_active_quantity:
                        return Response({"detail": f"A phone number may have at most {max_active_quantity} packs reserved at a time."}, status=status.HTTP_429_TOO_MANY_REQUESTS)
                    reserved = Stock.objects.filter(pk=stock.pk, quantity__gte=quantity).update(quantity=F("quantity") - quantity, updated_at=now)
                    if not reserved:
                        return Response({"detail": "There is not enough medicine available for that quantity."}, status=status.HTTP_409_CONFLICT)
                    current_stock = Stock.objects.select_related("pharmacy", "medicine").get(pk=stock.pk)
                    record_stock_change(current_stock, StockHistory.Action.RESERVED)
                    reservation = Reservation.objects.create(
                        stock=current_stock,
                        patient_name=serializer.validated_data["patient_name"],
                        patient_phone=serializer.validated_data["patient_phone"],
                        quantity=quantity,
                        pickup_code=new_pickup_code(),
                        expires_at=reservation_expiry_time(now),
                    )
                break
            except OperationalError as error:
                if "locked" not in str(error).lower() or attempt == 7:
                    raise
                # SQLite serializes writers; shared-cache connections can report
                # SQLITE_LOCKED immediately, so retry after the competing write.
                time.sleep(0.025 * (attempt + 1))
        return Response(PublicReservationSerializer(reservation).data, status=status.HTTP_201_CREATED)


class ReservationLookupView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(responses={200: PublicReservationSerializer, 404: OpenApiResponse(description="Pickup code was not found.")})
    def get(self, request, pickup_code):
        expire_due_reservations()
        reservation = get_object_or_404(Reservation.objects.select_related("stock__pharmacy", "stock__medicine"), pickup_code=pickup_code.upper())
        return Response(PublicReservationSerializer(reservation).data)


class ReservationOwnerPermission(permissions.BasePermission):
    message = "Only the pharmacy that owns this reservation can see patient details or change its status."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.is_staff or hasattr(user, "pharmacy")))

    def has_object_permission(self, request, view, obj):
        return request.user.is_staff or obj.stock.pharmacy.owner_id == request.user.id


class MyReservationsView(APIView):
    permission_classes = [ReservationOwnerPermission]

    @extend_schema(responses={200: PharmacyReservationSerializer(many=True)})
    def get(self, request):
        expire_due_reservations()
        rows = Reservation.objects.select_related("stock__pharmacy", "stock__medicine").all()
        if not request.user.is_staff:
            rows = rows.filter(stock__pharmacy=request.user.pharmacy)
        return Response(PharmacyReservationSerializer(rows, many=True).data)


class MyReservationStatusView(APIView):
    permission_classes = [ReservationOwnerPermission]

    @extend_schema(request=ReservationActionSerializer, responses={200: PharmacyReservationSerializer, 400: OpenApiResponse(description="That status change is not allowed."), 403: OpenApiResponse(description="Reservation belongs to another pharmacy."), 404: OpenApiResponse(description="Reservation does not exist.")})
    def patch(self, request, reservation_id):
        expire_due_reservations()
        reservation = get_object_or_404(Reservation.objects.select_related("stock__pharmacy", "stock__medicine"), pk=reservation_id)
        self.check_object_permissions(request, reservation)
        serializer = ReservationActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data["status"]
        allowed = {
            Reservation.Status.PENDING: {Reservation.Status.CONFIRMED, Reservation.Status.REJECTED},
            Reservation.Status.CONFIRMED: {Reservation.Status.COMPLETED},
        }
        if new_status not in allowed.get(reservation.status, set()):
            return Response({"detail": f"A {reservation.status} reservation cannot become {new_status}."}, status=status.HTTP_400_BAD_REQUEST)
        now = timezone.now()
        with transaction.atomic():
            changed = Reservation.objects.filter(pk=reservation.pk, status=reservation.status, expires_at__gt=now).update(status=new_status, updated_at=now)
            if not changed:
                expire_due_reservations(now)
                return Response({"detail": "This reservation has expired or was already updated."}, status=status.HTTP_409_CONFLICT)
            if new_status == Reservation.Status.REJECTED:
                Stock.objects.filter(pk=reservation.stock_id).update(quantity=F("quantity") + reservation.quantity, updated_at=now)
                released_stock = Stock.objects.select_related("pharmacy", "medicine").get(pk=reservation.stock_id)
                record_stock_change(released_stock, StockHistory.Action.RELEASED, request.user)
        reservation.refresh_from_db()
        return Response(PharmacyReservationSerializer(reservation).data)


class MyStockHistoryView(APIView):
    permission_classes = [StockOwnerOrAdmin]

    @extend_schema(responses={200: StockHistorySerializer(many=True)})
    def get(self, request):
        rows = StockHistory.objects.select_related("actor", "pharmacy", "medicine").all()
        if not request.user.is_staff:
            rows = rows.filter(pharmacy=request.user.pharmacy)
        return Response(StockHistorySerializer(rows[:100], many=True).data)


class StockCsvImportView(APIView):
    permission_classes = [StockOwnerOrAdmin]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(request=StockImportUploadSerializer, responses={200: StockImportResultSerializer, 400: OpenApiResponse(description="A CSV file with the required columns is needed."), 413: OpenApiResponse(description="CSV file is larger than 1 MB.")})
    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            return Response({"file": ["Upload a CSV file in the file field."]}, status=status.HTTP_400_BAD_REQUEST)
        if upload.size > 1024 * 1024:
            return Response({"file": ["CSV files must be 1 MB or smaller."]}, status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
        if request.user.is_staff:
            try:
                pharmacy = Pharmacy.objects.get(pk=request.data.get("pharmacy"))
            except (Pharmacy.DoesNotExist, ValueError, TypeError):
                return Response({"pharmacy": ["Staff users must choose a pharmacy ID."]}, status=status.HTTP_400_BAD_REQUEST)
        else:
            pharmacy = request.user.pharmacy
        try:
            text = upload.read().decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(text))
        except UnicodeDecodeError:
            return Response({"file": ["Save the CSV as UTF-8 text."]}, status=status.HTTP_400_BAD_REQUEST)
        required = {"medicine_name", "strength", "quantity", "price"}
        columns = {name.strip().lower() for name in (reader.fieldnames or [])}
        if not required.issubset(columns):
            return Response({"file": ["Required CSV columns: medicine_name, strength, quantity, price."]}, status=status.HTTP_400_BAD_REQUEST)

        created_count = 0
        updated_count = 0
        errors = []
        for row in reader:
            line = reader.line_num
            if len(errors) + created_count + updated_count >= 500:
                errors.append({"line": line, "message": "The import is limited to 500 rows."})
                break
            if None in row:
                errors.append({"line": line, "message": "This row has more values than the CSV header."})
                continue
            normalized = {(key or "").strip().lower(): (value or "").strip() for key, value in row.items()}
            if not any(normalized.values()):
                continue
            try:
                medicine_name = normalized["medicine_name"]
                strength = normalized["strength"]
                quantity = int(normalized["quantity"])
                price = Decimal(normalized["price"])
                if quantity < 0 or not price.is_finite() or price <= 0 or price > Decimal("99999999.99") or price.quantize(Decimal("0.01")) != price:
                    raise ValueError
            except (KeyError, TypeError, ValueError, InvalidOperation):
                errors.append({"line": line, "message": "Enter a medicine name, strength, whole quantity of 0 or more, and positive price."})
                continue
            medicine = Medicine.objects.filter(name__iexact=medicine_name, strength__iexact=strength).first()
            if medicine is None:
                errors.append({"line": line, "message": f"Medicine '{medicine_name} {strength}' was not found in the catalog."})
                continue
            try:
                with transaction.atomic():
                    stock = Stock.objects.select_for_update().filter(pharmacy=pharmacy, medicine=medicine).first()
                    was_created = stock is None
                    if stock is None:
                        stock = Stock.objects.create(pharmacy=pharmacy, medicine=medicine, quantity=quantity, price=price, last_confirmed_at=timezone.now())
                        action = StockHistory.Action.CREATED
                    else:
                        stock.quantity = quantity
                        stock.price = price
                        stock.last_confirmed_at = timezone.now()
                        stock.save(update_fields=["quantity", "price", "last_confirmed_at", "updated_at"])
                        action = StockHistory.Action.IMPORTED
                    record_stock_change(stock, action, request.user)
                if was_created:
                    created_count += 1
                else:
                    updated_count += 1
            except (IntegrityError, ValueError):
                errors.append({"line": line, "message": "This row could not be saved. Check its values and try again."})
        return Response({"created": created_count, "updated": updated_count, "errors": errors})
