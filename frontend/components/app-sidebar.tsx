"use client"

import {
  BookOpenIcon,
  ChevronsUpDownIcon,
  HandshakeIcon,
  LayoutDashboardIcon,
  LogOutIcon,
  PackageIcon,
  PlusIcon,
  SettingsIcon,
  ShoppingBagIcon,
} from "lucide-react"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar"
import { useAuth } from "@/lib/auth"
import { type Page, startFacebookConnect } from "@/lib/pages"

const NAV = [
  { href: "", label: "Overview", icon: LayoutDashboardIcon },
  { href: "/orders", label: "Orders", icon: ShoppingBagIcon },
  { href: "/products", label: "Products", icon: PackageIcon },
  { href: "/handoffs", label: "Handoffs", icon: HandshakeIcon },
  { href: "/knowledge", label: "Knowledge", icon: BookOpenIcon },
  { href: "/settings", label: "Settings", icon: SettingsIcon },
]

export function AppSidebar({
  pages,
  current,
  onConnectError,
}: {
  pages: Page[]
  current?: Page
  onConnectError: (message: string) => void
}) {
  const pathname = usePathname()
  const router = useRouter()
  const { logout } = useAuth()
  const base = current ? `/pages/${current.id}` : ""

  return (
    <Sidebar>
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            {!current ? (
              <div className="flex h-12 items-center gap-2 px-2">
                <span className="flex size-8 items-center justify-center rounded-md bg-muted text-sm font-semibold">
                  M
                </span>
                <span className="flex min-w-0 flex-col">
                  <span className="font-medium">Market Mind</span>
                  <span className="text-xs text-muted-foreground">
                    No page connected yet
                  </span>
                </span>
              </div>
            ) : (
              <DropdownMenu>
                <DropdownMenuTrigger render={<SidebarMenuButton size="lg" />}>
                  <span className="flex size-8 items-center justify-center rounded-md bg-primary text-sm font-semibold text-primary-foreground">
                    {current.name.charAt(0)}
                  </span>
                  <span className="flex min-w-0 flex-col text-left">
                    <span className="text-xs text-muted-foreground">Page</span>
                    <span className="truncate font-medium">{current.name}</span>
                  </span>
                  <ChevronsUpDownIcon className="ml-auto" />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="start" className="min-w-56">
                  <DropdownMenuGroup>
                    <DropdownMenuLabel>Your pages</DropdownMenuLabel>
                    {pages.map((page) => (
                      <DropdownMenuItem
                        key={page.id}
                        onClick={() => router.push(`/pages/${page.id}`)}
                      >
                        {page.name}
                      </DropdownMenuItem>
                    ))}
                  </DropdownMenuGroup>
                  <DropdownMenuSeparator />
                  <DropdownMenuGroup>
                    <DropdownMenuItem
                      onClick={async () =>
                        onConnectError(await startFacebookConnect())
                      }
                    >
                      <PlusIcon />
                      Connect another page
                    </DropdownMenuItem>
                  </DropdownMenuGroup>
                </DropdownMenuContent>
              </DropdownMenu>
            )}
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupContent>
            <SidebarMenu>
              {NAV.map(({ href, label, icon: Icon }) =>
                current ? (
                  <SidebarMenuItem key={label}>
                    <SidebarMenuButton
                      render={<Link href={base + href} />}
                      isActive={pathname === base + href}
                    >
                      <Icon />
                      <span>{label}</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                ) : (
                  // no page yet: show what's coming, but only Overview (this screen) works
                  <SidebarMenuItem key={label}>
                    <SidebarMenuButton
                      isActive={href === ""}
                      disabled={href !== ""}
                    >
                      <Icon />
                      <span>{label}</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                )
              )}
            </SidebarMenu>
            {!current && (
              <p className="px-2 pt-2 text-xs text-muted-foreground">
                Connect a Facebook page to unlock the rest.
              </p>
            )}
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter>
        {current && (
          <Link
            href={`${base}/settings`}
            className="mx-2 flex items-center gap-2 rounded-md border p-2 text-sm hover:bg-sidebar-accent"
          >
            <span
              aria-hidden
              className={`size-2 rounded-full ${current.assistant_enabled ? "bg-green-600" : "bg-muted-foreground"}`}
            />
            <span className="flex flex-col">
              <span className="font-medium">
                Assistant {current.assistant_enabled ? "on" : "off"}
              </span>
              <span className="text-xs text-muted-foreground">
                {current.assistant_enabled
                  ? "Replying to customers"
                  : "Turns on when you go live"}
              </span>
            </span>
          </Link>
        )}
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton onClick={logout}>
              <LogOutIcon />
              <span>Log out</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  )
}
