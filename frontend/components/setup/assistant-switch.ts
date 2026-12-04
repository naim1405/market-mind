import { api, errorMessage } from "@/lib/api/client"

// turn the assistant on or off; the backend refuses "on" until setup is done.
// Returns an error message, or null on success.
export async function setAssistantEnabled(
  pageId: string,
  enabled: boolean
): Promise<string | null> {
  const { error } = await api.PATCH("/api/v1/pages/{page_id}", {
    params: { path: { page_id: pageId } },
    body: { assistant_enabled: enabled },
  })
  return error ? errorMessage(error) : null
}
