"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { DropdownMenu, Tooltip } from "radix-ui";
import {
  BookOpen, ChevronDown, ChevronRight, Files, FileText, LayoutDashboard, LibraryBig, LogOut, Menu,
  FilePenLine, PanelLeftClose, PanelLeftOpen, ScanText, SearchCheck, Settings2, UserRound,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Modal } from "./repository/repository-ui";
import { ActionButton } from "./workspace-ui";

const groups = [
  { label: "Workspace", links: [
    { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { href: "/dashboard/cvs", label: "My CVs", icon: Files },
    { href: "/dashboard/repository", label: "My Repository", icon: LibraryBig },
    { href: "/dashboard/ai/resume-parser", label: "Resume Parser", icon: ScanText },
    { href: "/dashboard/ai/job-matching", label: "Job Matching", icon: SearchCheck },
    { href: "/dashboard/ai/cv-assistant", label: "CV Assistant", icon: FilePenLine },
  ] },
  { label: "Account", links: [
    { href: "/dashboard/profile", label: "My Profile", icon: UserRound },
    { href: "/dashboard/settings", label: "Settings", icon: Settings2 },
    { href: "/dashboard/help", label: "Help & Documentation", icon: BookOpen },
  ] },
];

function Brand({ onNavigate }: { onNavigate: (event: { preventDefault: () => void }) => void }) {
  return <Link href="/dashboard" className="ws-brand" onNavigate={onNavigate}>
    <span className="ws-brand-icon"><FileText size={20} aria-hidden="true" /></span><span>SmartCV <b>AI</b></span>
  </Link>;
}

function SidebarLinks({ path, collapsed, onNavigate }: {
  path: string; collapsed: boolean; onNavigate: (event: { preventDefault: () => void }) => void;
}) {
  return <nav className="ws-side-nav" aria-label="Workspace navigation">
    <Tooltip.Provider delayDuration={250}>
      {groups.map((group) => <div key={group.label} className="ws-side-group">
        <p className="ws-side-label">{group.label}</p>
        {group.links.map(({ href, label, icon: Icon }) => {
          const active = path === href || (href !== "/dashboard" && path.startsWith(href + "/"));
          const link = <Link href={href} onNavigate={onNavigate}
            className="ws-side-link" aria-label={collapsed ? label : undefined} aria-current={active ? "page" : undefined}>
            <Icon size={19} aria-hidden="true" /><span>{label}</span>
          </Link>;
          return collapsed ? <Tooltip.Root key={href}><Tooltip.Trigger asChild>{link}</Tooltip.Trigger>
            <Tooltip.Portal><Tooltip.Content side="right" sideOffset={8} className="ws-tooltip">{label}</Tooltip.Content></Tooltip.Portal>
          </Tooltip.Root> : <div key={href}>{link}</div>;
        })}
      </div>)}
    </Tooltip.Provider>
  </nav>;
}

export default function WorkspaceFrame({ name, onLogout, signingOut, canLeave, children }: {
  name: string; onLogout: () => void; signingOut: boolean; canLeave: () => boolean; children: ReactNode;
}) {
  const path = usePathname() ?? "/dashboard";
  const [collapsed, setCollapsed] = useState(false);
  const [drawer, setDrawer] = useState(false);
  useEffect(() => {
    if (!drawer || !window.matchMedia) return;
    const breakpoint = window.matchMedia("(min-width: 861px)");
    const close = (event: MediaQueryListEvent) => { if (event.matches) setDrawer(false); };
    breakpoint.addEventListener("change", close);
    return () => breakpoint.removeEventListener("change", close);
  }, [drawer]);
  const active = groups.flatMap((group) => group.links).find(({ href }) => href !== "/dashboard" && (path === href || path.startsWith(href + "/")));
  const editor = /^\/dashboard\/cvs\/[^/]+\/edit$/.test(path);
  const initials = name.trim().split(/\s+/).slice(0, 2).map((word) => Array.from(word)[0]).join("").toLocaleUpperCase();
  function navigate(event: { preventDefault: () => void }) {
    if (!canLeave()) event.preventDefault();
    else setDrawer(false);
  }
  return <div className="ws-shell" data-collapsed={collapsed || undefined} data-editor={editor || undefined}>
    <a className="ws-skip" href="#workspace-content">Skip to content</a>
    <aside className="ws-sidebar" aria-label="Workspace sidebar">
      <Brand onNavigate={navigate} />
      <SidebarLinks path={path} collapsed={collapsed} onNavigate={navigate} />
      <button type="button" className="ws-collapse" onClick={() => setCollapsed(!collapsed)}
        aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} title={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!collapsed}>
        {collapsed ? <PanelLeftOpen size={19} /> : <PanelLeftClose size={19} />}<span>Collapse sidebar</span>
      </button>
    </aside>
    <div className="ws-body">
      <header className="ws-header">
        <div className="ws-header-start">
          <ActionButton type="button" className="ws-drawer-trigger" size="icon-lg" variant="ghost"
            aria-label="Open navigation" aria-haspopup="dialog" aria-expanded={drawer} onClick={() => setDrawer(true)}><Menu /></ActionButton>
          <nav className="ws-breadcrumbs" aria-label="Breadcrumb">
            {active ? <>
              <Link href="/dashboard" onNavigate={navigate}>Dashboard</Link><ChevronRight size={14} aria-hidden="true" />
              {editor ? <><Link href="/dashboard/cvs" onNavigate={navigate}>My CVs</Link><ChevronRight size={14} aria-hidden="true" /><span aria-current="page">Editor</span></>
                : <span aria-current="page">{active.label}</span>}
            </> : <span aria-current="page">Dashboard</span>}
          </nav>
        </div>
        <DropdownMenu.Root>
          <DropdownMenu.Trigger asChild>
            <button type="button" className="ws-account-button" aria-label="Account menu">
              <span className="ws-avatar" aria-hidden="true">{initials || "CV"}</span>
              <span className="ws-account-name">{name}</span><ChevronDown size={15} aria-hidden="true" />
            </button>
          </DropdownMenu.Trigger>
          <DropdownMenu.Portal>
            <DropdownMenu.Content align="end" sideOffset={9} className="ws-menu">
              <DropdownMenu.Label className="ws-menu-label">{name}</DropdownMenu.Label>
              <DropdownMenu.Item asChild><Link href="/dashboard/profile" onNavigate={navigate}><UserRound size={16} />My Profile</Link></DropdownMenu.Item>
              <DropdownMenu.Item asChild><Link href="/dashboard/settings" onNavigate={navigate}><Settings2 size={16} />Settings</Link></DropdownMenu.Item>
              <DropdownMenu.Separator />
              <DropdownMenu.Item disabled={signingOut} onSelect={() => { if (canLeave()) onLogout(); }}><LogOut size={16} />{signingOut ? "Signing out…" : "Sign out"}</DropdownMenu.Item>
            </DropdownMenu.Content>
          </DropdownMenu.Portal>
        </DropdownMenu.Root>
      </header>
      <div id="workspace-content" className="ws-content" tabIndex={-1}>{children}</div>
    </div>
    {drawer && <Modal title="Workspace navigation" className="ws-drawer" onClose={() => setDrawer(false)}>
      <SidebarLinks path={path} collapsed={false} onNavigate={navigate} />
    </Modal>}
  </div>;
}
