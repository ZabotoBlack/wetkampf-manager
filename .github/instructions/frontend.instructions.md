---
applyTo: "{App.tsx,LegacyApp.tsx,index.tsx,components/**/*.tsx,views/**/*.tsx,context/**/*.tsx,services/**/*.ts,types.ts,constants.ts,vite.config.ts,index.css}"
---

# Frontend Instructions

## Scope
- Use these rules for React, TypeScript, styling, and frontend data-access files.

## UI And Language
- Keep existing German UI labels and wording style in user-facing text.
- Preserve current visual and component patterns unless a change explicitly asks for redesign.
- Reuse existing shared UI components in [components/](components/) before creating new ones ([components/ui.tsx](components/ui.tsx): `Button`, `Field`, `Input`, `Select`, `Section`, `Sheet`, `ConfirmSheet`, `Alert`, `Badge`, `Segmented`; plus `AppShell`, `NumberPad`, `QrCode`, `useToast`).
- Mobile first: every screen must be usable on a phone (≥ 360 px wide) and a tablet. Touch targets ≥ 48 px, no horizontal page scroll, lists as cards on phones and tables from `md:` up.
- Ask before irreversible actions (`ConfirmSheet`), confirm success with a toast, show errors in German (`germanError` in `services/wkText.ts`).

## Types And Data Mapping
- Treat [types.ts](types.ts) as the source of truth for frontend domain models and enums.
- Keep backend-to-frontend mapping logic centralized in [services/dataService.ts](services/dataService.ts) (`/api/`) and [services/wkApi.ts](services/wkApi.ts) (`/api/v2`).
- Point values are strings; never parse them into floats for calculation (use `toMilli`/`fmt` from `services/wkText.ts`).
- When backend payload fields differ from frontend fields, add explicit mapping instead of type assertions.

## Auth And Permissions
- `/api/` screens: route auth/session state changes through [context/AuthContext.tsx](context/AuthContext.tsx). `/api/v2` screens: each area checks `wk.me()` and shows its own login (staff password, club invite link, seat PIN).
- Use `hasPermission(...)` checks for permission-gated UI and actions.
- Keep API requests on relative paths like `/auth`, `/scores`, and `/rankings` for proxy compatibility.

## Feature Patterns
- [App.tsx](App.tsx) routes by URL hash: `#/buero` (office), `#/kampfrichter` (judges), `#/verein` (clubs), `#/liga` (earlier ADMIN/JUDGE/COACH screens in [LegacyApp.tsx](LegacyApp.tsx)). Secrets in links (PINs, invite tokens) go after `#` and are removed from the address bar after login.
- Live data: use `useLiveEvents` from [services/wkHooks.ts](services/wkHooks.ts) (one shared WebSocket per competition announces changes; events are fetched over HTTP; polling is the fallback). Do not open extra sockets or add fast polling loops.
- Printouts: long lists are plain pages under `#/buero/<id>/druck/<doc>` ([views/office/PrintDocs.tsx](views/office/PrintDocs.tsx)), printed or saved as PDF by the browser. Do not print multi-page content from inside a `Sheet` (dialogs print only one page).
- Keep scoring and apparatus behavior aligned with [constants.ts](constants.ts) and backend scoring rules.
- Prefer extending existing services and views over introducing new global state or new architectural layers.
