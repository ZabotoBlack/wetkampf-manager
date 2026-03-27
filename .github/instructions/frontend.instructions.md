---
applyTo: "{App.tsx,index.tsx,components/**/*.tsx,views/**/*.tsx,context/**/*.tsx,services/**/*.ts,types.ts,constants.ts,vite.config.ts,index.css}"
---

# Frontend Instructions

## Scope
- Use these rules for React, TypeScript, styling, and frontend data-access files.

## UI And Language
- Keep existing German UI labels and wording style in user-facing text.
- Preserve current visual and component patterns unless a change explicitly asks for redesign.
- Reuse existing shared UI components in [components/](components/) before creating new ones.

## Types And Data Mapping
- Treat [types.ts](types.ts) as the source of truth for frontend domain models and enums.
- Keep backend-to-frontend mapping logic centralized in [services/dataService.ts](services/dataService.ts).
- When backend payload fields differ from frontend fields, add explicit mapping instead of type assertions.

## Auth And Permissions
- Route auth/session state changes through [context/AuthContext.tsx](context/AuthContext.tsx).
- Use `hasPermission(...)` checks for permission-gated UI and actions.
- Keep API requests on relative paths like `/auth`, `/scores`, and `/rankings` for proxy compatibility.

## Feature Patterns
- Follow existing role-based view flow from [App.tsx](App.tsx) for ADMIN, JUDGE, and COACH behavior.
- Keep scoring and apparatus behavior aligned with [constants.ts](constants.ts) and backend scoring rules.
- Prefer extending existing services and views over introducing new global state or new architectural layers.
