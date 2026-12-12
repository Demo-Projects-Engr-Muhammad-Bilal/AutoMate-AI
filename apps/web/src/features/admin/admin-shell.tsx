"use client";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { CalendarCheck, CarFront, ChevronsUpDown, ExternalLink, FileText, Inbox, LayoutDashboard, LogOut, TriangleAlert } from "lucide-react";

import { Wordmark } from "@/components/brand";

import { ThemeToggle } from "@/components/theme-provider";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Separator } from "@/components/ui/separator";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuBadge,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarRail,
  SidebarTrigger,
  useSidebar,
} from "@/components/ui/sidebar";
import { Skeleton } from "@/components/ui/skeleton";
import { AuthProvider, useAuth } from "@/features/admin/auth-context";
import { adminApi, type AdminRole } from "@/lib/admin-api";

interface NavItem {
  href: string;
  label: string;
  icon: typeof Inbox;
  /** Hidden below this role (the backend refuses the requests regardless). */
  minRole?: AdminRole;
}

const NAV_GROUPS: { label: string; items: NavItem[] }[] = [
  {
    label: "Workspace",
    items: [
      { href: "/admin", label: "Overview", icon: LayoutDashboard },
      { href: "/admin/conversations", label: "Inbox", icon: Inbox },
    ],
  },
  {
    label: "Showroom",
    items: [
      { href: "/admin/vehicles", label: "Vehicles", icon: CarFront },
      { href: "/admin/test-drives", label: "Test drives", icon: CalendarCheck },
      { href: "/admin/documents", label: "Knowledge base", icon: FileText, minRole: "admin" },
    ],
  },
];

const SECTION_TITLES: Record<string, string> = {
  "/admin": "Overview",
  "/admin/conversations": "Inbox",
  "/admin/vehicles": "Vehicles",
  "/admin/test-drives": "Test drives",
  "/admin/documents": "Knowledge base",
};

/** Admin area: theme and auth context, route guard and the responsive sidebar layout. */
export function AdminShell({ children }: { children: ReactNode }) {
  return (
    <AuthProvider>
      <Guard>{children}</Guard>
    </AuthProvider>
  );
}

