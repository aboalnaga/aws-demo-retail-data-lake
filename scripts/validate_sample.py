import json
import sys
from decimal import Decimal
from pathlib import Path


REQUIRED_FIELDS = {
    "event_id",
    "event_timestamp",
    "order_id",
    "product_id",
    "quantity",
    "unit_price",
    "discount_amount",
    "region",
}


def validate(path: Path) -> int:
    errors = 0
    event_ids = set()

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                print(f"Line {line_number}: invalid JSON: {exc}")
                errors += 1
                continue

            missing = REQUIRED_FIELDS - event.keys()

            if missing:
                print(
                    f"Line {line_number}: missing fields "
                    f"{sorted(missing)}"
                )
                errors += 1

            event_id = event.get("event_id")

            if event_id in event_ids:
                print(f"Line {line_number}: duplicate event_id")
                errors += 1

            event_ids.add(event_id)

            quantity = event.get("quantity")
            price = Decimal(str(event.get("unit_price", 0)))
            discount = Decimal(
                str(event.get("discount_amount", 0))
            )

            if not isinstance(quantity, int) or quantity <= 0:
                print(f"Line {line_number}: invalid quantity")
                errors += 1

            if price < 0:
                print(f"Line {line_number}: negative unit price")
                errors += 1

            if discount < 0:
                print(f"Line {line_number}: negative discount")
                errors += 1

            if quantity > 0 and discount > price * quantity:
                print(
                    f"Line {line_number}: discount exceeds gross amount"
                )
                errors += 1

    return errors


if __name__ == "__main__":
    file_path = Path(
        sys.argv[1] if len(sys.argv) > 1
        else "data/sample/retail_events.json"
    )

    error_count = validate(file_path)

    if error_count:
        print(f"Validation failed: {error_count} issue(s)")
        sys.exit(1)

    print("Sample data validation passed")
