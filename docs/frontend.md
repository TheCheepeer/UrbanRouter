# Frontend Documentation

The frontend of UrbanRouter is a modern, responsive web application built with **Next.js 14 (App Router)** and **TypeScript**.

## Core Technologies

- **React & Next.js:** For component-based UI and server-side rendering/routing.
- **TailwindCSS:** For utility-first, highly customizable styling.
- **MapLibre GL JS & react-map-gl:** For rendering vector maps and handling geospatial interactions.
- **Axios:** For making HTTP requests to the backend API.

## Directory Structure

```text
frontend/
├── src/
│   ├── app/                # Next.js App Router pages and layouts
│   ├── components/         # Reusable React components (e.g., Map.tsx)
│   └── lib/                # Utilities and Axios configuration (to be added)
├── tailwind.config.ts      # Tailwind CSS configuration
└── package.json            # Node.js dependencies
```

## Interactive Map Component

The core of the frontend is the interactive map, located at `src/components/Map.tsx`.
It leverages `react-map-gl` as a React wrapper around `maplibre-gl`.

### Key Features:
- **Click Handling:** Captures `onClick` events on the map canvas to extract `lat` and `lng` coordinates.
- **State Management:** Currently uses React's `useState` to maintain a local array of vertices (points). In the future, this state will be managed globally (e.g., via Context or Zustand) and synchronized with the backend.
- **Markers:** Visually represents the selected vertices on the map instantly to provide feedback to the user.

## Communicating with the Backend

By default, the Next.js app runs on port `3000`. However, the Nginx reverse proxy unifies the access point.
Frontend requests to the backend should be directed to `/api/` (which Nginx will route internally to the FastAPI container on port `8000`). This avoids CORS issues and simplifies the architecture.