function Guard({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { status } = useAuth();
  const isPublic = pathname === "/admin/login" || pathname === "/admin/forgot-password" || pathname === "/admin/reset-password";

  // The redirect is a convenience: the backend rejects every admin request without a valid admin session.
  useEffect(() => {
    if (status === "unauthenticated" && !isPublic) router.replace("/admin/login");
  }, [status, isPublic, router]);

  if (isPublic) return <>{children}</>;
  if (status !== "authenticated") {
    return (
      <div className="grid min-h-dvh place-items-center bg-background" role="status" aria-live="polite">
        <p className="text-sm text-muted-foreground">Checking your session…</p>
      </div>
    );
  }
  return <Layout>{children}</Layout>;
}

function Layout({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const section = SECTION_TITLES[pathname] ?? "Showroom admin";
  return (
    <SidebarProvider>
      <a href="#main" className="sr-only z-50 rounded-md border bg-card px-3 py-2 text-sm focus:not-sr-only focus:fixed focus:top-3 focus:left-3">
        Skip to content
      </a>
      <AppSidebar />
      <SidebarInset className="min-w-0 bg-background">
        <header className="sticky top-0 z-20 flex h-14 items-center gap-2 border-b bg-background px-4">
          <SidebarTrigger aria-label="Toggle navigation" />
          <Separator orientation="vertical" className="mx-1 h-5" />
          <p className="flex-1 truncate text-sm text-muted-foreground">{section}</p>
          <a
            href="/"
            target="_blank"
            rel="noreferrer"
            className="hidden items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground sm:inline-flex"
          >
            View website <ExternalLink className="size-3.5" aria-hidden />
          </a>
          <ThemeToggle />
        </header>
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-[1400px] flex-1 p-4 outline-none sm:p-6 lg:p-8">
          {children}
        </main>
      </SidebarInset>
    </SidebarProvider>
  );
}

/** Counts of work waiting, polled lightly so the nav shows what needs attention. */
function useNavCounts(): Record<string, number> {
  const [count, setCount] = useState<Record<string, number>>({});
  useEffect(() => {
    let cancelled = false;
    const load = () => {
      if (document.visibilityState === "hidden") return;
      adminApi
        .overview()
        .then((o) => !cancelled && setCount({ "/admin/conversations": o.conversations.handover ?? 0, "/admin/test-drives": o.test_drives.new ?? 0 }))
        .catch(() => undefined);
    };
    load();
    const timer = setInterval(load, 30_000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);
  return count;
}

function AppSidebar() {
  const pathname = usePathname();
  const { can } = useAuth();
  const { isMobile, setOpenMobile } = useSidebar();
  const counts = useNavCounts();

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="px-3 pt-4 pb-2">
        <Link href="/admin" aria-label="AutoMate AI home" className="rounded-md px-1 py-1 outline-none">
          <span className="group-data-[collapsible=icon]:hidden"><Wordmark /></span>
          <span className="hidden group-data-[collapsible=icon]:inline"><Wordmark compact /></span>
        </Link>
      </SidebarHeader>
      <SidebarContent className="px-1.5">
        {NAV_GROUPS.map((group) => {
          const items = group.items.filter((item) => !item.minRole || can(item.minRole));
          if (items.length === 0) return null;
          return (
            <SidebarGroup key={group.label}>
              <SidebarGroupLabel className="px-2 text-xs font-medium text-muted-foreground">{group.label}</SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu aria-label={group.label}>
                  {items.map(({ href, label, icon: Icon }) => {
                    const active = href === "/admin" ? pathname === href : pathname.startsWith(href);
                    const n = counts[href] ?? 0;
                    return (
                      <SidebarMenuItem key={href}>
                        <SidebarMenuButton
                          isActive={active}
                          tooltip={label}
                          className="h-9 gap-3 rounded-md px-3 text-sm data-active:bg-sidebar-accent data-active:font-semibold data-active:text-sidebar-accent-foreground"
                          render={<Link href={href} aria-current={active ? "page" : undefined} onClick={() => isMobile && setOpenMobile(false)} />}
                        >
                          <Icon aria-hidden className="size-4" />
                          <span>{label}</span>
                        </SidebarMenuButton>
                        {n > 0 && (
                          <SidebarMenuBadge className="font-semibold text-foreground" aria-label={`${n} waiting`}>
                            {n}
                          </SidebarMenuBadge>
                        )}
                      </SidebarMenuItem>
                    );
                  })}
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
          );
        })}
      </SidebarContent>
      <SidebarFooter className="border-t border-sidebar-border p-2">
        <UserMenu />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}

export function UserMenu() {
  const router = useRouter();
  const { email, role, signOut } = useAuth();
  const initials = (email ?? "?").slice(0, 2).toUpperCase();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={<SidebarMenuButton size="lg" className="data-popup-open:bg-sidebar-accent" aria-label="Account menu" />}
      >
        <Avatar className="size-8 rounded-md after:rounded-md">
          <AvatarFallback>{initials}</AvatarFallback>
        </Avatar>
        <div className="grid flex-1 text-left text-sm leading-tight">
          <span className="truncate font-medium">{email}</span>
          <span className="truncate text-xs capitalize text-muted-foreground">{role}</span>
        </div>
        <ChevronsUpDown className="ml-auto size-4" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" side="top" className="min-w-56">
        {/* Base UI only allows a group label inside its group; outside one the page crashes. */}
        <DropdownMenuGroup>
          <DropdownMenuLabel className="font-normal">
            <p className="truncate text-sm font-medium">{email}</p>
            <p className="text-xs capitalize text-muted-foreground">Role: {role}</p>
          </DropdownMenuLabel>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <DropdownMenuItem
          onClick={async () => {
            await signOut();
            router.replace("/admin/login");
          }}
        >
          <LogOut aria-hidden /> Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

// ---------- shared page pieces ----------

export function PageHeader({ title, description, actions, compact = false }: { title: string; description?: string; actions?: ReactNode; compact?: boolean }) {
  return (
    <div className={compact ? "mb-4 flex flex-wrap items-end justify-between gap-3" : "mb-6 flex flex-wrap items-end justify-between gap-4"}>
      <div className="min-w-0">
        <h1 className={compact ? "t-h1 !text-[1.5rem]" : "t-h1"}>{title}</h1>
        {description && <p className={compact ? "mt-1 max-w-2xl text-sm text-muted-foreground" : "mt-1.5 max-w-2xl text-sm text-muted-foreground"}>{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function ErrorNote({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <Alert role="alert" className="mb-4 rounded-md border-danger/30 bg-transparent text-danger">
      <TriangleAlert aria-hidden />
      <AlertDescription className="text-danger">{message}</AlertDescription>
    </Alert>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon?: typeof Inbox;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="grid place-items-center gap-2 px-4 py-14 text-center">
      {Icon && (
        <Icon className="mb-1 size-6 text-muted-foreground" aria-hidden />
      )}
      <p className="t-h3">{title}</p>
      {description && <p className="max-w-sm text-sm text-muted-foreground">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function LoadingRows({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-2.5 p-4" role="status" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-12 w-full rounded-md" />
      ))}
    </div>
  );
}
