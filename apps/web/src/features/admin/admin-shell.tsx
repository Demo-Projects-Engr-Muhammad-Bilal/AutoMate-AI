"use client";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { CalendarCheck, CarFront, ChevronsUpDown, FileText, Inbox, LayoutDashboard, LogOut, TriangleAlert } from "lucide-react";

import { ThemeProvider, ThemeToggle } from "@/components/theme-provider";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Separator } from "@/components/ui/separator";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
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

const NAV: NavItem[] = [
  { href: "/admin", label: "Overview", icon: LayoutDashboard },
  { href: "/admin/conversations", label: "Inbox", icon: Inbox },
  { href: "/admin/test-drives", label: "Test drives", icon: CalendarCheck },
  { href: "/admin/vehicles", label: "Vehicles", icon: CarFront },
  { href: "/admin/documents", label: "Knowledge base", icon: FileText, minRole: "admin" },
];

/** Admin area: theme and auth context, route guard and the responsive sidebar layout. */
export function AdminShell({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider>
      <AuthProvider>
        <Guard>{children}</Guard>
      </AuthProvider>
    </ThemeProvider>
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
  return (
    <SidebarProvider>
      <AppSidebar />
      <SidebarInset className="min-w-0">
        <header className="sticky top-0 z-20 flex h-14 items-center gap-2 border-b bg-background/90 px-4 backdrop-blur">
          <SidebarTrigger aria-label="Toggle navigation" />
          <Separator orientation="vertical" className="mx-1 h-5" />
          <p className="flex-1 truncate text-sm font-medium text-muted-foreground">Showroom admin</p>
          <ThemeToggle />
        </header>
        <main id="main" className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
          {children}
        </main>
      </SidebarInset>
    </SidebarProvider>
  );
}

/** Customers waiting for a person, polled lightly so the nav shows what needs attention. */
function useWaitingCount(): number {
  const [count, setCount] = useState(0);
  useEffect(() => {
    let cancelled = false;
    const load = () => {
      if (document.visibilityState === "hidden") return;
      adminApi
        .overview()
        .then((o) => !cancelled && setCount(o.conversations.handover ?? 0))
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
  const waiting = useWaitingCount();

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <Link href="/admin" className="flex items-center gap-2 px-2 py-1.5 font-semibold tracking-tight">
          <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground">
            <CarFront className="size-4" aria-hidden />
          </span>
          <span className="truncate group-data-[collapsible=icon]:hidden">AutoMate AI</span>
        </Link>
      </SidebarHeader>
      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupContent>
            <SidebarMenu aria-label="Admin navigation">
              {NAV.filter((item) => !item.minRole || can(item.minRole)).map(({ href, label, icon: Icon }) => {
                const active = href === "/admin" ? pathname === href : pathname.startsWith(href);
                return (
                  <SidebarMenuItem key={href}>
                    <SidebarMenuButton
                      isActive={active}
                      tooltip={label}
                      render={<Link href={href} aria-current={active ? "page" : undefined} onClick={() => isMobile && setOpenMobile(false)} />}
                    >
                      <Icon aria-hidden />
                      <span>{label}</span>
                    </SidebarMenuButton>
                    {href === "/admin/conversations" && waiting > 0 && (
                      <SidebarMenuBadge aria-label={`${waiting} waiting for a person`}>{waiting}</SidebarMenuBadge>
                    )}
                  </SidebarMenuItem>
                );
              })}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>
      <SidebarFooter>
        <UserMenu />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}

function UserMenu() {
  const router = useRouter();
  const { email, role, signOut } = useAuth();
  const initials = (email ?? "?").slice(0, 2).toUpperCase();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={<SidebarMenuButton size="lg" className="data-popup-open:bg-sidebar-accent" aria-label="Account menu" />}
      >
        <Avatar className="size-8">
          <AvatarFallback>{initials}</AvatarFallback>
        </Avatar>
        <div className="grid flex-1 text-left text-sm leading-tight">
          <span className="truncate font-medium">{email}</span>
          <span className="truncate text-xs capitalize text-muted-foreground">{role}</span>
        </div>
        <ChevronsUpDown className="ml-auto size-4" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" side="top" className="min-w-56">
        <DropdownMenuLabel className="font-normal">
          <p className="truncate text-sm font-medium">{email}</p>
          <p className="text-xs capitalize text-muted-foreground">Role: {role}</p>
        </DropdownMenuLabel>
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

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-1 max-w-2xl text-sm text-muted-foreground">{description}</p>}
      </div>
      {actions}
    </div>
  );
}

export function ErrorNote({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <Alert role="alert" className="mb-4 border-danger/30 bg-danger/10 text-danger">
      <TriangleAlert aria-hidden />
      <AlertDescription className="text-danger">{message}</AlertDescription>
    </Alert>
  );
}

export function EmptyState({ icon: Icon, title, description }: { icon?: typeof Inbox; title: string; description?: string }) {
  return (
    <div className="grid place-items-center gap-1 px-4 py-12 text-center">
      {Icon && <Icon className="mb-1 size-8 text-muted-foreground/60" aria-hidden />}
      <p className="text-sm font-medium">{title}</p>
      {description && <p className="max-w-sm text-sm text-muted-foreground">{description}</p>}
    </div>
  );
}

export function LoadingRows({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-2 p-3" role="status" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-10 w-full" />
      ))}
    </div>
  );
}


