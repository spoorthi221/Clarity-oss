# Frontend Development Guide

Clarity's frontend uses **React 18** with **TypeScript** and **Tailwind CSS**. This guide documents patterns, conventions, and best practices used across the codebase.

## Project Structure

```
frontend/src/
├── app/
│   ├── pages/          # Route components
│   ├── components/     # Reusable UI components
│   ├── routes.ts       # React Router configuration
│   └── App.tsx         # Root component
├── lib/
│   ├── auth.ts         # Authentication utilities
│   ├── api.ts          # API client and type definitions
│   └── utils.ts        # Helper functions
├── styles/
│   ├── globals.css     # Global styles
│   └── themes/         # Theme definitions
└── index.tsx           # Entry point
```

## Routing

Routes are defined in `src/app/routes.ts` using **React Router v7** with nested route configuration.

```typescript
export const router = createBrowserRouter([
  { path: "/", Component: Landing },
  { path: "/signin", Component: SignIn },
  {
    path: "/app",
    Component: Layout,
    children: [
      { index: true, Component: Home },
      { path: "profile", Component: Profile },
      { path: "settings", Component: Settings },
    ],
  },
]);
```

**Conventions:**
- Public routes (`/`, `/signin`, `/register`) are at root level
- Protected routes live under `/app` with `Layout` as the wrapper
- Each route has its own component in `src/app/pages/`
- Use kebab-case for multi-word route paths

## Authentication

Authentication is managed through `lib/auth.ts`:

```typescript
// Get current user from localStorage
const user = getCurrentUser();

// Check auth state before rendering protected routes
useEffect(() => {
  if (!user?.id) {
    navigate("/signin");
    return;
  }
}, [user?.id]);

// Sign out
const signOut = () => {
  localStorage.removeItem("auth_token");
  localStorage.removeItem("user_data");
  navigate("/", { replace: true });
};
```

**Key Functions:**
- `getCurrentUser()` - Returns user from localStorage or null
- `setAuthToken()` / `clearAuthToken()` - Token management

## API Integration

All API calls are defined in `lib/api.ts` with TypeScript types:

```typescript
import { getCurrentUser } from "./auth";

export type UserSettings = {
  explanationStyle: "simple" | "balanced" | "detailed";
  dailyBriefEnabled: boolean;
  dailyBriefTime: string;
  theme: "dark" | "light" | "system";
  // ... other settings
};

export async function getUserSettings(userId: string): Promise<{ settings: UserSettings }> {
  const response = await fetch(`/api/users/${userId}/settings`);
  if (!response.ok) throw new Error("Failed to fetch settings");
  return response.json();
}

export async function updateUserSettings(userId: string, partial: Partial<UserSettings>) {
  const response = await fetch(`/api/users/${userId}/settings`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(partial),
  });
  if (!response.ok) throw new Error("Failed to update settings");
  return response.json();
}
```

**Patterns:**
- Define TypeScript types first (never `any`)
- Use async/await with proper error handling
- Always validate response status
- Include user ID in endpoints (from `getCurrentUser()`)
- Use PATCH for partial updates, POST for creation

## Component Structure

### Page Components (`src/app/pages/`)

Page components are full-screen views that handle data fetching and state management:

```typescript
import { useState, useEffect } from "react";
import { useNavigate } from "react-router";
import { getCurrentUser } from "../../lib/auth";
import { getUserSettings, updateUserSettings } from "../../lib/api";

export function Settings() {
  const navigate = useNavigate();
  const user = getCurrentUser();
  const [settings, setSettings] = useState<UserSettings>(DEFAULT_SETTINGS);
  const [loading, setLoading] = useState(true);
  const [saved, setSaved] = useState(false);

  // Fetch data on mount
  useEffect(() => {
    if (!user?.id) {
      navigate("/signin");
      return;
    }
    getUserSettings(user.id)
      .then(res => {
        setSettings({ ...DEFAULT_SETTINGS, ...res.settings });
        setLoading(false);
      })
      .catch(() => setLoading(false));
  }, [user?.id]);

  // Async save handler
  async function save(partial: Partial<UserSettings>) {
    if (!user?.id) return;
    const updated = { ...settings, ...partial };
    setSettings(updated);
    setSaving(true);
    try {
      await updateUserSettings(user.id, partial);
      setSaved(true);
      setTimeout(() => setSaved(false), 1500);
    } catch (e) {
      console.error(e);
      // Restore previous state on error
      setSettings(prev => ({ ...prev, ...partial }));
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <LoadingSkeleton />;
  return <div>{/* content */}</div>;
}
```

**Page Component Patterns:**
- Always check user auth on mount with `useEffect`
- Merge fetched data with default values
- Use loading/saving state indicators
- Show success feedback (toast/check mark)
- Revert UI state on API errors

