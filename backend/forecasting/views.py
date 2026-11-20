
import json
import uuid

from django.http import JsonResponse
from django.db import transaction
from .models import For
from django.views.decorators.http import require_GET, require_http_methods

from .models import Farmer, Produce, For, Views
from django.views.decorators.csrf import csrf_exempt


@csrf_exempt
@require_http_methods(["GET", "PATCH", "DELETE"])
def farmer_profile(request):
    email = request.GET.get("email")

    if not email:
        return JsonResponse(
            {"error": "Farmer email is required"},
            status=400
        )

    try:
        farmer = Farmer.objects.get(email=email)
    except Farmer.DoesNotExist:
        return JsonResponse(
            {"error": "Farmer not found"},
            status=404
        )

    # DELETE: Delete farmer account and its produce
    if request.method == "DELETE":
        try:
            with transaction.atomic():
                produce_ids = Produce.objects.filter(
                    farmer_email=email
                ).values_list("produce_id", flat=True)
                # Delete farmer's forecast views
                Views.objects.filter(farmer_email=email).delete()
                # Remove links between deleted produce and forecasts
                For.objects.filter(
                    produce_id__in=produce_ids
                ).delete()

                # Delete farmer's produce
                Produce.objects.filter(
                    farmer_email=email
                ).delete()

                # Delete farmer account
                farmer.delete()

            return JsonResponse({
                "message": "Farmer account deleted successfully"
            })

        except Exception:
            return JsonResponse(
                {"error": "Account deletion failed"},
                status=500
            )

    if request.method == "PATCH":
        try:
            body = json.loads(request.body)

            allowed_fields = [
                "name",
                "farm_name",
                "phone_num",
                "city",
                "region",
                "address",
                "agricultural_reg_no",
                "visibility",
            ]

            updated = False

            for field in allowed_fields:
                if field in body:
                    value = body[field]

                    if not isinstance(value, str) or not value.strip():
                        return JsonResponse(
                            {"error": f"Invalid value for {field}"},
                            status=400
                        )

                    setattr(farmer, field, value.strip())
                    updated = True

            if not updated:
                return JsonResponse(
                    {"error": "No valid fields to update"},
                    status=400
                )

            if farmer.visibility not in ["Public", "Private"]:
                return JsonResponse(
                    {"error": "Invalid visibility"},
                    status=400
                )

            farmer.save()

            return JsonResponse({
                "message": "Profile updated successfully",
                "name": farmer.name,
                "farm_name": farmer.farm_name,
                "phone_num": farmer.phone_num,
                "city": farmer.city,
                "region": farmer.region,
                "address": farmer.address,
                "agricultural_reg_no": farmer.agricultural_reg_no,
                "visibility": farmer.visibility,
            })

        except (ValueError, TypeError, json.JSONDecodeError):
            return JsonResponse(
                {"error": "Invalid request data"},
                status=400
            )

    return JsonResponse({
        "name": farmer.name,
        "farm_name": farmer.farm_name,
        "email": farmer.email,
        "phone_num": farmer.phone_num,
        "city": farmer.city,
        "region": farmer.region,
        "address": farmer.address,
        "agricultural_reg_no": farmer.agricultural_reg_no,
        "visibility": farmer.visibility,
        "rating": float(farmer.rating) if farmer.rating is not None else None,
    })




@csrf_exempt
@require_http_methods(["GET", "POST", "PATCH", "DELETE"])
def farmer_produce(request):
    email = request.GET.get("email")

    if not email:
        return JsonResponse(
            {"error": "Farmer email is required"},
            status=400
        )

    # POST: Add new produce
    if request.method == "POST":
        try:
            body = json.loads(request.body)

            produce_name = body.get("produce_name")
            price = float(body.get("price"))
            quantity = int(body.get("quantity"))
            availability = body.get("availability")
            category = body.get("category")

            if not produce_name or not category:
                return JsonResponse(
                    {"error": "Produce name and category are required"},
                    status=400
                )

            if price < 0 or quantity < 0:
                return JsonResponse(
                    {"error": "Price and quantity must be non-negative"},
                    status=400
                )

            if availability not in ["Ready", "Not Ready"]:
                return JsonResponse(
                    {"error": "Invalid availability"},
                    status=400
                )

            if category not in [
                  "Vegetables",
                  "Fruits",
                  "Dates",
                  "Leafy Greens",
                  "Grains and Legumes",
                  "Fodder"
                ]:

                 return JsonResponse(
                    {"error": "Invalid category"},
                    status=400
                )

            produce = Produce.objects.create(
                produce_id="P" + uuid.uuid4().hex[:9],
                produce_name=produce_name,
                price=price,
                quantity=quantity,
                availability=availability,
                category=category,
                farmer_email=email,
                recommendation_id=""
            )

            return JsonResponse({
                "message": "Produce added successfully",
                "produce_id": produce.produce_id
            }, status=201)

        except (ValueError, TypeError, json.JSONDecodeError):
            return JsonResponse(
                {"error": "Invalid request data"},
                status=400
            )

    # PATCH: Update an existing produce
    if request.method == "PATCH":
        try:
            body = json.loads(request.body)

            produce_id = body.get("produce_id")

            if not produce_id:
                return JsonResponse(
                    {"error": "Produce ID is required"},
                    status=400
                )

            try:
                produce = Produce.objects.get(
                    produce_id=produce_id,
                    farmer_email=email
                )
            except Produce.DoesNotExist:
                return JsonResponse(
                    {"error": "Produce not found"},
                    status=404
                )


            updated = False

            if "price" in body:
                price = float(body["price"])

                if price < 0:
                    return JsonResponse(
                        {"error": "Price must be non-negative"},
                        status=400
                    )

                produce.price = price
                updated = True

            if "quantity" in body:
                quantity = int(body["quantity"])

                if quantity < 0:
                    return JsonResponse(
                        {"error": "Quantity must be non-negative"},
                        status=400
                    )

                produce.quantity = quantity
                updated = True

            if "availability" in body:
                availability = body["availability"]

                if availability not in ["Ready", "Not Ready"]:
                    return JsonResponse(
                        {"error": "Invalid availability"},
                        status=400
                    )

                produce.availability = availability
                updated = True

            if not updated:
                return JsonResponse(
                    {"error": "No valid fields to update"},
                    status=400
                )

            produce.save()

            return JsonResponse({
                "message": "Produce updated successfully",
                "produce_id": produce.produce_id
            })

        except (ValueError, TypeError, json.JSONDecodeError):
            return JsonResponse(
                {"error": "Invalid request data"},
                status=400
            )

    # DELETE: Remove an existing produce
    if request.method == "DELETE":
        produce_id = request.GET.get("produce_id")

        if not produce_id:
            return JsonResponse(
                {"error": "Produce ID is required"},
                status=400
            )

        try:
            produce = Produce.objects.get(
                produce_id=produce_id,
                farmer_email=email
            )
        except Produce.DoesNotExist:
            return JsonResponse(
                {"error": "Produce not found"},
                status=404
            )

        produce.delete()

        return JsonResponse({
            "message": "Produce deleted successfully",
            "produce_id": produce_id
        })

    # GET: Retrieve farmer's produce
    produces = Produce.objects.filter(farmer_email=email)

    data = [
        {
            "produce_id": item.produce_id,
            "produce_name": item.produce_name,
            "price": item.price,
            "quantity": item.quantity,
            "availability": item.availability,
            "category": item.category,
        }
        for item in produces
    ]

    return JsonResponse({"produces": data})
