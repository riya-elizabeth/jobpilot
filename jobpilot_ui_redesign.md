# JobPilot — UI Redesign (Option C)

Redesign the JobPilot UI using injected custom CSS and structured layout changes. 
Read the full codebase before making any changes. Do not break existing functionality.

---

## Global Styles

Inject a `st.markdown` CSS block at app startup with the following:

- Main content background: `#eef0f4`
- Sidebar background: `#0b0d12`
- Remove the default Streamlit header bar and footer
- All card containers: white background, `0.5px solid #eaecf0` border, `9px` border-radius, subtle box-shadow `0 1px 4px rgba(0,0,0,0.05)`
- Font: system sans-serif stack throughout

---

## Sidebar

- **Remove the scorer weights section entirely** — do not show it anywhere in the app
- **Remove feedback rounds and matches loaded** stats from the sidebar
- Logo: replace current icon with the wingmark SVG below. Wordmark: "Job" in `#e8e8e8`, "Pilot" in `#378ADD`
- Tagline: "Smart job matcher" in small muted text below the wordmark
- Nav items: clean text labels, no emoji. Active item has a left border in `#378ADD` and `#13161f` background
- Nav section header label: "Navigate" in 9px uppercase muted text above the nav items
- Nav items in order: Profile Setup, Job Matches, Accepted Jobs, My Resumes, Market Analytics
- Sidebar footer: just the two stat chips (Feedback rounds, Matches loaded) in very small text at the very bottom, separated by a top border

**Wingmark SVG** (use exactly as-is):
```svg
<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
  <path d="M32 6 C32 6 50 15 50 32 C50 45 42 53 32 57 C22 53 14 45 14 32 C14 15 32 6 32 6Z"
        fill="#0d1929" stroke="#2a3550" stroke-width="1"/>
  <path d="M32 13 C32 13 44 20 44 32 C44 41.5 38.5 47.5 32 50.5
           C25.5 47.5 20 41.5 20 32 C20 20 32 13 32 13Z"
        stroke="#185FA5" stroke-width="0.75" fill="none"/>
  <path d="M25 30 L32 20 L39 30 L35.5 30 L35.5 42 L28.5 42 L28.5 30 Z" fill="#378ADD"/>
  <path d="M25 30 L32 20 L35.5 30 Z" fill="#85B7EB" opacity="0.6"/>
  <circle cx="32" cy="20" r="2" fill="#85B7EB"/>
</svg>
```

---

## Topbar (every page)

Inject a fixed top bar per page using `st.markdown`:

- Height: `44px`, white background, `0.5px solid #e2e4e9` bottom border, subtle shadow
- Left: current page name in `13px` semibold + breadcrumb in muted text (e.g. "Profile Setup / Your profile")
- Right: contextual elements per page:
  - Profile page: green "✓ Resume parsed" badge (only when resume is uploaded)
  - Job Matches page: "X matches loaded" muted badge + Refresh and Export CSV buttons
  - Other pages: Deploy button (outlined style)

---

## Profile Page

- After upload and parse, display extracted fields as **summary cards**, not raw form inputs:
  - Card 1: Name, title, years exp, education (2-col grid)
  - Card 2: Target roles as chips
  - Card 3 (full width): Skills as chips — green for confirmed, blue for inferred
  - Each card: white background, `9px` border-radius, `0.5px solid #eaecf0` border, card shadow
  - "Edit" button top-right of each card to toggle back to editable form inputs
- Upload zone: dashed border card (`0.5px dashed #c8d0e0`), white background, file icon, parsed state shows filename + "Parsed · Skills extracted · Ready"
- Skills input: `st.multiselect` from predefined list + manual add field below (see feature upgrades file)
- Job preferences section: render as a compact 2-column card grid (min salary, location, excluded industries, dealbreakers)

---

## Job Matches Page

- Switch from single-column list to `st.columns(3)` card grid
- Each card structure:
  - **Header row**: company initials avatar (circle, `#e8f3ff` bg, `#185FA5` text) + company name on left, match % badge on right
  - **Title**: `12px` semibold, job title
  - **Location row**: muted `10px` text
  - **Salary**: `11px` medium weight
  - **Skill chips**: green = matched, amber = gap (do not show more than 4)
  - **Footer**: "ⓘ Why ranked here?" link on left, action buttons + Resume button on right
- Action buttons: small `22px` square buttons — ✓ (green tint), ✕ (red tint), → (neutral)
- Top ranked card: left border accent `2px solid #378ADD`, slightly adjusted border-radius
- Filter row above the grid: All / Remote / ≥$140k / New today as pill toggles
- Match badge colours: `≥85%` → green (`#eaf3de` / `#3b6d11`), `70–84%` → blue (`#e8f3ff` / `#185FA5`), `<70%` → grey

**Accepted card state:**
- Replace all three action buttons with a `✓ Accepted` green badge
- Card gets a `2px solid #639922` left border and `#fafff6` background tint
- Resume button remains visible so user can still generate a resume

---

## Accepted Jobs Page

Clean list layout (not a card grid). Each row:
- Company initials avatar circle
- Job title + company name, location, salary, match score, date/time accepted
- `View JD` expander for the full job description
- `Generate Resume` button (blue, right-aligned)
- Separated by a `0.5px` divider

Empty state: centred message with muted icon if no jobs accepted yet.

---

## My Resumes Page

Card per generated resume:
- Job title + company as card header
- Date generated in muted text
- Three buttons inline: Preview · Download PDF · Regenerate
- Cards in a 2-column grid

Empty state if no resumes generated yet.

---

## Resume Preview Page

- Render tailored resume inside a white card styled like a printed page:
  - Max-width `680px`, centred, `A4`-like proportions
  - Candidate name: `20px` bold at top
  - Contact info: `11px` muted row below name
  - Section headers: `11px` uppercase with a `1px` bottom border in `#e0e2e6`
  - Bullet points for experience items, `12px` body text
- If multiple resumes exist, stack them with a clear `[Job Title] at [Company]` divider header between each
- Download PDF button sits **below** the preview, not above
- Editable `st.text_area` pre-filled with resume text above the download button for final tweaks

---

## General Requirements

- Persist all layout state in `st.session_state`
- Do not remove or break: job ingestion, scoring pipeline, feedback learning, CSV export, market analytics
- All existing API calls and backend logic stay untouched — only the presentation layer changes
- Add a comment `# UI REDESIGN` above every block of injected CSS or layout code you add
- Test that the app loads without errors after all changes