### Layout Component (`src/app/components/Layout.tsx`)

The `Layout` component wraps all `/app` routes and provides navigation:

```typescript
import { useNavigate } from "react-router";
import { getCurrentUser } from "../../lib/auth";

export function Layout({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate();
  const user = getCurrentUser();

  return (
    <div className="min-h-screen bg-background">
      {/* Header/Navigation */}
      <header className="border-b border-border bg-card">
        <div className="flex items-center justify-between px-4 py-3">
          <h1>Clarity</h1>
          <button onClick={() => navigate("/app/profile")} className="p-2">
            {user?.name}
          </button>
        </div>
      </header>
      {/* Main content */}
      <main className="container mx-auto p-4">{children}</main>
    </div>
  );
}
```

## Styling with Tailwind

All styles use Tailwind CSS with a custom theme system:

### Color System

```typescript
// bg-* / text-* / border-*
- foreground: primary text
- muted-foreground: secondary text
- background: page background
- card: component background
- card-border: subtle borders
- primary: accent color
- primary/10, primary/20, etc: opacity variants
```

### Common Patterns

```tsx
// Button with hover state
<button className="px-4 py-2 rounded-lg bg-primary hover:bg-primary/90 text-white transition-colors">
  Save
</button>

// Card container
<div className="bg-card border border-card-border rounded-2xl p-4">
  {/* content */}
</div>

// Skeleton loader
<div className="space-y-4 animate-pulse">
  {[...Array(3)].map((_, i) => (
    <div key={i} className="h-24 rounded-2xl bg-card border border-card-border" />
  ))}
</div>

// Toggle/Switch component
<button
  onClick={() => setEnabled(!enabled)}
  className={`relative w-12 h-6 rounded-full transition-colors ${
    enabled ? "bg-primary" : "bg-card-border"
  }`}
>
  <span
    className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform ${
      enabled ? "translate-x-6" : "translate-x-0"
    }`}
  />
</button>
```

## State Management Patterns

### Local State with Callbacks

For simple page-level state, use `useState` + callback functions:

```typescript
const [settings, setSettings] = useState(DEFAULT_SETTINGS);
const [draft, setDraft] = useState(DEFAULT_SETTINGS);

function startEdit() {
  setDraft({ ...settings });
  setEditMode(true);
}

function cancelEdit() {
  setDraft(DEFAULT_SETTINGS);
  setEditMode(false);
}

async function saveEdit() {
  setSaving(true);
  try {
    await updateUserSettings(user.id, draft);
    setSettings(draft);
    setEditMode(false);
  } catch (e) {
    console.error(e);
  } finally {
    setSaving(false);
  }
}
```

### Tabbed Interfaces

Use discriminated unions to handle multiple sections:

```typescript
type Section = "ai" | "notifications" | "privacy" | "display";

