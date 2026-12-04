import { api, errorMessage } from "@/lib/api/client"

// cloudinary's free plan rejects images above 10 MB; fail early with a clear message
const MAX_IMAGE_BYTES = 10 * 1024 * 1024

// the backend signs the upload, the browser sends the file straight to cloudinary,
// so images never pass through our server. Returns the image url to store on the product.
export async function uploadProductImage(
  pageId: string,
  file: File
): Promise<string> {
  if (!file.type.startsWith("image/"))
    throw new Error(`${file.name} is not an image.`)
  if (file.size > MAX_IMAGE_BYTES)
    throw new Error(`${file.name} is larger than 10 MB.`)

  const { data: sig, error } = await api.POST(
    "/api/v1/pages/{page_id}/products/image-upload-signature",
    { params: { path: { page_id: pageId } } }
  )
  if (!sig) throw new Error(errorMessage(error))

  const form = new FormData()
  form.append("file", file)
  form.append("api_key", sig.api_key)
  form.append("folder", sig.folder)
  form.append("timestamp", String(sig.timestamp))
  form.append("signature", sig.signature)

  const res = await fetch(
    `https://api.cloudinary.com/v1_1/${sig.cloud_name}/image/upload`,
    { method: "POST", body: form }
  )
  const body = await res.json().catch(() => null)
  if (!res.ok || !body?.secure_url)
    throw new Error(body?.error?.message ?? `Couldn't upload ${file.name}.`)
  return body.secure_url
}
