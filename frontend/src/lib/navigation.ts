export const PAGE_TITLES: Record<string, string> = {
  "/app": "Home",
  "/app/morning-brief": "Market Intelligence",
  "/app/ai-chat": "Clarity AI",
  "/app/data-edge": "Document Vault",
  "/app/workbench": "Research Lab",
  "/app/profile": "Profile",
  "/app/settings": "Settings",
  "/app/tax-intelligence": "Tax Intelligence",
  "/app/notifications": "Notifications",
};

export const getPageTitle = (pathname: string): string => {
  for (const [path, title] of Object.entries(PAGE_TITLES)) {
    if (path === "/app" && pathname === "/app") return title;
    if (path !== "/app" && pathname.startsWith(path)) return title;
  }
  return "Clarity";
};

// Map path segments to a human readable label for breadcrumbs that might not be
// in the direct PAGE_TITLES map (for dynamic routes if any)
export const formatSegment = (segment: string): string => {
  if (!segment) return "";
  const words = segment.split("-").map(word => word.charAt(0).toUpperCase() + word.slice(1));
  return words.join(" ");
};
