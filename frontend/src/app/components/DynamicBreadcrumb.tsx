import { useLocation, useNavigate } from "react-router";
import { ChevronRight, Home } from "lucide-react";
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
  BreadcrumbEllipsis,
} from "./ui/breadcrumb";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "./ui/dropdown-menu";
import { PAGE_TITLES, formatSegment } from "../../lib/navigation";
import { motion } from "motion/react";
import { Fragment } from "react";

export function buildBreadcrumbSegments(pathname: string, search: string) {
  const pathnames = pathname.split("/").filter((x) => x);
  const items: {title: string; path: string}[] = [];
  let currentPath = "";

  for (let i = 0; i < pathnames.length; i++) {
    currentPath += `/${pathnames[i]}`;
    if (currentPath === "/app") continue;

    let title = PAGE_TITLES[currentPath];
    if (!title) {
        title = formatSegment(pathnames[i]);
    }
    items.push({ title, path: currentPath });
  }

  const searchParams = new URLSearchParams(search);
  const view = searchParams.get("view");
  if (view && pathname === "/app/data-edge") {
    const viewTitleMap: Record<string, string> = {
      collections: "Collections",
      timeline: "Timeline",
      item_detail: "Document Details",
      add_item: "Upload",
      section_detail: "Section"
    };
    if (viewTitleMap[view]) {
      items.push({
        title: viewTitleMap[view],
        path: `${pathname}?view=${view}`,
      });
    }
  }

  return items;
}

export function DynamicBreadcrumb() {
  const location = useLocation();
  const navigate = useNavigate();

  // Don't render breadcrumbs on root or specific pages if needed
  if (location.pathname === "/" || location.pathname === "/signin" || location.pathname === "/register" || location.pathname === "/onboarding") {
    return null;
  }

  // Generate paths. Always start with /app if we are in /app
  const pathnames = location.pathname.split("/").filter((x) => x);

  // If we are not in /app, don't try to build the complex app breadcrumb
  if (pathnames[0] !== "app") {
    return null;
  }

  const breadcrumbItems: {title: string; path: string; isLast: boolean}[] = [];
  let currentPath = "";

  // 1. Process explicit prefix from location.state
  const locationState = location.state as { breadcrumbPrefix?: { title: string; path: string }[] };
  if (locationState?.breadcrumbPrefix && Array.isArray(locationState.breadcrumbPrefix)) {
    locationState.breadcrumbPrefix.forEach(prefixItem => {
      breadcrumbItems.push({ ...prefixItem, isLast: false });
    });
  }

  // 2. Process current segments and append non-duplicated paths
  const currentSegments = buildBreadcrumbSegments(location.pathname, location.search);

  currentSegments.forEach(seg => {
    // Deduplicate against prefix
    if (!breadcrumbItems.find(item => item.path === seg.path)) {
      breadcrumbItems.push({ ...seg, isLast: false });
    }
  });

  // Ensure only the final element is marked active
  if (breadcrumbItems.length > 0) {
    breadcrumbItems[breadcrumbItems.length - 1].isLast = true;
  }

  return (
    <Breadcrumb>
      <BreadcrumbList className="flex-nowrap">
        <BreadcrumbItem>
          <BreadcrumbLink
            asChild
            className="cursor-pointer flex items-center gap-1.5 transition-colors group"
            style={{ color: '#78716C' }}
          >
            <motion.button
              onClick={() => navigate("/app")}
              className="flex items-center gap-1.5"
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.color = '#1C1917'; }}
              onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.color = '#78716C'; }}
            >
              {/* <Home className="w-[14px] h-[14px] mb-[2px]" /> */}
              <span className="hidden sm:inline">Home</span>
            </motion.button>
          </BreadcrumbLink>
        </BreadcrumbItem>

        {/* Mobile Ellipsis */}
        {breadcrumbItems.length > 1 && (
          <Fragment key="mobile-ellipsis">
            <BreadcrumbSeparator className="opacity-50 sm:hidden">
              <ChevronRight className="w-3.5 h-3.5" style={{ color: '#A8A29E' }} />
            </BreadcrumbSeparator>
            <BreadcrumbItem className="sm:hidden mt-0.5">
              <DropdownMenu>
                <DropdownMenuTrigger className="flex items-center outline-none">
                  <BreadcrumbEllipsis className="w-4 h-4 text-muted-foreground transition-colors hover:text-foreground" />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="start" className="bg-white border-[#E8E0D4] shadow-md rounded-xl">
                  {breadcrumbItems.slice(0, -1).map((item) => (
                    <DropdownMenuItem
                      key={item.path}
                      onClick={() => navigate(item.path)}
                      className="cursor-pointer text-sm py-2 text-[#78716C] data-[highlighted]:text-[#1C1917] data-[highlighted]:bg-[#F5F0E8] focus:bg-[#F5F0E8] focus:text-[#1C1917]"
                    >
                      {item.title}
                    </DropdownMenuItem>
                  ))}
                </DropdownMenuContent>
              </DropdownMenu>
            </BreadcrumbItem>
          </Fragment>
        )}

        {breadcrumbItems.map((item, index) => {
          const isHiddenOnMobile = index < breadcrumbItems.length - 1;

          return (
            <Fragment key={item.path}>
              <BreadcrumbSeparator className={`opacity-50 ${isHiddenOnMobile ? 'hidden sm:block' : ''}`}>
                <ChevronRight className="w-3.5 h-3.5" style={{ color: '#A8A29E' }} />
              </BreadcrumbSeparator>
              <BreadcrumbItem className={isHiddenOnMobile ? 'hidden sm:inline-flex' : ''}>
                {item.isLast ? (
                  <motion.div
                    initial={{ opacity: 0, x: -5 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ duration: 0.2 }}
                  >
                    <BreadcrumbPage
                      className="font-semibold truncate max-w-[120px] sm:max-w-[200px] md:max-w-[300px]"
                      style={{ color: '#C8A96F' }}
                    >
                      {item.title}
                    </BreadcrumbPage>
                  </motion.div>
                ) : (
                  <BreadcrumbLink
                    asChild
                    className="cursor-pointer transition-colors"
                  >
                    <motion.button
                      onClick={() => navigate(item.path)}
                      whileHover={{ scale: 1.02 }}
                      whileTap={{ scale: 0.98 }}
                      className="truncate max-w-[100px] sm:max-w-[150px]"
                      style={{ color: '#78716C' }}
                      onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.color = '#1C1917'; }}
                      onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.color = '#78716C'; }}
                    >
                      {item.title}
                    </motion.button>
                  </BreadcrumbLink>
                )}
              </BreadcrumbItem>
            </Fragment>
          );
        })}
      </BreadcrumbList>
    </Breadcrumb>
  );
}
