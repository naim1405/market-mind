import uuid

from fastapi import APIRouter, Query, Response, UploadFile, status

from app.core.exceptions.errors import BadRequestError
from app.integrations.cloudinary.signing import upload_signature
from app.modules.pages.dependencies import PageIdDep
from app.modules.products.dependencies import ProductServiceDep
from app.modules.products.importer import template_csv
from app.modules.products.schemas import (
    ImageUploadSignature,
    ProductAdminResponse,
    ProductCreate,
    ProductImportResult,
    ProductUpdate,
)

router = APIRouter(prefix="/pages/{page_id}/products", tags=["products"])


@router.post(
    "/", response_model=ProductAdminResponse, status_code=status.HTTP_201_CREATED
)
async def create_product(
    page_id: PageIdDep, data: ProductCreate, service: ProductServiceDep
):
    return await service.create_product(page_id, data)


# the browser uploads straight to cloudinary with this, then sends the url in image_urls
@router.post("/image-upload-signature", response_model=ImageUploadSignature)
async def image_upload_signature(page_id: PageIdDep):
    return upload_signature(folder=f"market-mind/pages/{page_id}/products")


@router.get("/", response_model=list[ProductAdminResponse])
async def list_products(
    page_id: PageIdDep,
    service: ProductServiceDep,
    keyword: str | None = None,
    category: str | None = None,
    in_stock: bool | None = None,
    # low stock: ?in_stock=true&max_stock=5
    max_stock: int | None = Query(default=None, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return await service.list_products(
        page_id,
        keyword=keyword,
        category=category,
        in_stock=in_stock,
        max_stock=max_stock,
        limit=limit,
        offset=offset,
    )


MAX_IMPORT_BYTES = 1024 * 1024


# declared before /{product_id} so "import-template" isn't parsed as a product id
@router.get("/import-template", response_class=Response)
async def import_template(page_id: PageIdDep):
    return Response(
        content=template_csv(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="products-template.csv"'},
    )


# dry_run=true checks the file and reports what would change, without saving
@router.post("/import", response_model=ProductImportResult)
async def import_products(
    page_id: PageIdDep,
    file: UploadFile,
    service: ProductServiceDep,
    dry_run: bool = False,
):
    raw = await file.read(MAX_IMPORT_BYTES + 1)
    if len(raw) > MAX_IMPORT_BYTES:
        raise BadRequestError("The file is larger than 1 MB.")
    return await service.import_products(page_id, raw, dry_run)


@router.get("/{product_id}", response_model=ProductAdminResponse)
async def get_product(
    page_id: PageIdDep, product_id: uuid.UUID, service: ProductServiceDep
):
    return await service.get_product(page_id, product_id)


@router.patch("/{product_id}", response_model=ProductAdminResponse)
async def update_product(
    page_id: PageIdDep,
    product_id: uuid.UUID,
    data: ProductUpdate,
    service: ProductServiceDep,
):
    return await service.update_product(page_id, product_id, data)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    page_id: PageIdDep, product_id: uuid.UUID, service: ProductServiceDep
):
    await service.delete_product(page_id, product_id)