export function Settings() {
  const [activeSection, setActiveSection] = useState<Section>("ai");

  return (
    <div>
      {/* Tab buttons */}
      <div className="flex gap-2">
        {sections.map(s => (
          <button
            key={s.id}
            onClick={() => setActiveSection(s.id)}
            className={activeSection === s.id ? "active" : ""}
          >
            {s.label}
          </button>
        ))}
      </div>

      {/* Conditional rendering by section */}
      {activeSection === "ai" && <AISettings />}
      {activeSection === "notifications" && <NotificationSettings />}
    </div>
  );
}
```

## Common Components

### Settings Card

Reusable container for settings sections:

```typescript
function SettingsCard({
  title,
  desc,
  children,
}: {
  title: string;
  desc?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="bg-card border border-card-border rounded-2xl p-4">
      <h3 className="text-sm font-semibold text-foreground">{title}</h3>
      {desc && <p className="text-xs text-muted-foreground mt-0.5">{desc}</p>}
      {children}
    </div>
  );
}
```

### Toggle Switch

Generic toggle for boolean settings:

```typescript
function Toggle({
  label,
  desc,
  checked,
  onChange,
}: {
  label: string;
  desc?: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <div className="flex items-center justify-between gap-3">
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium text-foreground">{label}</p>
        {desc && <p className="text-xs text-muted-foreground mt-0.5">{desc}</p>}
      </div>
      <button
        onClick={() => onChange(!checked)}
        className={`relative w-12 h-6 rounded-full transition-colors shrink-0 ${
          checked ? "bg-primary" : "bg-card-border"
        }`}
      >
        <span
          className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform ${
            checked ? "translate-x-6" : "translate-x-0"
          }`}
        />
      </button>
    </div>
  );
}
```

## Form Patterns

### Edit Mode Pattern

Many components support inline editing with draft state:

```typescript
const [editField, setEditField] = useState<"name" | "phone" | null>(null);
const [draft, setDraft] = useState({});

function startEdit(field: "name" | "phone") {
  setDraft({ ...profile });
  setEditField(field);
}

function cancelEdit() {
  setEditField(null);
  setDraft({});
}

async function saveEdit() {
  // Only update changed fields
  const payload = {};
  if (editField === "name" && draft.name !== profile.name) {
    payload.name = draft.name;
  }
  if (Object.keys(payload).length === 0) {
    cancelEdit();
    return;
  }

  setSaving(true);
  try {
    await updateProfile(user.id, payload);
    setProfile(p => ({ ...p, ...payload }));
    setEditField(null);
  } catch (e) {
    console.error(e);
  } finally {
    setSaving(false);
  }
}
```

Render either view or edit mode:

```tsx
{editField === "name" ? (
  <div className="space-y-3">
    <label className="text-xs text-muted-foreground">Full Name</label>
    <input
      autoFocus
      value={draft.name || ""}
      onChange={e => setDraft(d => ({ ...d, name: e.target.value }))}
      className="w-full px-3 py-2 bg-background border border-card-border rounded-xl"
    />
    <div className="flex gap-2">
      <button onClick={saveEdit} disabled={saving}>
        {saving ? "Saving..." : "Save"}
      </button>
      <button onClick={cancelEdit}>Cancel</button>
    </div>
  </div>
) : (
  <FieldRow label="Name" value={profile.name} onEdit={() => startEdit("name")} />
)}
```

## Icon Usage

Icons come from **lucide-react**:

```typescript
import { Bell, Brain, Shield, Monitor, Check, Pencil, X } from "lucide-react";

<Bell className="w-4 h-4" />
<Brain className="w-4 h-4" />
```

Standard sizes:
- `w-4 h-4` - small (inline with text)
- `w-6 h-6` - medium (buttons)
- `w-8 h-8` - large (headers)

## Loading & Error States

### Loading Skeleton

```typescript
{
  loading ? (
    <div className="space-y-4 animate-pulse">
      {[...Array(4)].map((_, i) => (
        <div key={i} className="h-20 rounded-2xl bg-card border border-card-border" />
      ))}
    </div>
  ) : (
    <div>{/* content */}</div>
  );
}
```

### Save Feedback

Show success indicators inline:

```typescript
{saved && (
  <div className="flex items-center gap-1 text-primary text-sm">
    <Check className="w-4 h-4" /> Saved
  </div>
)}
{saving && <p className="text-xs text-muted-foreground">Saving...</p>}
```

## TypeScript Patterns

### Type Definitions

Always define types in `lib/api.ts`:

```typescript
export type UserProfile = {
  id: string;
  name: string;
  email: string;
  phone?: string;
  investor_type: "beginner" | "intermediate" | "advanced" | "professional";
  interests: string[];
  is_verified?: boolean;
};

export type UserSettings = {
  explanationStyle: "simple" | "balanced" | "detailed";
  dailyBriefEnabled: boolean;
  dailyBriefTime: string;
  // ... more fields
};
```

### Discriminated Unions

For state with multiple forms:

```typescript
type EditField = "name" | "phone" | "investor_type" | null;
type Section = "ai" | "notifications" | "privacy" | "display";
```

### Utility Types

```typescript
// Partial updates
async function updateSettings(userId: string, partial: Partial<UserSettings>) {
  // ...
}

// Extract type from object
const sections = [
  { id: "ai" as const, label: "AI" },
  { id: "notifications" as const, label: "Alerts" },
];
type SectionId = (typeof sections)[number]["id"]; // "ai" | "notifications"
```

## Best Practices

1. **Always validate user auth** before rendering protected content
2. **Merge defaults with API responses** to handle missing fields gracefully
3. **Use loading states** during async operations
4. **Provide save feedback** (check mark, toast, etc.)
5. **Keep form drafts separate** from view state
6. **Handle errors gracefully** by reverting optimistic updates
7. **Use TypeScript strictly** — avoid `any` types
8. **Organize imports** — React first, then libraries, then local
9. **Name handlers consistently** — `handleX`, `startX`, `cancelX`, `saveX`
10. **Use skip-link patterns** for keyboard navigation

## Performance

- Use `memo` for expensive components that receive static props
- Lazy-load routes with `React.lazy()` and `Suspense` for large pages
- Debounce search/filter inputs
- Memoize callbacks with `useCallback` when passed to memoized children

## Accessibility

- Use semantic HTML (`button`, `input`, `label`)
- Include `htmlFor` on labels pointing to input IDs
- Use `aria-label` for icon-only buttons
- Ensure color contrast meets WCAG AA standards
- Test keyboard navigation (Tab, Enter, Escape)

## Deployment

Run `npm run build` to create optimized production bundle. The build output goes to `dist/`.

Deployed to Vercel with automatic deploys on `main` branch push.
