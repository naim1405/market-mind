"""Turn an uploaded csv into validated products. Pure functions, no db."""

import csv
import io
from dataclasses import dataclass

from pydantic import ValidationError

from app.core.exceptions.errors import BadRequestError
from app.modules.products.schemas import ImportRowError, ProductCreate

MAX_ROWS = 1000
# several image urls go in one cell, separated by this
IMAGE_SEPARATOR = "|"

# template order; must cover exactly the fields of ProductCreate
COLUMNS = [
    "sku",
    "name",
    "category",
    "description",
    "selling_price",
    "min_floor_price",
    "max_discount_pct",
    "stock_qty",
    "image_urls",
]
assert set(COLUMNS) == set(ProductCreate.model_fields), (
    "COLUMNS out of sync with ProductCreate"
)
REQUIRED = [c for c in COLUMNS if ProductCreate.model_fields[c].is_required()]

TEMPLATE_EXAMPLE = {
    "sku": "PJ-01",
    "name": "Cotton Panjabi",
    "category": "Panjabi",
    "description": "Eid collection, sizes M L XL",
    "selling_price": "1500",
    "min_floor_price": "1200",
    "max_discount_pct": "10",
    "stock_qty": "25",
    "image_urls": "https://example.com/front.jpg|https://example.com/back.jpg",
}


@dataclass
class ParsedRow:
    row: int
    product: ProductCreate
    # the columns this row filled in: on an existing sku only these are updated,
    # so a blank stock cell doesn't reset the stock to 0
    provided: set[str]


@dataclass
class ParsedFile:
    rows: list[ParsedRow]
    errors: list[ImportRowError]
    ignored_columns: list[str]


def template_csv() -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=COLUMNS)
    writer.writeheader()
    writer.writerow(TEMPLATE_EXAMPLE)
    return out.getvalue()


def normalize_header(name: str) -> str:
    # "Selling Price " -> "selling_price"
    return "_".join(name.strip().lower().split())


def parse_products_csv(raw: bytes) -> ParsedFile:
    try:
        # utf-8-sig: excel's "CSV UTF-8" starts with a byte-order mark
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise BadRequestError(
            'Couldn\'t read the file. Save it as "CSV UTF-8" and try again.'
        )

    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if not header:
        raise BadRequestError("The file is empty.")

    columns = [normalize_header(h) for h in header]
    missing = [c for c in REQUIRED if c not in columns]
    if missing:
        raise BadRequestError(f"Missing columns: {', '.join(missing)}")
    ignored = [
        h.strip() for h, c in zip(header, columns) if c not in COLUMNS and h.strip()
    ]

    rows: list[ParsedRow] = []
    errors: list[ImportRowError] = []
    first_row_of_sku: dict[str, int] = {}
    data_rows = 0

    for cells in reader:
        line = reader.line_num
        if not any(cell.strip() for cell in cells):
            continue  # blank lines at the end of a sheet
        data_rows += 1
        if data_rows > MAX_ROWS:
            raise BadRequestError(
                f"Too many rows: import at most {MAX_ROWS} products at a time."
            )

        values: dict[str, object] = {}
        for column, cell in zip(columns, cells):
            if column in COLUMNS and cell.strip():
                values[column] = cell.strip()
        if "image_urls" in values:
            urls = str(values["image_urls"]).split(IMAGE_SEPARATOR)
            values["image_urls"] = [u.strip() for u in urls if u.strip()]

        try:
            product = ProductCreate.model_validate(values)
        except ValidationError as e:
            for err in e.errors(include_url=False):
                column = str(err["loc"][0]) if err["loc"] else None
                errors.append(
                    ImportRowError(row=line, column=column, message=err["msg"])
                )
            continue

        if product.sku in first_row_of_sku:
            errors.append(
                ImportRowError(
                    row=line,
                    column="sku",
                    message=f"SKU {product.sku} is already on row {first_row_of_sku[product.sku]}",
                )
            )
            continue
        first_row_of_sku[product.sku] = line
        rows.append(ParsedRow(row=line, product=product, provided=set(values)))

    if not rows and not errors:
        raise BadRequestError("The file has no products, only the header row.")
    return ParsedFile(rows=rows, errors=errors, ignored_columns=ignored)
