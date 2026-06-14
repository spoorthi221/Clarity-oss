Design Prompt for Clarity / Jackknife Home Record
Role & Goal:
You are an expert UI/UX designer and frontend developer. I need you to redesign the entire interface of our application ("Clarity / Jackknife Home Record") based on a highly specific aesthetic and our current structural code features.

Visual Aesthetic (Based on Reference):

Theme: Clean, modern, bright, and highly legible ("Light Mode"). It should feel like a premium, trustworthy smart-home or lifestyle app.
Backgrounds: The main app background should be a very soft off-white or pale ice-blue to make cards pop. The top header area can have a warm, pale yellow/cream background to differentiate the header space.
Typography: Use a modern, geometric sans-serif font (like Outfit, Poppins, or Montserrat). Primary text should be a deep slate or navy (almost black) for high contrast.
Card Styling: All content sits inside stark white cards with large, friendly border-radiuses (e.g., rounded-2xl or rounded-3xl in Tailwind) and soft but prominent drop shadows for floating elevation.
Color Palette:
Primary Action (Dark Accent): Deep teal / slate blue. Used for prominent circular icon backgrounds, the bottom floating action button, and important progress indicators.
Secondary Action (Bright Accent): Vibrant sky blue (used for standard buttons like "Register").
Tertiary Accent: A warm copper/gold (used for progress rings, star/sparkle icons).
Navigation Components:
Top Header: Include a distinct circular hamburger menu, a wide pill-shaped search bar in the center, and a circular notification bell on the right.
Bottom Action Button: A uniquely styled floating action block centered at the bottom of the screen—a dark teal rounded pill containing a simple, elegant icon.
Icons: Minimalist, line-based or solid white icons that sit nicely inside dark circular containers.
Structural Requirements (The "Inside Pages" derived from our codebase): I need you to generate UI layouts and components for the following core areas of the app, rigorously applying the visual aesthetic above to each:

The Main Dashboard (Home Record):

A top section showing login status ("Logged in anonymously", "Register", "Sign In").
A hero card ("Jackknife Home Record") welcoming the user, featuring a copper/gold circular progress indicator (e.g., "Building").
A grid of four rounded cards with dark teal circular icons in the center: "Projects", "Inventory", "Pros", and "Home Documents".
AI Assistant & Chat ("Ask"):

A chat interface (ResponseDisplay, QueryForm) that sits inside floating white cards for each message.
The user inputs should mirror the pill-shaped search bar aesthetic from the header.
Reference cards for "DIY Fix Flows" or "Contractor Recommendations" should match the 4-grid card style with teal accents.
Projects & DIY vs. Pros (FixFlowCards):

A listing page for home projects/issues.
Cards recommending specific fixes, showing the "recommendation reasoning", and offering a choice between "DIY" (with a toolbox icon) and "Hire a Pro" (with a contractor icon). Use the dark teal color block for the chosen state.
Inventory & Home Documents Vault:

A clean list or masonry grid of home assets/inventory items with soft shadows.
"Home Documents" vault interface showing categorized file folders, utilizing the matching sleek card layout.
Include empty states with copper/gold sparkle icons to encourage the user to add documents or inventory.
Financial & Market Insights (Morning Brief / Stock Charts):

Redesign our daily Morning Brief and MarketList stock charts.
Instead of neon/dark mode graphs, use clean, crisp lines, with the deep teal and copper replacing typical green/red chart metrics to maintain brand consistency. The charts should sit on the standard white, heavy-shadow geometric cards.
Learn & Community:

Articles and community posts should be presented in wide, rounded white cards with legible, spaced-out typography.
Instructions: Please provide the Tailwind CSS classes, complete layout structures (React/Next.js components), and color tokens necessary to achieve this exact look for the pages listed above. Pay extreme attention to the exact padding, border radiuses, and shadow intensities to recreate the reference aesthetic perfectly.