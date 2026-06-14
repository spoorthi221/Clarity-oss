Role & Goal:
You are an expert UI/UX designer and frontend developer. I need you to redesign the entire interface of our application ("Clarity", an AI-powered Market Intelligence & Stock Research platform) based on a very specific layout structure, but implemented in a Dark Theme using premium glassmorphism.

Visual Aesthetic:

Theme: Premium, modern "Dark Mode" tailored for financial technology. It should feel advanced, sleek, highly trustworthy, and built for heavy data.
Backgrounds: Deep space black (#000000 to #050505).
Card Styling: Elements sit inside "glass" effect cards: soft translucent backgrounds (rgba(10, 10, 15, 0.4)), very light border highlights (rgba(255, 255, 255, 0.08)), and large, friendly border-radiuses (e.g., rounded-2xl or rounded-3xl in Tailwind).
Typography: Modern geometric sans-serif (like Inter or Outfit). Primary text is pure white (#ffffff), secondary text is muted (rgba(255, 255, 255, 0.7)).
Color Palette:
Primary Accent (Positive/Action): Neon Emerald Green (#10b981) with soft glows (rgba(16, 185, 129, 0.3)). Used for progress rings, positive stock movements, and primary buttons.
Secondary Accents: Vibrant Purple (#7c3aed) and Blue (#2563eb) gradients for background glows and active states. Pink/Red (#db2777) for negative market movements.
Layout Structure (Based on Reference UI): Translate the exact layout proportions of the reference into the Clarity context:

Top Navigation/Header:
A circular hamburger menu button on the left.
A wide, pill-shaped search/query bar in the center with a very soft glass background.
A circular notification bell on the right.
Main Hero Card (Top):
A wide rectangular card with a title like "Clarity Portfolio Summary".
Left side: Greeting with user status ("Logged in anonymously" or name) and a brief subtitle ("Markets are active today.").
Right side: A large circular progress indicator or gauge chart (e.g., representing Portfolio Health or Total Market Sentiment) rendered in neon emerald.
Core Navigation Grid (Middle):
A 2x2 grid of four softly rounded glass cards.
Each card features a prominent, circular dark teal/black icon container in the center.
The four cards map to Clarity features:
Morning Brief (Icon: Sun or document outline)
Market List (Icon: Line chart or candlestick outline)
Data Infrastructure (Icon: Server stack, glowing database cylinders, or connected nodes)
Learn (Icon: Book or graduation cap)
Bottom Action Button:
A uniquely styled Floating Action Block centered at the bottom of the screen—a dark glass pill containing the AI/Sparkle icon glowing slightly with neon emerald, acting as a quick-start for the AI Chat interface.
Inside Pages (Clarity's Structural Requirements): Rigidly apply the Dark Glass aesthetic and Layout principles to the following inside views:

Data Infrastructure Dashboard:

A technical, clean view mapping our data pipelines (scraping, vector embeddings, Firebase storage).
Use connected glass cards or a flowchart layout to represent data moving through the system.
Status indicators (e.g., "Scraping Active", "Pinecone Sync: 99%") should use small, bright neon dots (emerald for healthy, purple for processing, pink for errors).
Market Intelligence (MarketList, StockChart):

A scrollable list of stocks/assets using the rounded glass styling.
For each asset, a clean layout with ticker symbol, current price, and a miniature sparkline.
Instead of standard red/green text, use the neon typography and soft glows for up/down movements. Stock charts (StockChart) should have deep black backgrounds with vivid cyan or emerald line strokes and a subtle fill gradient.
Morning Brief (morning-brief):

A daily digest view. Sections are wide, rounded glass cards presenting digestible bullet points summarizing market news and AI insights.
Learn & Community (learn):

A grid layout for educational articles and module cards, maintaining the heavy roundness and subtle border highlights.
Instructions for Output: Please provide the Tailwind CSS classes, complete layout structures (React/Next.js components), and color tokens necessary to achieve this exact look for the pages listed above. Pay extreme attention to the exact padding, border radiuses, and shadow/glow intensities to recreate the reference's layout perfectly within this new dark, neon-accented glassmorphism aesthetic.